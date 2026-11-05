FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
COPY main.py .

RUN pip3 install --no-cache-dir -r requirements.txt

EXPOSE 8080

CMD ["python3", "main.py"]
