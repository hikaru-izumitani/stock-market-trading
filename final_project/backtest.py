"""Backtester with short selling (one share at a time).

Rules, following the assignment:
* A BUY signal when we are short closes the short:  profit += sell - buy.
  A SELL signal when we are long closes the long:   profit += sell - buy.
* After closing, the position is reversed (short -> long, long -> short),
  so we may sell before we ever buy.
* Repeated signals in the direction we already hold are ignored.
An open position at the end is valued at the last close ("unrealized").
"""

from strategies import BUY, SELL

FLAT, LONG, SHORT = "flat", "long", "short"


def run_backtest(dates, close, signals):
    """Simulate one strategy on one ticker and return a summary dict."""
    position = FLAT
    buy = None      # price we bought at (open long)
    sell = None     # price we sold short at (open short)
    first_price = None
    realized = 0.0
    trades = []     # every executed signal, for the record

    for date, price, signal in zip(dates, close, signals, strict=True):
        if signal == BUY and position != LONG:
            buy = float(price)
            if position == SHORT:
                realized += sell - buy          # close the short
            position = LONG
            trades.append({"date": str(date.date()), "action": "buy", "price": round(buy, 2)})
        elif signal == SELL and position != SHORT:
            sell = float(price)
            if position == LONG:
                realized += sell - buy          # close the long
            position = SHORT
            trades.append({"date": str(date.date()), "action": "sell", "price": round(sell, 2)})
        else:
            continue
        if first_price is None:
            first_price = float(price)

    last_price = float(close.iloc[-1])
    if position == LONG:
        unrealized = last_price - buy
    elif position == SHORT:
        unrealized = sell - last_price
    else:
        unrealized = 0.0

    total = realized + unrealized
    return {
        "profit": round(total, 2),
        "realized_profit": round(realized, 2),
        "unrealized_profit": round(unrealized, 2),
        # Return relative to the price of the first trade (capital put to work).
        "returns_pct": round(total / first_price * 100, 2) if first_price else 0.0,
        "num_trades": len(trades),
        "final_position": position,
        "last_trade": trades[-1] if trades else None,
    }
