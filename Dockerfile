FROM --platform=linux/amd64 ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
ENV DISPLAY=:99
ENV WINEDEBUG=-all

# Install Wine (both wrapper and 64-bit), Xvfb, unzip, and Linux Python
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    wine wine64 xvfb wget curl unzip ca-certificates \
    python3 python3-pip && \
    rm -rf /var/lib/apt/lists/* && \
    if [ ! -f /usr/bin/wine64 ] && [ -f /usr/lib/wine/wine64 ]; then ln -s /usr/lib/wine/wine64 /usr/local/bin/wine64; fi

WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# Install pure 64-bit Windows Python 3.10 Embeddable Zip
RUN mkdir -p /root/.wine/drive_c/Python310 && \
    PY_HOST="https://www.python.org" && \
    PY_PATH="/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip" && \
    wget -q "${PY_HOST}${PY_PATH}" -O /tmp/py64.zip && \
    unzip -q /tmp/py64.zip -d /root/.wine/drive_c/Python310 && \
    rm /tmp/py64.zip && \
    sed -i 's/#import site/import site/' /root/.wine/drive_c/Python310/python310._pth

# Install pip, MetaTrader5, and mt5linux inside 64-bit Wine Python
RUN PIP_HOST="https://bootstrap.pypa.io" && \
    PIP_PATH="/get-pip.py" && \
    wget -q "${PIP_HOST}${PIP_PATH}" -O /root/.wine/drive_c/Python310/get-pip.py && \
    xvfb-run -a wine64 C:\\Python310\\python.exe C:\\Python310\\get-pip.py --no-warn-script-location && \
    xvfb-run -a wine64 C:\\Python310\\python.exe -m pip install --no-cache-dir MetaTrader5 mt5linux

# Unpack 64-bit MetaTrader 5 and Headway servers.dat
RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config"
COPY ["terminal64.zip.*", "/tmp/"]
RUN cat /tmp/terminal64.zip.* > /tmp/terminal64.zip && rm -f /tmp/terminal64.zip.*
RUN unzip -q /tmp/terminal64.zip -d "/root/.wine/drive_c/Program Files/MetaTrader 5/" && \
    rm /tmp/terminal64.zip
COPY ["servers.dat", "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat"]

COPY . .
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
