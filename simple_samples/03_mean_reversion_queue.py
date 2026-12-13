"""Sample 3: Mean Reversion signals with a queue (collections.deque).

Used in final_project/strategies.py -> MeanReversion.generate_signals()
No keys or internet needed.

Idea: if today's price is far BELOW its recent average, expect it to come back
up -> buy. If far ABOVE, expect it to come down -> sell.

References (for further study):
- collections.deque (maxlen): https://docs.python.org/3/library/collections.html#collections.deque
- Python tutorial - using a queue: https://docs.python.org/3/tutorial/datastructures.html#using-lists-as-queues
- Mean reversion (Wikipedia): https://en.wikipedia.org/wiki/Mean_reversion_(finance)
- Mean reversion (Investopedia): https://www.investopedia.com/terms/m/meanreversion.asp
"""

from collections import deque

prices = [100, 101, 102, 101, 100, 95, 96, 99, 104, 107, 103, 101]
WINDOW = 5        # average of the last 5 days
BAND = 0.03       # "far" means more than 3% away from the average

window = deque(maxlen=WINDOW)   # FIFO queue that never holds more than 5 prices

for day, price in enumerate(prices, start=1):
    window.append(price)        # newest price enters at the back;
                                # once full, the oldest leaves from the front automatically
    if len(window) < WINDOW:
        print(f"day {day:2}: price {price:3}  queue={list(window)}  (waiting for {WINDOW} days)")
        continue

    average = sum(window) / WINDOW
    if price < average * (1 - BAND):
        signal = "BUY"
    elif price > average * (1 + BAND):
        signal = "SELL"
    else:
        signal = "-"
    print(f"day {day:2}: price {price:3}  queue={list(window)}  average={average:6.1f}  {signal}")
