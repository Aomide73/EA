FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEARCH=win64
ENV WINEPREFIX=/root/.wine
ENV DISPLAY=:99

RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    wine wine64 wine32 xvfb wget curl ca-certificates python3 python3-pip && \
    ln -sf /usr/bin/wine64 /usr/local/bin/wine && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Download verified official MT5 setup (supports Headway-Demo server login)
RUN curl -L -A "Mozilla/5.0" -o /app/mt5setup.exe "https://mql5.com" && \
    ls -lh /app/mt5setup.exe

# Pre-install MT5 during Docker build so it is ready immediately on boot
RUN Xvfb :99 -screen 0 800x600x16 & \
    sleep 2 && \
    wine /app/mt5setup.exe /auto && \
    sleep 25 && \
    rm -f /app/mt5setup.exe /tmp/.X99-lock

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
