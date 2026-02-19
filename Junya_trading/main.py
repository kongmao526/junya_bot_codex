from __future__ import annotations

import argparse
import logging
import threading
from pathlib import Path

from bot.ai_client import AIDecision
from bot.exchange import Exchange
from bot.storage import ensure_data_files
from bot.trader import Trader
from config import load_settings
from telegram.bot import TelegramController


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Junya Trading Bot")
    parser.add_argument("--mode", choices=["trade", "telegram"], default="trade")
    args = parser.parse_args()

    setup_logging()
    project_root = Path(__file__).resolve().parent
    settings = load_settings(project_root)
    ensure_data_files(
        settings.status_path,
        settings.decisions_path,
        defaults={
            "aggression": settings.aggression.value,
            "money_ratio": settings.money_ratio,
            "leverage": settings.leverage,
            "ai_model": settings.ai_model.value,
        },
    )

    tg = TelegramController(
        token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
        status_path=settings.status_path,
    )

    if args.mode == "telegram":
        tg.poll_forever()
        return

    exchange = Exchange(
        api_key=settings.bitget_api_key,
        secret=settings.bitget_secret,
        password=settings.bitget_password,
        dry_run=settings.dry_run,
    )

    ai = AIDecision(
        model=settings.ai_model.value,
        minimax_api_key=settings.minimax_api_key,
        deepseek_api_key=settings.deepseek_api_key,
        gemini_api_key=settings.gemini_api_key,
    )

    # Telegram command loop in background when token is configured.
    if settings.telegram_bot_token:
        t = threading.Thread(target=tg.poll_forever, daemon=True)
        t.start()

    trader = Trader(
        exchange=exchange,
        ai=ai,
        telegram=tg,
        symbol=settings.symbol,
        status_path=str(settings.status_path),
        decisions_path=str(settings.decisions_path),
    )
    trader.run_forever()


if __name__ == "__main__":
    main()
