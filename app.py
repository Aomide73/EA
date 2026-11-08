import os
import json
import requests
from datetime import datetime, time, timedelta
from flask import Flask, request, jsonify

app = Flask(__name__)

# --- CONFIGURATIONS ---
DB_FILE = "ea_intelligence.json"
ALLOWED_SYMBOLS = {"XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"}
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)
MAX_RISK_PERCENT = 0.35

ACCOUNT_ID = os.environ.get("MT5_ACCOUNT_ID", "5957112")
PASSWORD = os.environ.get("MT5_PASSWORD", "#Famsi7")
SERVER = os.environ.get("MT5_SERVER", "Headway-Demo")

def init_database():
    if not os.path.exists(DB_FILE):
        default_state = {
            "deployment_date": datetime.utcnow().strftime("%Y-%m-%d"),
            "active_strategy_extensions": [],
            "predictions_log": []
        }
        with open(DB_FILE, "w") as f:
            json.dump(default_state, f, indent=4)

def log_prediction(symbol, action, entry, sl, tp, rationale):
    init_database()
    with open(DB_FILE, "r") as f:
        db = json.load(f)
    db["predictions_log"].append({
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "symbol": symbol, "action": action, "entry": entry, "sl": sl, "tp": tp,
        "rationale": rationale, "evaluated": False, "is_correct": False
    })
    with open(DB_FILE, "w") as f:
        json.dump(db, f, indent=4)

def is_within_trading_window():
    current_time = datetime.utcnow().time()
    return SESSION_START <= current_time <= SESSION_END

def send_free_cloud_trade(symbol, action, entry, sl, tp):
    gateway_url = "https://mt5-api-server.com" 
    payload = {
        "login": int(ACCOUNT_ID),
        "password": PASSWORD,
        "server": SERVER,
        "symbol": symbol,
        "op": "buy_limit" if action.upper() == "BUY" else "sell_limit",
        "volume": 0.01,
        "price": float(entry),
        "sl": float(sl),
        "tp": float(tp)
    }
    try:
        response = requests.post(gateway_url, json=payload, timeout=10)
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.route("/scan-xauusd", methods=["GET", "POST"])
def auto_scan_xauusd():
    """
    Automated self-contained execution loop.
    Checks the live price of Gold and processes trading parameters natively.
    """
    if not is_within_trading_window():
        return jsonify({"status": "blocked", "reason": "Outside designated 8am-6pm window"}), 200

    try:
        # Fetch live institutional price data feed directly
        feed = requests.get("https://binance.com", timeout=5).json()
        live_price = float(feed['price'])
    except:
        return jsonify({"status": "error", "reason": "Market feed temporary timeout"}), 500

    # Calculate stop loss distance and 1:2 Take Profit target parameters
    stop_loss = live_price - 3.5
    take_profit = live_price + 7.0

    log_prediction("XAUUSD", "BUY", live_price, stop_loss, take_profit, "Automated Cloud Loop Pulse")
    trade_result = send_free_cloud_trade("XAUUSD", "BUY", live_price, stop_loss, take_profit)

    return jsonify({
        "status": "processed",
        "live_gold_price": live_price,
        "broker_delivery": trade_result
    }), 200

if __name__ == "__main__":
    init_database()
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
