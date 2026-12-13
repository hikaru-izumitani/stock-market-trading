# simple_samples (learning material, not part of the submission)

**The graded project is in [`../final_project/`](../final_project/).**
This folder holds small, stand-alone scripts that each show one idea used in
the final project, so the code is easier to study and explain.

Run them from the repository root, for example:

```
uv run python simple_samples/03_mean_reversion_queue.py
```

| File | Idea | Where it is used in final_project |
|---|---|---|
| `01_fetch_json.py` | GET request to the Alpaca JSON API with `requests` | `data_store.fetch_bars` |
| `02_csv_update.py` | Append new rows to a CSV and remove duplicate dates | `data_store.merge_prices` |
| `03_mean_reversion_queue.py` | Moving average with a queue (`collections.deque`) | `strategies.MeanReversion` |
| `04_backtest_short.py` | Backtest with short selling, small numbers you can check by hand | `backtest.run_backtest` |
| `05_sma_crossover.py` | Detect when a fast average crosses a slow one | `strategies.SMACrossover` |
| `06_lightgbm_walkforward.py` | Walk-forward training without look-ahead bias | `ml_strategy.LightGBMStrategy` |
| `07_paper_account.py` | Read the paper account and positions (places **no** orders) | `broker.AlpacaPaperBroker` |

`01` and `07` need the keys in `final_project/.env`.
`06` uses the CSV files in `final_project/data/` (run the final project once first).
The others need no keys and no internet.

## Further reading

- Alpaca Python SDK: https://alpaca.markets/sdks/python/getting_started.html
- Alpaca API reference: https://docs.alpaca.markets/reference
- AlgoTrading101 - Alpaca Trading API guide: https://algotrading101.com/learn/alpaca-trading-api-guide/
- Each sample file lists more references at the top.
