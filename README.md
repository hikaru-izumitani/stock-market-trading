# Stock Market Trading - DATA 5510 Final Project

A Python program that, every weekday at 9:00 AM ET:

1. Downloads the latest daily prices for 12 US stocks from the **Alpaca Market Data JSON API**
   and appends them to CSV files.
2. Backtests **three trading strategies with short selling** on every stock.
3. Prints `You should buy/sell <TICKER> today` when a strategy signals on the last day.
4. Submits orders to an **Alpaca paper trading account** (fake money only).
5. Saves all results to `final_project/results.json`, including the most profitable stock and strategy.

It runs on an AWS EC2 Ubuntu server, scheduled with `crontab`.

| Requirement | Where |
|---|---|
| Data from a web JSON API | `final_project/data_store.py` (`requests` to `data.alpaca.markets`) |
| Data stored on the EC2 server | `final_project/data/<TICKER>.csv`, updated on every run |
| Analysis (3 strategies, short selling) | `final_project/strategies.py`, `ml_strategy.py`, `backtest.py` |
| Results in `results.json` | `final_project/results.json` |
| Paper orders | `final_project/broker.py` |
| Runs every weekday at 9 AM ET with crontab | `crontab.txt` |

## Stocks

AAPL, MSFT, NVDA, TSLA, JPM, XOM, JNJ, PG, KO, WMT (10 large, liquid stocks from different sectors),
plus two recent IPOs as extras: SPCX (SpaceX, June 2026) and ANT (Anthropic, November 2026).
ANT has too little history for any strategy yet, so it is skipped with a reason in `results.json`.

## Strategies

| Strategy | Rule | Notes |
|---|---|---|
| Mean Reversion | Buy when the close is 2% below its 20-day average, sell when 2% above | The moving average is computed with a **queue** (`collections.deque`) |
| SMA Crossover | Buy when the 20-day average crosses above the 50-day average, sell when it crosses below | |
| LightGBM | Gradient-boosted trees predict whether tomorrow's close is higher. Buy if P(up) > 0.53, sell if P(up) < 0.47 | 8 price features (returns, RSI(14), distance from moving averages, volatility). One model is trained on all stocks together, **walk-forward** (retrained every 20 trading days on past data only) to avoid look-ahead bias |

**Short selling** (in `backtest.py`): a SELL signal while holding nothing opens a short position, so the
program can sell before it buys. A BUY signal while short closes it (`profit += sell - buy`) and opens
a long position, and vice versa. Profits are per share, before trading costs.

**Orders:** the strategies can disagree, so for each stock the program follows only the strategy that
made the most profit for that stock in the backtest. Before ordering it checks pending orders (no
duplicates), the current position (closes an opposite position first), and whether the stock can be
shorted (easy to borrow).

The strategies share one interface (`Strategy` base class, **Strategy pattern**), so the backtester and
order code do not depend on any specific strategy.

## Project structure

```
stock-market-trading/
├── final_project/
│   ├── final_project.py   # entry point: runs every step in order
│   ├── config.py          # tickers, strategy parameters, file paths
│   ├── data_store.py      # JSON API download + CSV update
│   ├── strategies.py      # Strategy base class, Mean Reversion, SMA Crossover (and RSI, used as a feature)
│   ├── ml_strategy.py     # LightGBM walk-forward strategy
│   ├── backtest.py        # backtester with short selling
│   ├── broker.py          # Alpaca paper orders
│   ├── data/              # <TICKER>.csv  (date, open, high, low, close, volume)
│   ├── results.json       # output of the latest run
│   ├── logs/              # saved output of the first runs
│   └── .env_example       # template for the API keys
├── simple_samples/        # small learning scripts (not part of the submission)
├── crontab.txt            # the crontab entry used on the server
├── requirements.txt       # for venv + pip
└── pyproject.toml, uv.lock  # for uv
```

## Setup on Ubuntu (AWS EC2)

Tested on Ubuntu 26.04 LTS with Python 3.14. Python 3.11 or newer is needed (pandas 3).

```bash
# 1. System packages (libgomp1 is the OpenMP runtime LightGBM needs)
sudo apt update
sudo apt install -y python3-venv python3-pip libgomp1 git

# 2. Get the code
git clone https://github.com/hikaru-izumitani/stock-market-trading.git
cd stock-market-trading

# 3. Virtual environment and libraries
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 4. API keys (Alpaca PAPER keys, they start with "PK")
cp final_project/.env_example final_project/.env
nano final_project/.env

# 5. Run
.venv/bin/python final_project/final_project.py
```

`final_project/.env`:

```
APCA_API_KEY_ID=PK...
APCA_API_SECRET_KEY=...
```

(The names `APCA_API_KEY` / `APCA_SECRET_KEY` are also accepted.) The `.env` file is in `.gitignore`
and is never committed.

Without keys the program still runs: it skips the download and the orders and analyses the saved CSV files.

### Setup on macOS with uv (optional)

```bash
brew install libomp          # OpenMP runtime for LightGBM on macOS
uv sync
uv run python final_project/final_project.py
```

## Scheduling with crontab (every weekday at 9:00 AM ET)

```bash
# Use New York time on the server, so "9" in crontab means 9 AM ET (daylight saving handled automatically)
sudo timedatectl set-timezone America/New_York

# Install the entry from crontab.txt and check it
crontab crontab.txt
crontab -l
```

`crontab.txt`:

```
0 9 * * 1-5 cd /home/ubuntu/stock-market-trading && .venv/bin/python final_project/final_project.py >> /home/ubuntu/cron.log 2>&1
```

`0 9 * * 1-5` = minute 0, hour 9, Monday to Friday. The full path to the virtual environment's Python
is used because cron runs with a minimal environment, and all output goes to `cron.log`.

To test, temporarily set the time to a few minutes from now, wait, then check `tail -n 20 /home/ubuntu/cron.log`.

## Paper trading only

- Orders are sent with `TradingClient(..., paper=True)`, which uses `https://paper-api.alpaca.markets`.
- The program stops immediately if the key does not start with `PK` (live keys start with `AK`).
- Note: Alpaca serves market data from `https://data.alpaca.markets` for both paper and live accounts,
  so that one URL has no "paper" in it. Only data is read from it; no orders are sent there.

## Output

- **Console:** rows downloaded per stock, `You should buy/sell ... today` messages, each paper order, and
  the most profitable stock and strategy.
- **`results.json`:**
  - `most_profitable` and `best_percentage_return`: the best stock/strategy pair
  - `last_day_signals` and `paper_orders`
  - `ml_model`: LightGBM out-of-sample accuracy, the baseline accuracy, and feature importance
  - `results`: profit, realized/unrealized profit, % return, number of trades, and final position for every stock and strategy

### Results snapshot (run on 2026-12-13, data 2024-12-16 to 2026-12-11)

- Most profitable: **TSLA with Mean Reversion, +$347.03 per share (+81.36%)**
- Total profit over 11 stocks: Mean Reversion +$448, LightGBM −$80, SMA Crossover −$137
- Mean Reversion was the best strategy for 8 of 11 stocks
- LightGBM accuracy 50.85% vs. 51.38% for always guessing the more common outcome: daily price
  features alone did not predict the next day's direction

## Limitations

- One share per trade, no commissions or slippage, and trades at the daily close.
- Free IEX data feed (the only feed for paper accounts); prices are close to, but not exactly, the consolidated feed.
- One two-year period; results may not hold in other market conditions.
- Splits and dividends are adjusted when rows are downloaded; rows saved before a future split are not re-adjusted.

## References

[1] Satoshi Ido (Jan 29, 2021). "How to Access Market Data for Free in Python with Alpaca's Trading API". https://alpaca.markets/learn/access-free-market-data

[2] python-dotenv. https://pypi.org/project/python-dotenv/

[3] "os — Miscellaneous operating system interfaces" (os.getenv). https://docs.python.org/3/library/os.html#os.getenv

[4] "pathlib — Object-oriented filesystem paths". https://docs.python.org/3/library/pathlib.html#pathlib.Path.resolve

[5] AlgoTrading101, "Alpaca Trading API Guide". https://algotrading101.com/learn/alpaca-trading-api-guide/

[6] Alpaca API reference, Historical bars. https://docs.alpaca.markets/reference/stockbars

[7] Alpaca, Working with orders. https://docs.alpaca.markets/docs/working-with-orders

[8] Alpaca, Margin and Short Selling. https://docs.alpaca.markets/docs/trading/margin-and-shorting/

[9] LightGBM, LGBMClassifier. https://lightgbm.readthedocs.io/en/latest/pythonapi/lightgbm.LGBMClassifier.html

[10] Krauss, C., Do, X. A., & Huck, N. (2017). Deep neural networks, gradient-boosted trees, random forests:
Statistical arbitrage on the S&P 500. European Journal of Operational Research, 259(2), 689-702.

[11] Ask Ubuntu, "How do I set up a Cron job?". https://askubuntu.com/questions/2368/how-do-i-set-up-a-cron-job

[12] Linuxize, "How to Set or Change Timezone on Ubuntu". https://linuxize.com/post/how-to-set-or-change-timezone-on-ubuntu/
