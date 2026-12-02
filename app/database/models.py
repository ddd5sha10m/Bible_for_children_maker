"""Core domain dataclasses for Bible Story Finder."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Story:
    id: str
    testament: str  # "OT" or "NT"
    title_zh: str
    title_en: str
    aliases: list[str]
    bible_reference: str
    summary: str
    keywords_en: list[str]
    category: str
    is_active: bool = True


@dataclass
class StoryScene:
    id: str
    story_id: str
    title_zh: str
    keywords_en: list[str]
    sequence: int
    bible_reference: str
    key_verse: str = ""
    teaching_points: list[str] = field(default_factory=list)
    life_application: str = ""


@dataclass
class StorySearchMatch:
    """Result returned by StoryEngine when matching a Chinese query."""

    story: Story
    score: float
    match_type: str  # "exact_title", "exact_alias", "substring", "teaching_point", "fuzzy", "keyword"
    matched_text: str
    scenes: list[StoryScene] = field(default_factory=list)


@dataclass
class ImageResult:
    """Unified image model normalized across all external connectors."""

    id: str
    source_id: str
    external_id: str
    title: str
    creator: str
    preview_url: str
    download_url: str
    source_page_url: str
    license_code: str
    license_url: str
    width: Optional[int] = None
    height: Optional[int] = None
    style: str = "other"
    file_format: str = "jpg"
    license_status: str = "unverified"  # "verified" | "unverified" | "rejected"
    verified_at: Optional[datetime] = None
    is_downloadable: bool = False
    relevance_score: float = 0.0
