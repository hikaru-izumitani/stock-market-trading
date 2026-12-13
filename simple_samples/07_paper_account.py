"""Sample 7: look at the Alpaca PAPER account. This script places NO orders.

Used in final_project/broker.py -> AlpacaPaperBroker
Needs the keys in final_project/.env

References (for further study):
- Alpaca - Trading API with alpaca-py: https://docs.alpaca.markets/docs/alpaca-py-trading-api
- alpaca-py positions: https://alpaca.markets/sdks/python/api_reference/trading/positions.html
- alpaca-py assets (shortable, easy_to_borrow): https://alpaca.markets/sdks/python/api_reference/trading/assets.html
- Alpaca - Paper Trading: https://docs.alpaca.markets/docs/trading/paper-trading/
- Alpaca - API key security, paper (PK) vs live (AK): https://alpaca.markets/learn/api-key-security-best-practices-for-alpaca-builders
"""

import os
from pathlib import Path

from alpaca.trading.client import TradingClient
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / "final_project" / ".env")
api_key = os.getenv("APCA_API_KEY_ID") or os.getenv("APCA_API_KEY")
secret_key = os.getenv("APCA_API_SECRET_KEY") or os.getenv("APCA_SECRET_KEY")

if not api_key.startswith("PK"):          # paper keys start with PK, live keys with AK
    raise SystemExit("Not a paper key. Stopping.")

client = TradingClient(api_key, secret_key, paper=True)   # paper=True -> paper-api.alpaca.markets

account = client.get_account()
print(f"Cash: ${float(account.cash):,.2f}   Equity: ${float(account.equity):,.2f}")

print("\nOpen positions (qty > 0 = long, qty < 0 = short):")
for p in client.get_all_positions():
    print(f"  {p.symbol:5} qty={p.qty:>4}  entry=${float(p.avg_entry_price):.2f}  "
          f"unrealized P/L=${float(p.unrealized_pl):.2f}")

print("\nOrders still waiting to be filled:")
for o in client.get_orders(filter=GetOrdersRequest(status=QueryOrderStatus.OPEN)):
    print(f"  {o.symbol:5} {o.side.value:4} qty={o.qty}  status={o.status.value}")

asset = client.get_asset("TSLA")
print(f"\nCan we short TSLA? shortable={asset.shortable}, easy_to_borrow={asset.easy_to_borrow}")
