#!/usr/bin/env bash
set -euo pipefail

export DISPLAY="${DISPLAY:-:99}"
export WINEPREFIX="${WINEPREFIX:-/root/.wine}"
export WINEARCH="${WINEARCH:-win64}"
export WINEDLLOVERRIDES="${WINEDLLOVERRIDES:-mscoree,mshtml=}"
export PORT="${PORT:-8080}"

MT5_EXE="/root/.wine/drive_c/Program Files/MetaTrader 5/terminal64.exe"
MT5_INI="/app/mt5_config.ini"
WINE_PY="/root/.wine/drive_c/Python310/python.exe"

# Remove stale X11 lock files from prior runs
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99

Xvfb "$DISPLAY" -screen 0 1024x768x16 -nolisten tcp &
XVFB_PID=$!

cleanup() {
  kill "$XVFB_PID" 2>/dev/null || true
}
trap cleanup EXIT

sleep 2

# Initialize Wine prefix cleanly without Mono/Gecko popups
wineboot -u || true
sleep 5

if [ -f "$MT5_EXE" ]; then
  if [ -f "$MT5_INI" ]; then
    wine "$MT5_EXE" /portable /config:"Z:\\app\\mt5_config.ini" &
  else
    wine "$MT5_EXE" /portable &
  fi
  sleep 14
else
  echo "Warning: $MT5_EXE not found at $MT5_EXE"
fi

if [ -f "$WINE_PY" ]; then
  python3 -m mt5linux -w wine "$WINE_PY" &
else
  python3 -m mt5linux -w wine python &
fi

echo "Waiting for mt5linux on port 18812..."
for i in $(seq 1 60); do
  if python3 -c "import socket; s = socket.create_connection(('127.0.0.1', 18812), timeout=1); s.close()" 2>/dev/null; then
    echo "mt5linux is ready on port 18812."
    break
  fi
  sleep 1
done

exec gunicorn --bind "0.0.0.0:${PORT}" --workers 1 --threads 4 --timeout 120 app:app
