from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass
class ScoringConfig:
    tier1_countries: list[str]
    tier1_score: int
    tier2_countries: list[str]
    tier2_score: int
    tier3_countries: list[str]
    tier3_score: int
    min_score: int
    min_confidence: float
    require_remote: bool = True
    allow_hybrid: bool = False
    allow_unknown_work_mode: bool = False


@dataclass
class ScraperConfig:
    posts_per_keyword: int
    scroll_delay_min_ms: int
    scroll_delay_max_ms: int
    between_keyword_delay_min_s: int
    between_keyword_delay_max_s: int
    headless: bool
    max_keywords_per_run: int = 0  # 0 = no cap
    shuffle_keywords: bool = True


@dataclass
class AIConfig:
    provider: str
    model: str | None


@dataclass
class Config:
    active_roles: list[str]
    roles: dict[str, list[str]]
    allowed_countries: list[str]
    allowed_keywords: list[str]
    scoring: ScoringConfig
    scraper: ScraperConfig
    ai: AIConfig

    def role_keywords(self) -> list[tuple[str, str]]:
        """Return flat list of (role, keyword) pairs for all active roles."""
        pairs: list[tuple[str, str]] = []
        for role in self.active_roles:
            if role not in self.roles:
                raise ValueError(f"active role '{role}' not found in roles")
            for kw in self.roles[role]:
                pairs.append((role, kw))
        return pairs


def load_config(path: Path | str | None = None) -> Config:
    cfg_path = Path(path) if path else ROOT / "config.json"
    raw: dict[str, Any] = json.loads(cfg_path.read_text())

    # Backwards compatibility: single active_role -> list
    if "active_roles" in raw:
        active_roles = list(raw["active_roles"])
    elif "active_role" in raw:
        active_roles = [raw["active_role"]]
    else:
        raise ValueError("config.json must define active_roles or active_role")

    return Config(
        active_roles=active_roles,
        roles=raw["roles"],
        allowed_countries=raw["allowed_countries"],
        allowed_keywords=raw["allowed_keywords"],
        scoring=ScoringConfig(**raw["scoring"]),
        scraper=ScraperConfig(**raw["scraper"]),
        ai=AIConfig(**raw["ai"]),
    )


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    val = os.getenv(name, default)
    if required and not val:
        raise RuntimeError(f"Missing required env var: {name}")
    return val


def setup_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
