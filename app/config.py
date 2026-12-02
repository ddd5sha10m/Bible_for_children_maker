"""Application configuration and locked product policy flags."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
STORIES_JSON_PATH = DATA_DIR / "stories.json"
SCENES_JSON_PATH = DATA_DIR / "scenes.json"
DEFAULT_DB_PATH = DATA_DIR / "bible_story_finder.db"
CACHE_DIR = DATA_DIR / "cache"


@dataclass(frozen=True)
class ProductPolicy:
    """Locked MVP decisions from Section 0 & Section 9 of the specification."""

    # Section 4.2: Strict license policy
    allowed_licenses: tuple[str, ...] = ("CC0", "PDM")
    # Section 9A: Prioritize relevance/quality over raw result count
    quality_first_ranking: bool = True
    # Section 9B: Allow SVG downloads (render to PNG for safe UI preview)
    allow_svg_download: bool = True
    # Section 9C: Keep hidden admin mode for maintaining stories/scenes/keywords
    enable_admin_mode: bool = True
    # Section 5.4: Performance and stability guardrails
    source_timeout_seconds: float = 5.0
    max_concurrent_downloads: int = 3


DEFAULT_POLICY = ProductPolicy()
