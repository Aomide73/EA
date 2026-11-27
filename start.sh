#!/usr/bin/env bash
set -euo pipefail

export DISPLAY="${DISPLAY:-:99}"
export WINEPREFIX="${WINEPREFIX:-/root/.wine}"
export WINEARCH="${WINEARCH:-win64}"
export WINEDLLOVERRIDES="${WINEDLLOVERRIDES:-mscoree,mshtml=}"
export WINEDEBUG="${WINEDEBUG:--all}"
export PORT="${PORT:-8080}"

MT5_EXE="/root/.wine/drive_c/Program Files/MetaTrader 5/terminal64.exe"
MT5_INI="/app/mt5_config.ini"
WINE_PY="/root/.wine/drive_c/Python310/python.exe"

XVFB_PID=""
MT5_PID=""
MT5LINUX_PID=""

cleanup() {
  for pid in "$MT5LINUX_PID" "$MT5_PID" "$XVFB_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT

# Remove stale X11 lock files from prior runs
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99

Xvfb "$DISPLAY" -screen 0 1024x768x16 -nolisten tcp &
XVFB_PID=$!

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
  MT5_PID=$!
  sleep 14
else
  echo "Warning: MT5 executable not found at $MT5_EXE"
fi

if [ -f "$WINE_PY" ]; then
  python3 -m mt5linux -w wine "$WINE_PY" &
else
  python3 -m mt5linux -w wine python &
fi
MT5LINUX_PID=$!

echo "Waiting for mt5linux on port 18812..."
READY=0
for _ in $(seq 1 60); do
  if ! kill -0 "$MT5LINUX_PID" 2>/dev/null; then
    echo "Error: mt5linux exited unexpectedly before port 18812 became ready." >&2
    exit 1
  fi
  if python3 -c "import socket; s = socket.create_connection(('127.0.0.1', 18812), timeout=1); s.close()" 2>/dev/null; then
    echo "mt5linux is ready on port 18812."
    READY=1
    break
  fi
  sleep 1
done

if [ "$READY" -ne 1 ]; then
  echo "Error: Timed out waiting for mt5linux on port 18812." >&2
  exit 1
fi

exec gunicorn --bind "0.0.0.0:${PORT}" --workers 1 --threads 4 --timeout 120 app:app
