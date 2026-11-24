FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64

RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        gnupg \
        wget \
        unzip \
        xvfb \
        python3 \
        python3-pip && \
    mkdir -pm755 /etc/apt/keyrings && \
    wget -O /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key && \
    wget -NP /etc/apt/sources.list.d/ https://dl.winehq.org/wine-builds/ubuntu/dists/jammy/winehq-jammy.sources && \
    apt-get update && \
    apt-get install -y --install-recommends winehq-stable && \
    rm -rf /var/lib/apt/lists/*

RUN mkdir -p /root/.wine/drive_c/Python310 && \
    wget --tries=10 --retry-connrefused --waitretry=3 --continue \
        https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip \
        -O /tmp/python-embed.zip && \
    unzip -q /tmp/python-embed.zip -d /root/.wine/drive_c/Python310 && \
    rm -f /tmp/python-embed.zip && \
    sed -i 's/^#import site/import site/' /root/.wine/drive_c/Python310/python310._pth && \
    wget --tries=10 --retry-connrefused --waitretry=3 --continue \
        https://bootstrap.pypa.io/get-pip.py \
        -O /root/.wine/drive_c/Python310/get-pip.py

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir -r /app/requirements.txt

COPY ["terminal64.zip.*", "/tmp/"]
RUN cat /tmp/terminal64.zip.* > /tmp/terminal64.zip && \
    rm -f /tmp/terminal64.zip.* && \
    mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5" && \
    unzip -q /tmp/terminal64.zip -d "/root/.wine/drive_c/Program Files/MetaTrader 5/" && \
    rm /tmp/terminal64.zip

COPY . /app
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
