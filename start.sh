#!/bin/bash
rm -f /tmp/.X99-lock

echo "Starting virtual display (Xvfb)..."
Xvfb :99 -screen 0 1024x768x16 &
sleep 2

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"

if [ -f "$MT5_EXE" ]; then
    FILE_SIZE=$(stat -c%s "$MT5_EXE")
    echo "Found terminal64.exe ($FILE_SIZE bytes). Starting MetaTrader 5..."
    cd "$MT5_DIR"
    wine "$MT5_EXE" /portable &
    sleep 20
    cd /app
else
    echo "ERROR: terminal64.exe not found at $MT5_EXE"
fi

echo "Starting mt5linux bridge with Windows Python..."
python3 -m mt5linux "wine /root/.wine/drive_c/Python310/python.exe" --host 127.0.0.1 -p 18812 &
sleep 8

echo "Starting Gunicorn web server..."
exec gunicorn --bind 0.0.0.0:${PORT:-5000} app:app --workers 1 --threads 2
