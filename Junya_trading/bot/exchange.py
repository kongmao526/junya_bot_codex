from __future__ import annotations

import logging
from typing import Any, Dict, List

import ccxt
import pandas as pd

from bot.models import Position

logger = logging.getLogger(__name__)


class Exchange:
    def __init__(
        self,
        api_key: str,
        secret: str,
        password: str,
        dry_run: bool = True,
    ) -> None:
        self.dry_run = dry_run
        self.client = ccxt.bitget(
            {
                "apiKey": api_key,
                "secret": secret,
                "password": password,
                "enableRateLimit": True,
                "options": {
                    "defaultType": "swap",
                },
            }
        )
        if not self.dry_run:
            self.client.load_markets()

    def get_balance(self) -> float:
        if self.dry_run:
            return 1000.0
        balance = self.client.fetch_balance()
        usdt = balance.get("USDT", {})
        if isinstance(usdt, dict):
            # Use total margin first for sizing consistency, fallback to free.
            for key in ("total", "free"):
                value = usdt.get(key)
                if value is not None:
                    return max(0.0, float(value))

        totals = balance.get("total", {})
        if isinstance(totals, dict) and totals.get("USDT") is not None:
            return max(0.0, float(totals["USDT"]))

        return 0.0

    def get_positions(self, symbol: str) -> List[Position]:
        if self.dry_run:
            return []

        raw_positions = self.client.fetch_positions([symbol])
        positions: List[Position] = []
        for p in raw_positions:
            contracts = float(p.get("contracts") or 0.0)
            if abs(contracts) < 1e-9:
                continue
            side = str(p.get("side") or "long").upper()
            positions.append(
                Position(
                    symbol=symbol,
                    side=side,
                    amount=abs(contracts),
                    entry_price=float(p.get("entryPrice") or 0.0),
                    mark_price=float(p.get("markPrice") or 0.0),
                    leverage=int(float(p.get("leverage") or 1)),
                    unrealized_pnl=float(p.get("unrealizedPnl") or 0.0),
                )
            )
        return positions

    def get_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> pd.DataFrame:
        rows = self.client.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        df = pd.DataFrame(
            rows,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
        )
        return df

    def set_leverage(self, leverage: int, symbol: str) -> Dict[str, Any]:
        if self.dry_run:
            logger.info("[DRY RUN] set leverage=%s on %s", leverage, symbol)
            return {"ok": True, "dry_run": True}
        return self.client.set_leverage(leverage, symbol)

    def create_order(
        self, symbol: str, side: str, amount: float, params: Dict[str, Any] | None = None
    ) -> Dict[str, Any]:
        if self.dry_run:
            logger.info("[DRY RUN] market order %s %s amount=%s", side, symbol, amount)
            return {"id": "dry-run-order", "status": "closed", "filled": amount}
        return self.client.create_market_order(symbol, side.lower(), amount, params=params or {})

    def close_position(self, symbol: str, side: str, amount: float) -> Dict[str, Any]:
        close_side = "sell" if side.upper() == "LONG" else "buy"
        return self.create_order(symbol, close_side, amount, params={"reduceOnly": True})

    def fetch_ticker(self, symbol: str) -> Dict[str, Any]:
        return self.client.fetch_ticker(symbol)

    def normalize_amount(self, symbol: str, amount: float) -> float:
        if amount <= 0:
            return 0.0
        if self.dry_run:
            return max(round(float(amount), 6), 0.0)

        if symbol not in self.client.markets:
            self.client.load_markets()
        market = self.client.market(symbol)
        min_amount = ((market.get("limits") or {}).get("amount") or {}).get("min") or 0.0
        if float(amount) < float(min_amount):
            return 0.0

        precise = float(self.client.amount_to_precision(symbol, float(amount)))
        if precise < float(min_amount):
            return 0.0
        return precise
