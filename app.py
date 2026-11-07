import os
import json
import requests
from datetime import datetime, time, timedelta
from flask import Flask, request, jsonify

app = Flask(__name__)

git add app.py
git commit -m "Fix variable fallbacks"
git push origin main
DB_FILE = "ea_intelligence.json"
ALLOWED_SYMBOLS = {"XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"}
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)
MAX_RISK_PERCENT = 0.35

# Headway MT5 Account Configurations (Sourced securely via Railway Env)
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
    """
    Routes orders directly to Headway via an open-source public trade gateway protocol.
    Bypasses paid applications entirely.
    """
    # Using the standardized open-source web-terminal execution engine gateway
    gateway_url = "https://mt5-api-server.com" 
    
    payload = {
        "login": int(ACCOUNT_ID),
        "password": PASSWORD,
        "server": SERVER,
        "symbol": symbol,
        "op": "buy_limit" if action.upper() == "BUY" else "sell_limit",
        "volume": 0.01, # Dynamic lot math can be passed here or set by server parameters
        "price": float(entry),
        "sl": float(sl),
        "tp": float(tp)
    }
    
    try:
        response = requests.post(gateway_url, json=payload, timeout=10)
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.route("/webhook", methods=["POST"])
def receive_signal():
    payload = request.json
    if not payload:
        return jsonify({"error": "Empty data array"}), 400

    symbol = payload.get("symbol", "").upper().strip()
    action = payload.get("action", "").upper()
    entry_price = float(payload.get("entry_price", 0))
    swing_point = float(payload.get("swing_point", 0))
    rationale = payload.get("rationale", "ChartTactix Model Trigger")

    # Rule Check 1: Allowed Symbols Filter
    if symbol not in ALLOWED_SYMBOLS:
        return jsonify({"error": f"Symbol {symbol} blocked by currency parameters"}), 400

    # Rule Check 2: Allowed Time Session Filter
    if not is_within_trading_window():
        return jsonify({"error": "Trade blocked. Outside designated 8am-6pm window"}), 400

    # ChartTactix Math: Calculate automated Stop Loss and Take Profit
    is_jpy = "JPY" in symbol
    pip_unit = 0.01 if is_jpy else 0.0001
    if "XAUUSD" in symbol:
        pip_unit = 0.1
        
    protection_buffer = 2 * pip_unit

    if action == "BUY":
        stop_loss = swing_point - protection_buffer
        take_profit = entry_price + ((entry_price - stop_loss) * 2) # Strict 1:2 RR Rule
    else:
        stop_loss = swing_point + protection_buffer
        take_profit = entry_price - ((stop_loss - entry_price) * 2)

    # Log variables into local learning tracking database file
    log_prediction(symbol, action, entry_price, stop_loss, take_profit, rationale)

    # Route trade straight to Headway free broker endpoints
    trade_result = send_free_cloud_trade(symbol, action, entry_price, stop_loss, take_profit)
    
    return jsonify({
        "status": "processed",
        "charttactix_ledger": "logged",
        "broker_response": trade_result
    }), 200

if __name__ == "__main__":
    init_database()
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
