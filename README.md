# LinkedIn Hiring Alert Bot

Monitors LinkedIn content search for hiring posts, strictly filters to US / UK / Canada / approved Europe, and sends alerts to Telegram.

## Features
- Configurable roles and keywords (`config.json`)
- Pluggable AI providers: **Claude**, **OpenAI**, **Groq**, **Gemini**, **OpenRouter**
- Strict country filter + tiered scoring (only alerts if score ≥ min)
- SQLite dedup so you never get the same post twice
- Playwright with persistent logged-in session
- Telegram alerts

---

## Setup

### 1. Install
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

### 2. Configure
```bash
cp .env.example .env
# Edit .env and fill in: API keys for whichever provider(s) you use,
# plus TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
```

Edit [config.json](config.json):
- `active_roles` — list of role buckets to run, e.g. `["media_buyer", "software_engineering"]`. Alerts show which role matched each post.
- `roles.<role>` — list of search keywords for that role
- `ai.provider` — one of: `claude`, `openai`, `groq`, `gemini`, `openrouter`
- `ai.model` — override the default model (or leave `null` for the provider default)
- `scraper.headless` — `true` runs Chromium without a window (use for cron). `false` shows the browser (use for debugging/captcha solving).
- `scraper.max_keywords_per_run` — caps how many (role, keyword) searches run per pass. 0 = no cap. The bot rotates through the pool across runs, least-recently-used first, and guarantees each active role gets at least one slot per run.
- `scraper.shuffle_keywords` — randomize order within a run so the pattern isn't predictable.
- `scraper.between_keyword_delay_{min,max}_s` — randomized delay between queries (bump higher if you're running many keywords per run to avoid rate limits).

### 3. Log in to LinkedIn (one time)
```bash
python -m scripts.login
```
Log in manually in the browser window (including 2FA), then press Enter in the terminal. Session is saved to `data/session/storage_state.json`.

### 4. Run
```bash
python -m src.main
```

---

## Switching AI providers

Change one line in [config.json](config.json):
```json
"ai": { "provider": "groq", "model": null }
```

Provider defaults:
| Provider   | Default model                   | Env var              |
|------------|---------------------------------|----------------------|
| claude     | claude-haiku-4-5-20251001       | ANTHROPIC_API_KEY    |
| openai     | gpt-4o-mini                     | OPENAI_API_KEY       |
| groq       | llama-3.3-70b-versatile         | GROQ_API_KEY         |
| gemini     | gemini-2.0-flash                | GEMINI_API_KEY       |
| openrouter | anthropic/claude-haiku-4.5      | OPENROUTER_API_KEY   |

Set `ai.model` in config.json to any model string the provider supports.

---

## Scheduling (cron, every 45 min)

```cron
*/45 * * * * cd /Users/admin/Documents/Projects/BotsProjects/linkedin-scraper-bot && .venv/bin/python -m src.main >> logs/run.log 2>&1
```

Set `scraper.headless: true` in config.json before enabling cron.

---

## Project structure

```
src/
  main.py              # orchestrator
  scraper.py           # Playwright: login session, scroll, extract
  providers/           # pluggable AI layer
    base.py
    claude.py
    openai_compat.py   # OpenAI + Groq + OpenRouter
    gemini.py
    factory.py
  geo_filter.py        # country normalization + strict filter + scoring
  storage.py           # SQLite: dedup + accepted posts log
  telegram.py          # alert sender
  config.py            # config + env loading
scripts/
  login.py             # one-time LinkedIn session capture
data/
  posts.db             # SQLite (created at runtime)
  session/             # Playwright storage state
config.json
.env
```

---

## Notes & caveats
- LinkedIn aggressively flags scrapers. The scraper uses randomized delays and a real logged-in session, but running too frequently or scraping too many keywords per run can get your account throttled. Start conservative.
- Content-search CSS selectors drift. If extraction starts returning empty posts, selectors in [src/scraper.py](src/scraper.py) need updating.
- The profile-location field on content-search cards is often just the author's tagline; treat it as a hint and rely on AI inference from the post text itself.
