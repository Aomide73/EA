FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
ENV WINEDLLOVERRIDES="mscoree,mshtml="
ENV WINEDEBUG=-all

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

RUN set -e; \
    wget --tries=10 --retry-connrefused --waitretry=3 --continue \
        https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe \
        -O /tmp/python-installer.exe; \
    Xvfb :99 -screen 0 1024x768x16 -nolisten tcp & \
    XVFB_PID=$!; \
    sleep 2; \
    timeout 300 wineboot --init || true; \
    timeout 900 wine /tmp/python-installer.exe /quiet InstallAllUsers=1 'TargetDir=C:\Python310' PrependPath=1 Include_test=0; \
    wineserver -w; \
    timeout 600 wine 'C:\Python310\python.exe' -m pip install --no-cache-dir MetaTrader5; \
    wineserver -k || true; \
    kill $XVFB_PID 2>/dev/null || true; \
    rm -f /tmp/python-installer.exe; \
    test -f /root/.wine/drive_c/Python310/python.exe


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
