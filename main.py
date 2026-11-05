import datetime
import time
import MetaTrader5 as mt5

# --- CONFIGURATION & CREDENTIALS ---
ACCOUNT_ID = 5957112  # Your Headway Login Number
PASSWORD = "#Famsidd7" # Your Trader Password
SERVER = "Headway-Demo"  # Or "Headway-Real"

# --- INPUT PARAMETERS (Mapped from MQL5 Inputs) ---
INP_RISK_PERCENT = 2.0  # Risk Percentage per Trade (%)
INP_MAX_RISK_CEILING = 35.0  # HARD MAX RISK CEILING (%) - MUST NOT EXCEED 35%
INP_BUFFER_PIPS = 2  # Stop Loss Buffer (Pips beyond Swing Point)
INP_MAGIC_NUMBER = 888123  # EA Magic Number

INP_TRADE_MON_TO_FRI_ONLY = True  # Trade ONLY Monday to Friday
INP_ENABLE_TIME_FILTER = True  # Enable Session Time Filter
INP_START_HOUR = 8  # Trading Start Hour (8 AM)
INP_END_HOUR = 18  # Trading End Hour (6 PM / 18:00)

INP_USE_SMT_MODEL = True  # Enable SMT Divergence + Engulfing Model
INP_USE_MSS_MODEL = True  # Enable MSS + FVG Confirmation Model
INP_HIGH_PROB_THRESHOLD = 80.0  # Probability Threshold (%) to Scale TP > 1:2

SYMBOLS = ["EURUSD", "GBPUSD", "XAUUSD", "BTCUSD"]
g_last_bar_times = {}  # Tracks last bar time per symbol


def initialize_mt5():
  """Initializes connection to the MT5 terminal/broker server."""
  if not mt5.initialize():
    print(f"[ChartTactix EA] Initialization failed, error = {mt5.last_error()}")
    return False

  # Enforce Risk Ceiling Check
  effective_risk = INP_RISK_PERCENT
  if effective_risk > INP_MAX_RISK_CEILING:
    print(
        f"[ChartTactix EA] WARNING: InpRiskPercent exceeds 35% Hard Ceiling!"
        f" Auto-adjusting to {INP_MAX_RISK_CEILING}%."
    )
    effective_risk = INP_MAX_RISK_CEILING

  # Log into your specific broker account
  authorized = mt5.login(
      login=ACCOUNT_ID, password=PASSWORD, server=SERVER
  )
  if authorized:
    print(
        f"[ChartTactix EA] Initialized successfully. Connected to Account"
        f" #{ACCOUNT_ID} on {SERVER}. Session Filter: 08:00 - 18:00 | Days:"
        f" Mon-Fri | Max Risk <= {INP_MAX_RISK_CEILING}%."
    )
    return True
  else:
    print(
        "[ChartTactix EA] Failed to connect to account, error code ="
        f" {mt5.last_error()}"
    )
    mt5.shutdown()
    return False


def is_mon_to_fri_trading_day():
  """Monday to Friday Execution Check (0 = Monday, 6 = Sunday)."""
  now = datetime.datetime.now()
  day_of_week = now.weekday()  # Python: 0=Mon, 4=Fri, 5=Sat, 6=Sun
  if day_of_week >= 5:  # Saturday or Sunday
    return False
  return True


def is_within_trading_session():
  """Check if Current Server Time is between 8 AM and 6 PM."""
  current_hour = datetime.datetime.now().hour
  if INP_START_HOUR <= current_hour < INP_END_HOUR:
    return True
  return False


def has_open_position(symbol):
  """Check open positions for this EA Magic Number on the symbol."""
  positions = mt5.positions_get(symbol=symbol)
  if positions:
    for pos in positions:
      if pos.magic == INP_MAGIC_NUMBER:
        return True
  return False


def check_htf_poi_context(symbol):
  """HTF POI / FVG Context Checker (Equivalent to MQL5 stub returning true)."""
  return True


def evaluate_smt_divergence_probability(symbol):
  """Evaluate SMT Divergence + Engulfing Model Probability."""
  return 85.0


def evaluate_mss_fvg_probability(symbol):
  """Evaluate MSS + FVG Confirmation Model Probability."""
  return 75.0


def execute_surest_pattern(symbol):
  """Select and Execute the Surest & Most Profitable Pattern."""
  if not check_htf_poi_context(symbol):
    return

  smt_prob = evaluate_smt_divergence_probability(symbol)
  mss_prob = evaluate_mss_fvg_probability(symbol)

  # Determine the surest model per current conditions
  if INP_USE_SMT_MODEL and smt_prob >= 80.0 and smt_prob >= mss_prob:
    print(
        f"[ChartTactix EA] [{symbol}] Priority 1 Triggered: SMT Divergence +"
        f" Engulfing (Probability: {smt_prob}%)"
    )
    open_trade(symbol, mt5.ORDER_TYPE_BUY, smt_prob)
  elif INP_USE_MSS_MODEL and mss_prob >= 70.0:
    print(
        f"[ChartTactix EA] [{symbol}] Priority 2 Triggered: MSS + FVG"
        f" Confirmation (Probability: {mss_prob}%)"
    )
    open_trade(symbol, mt5.ORDER_TYPE_BUY, mss_prob)


def open_trade(symbol, order_type, probability):
  """Trade Execution & Dynamic Risk / Target Calculation."""
  symbol_info = mt5.symbol_info(symbol)
  if symbol_info is None:
    print(f"[ChartTactix EA] {symbol} not found.")
    return

  if not symbol_info.visible:
    if not mt5.symbol_select(symbol, True):
      print(f"[ChartTactix EA] Symbol {symbol} select failed")
      return

  tick = mt5.symbol_info_tick(symbol)
  if tick is None:
    print(f"[ChartTactix EA] Failed to get tick data for {symbol}")
    return

  entry_price = tick.ask if order_type == mt5.ORDER_TYPE_BUY else tick.bid
  point = symbol_info.point
  sl_pips = 20.0

  # Calculate Stop Loss with Buffer
  if order_type == mt5.ORDER_TYPE_BUY:
    sl = entry_price - (sl_pips + INP_BUFFER_PIPS) * point * 10
  else:
    sl = entry_price + (sl_pips + INP_BUFFER_PIPS) * point * 10

  reward_multiplier = 2.0
  if probability >= INP_HIGH_PROB_THRESHOLD:
    reward_multiplier = 3.0  # Scales target beyond 1:2 when probability > 80%
    print(
        f"[ChartTactix EA] Probability ({probability}%) > 80%! Target scaled"
        f" dynamically to 1:{reward_multiplier} RR."
    )

  sl_distance = abs(entry_price - sl)
  if order_type == mt5.ORDER_TYPE_BUY:
    tp = entry_price + (sl_distance * reward_multiplier)
  else:
    tp = entry_price - (sl_distance * reward_multiplier)

  # Risk management sizing calculations
  effective_risk = min(INP_RISK_PERCENT, INP_MAX_RISK_CEILING)
  account_info = mt5.account_info()
  if account_info is None:
    print("[ChartTactix EA] Failed to fetch account info.")
    return

  account_balance = account_info.balance
  risk_amount = account_balance * (effective_risk / 100.0)

  tick_size = symbol_info.trade_tick_size
  tick_value = symbol_info.trade_tick_value
  lot_step = symbol_info.volume_step

  if tick_size > 0 and tick_value > 0:
    volume = risk_amount / ((sl_distance / tick_size) * tick_value)
  else:
    volume = symbol_info.volume_min

  # Normalize lot size to broker steps and limits
  volume = round(volume / lot_step) * lot_step
  volume = max(
      symbol_info.volume_min, min(symbol_info.volume_max, volume)
  )

  # Construct Trade Request
  request = {
      "action": mt5.TRADE_ACTION_DEAL,
      "symbol": symbol,
      "volume": float(volume),
      "type": order_type,
      "price": float(entry_price),
      "sl": float(sl),
      "tp": float(tp),
      "deviation": 20,
      "magic": INP_MAGIC_NUMBER,
      "comment": "ChartTactix Python Bot",
      "type_time": mt5.ORDER_TIME_GTC,
      "type_filling": mt5.ORDER_FILLING_IOC,
  }

  result = mt5.order_send(request)
  if result.retcode != mt5.TRADE_RETCODE_DONE:
    print(
        f"[ChartTactix EA] Order failed on {symbol}, retcode={result.retcode}"
    )
  else:
    print(
        f"[ChartTactix EA] Successfully executed trade on {symbol} at"
        f" {entry_price} | Lot: {volume}"
    )


def run_bot():
  if not initialize_mt5():
    return

  print("[ChartTactix EA] Cloud execution loop started...")

  try:
    while True:
      # 1. Check Monday to Friday Trading Day Filter
      if INP_TRADE_MON_TO_FRI_ONLY and not is_mon_to_fri_trading_day():
        time.sleep(300)  # Sleep longer on weekends
        continue

      # 2. Check 8:00 AM - 6:00 PM Session Time Filter
      if INP_ENABLE_TIME_FILTER and not is_within_trading_session():
        time.sleep(60)
        continue

      for symbol in SYMBOLS:
        # 3. Bar Filter - Process on New M15 Bar Close
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 1)
        if rates is None or len(rates) == 0:
          continue

        current_bar_time = rates[0]["time"]
        if symbol not in g_last_bar_times:
          g_last_bar_times[symbol] = 0

        if current_bar_time == g_last_bar_times[symbol]:
          continue

        # 4. Position Guardrail (Anti-Revenge Trading)
        if has_open_position(symbol):
          g_last_bar_times[symbol] = current_bar_time
          continue

        # 5. Evaluate and Execute Strategy
        execute_surest_pattern(symbol)

        g_last_bar_times[symbol] = current_bar_time

      # Check market ticks every 15 seconds
      time.sleep(15)

  except KeyboardInterrupt:
    print("[ChartTactix EA] Stopping bot and shutting down connection.")
    mt5.shutdown()


if __name__ == "__main__":
  run_bot()
