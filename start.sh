#!/usr/bin/env bash

export DISPLAY=:99
export WINEPREFIX=/root/.wine
export WINEARCH=win64

echo "Starting minimal virtual display (Xvfb)..."
Xvfb :99 -screen 0 1024x768x16 -nolisten tcp &
sleep 2

echo "Bootstrapping Wine server..."
WINEDLLOVERRIDES="mscoree,mshtml=" wineboot -u >/tmp/wineboot.log 2>&1 || true
wineserver -w 2>/dev/null || true
cat /tmp/wineboot.log 2>&1 || true

if [ -f /app/mt5_config.ini ]; then
  cp -f /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
elif [ -f /app/mt5_config.ini.txt ]; then
  cp -f /app/mt5_config.ini.txt "$MT5_DIR/mt5_config.ini"
fi

echo "Starting MetaTrader 5..."
wine "$MT5_EXE" /portable "/config:$CFG_WIN" >/tmp/mt5_stdout.log 2>&1 &
sleep 15

echo "=== TMP MT5LINUX CHECK ==="
ls -la /tmp/mt5linux 2>&1 || echo "NO_TMP_MT5LINUX"

echo "=== WINE PYTHON DIRECT CHECK ==="
wine 'C:\Python310\python.exe' -c "import sys; print('WINE_PY_VER:', sys.version)" 2>&1 || true

echo "Bootstrapping pip and installing rpyc + MetaTrader5 in Windows Python..."
wine 'C:\Python310\python.exe' -m ensurepip --upgrade --default-pip 2>&1 || true
wine 'C:\Python310\python.exe' -m pip install --no-cache-dir --no-warn-script-location rpyc MetaTrader5 2>&1 || true

echo "Starting mt5linux bridge..."
rm -f /tmp/mt5linux.log
python3 -u -m mt5linux -p 18812 -w wine /root/.wine/drive_c/Python310/python.exe >/tmp/mt5linux.log 2>&1 &
MT5LINUX_PID=$!

for i in $(seq 1 20); do
  if grep -qi "499C" /proc/net/tcp /proc/net/tcp6 2>/dev/null; then
    echo "PORT_18812_LISTENING_AFTER_${i}s"
    break
  fi
  sleep 1
done

echo "=== ACTUAL /tmp/mt5linux.log ==="
cat /tmp/mt5linux.log 2>&1 || true

echo "=== PID & PORT 18812 (HEX 499C) CHECK ==="
ps -p "$MT5LINUX_PID" -o pid,stat,cmd 2>&1 || echo "MT5LINUX_EXITED"
grep -i "499C" /proc/net/tcp /proc/net/tcp6 2>/dev/null || echo "PORT_18812_NOT_LISTENING"

echo "Starting Gunicorn..."
exec gunicorn app:app --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120
