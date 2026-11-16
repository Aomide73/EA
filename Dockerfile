FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
ENV DISPLAY=:99

# Include the 'wine' wrapper package alongside wine64 and wine32
RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    wine wine64 wine32 xvfb wget curl ca-certificates \
    python3 python3-pip && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

RUN wget -q https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe -O /tmp/python-installer.exe && \
    xvfb-run -a wine /tmp/python-installer.exe /quiet InstallAllUsers=1 PrependPath=1 TargetDir=C:\\Python310 && \
    rm /tmp/python-installer.exe

RUN xvfb-run -a wine C:\\Python310\\python.exe -m pip install --no-cache-dir MetaTrader5 mt5linux

RUN wget -q https://mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe -O /tmp/mt5setup.exe && \
    xvfb-run -a wine /tmp/mt5setup.exe /auto && \
    sleep 15 && \
    rm /tmp/mt5setup.exe

RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config"
COPY ["servers.dat", "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat"]

COPY . .
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
