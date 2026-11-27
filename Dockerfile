FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
ENV PORT=8080

# 1. Install base tools + WineHQ stable for Ubuntu 22.04 (jammy)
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

# 2. Install Windows embedded Python 3.10 + MetaTrader5 wheel into Wine drive_c
RUN mkdir -p /root/.wine/drive_c/Python310/Lib/site-packages && \
    wget --tries=10 --retry-connrefused --waitretry=3 --continue \
        https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip \
        -O /tmp/python-embed.zip && \
    unzip -q /tmp/python-embed.zip -d /root/.wine/drive_c/Python310 && \
    rm -f /tmp/python-embed.zip && \
    printf "python310.zip\n.\nLib\\site-packages\nimport site\n" > /root/.wine/drive_c/Python310/python310._pth && \
    pip3 download --only-binary=:all: --platform win_amd64 --python-version 3.10 \
        -d /tmp/win_wheels MetaTrader5 && \
    for whl in /tmp/win_wheels/*.whl; do \
        unzip -q -o "$whl" -d /root/.wine/drive_c/Python310/Lib/site-packages; \
    done && \
    rm -rf /tmp/win_wheels

WORKDIR /app

# 3. Install Linux Python dependencies and guard against broken mt5linux f-string syntax
COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir -r /app/requirements.txt && \
    python3 -c 'import pathlib, mt5linux; p = pathlib.Path(mt5linux.__file__).parent / "metatrader5.py"; txt = p.read_text(errors="replace"); p.write_text(txt)' 2>/dev/null || true

# 4. Copy app files and unpack MT5 terminal + servers.dat
COPY . /app

RUN mkdir -p "/root/.wine/drive_c/Program Files/MetaTrader 5/Config" && \
    if ls /app/terminal64.zip.* 1>/dev/null 2>&1; then \
        cat /app/terminal64.zip.* > /tmp/terminal64.zip && \
        unzip -q -o /tmp/terminal64.zip -d "/root/.wine/drive_c/Program Files/MetaTrader 5/" && \
        rm -f /tmp/terminal64.zip /app/terminal64.zip.*; \
    elif [ -f /app/terminal64.zip ]; then \
        unzip -q -o /app/terminal64.zip -d "/root/.wine/drive_c/Program Files/MetaTrader 5/" && \
        rm -f /app/terminal64.zip; \
    fi && \
    if [ -f /app/servers.dat ]; then \
        cp /app/servers.dat "/root/.wine/drive_c/Program Files/MetaTrader 5/Config/servers.dat"; \
    fi && \
    if [ ! -f "/root/.wine/drive_c/Program Files/MetaTrader 5/terminal64.exe" ]; then \
        found_exe=$(find "/root/.wine/drive_c/Program Files/MetaTrader 5" -maxdepth 3 -name "terminal64.exe" | head -n 1 || true); \
        if [ -n "$found_exe" ]; then \
            cp -rn "$(dirname "$found_exe")"/* "/root/.wine/drive_c/Program Files/MetaTrader 5/" || true; \
        fi; \
    fi && \
    ls -la "/root/.wine/drive_c/Program Files/MetaTrader 5/"

RUN chmod +x /app/start.sh

EXPOSE 8080

CMD ["/app/start.sh"]
