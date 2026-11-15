#!/bin/bash
rm -f /tmp/.X99-lock

echo "Starting virtual display (Xvfb)..."
Xvfb :99 -screen 0 1024x768x16 &
sleep 2

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"

if [ -f "$MT5_EXE" ]; then
    echo "Starting MetaTrader 5 with AutoTrading enabled..."
    cp /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
    wine "$MT5_EXE" /portable /config:"$MT5_DIR/mt5_config.ini" &
else
    echo "ERROR: terminal64.exe not found at $MT5_EXE"
fi

# Start mt5linux bridge after MT5 initializes
(
    sleep 20
    echo "Starting mt5linux bridge..."
    python3 -m mt5linux "wine C:\\Python310\\python.exe" --host 127.0.0.1 -p 18812
) &

echo "Starting Gunicorn immediately for Railway healthcheck..."
exec gunicorn --bind 0.0.0.0:${PORT:-5000} app:app --workers 1 --threads 2 --timeout 120
