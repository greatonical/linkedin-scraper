"""Smoke test: scrape ONE keyword and print extracted posts. No AI, no Telegram.

Run:   python -m scripts.test_scraper "hiring meta ads"
       python -m scripts.test_scraper            # uses first keyword in active role

Runs with headless=False (default) so you can watch the browser scroll.
Prints each extracted post's fields so you can verify the CSS selectors still
work before wiring up the full pipeline.
"""
from __future__ import annotations

import os
import sys

from src.config import load_config, setup_logging
from src.scraper import LinkedInScraper


def main() -> None:
    setup_logging()
    cfg = load_config()

    keyword = sys.argv[1] if len(sys.argv) > 1 else cfg.role_keywords()[0][1]
    profile_dir = os.getenv("PROFILE_DIR", "data/profile")

    print(f"Scraping keyword: {keyword!r}")
    print(f"Profile dir:      {profile_dir}")
    print(f"Headless:         {cfg.scraper.headless}\n")

    with LinkedInScraper(profile_dir, cfg.scraper) as scraper:
        posts = scraper.scrape_keyword(keyword)

    print(f"\n=== Extracted {len(posts)} post(s) ===\n")
    for i, p in enumerate(posts, 1):
        print(f"--- Post {i} ---")
        print(f"  URL:         {p.post_url}")
        print(f"  Author:      {p.author_name}")
        print(f"  Profile URL: {p.profile_url}")
        print(f"  Location:    {p.profile_location}")
        print(f"  Timestamp:   {p.timestamp}")
        text_preview = (p.post_text[:200] + "…") if len(p.post_text) > 200 else p.post_text
        print(f"  Text:        {text_preview}\n")

    if not posts:
        print("No posts extracted. Likely causes:")
        print("  - LinkedIn CSS selectors changed → update src/scraper.py")
        print("  - Session expired → re-run `python -m scripts.login`")
        print("  - LinkedIn served a checkpoint/captcha → watch the browser")


if __name__ == "__main__":
    main()
