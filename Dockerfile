FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV WINEPREFIX=/root/.wine
ENV PORT=8080

RUN dpkg --add-architecture i386 && apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    wget \
    gnupg \
    xvfb \
    x11-utils \
    wine64 \
    wine32 \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir -r /app/requirements.txt

COPY . /app

# Place servers.dat where portable MT5 reads server configurations
RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config"
COPY ["servers.dat", "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat"]

RUN chmod +x /app/start.sh

EXPOSE 8080

CMD ["/app/start.sh"]
