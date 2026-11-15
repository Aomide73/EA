FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
ENV DISPLAY=:99

# Install system dependencies, Wine, Xvfb, and Linux Python
RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    wine64 wine32 xvfb wget curl ca-certificates \
    python3 python3-pip && \
    rm -rf /var/lib/apt/lists/*

# Install Linux Python packages
WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# Download and install Windows Python 3.10 inside Wine
RUN wget -q https://python.org -O /tmp/python-installer.exe && \
    xvfb-run -a wine /tmp/python-installer.exe /quiet InstallAllUsers=1 PrependPath=1 TargetDir=C:\\Python310 && \
    rm /tmp/python-installer.exe

# Install MetaTrader5 and mt5linux inside Wine's Windows Python
RUN xvfb-run -a wine C:\\Python310\\python.exe -m pip install --no-cache-dir MetaTrader5 mt5linux

# Download and silently install MetaTrader 5
RUN wget -q https://mql5.com -O /tmp/mt5setup.exe && \
    xvfb-run -a wine /tmp/mt5setup.exe /auto && \
    sleep 15 && \
    rm /tmp/mt5setup.exe

# Copy your valid Headway servers.dat into MT5's Config folder
RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config"
COPY ["servers.dat", "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat"]

COPY . .
RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
