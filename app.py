import os
import json
import requests
from datetime import datetime, time, timedelta
from flask import Flask, request, jsonify

app = Flask(__name__)

# --- CONFIGURATIONS & HARDCODED SAFETY LOCKS ---
DB_FILE = "ea_intelligence.json"
ALLOWED_SYMBOLS = ["XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)
MAX_RISK_PERCENT = 35.0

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
    Natively compiles candlestick historical streams inside the cloud.
    Identifies true 3-candle Fair Value Gaps and 5-bar structural swing arrays.
    """
    if not is_within_trading_window():
        return jsonify({
            "status": "blocked", 
            "reason": "Outside designated 8am-6pm window. Capital protection rule active."
        }), 200

    execution_results = {}

    for symbol in ALLOWED_SYMBOLS:
        try:
            # Map structural tokens to institutional spot market tickers
            ticker_map = {
                "XAUUSD": "PAXGUSDT",
                "GBPUSD": "GBPUSDT",
                "EURUSD": "EURUSDT",
                "AUDUSD": "AUDUSDT"
            }
            binance_symbol = ticker_map[symbol]
            
            # Fetch official 15-Minute Candlestick historical loops (Limit to last 10 candles)
            url = f"https://binance.com{binance_symbol}&interval=15m&limit=10"
            klines = requests.get(url, timeout=5).json()
            
            # Structure candlestick arrays: [Time, Open, High, Low, Close, Volume]
            highs = [float(k[2]) for k in klines]
            lows = [float(k[3]) for k in klines]
            closes = [float(k[4]) for k in klines]
            
            # Identify lookback indexing keys matching your exact verified strategy rules
            # Candle index [-1] is active, [-2] is candle 1, [-3] is candle 2, [-4] is candle 3
            low_1  = lows[-2]
            high_3 = highs[-4]
            high_1 = highs[-2]
            low_3  = lows[-4]
            
            # Derive 5-bar structural swing low/high metrics for External Range targets
            swing_low = min(lows[-6:-1])
            swing_high = max(highs[-6:-1])
            
            # Calculate currency pip factor dimensions
            is_jpy = "JPY" in symbol
            pip_unit = 0.01 if is_jpy else 0.0001
            if symbol == "XAUUSD":
                pip_unit = 0.1
                
            protection_buffer = 2 * pip_unit
            entry_price = float(closes[-2]) # Lock entries directly on candle confirmations

            # --- SMC RULE CHECK 1: TEST BULLISH IRL MODEL (FAIR VALUE GAP) ---
            if low_1 > high_3:
                stop_loss = swing_low - protection_buffer
                take_profit = entry_price + ((entry_price - stop_loss) * 2) # Strict 1:2 RR Rule
                
                log_prediction(symbol, "BUY", entry_price, stop_loss, take_profit, "Cloud Native Bullish FVG Setup Close")
                trade_result = send_free_cloud_trade(symbol, "BUY", entry_price, stop_loss, take_profit)
                execution_results[symbol] = {"signal": "BUY", "entry": entry_price, "broker_response": trade_result}
                continue

            # --- SMC RULE CHECK 2: TEST BEARISH IRL MODEL (FAIR VALUE GAP) ---
            elif high_1 < low_3:
                stop_loss = swing_high + protection_buffer
                take_profit = entry_price - ((stop_loss - entry_price) * 2) # Strict 1:2 RR Rule
                
                log_prediction(symbol, "SELL", entry_price, stop_loss, take_profit, "Cloud Native Bearish FVG Setup Close")
                trade_result = send_free_cloud_trade(symbol, "SELL", entry_price, stop_loss, take_profit)
                execution_results[symbol] = {"signal": "SELL", "entry": entry_price, "broker_response": trade_result}
                continue
                
            else:
                execution_results[symbol] = "Consolidating: No active FVG structures detected on 15m layer."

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
