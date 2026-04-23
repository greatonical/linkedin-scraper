from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .providers import AnalysisResult

COUNTRY_ALIASES: dict[str, str] = {
    "us": "United States",
    "u.s.": "United States",
    "u.s.a.": "United States",
    "usa": "United States",
    "united states": "United States",
    "united states of america": "United States",
    "america": "United States",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "england": "United Kingdom",
    "scotland": "United Kingdom",
    "wales": "United Kingdom",
    "northern ireland": "United Kingdom",
    "great britain": "United Kingdom",
    "britain": "United Kingdom",
    "united kingdom": "United Kingdom",
    "canada": "Canada",
    "germany": "Germany",
    "deutschland": "Germany",
    "france": "France",
    "netherlands": "Netherlands",
    "the netherlands": "Netherlands",
    "holland": "Netherlands",
    "spain": "Spain",
    "italy": "Italy",
    "sweden": "Sweden",
    "norway": "Norway",
    "denmark": "Denmark",
    "ireland": "Ireland",
    "switzerland": "Switzerland",
    "belgium": "Belgium",
    "austria": "Austria",
    "portugal": "Portugal",
    "finland": "Finland",
    "poland": "Poland",
    "czech republic": "Czech Republic",
    "czechia": "Czech Republic",
    "hungary": "Hungary",
    "romania": "Romania",
    "greece": "Greece",
}


def normalize_country(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip().lower()
    if s in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[s]
    # Try to match trailing token ("San Francisco, United States")
    parts = [p.strip().lower() for p in s.replace("·", ",").split(",")]
    for part in reversed(parts):
        if part in COUNTRY_ALIASES:
            return COUNTRY_ALIASES[part]
    # Substring fallback for longer strings
    for alias, canonical in COUNTRY_ALIASES.items():
        if alias in s and len(alias) >= 5:
            return canonical
    return None


def post_contains_allowed_keywords(post_text: str, allowed_keywords: list[str]) -> bool:
    text = post_text.lower()
    return any(kw.lower() in text for kw in allowed_keywords)


@dataclass
class FilterDecision:
    accepted: bool
    score: int
    country: str | None
    reason: str


def score_country(country: str | None, scoring) -> int:
    if not country:
        return 0
    if country in scoring.tier1_countries:
        return scoring.tier1_score
    if country in scoring.tier2_countries:
        return scoring.tier2_score
    if country in scoring.tier3_countries:
        return scoring.tier3_score
    return 0


ONSITE_MARKERS = (
    "on-site only", "onsite only", "on site only",
    "in-office only", "in office only",
    "must be based in", "must be located in",
    "must relocate", "relocation required",
    "no remote", "no wfh", "strictly onsite",
)
REMOTE_MARKERS = (
    "remote", "wfh", "work from home", "work from anywhere",
    "fully remote", "100% remote", "distributed team",
    "anywhere in", "location: remote", "remote-first",
)


def infer_work_mode_from_text(post_text: str) -> str:
    """Cheap text heuristic used as a fallback if the AI didn't label work_mode."""
    lower = post_text.lower()
    has_onsite = any(m in lower for m in ONSITE_MARKERS)
    has_remote = any(m in lower for m in REMOTE_MARKERS)
    if has_remote and not has_onsite:
        return "remote"
    if has_onsite and not has_remote:
        return "onsite"
    if has_remote and has_onsite:
        return "hybrid"
    return "unknown"


def evaluate(
    cfg: Config,
    analysis: AnalysisResult,
    profile_location: str,
    post_text: str,
) -> FilterDecision:
    if not analysis.is_hiring:
        return FilterDecision(False, 0, None, "not_hiring")

    # Work-mode gate: by default we only accept remote (and hybrid if configured).
    require_remote = getattr(cfg.scoring, "require_remote", True)
    if require_remote:
        mode = analysis.work_mode or "unknown"
        if mode == "unknown":
            mode = infer_work_mode_from_text(post_text)
        allow_hybrid = getattr(cfg.scoring, "allow_hybrid", False)
        acceptable = {"remote"} | ({"hybrid"} if allow_hybrid else set())
        # Treat "unknown" as a soft reject — better to miss a remote post than
        # send an onsite one. If you want to include unknowns, add "unknown" to
        # the acceptable set via config (allow_unknown_work_mode).
        if getattr(cfg.scoring, "allow_unknown_work_mode", False):
            acceptable.add("unknown")
        if mode not in acceptable:
            return FilterDecision(False, 0, None, f"work_mode={mode}")

    profile_country = normalize_country(profile_location)
    ai_country = normalize_country(analysis.country)
    keyword_hit = post_contains_allowed_keywords(post_text, cfg.allowed_keywords)

    resolved = profile_country or ai_country
    in_allowed = resolved in cfg.allowed_countries if resolved else False

    if not (in_allowed or keyword_hit):
        return FilterDecision(False, 0, resolved, "country_not_allowed")

    if not resolved and analysis.confidence < cfg.scoring.min_confidence:
        return FilterDecision(False, 0, None, "low_confidence_unknown_country")

    if analysis.confidence < cfg.scoring.min_confidence and not keyword_hit:
        return FilterDecision(False, 0, resolved, "low_confidence")

    score = score_country(resolved, cfg.scoring)
    if keyword_hit and score == 0:
        score = cfg.scoring.tier2_score  # keyword-only match counts as tier-2

    if score < cfg.scoring.min_score:
        return FilterDecision(False, score, resolved, "below_min_score")

    return FilterDecision(True, score, resolved, "accepted")
