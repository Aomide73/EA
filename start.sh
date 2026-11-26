#!/usr/bin/env bash

export DISPLAY=:99
export WINEPREFIX=/root/.wine
export WINEARCH=win64

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"
CFG_WIN='C:\Program Files\MetaTrader 5\mt5_config.ini'
WIN_PY_DIR="/root/.wine/drive_c/Python310"

echo "Starting minimal virtual display (Xvfb)..."
rm -f /tmp/.X99-lock
Xvfb :99 -screen 0 1024x768x16 -nolisten tcp &
sleep 2

echo "#!/usr/bin/env bash

export DISPLAY=:99
export WINEPREFIX=/root/.wine
export WINEARCH=win64

MT5_DIR="/root/.wine/drive_c/Program Files/MetaTrader 5"
MT5_EXE="$MT5_DIR/terminal64.exe"
CFG_WIN='Z:\root\.wine\drive_c\Program Files\MetaTrader 5\mt5_config.ini'
WIN_PY_DIR="/root/.wine/drive_c/Python310"

echo "Starting minimal virtual display (Xvfb)..."
rm -f /tmp/.X99-lock
Xvfb :99 -screen 0 1024x768x16 -nolisten tcp &
sleep 2

echo "Bootstrapping Wine server..."
WINEDLLOVERRIDES="mscoree,mshtml=" wineboot -u >/tmp/wineboot.log 2>&1 || true
wineserver -w 2>/dev/null || true

if [ -f /app/mt5_config.ini ]; then
  cp -f /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
elif [ -f /app/mt5_config.ini.txt ]; then
  cp -f /app/mt5_config.ini.txt "$MT5_DIR/mt5_config.ini"
fi

echo "Starting MetaTrader 5..."
wine "$MT5_EXE" /portable /skipupdate "/config:$CFG_WIN" >/tmp/mt5_stdout.log 2>&1 &
sleep 30

echo "Verifying Wine Python packages..."
if [ -f "$WIN_PY_DIR/python310._pth" ]; then
  sed -i 's/^#import site/import site/' "$WIN_PY_DIR/python310._pth"
fi

if ! wine 'C:\Python310\python.exe' -c "import rpyc, MetaTrader5; assert rpyc.__version__ == '5.0.1'" >/dev/null 2>&1; then
  if ! wine 'C:\Python310\python.exe' -m pip --version >/dev/null 2>&1; then
    python3 -c "import urllib.request; urllib.request.urlretrieve('https://bootstrap.pypa.io/get-pip.py', '/tmp/get-pip.py')"
    wine 'C:\Python310\python.exe' Z:\\tmp\\get-pip.py --no-warn-script-location 2>&1 || true
  fi
  wine 'C:\Python310\python.exe' -m pip install --no-cache-dir --force-reinstall --no-warn-script-location "rpyc==5.0.1" MetaTrader5 2>&1 || true
fi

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

echo "Starting Gunicorn..."
exec gunicorn app:app --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120
 Wine server..."
WINEDLLOVERRIDES="mscoree,mshtml=" wineboot -u >/tmp/wineboot.log 2>&1 || true
wineserver -w 2>/dev/null || true

if [ -f /app/mt5_config.ini ]; then
  cp -f /app/mt5_config.ini "$MT5_DIR/mt5_config.ini"
elif [ -f /app/mt5_config.ini.txt ]; then
  cp -f /app/mt5_config.ini.txt "$MT5_DIR/mt5_config.ini"
fi

echo "Starting MetaTrader 5..."
wine "$MT5_EXE" /portable "/config:$CFG_WIN" >/tmp/mt5_stdout.log 2>&1 &
sleep 15

echo "Enabling site-packages and installing pip, rpyc, and MetaTrader5..."
if [ -f "$WIN_PY_DIR/python310._pth" ]; then
  sed -i 's/^#import site/import site/' "$WIN_PY_DIR/python310._pth"
fi

if ! wine 'C:\Python310\python.exe' -m pip --version >/dev/null 2>&1; then
  python3 -c "import urllib.request; urllib.request.urlretrieve('https://bootstrap.pypa.io/get-pip.py', '/tmp/get-pip.py')"
  wine 'C:\Python310\python.exe' Z:\\tmp\\get-pip.py --no-warn-script-location 2>&1 || true
fi

wine 'C:\Python310\python.exe' -m pip install --no-cache-dir --force-reinstall --no-warn-script-location "rpyc==5.0.1" MetaTrader5 2>&1 || true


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
