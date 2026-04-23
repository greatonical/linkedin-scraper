from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen_posts (
    post_url TEXT PRIMARY KEY,
    first_seen_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS accepted_posts (
    post_url TEXT PRIMARY KEY,
    author_name TEXT,
    profile_url TEXT,
    profile_location TEXT,
    ai_country TEXT,
    ai_confidence REAL,
    score INTEGER,
    role TEXT,
    keyword TEXT,
    post_text TEXT,
    accepted_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_accepted_accepted_at ON accepted_posts(accepted_at);

CREATE TABLE IF NOT EXISTS keyword_usage (
    role TEXT NOT NULL,
    keyword TEXT NOT NULL,
    last_used_at TEXT,
    PRIMARY KEY (role, keyword)
);
"""


class Storage:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def is_seen(self, post_url: str) -> bool:
        with self._conn() as con:
            cur = con.execute("SELECT 1 FROM seen_posts WHERE post_url = ?", (post_url,))
            return cur.fetchone() is not None

    def mark_seen(self, post_url: str) -> None:
        with self._conn() as con:
            con.execute(
                "INSERT OR IGNORE INTO seen_posts (post_url) VALUES (?)",
                (post_url,),
            )

    def pick_keywords_for_run(
        self, all_pairs: list[tuple[str, str]], limit: int
    ) -> list[tuple[str, str]]:
        """Return up to `limit` (role, keyword) pairs, preferring the ones
        least-recently-used. Ensures each active role gets at least one slot
        when possible. If limit <= 0, return all pairs untouched."""
        if limit <= 0 or limit >= len(all_pairs):
            return list(all_pairs)

        with self._conn() as con:
            rows = con.execute(
                "SELECT role, keyword, last_used_at FROM keyword_usage"
            ).fetchall()
        last_used: dict[tuple[str, str], str] = {
            (r["role"], r["keyword"]): (r["last_used_at"] or "") for r in rows
        }
        # Sort: never-used first (empty string sorts earliest), then oldest.
        sorted_pairs = sorted(all_pairs, key=lambda p: last_used.get(p, ""))

        # Guarantee at least one slot per role if we have enough budget.
        roles = list(dict.fromkeys(r for r, _ in all_pairs))
        picked: list[tuple[str, str]] = []
        for role in roles:
            if len(picked) >= limit:
                break
            first = next((p for p in sorted_pairs if p[0] == role and p not in picked), None)
            if first:
                picked.append(first)
        # Fill remaining slots with the next oldest regardless of role.
        for p in sorted_pairs:
            if len(picked) >= limit:
                break
            if p not in picked:
                picked.append(p)
        return picked

    def mark_keyword_used(self, role: str, keyword: str) -> None:
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO keyword_usage (role, keyword, last_used_at)
                VALUES (?, ?, datetime('now'))
                ON CONFLICT(role, keyword) DO UPDATE SET last_used_at = datetime('now')
                """,
                (role, keyword),
            )

    def record_accepted(self, row: dict) -> None:
        cols = (
            "post_url", "author_name", "profile_url", "profile_location",
            "ai_country", "ai_confidence", "score", "role", "keyword", "post_text",
        )
        placeholders = ",".join("?" for _ in cols)
        with self._conn() as con:
            con.execute(
                f"INSERT OR REPLACE INTO accepted_posts ({','.join(cols)}) VALUES ({placeholders})",
                tuple(row.get(c) for c in cols),
            )
