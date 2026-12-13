"""Sample 4: backtest with short selling, using numbers you can check by hand.

Used in final_project/backtest.py -> run_backtest()
No keys or internet needed.

Rules (from the assignment):
- SELL signal while flat  -> sell short first (we may sell before we buy)
- BUY  signal while short -> buy back: profit += sell - buy, then hold long
- SELL signal while long  -> sell:     profit += sell - buy, then hold short

References (for further study):
- Alpaca - Margin and Short Selling: https://docs.alpaca.markets/docs/trading/margin-and-shorting/
- Alpaca Trading API guide (AlgoTrading101): https://algotrading101.com/learn/alpaca-trading-api-guide/
- Alpaca - How to build a stock trading bot: https://alpaca.markets/learn/how-to-build-stock-trading-bot-with-alpaca
"""

days = [
    # (price, signal)
    (10, "SELL"),   # open a short at 10
    (9,  "SELL"),   # already short -> ignored
    (8,  "BUY"),    # close short: 10 - 8 = +2, open long at 8
    (12, "SELL"),   # close long: 12 - 8 = +4, open short at 12
    (11, None),     # nothing; still short
]

position = "flat"
buy = sell = None
profit = 0

for price, signal in days:
    if signal == "BUY" and position != "long":
        buy = price
        if position == "short":
            profit += sell - buy
            print(f"BUY  at {price}: close short {sell} -> {buy}, profit now {profit}")
        else:
            print(f"BUY  at {price}: open long")
        position = "long"
    elif signal == "SELL" and position != "short":
        sell = price
        if position == "long":
            profit += sell - buy
            print(f"SELL at {price}: close long {buy} -> {sell}, profit now {profit}")
        else:
            print(f"SELL at {price}: open short (sold before buying)")
        position = "short"
    else:
        print(f"     at {price}: no trade (signal={signal}, position={position})")

# An open short gains when the price falls: value it at the last price.
last_price = days[-1][0]
unrealized = sell - last_price if position == "short" else last_price - buy
print(f"\nRealized profit: {profit}")                  # expected 6
print(f"Unrealized (open {position} at last price {last_price}): {unrealized}")   # expected 1
print(f"Total: {profit + unrealized}")                 # expected 7
