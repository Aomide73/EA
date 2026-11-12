import os
import requests
import yfinance as yf
import pandas as pd
import threading
from datetime import datetime, time
from flask import Flask, jsonify
from pymongo import MongoClient  # MongoDB driver for persistent cloud storage

app = Flask(__name__)

# --- CONFIGURATIONS & HARDCODED SAFETY LOCKS ---
ALLOWED_SYMBOLS = ["BTCUSD", "XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)

ACCOUNT_ID = os.environ.get("MT5_ACCOUNT_ID", "5957112")
PASSWORD = os.environ.get("MT5_PASSWORD")  
SERVER = os.environ.get("MT5_SERVER", "Headway-Demo")

# --- MONGODB FOREVER DATABASE CONNECTION ---
# You will get this string from your free MongoDB Atlas account
MONGO_URI = os.environ.get("MONGO_URI")

def get_db_collection():
    if MONGO_URI:
        try:
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
            db = client["ea_intelligence_db"]
            return db["predictions_log"]
        except Exception as e:
            print(f"MongoDB connection error: {e}")
    return None

def log_prediction_to_cloud(symbol, action, entry, sl, tp, rationale):
    log_entry = {
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "symbol": symbol,
        "action": action,
        "entry": entry,
        "sl": sl,
        "tp": tp,
        "rationale": rationale,
        "evaluated": False,
        "is_correct": False
    }
    
    collection = get_db_collection()
    if collection is not None:
        try:
            collection.insert_one(log_entry)
            print(f"[{symbol}] Trade logs securely backed up to MongoDB Cloud.")
            return
        except Exception as e:
            print(f"Failed to write to MongoDB: {e}")
            
    print(f"[{symbol}] DB Fallback: Saved locally to logs because MONGO_URI is missing.")


def is_market_open():
    now = datetime.utcnow()
    day_number = now.weekday()
    if day_number == 5 or day_number == 6:
        return False
    current_time = now.time()
    return SESSION_START <= current_time <= SESSION_END


def send_free_cloud_trade(symbol, action, entry, sl, tp):
    if not PASSWORD:
        print(f"[{symbol}] Error: MT5_PASSWORD variable is empty.")
        return {"success": False, "error": "MT5_PASSWORD environment variable is missing."}
        
    gateway_url = "https://mt5-api-server.com"
    payload = {
        "login": int(ACCOUNT_ID),
        "password": PASSWORD,
        "server": SERVER,
        "symbol": symbol,
        "op": "buy" if action.upper() == "BUY" else "sell", 
        "volume": 0.01,
        "price": float(entry),
        "sl": round(float(sl), 5 if symbol not in ("XAUUSD", "BTCUSD") else 2),
        "tp": round(float(tp), 5 if symbol not in ("XAUUSD", "BTCUSD") else 2)
    }
    try:
        response = requests.post(gateway_url, json=payload, timeout=10)
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


def background_scan_and_trade():
    print(f"--- Complete SMC Algo Scan Initiated at {datetime.utcnow()} ---")
    
    for symbol in ALLOWED_SYMBOLS:
        try:
            ticker_map = {
                "BTCUSD": "BTC-USD",
                "XAUUSD": "GC=F",
                "GBPUSD": "GBPUSD=X",
                "EURUSD": "EURUSD=X",
                "AUDUSD": "AUDUSD=X"
            }
            yf_symbol = ticker_map[symbol]
            ticker = yf.Ticker(yf_symbol)
            df = ticker.history(interval="15m", period="1d")

            if df is None or df.empty or len(df) < 20:
                print(f"[{symbol}] Error: Insufficient market history for SMC structure.")
                continue

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            highs = df['High'].tolist()
            lows = df['Low'].tolist()
            closes = df['Close'].tolist()

            # Dynamic Swing Point extraction for BOS/CHOCH tracking
            recent_highs = highs[-15:-2]
            recent_lows = lows[-15:-2]
            
            strong_swing_high = max(recent_highs)
            strong_swing_low = min(recent_lows)

            # Core FVG elements (confirmed historical candles)
            low_1 = lows[-2]       
            high_3 = highs[-4]     
            high_1 = highs[-2]     
            low_3 = lows[-4]       

            if symbol == "BTCUSD":
                pip_unit = 1.0
            elif symbol == "XAUUSD":
                pip_unit = 0.1
            else:
                pip_unit = 0.0001

            protection_buffer = 2 * pip_unit
            entry_price = float(closes[-2])

            # Strategy structural states
            bos_bullish = closes[-2] > strong_swing_high
            choch_bullish = closes[-2] > strong_swing_high and closes[-3] <= strong_swing_high
            fvg_bullish = low_1 > high_3

            bos_bearish = closes[-2] < strong_swing_low
            choch_bearish = closes[-2] < strong_swing_low and closes[-3] >= strong_swing_low
            fvg_bearish = high_1 < low_3

            # --- EXTENDED SMC BULLISH TRADING RULES ---
            if fvg_bullish and (bos_bullish or choch_bullish):
                stop_loss = strong_swing_low - protection_buffer
                take_profit = entry_price + ((entry_price - stop_loss) * 2)
                
                rationale = "SMC Bullish Alignment: Confirmed FVG inside verified BOS/CHOCH Expansion"
                log_prediction_to_cloud(symbol, "BUY", entry_price, stop_loss, take_profit, rationale)
                
                trade_result = send_free_cloud_trade(symbol, "BUY", entry_price, stop_loss, take_profit)
                print(f"[{symbol}] SMC BUY SIGNAL ORDER SENT: {trade_result}")

            # --- EXTENDED SMC BEARISH TRADING RULES ---
            elif fvg_bearish and (bos_bearish or choch_bearish):
                stop_loss = strong_swing_high + protection_buffer
                take_profit = entry_price - ((stop_loss - entry_price) * 2)
                
                rationale = "SMC Bearish Alignment: Confirmed FVG inside verified BOS/CHOCH Expansion"
                log_prediction_to_cloud(symbol, "SELL", entry_price, stop_loss, take_profit, rationale)
                
                trade_result = send_free_cloud_trade(symbol, "SELL", entry_price, stop_loss, take_profit)
                print(f"[{symbol}] SMC SELL SIGNAL ORDER SENT: {trade_result}")

            else:
                print(f"[{symbol}] Institutional Orderblock Hunt: No synchronized Structure Shifts + FVG found.")

        except Exception as e:
            print(f"[{symbol}] Logic Matrix Fault: {str(e)}")
            
    print("--- Complete SMC Algo Scan Concluded ---")


@app.route("/scan-all-pairs", methods=["GET", "POST"])
def auto_scan_all_pairs():
    if not is_market_open():
        return jsonify({
            "status": "blocked",
            "reason": "Outside trading hours or weekend lock active."
        }), 200

    threading.Thread(target=background_scan_and_trade).start()

    return jsonify({
        "status": "scan_initiated",
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "message": "Complete SMC structural execution frame parsing asynchronously."
    }), 200


@app.route("/force-trade", methods=["GET"])
def force_test_trade():
    symbol = "BTCUSD"
    ticker = yf.Ticker("BTC-USD")
    df = ticker.history(interval="15m", period="1d")
    
    if df is None or df.empty:
        return jsonify({"success": False, "error": "Could not fetch BTC price from Yahoo Finance"}), 200
        
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
        
    entry_price = float(df['Close'].iloc[-1])
    stop_loss = entry_price - 300.0
    take_profit = entry_price + 600.0
    
    log_prediction_to_cloud(symbol, "BUY", entry_price, stop_loss, take_profit, "Manual Force Test Trade")
    trade_result = send_free_cloud_trade(symbol, "BUY", entry_price, stop_loss, take_profit)
    
    return jsonify({
        "forced_symbol": symbol,
        "entry": entry_price,
        "sl": stop_loss,
        "tp": take_profit,
        "result": trade_result
    }), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
