from __future__ import annotations

import hashlib
import logging
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus, urlparse, urlunparse

from playwright.sync_api import (
    BrowserContext,
    Page,
    Playwright,
    sync_playwright,
)

from .config import ScraperConfig

log = logging.getLogger(__name__)

SEARCH_URL_TEMPLATE = (
    "https://www.linkedin.com/search/results/content/"
    "?keywords={keywords}&sortBy=%22date_posted%22"
)

# The post-body text node in LinkedIn's 2026 SDUI layout.
POST_BODY_SELECTOR = '[data-testid="expandable-text-box"]'
# The "see more" button next to a truncated post body.
SEE_MORE_SELECTOR = '[data-testid="expandable-text-button"]'

# Extract shareId=<digits> from the componentkey attribute on the post wrapper.
SHARE_ID_RE = re.compile(r"shareId=(\d+)")
# The ⋯ overflow button carries "Open control menu for post by <Author>"
POST_MENU_AUTHOR_RE = re.compile(r"Open control menu for post by (.+)$")


@dataclass
class ScrapedPost:
    post_url: str
    post_text: str
    author_name: str
    profile_url: str
    profile_location: str  # really a tagline hint in the new layout
    timestamp: str


def build_search_url(keyword: str) -> str:
    return SEARCH_URL_TEMPLATE.format(keywords=quote_plus(keyword))


def _canonical_url(url: str) -> str:
    try:
        parts = urlparse(url)
        return urlunparse((parts.scheme, parts.netloc, parts.path, "", "", ""))
    except Exception:
        return url


class LinkedInScraper:
    def __init__(self, profile_dir: str | Path, cfg: ScraperConfig) -> None:
        # Persistent browser profile directory — Chromium writes cookies,
        # localStorage, IndexedDB, service workers, etc. here between runs.
        # LinkedIn sees a stable returning browser instead of a "new" session.
        self.profile_dir = Path(profile_dir)
        self.cfg = cfg
        self._pw: Playwright | None = None
        self._ctx: BrowserContext | None = None

    def __enter__(self) -> "LinkedInScraper":
        if not self.profile_dir.exists() or not any(self.profile_dir.iterdir()):
            raise RuntimeError(
                f"Profile dir missing or empty at {self.profile_dir}. "
                "Run `python -m scripts.login` first."
            )
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=str(self.profile_dir),
            headless=self.cfg.headless,
            viewport={"width": 1400, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/129.0.0.0 Safari/537.36"
            ),
            args=[
                "--disable-blink-features=AutomationControlled",
            ],
        )
        return self

    def __exit__(self, *exc) -> None:
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()

    # ----- scraping -----

    def scrape_keyword(self, keyword: str) -> list[ScrapedPost]:
        assert self._ctx is not None
        page = self._ctx.new_page()
        url = build_search_url(keyword)
        log.info("Fetching: %s", url)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            # Wait for at least one post body, then let more hydrate.
            try:
                page.wait_for_selector(POST_BODY_SELECTOR, timeout=15_000)
            except Exception:
                log.warning("No post bodies appeared for %r within 15s", keyword)
                return []
            self._human_pause(1.5, 3.0)
            self._scroll(page)
            self._expand_all_see_more(page)
            return self._extract_posts(page)
        except Exception as e:
            log.exception("Scrape failed for %r: %s", keyword, e)
            return []
        finally:
            page.close()

    def _scroll(self, page: Page) -> None:
        target = self.cfg.posts_per_keyword
        last_count = 0
        stalls = 0
        for _ in range(25):
            page.mouse.wheel(0, random.randint(600, 1400))
            time.sleep(
                random.uniform(
                    self.cfg.scroll_delay_min_ms / 1000,
                    self.cfg.scroll_delay_max_ms / 1000,
                )
            )
            count = page.locator(POST_BODY_SELECTOR).count()
            if count >= target:
                break
            if count == last_count:
                stalls += 1
                if stalls >= 3:
                    break
            else:
                stalls = 0
            last_count = count

    def _expand_all_see_more(self, page: Page) -> None:
        """Click every visible 'see more' to get full post bodies."""
        buttons = page.locator(SEE_MORE_SELECTOR)
        n = buttons.count()
        for i in range(n):
            try:
                btn = buttons.nth(i)
                if btn.is_visible(timeout=200):
                    btn.click(timeout=800)
                    time.sleep(random.uniform(0.1, 0.3))
            except Exception:
                continue

    def _extract_posts(self, page: Page) -> list[ScrapedPost]:
        bodies = page.locator(POST_BODY_SELECTOR)
        total = bodies.count()
        take = min(total, self.cfg.posts_per_keyword)
        log.info("Found %d post bodies, extracting %d", total, take)

        results: list[ScrapedPost] = []
        for i in range(take):
            try:
                body = bodies.nth(i)
                post = self._parse_post(body)
                if post and post.post_text:
                    results.append(post)
            except Exception as e:
                log.debug("Skipping post %d: %s", i, e)
        return results

    def _parse_post(self, body_locator) -> ScrapedPost | None:
        # Get the post text.
        try:
            post_text = body_locator.inner_text(timeout=1500).strip()
        except Exception:
            return None

        # One unified DOM walk: identify the post's own container (via the ⋯
        # menu button whose aria-label carries the author), then extract URL +
        # profile + tagline from within THAT container. This prevents bleed
        # from neighbouring cards when a post has no translation-commentary
        # wrapper carrying the shareId.
        meta = body_locator.evaluate(
            """
            (el) => {
              const out = {
                postId: '', urnType: '',
                profileUrl: '', authorName: '',
                tagline: '', timestamp: '',
              };

              // Walk up until we find an ancestor that contains the ⋯ menu
              // button for THIS post. That button's aria-label is the author
              // and its presence uniquely identifies the post container.
              let container = null;
              for (let n = el.parentElement, i = 0; n && i < 25; n = n.parentElement, i++) {
                const btn = n.querySelector && n.querySelector(
                  'button[aria-label^="Open control menu for post by"]'
                );
                if (btn) { container = n; break; }
              }
              if (!container) return out;

              // Author name from the ⋯ button.
              const menuBtn = container.querySelector(
                'button[aria-label^="Open control menu for post by"]'
              );
              if (menuBtn) {
                const lbl = menuBtn.getAttribute('aria-label') || '';
                out.authorName = lbl.replace(/^Open control menu for post by\\s*/, '').trim();
              }

              // URL: search componentkey attributes inside the container for
              // the post's URN. Several spans/divs inside carry it.
              const keyed = container.querySelectorAll('[componentkey]');
              for (const node of keyed) {
                const k = node.getAttribute('componentkey') || '';
                let m = k.match(/shareId=(\\d+)/);
                if (m) { out.postId = m[1]; out.urnType = 'share'; break; }
                m = k.match(/ugcPostId=(\\d+)/) || k.match(/ugcPostUrn[^)]*?(\\d{15,})/);
                if (m) { out.postId = m[1]; out.urnType = 'ugcPost'; break; }
                m = k.match(/activityId=(\\d+)/) || k.match(/activity:(\\d+)/);
                if (m) { out.postId = m[1]; out.urnType = 'activity'; break; }
              }

              // Profile link: prefer the one whose aria-label matches the author.
              const profileLinks = Array.from(container.querySelectorAll('a[href*="/in/"]'));
              let profileLink = null;
              if (out.authorName) {
                profileLink = profileLinks.find(a => {
                  const al = (a.getAttribute('aria-label') || '').toLowerCase();
                  return al.startsWith(out.authorName.toLowerCase());
                }) || null;
              }
              if (!profileLink) profileLink = profileLinks[0] || null;
              if (profileLink) out.profileUrl = profileLink.href;

              // Tagline + timestamp from <p> tags inside the profile link.
              if (profileLink) {
                const ps = profileLink.querySelectorAll('p');
                const texts = Array.from(ps).map(p => p.innerText.trim()).filter(Boolean);
                out.tagline = texts.find(t => t.length > 15 && !/^\\d+[hmdw]/i.test(t)) || '';
                out.timestamp = texts.find(t => /^\\d+[hmdwy]\\b/i.test(t) || (/•/.test(t) && /\\d/.test(t))) || '';
              }
              return out;
            }
            """
        ) or {}

        post_id = meta.get("postId") or ""
        urn_type = meta.get("urnType") or ""
        profile_url = _canonical_url(meta.get("profileUrl") or "")
        author_name = (meta.get("authorName") or "").strip()

        if post_id and urn_type:
            post_url = f"https://www.linkedin.com/feed/update/urn:li:{urn_type}:{post_id}/"
        else:
            # LinkedIn's new search UI often omits per-post URNs. Fall back to a
            # stable synthetic dedup key: profile_url + hash(first 200 chars of text).
            # Telegram "Link" will point to the author's profile.
            text_hash = hashlib.sha1(post_text[:200].encode("utf-8")).hexdigest()[:16]
            post_url = (
                f"{profile_url}#post-{text_hash}" if profile_url
                else f"linkedin://unknown/{text_hash}"
            )

        result = ScrapedPost(
            post_url=post_url,
            post_text=post_text,
            author_name=author_name,
            profile_url=profile_url,
            profile_location=(meta.get("tagline") or "").strip(),
            timestamp=(meta.get("timestamp") or "").strip(),
        )
        log.debug(
            "parsed: id=%s type=%s text_len=%d author=%r",
            post_id or "(synthetic)", urn_type or "fallback",
            len(post_text), result.author_name,
        )
        return result

    def _human_pause(self, lo: float, hi: float) -> None:
        time.sleep(random.uniform(lo, hi))

    def sleep_between_keywords(self) -> None:
        time.sleep(
            random.uniform(
                self.cfg.between_keyword_delay_min_s,
                self.cfg.between_keyword_delay_max_s,
            )
        )
