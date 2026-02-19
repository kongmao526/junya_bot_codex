from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Dict

import requests

logger = logging.getLogger(__name__)


@dataclass
class AIContext:
    symbol: str
    ind_1d: Dict[str, Any]
    ind_1h: Dict[str, Any]
    ind_5m: Dict[str, Any]
    current_pos: Dict[str, Any]
    aggression: str


class AIDecision:
    def __init__(
        self,
        model: str,
        minimax_api_key: str = "",
        deepseek_api_key: str = "",
        gemini_api_key: str = "",
        timeout_sec: int = 20,
    ) -> None:
        self.model = model
        self.timeout_sec = timeout_sec
        self.minimax_api_key = minimax_api_key
        self.deepseek_api_key = deepseek_api_key
        self.gemini_api_key = gemini_api_key

    def get_entry_decision(
        self, symbol, ind_1d, ind_1h, ind_5m, current_pos, aggression
    ) -> Dict:
        payload = {
            "task": "entry",
            "symbol": symbol,
            "ind_1d": ind_1d,
            "ind_1h": ind_1h,
            "ind_5m": ind_5m,
            "current_pos": current_pos,
            "aggression": aggression,
            "response_schema": {
                "action": "OPEN_LONG/OPEN_SHORT/WAIT",
                "regime": "BULL/BEAR/RANGE",
                "stop_loss": "0.5%",
                "take_profit": "2%",
                "position_ratio": "50%",
                "leverage": "20x",
                "rationale": "1... 2... 3...",
            },
        }
        raw = self._call_model(payload)
        parsed = self._safe_parse_json(raw)
        if not parsed:
            return self._heuristic_entry(symbol, ind_1h, ind_5m, aggression)

        return {
            "action": self._normalize_entry_action(parsed.get("action", "WAIT")),
            "regime": parsed.get("regime", ind_1h.get("trend", "RANGE")),
            "stop_loss": parsed.get("stop_loss", "0.8%"),
            "take_profit": parsed.get("take_profit", "1.6%"),
            "position_ratio": parsed.get("position_ratio", "50%"),
            "leverage": parsed.get("leverage", "20x"),
            "rationale": parsed.get("rationale", "AI returned partial response"),
        }

    def get_exit_decision(self, symbol, ind_1h, ind_5m, current_pos) -> Dict:
        payload = {
            "task": "exit",
            "symbol": symbol,
            "ind_1h": ind_1h,
            "ind_5m": ind_5m,
            "current_pos": current_pos,
            "response_schema": {
                "action": "CLOSE/HOLD",
                "rationale": "1... 2... 3...",
            },
        }
        raw = self._call_model(payload)
        parsed = self._safe_parse_json(raw)
        if not parsed:
            return self._heuristic_exit(ind_5m, current_pos)

        return {
            "action": self._normalize_exit_action(parsed.get("action", "HOLD")),
            "rationale": parsed.get("rationale", "AI returned partial response"),
        }

    def _call_model(self, payload: Dict[str, Any]) -> str:
        try:
            if self.model == "deepseek" and self.deepseek_api_key:
                return self._call_deepseek(payload)
            if self.model == "gemini" and self.gemini_api_key:
                return self._call_gemini(payload)
            if self.model == "minimax" and self.minimax_api_key:
                return self._call_minimax(payload)
        except Exception as exc:  # pragma: no cover
            logger.exception("AI model call failed: %s", exc)

        logger.warning("No valid AI key/model call available, using heuristic fallback")
        return ""

    def _call_deepseek(self, payload: Dict[str, Any]) -> str:
        url = "https://api.deepseek.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.deepseek_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": "deepseek-chat",
            "messages": [
                {
                    "role": "system",
                    "content": "You are a trading decision engine. Return strict JSON only.",
                },
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "temperature": 0.2,
        }
        r = requests.post(url, headers=headers, json=body, timeout=self.timeout_sec)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]

    def _call_gemini(self, payload: Dict[str, Any]) -> str:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-1.5-flash:generateContent"
        )
        headers = {"Content-Type": "application/json"}
        params = {"key": self.gemini_api_key}
        body = {
            "contents": [{"parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
            "generationConfig": {"temperature": 0.2},
        }
        r = requests.post(
            url, headers=headers, params=params, json=body, timeout=self.timeout_sec
        )
        r.raise_for_status()
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_minimax(self, payload: Dict[str, Any]) -> str:
        url = "https://api.minimax.chat/v1/text/chatcompletion_v2"
        headers = {
            "Authorization": f"Bearer {self.minimax_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": "abab6.5-chat",
            "messages": [
                {
                    "sender_type": "USER",
                    "text": json.dumps(payload, ensure_ascii=False),
                }
            ],
            "temperature": 0.2,
        }
        r = requests.post(url, headers=headers, json=body, timeout=self.timeout_sec)
        r.raise_for_status()
        data = r.json()
        reply = data.get("reply", "")
        if isinstance(reply, dict):
            return str(reply.get("text", ""))
        return str(reply)

    def _safe_parse_json(self, text: str) -> Dict[str, Any]:
        if not text:
            return {}
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.startswith("json"):
                text = text[4:].strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}")
            if 0 <= start < end:
                try:
                    return json.loads(text[start : end + 1])
                except json.JSONDecodeError:
                    return {}
            return {}

    def _heuristic_entry(self, symbol: str, ind_1h: Dict, ind_5m: Dict, aggression: str) -> Dict:
        trend = ind_1h.get("trend", "RANGE")
        rsi = float(ind_5m.get("rsi", 50.0))
        adx = float(ind_1h.get("adx", 20.0))

        action = "WAIT"
        if trend == "BULL" and rsi < 65 and adx > 18:
            action = "OPEN_LONG"
        elif trend == "BEAR" and rsi > 35 and adx > 18:
            action = "OPEN_SHORT"

        if aggression == "conservative" and trend == "RANGE":
            action = "WAIT"

        ratio = "50%"
        leverage = "20x"
        if aggression == "aggressive":
            ratio = "70%"
            leverage = "30x"

        return {
            "action": action,
            "regime": trend,
            "stop_loss": "0.8%",
            "take_profit": "1.8%",
            "position_ratio": ratio,
            "leverage": leverage,
            "rationale": "Heuristic fallback: trend/RSI/ADX based decision.",
        }

    def _heuristic_exit(self, ind_5m: Dict, current_pos: Dict[str, Any]) -> Dict:
        side = str(current_pos.get("side", "")).upper()
        rsi = float(ind_5m.get("rsi", 50.0))
        should_close = (side == "LONG" and rsi >= 72) or (side == "SHORT" and rsi <= 28)
        return {
            "action": "CLOSE" if should_close else "HOLD",
            "rationale": "Heuristic fallback by 5m RSI extreme.",
        }

    @staticmethod
    def _normalize_entry_action(raw: Any) -> str:
        v = str(raw or "").strip().upper()
        if v in {"OPEN_LONG", "OPEN_SHORT", "WAIT"}:
            return v
        return "WAIT"

    @staticmethod
    def _normalize_exit_action(raw: Any) -> str:
        v = str(raw or "").strip().upper()
        if v in {"CLOSE", "HOLD"}:
            return v
        return "HOLD"
