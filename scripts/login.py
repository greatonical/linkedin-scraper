"""One-time helper to log in to LinkedIn and create a persistent browser profile.

Run:   python -m scripts.login

Opens a visible Chromium window using a persistent profile directory
(data/profile/ by default). Log in manually — including any 2FA / checkpoint.
The profile keeps cookies, localStorage, IndexedDB, and service workers, so
subsequent runs of the bot reuse the exact same authenticated browser state
and LinkedIn sees a stable returning user instead of a "fresh" session.

You can close the browser window yourself, or press Enter in the terminal.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()


def main() -> None:
    profile_dir = Path(os.getenv("PROFILE_DIR", "data/profile"))
    profile_dir.mkdir(parents=True, exist_ok=True)
    print(f"Using profile dir: {profile_dir.resolve()}")

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=False,
            viewport={"width": 1400, "height": 900},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://www.linkedin.com/login")
        print("\n[1] Log into LinkedIn in the browser window (including 2FA).")
        print("[2] Wait until you can see your LinkedIn feed/home page.")
        print("[3] Press Enter here to close and save the profile.")
        try:
            input()
        except EOFError:
            pass
        ctx.close()
        print(f"Profile saved at: {profile_dir}")


if __name__ == "__main__":
    main()
