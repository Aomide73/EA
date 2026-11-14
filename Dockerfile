FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEARCH=win64
ENV WINEPREFIX=/root/.wine
ENV DISPLAY=:99

RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    wine wine64 wine32 winbind xvfb wget curl unzip ca-certificates python3 python3-pip git git-lfs && \
    ln -sf /usr/bin/wine64 /usr/local/bin/wine && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Initialize Wine prefix cleanly before installing Windows software
RUN wineboot --init && wineserver -w

WORKDIR /app

# 1. Install Linux Python dependencies
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# 2. Install Windows Python 3.10.11 inside Wine + MetaTrader5 & mt5linux
RUN mkdir -p /root/.wine/drive_c/Python310 && \
    curl -fL -o /tmp/winpy.zip "https://python.org" && \
    unzip /tmp/winpy.zip -d /root/.wine/drive_c/Python310 && \
    rm /tmp/winpy.zip && \
    sed -i 's/#import site/import site/' /root/.wine/drive_c/Python310/python310._pth && \
    curl -fL -o /tmp/get-pip.py "https://pypa.io" && \
    wine /root/.wine/drive_c/Python310/python.exe /tmp/get-pip.py && \
    wine /root/.wine/drive_c/Python310/python.exe -m pip install --no-cache-dir MetaTrader5 mt5linux && \
    rm /tmp/get-pip.py

# 3. Copy repository files and ensure real LFS binary is downloaded for terminal64.exe
COPY . .
RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config" && \
    if [ $(stat -c%s /app/terminal64.exe) -lt 1000000 ]; then \
        echo "LFS pointer detected, downloading full terminal64.exe from GitHub..." && \
        curl -fL -o /app/terminal64.exe "https://githubusercontent.com"; \
    fi && \
    cp /app/terminal64.exe "/root/.wine/drive_c/Program Files/MetaTrader 5/terminal64.exe" && \
    cp /app/servers.dat "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat" && \
    chmod +x /app/start.sh

CMD ["/app/start.sh"]
