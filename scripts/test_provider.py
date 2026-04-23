"""Smoke test: run the configured AI provider against a hardcoded post.

Run:   python -m scripts.test_provider

Verifies: the provider's API key is set, the request succeeds, and the JSON
parser can extract an AnalysisResult.
"""
from __future__ import annotations

from src.config import load_config, setup_logging
from src.providers import get_provider

SAMPLE_POST = (
    "We're hiring a senior media buyer to run $500k/month in Meta Ads "
    "for our US-based DTC brand. Remote (US only). DM me if interested — "
    "must have 3+ years scaling Facebook campaigns for ecommerce."
)
SAMPLE_PROFILE_LOCATION = "New York, United States"


def main() -> None:
    setup_logging()
    cfg = load_config()
    provider = get_provider(cfg.ai.provider, cfg.ai.model)
    print(f"Provider: {provider.name}  Model: {provider.model}\n")

    result = provider.analyze(SAMPLE_POST, SAMPLE_PROFILE_LOCATION)
    print("Parsed AnalysisResult:")
    print(f"  is_hiring:                  {result.is_hiring}")
    print(f"  country:                    {result.country}")
    print(f"  target_location_specified:  {result.target_location_specified}")
    print(f"  confidence:                 {result.confidence}")
    print(f"\nRaw model output:\n{result.raw}")


if __name__ == "__main__":
    main()
