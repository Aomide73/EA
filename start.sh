#!/bin/bash
rm -f /tmp/.X99-lock

echo "Starting minimal virtual display (Xvfb)..."
Xvfb :99 -screen 0 640x480x8 &
export DISPLAY=:99
sleep 2

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"

if [ -f "$MT5_EXE" ]; then
    echo "Cleaning default open charts to save RAM..."
    rm -rf "$MT5_DIR/Profiles/Charts/Default/"*.chr
    rm -rf "$MT5_DIR/MQL5/Profiles/Charts/Default/"*.chr

    echo "Starting MetaTrader 5 with AutoTrading enabled..."
    cp /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
    wine64 "$MT5_EXE" /portable /config:"C:\\Program Files\\MetaTrader 5\\mt5_config.ini" &
    sleep 45
else
    echo "ERROR: terminal64.exe not found at $MT5_EXE"
fi

echo "Starting mt5linux bridge..."
python3 -m mt5linux "C:\\Python310\\python.exe" --host 127.0.0.1 -p 18812 &
sleep 5

echo "Starting Gunicorn..."
echo "[DIAG] terminal64 check:"
ps aux | grep -iE "terminal64|wine" || echo "NONE"
ls -la "/root/.wine/drive_c/Program Files/MetaTrader 5/Logs/" 2>/dev/null || echo "NO_MT5_LOGS_DIR"
cat "/root/.wine/drive_c/Program Files/MetaTrader 5/Logs/"*.log 2>/dev/null | tail -n 30 || true
echo "[DIAG] MT5 folder contents:"
ls -la "/root/.wine/drive_c/Program Files/MetaTrader 5/" 2>/dev/null || echo "NO_MT5_DIR"
ls -la "/root/.wine/drive_c/Program Files/MetaTrader 5/Logs/" 2>/dev/null || echo "NO_MT5_LOGS_DIR"
MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
echo "[DIAG] Lowercase logs contents:"
ls -la "$MT5_DIR/logs/" 2>/dev/null || echo "NO_LOWERCASE_LOGS"
head -n 40 "$MT5_DIR/logs/"*.log 2>/dev/null || true
tail -n 40 "$MT5_DIR/logs/"*.log 2>/dev/null || true



exec gunicorn --bind 0.0.0.0:${PORT:-5000} app:app --workers 1 --threads 2 --timeout 120 --capture-output --log-level info
