"""Download daily prices from the Alpaca Market Data web API (JSON) and keep them in CSV files.

Each ticker has its own file: data/<TICKER>.csv with the columns
date, open, high, low, close, volume.

On every run only the missing days (plus a small overlap) are downloaded and
merged into the existing file, so the files grow day by day.
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import requests

import config

NEW_YORK = ZoneInfo("America/New_York")
CSV_COLUMNS = ["date", "open", "high", "low", "close", "volume"]

# Alpaca's historical bars endpoint. Market data has one host for paper and
# live accounts (orders, in broker.py, go to paper-api.alpaca.markets).
BARS_URL = "https://data.alpaca.markets/v2/stocks/{ticker}/bars"

# Short JSON field names used by Alpaca -> our CSV column names.
JSON_FIELDS = {"t": "date", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"}


def csv_path(ticker):
    """Return the CSV file path for one ticker."""
    return config.DATA_DIR / f"{ticker}.csv"


def load_prices(ticker):
    """Read a ticker's CSV file. Returns an empty DataFrame if it does not exist."""
    path = csv_path(ticker)
    if not path.exists():
        return pd.DataFrame(columns=CSV_COLUMNS)
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values("date").reset_index(drop=True)


def last_complete_day(now=None):
    """Return the most recent date whose daily bar is final.

    Before 4:15 PM New York time today's bar is still forming (or does not
    exist yet), so the last complete day is yesterday.
    """
    now = now or datetime.now(NEW_YORK)
    if now.time() >= time(16, 15):
        return now.date()
    return now.date() - timedelta(days=1)


def fetch_bars(api_key, secret_key, ticker, start):
    """Download daily bars for one ticker from `start` until now with a GET request.

    The API answers with JSON like
        {"bars": [{"t": "2026-12-11T05:00:00Z", "o": 1.0, "h": 1.0, "l": 1.0,
                   "c": 1.0, "v": 100, ...}, ...],
         "symbol": "AAPL", "next_page_token": null}
    and sends a next_page_token when more pages are left.
    """
    headers = {"APCA-API-KEY-ID": api_key, "APCA-API-SECRET-KEY": secret_key}
    params = {
        "timeframe": "1Day",
        "start": start.isoformat(),
        # The free plan cannot query the most recent 15 minutes.
        "end": (datetime.now(NEW_YORK) - timedelta(minutes=16)).isoformat(),
        "feed": "iex",          # the only feed available to paper-only accounts
        "adjustment": "all",    # adjust for splits and dividends
        "limit": 10000,
    }

    bars = []
    while True:
        response = requests.get(BARS_URL.format(ticker=ticker), headers=headers,
                                params=params, timeout=30)
        response.raise_for_status()     # stop on 401 (bad keys), 422 (bad request), ...
        payload = response.json()
        bars.extend(payload.get("bars") or [])
        token = payload.get("next_page_token")
        if not token:
            break
        params["page_token"] = token

    if not bars:
        return pd.DataFrame(columns=CSV_COLUMNS)

    df = pd.DataFrame(bars)[list(JSON_FIELDS)].rename(columns=JSON_FIELDS)
    # Timestamps are UTC; convert to the New York trading date.
    df["date"] = (
        pd.to_datetime(df["date"], utc=True)
        .dt.tz_convert(NEW_YORK)
        .dt.tz_localize(None)
        .dt.normalize()
    )
    return df[CSV_COLUMNS]


def merge_prices(old, new, cutoff):
    """Combine saved rows with newly downloaded rows.

    Newer downloads win when the same date appears twice, and bars after
    `cutoff` (unfinished days) are dropped.
    """
    frames = [df for df in (old, new) if not df.empty]
    if not frames:
        return pd.DataFrame(columns=CSV_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    combined["date"] = pd.to_datetime(combined["date"])
    combined = combined.drop_duplicates(subset="date", keep="last")
    combined = combined[combined["date"].dt.date <= cutoff]
    return combined.sort_values("date").reset_index(drop=True)


def update_ticker(api_key, secret_key, ticker):
    """Bring one ticker's CSV file up to date. Returns (DataFrame, rows_added)."""
    old = load_prices(ticker)
    if old.empty:
        start = datetime.now(NEW_YORK) - timedelta(days=config.HISTORY_DAYS)
    else:
        last_saved = old["date"].max().to_pydatetime()
        start = (last_saved - timedelta(days=config.OVERLAP_DAYS)).replace(tzinfo=NEW_YORK)

    new = fetch_bars(api_key, secret_key, ticker, start)
    merged = merge_prices(old, new, last_complete_day())

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    merged.to_csv(csv_path(ticker), index=False, date_format="%Y-%m-%d")
    return merged, len(merged) - len(old)


def update_all(api_key, secret_key, tickers):
    """Update every ticker. If a download fails, fall back to the saved CSV."""
    prices = {}
    for ticker in tickers:
        try:
            df, added = update_ticker(api_key, secret_key, ticker)
            print(f"[data] {ticker}: {len(df)} rows ({added:+d} new)")
        except requests.RequestException as error:  # network problem, bad keys, unknown symbol
            df = load_prices(ticker)
            print(f"[data] {ticker}: download failed ({error}); using {len(df)} saved rows")
        prices[ticker] = df
    return prices
