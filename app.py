import os
import threading
from datetime import datetime, time, timezone
from flask import Flask, jsonify
from pymongo import MongoClient
from mt5linux import MetaTrader5

app = Flask(__name__)

# --- CONFIGURATIONS & SAFETY LOCKS ---
BASE_SYMBOLS = ["BTCUSD", "XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SYMBOL_SUFFIX = os.environ.get("SYMBOL_SUFFIX", "")  # e.g., "m" if broker uses EURUSDm
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)

ACCOUNT_ID = int(os.environ.get("MT5_ACCOUNT_ID", "0"))
PASSWORD = os.environ.get("MT5_PASSWORD", "")
SERVER = os.environ.get("MT5_SERVER", "Headway-Demo")
MONGO_URI = os.environ.get("MONGO_URI", "")


def get_mt5():
    """Creates a lazy RPC connection to the local mt5linux bridge."""
    return MetaTrader5(host="127.0.0.1", port=18812)


def get_db_collection():
    if MONGO_URI:
        try:
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
            return client["ea_intelligence_db"]["predictions_log"]
        except Exception as e:
            print(f"MongoDB connection error: {e}")
    return None


def log_prediction_to_cloud(symbol, action, entry, sl, tp, rationale):
    collection = get_db_collection()
    if collection is not None:
        try:
            collection.insert_one({
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "symbol": symbol,
                "action": action,
                "entry": round(float(entry), 5),
                "sl": round(float(sl), 5),
                "tp": round(float(tp), 5),
                "rationale": rationale
            })
            print(f"[{symbol}] Trade logged to MongoDB Cloud.")
        except Exception as e:
            print(f"[{symbol}] MongoDB write failed: {e}")


def is_market_open():
    now = datetime.now(timezone.utc)
    if now.weekday() in (5, 6):
        return False
    return SESSION_START <= now.time() <= SESSION_END


def send_headway_mt5_trade(mt5, broker_symbol, base_symbol, action, sl, tp):
    mt5.symbol_select(broker_symbol, True)
    tick = mt5.symbol_info_tick(broker_symbol)
    if not tick:
        return {"success": False, "error": f"No live tick data for {broker_symbol}"}

    is_buy = action.upper() == "BUY"
    order_type = mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL
    price = float(tick.ask) if is_buy else float(tick.bid)
    digits = 2 if base_symbol in ("XAUUSD", "BTCUSD") else 5

    base_request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": broker_symbol,
        "volume": 0.01,
        "type": order_type,
        "price": round(price, digits),
        "sl": round(float(sl), digits),
        "tp": round(float(tp), digits),
        "deviation": 25,
        "magic": 202601,
        "comment": "Railway SMC EA",
        "type_time": mt5.ORDER_TIME_GTC,
    }

    # Try IOC filling first, fallback to FOK if broker requires it
    for filling in (mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK):
        req = dict(base_request)
        req["type_filling"] = filling
        result = mt5.order_send(req)

        if result is None:
            continue

        if result.retcode == mt5.TRADE_RETCODE_DONE:
            return {
                "success": True,
                "order": result.order,
                "price": result.price,
                "comment": result.comment
            }

        # If error is not an unsupported filling mode, return the exact broker error
        if result.retcode != 10030:  # 10030 = TRADE_RETCODE_INVALID_FILL
            return {
                "success": False,
                "retcode": result.retcode,
                "comment": result.comment
            }

    return {"success": False, "error": f"Order rejected by MT5: {mt5.last_error()}"}


def background_scan_and_trade():
    print(f"--- SMC Scan Started at {datetime.now(timezone.utc)} ---")
    try:
        mt5 = get_mt5()
    except Exception as e:
        print(f"Bridge connection failed: {e}")
        return

    if not mt5.initialize(login=ACCOUNT_ID, password=PASSWORD, server=SERVER):
        print(f"MT5 Login Failed: {mt5.last_error()}")
        return

    for base_symbol in BASE_SYMBOLS:
        broker_symbol = f"{base_symbol}{SYMBOL_SUFFIX}"
        try:
            if not mt5.symbol_select(broker_symbol, True):
                print(f"[{broker_symbol}] Symbol not found on broker.")
                continue

            rates = mt5.copy_rates_from_pos(broker_symbol, mt5.TIMEFRAME_M15, 0, 25)
            if rates is None or len(rates) < 20:
                print(f"[{broker_symbol}] Insufficient MT5 candles.")
                continue

            # Tuple structure: (0:time, 1:open, 2:high, 3:low, 4:close, 5:tick_vol, 6:spread, 7:real_vol)
            highs = [float(r[2]) for r in rates]
            lows = [float(r[3]) for r in rates]
            closes = [float(r[4]) for r in rates]

            strong_swing_high = max(highs[-15:-2])
            strong_swing_low = min(lows[-15:-2])

            low_1, high_3 = lows[-2], highs[-4]
            high_1, low_3 = highs[-2], lows[-4]

            pip_unit = 1.0 if base_symbol == "BTCUSD" else (0.1 if base_symbol == "XAUUSD" else 0.0001)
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
                log_prediction_to_cloud(broker_symbol, "BUY", entry_price, sl, tp, "SMC Bullish Alignment")
                res = send_headway_mt5_trade(mt5, broker_symbol, base_symbol, "BUY", sl, tp)
                print(f"[{broker_symbol}] BUY Execution: {res}")

            elif fvg_bearish and (bos_bearish or choch_bearish):
                sl = strong_swing_high + protection_buffer
                tp = entry_price - ((sl - entry_price) * 2)
                log_prediction_to_cloud(broker_symbol, "SELL", entry_price, sl, tp, "SMC Bearish Alignment")
                res = send_headway_mt5_trade(mt5, broker_symbol, base_symbol, "SELL", sl, tp)
                print(f"[{broker_symbol}] SELL Execution: {res}")

            else:
                print(f"[{broker_symbol}] No synchronized BOS/CHOCH + FVG setup.")

        except Exception as e:
            print(f"[{broker_symbol}] Scan Error: {e}")

    print("--- SMC Scan Concluded ---")


@app.route("/", methods=["GET"])
def status():
    return jsonify({"status": "Headway MT5 Container Active"}), 200


@app.route("/scan-all-pairs", methods=["GET", "POST"])
def auto_scan_all_pairs():
    if not is_market_open():
        return jsonify({
            "status": "blocked",
            "reason": "Outside trading hours (08:00-18:00 UTC) or weekend lock active."
        }), 200

    threading.Thread(target=background_scan_and_trade, daemon=True).start()
    return jsonify({
        "status": "scan_initiated",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    }), 200


@app.route("/force-trade", methods=["GET"])
def force_test_trade():
    try:
        mt5 = get_mt5()
    except Exception as e:
        return jsonify({"success": False, "error": f"Bridge unreachable (MT5 still booting?): {e}"}), 200

    if not mt5.initialize(login=ACCOUNT_ID, password=PASSWORD, server=SERVER):
        return jsonify({"success": False, "error": f"MT5 Login Failed: {mt5.last_error()}"}), 200

    base_symbol = "BTCUSD"
    broker_symbol = f"{base_symbol}{SYMBOL_SUFFIX}"

    if not mt5.symbol_select(broker_symbol, True):
        return jsonify({"success": False, "error": f"Symbol {broker_symbol} not found on Headway"}), 200

    tick = mt5.symbol_info_tick(broker_symbol)
    if not tick:
        return jsonify({"success": False, "error": f"No live tick data for {broker_symbol}"}), 200

    entry_price = float(tick.ask)
    stop_loss = entry_price - 300.0
    take_profit = entry_price + 600.0

    log_prediction_to_cloud(broker_symbol, "BUY", entry_price, stop_loss, take_profit, "Manual Force Test Trade")
    trade_result = send_headway_mt5_trade(mt5, broker_symbol, base_symbol, "BUY", stop_loss, take_profit)

    return jsonify({
        "forced_symbol": broker_symbol,
        "entry": entry_price,
        "sl": stop_loss,
        "tp": take_profit,
        "execution": trade_result
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
