#!/usr/bin/env bash
set -euo pipefail

export DISPLAY="${DISPLAY:-:99}"
export WINEPREFIX="${WINEPREFIX:-/root/.wine}"
export PORT="${PORT:-8080}"

MT5_EXE="/opt/mt5/terminal64.exe"
MT5_INI="/opt/mt5/mt5_config.ini"

# Start virtual X server for Wine/MT5
Xvfb "$DISPLAY" -screen 0 1024x768x16 -nolisten tcp &
XVFB_PID=$!

cleanup() {
  kill "$XVFB_PID" 2>/dev/null || true
}
trap cleanup EXIT

sleep 2

# Launch MT5 terminal in /portable mode if present
if [ -f "$MT5_EXE" ]; then
  if [ -f "$MT5_INI" ]; then
    wine "$MT5_EXE" /portable /config:"Z:\\opt\\mt5\\mt5_config.ini" &
  else
    wine "$MT5_EXE" /portable &
  fi
  sleep 10
else
  echo "Warning: $MT5_EXE not found at $MT5_EXE."
fi

# Start mt5linux bridge
python3 -m mt5linux &

# Wait up to 30s for port 18812 to listen
echo "Waiting for mt5linux on port 18812..."
for i in $(seq 1 30); do
  if python3 -c "import socket; s = socket.create_connection(('127.0.0.1', 18812), timeout=1); s.close()" 2>/dev/null; then
    echo "mt5linux is ready on port 18812."
    break
  fi
  sleep 1
done

# Start Flask app with Gunicorn on Railway's PORT
exec gunicorn --bind "0.0.0.0:${PORT}" --workers 1 --threads 4 --timeout 120 app:app
