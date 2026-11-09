FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# LINE-BY-LINE CHECK: Expose dynamic environment port for Railway's proxy layer smoothly via shell form
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:$PORT app:app --workers 1 --threads 4"]
