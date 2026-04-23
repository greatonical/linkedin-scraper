from __future__ import annotations

import logging
import os

import httpx

log = logging.getLogger(__name__)

ROLE_LABELS = {
    "media_buyer": "Media Buyer",
    "blockchain": "Blockchain / Web3",
    "devops": "DevOps / SRE",
    "backend": "Backend Engineer",
    "frontend": "Frontend Engineer",
    "software_engineering": "Software Engineering",
    "copywriter": "Copywriter",
}


class TelegramNotifier:
    def __init__(
        self,
        bot_token: str | None = None,
        chat_ids: list[str] | str | None = None,
    ) -> None:
        self.bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
        raw_ids = chat_ids if chat_ids is not None else os.getenv("TELEGRAM_CHAT_ID", "")
        if isinstance(raw_ids, str):
            self.chat_ids = [cid.strip() for cid in raw_ids.split(",") if cid.strip()]
        else:
            self.chat_ids = [str(cid).strip() for cid in raw_ids if str(cid).strip()]
        if not self.bot_token or not self.chat_ids:
            raise RuntimeError(
                "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set "
                "(comma-separated IDs supported)"
            )
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    def send_alert(
        self,
        role: str,
        country: str | None,
        post_text: str,
        post_url: str,
        score: int,
        keyword: str | None = None,
        work_mode: str | None = None,
    ) -> bool:
        snippet = (post_text or "").strip().replace("\n", " ")
        if len(snippet) > 200:
            snippet = snippet[:200].rstrip() + "…"

        role_label = ROLE_LABELS.get(role, role.replace("_", " ").title())
        lines = [
            "🚨 New Hiring Lead",
            "",
            f"Role: {role_label}",
            f"Location: {country or 'Unknown'}",
            f"Score: {score}",
        ]
        if work_mode and work_mode != "unknown":
            lines.append(f"Work: {work_mode.title()}")
        if keyword:
            lines.append(f"Matched: {keyword}")
        lines += ["", f"Post: {snippet}", ""]
        # Synthetic dedup keys look like "<profile_url>#post-<hash>" — strip the
        # hash fragment so Telegram opens the author's profile (LinkedIn hides
        # direct post URLs on search cards).
        clean_url = post_url.split("#post-")[0] if post_url else ""
        if clean_url.startswith("linkedin://"):
            lines.append("Link: (LinkedIn hid this post's URL)")
        elif "#post-" in (post_url or ""):
            lines.append(f"Author: {clean_url}")
        else:
            lines.append(f"Link: {clean_url}")
        message = "\n".join(lines)

        all_ok = True
        for chat_id in self.chat_ids:
            try:
                r = httpx.post(
                    f"{self.base_url}/sendMessage",
                    json={
                        "chat_id": chat_id,
                        "text": message,
                        "disable_web_page_preview": False,
                    },
                    timeout=15,
                )
                r.raise_for_status()
            except httpx.HTTPError as e:
                log.error("Telegram send to %s failed: %s", chat_id, e)
                all_ok = False
        return all_ok
