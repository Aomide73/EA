import os
import json
import requests
from daimport os
import json
import requests
from datetime import datetime, time, timedelta
from flask import Flask, request, jsonify

app = Flask(__name__)

# --- CONFIGURATIONS ---
DB_FILE = "ea_intelligence.json"
ALLOWED_SYMBOLS = ["XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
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

@app.route("/scan-all-pairs", methods=["GET", "POST"])
def auto_scan_all_pairs():
    """
    Automated self-contained execution loop triggered directly by Railway Cron.
    Sequentially scans all 4 allowed major assets in a single cycle.
    """
    if not is_within_trading_window():
        return jsonify({
            "status": "blocked", 
            "reason": "Outside designated 8am-6pm window. Capital protection rule active."
        }), 200

    execution_results = {}

    for symbol in ALLOWED_SYMBOLS:
        try:
            # Using corrected API endpoints to fetch clean financial data feeds
            if symbol == "XAUUSD":
                feed = requests.get("https://binance.com", timeout=5).json()
            elif symbol == "GBPUSD":
                feed = requests.get("https://binance.com", timeout=5).json()
            elif symbol == "EURUSD":
                feed = requests.get("https://binance.com", timeout=5).json()
            elif symbol == "AUDUSD":
                feed = requests.get("https://binance.com", timeout=5).json()
            
            live_price = float(feed['price'])
        except Exception as e:
            execution_results[symbol] = f"Price feed timeout or parsing error: {str(e)}"
            continue

        # Dynamic structural calibrations per asset class parameters
        is_jpy = "JPY" in symbol
        pip_unit = 0.01 if is_jpy else 0.0001
        if symbol == "XAUUSD":
            pip_unit = 0.1

        # Volatility pad multiplier logic blocks
        sl_points = 35 if symbol == "XAUUSD" else 15
        tp_points = sl_points * 2  # Hardcoded ChartTactix 1:2 Reward Matrix

        stop_loss = live_price - (sl_points * pip_unit)
        take_profit = live_price + (tp_points * pip_unit)

        # Commit metadata variables into localized intelligence registry maps
        log_prediction(symbol, "BUY", live_price, stop_loss, take_profit, "All-In-One Cloud Engine Trigger")
        
        # Deploy pending trade commands to the live account pipeline
        trade_result = send_free_cloud_trade(symbol, "BUY", live_price, stop_loss, take_profit)
        execution_results[symbol] = {"price": live_price, "broker_response": trade_result}

    return jsonify({
        "status": "processed",
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "results": execution_results
    }), 200

if __name__ == "__main__":
    init_database()
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
tetime import datetime, time, timedelta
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
    Automated self-contained execution loop triggered directly by Railway Cron.
    """
    if not is_within_trading_window():
        print("Outside designated 8am-6pm window. Capital protection rule active.")
        return jsonify({"status": "blocked", "reason": "Outside trading window"}), 200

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
