"""SQLite database initialization and JSON seeding utilities."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from app.config import DEFAULT_DB_PATH, SCENES_JSON_PATH, STORIES_JSON_PATH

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
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS story_scenes (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    title_zh TEXT NOT NULL,
    keywords_en TEXT NOT NULL,      -- JSON array of English search keywords
    sequence INTEGER NOT NULL,
    bible_reference TEXT NOT NULL,
    key_verse TEXT NOT NULL DEFAULT '',
    teaching_points TEXT NOT NULL DEFAULT '[]',  -- JSON array of themes e.g. ["勇敢", "信心"]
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
"""

DEFAULT_SOURCES = [
    ("freebibleimages", "FreeBibleimages 學齡前繪本", "https://www.freebibleimages.org", "https://www.freebibleimages.org/illustrations/", "active"),
    ("sweet_publishing", "Sweet Publishing 兒童聖經繪本", "https://commons.wikimedia.org/wiki/Commons:Bible_Illustrations", "https://commons.wikimedia.org/w/api.php", "active"),
    ("openverse", "Openverse", "https://openverse.org", "https://api.openverse.org/v1/images/", "active"),
    ("wikimedia", "Wikimedia Commons", "https://commons.wikimedia.org", "https://commons.wikimedia.org/w/api.php", "active"),
    ("openclipart", "Openclipart", "https://openclipart.org", "https://openclipart.org/search/json/", "disabled"),
]


class Database:
    """Thin SQLite manager for Bible Story Finder."""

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

    def _migrate_story_scenes_columns(self) -> None:
        """Ensure existing SQLite files receive the new teaching fields cleanly."""
        cols = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(story_scenes)").fetchall()
        }
        migrations = [
            ("key_verse", "TEXT NOT NULL DEFAULT ''"),
            ("teaching_points", "TEXT NOT NULL DEFAULT '[]'"),
            ("life_application", "TEXT NOT NULL DEFAULT ''"),
        ]
        for col_name, col_def in migrations:
            if col_name not in cols:
                self._conn.execute(f"ALTER TABLE story_scenes ADD COLUMN {col_name} {col_def}")

    def initialize(self) -> None:
        """Create all tables, apply safe column migrations, and seed default sources."""
        self._conn.executescript(SCHEMA_SQL)
        self._migrate_story_scenes_columns()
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
    ) -> tuple[int, int]:
        """Load curated stories and scenes JSON into SQLite."""
        stories_data = json.loads(stories_path.read_text(encoding="utf-8"))
        scenes_data = json.loads(scenes_path.read_text(encoding="utf-8"))

        sql_mode = "INSERT OR REPLACE" if replace_existing else "INSERT OR IGNORE"

        with self._conn:
            for item in stories_data:
                self._conn.execute(
                    f"""
                    {sql_mode} INTO stories (
                        id, testament, title_zh, title_en, aliases,
                        bible_reference, summary, keywords_en, category, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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

    def close(self) -> None:
        self._conn.close()
