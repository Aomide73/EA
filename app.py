import os
import json
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, time
from flask import Flask, jsonify

app = Flask(__name__)

# --- CONFIGURATIONS & HARDCODED SAFETY LOCKS ---
DB_FILE = "ea_intelligence.json"
ALLOWED_SYMBOLS = ["XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SESSION_START = time(00, 0)
SESSION_END = time(18, 0)

# --- ACCOUNT INTEGRATION CREDENTIALS ---
ACCOUNT_ID = os.environ.get("MT5_ACCOUNT_ID", "5957112")
PASSWORD = os.environ.get("MT5_PASSWORD", "#Famsidd7")
SERVER = os.environ.get("MT5_SERVER", "Headway-Demo")

def init_database():
    if not os.path.exists(DB_FILE):
        default_state = {
            "deployment_date": datetime.utcnow().strftime("%Y-%m-%d"),
            "active_strategy_extensions": [],
            "predictions_log": []
        }
        try:
            with open(DB_FILE, "w") as f:
                json.dump(default_state, f, indent=4)
        except Exception:
            pass

def log_prediction(symbol, action, entry, sl, tp, rationale):
    init_database()
    try:
        if os.path.exists(DB_FILE):
            with open(DB_FILE, "r") as f:
                db = json.load(f)
        else:
            db = {"predictions_log": []}
    except Exception:
        db = {"predictions_log": []}
        
    if "predictions_log" not in db:
        db["predictions_log"] = []
        
    db["predictions_log"].append({
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "symbol": symbol, "action": action, "entry": entry, "sl": sl, "tp": tp,
        "rationale": rationale, "evaluated": False, "is_correct": False
    })
    try:
        with open(DB_FILE, "w") as f:
            json.dump(db, f, indent=4)
    except Exception:
        pass

def is_market_open():
    now = datetime.utcnow()
    day_number = now.weekday()
    if day_number == 5 or day_number == 6:
        return False
    current_time = now.time()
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
    if not is_market_open():
        return jsonify({
            "status": "blocked", 
            "reason": "Outside designated 8am-6pm window or it is the Weekend. Capital protection rule active."
        }), 200

    execution_results = {}

    for symbol in ALLOWED_SYMBOLS:
        try:
            ticker_map = {
                "XAUUSD": "GC=F",      
                "GBPUSD": "GBPUSD=X",  
                "EURUSD": "EURUSD=X",  
                "AUDUSD": "AUDUSDT=X"  
            }
            yf_symbol = ticker_map[symbol]
            
            ticker = yf.Ticker(yf_symbol)
            df = ticker.history(interval="15m", period="1d")
            
            if df is None or df.empty:
                execution_results[symbol] = "Error: Not enough market data returned from feed."
                continue

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
                
            # DEFENSIVE SAFETY CHECK: Verify we have enough data points to do index extraction safely
            if len(df) < 10:
                execution_results[symbol] = f"Error: DataFrame rows ({len(df)}) insufficient for processing."
                continue
                
            highs = df['High'].tolist()
            lows = df['Low'].tolist()
            closes = df['Close'].tolist()
            
            # Additional bounds check before processing
            if len(highs) < 6 or len(lows) < 6 or len(closes) < 2:
                execution_results[symbol] = "Error: Converted history listing arrays are truncated."
                continue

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
                
                log_prediction(symbol, "BUY", entry_price, stop_loss, take_profit, "True Forex Bullish FVG Setup")
                trade_result = send_free_cloud_trade(symbol, "BUY", entry_price, stop_loss, take_profit)
                execution_results[symbol] = {"signal": "BUY", "entry": entry_price, "broker_response": trade_result}
                continue

            # --- SMC BEARISH FVG CHECK ---
            elif high_1 < low_3:
                stop_loss = swing_high + protection_buffer
                take_profit = entry_price - ((stop_loss - entry_price) * 2)
                
                log_prediction(symbol, "SELL", entry_price, stop_loss, take_profit, "True Forex Bearish FVG Setup")
                trade_result = send_free_cloud_trade(symbol, "SELL", entry_price, stop_loss, take_profit)
                execution_results[symbol] = {"signal": "SELL", "entry": entry_price, "broker_response": trade_result}
                continue
                
            else:
                execution_results[symbol] = "Consolidating: No active FVG structures detected."

        except Exception as server_error:
            execution_results[symbol] = f"Structure calculation matrix fault: {str(server_error)}"

    return jsonify({
        "status": "scan_complete",
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "portfolio_summary": execution_results
    }), 200

if __name__ == "__main__":
    init_database()
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
