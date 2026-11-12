import os
import threading
from datetime import datetime, time
from flask import Flask, jsonify
from pymongo import MongoClient
from mt5linux import MetaTrader5

app = Flask(__name__)

mt5 = MetaTrader5(host="127.0.0.1", port=18812)

ALLOWED_SYMBOLS = ["BTCUSD", "XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)

ACCOUNT_ID = int(os.environ.get("MT5_ACCOUNT_ID", "0"))
PASSWORD = os.environ.get("MT5_PASSWORD")
SERVER = os.environ.get("MT5_SERVER", "Headway-Demo")
MONGO_URI = os.environ.get("MONGO_URI")

def get_db_collection():
    if MONGO_URI:
        try:
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
            return client["ea_intelligence_db"]["predictions_log"]
        except Exception as e:
            print(f"MongoDB error: {e}")
    return None

def log_prediction_to_cloud(symbol, action, entry, sl, tp, rationale):
    collection = get_db_collection()
    if collection is not None:
        try:
            collection.insert_one({
                "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "symbol": symbol,
                "action": action,
                "entry": entry,
                "sl": sl,
                "tp": tp,
                "rationale": rationale
            })
        except Exception as e:
            print(f"DB write failed: {e}")

def is_market_open():
    now = datetime.utcnow()
    if now.weekday() in (5, 6):
        return False
    return SESSION_START <= now.time() <= SESSION_END

def send_headway_mt5_trade(symbol, action, sl, tp):
    mt5.symbol_select(symbol, True)
    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        return {"success": False, "error": f"No tick data for {symbol}"}

    is_buy = action.upper() == "BUY"
    order_type = mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL
    price = tick.ask if is_buy else tick.bid
    digits = 2 if symbol in ("XAUUSD", "BTCUSD") else 5

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": 0.01,
        "type": order_type,
        "price": round(price, digits),
        "sl": round(float(sl), digits),
        "tp": round(float(tp), digits),
        "deviation": 20,
        "magic": 202601,
        "comment": "Railway SMC EA",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    result = mt5.order_send(request)
    return {"success": result.retcode == mt5.TRADE_RETCODE_DONE, "code": result.retcode, "comment": result.comment}

def background_scan_and_trade():
    if not mt5.initialize(login=ACCOUNT_ID, password=PASSWORD, server=SERVER):
        print(f"MT5 Login Failed: {mt5.last_error()}")
        return

    for symbol in ALLOWED_SYMBOLS:
        try:
            mt5.symbol_select(symbol, True)
            rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 25)
            if rates is None or len(rates) < 20:
                print(f"[{symbol}] Insufficient MT5 candles.")
                continue

            # Tuple structure: (time, open, high, low, close, tick_volume, spread, real_volume)
            highs = [float(r[2]) for r in rates]
            lows = [float(r[3]) for r in rates]
            closes = [float(r[4]) for r in rates]

            strong_swing_high = max(highs[-15:-2])
            strong_swing_low = min(lows[-15:-2])

            low_1, high_3 = lows[-2], highs[-4]
            high_1, low_3 = highs[-2], lows[-4]

            pip_unit = 1.0 if symbol == "BTCUSD" else (0.1 if symbol == "XAUUSD" else 0.0001)
            protection_buffer = 2 * pip_unit
            entry_price = closes[-2]

            bos_bullish = closes[-2] > strong_swing_high
            choch_bullish = closes[-2] > strong_swing_high and closes[-3] <= strong_swing_high
            fvg_bullish = low_1 > high_3

            bos_bearish = closes[-2] < strong_swing_low
            choch_bearish = closes[-2] < strong_swing_low and closes[-3] >= strong_swing_low
            fvg_bearish = high_1 < low_3

            if fvg_bullish and (bos_bullish or choch_bullish):
                sl = strong_swing_low - protection_buffer
                tp = entry_price + ((entry_price - sl) * 2)
                log_prediction_to_cloud(symbol, "BUY", entry_price, sl, tp, "SMC Bullish Alignment")
                res = send_headway_mt5_trade(symbol, "BUY", sl, tp)
                print(f"[{symbol}] BUY Result: {res}")

            elif fvg_bearish and (bos_bearish or choch_bearish):
                sl = strong_swing_high + protection_buffer
                tp = entry_price - ((sl - entry_price) * 2)
                log_prediction_to_cloud(symbol, "SELL", entry_price, sl, tp, "SMC Bearish Alignment")
                res = send_headway_mt5_trade(symbol, "SELL", sl, tp)
                print(f"[{symbol}] SELL Result: {res}")

        except Exception as e:
            print(f"[{symbol}] Error: {e}")

@app.route("/", methods=["GET"])
def status():
    return jsonify({"status": "Headway MT5 Container Active"}), 200

@app.route("/scan-all-pairs", methods=["GET", "POST"])
def auto_scan_all_pairs():
    if not is_market_open():
        return jsonify({"status": "blocked", "reason": "Outside trading hours."}), 200
    threading.Thread(target=background_scan_and_trade).start()
    return jsonify({"status": "scan_initiated"}), 200

@app.route("/force-trade", methods=["GET"])
def force_test_trade():
    if not mt5.initialize(login=ACCOUNT_ID, password=PASSWORD, server=SERVER):
        return jsonify({"success": False, "error": f"MT5 Login Failed: {mt5.last_error()}"}), 200

    symbol = "BTCUSD"
    mt5.symbol_select(symbol, True)
    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        return jsonify({"success": False, "error": "Could not fetch live BTCUSD tick from Headway"}), 200

    entry_price = float(tick.ask)
    stop_loss = entry_price - 300.0
    take_profit = entry_price + 600.0

    log_prediction_to_cloud(symbol, "BUY", entry_price, stop_loss, take_profit, "Manual Force Test Trade")
    trade_result = send_headway_mt5_trade(symbol, "BUY", stop_loss, take_profit)

    return jsonify({
        "forced_symbol": symbol,
        "entry": entry_price,
        "sl": stop_loss,
        "tp": take_profit,
        "execution": trade_result
    }), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
