"""Submit orders to an Alpaca PAPER trading account.

Only paper trading is allowed: the client is created with paper=True, which
talks to https://paper-api.alpaca.markets, and keys must start with "PK".
"""

from alpaca.common.exceptions import APIError
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, QueryOrderStatus, TimeInForce
from alpaca.trading.requests import GetOrdersRequest, MarketOrderRequest

from strategies import BUY


class AlpacaPaperBroker:
    """Turns a buy/sell signal into paper orders, one target position per ticker."""

    def __init__(self, api_key, secret_key, qty):
        if not api_key.startswith("PK"):
            raise SystemExit("Refusing to trade: only paper keys (PK...) are allowed.")
        self.client = TradingClient(api_key, secret_key, paper=True)
        self.qty = qty

    def current_qty(self, ticker):
        """Shares held: positive = long, negative = short, 0 = no position."""
        try:
            return int(float(self.client.get_open_position(ticker).qty))
        except APIError:  # Alpaca answers 404 when there is no position
            return 0

    def has_open_order(self, ticker):
        """True if an order for this ticker is still waiting (e.g. queued before the open)."""
        request = GetOrdersRequest(status=QueryOrderStatus.OPEN, symbols=[ticker])
        return len(self.client.get_orders(filter=request)) > 0

    def can_short(self, ticker):
        """Alpaca only lets us open shorts in easy-to-borrow stocks."""
        asset = self.client.get_asset(ticker)
        return bool(asset.shortable and asset.easy_to_borrow)

    def submit(self, ticker, side, qty):
        """Send a market DAY order. Before the open it is queued until 9:30 ET."""
        order = self.client.submit_order(MarketOrderRequest(
            symbol=ticker, qty=qty, side=side, time_in_force=TimeInForce.DAY,
        ))
        return {"ticker": ticker, "side": side.value, "qty": qty,
                "status": str(order.status.value), "order_id": str(order.id)}

    def act_on_signal(self, ticker, signal):
        """Move the account toward +qty (BUY) or -qty (SELL) shares of `ticker`.

        Returns a list of dicts describing what happened, for results.json.
        """
        actions = []
        try:
            if self.has_open_order(ticker):
                return [{"ticker": ticker, "status": "skipped",
                         "reason": "an order is already pending"}]

            held = self.current_qty(ticker)
            target = self.qty if signal == BUY else -self.qty
            if held == target or (held > 0 and signal == BUY) or (held < 0 and signal != BUY):
                return [{"ticker": ticker, "status": "skipped",
                         "reason": f"already {'long' if held > 0 else 'short'} ({held} shares)"}]

            # 1) Close a position in the opposite direction first.
            if held != 0:
                order = self.client.close_position(ticker)
                actions.append({"ticker": ticker, "side": "close", "qty": abs(held),
                                "status": str(order.status.value), "order_id": str(order.id)})

            # 2) Open the new position.
            if signal == BUY:
                actions.append(self.submit(ticker, OrderSide.BUY, self.qty))
            elif self.can_short(ticker):
                actions.append(self.submit(ticker, OrderSide.SELL, self.qty))
            else:
                actions.append({"ticker": ticker, "status": "skipped",
                                "reason": "not easy to borrow, cannot short"})
            return actions
        except APIError as error:
            # Keep the record of anything that already went through (e.g. the close).
            return actions + [{"ticker": ticker, "status": "error", "reason": str(error)}]
