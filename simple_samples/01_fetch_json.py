"""Sample 1: get daily prices from the Alpaca Market Data JSON API with `requests`.

Used in final_project/data_store.py -> fetch_bars()
Needs the keys in final_project/.env

References (for further study):
- requests Quickstart (GET, params, headers, .json()): https://requests.readthedocs.io/en/latest/user/quickstart/
- Alpaca API reference - Historical bars: https://docs.alpaca.markets/reference/stockbars
- Alpaca Market Data FAQ (IEX vs SIP, hosts): https://docs.alpaca.markets/us/docs/market-data-faq
- Python json module: https://docs.python.org/3/library/json.html
- python-dotenv (.env files): https://pypi.org/project/python-dotenv/
"""

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / "final_project" / ".env")
api_key = os.getenv("APCA_API_KEY_ID") or os.getenv("APCA_API_KEY")
secret_key = os.getenv("APCA_API_SECRET_KEY") or os.getenv("APCA_SECRET_KEY")

url = "https://data.alpaca.markets/v2/stocks/AAPL/bars"
headers = {"APCA-API-KEY-ID": api_key, "APCA-API-SECRET-KEY": secret_key}
params = {
    "timeframe": "1Day",       # one bar per trading day
    "start": "2026-12-01",
    "end": "2026-12-11",
    "feed": "iex",             # free feed for paper accounts
    "adjustment": "all",       # adjust for splits and dividends
}

response = requests.get(url, headers=headers, params=params, timeout=30)
print("HTTP status:", response.status_code)   # 200 = OK, 401 = bad keys
response.raise_for_status()

data = response.json()          # JSON text -> Python dict
print(json.dumps(data, indent=2)[:600], "...\n")

# Each bar is a dict with short keys: t=time, o=open, h=high, l=low, c=close, v=volume
for bar in data["bars"]:
    print(bar["t"][:10], "close =", bar["c"])
