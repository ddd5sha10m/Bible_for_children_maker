"""Application configuration and locked product policy flags.

Supports both direct Python execution (via start_all.bat / macOS) and PyInstaller frozen builds.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path


def _resolve_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def _resolve_writable_data_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "user_data"
    return Path(__file__).resolve().parent.parent / "data"


BASE_DIR = _resolve_base_dir()
DATA_DIR = BASE_DIR / "data"
CORE_DATA_DIR = DATA_DIR / "core"
QUARTERS_DIR = DATA_DIR / "quarters"
STAGING_DIR = DATA_DIR / "staging"
ASSETS_DIR = BASE_DIR / "assets"
STORIES_JSON_PATH = CORE_DATA_DIR / "stories.json"
SCENES_JSON_PATH = CORE_DATA_DIR / "scenes.json"
ACTIVITIES_JSON_PATH = CORE_DATA_DIR / "activities.json"
DUAL_TRACK_LESSONS_JSON_PATH = CORE_DATA_DIR / "dual_track_lessons.json"

WRITABLE_DATA_DIR = _resolve_writable_data_dir()
DEFAULT_DB_PATH = WRITABLE_DATA_DIR / "bible_story_finder.db"
CACHE_DIR = WRITABLE_DATA_DIR / "cache"


@dataclass(frozen=True)
class ProductPolicy:
    """Product policy: Children's Open Storybook Mode (CC0 / PDM / CC BY-SA with auto-attribution)."""

    # Allowed open licenses (CC BY-SA enabled for children's & preschool Bible storybooks;
    # CC BY-NC / CC BY-ND / All Rights Reserved remain strictly rejected)
    allowed_licenses: tuple[str, ...] = ("CC0", "PDM", "CC BY-SA")
    # Section 9A: Prioritize kid-friendly relevance/quality over raw result count
    quality_first_ranking: bool = True
    # Section 9B: Allow SVG downloads (render to PNG for safe UI preview)
    allow_svg_download: bool = True
    # Section 9C: Keep hidden admin mode for maintaining stories/scenes/keywords
    enable_admin_mode: bool = True
    # Section 5.4: Performance and stability guardrails
    source_timeout_seconds: float = 6.0
    max_concurrent_downloads: int = 3


DEFAULT_POLICY = ProductPolicy()
