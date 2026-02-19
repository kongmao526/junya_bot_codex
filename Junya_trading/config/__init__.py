from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional


class AIModel(str, Enum):
    MINIMAX = "minimax"
    DEEPSEEK = "deepseek"
    GEMINI = "gemini"


class Aggression(str, Enum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


@dataclass(frozen=True)
class Settings:
    bitget_api_key: str
    bitget_secret: str
    bitget_password: str

    minimax_api_key: str
    deepseek_api_key: str
    gemini_api_key: str

    symbol: str
    money_ratio: str
    leverage: str
    ai_model: AIModel
    aggression: Aggression
    env: str
    dry_run: bool

    telegram_bot_token: str
    telegram_chat_id: str

    data_dir: Path
    status_path: Path
    decisions_path: Path

    @property
    def has_any_ai_key(self) -> bool:
        return any([self.minimax_api_key, self.deepseek_api_key, self.gemini_api_key])


def _read_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    for line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _normalize_symbol(raw: str) -> str:
    raw = raw.strip().upper()
    if raw == "ETH":
        return "ETH/USDT:USDT"
    if raw == "ETH/USDT":
        return "ETH/USDT:USDT"
    return raw


def _parse_bool(value: Optional[str], default: bool = False) -> bool:
    if value is None:
        return default
    return value.lower().strip() in {"1", "true", "yes", "on"}


def load_settings(project_root: Path) -> Settings:
    _read_dotenv(project_root / ".env")

    ai_model_raw = os.getenv("AI_MODEL", "minimax").lower().strip()
    aggression_raw = os.getenv("AGGRESSION", "balanced").lower().strip()

    try:
        ai_model = AIModel(ai_model_raw)
    except ValueError:
        ai_model = AIModel.MINIMAX

    try:
        aggression = Aggression(aggression_raw)
    except ValueError:
        aggression = Aggression.BALANCED

    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        bitget_api_key=os.getenv("BITGET_API_KEY", ""),
        bitget_secret=os.getenv("BITGET_SECRET", ""),
        bitget_password=os.getenv("BITGET_PASSWORD", ""),
        minimax_api_key=os.getenv("MINIMAX_API_KEY", ""),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        symbol=_normalize_symbol(os.getenv("SYMBOLS", "ETH")),
        money_ratio=os.getenv("MONEY_RATIO", "50%"),
        leverage=os.getenv("LEVERAGE", "20x"),
        ai_model=ai_model,
        aggression=aggression,
        env=os.getenv("ENV", "production"),
        dry_run=_parse_bool(os.getenv("DRY_RUN"), default=True),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        data_dir=data_dir,
        status_path=data_dir / "status.json",
        decisions_path=data_dir / "decisions.jsonl",
    )
