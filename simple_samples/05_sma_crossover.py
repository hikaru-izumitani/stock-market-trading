"""Sample 5: detect when a fast moving average crosses a slow one.

Used in final_project/strategies.py -> SMACrossover.generate_signals()
No keys or internet needed.

Idea: the fast (short) average reacts quickly, the slow (long) one smoothly.
Fast crosses ABOVE slow -> an uptrend may be starting -> BUY.
Fast crosses BELOW slow -> a downtrend may be starting -> SELL.

References (for further study):
- Moving average crossover (Wikipedia): https://en.wikipedia.org/wiki/Moving_average_crossover
- Golden cross (TradingView): https://www.tradingview.com/education/golden-cross/
- DataFrame.rolling: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.rolling.html
- Series.shift: https://pandas.pydata.org/docs/reference/api/pandas.Series.shift.html
"""

import pandas as pd

prices = pd.Series([10, 10, 10, 10, 11, 12, 13, 14, 13, 12, 11, 10, 9, 9, 10, 11, 12])
fast = prices.rolling(3).mean()
slow = prices.rolling(6).mean()

table = pd.DataFrame({"price": prices, "fast(3)": fast.round(2), "slow(6)": slow.round(2)})
above = fast > slow
was_above = above.shift(1)               # yesterday's answer
valid = slow.notna() & slow.shift(1).notna()   # both days must have a slow average

table["signal"] = ""
table.loc[valid & above & (was_above == False), "signal"] = "BUY (crossed up)"     # noqa: E712
table.loc[valid & ~above & (was_above == True), "signal"] = "SELL (crossed down)"  # noqa: E712
print(table.to_string())
