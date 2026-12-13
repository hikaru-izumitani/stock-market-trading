"""Machine-learning strategy: LightGBM predicts whether tomorrow's close is higher.

Design choices (important for an honest backtest):
* Pooled model: one model is trained on the rows of ALL tickers together.
  A single stock has only ~500 daily rows, too few for gradient boosting;
  pooling ~10 stocks gives ~5,000 rows.
* Walk-forward training: the model used for any day is trained only on rows
  whose answer (the next day's close) was already known before that day.
  It is retrained every RETRAIN_EVERY trading days. Training on the whole
  history at once would leak future prices into the backtest (look-ahead bias).
* Signals: BUY if P(up) > BUY_THRESHOLD, SELL if P(up) < SELL_THRESHOLD.
"""

import numpy as np
import pandas as pd

import config
from strategies import BUY, HOLD, RSI, SELL, Strategy

FEATURES = ["ret_1", "ret_5", "ret_10", "ret_20", "rsi_14",
            "dist_sma_20", "dist_sma_50", "volatility_20"]


def make_features(df):
    """Build features for one ticker. Row t only uses prices up to day t."""
    close = df["close"]
    daily_return = close.pct_change()
    features = pd.DataFrame({
        "date": df["date"],
        "ret_1": daily_return,
        "ret_5": close.pct_change(5),
        "ret_10": close.pct_change(10),
        "ret_20": close.pct_change(20),
        "rsi_14": RSI(window=14).rsi(close),
        "dist_sma_20": close / close.rolling(20).mean() - 1,
        "dist_sma_50": close / close.rolling(50).mean() - 1,
        "volatility_20": daily_return.rolling(20).std(),
    })
    # Target: 1 if the NEXT day's close is higher. Unknown (NaN) on the last day.
    next_close = close.shift(-1)
    features["target"] = np.where(next_close.isna(), np.nan, (next_close > close).astype(float))
    return features


class LightGBMStrategy(Strategy):
    """Gradient-boosted trees (LightGBM) trained walk-forward on all tickers."""

    name = "lightgbm"

    def __init__(self):
        self.signals_by_ticker = {}
        self.report = {}

    @property
    def min_bars(self):
        return 51  # the 50-day moving average feature needs 50 days (+1 for returns)

    def describe(self):
        return (f"LightGBM classifier on {len(FEATURES)} price features, pooled over tickers, "
                f"walk-forward retrained every {config.ML_RETRAIN_EVERY} days, "
                f"buy if P(up) > {config.ML_BUY_THRESHOLD} / sell if < {config.ML_SELL_THRESHOLD}")

    def prepare(self, prices):
        """Train the model; on any failure, record the reason instead of crashing.

        A problem here (missing library, bad data) must not stop the whole run:
        the other strategies, the orders and results.json still go ahead.
        """
        try:
            self._train(prices)
        except Exception as error:  # noqa: BLE001 (report every failure, keep running)
            self.signals_by_ticker = {}
            self.report = {"error": f"LightGBM strategy skipped: {type(error).__name__}: {error}"}
            print(f"[ml] {self.report['error']}")

    def _train(self, prices):
        """Train walk-forward on every ticker's data and store the daily signals."""
        from lightgbm import LGBMClassifier  # needs scikit-learn and (on macOS) libomp

        panel = pd.concat(
            [make_features(df).assign(ticker=t) for t, df in prices.items() if len(df) >= self.min_bars],
            ignore_index=True,
        )
        if panel.empty:
            return
        panel = panel.dropna(subset=FEATURES).reset_index(drop=True)
        panel["p_up"] = np.nan

        dates = np.sort(panel["date"].unique())
        start = config.ML_MIN_TRAIN_DAYS
        model = None
        for block_start in range(start, len(dates), config.ML_RETRAIN_EVERY):
            first_day = dates[block_start]
            block_end = min(block_start + config.ML_RETRAIN_EVERY, len(dates))
            last_day = dates[block_end - 1]

            # Training rows: their target (next day's close) is known before `first_day`,
            # i.e. the row's date is at least one trading day before `first_day`.
            cutoff = dates[block_start - 1]
            train = panel[(panel["date"] < cutoff) & panel["target"].notna()]
            if len(train) < config.ML_MIN_TRAIN_ROWS:
                continue
            model = LGBMClassifier(
                n_estimators=200, learning_rate=0.03, num_leaves=15,
                min_child_samples=50, subsample=0.8, subsample_freq=1,
                colsample_bytree=0.8, reg_lambda=1.0, random_state=42, verbose=-1,
            )
            model.fit(train[FEATURES].to_numpy(), train["target"].to_numpy().astype(int))

            rows = (panel["date"] >= first_day) & (panel["date"] <= last_day)
            panel.loc[rows, "p_up"] = model.predict_proba(panel.loc[rows, FEATURES].to_numpy())[:, 1]

        # Turn probabilities into BUY / SELL / HOLD for each ticker and day.
        panel["signal"] = HOLD
        panel.loc[panel["p_up"] > config.ML_BUY_THRESHOLD, "signal"] = BUY
        panel.loc[panel["p_up"] < config.ML_SELL_THRESHOLD, "signal"] = SELL
        for ticker, rows in panel.groupby("ticker"):
            self.signals_by_ticker[ticker] = rows.set_index("date")["signal"]

        self.report = self._evaluate(panel, model)

    def _evaluate(self, panel, model):
        """Out-of-sample accuracy and feature importance for results.json."""
        tested = panel[panel["p_up"].notna() & panel["target"].notna()]
        report = {"out_of_sample_predictions": len(tested)}
        if len(tested):
            predicted_up = tested["p_up"] > 0.5
            report["accuracy"] = round(float((predicted_up == (tested["target"] == 1)).mean()), 4)
            # Baseline: always guessing the more common outcome.
            up_share = float(tested["target"].mean())
            report["baseline_accuracy"] = round(max(up_share, 1 - up_share), 4)
        if model is not None:
            gain = model.booster_.feature_importance(importance_type="gain")
            share = gain / gain.sum() if gain.sum() else gain
            report["feature_importance_gain"] = {
                f: round(float(s), 4) for f, s in sorted(zip(FEATURES, share, strict=True),
                                                         key=lambda x: -x[1])
            }
        return report

    def generate_signals(self, close, ticker=None, dates=None):
        """Look up the signals computed in prepare(); days without a prediction are HOLD."""
        stored = self.signals_by_ticker.get(ticker)
        if stored is None or dates is None:
            return pd.Series(HOLD, index=close.index)
        aligned = stored.reindex(pd.to_datetime(dates.values)).fillna(HOLD).astype(int)
        return pd.Series(aligned.values, index=close.index)
