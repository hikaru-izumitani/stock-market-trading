"""Project-wide settings: tickers, strategy parameters, and file locations.

Change the values here instead of editing the logic modules.
"""

from pathlib import Path

# Folder that holds this file (final_project/). Every path is built from it,
# so the program works no matter which directory it is started from (cron!).
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_FILE = BASE_DIR / "results.json"
ENV_FILE = BASE_DIR / ".env"

# 10 large, liquid, shortable US stocks spread across sectors,
# plus two recent IPOs (SPCX: Jun 2026, ANT: Nov 2026) as extras.
TICKERS = [
    "AAPL",  # Technology - Apple
    "MSFT",  # Technology - Microsoft
    "NVDA",  # Technology - NVIDIA
    "TSLA",  # Consumer discretionary - Tesla
    "JPM",   # Financials - JPMorgan Chase
    "XOM",   # Energy - ExxonMobil
    "JNJ",   # Health care - Johnson & Johnson
    "PG",    # Consumer staples - Procter & Gamble
    "KO",    # Consumer staples - Coca-Cola
    "WMT",   # Consumer staples / retail - Walmart
    "SPCX",  # Extra: SpaceX (IPO June 2026, ~6 months of history)
    "ANT",   # Extra: Anthropic (IPO November 2026, very short history)
]

# How far back to download when a ticker has no CSV file yet.
HISTORY_DAYS = 730  # about 2 years

# When updating an existing CSV, re-download this many days before the last
# saved date so that late corrections from the data provider overwrite old rows.
OVERLAP_DAYS = 5

# Strategy parameters
MEAN_REVERSION_WINDOW = 20      # days in the moving average
MEAN_REVERSION_BAND = 0.02      # buy 2% below / sell 2% above the average
SMA_SHORT_WINDOW = 20           # fast moving average
SMA_LONG_WINDOW = 50            # slow moving average
# RSI settings (RSI is used as a feature of the LightGBM strategy)
RSI_WINDOW = 14                 # Wilder's standard RSI length
RSI_OVERSOLD = 30               # buy below this RSI
RSI_OVERBOUGHT = 70             # sell above this RSI

# Machine-learning strategy (LightGBM)
ML_MIN_TRAIN_DAYS = 250         # trading days of history before the first prediction
ML_MIN_TRAIN_ROWS = 1000        # rows (all tickers together) needed to train
ML_RETRAIN_EVERY = 20           # retrain the model every 20 trading days (~1 month)
ML_BUY_THRESHOLD = 0.53         # buy when P(tomorrow up) is above this
ML_SELL_THRESHOLD = 0.47        # sell when P(tomorrow up) is below this

# Paper trading: number of shares per order.
ORDER_QTY = 1
