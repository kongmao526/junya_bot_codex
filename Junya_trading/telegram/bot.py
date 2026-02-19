from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import requests

from bot.storage import read_status, update_status

logger = logging.getLogger(__name__)


@dataclass
class TelegramController:
    token: str
    chat_id: str
    status_path: Path

    @property
    def base(self) -> str:
        return f"https://api.telegram.org/bot{self.token}"

    def send_message(self, text: str) -> None:
        if not self.token or not self.chat_id:
            return
        try:
            requests.post(
                f"{self.base}/sendMessage",
                json={"chat_id": self.chat_id, "text": text},
                timeout=10,
            ).raise_for_status()
        except Exception as exc:  # pragma: no cover
            logger.warning("Telegram send failed: %s", exc)

    def poll_forever(self) -> None:
        if not self.token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN is required")

        offset = 0
        while True:
            try:
                resp = requests.get(
                    f"{self.base}/getUpdates",
                    params={"timeout": 30, "offset": offset},
                    timeout=35,
                )
                resp.raise_for_status()
                data = resp.json()
                updates: List[Dict] = data.get("result", [])

                for up in updates:
                    offset = up["update_id"] + 1
                    self._handle_update(up)
            except Exception as exc:  # pragma: no cover
                logger.warning("Telegram polling error: %s", exc)
                time.sleep(3)

    def _handle_update(self, up: Dict) -> None:
        msg = up.get("message", {})
        text = (msg.get("text") or "").strip()
        chat = msg.get("chat", {})
        from_chat_id = str(chat.get("id", ""))
        if self.chat_id and from_chat_id != str(self.chat_id):
            return

        if not text.startswith("/"):
            return

        args = text.split()
        cmd = args[0].lower()
        value = args[1] if len(args) > 1 else ""

        status = read_status(self.status_path)

        if cmd == "/start":
            self.send_message("Junya Bot 已连接。可用命令: /status /balance /positions /start_bot /stop_bot")
            return

        if cmd == "/status":
            self.send_message(
                f"状态: {'运行中' if status.is_active else '已停止'}\n"
                f"风格: {status.aggression}\n"
                f"资金: {status.money_ratio}\n"
                f"杠杆: {status.leverage}\n"
                f"AI: {status.ai_model}"
            )
            return

        if cmd == "/balance":
            self.send_message(f"当前余额: {status.balance:.2f} USDT")
            return

        if cmd == "/positions":
            if not status.positions:
                self.send_message("当前无持仓")
            else:
                self.send_message("持仓:\n" + json.dumps(status.positions, ensure_ascii=False, indent=2))
            return

        if cmd == "/start_bot":
            update_status(self.status_path, lambda s: self._set_active(s, True))
            self.send_message("机器人已开启")
            return

        if cmd == "/stop_bot":
            update_status(self.status_path, lambda s: self._set_active(s, False))
            self.send_message("机器人已停止")
            return

        if cmd == "/set_aggression":
            mapping = {"保守": "conservative", "平衡": "balanced", "激进": "aggressive"}
            candidate = mapping.get(value, value).strip().lower() if value else ""
            if candidate not in {"conservative", "balanced", "aggressive"}:
                self.send_message("参数错误。用法: /set_aggression conservative|balanced|aggressive")
                return
            update_status(self.status_path, lambda s: self._set_aggression(s, candidate))
            self.send_message(f"交易风格已更新: {candidate}")
            return

        if cmd == "/set_money":
            if not value:
                self.send_message("参数错误。用法: /set_money 20-100 或 /set_money auto")
                return
            v = value.lower().strip().replace("%", "")
            if v == "auto":
                value_to_set = "auto"
            else:
                try:
                    ratio = int(float(v))
                except ValueError:
                    self.send_message("参数错误。用法: /set_money 20-100 或 /set_money auto")
                    return
                if ratio < 20 or ratio > 100:
                    self.send_message("资金比例超范围，请输入 20-100。")
                    return
                value_to_set = f"{ratio}%"
            update_status(self.status_path, lambda s: self._set_money_ratio(s, value_to_set))
            self.send_message(f"开仓资金已更新: {value_to_set}")
            return

        if cmd == "/set_leverage":
            if not value:
                self.send_message("参数错误。用法: /set_leverage 5-50 或 /set_leverage auto")
                return
            v = value.lower().strip().replace("x", "")
            if v == "auto":
                value_to_set = "auto"
            else:
                try:
                    leverage = int(float(v))
                except ValueError:
                    self.send_message("参数错误。用法: /set_leverage 5-50 或 /set_leverage auto")
                    return
                if leverage < 5 or leverage > 50:
                    self.send_message("杠杆超范围，请输入 5-50。")
                    return
                value_to_set = f"{leverage}x"
            update_status(self.status_path, lambda s: self._set_leverage(s, value_to_set))
            self.send_message(f"杠杆已更新: {value_to_set}")
            return

        self.send_message("未知命令")

    @staticmethod
    def _set_active(state, active: bool):
        state.is_active = active
        return state

    @staticmethod
    def _set_aggression(state, value: str):
        state.aggression = value
        return state

    @staticmethod
    def _set_money_ratio(state, value: str):
        state.money_ratio = value
        return state

    @staticmethod
    def _set_leverage(state, value: str):
        state.leverage = value
        return state
