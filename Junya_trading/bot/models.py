from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional


@dataclass
class Position:
    symbol: str
    side: str
    amount: float
    entry_price: float
    mark_price: float
    leverage: int
    unrealized_pnl: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DecisionLog:
    kind: str
    symbol: str
    decision: Dict[str, Any]
    ts: str = datetime.now(timezone.utc).isoformat()

    def to_record(self) -> Dict[str, Any]:
        return {
            "ts": self.ts,
            "kind": self.kind,
            "symbol": self.symbol,
            "decision": self.decision,
        }


@dataclass
class TradeState:
    is_active: bool
    balance: float
    positions: list[Dict[str, Any]]
    aggression: str
    money_ratio: str
    leverage: str
    ai_model: str
    last_entry_ts: int
    last_exit_ts: int

    @classmethod
    def default(cls) -> "TradeState":
        return cls(
            is_active=False,
            balance=0.0,
            positions=[],
            aggression="balanced",
            money_ratio="50%",
            leverage="20x",
            ai_model="minimax",
            last_entry_ts=0,
            last_exit_ts=0,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TradeState":
        d = cls.default().to_dict()
        d.update(data or {})
        return cls(**d)
