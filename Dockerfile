FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEARCH=win64
ENV WINEPREFIX=/root/.wine
ENV DISPLAY=:99

RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    wine wine64 wine32 xvfb wget ca-certificates python3 python3-pip && \
    ln -sf /usr/bin/wine64 /usr/local/bin/wine && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN wget -O /app/headway5setup.exe "https://mql5.com"

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
