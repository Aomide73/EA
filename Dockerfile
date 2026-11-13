FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEARCH=win64
ENV WINEPREFIX=/root/.wine
ENV DISPLAY=:99

RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    wine wine64 wine32 xvfb wget curl unzip ca-certificates python3 python3-pip && \
    ln -sf /usr/bin/wine64 /usr/local/bin/wine && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 1. Install Linux Python dependencies (Flask, Gunicorn, mt5linux, pymongo)
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# 2. Download & install Windows Python inside Wine + Windows MetaTrader5 library
RUN mkdir -p /root/.wine/drive_c/Python310 && \
    curl -L -o /tmp/winpy.zip "https://python.org" && \
    unzip /tmp/winpy.zip -d /root/.wine/drive_c/Python310 && \
    rm /tmp/winpy.zip && \
    sed -i 's/#import site/import site/' /root/.wine/drive_c/Python310/python310._pth && \
    curl -L -o /tmp/get-pip.py "https://pypa.io" && \
    wine /root/.wine/drive_c/Python310/python.exe /tmp/get-pip.py && \
    wine /root/.wine/drive_c/Python310/python.exe -m pip install --no-cache-dir MetaTrader5 mt5linux && \
    rm /tmp/get-pip.py

# 3. Download verified official MT5 setup & pre-install during build
RUN curl -L -A "Mozilla/5.0" -o /app/mt5setup.exe "https://mql5.com" && \
    Xvfb :99 -screen 0 800x600x16 & \
    sleep 2 && \
    wine /app/mt5setup.exe /auto && \
    sleep 25 && \
    rm -f /app/mt5setup.exe /tmp/.X99-lock

COPY . .
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
