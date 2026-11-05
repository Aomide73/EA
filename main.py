import os
import datetime
import time
from flask import Flask, jsonify, request

app = Flask(__name__)

# --- CONFIGURATION & CREDENTIALS ---
ACCOUNT_ID = 5957112  # Your Headway Login Number
PASSWORD = "#Famsi7"  # Your Trader Password
SERVER = "Headway-Demo"  # Headway server

# --- INPUT PARAMETERS ---
INP_RISK_PERCENT = 2.0
INP_MAX_RISK_CEILING = 35.0
INP_BUFFER_PIPS = 2
INP_MAGIC_NUMBER = 888123

INP_TRADE_MON_TO_FRI_ONLY = True
INP_ENABLE_TIME_FILTER = True
INP_START_HOUR = 8
INP_END_HOUR = 18

SYMBOLS = ["EURUSD", "GBPUSD", "XAUUSD", "BTCUSD"]


@app.route("/", methods=["GET"])
def home():
  return jsonify({
      "status": "online",
      "message": "ChartTactix 24/7 Webhook Server is active on Railway!",
      "account": ACCOUNT_ID,
      "server": SERVER,
  })


@app.route("/webhook", methods=["POST"])
def receive_webhook():
  data = request.json
  if not data:
    return jsonify({"error": "No data provided"}), 400

  symbol = data.get("symbol", "EURUSD")
  action = data.get("action", "BUY")
  volume = data.get("volume", 0.01)

  print(
      f"[ChartTactix Cloud] Webhook Received -> Symbol: {symbol} | Action:"
      f" {action} | Volume: {volume}"
  )

  # Process your trade execution trigger here

  return (
      jsonify({
          "status": "success",
          "message": f"Successfully processed {action} for {symbol}",
      }),
      200,
  )


if __name__ == "__main__":
  port = int(os.environ.get("PORT", 8080))
  print(
      f"[ChartTactix EA] Starting 24/7 Webhook server for Account #{ACCOUNT_ID}"
      f" on port {port}..."
  )
  app.run(host="0.0.0.0", port=port)
import os
import datetime
import time
from flask import Flask, jsonify, request

app = Flask(__name__)

# --- CONFIGURATION & CREDENTIALS ---
ACCOUNT_ID = 5957112  # Your Headway Login Number
PASSWORD = "#Famsi7"  # Your Trader Password
SERVER = "Headway-Demo"  # Headway server

# --- INPUT PARAMETERS ---
INP_RISK_PERCENT = 2.0
INP_MAX_RISK_CEILING = 35.0
INP_BUFFER_PIPS = 2
INP_MAGIC_NUMBER = 888123

INP_TRADE_MON_TO_FRI_ONLY = True
INP_ENABLE_TIME_FILTER = True
INP_START_HOUR = 8
INP_END_HOUR = 18

SYMBOLS = ["EURUSD", "GBPUSD", "XAUUSD", "BTCUSD"]


@app.route("/", methods=["GET"])
def home():
  return jsonify({
      "status": "online",
      "message": "ChartTactix 24/7 Webhook Server is active on Railway!",
      "account": ACCOUNT_ID,
      "server": SERVER,
  })


@app.route("/webhook", methods=["POST"])
def receive_webhook():
  data = request.json
  if not data:
    return jsonify({"error": "No data provided"}), 400

  symbol = data.get("symbol", "EURUSD")
  action = data.get("action", "BUY")
  volume = data.get("volume", 0.01)

  print(
      f"[ChartTactix Cloud] Webhook Received -> Symbol: {symbol} | Action:"
      f" {action} | Volume: {volume}"
  )

  # Process your trade execution trigger here

  return (
      jsonify({
          "status": "success",
          "message": f"Successfully processed {action} for {symbol}",
      }),
      200,
  )


if __name__ == "__main__":
  port = int(os.environ.get("PORT", 8080))
  print(
      f"[ChartTactix EA] Starting 24/7 Webhook server for Account #{ACCOUNT_ID}"
      f" on port {port}..."
  )
  app.run(host="0.0.0.0", port=port)
  
