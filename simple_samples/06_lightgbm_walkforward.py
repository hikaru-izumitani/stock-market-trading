"""Sample 6: walk-forward training with LightGBM (no look-ahead bias).

Used in final_project/ml_strategy.py -> LightGBMStrategy
Uses final_project/data/AAPL.csv, so run the final project once first.

Question the model answers: "Will tomorrow's close be higher than today's?"

Why walk-forward? If we trained on the whole history and then tested on the
same period, the model would have "seen the future". Here, to predict each
block of days we train ONLY on days before it, like we would in real life.

References (for further study):
- LGBMClassifier API: https://lightgbm.readthedocs.io/en/latest/pythonapi/lightgbm.LGBMClassifier.html
- LightGBM parameter tuning guide: https://lightgbm.readthedocs.io/en/latest/Parameters-Tuning.html
- scikit-learn TimeSeriesSplit (same idea, built in): https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
- Krauss, Do & Huck - DNN, gradient-boosted trees, random forests on the S&P 500 (paper): https://www.econstor.eu/bitstream/10419/130166/1/856307327.pdf
"""

from pathlib import Path

import pandas as pd
from lightgbm import LGBMClassifier

csv_file = Path(__file__).resolve().parent.parent / "final_project" / "data" / "AAPL.csv"
df = pd.read_csv(csv_file, parse_dates=["date"])

# Features: only information available at today's close.
df["ret_1"] = df["close"].pct_change()
df["ret_5"] = df["close"].pct_change(5)
df["dist_sma_20"] = df["close"] / df["close"].rolling(20).mean() - 1
# Target: 1 if tomorrow's close is higher (the last day has no answer yet).
df["target"] = (df["close"].shift(-1) > df["close"]).astype(int)
df = df.dropna().iloc[:-1].reset_index(drop=True)
features = ["ret_1", "ret_5", "dist_sma_20"]

FIRST_TEST = 250   # learn from the first 250 days before predicting anything
STEP = 20          # retrain every 20 days
correct = total = 0
for start in range(FIRST_TEST, len(df), STEP):
    train = df.iloc[: start - 1]          # the answer of row start-1 is the close of day `start`: skip it
    test = df.iloc[start: start + STEP]
    model = LGBMClassifier(n_estimators=100, num_leaves=7, min_child_samples=30, verbose=-1)
    model.fit(train[features], train["target"])
    predicted = model.predict(test[features])
    hits = int((predicted == test["target"]).sum())
    correct += hits
    total += len(test)
    print(f"train on days 0-{start - 2:3}, test days {start:3}-{start + len(test) - 1:3}: "
          f"{hits}/{len(test)} correct")

up_share = df["target"].iloc[FIRST_TEST:].mean()
print(f"\nOut-of-sample accuracy: {correct / total:.3f}")
print(f"Baseline (always guess the more common answer): {max(up_share, 1 - up_share):.3f}")
