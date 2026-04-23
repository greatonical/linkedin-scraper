from __future__ import annotations

import logging
import os
import random

from .config import load_config, setup_logging
from .geo_filter import evaluate
from .providers import get_provider
from .scraper import LinkedInScraper
from .storage import Storage
from .telegram import TelegramNotifier

log = logging.getLogger("linkedin_bot")


def run() -> None:
    setup_logging()
    cfg = load_config()

    db_path = os.getenv("DB_PATH", "data/posts.db")
    profile_dir = os.getenv("PROFILE_DIR", "data/profile")

    storage = Storage(db_path)
    notifier = TelegramNotifier()
    provider = get_provider(cfg.ai.provider, cfg.ai.model)
    log.info(
        "AI provider: %s (%s) | roles: %s | chats: %d",
        provider.name, provider.model, cfg.active_roles, len(notifier.chat_ids),
    )

    # Build the (role, keyword) pool and pick this run's subset.
    all_pairs = cfg.role_keywords()
    run_pairs = storage.pick_keywords_for_run(
        all_pairs, cfg.scraper.max_keywords_per_run
    )
    if cfg.scraper.shuffle_keywords:
        random.shuffle(run_pairs)
    log.info("Running %d/%d keywords this pass", len(run_pairs), len(all_pairs))

    accepted = 0
    rejected = 0
    skipped = 0

    with LinkedInScraper(profile_dir, cfg.scraper) as scraper:
        for role, keyword in run_pairs:
            log.info("[%s] keyword: %r", role, keyword)
            posts = scraper.scrape_keyword(keyword)
            storage.mark_keyword_used(role, keyword)

            for post in posts:
                if not post.post_url or not post.post_text:
                    log.warning(
                        "[%s] skip: url_ok=%s text_ok=%s author=%r",
                        role, bool(post.post_url), bool(post.post_text),
                        post.author_name[:40],
                    )
                    skipped += 1
                    continue
                if storage.is_seen(post.post_url):
                    log.debug("[%s] skip (seen): %s", role, post.post_url)
                    skipped += 1
                    continue
                storage.mark_seen(post.post_url)

                try:
                    analysis = provider.analyze(post.post_text, post.profile_location)
                except Exception as e:
                    log.exception("AI analysis failed: %s", e)
                    rejected += 1
                    continue

                decision = evaluate(cfg, analysis, post.profile_location, post.post_text)
                log.info(
                    "[%s] %s -> %s (score=%d, reason=%s)",
                    role,
                    post.post_url,
                    "ACCEPT" if decision.accepted else "REJECT",
                    decision.score,
                    decision.reason,
                )

                if not decision.accepted:
                    rejected += 1
                    continue

                storage.record_accepted({
                    "post_url": post.post_url,
                    "author_name": post.author_name,
                    "profile_url": post.profile_url,
                    "profile_location": post.profile_location,
                    "ai_country": analysis.country,
                    "ai_confidence": analysis.confidence,
                    "score": decision.score,
                    "role": role,
                    "keyword": keyword,
                    "post_text": post.post_text,
                })
                notifier.send_alert(
                    role=role,
                    country=decision.country,
                    post_text=post.post_text,
                    post_url=post.post_url,
                    score=decision.score,
                    keyword=keyword,
                    work_mode=analysis.work_mode,
                )
                accepted += 1

            scraper.sleep_between_keywords()

    log.info("Done. accepted=%d rejected=%d skipped=%d", accepted, rejected, skipped)


if __name__ == "__main__":
    run()
