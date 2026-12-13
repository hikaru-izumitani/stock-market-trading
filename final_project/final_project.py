"""DATA 5510 Final Project - Stock Market Trading.

Run:  uv run python final_project/final_project.py

Each run:
1. Downloads the latest daily prices from the Alpaca Market Data web API
   (HTTP GET with `requests`, JSON response) and appends them to data/<TICKER>.csv.
2. Backtests three strategies (Mean Reversion, SMA Crossover, and a
   LightGBM machine-learning model) with short selling on every ticker.
3. Prints "You should buy/sell ... today" when a strategy signals on the last day.
4. Submits paper orders for those signals (Alpaca paper account only).
5. Saves everything to results.json, including the most profitable
   stock/strategy combination.

Without API keys, steps 1 and 4 are skipped and the saved CSV files are analysed.
"""

import json
import os
from datetime import datetime

from dotenv import load_dotenv

import config
import data_store
from backtest import run_backtest
from strategies import BUY, HOLD, all_strategies


def read_keys():
    """Read Alpaca keys from final_project/.env (or the environment).

    Both the official names (APCA_API_KEY_ID / APCA_API_SECRET_KEY) and the
    shorter names (APCA_API_KEY / APCA_SECRET_KEY) are accepted.
    """
    load_dotenv(config.ENV_FILE, override=True)
    api_key = os.getenv("APCA_API_KEY_ID") or os.getenv("APCA_API_KEY") or ""
    secret_key = os.getenv("APCA_API_SECRET_KEY") or os.getenv("APCA_SECRET_KEY") or ""
    return api_key.strip(), secret_key.strip()


def analyse_ticker(ticker, df, strategies):
    """Backtest every strategy on one ticker. Returns {strategy_name: result}."""
    results = {}
    for strategy in strategies:
        setup_error = getattr(strategy, "report", {}).get("error")
        if setup_error:  # e.g. LightGBM could not be loaded
            results[strategy.name] = {"skipped": True, "reason": setup_error}
            continue
        if len(df) < strategy.min_bars:
            results[strategy.name] = {
                "skipped": True,
                "reason": f"needs {strategy.min_bars} days of data, only {len(df)} available",
            }
            continue
        signals = strategy.generate_signals(df["close"], ticker=ticker, dates=df["date"])
        result = run_backtest(df["date"], df["close"], signals)
        result["last_day_signal"] = {BUY: "buy", HOLD: None}.get(int(signals.iloc[-1]), "sell")
        results[strategy.name] = result
    return results


def best_combination(all_results, key):
    """Find the ticker/strategy pair with the highest value of `key`."""
    best = None
    for ticker, by_strategy in all_results.items():
        for name, result in by_strategy.items():
            if result.get("skipped"):
                continue
            if best is None or result[key] > best[key]:
                best = {"ticker": ticker, "strategy": name,
                        "profit": result["profit"], "returns_pct": result["returns_pct"]}
    return best


def todays_signals(all_results):
    """Collect last-day signals and print the advice required by the assignment."""
    signals = []
    for ticker, by_strategy in all_results.items():
        for name, result in by_strategy.items():
            action = result.get("last_day_signal")
            if action:
                print(f"You should {action} {ticker} today ({name}).")
                signals.append({"ticker": ticker, "strategy": name, "action": action})
    if not signals:
        print("No buy or sell signals on the last day.")
    return signals


def place_orders(api_key, secret_key, all_results):
    """Trade each ticker using its own most profitable strategy.

    Three strategies can disagree on the same day, so for every ticker we
    follow only the strategy that made the most money for it in the backtest.
    """
    from broker import AlpacaPaperBroker  # needs alpaca-py and paper keys

    broker = AlpacaPaperBroker(api_key, secret_key, config.ORDER_QTY)
    orders = []
    for ticker, by_strategy in all_results.items():
        candidates = {n: r for n, r in by_strategy.items() if not r.get("skipped")}
        if not candidates:
            continue
        name = max(candidates, key=lambda n: candidates[n]["profit"])
        action = candidates[name]["last_day_signal"]
        if action is None:
            continue
        for entry in broker.act_on_signal(ticker, BUY if action == "buy" else -1):
            entry["strategy"] = name
            print(f"[order] {entry}")
            orders.append(entry)
    return orders


def main():
    started = datetime.now().astimezone()
    print(f"=== Run started {started:%Y-%m-%d %H:%M:%S %Z} ===")
    api_key, secret_key = read_keys()
    if api_key and not api_key.startswith("PK"):
        # Live keys start with "AK". Stop before anything touches a real account.
        raise SystemExit("Only Alpaca paper keys (PK...) are allowed. Aborting.")
    strategies = all_strategies()

    # 1. Data
    if api_key and secret_key:
        prices = data_store.update_all(api_key, secret_key, config.TICKERS)
    else:
        print("[data] No Alpaca API keys found; analysing the saved CSV files only.")
        prices = {t: data_store.load_prices(t) for t in config.TICKERS}

    # 2. Analysis
    for strategy in strategies:
        strategy.prepare(prices)  # the ML strategy trains its model here
    all_results = {}
    for ticker, df in prices.items():
        if df.empty:
            print(f"[analysis] {ticker}: no data, skipped")
            continue
        all_results[ticker] = analyse_ticker(ticker, df, strategies)

    # 3. Last-day signals
    signals = todays_signals(all_results)

    # 4. Paper orders
    if api_key and secret_key:
        orders = place_orders(api_key, secret_key, all_results)
    else:
        print("[order] No Alpaca API keys found; skipping paper orders.")
        orders = []

    # 5. Results
    best_profit = best_combination(all_results, "profit")
    best_returns = best_combination(all_results, "returns_pct")
    output = {
        "generated_at": started.isoformat(timespec="seconds"),
        "data_source": "Alpaca Market Data API, daily bars, IEX feed, split/dividend adjusted",
        "strategies": {s.name: s.describe() for s in strategies},
        "most_profitable": best_profit,
        "best_percentage_return": best_returns,
        "last_day_signals": signals,
        "paper_orders": orders,
        "data_range": {t: {"first": str(df["date"].min().date()), "last": str(df["date"].max().date()),
                           "rows": len(df)} for t, df in prices.items() if not df.empty},
        "ml_model": next((s.report for s in strategies if hasattr(s, "report")), None),
        "results": all_results,
    }
    config.RESULTS_FILE.write_text(json.dumps(output, indent=2))

    if best_profit:
        print(f"Most profit: {best_profit['ticker']} with {best_profit['strategy']} "
              f"(${best_profit['profit']}, {best_profit['returns_pct']}%)")
    print(f"Results saved to {config.RESULTS_FILE}")


if __name__ == "__main__":
    main()
