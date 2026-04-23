"""Smoke test: send a fake alert to Telegram.

Run:   python -m scripts.test_telegram

Verifies TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID are correct and the bot can
message you. No scraping, no AI — just the notifier.
"""
from __future__ import annotations

from src.config import setup_logging
from src.telegram import TelegramNotifier


def main() -> None:
    setup_logging()
    notifier = TelegramNotifier()
    ok = notifier.send_alert(
        role="media_buyer",
        country="United States",
        post_text=(
            "This is a smoke test from the LinkedIn hiring alert bot. "
            "If you can read this, Telegram is wired up correctly."
        ),
        post_url="https://www.linkedin.com/feed/update/urn:li:activity:0000000000/",
        score=2,
    )
    print("OK" if ok else "FAILED — check token / chat_id / bot permissions")


if __name__ == "__main__":
    main()
