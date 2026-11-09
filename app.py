rimport os
import json
import requests
import time
import threading
from datetime import datetime, time as dt_time
from flask import Flask, jsonify

app = Flask(__name__)

# --- CONFIGURATIONS & HARDCODED SAFETY LOCKS ---
DB_FILE = "ea_intelligence.json"
ALLOWED_SYMBOLS = ["XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SESSION_START = dt_time(8, 0)
SESSION_END = dt_time(18, 0)

# --- ACCOUNT INTEGRATION CREDENTIALS ---
ACCOUNT_ID = os.environ.get("MT5_ACCOUNT_ID", "5957112")
PASSWORD = os.environ.get("MT5_PASSWORD", "#Famsidd7")
SERVER = os.environ.get("MT5_SERVER", "Headway-Demo")

# Global variable to store latest scan results for the dashboard
latest_results = {"status": "initialized", "last_scan": "Never"}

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
    try:
        with open(DB_FILE, "r") as f:
            db = json.load(f)
    except Exception:
        db = {"predictions_log": []}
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

def run_market_scanner():
    """Background engine that loops cleanly every 15 minutes."""
    global latest_results
    init_database()
    print("Background EA Scanner Engine Started.")
    
    while True:
        if not is_within_trading_window():
            latest_results = {
                "status": "blocked", 
                "reason": "Outside designated 8am-6pm window. Capital protection rule active.",
                "last_scan": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            }
            # Sleep 5 minutes and check window again
            time.sleep(300)
            continue

        execution_results = {}

        for symbol in ALLOWED_SYMBOLS:
            try:
                ticker_map = {
                    "XAUUSD": "PAXGUSDT",
                    "GBPUSD": "GBPUSDT",
                    "EURUSD": "EURUSDT",
                    "AUDUSD": "AUDUSDT"
                }
                binance_symbol = ticker_map[symbol]
                
                # FIXED: Correct public Binance API endpoint path
                url = f"https://binance.com{binance_symbol}&interval=15m&limit=10"
                klines = requests.get(url, timeout=5).json()
                
                highs = [float(k[2]) for k in klines]
                lows = [float(k[3]) for k in klines]
                closes = [float(k[4]) for k in klines]
                
                low_1  = lows[-2]
                high_3 = highs[-4]
                high_1 = highs[-2]
                low_3  = lows[-4]
                
                swing_low = min(lows[-6:-1])
                swing_high = max(highs[-6:-1])
                
                pip_unit = 0.1 if symbol == "XAUUSD" else 0.0001
                protection_buffer = 2 * pip_unit
                entry_price = float(closes[-2])

                # --- SMC BULLISH FVG CHECK ---
                if low_1 > high_3:
                    stop_loss = swing_low - protection_buffer
                    take_profit = entry_price + ((entry_price - stop_loss) * 2)
                    
                    log_prediction(symbol, "BUY", entry_price, stop_loss, take_profit, "Bullish FVG Setup")
                    trade_result = send_free_cloud_trade(symbol, "BUY", entry_price, stop_loss, take_profit)
                    execution_results[symbol] = {"signal": "BUY", "entry": entry_price, "broker_response": trade_result}

                # --- SMC BEARISH FVG CHECK ---
                elif high_1 < low_3:
                    stop_loss = swing_high + protection_buffer
                    take_profit = entry_price - ((stop_loss - entry_price) * 2)
                    
                    log_prediction(symbol, "SELL", entry_price, stop_loss, take_profit, "Bearish FVG Setup")
                    trade_result = send_free_cloud_trade(symbol, "SELL", entry_price, stop_loss, take_profit)
                    execution_results[symbol] = {"signal": "SELL", "entry": entry_price, "broker_response": trade_result}
                    
                else:
                    execution_results[symbol] = "Consolidating: No active FVG structures detected."

            except Exception as server_error:
                execution_results[symbol] = f"Calculation fault: {str(server_error)}"

        latest_results = {
            "status": "scan_complete",
            "last_scan": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            "portfolio_summary": execution_results
        }
        
        print(f"Scan complete at {latest_results['last_scan']}. Waiting 15 minutes...")
        time.sleep(900) # Wait exactly 15 minutes before running again

# Web endpoint to easily check the bot's health or look at logs via your browser
@app.route("/", methods=["GET"])
def home_dashboard():
    return jsonify(latest_results), 200

if __name__ == "__main__":
    # Start the 15-minute scanning engine on a separate background thread
    scanner_thread = threading.Thread(target=run_market_scanner, daemon=True)
    scanner_thread.start()
    
    # Let Flask/Gunicorn bind to the web port so Railway health checks don't crash
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
