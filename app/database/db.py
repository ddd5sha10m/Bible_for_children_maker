"""SQLite database initialization, safe migrations, and JSON seeding utilities (V1 + V2.0 + Quarterly Packs)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from app.config import (
    ACTIVITIES_JSON_PATH,
    DEFAULT_DB_PATH,
    QUARTERS_DIR,
    SCENES_JSON_PATH,
    STORIES_JSON_PATH,
)

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS stories (
    id TEXT PRIMARY KEY,
    testament TEXT NOT NULL CHECK (testament IN ('OT', 'NT')),
    title_zh TEXT NOT NULL,
    title_en TEXT NOT NULL,
    aliases TEXT NOT NULL,          -- JSON array of Chinese aliases
    bible_reference TEXT NOT NULL,
    summary TEXT NOT NULL,
    keywords_en TEXT NOT NULL,      -- JSON array of English search keywords
    category TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    core_message TEXT NOT NULL DEFAULT '',
    memory_verse_simple TEXT NOT NULL DEFAULT '',
    age_3_4_guide TEXT NOT NULL DEFAULT '',
    age_5_6_guide TEXT NOT NULL DEFAULT '',
    teaching_notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'approved',
    quarter_tag TEXT NOT NULL DEFAULT 'core',
    source_pack TEXT NOT NULL DEFAULT 'core'
);

CREATE TABLE IF NOT EXISTS story_scenes (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    title_zh TEXT NOT NULL,
    keywords_en TEXT NOT NULL,
    sequence INTEGER NOT NULL,
    bible_reference TEXT NOT NULL,
    key_verse TEXT NOT NULL DEFAULT '',
    teaching_points TEXT NOT NULL DEFAULT '[]',
    life_application TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_story_scenes_story_seq
    ON story_scenes(story_id, sequence);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    base_url TEXT NOT NULL,
    api_url TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    last_checked_at TEXT
);

CREATE TABLE IF NOT EXISTS images (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    creator TEXT,
    preview_url TEXT NOT NULL,
    download_url TEXT NOT NULL,
    source_page_url TEXT NOT NULL,
    license_code TEXT NOT NULL,
    license_url TEXT NOT NULL,
    width INTEGER,
    height INTEGER,
    style TEXT NOT NULL DEFAULT 'other',
    license_status TEXT NOT NULL DEFAULT 'unverified',
    verified_at TEXT,
    is_downloadable INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'approved',
    quarter_tag TEXT NOT NULL DEFAULT 'core',
    source_pack TEXT NOT NULL DEFAULT 'core',
    FOREIGN KEY (source_id) REFERENCES sources(id)
);

CREATE TABLE IF NOT EXISTS story_scene_images (
    story_id TEXT NOT NULL,
    scene_id TEXT,
    image_id TEXT NOT NULL,
    relevance_score REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (story_id, scene_id, image_id),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (scene_id) REFERENCES story_scenes(id) ON DELETE CASCADE,
    FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS favorites (
    image_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT,
    FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS search_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    matched_story_id TEXT,
    searched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (matched_story_id) REFERENCES stories(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id TEXT,
    story_id TEXT,
    file_path TEXT NOT NULL,
    download_type TEXT NOT NULL CHECK (download_type IN ('single', 'batch_zip')),
    downloaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE SET NULL,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE SET NULL
);

-- === V2.0 Module 3-6 Tables (Non-destructive additive schema) ===

CREATE TABLE IF NOT EXISTS activities (
    id TEXT PRIMARY KEY,
    title_zh TEXT NOT NULL,
    activity_type TEXT NOT NULL,
    story_ids TEXT NOT NULL DEFAULT '["*"]',     -- JSON array
    themes TEXT NOT NULL DEFAULT '[]',           -- JSON array
    age_groups TEXT NOT NULL DEFAULT '["3-4","5-6"]',
    duration_minutes INTEGER NOT NULL DEFAULT 10,
    min_kids INTEGER NOT NULL DEFAULT 2,
    max_kids INTEGER NOT NULL DEFAULT 15,
    prep_minutes INTEGER NOT NULL DEFAULT 5,
    prep_difficulty TEXT NOT NULL DEFAULT '低',
    energy_level TEXT NOT NULL DEFAULT '混合',
    parent_participation TEXT NOT NULL DEFAULT '可選',
    solo_child_alternative TEXT NOT NULL DEFAULT '',
    steps TEXT NOT NULL DEFAULT '[]',            -- JSON array
    safety_notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'approved',
    quarter_tag TEXT NOT NULL DEFAULT 'core',
    source_pack TEXT NOT NULL DEFAULT 'core'
);

CREATE TABLE IF NOT EXISTS activity_materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id TEXT NOT NULL,
    name TEXT NOT NULL,
    quantity TEXT NOT NULL DEFAULT '適量',
    advance_prep INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (activity_id) REFERENCES activities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    title_zh TEXT NOT NULL,
    target_age TEXT NOT NULL DEFAULT '3–6 歲混齡',
    total_minutes INTEGER NOT NULL DEFAULT 60,
    teacher_count INTEGER NOT NULL DEFAULT 2,
    prep_minutes INTEGER NOT NULL DEFAULT 30,
    core_message TEXT NOT NULL DEFAULT '',
    memory_verse TEXT NOT NULL DEFAULT '',
    schedule_json TEXT NOT NULL DEFAULT '[]',    -- 5-stage editable schedule JSON
    teacher_notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS lesson_activities (
    lesson_id TEXT NOT NULL,
    activity_id TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'primary',        -- primary / backup / worship
    stage_name TEXT NOT NULL DEFAULT '唱遊活動',
    custom_minutes INTEGER,
    PRIMARY KEY (lesson_id, activity_id, role),
    FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE,
    FOREIGN KEY (activity_id) REFERENCES activities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS lesson_assets (
    lesson_id TEXT NOT NULL,
    image_id TEXT NOT NULL,
    sequence INTEGER NOT NULL DEFAULT 1,
    caption TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (lesson_id, image_id),
    FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE,
    FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS parent_guides (
    lesson_id TEXT PRIMARY KEY,
    story_summary TEXT NOT NULL DEFAULT '',
    core_message TEXT NOT NULL DEFAULT '',
    memory_verse TEXT NOT NULL DEFAULT '',
    discussion_question TEXT NOT NULL DEFAULT '',
    home_activity TEXT NOT NULL DEFAULT '',
    prayer_prompt TEXT NOT NULL DEFAULT '',
    estimated_minutes TEXT NOT NULL DEFAULT '3–5 分鐘',
    FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS lesson_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id TEXT NOT NULL,
    taught_date TEXT NOT NULL,
    teacher_name TEXT NOT NULL DEFAULT '',
    attendance_count INTEGER DEFAULT 0,
    reflection TEXT NOT NULL DEFAULT '',
    rating INTEGER DEFAULT 5,
    FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
);
"""

DEFAULT_SOURCES = [
    ("freebibleimages", "FreeBibleimages 學齡前繪本", "https://www.freebibleimages.org", "https://www.freebibleimages.org/illustrations/", "active"),
    ("church_scripture_stories", "經文故事兒童繪本（ChurchofJesusChrist.org）", "https://www.churchofjesuschrist.org/study/scriptures/scripture-stories?lang=yue", "https://www.churchofjesuschrist.org/study/manual/", "active"),
    ("sweet_publishing", "Sweet Publishing 兒童聖經繪本", "https://commons.wikimedia.org/wiki/Commons:Bible_Illustrations", "https://commons.wikimedia.org/w/api.php", "active"),
    ("openverse", "Openverse", "https://openverse.org", "https://api.openverse.org/v1/images/", "active"),
    ("wikimedia", "Wikimedia Commons", "https://commons.wikimedia.org", "https://commons.wikimedia.org/w/api.php", "active"),
    ("openclipart", "Openclipart", "https://openclipart.org", "https://openclipart.org/search/json/", "disabled"),
]


class Database:
    """Thin SQLite manager for Bible Story Finder & Sunday School Toolkit V2.0."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON;")

    @property
    def conn(self) -> sqlite3.Connection:
        return self._conn

    def _migrate_columns(self) -> None:
        """Non-destructively add new columns to existing SQLite files."""
        scene_cols = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(story_scenes)").fetchall()
        }
        for col_name, col_def in [
            ("key_verse", "TEXT NOT NULL DEFAULT ''"),
            ("teaching_points", "TEXT NOT NULL DEFAULT '[]'"),
            ("life_application", "TEXT NOT NULL DEFAULT ''"),
        ]:
            if col_name not in scene_cols:
                self._conn.execute(f"ALTER TABLE story_scenes ADD COLUMN {col_name} {col_def}")

        story_cols = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(stories)").fetchall()
        }
        for col_name, col_def in [
            ("core_message", "TEXT NOT NULL DEFAULT ''"),
            ("memory_verse_simple", "TEXT NOT NULL DEFAULT ''"),
            ("age_3_4_guide", "TEXT NOT NULL DEFAULT ''"),
            ("age_5_6_guide", "TEXT NOT NULL DEFAULT ''"),
            ("teaching_notes", "TEXT NOT NULL DEFAULT ''"),
            ("status", "TEXT NOT NULL DEFAULT 'approved'"),
            ("quarter_tag", "TEXT NOT NULL DEFAULT 'core'"),
            ("source_pack", "TEXT NOT NULL DEFAULT 'core'"),
        ]:
            if col_name not in story_cols:
                self._conn.execute(f"ALTER TABLE stories ADD COLUMN {col_name} {col_def}")

        for table_name in ("activities", "images"):
            cols = {
                row["name"]
                for row in self._conn.execute(f"PRAGMA table_info({table_name})").fetchall()
            }
            for col_name, col_def in [
                ("status", "TEXT NOT NULL DEFAULT 'approved'"),
                ("quarter_tag", "TEXT NOT NULL DEFAULT 'core'"),
                ("source_pack", "TEXT NOT NULL DEFAULT 'core'"),
            ]:
                if col_name not in cols:
                    self._conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}")

    def initialize(self) -> None:
        """Create all V1 & V2 tables, apply safe column migrations, and seed default sources."""
        self._conn.executescript(SCHEMA_SQL)
        self._migrate_columns()
        self._conn.executemany(
            """
            INSERT OR IGNORE INTO sources (id, name, base_url, api_url, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            DEFAULT_SOURCES,
        )
        self._conn.commit()

    def seed_from_json(
        self,
        stories_path: Path = STORIES_JSON_PATH,
        scenes_path: Path = SCENES_JSON_PATH,
        replace_existing: bool = False,
        activities_path: Optional[Path] = ACTIVITIES_JSON_PATH,
        quarters_dir: Optional[Path] = QUARTERS_DIR,
    ) -> tuple[int, int]:
        """Load core stories, scenes, activities, and enabled quarterly packs into SQLite."""
        stories_count, scenes_count = self._seed_stories_and_scenes(
            stories_path=stories_path,
            scenes_path=scenes_path,
            replace_existing=replace_existing,
            default_status="approved",
            quarter_tag="core",
            source_pack="core",
        )

        if activities_path and activities_path.exists():
            self.seed_activities(
                activities_path,
                replace_existing=replace_existing,
                default_status="approved",
                quarter_tag="core",
                source_pack="core",
            )

        if quarters_dir and quarters_dir.exists():
            self.seed_quarterly_packs(quarters_dir=quarters_dir, replace_existing=replace_existing)

        return stories_count, scenes_count

    def _seed_stories_and_scenes(
        self,
        stories_path: Optional[Path],
        scenes_path: Optional[Path],
        replace_existing: bool = False,
        default_status: str = "approved",
        quarter_tag: str = "core",
        source_pack: str = "core",
    ) -> tuple[int, int]:
        stories_data = (
            json.loads(stories_path.read_text(encoding="utf-8"))
            if stories_path and stories_path.exists()
            else []
        )
        scenes_data = (
            json.loads(scenes_path.read_text(encoding="utf-8"))
            if scenes_path and scenes_path.exists()
            else []
        )
        sql_mode = "INSERT OR REPLACE" if replace_existing else "INSERT OR IGNORE"

        with self._conn:
            for item in stories_data:
                self._conn.execute(
                    f"""
                    {sql_mode} INTO stories (
                        id, testament, title_zh, title_en, aliases,
                        bible_reference, summary, keywords_en, category, is_active,
                        core_message, memory_verse_simple, age_3_4_guide, age_5_6_guide, teaching_notes,
                        status, quarter_tag, source_pack
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["id"],
                        item["testament"],
                        item["title_zh"],
                        item["title_en"],
                        json.dumps(item["aliases"], ensure_ascii=False),
                        item["bible_reference"],
                        item["summary"],
                        json.dumps(item["keywords_en"], ensure_ascii=False),
                        item["category"],
                        1 if item.get("is_active", True) else 0,
                        item.get("core_message", ""),
                        item.get("memory_verse_simple", ""),
                        item.get("age_3_4_guide", ""),
                        item.get("age_5_6_guide", ""),
                        item.get("teaching_notes", ""),
                        item.get("status", default_status),
                        item.get("quarter_tag", quarter_tag),
                        item.get("source_pack", source_pack),
                    ),
                )

            for scene in scenes_data:
                self._conn.execute(
                    f"""
                    {sql_mode} INTO story_scenes (
                        id, story_id, title_zh, keywords_en, sequence, bible_reference,
                        key_verse, teaching_points, life_application
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        scene["id"],
                        scene["story_id"],
                        scene["title_zh"],
                        json.dumps(scene["keywords_en"], ensure_ascii=False),
                        int(scene["sequence"]),
                        scene["bible_reference"],
                        scene.get("key_verse", ""),
                        json.dumps(scene.get("teaching_points", []), ensure_ascii=False),
                        scene.get("life_application", ""),
                    ),
                )

        return len(stories_data), len(scenes_data)

    def seed_activities(
        self,
        activities_path: Path = ACTIVITIES_JSON_PATH,
        replace_existing: bool = False,
        default_status: str = "approved",
        quarter_tag: str = "core",
        source_pack: str = "core",
    ) -> int:
        """Load preschool activities and materials JSON into SQLite."""
        if not activities_path.exists():
            return 0
        activities_data = json.loads(activities_path.read_text(encoding="utf-8"))
        sql_mode = "INSERT OR REPLACE" if replace_existing else "INSERT OR IGNORE"

        with self._conn:
            for act in activities_data:
                exists_before = (
                    self._conn.execute(
                        "SELECT 1 FROM activities WHERE id = ?", (act["id"],)
                    ).fetchone()
                    is not None
                )
                self._conn.execute(
                    f"""
                    {sql_mode} INTO activities (
                        id, title_zh, activity_type, story_ids, themes, age_groups,
                        duration_minutes, min_kids, max_kids, prep_minutes, prep_difficulty,
                        energy_level, parent_participation, solo_child_alternative, steps, safety_notes,
                        status, quarter_tag, source_pack
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        act["id"],
                        act["title_zh"],
                        act["activity_type"],
                        json.dumps(act.get("story_ids", ["*"]), ensure_ascii=False),
                        json.dumps(act.get("themes", []), ensure_ascii=False),
                        json.dumps(act.get("age_groups", ["3-4", "5-6"]), ensure_ascii=False),
                        int(act.get("duration_minutes", 10)),
                        int(act.get("min_kids", 2)),
                        int(act.get("max_kids", 15)),
                        int(act.get("prep_minutes", 5)),
                        act.get("prep_difficulty", "低"),
                        act.get("energy_level", "混合"),
                        act.get("parent_participation", "可選"),
                        act.get("solo_child_alternative", ""),
                        json.dumps(act.get("steps", []), ensure_ascii=False),
                        act.get("safety_notes", ""),
                        act.get("status", default_status),
                        act.get("quarter_tag", quarter_tag),
                        act.get("source_pack", source_pack),
                    ),
                )
                if replace_existing or not exists_before:
                    self._conn.execute(
                        "DELETE FROM activity_materials WHERE activity_id = ?", (act["id"],)
                    )
                    for mat in act.get("materials", []):
                        self._conn.execute(
                            """
                            INSERT INTO activity_materials (activity_id, name, quantity, advance_prep)
                            VALUES (?, ?, ?, ?)
                            """,
                            (
                                act["id"],
                                mat["name"],
                                mat.get("quantity", "適量"),
                                1 if mat.get("advance_prep", False) else 0,
                            ),
                        )
        return len(activities_data)

    def seed_quarterly_packs(
        self,
        quarters_dir: Path = QUARTERS_DIR,
        replace_existing: bool = False,
    ) -> dict[str, dict[str, int]]:
        """Scan data/quarters/*/ and seed enabled quarterly packs (defaulting to draft status)."""
        summary: dict[str, dict[str, int]] = {}
        if not quarters_dir.exists():
            return summary

        for pack_dir in sorted(p for p in quarters_dir.iterdir() if p.is_dir()):
            manifest_path = pack_dir / "manifest.json"
            manifest: dict[str, object] = {}
            if manifest_path.exists():
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest.get("enabled") is False:
                    continue

            quarter_tag = str(manifest.get("quarter_tag") or pack_dir.name)
            default_status = str(manifest.get("default_status") or "draft")
            source_pack = pack_dir.name

            stories_file = pack_dir / "stories.json"
            scenes_file = pack_dir / "scenes.json"
            activities_file = pack_dir / "activities.json"

            s_cnt, sc_cnt = self._seed_stories_and_scenes(
                stories_path=stories_file if stories_file.exists() else None,
                scenes_path=scenes_file if scenes_file.exists() else None,
                replace_existing=replace_existing,
                default_status=default_status,
                quarter_tag=quarter_tag,
                source_pack=source_pack,
            )
            a_cnt = (
                self.seed_activities(
                    activities_path=activities_file,
                    replace_existing=replace_existing,
                    default_status=default_status,
                    quarter_tag=quarter_tag,
                    source_pack=source_pack,
                )
                if activities_file.exists()
                else 0
            )
            summary[quarter_tag] = {"stories": s_cnt, "scenes": sc_cnt, "activities": a_cnt}
        return summary

    def close(self) -> None:
        self._conn.close()
