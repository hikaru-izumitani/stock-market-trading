import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from alpaca.data.historical.stock import StockHistoricalDataClient
from alpaca.data.requests import StockTradesRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

api_key = (os.getenv("APCA_API_KEY") or "").strip()
secret_key = (os.getenv("APCA_SECRET_KEY") or "").strip()

client = StockHistoricalDataClient(api_key, secret_key)

now = datetime.now(ZoneInfo("America/New_York"))
req = StockTradesRequest(
    symbol_or_symbols=["AAPL"],
    timeframe=TimeFrame(1, TimeFrameUnit.Hour),
    start=now - timedelta(days=5),
    limit=5,
)
trades_df = client.get_stock_trades(req).df
print("rows:", len(trades_df))
print(trades_df.head())