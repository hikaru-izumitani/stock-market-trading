"""Trading strategies.

Every strategy inherits from `Strategy` and turns a price table into a signal
for each day:  1 = buy,  -1 = sell,  0 = do nothing.
The backtester (backtest.py) and the order logic only depend on this interface,
so adding a new strategy means writing one small class.
"""

from abc import ABC, abstractmethod
from collections import deque

import numpy as np
import pandas as pd

import config

BUY = 1
SELL = -1
HOLD = 0


class Strategy(ABC):
    """Base class for all strategies."""

    name = "base"

    @property
    @abstractmethod
    def min_bars(self):
        """Minimum number of days of data needed before the first signal."""

    @abstractmethod
    def generate_signals(self, close, ticker=None, dates=None):
        """Return a Series of BUY / SELL / HOLD aligned with `close`.

        `ticker` and `dates` are only needed by strategies that look at more than
        one stock (the machine-learning strategy); the others ignore them.
        """

    def prepare(self, prices):  # noqa: B027 (optional hook, intentionally empty)
        """Optional step that sees every ticker's data before signals are generated."""

    def describe(self):
        """Short human-readable description stored in results.json."""
        return self.name


class MeanReversion(Strategy):
    """Buy when the price falls well below its moving average, sell when well above."""

    name = "mean_reversion"

    def __init__(self, window=config.MEAN_REVERSION_WINDOW, band=config.MEAN_REVERSION_BAND):
        self.window = window
        self.band = band

    @property
    def min_bars(self):
        return self.window

    def generate_signals(self, close, ticker=None, dates=None):
        # The moving average is computed with a queue (FIFO): each new price is
        # appended at the back, and once the queue holds `window` prices the
        # oldest one drops off the front automatically (deque with maxlen).
        window = deque(maxlen=self.window)
        running_sum = 0.0
        signals = []
        for price in close:
            if len(window) == self.window:
                running_sum -= window[0]   # the price about to leave the queue
            window.append(price)
            running_sum += price

            if len(window) < self.window:  # not enough history yet
                signals.append(HOLD)
                continue
            average = running_sum / self.window
            if price < average * (1 - self.band):
                signals.append(BUY)
            elif price > average * (1 + self.band):
                signals.append(SELL)
            else:
                signals.append(HOLD)
        return pd.Series(signals, index=close.index)

    def describe(self):
        return f"{self.window}-day SMA, buy {self.band:.0%} below / sell {self.band:.0%} above"


class SMACrossover(Strategy):
    """Buy when the fast average crosses above the slow one, sell when it crosses below."""

    name = "sma_crossover"

    def __init__(self, short=config.SMA_SHORT_WINDOW, long=config.SMA_LONG_WINDOW):
        self.short = short
        self.long = long

    @property
    def min_bars(self):
        # One extra day is needed to compare "yesterday" with "today".
        return self.long + 1

    def generate_signals(self, close, ticker=None, dates=None):
        fast = close.rolling(self.short).mean()
        slow = close.rolling(self.long).mean()
        above = fast > slow
        was_above = above.shift(1)
        valid = slow.notna() & slow.shift(1).notna()

        signals = pd.Series(HOLD, index=close.index)
        signals[valid & above & (was_above == False)] = BUY   # noqa: E712 (NaN-safe)
        signals[valid & ~above & (was_above == True)] = SELL  # noqa: E712
        return signals

    def describe(self):
        return f"{self.short}-day SMA crossing the {self.long}-day SMA"


class RSI(Strategy):
    """Relative Strength Index: buy when oversold, sell when overbought."""

    name = "rsi"

    def __init__(self, window=config.RSI_WINDOW, oversold=config.RSI_OVERSOLD,
                 overbought=config.RSI_OVERBOUGHT):
        self.window = window
        self.oversold = oversold
        self.overbought = overbought

    @property
    def min_bars(self):
        return self.window + 1

    def rsi(self, close):
        """Wilder's RSI: exponential average of gains vs. losses, scaled 0-100."""
        change = close.diff()
        gain = change.clip(lower=0)
        loss = -change.clip(upper=0)
        avg_gain = gain.ewm(alpha=1 / self.window, min_periods=self.window, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / self.window, min_periods=self.window, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - 100 / (1 + rs)
        # No losses at all in the window means RSI = 100.
        return rsi.where(avg_loss != 0, 100.0).where(avg_gain.notna())

    def generate_signals(self, close, ticker=None, dates=None):
        rsi = self.rsi(close)
        signals = pd.Series(HOLD, index=close.index)
        signals[rsi < self.oversold] = BUY
        signals[rsi > self.overbought] = SELL
        return signals

    def describe(self):
        return f"RSI({self.window}), buy below {self.oversold} / sell above {self.overbought}"


def all_strategies():
    """The three strategies analysed for every ticker.

    The RSI class above is not traded on its own; the LightGBM strategy uses
    RSI(14) as one of its input features.
    """
    from ml_strategy import LightGBMStrategy  # imported here to avoid a circular import
    return [MeanReversion(), SMACrossover(), LightGBMStrategy()]
