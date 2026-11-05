FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive

RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y wget curl wine64 wine32 xvfb && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
COPY main.py .

ENV WINEPREFIX=/root/.wine
ENV WINEDEBUG=-all

RUN xvfb-run winecfg

# Download and install Windows Python inside Wine
RUN wget https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe -O /tmp/pyinstall.exe && \
    xvfb-run wine /tmp/pyinstall.exe /quiet TargetDir=C:\\Python310 InstallAllUsers=1 PrependPath=1 Include_pip=1

# Install MetaTrader5 and requests using Windows Python
RUN xvfb-run wine C:\\Python310\\python.exe -m pip install --upgrade pip && \
    xvfb-run wine C:\\Python310\\python.exe -m pip install MetaTrader5 requests

# Install MT5 Terminal
RUN wget https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe -O /tmp/mt5setup.exe && \
    xvfb-run wine /tmp/mt5setup.exe /silent

CMD ["xvfb-run", "wine", "C:\\Python310\\python.exe", "main.py"]
