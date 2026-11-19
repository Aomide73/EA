FROM --platform=linux/amd64 ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
ENV WINEDEBUG=-all

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    python3 -m mt5linux "C:\\Python310\\python.exe" --host 127.0.0.1 -p 18812 &
    wine wine64 xvfb xauth wget curl unzip ca-certificates \
    python3 python3-pip && \
    rm -rf /var/lib/apt/lists/* && \
    if [ ! -f /usr/bin/wine64 ] && [ -f /usr/lib/wine/wine64 ]; then ln -s /usr/lib/wine/wine64 /usr/local/bin/wine64; fi

WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# Install pure 64-bit Windows Python 3.10 Embeddable Zip (split URL so mobile clipboard cannot alter it)
RUN mkdir -p /root/.wine/drive_c/Python310 && \
    U1=$(printf "%s://%s.%s/%s/%s/%s/%s" "https" "www" "python.org" "ftp" "python" "3.10.11" "python-3.10.11-embed-amd64.zip") && \
    curl -fL "$U1" -o /tmp/py64.zip && \
    unzip -q /tmp/py64.zip -d /root/.wine/drive_c/Python310 && \
    rm /tmp/py64.zip && \
    sed -i 's/#import site/import site/' /root/.wine/drive_c/Python310/python310._pth

# Install pip, MetaTrader5, and mt5linux inside 64-bit Wine Python
RUN U2=$(printf "%s://%s.%s.%s/%s" "https" "bootstrap" "pypa" "io" "get-pip.py") && \
    curl -fL "$U2" -o /root/.wine/drive_c/Python310/get-pip.py && \
    xvfb-run -a wine64 C:\\Python310\\python.exe C:\\Python310\\get-pip.py --no-warn-script-location && \
    xvfb-run -a wine64 C:\\Python310\\python.exe -m pip install --no-cache-dir MetaTrader5 mt5linux==0.1.9

# Unpack 64-bit MetaTrader 5 and Headway servers.dat
RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config"
COPY ["terminal64.zip.*", "/tmp/"]
RUN cat /tmp/terminal64.zip.* > /tmp/terminal64.zip && rm -f /tmp/terminal64.zip.* && \
    unzip -q /tmp/terminal64.zip -d "/root/.wine/drive_c/Program Files/MetaTrader 5/" && \
    rm /tmp/terminal64.zip
COPY ["servers.dat", "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat"]

COPY . .
RUN chmod +x /app/start.sh

ENV DISPLAY=:99
CMD ["/app/start.sh"]
