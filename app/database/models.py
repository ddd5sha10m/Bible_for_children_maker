"""Core domain dataclasses for Bible Story Finder & Sunday School Toolkit V2.0."""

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
    # V2.0 Module 1: 3-6 year-old teaching metadata
    core_message: str = ""
    memory_verse_simple: str = ""
    age_3_4_guide: str = ""
    age_5_6_guide: str = ""
    teaching_notes: str = ""
    # Content lifecycle & quarterly pack metadata
    status: str = "approved"  # draft / approved / archived
    quarter_tag: str = "core"
    source_pack: str = "core"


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
    status: str = "approved"  # draft / approved / archived
    quarter_tag: str = "core"
    source_pack: str = "core"


# --- V2.0 Module 3 & 4 Domain Models ---


@dataclass
class ActivityMaterial:
    name: str
    quantity: str = "適量"
    advance_prep: bool = False


@dataclass
class Activity:
    id: str
    title_zh: str
    activity_type: str  # worship / movement / story_interaction / picture_book / role_play / craft / parent_child / discussion / sensory
    story_ids: list[str]  # specific story IDs or ["*"] for universal theme-based activities
    themes: list[str]
    age_groups: list[str]  # ["3-4", "5-6"]
    duration_minutes: int
    min_kids: int
    max_kids: int
    prep_minutes: int
    prep_difficulty: str  # 低 / 中 / 高
    energy_level: str  # 靜態 / 動態 / 混合
    parent_participation: str  # 不需要 / 可選 / 建議
    solo_child_alternative: str
    materials: list[ActivityMaterial] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    safety_notes: str = ""
    status: str = "approved"  # draft / approved / archived
    quarter_tag: str = "core"
    source_pack: str = "core"


@dataclass
class LessonConditions:
    """User-configurable preparation & class conditions (V2.0 Section 6.1)."""

    story_id: str
    prep_minutes: int = 30  # 15 / 30 / 60 / 120
    teacher_count: int = 2  # 1 / 2 / 3
    age_profile: str = "平均"  # 3-4較多 / 5-6較多 / 平均
    parent_mode: str = "鼓勵"  # 不安排 / 鼓勵 / 部分共同參與
    craft_pref: str = "可選"  # 避免 / 可選 / 希望安排
    energy_pref: str = "混合"  # 靜態 / 動態 / 混合


@dataclass
class ParentGuide:
    story_title_zh: str
    story_summary: str
    core_message: str
    memory_verse: str
    discussion_question: str
    home_activity: str
    prayer_prompt: str
    estimated_minutes: str = "3–5 分鐘"
