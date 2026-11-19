import os
import threading
import time as time_module
from datetime import datetime, time, timezone
from flask import Flask, jsonify, request
from mt5linux import MetaTrader5

app = Flask(__name__)

# --- CONFIGURATIONS & SAFETY LOCKS ---
BASE_SYMBOLS = ["BTCUSD", "XAUUSD", "GBPUSD", "EURUSD", "AUDUSD"]
SYMBOL_SUFFIX = os.environ.get("SYMBOL_SUFFIX", "")
SESSION_START = time(8, 0)
SESSION_END = time(18, 0)
MAGIC_NUMBER = 202601

ACCOUNT_ID = int(os.environ.get("MT5_ACCOUNT_ID", "0"))
PASSWORD = os.environ.get("MT5_PASSWORD", "")
SERVER = os.environ.get("MT5_SERVER", os.environ.get("MTS_SERVER", "Headway-Demo"))
API_SECRET = os.environ.get("API_SECRET", "change-me-in-railway")
MT5_PATH = "C:\\Program Files\\MetaTrader 5\\terminal64.exe"

scan_lock = threading.Lock()


def get_mt5():
    """Creates an RPC connection to the local mt5linux bridge."""
    mt5 = MetaTrader5(host="127.0.0.1", port=18812)
    mt5._MetaTrader5__conn._config["sync_request_timeout"] = 120
    return mt5



def close_mt5(mt5):
    """Safely closes RPyC socket without killing the MT5 terminal."""
    if mt5 is None:
        return
    try:
        if hasattr(mt5, "_MetaTrader5__conn") and mt5._MetaTrader5__conn:
            mt5._MetaTrader5__conn.close()
    except Exception:
        pass

    try:
        if hasattr(mt5, "_MetaTrader5__conn") and mt5._MetaTrader5__conn:
            mt5._MetaTrader5__conn.close()
    except Exception:
        pass


def log_trade_to_console(symbol, action, entry, sl, tp, rationale):
    """Logs trade signals directly to Railway Deploy Logs."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    print(
        f"[{now_str} UTC] [{symbol}] SIGNAL: {action} | "
        f"Entry: {round(float(entry), 5)} | SL: {round(float(sl), 5)} | "
        f"TP: {round(float(tp), 5)} | Rationale: {rationale}",
        flush=True
    )


def is_market_open():
    """Checks if current UTC time is within Monday-Friday 08:00-18:00 UTC."""
    now = datetime.now(timezone.utc)
    if now.weekday() in (5, 6):
        return False
    return SESSION_START <= now.time() <= SESSION_END


def has_open_position(mt5, broker_symbol):
    """Checks if the EA already has an open trade on this symbol."""
    positions = mt5.positions_get(symbol=broker_symbol)
    if positions:
        for pos in positions:
            if pos.magic == MAGIC_NUMBER:
                return True
    return False


def send_headway_mt5_trade(mt5, broker_symbol, action, sl, tp):
    """Sends a market order to MT5 using supported broker filling modes."""
    mt5.symbol_select(broker_symbol, True)
    sym_info = mt5.symbol_info(broker_symbol)
    tick = mt5.symbol_info_tick(broker_symbol)

    if not sym_info or not tick:
        return {"success": False, "error": f"No live symbol/tick data for {broker_symbol}"}

    is_buy = action.upper() == "BUY"
    order_type = mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL
    price = float(tick.ask) if is_buy else float(tick.bid)
    digits = sym_info.digits
    volume = max(0.01, float(sym_info.volume_min))

    base_request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": broker_symbol,
        "volume": volume,
        "type": order_type,
        "price": round(price, digits),
        "sl": round(float(sl), digits),
        "tp": round(float(tp), digits),
        "deviation": 30,
        "magic": MAGIC_NUMBER,
        "comment": "Railway SMC EA",
        "type_time": mt5.ORDER_TIME_GTC,
    }

    for filling in (mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_RETURN):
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

        if result.retcode != 10030:
            return {
                "success": False,
                "retcode": result.retcode,
                "comment": result.comment
            }

    return {"success": False, "error": f"Order rejected by MT5: {mt5.last_error()}"}


def background_scan_and_trade():
    """Scans all configured symbols on M15 for BOS + FVG setups and executes trades."""
    if not scan_lock.acquire(blocking=False):
        print("Scan already in progress, skipping overlapping run.", flush=True)
        return

    mt5 = None
    try:
        print(f"--- SMC Scan Started at {datetime.now(timezone.utc)} ---", flush=True)
        mt5 = get_mt5()

        if not mt5.initialize(path=MT5_PATH, login=ACCOUNT_ID, password=PASSWORD, server=SERVER, timeout=60000):

            print(f"MT5 Login Failed: {mt5.last_error()}", flush=True)
            return

        for base_symbol in BASE_SYMBOLS:
            broker_symbol = f"{base_symbol}{SYMBOL_SUFFIX}"
            try:
                if not mt5.symbol_select(broker_symbol, True):
                    print(f"[{broker_symbol}] Symbol not found on broker.", flush=True)
                    continue

                if has_open_position(mt5, broker_symbol):
                    print(f"[{broker_symbol}] Active EA position already open. Skipping.", flush=True)
                    continue

                rates = mt5.copy_rates_from_pos(broker_symbol, mt5.TIMEFRAME_M15, 0, 30)
                if rates is None or len(rates) < 25:
                    print(f"[{broker_symbol}] Insufficient M15 candles.", flush=True)
                    continue

                # Candle tuple indices: 2=high, 3=low, 4=close
                highs = [float(candle[2]) for candle in rates]
                lows = [float(candle[3]) for candle in rates]
                closes = [float(candle[4]) for candle in rates]

                # Prior swing structure (excluding the last 5 candles)
                strong_swing_high = max(highs[-20:-5])
                strong_swing_low = min(lows[-20:-5])

                # Recent Break of Structure within the last 4 closed candles
                recent_bos_bullish = any(c > strong_swing_high for c in closes[-5:-1])
                recent_bos_bearish = any(c < strong_swing_low for c in closes[-5:-1])

                # Fair Value Gap on the most recently closed 3-candle sequence (-4, -3, -2)
                fvg_bullish = lows[-2] > highs[-4]
                fvg_bearish = highs[-2] < lows[-4]

                sym_info = mt5.symbol_info(broker_symbol)
                protection_buffer = 25 * sym_info.point
                entry_price = closes[-2]

                if fvg_bullish and recent_bos_bullish:
                    sl = min(lows[-5:-1]) - protection_buffer
                    risk = entry_price - sl
                    if risk > 0:
                        tp = entry_price + (risk * 2)
                        log_trade_to_console(broker_symbol, "BUY", entry_price, sl, tp, "SMC Bullish BOS + FVG")
                        res = send_headway_mt5_trade(mt5, broker_symbol, "BUY", sl, tp)
                        print(f"[{broker_symbol}] BUY Execution: {res}", flush=True)

                elif fvg_bearish and recent_bos_bearish:
                    sl = max(highs[-5:-1]) + protection_buffer
                    risk = sl - entry_price
                    if risk > 0:
                        tp = entry_price - (risk * 2)
                        log_trade_to_console(broker_symbol, "SELL", entry_price, sl, tp, "SMC Bearish BOS + FVG")
                        res = send_headway_mt5_trade(mt5, broker_symbol, "SELL", sl, tp)
                        print(f"[{broker_symbol}] SELL Execution: {res}", flush=True)
                else:
                    print(f"[{broker_symbol}] No synchronized BOS + FVG setup.", flush=True)

            except Exception as e:
                print(f"[{broker_symbol}] Scan Error: {e}", flush=True)

        print("--- SMC Scan Concluded ---", flush=True)
    except Exception as e:
        print(f"Bridge connection failed: {e}", flush=True)
    finally:
        close_mt5(mt5)
        scan_lock.release()


def auto_scheduler_loop():
    """Aligns scans with M15 candle closes (:00, :15, :30, :45 UTC)."""
    time_module.sleep(35)
    while True:
        now = datetime.now(timezone.utc)
        seconds_past_quarter = (now.minute % 15) * 60 + now.second
        sleep_seconds = (900 - seconds_past_quarter) + 5
        time_module.sleep(sleep_seconds)

        if is_market_open():
            background_scan_and_trade()
        else:
            print(f"[{datetime.now(timezone.utc)}] Outside trading window (08:00-18:00 UTC) or weekend.", flush=True)


threading.Thread(target=auto_scheduler_loop, daemon=True).start()


def is_authorized():
    """Validates API key passed via query string (?key=...) or X-API-Key header."""
    token = request.args.get("key") or request.headers.get("X-API-Key")
    return token == API_SECRET


@app.route("/", methods=["GET"])
def status():
    return jsonify({
        "status": "Headway MT5 Container Active",
        "market_open": is_market_open(),
        "utc_time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    }), 200


@app.route("/scan-all-pairs", methods=["GET", "POST"])
def auto_scan_all_pairs():
    if not is_authorized():
        return jsonify({"error": "Unauthorized"}), 401

    if not is_market_open():
        return jsonify({
            "status": "Blocked",
            "reason": "Outside trading hours (08:00-18:00 UTC) or weekend lock active."
        }), 200

    threading.Thread(target=background_scan_and_trade, daemon=True).start()
    return jsonify({
        "status": "Scan initiated",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    }), 200


@app.route("/force-trade", methods=["GET"])
def force_test_trade():
    if not is_authorized():
        return jsonify({"error": "Unauthorized"}), 401

    mt5 = None
    try:
        mt5 = get_mt5()
        if not mt5.initialize(path=MT5_PATH, login=ACCOUNT_ID, password=PASSWORD, server=SERVER, timeout=60000):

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

        log_trade_to_console(broker_symbol, "BUY", entry_price, stop_loss, take_profit, "Manual Force Test Trade")
        trade_result = send_headway_mt5_trade(mt5, broker_symbol, "BUY", stop_loss, take_profit)

        return jsonify({
            "forced_symbol": broker_symbol,
            "entry": entry_price,
            "sl": stop_loss,
            "tp": take_profit,
            "execution": trade_result
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 200
    finally:
        close_mt5(mt5)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
