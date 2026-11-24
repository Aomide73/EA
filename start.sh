#!/usr/bin/env bash

export DISPLAY=:99
export WINEPREFIX=/root/.wine
export WINEARCH=win64

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"
CFG_WIN='C:\Program Files\MetaTrader 5\mt5_config.ini'
WINE_PY="/root/.wine/drive_c/Python310/python.exe"

echo "Starting minimal virtual display (Xvfb)..."
Xvfb :99 -screen 0 1024x768x16 -nolisten tcp &
sleep 2

if [ -f /root/.wine/drive_c/Python310/get-pip.py ] && ! wine 'C:\Python310\python.exe' -m pip --version >/dev/null 2>&1; then
  echo "Bootstrapping pip and MetaTrader5 inside Wine Python..."
  wine 'C:\Python310\python.exe' 'C:\Python310\get-pip.py' --no-warn-script-location >/tmp/wine_pip_bootstrap.log 2>&1 || true
  wine 'C:\Python310\python.exe' -m pip install --no-cache-dir MetaTrader5 >>/tmp/wine_pip_bootstrap.log 2>&1 || true
fi

if [ -f /app/mt5_config.ini ]; then
  cp -f /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
elif [ -f /app/mt5_config.ini.txt ]; then
  cp -f /app/mt5_config.ini.txt "$MT5_DIR/mt5_config.ini"
fi

echo "Starting MetaTrader 5..."
wine "$MT5_EXE" /portable "/config:$CFG_WIN" >/tmp/mt5_stdout.log 2>&1 &
sleep 15

echo "Starting mt5linux bridge..."
python3 -m mt5linux -p 18812 -w wine "$WINE_PY" >/tmp/mt5linux.log 2>&1 &
sleep 3

echo "[DIAG] MT5 logs check:"
ls -la "$MT5_DIR/logs/" 2>/dev/null || echo "NO_LOWERCASE_LOGS"
for f in "$MT5_DIR/logs/"*.log; do
  [ -e "$f" ] && echo "--- $f ---" && tail -n 25 "$f"
done

echo "[DIAG] mt5_stdout.log:"
cat /tmp/mt5_stdout.log 2>/dev/null || echo "NO_MT5_STDOUT"
echo "[DIAG] mt5linux.log:"
cat /tmp/mt5linux.log 2>/dev/null || echo "NO_MT5LINUX_LOG"
echo "[DIAG] wine_pip_bootstrap.log:"
cat /tmp/wine_pip_bootstrap.log 2>/dev/null || echo "NO_WINE_PIP_LOG"
ls -la /root/.wine/drive_c/Python310/ 2>/dev/null || echo "NO_WINE_PYTHON310"

echo "Starting Gunicorn..."
exec gunicorn app:app --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120
