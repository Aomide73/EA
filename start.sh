#!/bin/bash
rm -f /tmp/.X99-lock
Xvfb :99 -screen 0 800x600x16 &
sleep 2

MT5_EXE="/root/.wine/drive_c/Program Files/Headway MetaTrader 5/terminal64.exe"

if [ ! -f "$MT5_EXE" ]; then
    echo "Installing Headway MT5..."
    wine /app/headway5setup.exe /auto
    sleep 25
fi

wine "$MT5_EXE" /portable &
sleep 15

python3 -m mt5linux --host 127.0.0.1 -p 18812 /usr/bin/python3 &
sleep 5

exec gunicorn --bind 0.0.0.0:$PORT app:app --workers 1 --threads 2
