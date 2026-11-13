#!/bin/bash
rm -f /tmp/.X99-lock
Xvfb :99 -screen 0 800x600x16 &
sleep 2

MT5_EXE="/root/.wine/drive_c/Program Files/MetaTrader 5/terminal64.exe"

if [ -f "$MT5_EXE" ]; then
    echo "Starting MetaTrader 5..."
    wine "$MT5_EXE" /portable &
    sleep 15
else
    echo "WARNING: terminal64.exe not found at $MT5_EXE"
fi

echo "Starting mt5linux bridge with Windows Python..."
python3 -m mt5linux --host 127.0.0.1 -p 18812 "wine /root/.wine/drive_c/Python310/python.exe" &
sleep 5

echo "Starting Gunicorn web server..."
exec gunicorn --bind 0.0.0.0:$PORT app:app --workers 1 --threads 2
