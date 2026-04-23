# LinkedIn Hiring Alert Bot

Monitors LinkedIn content search for hiring posts, filters to US / UK / Canada / approved Europe and to remote roles, and sends alerts to Telegram.

## Features

- **Multi-role scraping** — configurable role buckets (media_buyer, blockchain, devops, backend, frontend, etc.) with per-role keyword lists. Alerts are tagged with the matching role.
- **Pluggable AI providers** — Claude, OpenAI, Groq, Gemini, OpenRouter. Swap via one config line.
- **Strict geo filter + tiered scoring** — tier-1 (US/UK/Canada), tier-2 (Western Europe), tier-3 (Eastern Europe). Only alerts when `score ≥ min_score`.
- **Remote-only gate** — AI classifies each post as remote / hybrid / onsite / unknown. Onsite posts are rejected by default (toggleable).
- **Persistent Playwright profile** — full Chromium user-data-dir at `data/profile/`. LinkedIn sees a stable returning browser rather than a fresh session each run.
- **Synthetic post-URL dedup** — LinkedIn hides real post URNs from search cards, so dedup uses `profile_url + sha1(text[:200])`. Stable across runs, one alert per unique post.
- **Keyword rotation** — with `max_keywords_per_run` set, the bot picks least-recently-used (role, keyword) pairs each pass, guaranteeing each active role gets at least one slot. Spreads load and avoids looking robotic.
- **Multi-chat Telegram alerts** — `TELEGRAM_CHAT_ID` supports comma-separated IDs to broadcast to multiple recipients.
- **SQLite dedup + usage tracking** — `posts.db` stores `seen_posts`, `accepted_posts`, and `keyword_usage` for rotation state.

---

## Setup

### 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

### 2. Configure secrets

```bash
cp .env.example .env
```

Edit [.env](.env) and fill in:

- **One** AI provider key — `GROQ_API_KEY` is the easiest (free, no credit card, generous rate limits)
- `TELEGRAM_BOT_TOKEN` — from [@BotFather](https://t.me/BotFather)
- `TELEGRAM_CHAT_ID` — your chat ID (comma-separated for multiple recipients). Find it by messaging your bot then opening `https://api.telegram.org/bot<TOKEN>/getUpdates`

### 3. Configure behavior

Edit [config.json](config.json). Key sections:

| Section | Field | Purpose |
|---|---|---|
| **Top level** | `active_roles` | List of role buckets to run, e.g. `["media_buyer", "backend"]` |
|  | `roles.<role>` | Keyword list per role |
|  | `allowed_countries` | Countries that pass the geo filter |
|  | `allowed_keywords` | Post-text keywords that force a geo-pass (e.g. `"Remote US"`, `"EU only"`) |
| **`scoring`** | `tier1/2/3_countries` + `_score` | Country → score mapping |
|  | `min_score` | Minimum score to accept. Raise for stricter filtering. |
|  | `min_confidence` | AI confidence threshold (0.0–1.0) |
|  | `require_remote` | `true` rejects onsite posts. Default on. |
|  | `allow_hybrid` | `true` lets hybrid pass alongside remote |
|  | `allow_unknown_work_mode` | `true` passes posts where remote-status is unclear (wider net) |
| **`scraper`** | `headless` | `true` = no browser window (cron), `false` = visible (debug) |
|  | `posts_per_keyword` | Posts to extract per search (default 12) |
|  | `scroll_delay_*_ms` | Randomized scroll pacing |
|  | `between_keyword_delay_*_s` | Randomized wait between searches |
|  | `max_keywords_per_run` | Cap on (role, keyword) searches per pass. 0 = run all. |
|  | `shuffle_keywords` | Randomize order within a run |
| **`ai`** | `provider` | `claude` / `openai` / `groq` / `gemini` / `openrouter` |
|  | `model` | Override model ID, or `null` for provider default |

### 4. Log in to LinkedIn (one time)

```bash
python -m scripts.login
```

A Chromium window opens. Log in manually (including 2FA / any checkpoints). Once you see your feed, return to the terminal and press Enter. Your full browser profile is saved to `data/profile/` and reused by the scraper — LinkedIn sees a stable returning browser.

### 5. Smoke-test each piece

Before running the full pipeline, validate the three components in isolation:

```bash
python -m scripts.test_telegram    # sends a fake alert
python -m scripts.test_provider    # runs one hardcoded post through the AI
python -m scripts.test_scraper     # scrapes ONE keyword, prints posts, no AI/Telegram
```

### 6. Run the full pipeline

```bash
python -m src.main
```

End-of-run log line looks like: `Done. accepted=9 rejected=49 skipped=1`.

---

## AI providers

Switch by editing [config.json](config.json):

```json
"ai": { "provider": "groq", "model": "llama-3.1-8b-instant" }
```

Provider defaults and env vars:

| Provider   | Default model              | Env var              | Notes |
|------------|----------------------------|----------------------|-------|
| groq       | llama-3.3-70b-versatile    | GROQ_API_KEY         | Free, no card, ~30 req/min. Recommended. |
| claude     | claude-haiku-4-5-20251001  | ANTHROPIC_API_KEY    | Paid. Most predictable JSON output. |
| openai     | gpt-4o-mini                | OPENAI_API_KEY       | Paid. |
| gemini     | gemini-2.0-flash           | GEMINI_API_KEY       | Free tier available. |
| openrouter | anthropic/claude-haiku-4.5 | OPENROUTER_API_KEY   | Gateway to many models. Free tier is rate-limited (~50/day) unless you add $10 credit. |

Model names change — if you get a 404, check the provider's model page and update `ai.model`.

---

## Scheduling with cron

The bundled script installs a cron job using `.venv/bin/python`.

```bash
chmod +x scripts/setup_cron.sh

bash scripts/setup_cron.sh 120      # every 2 hours (recommended)
bash scripts/setup_cron.sh 90       # every 90 min
bash scripts/setup_cron.sh 180      # every 3 hours
bash scripts/setup_cron.sh remove   # uninstall
```

**Before enabling cron**, set `scraper.headless: true` in [config.json](config.json).

### macOS gotchas

- **Cron needs Full Disk Access.** System Settings → Privacy & Security → Full Disk Access → `+` → ⌘⇧G → paste `/usr/sbin/cron` → Open → toggle on.
- **Cron doesn't wake a sleeping Mac.** Either keep the Mac awake, use `caffeinate -i` around the cron command, or schedule wake with `pmset repeat wakeorpoweron ... sleep ...`.

### Verify cron is working

```bash
crontab -l                                   # confirm it registered
tail -f logs/run.log                         # watch runs live
grep "Done. accepted" logs/run.log | tail    # summary lines
```

---

## Inspecting the database

Install the **SQLite Viewer** extension (`qwtel.sqlite-viewer`) in your editor, then right-click `data/posts.db` → Open With → SQLite Viewer.

Or use the CLI:

```bash
sqlite3 data/posts.db
```

Useful queries:

```sql
-- Recent accepted leads
SELECT role, ai_country, score, substr(post_text, 1, 80)
FROM accepted_posts
ORDER BY accepted_at DESC LIMIT 20;

-- Accepts by role
SELECT role, COUNT(*) FROM accepted_posts GROUP BY role;

-- Keywords least recently used (rotation health)
SELECT role, keyword, last_used_at FROM keyword_usage ORDER BY last_used_at;

-- Dedup size
SELECT COUNT(*) FROM seen_posts;
```

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `BrowserType.launch: Executable doesn't exist` | Playwright browser not downloaded | `python -m playwright install chromium` |
| `No post bodies appeared within 15s` on every keyword | LinkedIn serving checkpoint/captcha, or session expired | Set `headless: false`, re-run `test_scraper`, solve any challenge, then re-run `scripts.login` |
| `openai.NotFoundError: Error code: 404` | Model ID changed (stealth models especially) | Update `ai.model` in config.json |
| `openai.RateLimitError: 429` on OpenRouter free tier | Hit daily 50-request cap | Switch `ai.provider` to `groq`, or add $10 OpenRouter credit |
| `accepted=0 rejected=0 skipped=N` | All posts missing URL or text — scraper selectors drifted | Run `python -m scripts.inspect_dom "keyword"`, share output |
| "Welcome Back" screen keeps appearing | Storage state stale (pre-persistent-profile) | Delete `data/session/`, re-run `scripts.login` |

If the scraper fully breaks after a LinkedIn layout change, [scripts/inspect_dom.py](scripts/inspect_dom.py) dumps the search page and probes candidate CSS selectors — start there.

---

## Project structure

```
src/
  main.py              # orchestrator: pick keywords, scrape, analyze, filter, alert
  scraper.py           # Playwright: persistent profile, scroll, extract
  providers/
    base.py            # AIProvider ABC + AnalysisResult (is_hiring, country, work_mode, confidence)
    claude.py          # Anthropic SDK
    openai_compat.py   # Shared OpenAI-format client (OpenAI, Groq, OpenRouter)
    gemini.py          # Google Gen AI SDK
    factory.py         # get_provider("name")
  geo_filter.py        # country normalization, work-mode gate, tiered scoring
  storage.py           # SQLite: seen_posts, accepted_posts, keyword_usage (rotation)
  telegram.py          # multi-chat alert sender with role labels
  config.py            # dataclass-based config + .env loader
scripts/
  login.py             # one-time LinkedIn login → persistent browser profile
  setup_cron.sh        # install/remove cron entry
  test_telegram.py     # smoke-test Telegram
  test_provider.py     # smoke-test the configured AI provider
  test_scraper.py      # smoke-test scraping (one keyword, no AI/Telegram)
  inspect_dom.py       # dump LinkedIn DOM + probe selectors (for debugging)
data/
  profile/             # Playwright persistent browser profile (cookies, storage) [gitignored]
  posts.db             # SQLite [gitignored]
logs/
  run.log              # cron output
config.json
.env                   # secrets [gitignored]
```

---

## Notes & caveats

- **LinkedIn flags scrapers aggressively.** Randomized delays and a real logged-in session help, but stay conservative: `max_keywords_per_run: 10`, cron every 2h+, `between_keyword_delay_min_s: 20` or higher.
- **Content-search CSS selectors drift.** LinkedIn's 2026 "SDUI" layout uses hashed classes; the scraper anchors on `data-testid="expandable-text-box"` + the ⋯ menu button's `aria-label` for author. If post extraction returns 0 bodies, run `scripts/inspect_dom.py` and share its output to debug.
- **Post URLs are synthetic.** LinkedIn doesn't render real post URNs on search cards anymore, so Telegram alerts link to the author's profile instead of the specific post. You can still find the post by scrolling the author's timeline.
- **Deploying to a cloud VPS is risky.** LinkedIn blocks datacenter IPs. Run locally on your home connection, or route through a residential proxy (e.g. IPRoyal) if you must deploy remotely.
- **Rate limits vary.** Groq free tier is ~30 req/min; at `posts_per_keyword: 12` and ~15 posts across 2 keywords per minute you're near the edge. Bump `between_keyword_delay_min_s` if you see 429s.
