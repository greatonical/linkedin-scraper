"""Dump the LinkedIn search page HTML + candidate selectors to figure out
what CSS to target in scraper.py.

Run:   python -m scripts.inspect_dom "hiring meta ads"

Opens the page, scrolls a bit, then:
  1. Saves full HTML to data/debug_page.html
  2. Prints counts for several candidate selectors
  3. Prints a snippet from the first matching post card (if any)
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()

CANDIDATE_CARD_SELECTORS = [
    "div[data-urn*='urn:li:activity']",
    "div.feed-shared-update-v2",
    "li.reusable-search__result-container",
    "div.search-results-container div.update-components-actor",
    "[data-chameleon-result-urn]",
    "div.feed-shared-update-v2__description",
    "div[data-id*='urn:li:activity']",
    "article",
]

CANDIDATE_TEXT_SELECTORS = [
    "div.update-components-text",
    "span.break-words",
    "div.feed-shared-inline-show-more-text",
    "[dir='ltr']",
]

CANDIDATE_AUTHOR_SELECTORS = [
    "span.update-components-actor__title span[aria-hidden='true']",
    "span.update-components-actor__title",
    "a.update-components-actor__meta-link span",
    "span.update-components-actor__name",
]


def main() -> None:
    keyword = sys.argv[1] if len(sys.argv) > 1 else "hiring meta ads"
    session_path = Path(
        os.getenv("SESSION_STATE_PATH", "data/session/storage_state.json")
    )
    out_path = Path("data/debug_page.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    url = (
        "https://www.linkedin.com/search/results/content/"
        f"?keywords={quote_plus(keyword)}&sortBy=%22date_posted%22"
    )
    print(f"URL: {url}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        ctx = browser.new_context(
            storage_state=str(session_path),
            viewport={"width": 1400, "height": 900},
        )
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(4)
        for _ in range(5):
            page.mouse.wheel(0, 1200)
            time.sleep(1.5)

        html = page.content()
        out_path.write_text(html)
        print(f"\nSaved full HTML to: {out_path}  ({len(html):,} bytes)\n")

        print("=== Candidate CARD selectors ===")
        for sel in CANDIDATE_CARD_SELECTORS:
            try:
                c = page.locator(sel).count()
            except Exception as e:
                c = f"ERR {e}"
            print(f"  {c:>5}   {sel}")

        # Find the best card selector for further probing
        winner = None
        for sel in CANDIDATE_CARD_SELECTORS:
            try:
                if page.locator(sel).count() > 0:
                    winner = sel
                    break
            except Exception:
                continue

        if not winner:
            print("\nNo card selector matched. Inspect data/debug_page.html manually.")
        else:
            print(f"\nUsing first matching card selector: {winner}")
            first = page.locator(winner).first

            print("\n=== Candidate TEXT selectors (within first card) ===")
            for sel in CANDIDATE_TEXT_SELECTORS:
                try:
                    c = first.locator(sel).count()
                except Exception as e:
                    c = f"ERR {e}"
                print(f"  {c:>3}   {sel}")

            print("\n=== Candidate AUTHOR selectors (within first card) ===")
            for sel in CANDIDATE_AUTHOR_SELECTORS:
                try:
                    c = first.locator(sel).count()
                except Exception as e:
                    c = f"ERR {e}"
                print(f"  {c:>3}   {sel}")

            print("\n=== data-* attrs on first card ===")
            attrs = first.evaluate(
                "el => Array.from(el.attributes).map(a => [a.name, a.value])"
            )
            for k, v in attrs:
                print(f"  {k} = {v[:120]}")

            print("\n=== First card outerHTML (first 2000 chars) ===")
            outer = first.evaluate("el => el.outerHTML")
            print(outer[:2000])

        print("\nBrowser staying open 30s so you can inspect. Ctrl+C to exit early.")
        time.sleep(30)
        browser.close()


if __name__ == "__main__":
    main()
