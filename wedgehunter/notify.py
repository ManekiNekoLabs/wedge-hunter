from __future__ import annotations

import logging
from typing import Any

import pandas as pd
from telegram import Bot


def send_daily_summary(telegram_cfg: dict[str, Any], df: pd.DataFrame) -> None:
    if not telegram_cfg.get("enabled", False):
        logging.info("Telegram disabled in config.")
        return
    token = telegram_cfg.get("bot_token")
    chat_id = telegram_cfg.get("chat_id")
    if not token or not chat_id:
        logging.warning("Telegram enabled but token/chat_id missing.")
        return
    top = df.sort_values("Overall Score (0-100)", ascending=False).head(10)
    if top.empty:
        message = "WedgeHunter daily summary: no qualifying setups today."
    else:
        lines = ["WedgeHunter Daily Top Setups"]
        for _, row in top.iterrows():
            lines.append(
                f"- {row['Ticker']}/{row['Timeframe']} | Score {row['Overall Score (0-100)']} | "
                f"RSI {row['RSI Value + Curl-Up Status']} | %Upper {row['% to Upper Wedge Line']:.2f}% | "
                f"FVG {row['Nearest Bullish FVG Target']}"
            )
        message = "\n".join(lines)
    bot = Bot(token=token)
    bot.send_message(chat_id=chat_id, text=message[:4096])

