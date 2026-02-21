from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from bot.ai_client import AIDecision
from bot.exchange import Exchange
from bot.indicators import compute_indicators
from bot.models import DecisionLog
from bot.storage import append_jsonl, read_status, update_status
from telegram.bot import TelegramController

logger = logging.getLogger(__name__)


@dataclass
class Trader:
    exchange: Exchange
    ai: AIDecision
    telegram: TelegramController
    symbol: str
    status_path: str
    decisions_path: str

    def run_cycle(self) -> None:
        status = read_status(self._status_path)
        if not status.is_active:
            logger.info("Bot is inactive, skipping cycle")
            return

        self.ai.model = self._effective_ai_model(status.ai_model)

        balance = self.exchange.get_balance()
        positions = self.exchange.get_positions(self.symbol)
        status.balance = balance
        status.positions = [p.to_dict() for p in positions]

        ind_1h = compute_indicators(self.exchange.get_ohlcv(self.symbol, "1h", limit=240))
        ind_5m = compute_indicators(self.exchange.get_ohlcv(self.symbol, "5m", limit=240))

        order_executed = False
        if positions:
            order_executed = self._handle_exit(status, positions[0], ind_1h, ind_5m)
        else:
            # 1D indicators are only required for entry decision.
            ind_1d = compute_indicators(self.exchange.get_ohlcv(self.symbol, "1d", limit=240))
            order_executed = self._handle_entry(status, ind_1d, ind_1h, ind_5m)

        # Refresh runtime state only when an order was executed.
        if order_executed:
            latest_positions = self.exchange.get_positions(self.symbol)
            status.balance = self.exchange.get_balance()
            status.positions = [p.to_dict() for p in latest_positions]

        self._persist_runtime_state(status)

    def run_forever(self) -> None:
        while True:
            try:
                self.run_cycle()
            except Exception as exc:  # pragma: no cover
                logger.exception("run_cycle failed: %s", exc)
                self.telegram.send_message(f"异常告警: {exc}")

            status = read_status(self._status_path)
            wait_seconds = 180 if status.positions else 300
            time.sleep(wait_seconds)

    @property
    def _status_path(self):
        from pathlib import Path

        return Path(self.status_path)

    @property
    def _decisions_path(self):
        from pathlib import Path

        return Path(self.decisions_path)

    def _handle_entry(self, status, ind_1d, ind_1h, ind_5m) -> bool:
        decision = self.ai.get_entry_decision(
            self.symbol,
            ind_1d,
            ind_1h,
            ind_5m,
            {},
            status.aggression,
        )
        append_jsonl(
            self._decisions_path,
            DecisionLog(kind="entry", symbol=self.symbol, decision=decision).to_record(),
        )
        self.telegram.send_message(f"AI 开仓决策: {decision}")

        action = decision.get("action", "WAIT")
        if action not in {"OPEN_LONG", "OPEN_SHORT"}:
            return False

        ticker = self.exchange.fetch_ticker(self.symbol)
        last_price = float(ticker.get("last") or ind_5m["price"])
        ratio = self._to_ratio(decision.get("position_ratio", status.money_ratio), status.money_ratio)
        lev = self._to_leverage(decision.get("leverage", status.leverage), status.leverage)

        usdt_to_use = status.balance * ratio
        if usdt_to_use <= 0:
            self.telegram.send_message("开仓取消: 余额不足或资金比例无效。")
            return False

        raw_amount = usdt_to_use * lev / max(last_price, 1e-9)
        amount = self.exchange.normalize_amount(self.symbol, raw_amount)
        if amount <= 0:
            self.telegram.send_message("开仓取消: 计算后下单数量无效。")
            return False
        side = "buy" if action == "OPEN_LONG" else "sell"

        self.exchange.set_leverage(lev, self.symbol)
        order = self.exchange.create_order(self.symbol, side, amount)

        status.last_entry_ts = int(datetime.now(timezone.utc).timestamp())
        self.telegram.send_message(
            f"开仓执行: {action} amount={amount:.4f} price={last_price:.2f} "
            f"SL={decision.get('stop_loss')} TP={decision.get('take_profit')} order={order}"
        )
        return True

    def _handle_exit(self, status, position, ind_1h, ind_5m) -> bool:
        decision = self.ai.get_exit_decision(
            self.symbol,
            ind_1h,
            ind_5m,
            position.to_dict(),
        )
        append_jsonl(
            self._decisions_path,
            DecisionLog(kind="exit", symbol=self.symbol, decision=decision).to_record(),
        )
        self.telegram.send_message(f"AI 平仓决策: {decision}")

        if decision.get("action") != "CLOSE":
            return False

        result = self.exchange.close_position(self.symbol, position.side, position.amount)
        status.last_exit_ts = int(datetime.now(timezone.utc).timestamp())
        self.telegram.send_message(
            f"平仓执行: side={position.side} amount={position.amount} result={result}"
        )
        return True

    @staticmethod
    def _to_ratio(raw: str, fallback: str) -> float:
        v = (raw or fallback or "50%").lower().strip()
        if v == "auto":
            return 0.5
        try:
            return max(0.2, min(1.0, float(v.replace("%", "")) / 100.0))
        except ValueError:
            return 0.5

    @staticmethod
    def _to_leverage(raw: str, fallback: str) -> int:
        v = (raw or fallback or "20x").lower().strip()
        if v == "auto":
            return 20
        try:
            x = int(float(v.replace("x", "")))
        except ValueError:
            x = 20
        return max(5, min(50, x))

    def _effective_ai_model(self, raw: str) -> str:
        v = (raw or "").strip().lower()
        if v in {"minimax", "deepseek", "gemini"}:
            return v
        return self.ai.model

    def _persist_runtime_state(self, runtime) -> None:
        def _merge(current):
            current.balance = runtime.balance
            current.positions = runtime.positions
            current.last_entry_ts = max(current.last_entry_ts, runtime.last_entry_ts)
            current.last_exit_ts = max(current.last_exit_ts, runtime.last_exit_ts)
            return current

        update_status(self._status_path, _merge)
