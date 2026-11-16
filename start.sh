#!/bin/bash
rm -f /tmp/.X99-lock

echo "Testing app.py import..."
python3 -c "import app" || exit 1

echo "Starting minimal virtual display (Xvfb)..."
Xvfb :99 -screen 0 640x480x8 &
sleep 2

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"

if [ -f "$MT5_EXE" ]; then
    echo "Cleaning default open charts to save RAM..."
    rm -rf "$MT5_DIR/Profiles/Charts/Default/"*.chr
    rm -rf "$MT5_DIR/MQL5/Profiles/Charts/Default/"*.chr

    echo "Starting MetaTrader 5 with AutoTrading enabled..."
    cp /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
    wine64 "$MT5_EXE" /portable /config:"$MT5_DIR/mt5_config.ini" &
else
    echo "ERROR: terminal64.exe not found at $MT5_EXE"
fi

(
    sleep 20
    echo "Starting mt5linux bridge..."
    python3 -m mt5linux "wine64 C:\\Python310\\python.exe" --host 127.0.0.1 -p 18812
) &

echo "Starting Gunicorn immediately for Railway healthcheck..."
exec gunicorn --bind 0.0.0.0:${PORT:-5000} app:app --workers 1 --threads 2 --timeout 120 --capture-output --log-level info
