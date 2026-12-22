"""Repository layer for stories, scenes, images, V2.0 activities, search history, and admin inspection."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.config import DATA_DIR
from app.database.models import Activity, ActivityMaterial, ImageResult, Story, StoryScene


class StoryRepository:
    """Data access layer for stories, scenes, and search history."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @staticmethod
    def _row_to_story(row: sqlite3.Row) -> Story:
        return Story(
            id=row["id"],
            testament=row["testament"],
            title_zh=row["title_zh"],
            title_en=row["title_en"],
            aliases=json.loads(row["aliases"]),
            bible_reference=row["bible_reference"],
            summary=row["summary"],
            keywords_en=json.loads(row["keywords_en"]),
            category=row["category"],
            is_active=bool(row["is_active"]),
            core_message=row["core_message"] or "",
            memory_verse_simple=row["memory_verse_simple"] or "",
            age_3_4_guide=row["age_3_4_guide"] or "",
            age_5_6_guide=row["age_5_6_guide"] or "",
            teaching_notes=row["teaching_notes"] or "",
        )

    @staticmethod
    def _row_to_scene(row: sqlite3.Row) -> StoryScene:
        return StoryScene(
            id=row["id"],
            story_id=row["story_id"],
            title_zh=row["title_zh"],
            keywords_en=json.loads(row["keywords_en"]),
            sequence=int(row["sequence"]),
            bible_reference=row["bible_reference"],
            key_verse=row["key_verse"] or "",
            teaching_points=json.loads(row["teaching_points"] or "[]"),
            life_application=row["life_application"] or "",
        )

    def list_stories(self, active_only: bool = True, testament: Optional[str] = None) -> list[Story]:
        query = "SELECT * FROM stories WHERE 1=1"
        params: list[object] = []
        if active_only:
            query += " AND is_active = 1"
        if testament:
            query += " AND testament = ?"
            params.append(testament)
        query += " ORDER BY id ASC"
        rows = self._conn.execute(query, params).fetchall()
        return [self._row_to_story(r) for r in rows]

    def get_story(self, story_id: str) -> Optional[Story]:
        row = self._conn.execute("SELECT * FROM stories WHERE id = ?", (story_id,)).fetchone()
        return self._row_to_story(row) if row else None

    def get_scenes_for_story(self, story_id: str) -> list[StoryScene]:
        rows = self._conn.execute(
            "SELECT * FROM story_scenes WHERE story_id = ? ORDER BY sequence ASC",
            (story_id,),
        ).fetchall()
        return [self._row_to_scene(r) for r in rows]

    def get_scene(self, scene_id: str) -> Optional[StoryScene]:
        row = self._conn.execute("SELECT * FROM story_scenes WHERE id = ?", (scene_id,)).fetchone()
        return self._row_to_scene(row) if row else None

    # --- Admin mode helpers (Section 9C) ---

    def upsert_story(self, story: Story) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO stories (
                    id, testament, title_zh, title_en, aliases,
                    bible_reference, summary, keywords_en, category, is_active,
                    core_message, memory_verse_simple, age_3_4_guide, age_5_6_guide, teaching_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    story.id,
                    story.testament,
                    story.title_zh,
                    story.title_en,
                    json.dumps(story.aliases, ensure_ascii=False),
                    story.bible_reference,
                    story.summary,
                    json.dumps(story.keywords_en, ensure_ascii=False),
                    story.category,
                    1 if story.is_active else 0,
                    story.core_message,
                    story.memory_verse_simple,
                    story.age_3_4_guide,
                    story.age_5_6_guide,
                    story.teaching_notes,
                ),
            )

    def upsert_scene(self, scene: StoryScene) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO story_scenes (
                    id, story_id, title_zh, keywords_en, sequence, bible_reference,
                    key_verse, teaching_points, life_application
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scene.id,
                    scene.story_id,
                    scene.title_zh,
                    json.dumps(scene.keywords_en, ensure_ascii=False),
                    scene.sequence,
                    scene.bible_reference,
                    scene.key_verse,
                    json.dumps(scene.teaching_points, ensure_ascii=False),
                    scene.life_application,
                ),
            )

    # --- Search history (FR-006) ---

    def record_search(self, query: str, matched_story_id: Optional[str] = None) -> None:
        cleaned = query.strip()
        if not cleaned:
            return
        with self._conn:
            self._conn.execute(
                "INSERT INTO search_history (query, matched_story_id) VALUES (?, ?)",
                (cleaned, matched_story_id),
            )

    def get_recent_searches(self, limit: int = 10) -> list[dict[str, Optional[str]]]:
        rows = self._conn.execute(
            """
            SELECT query, matched_story_id, searched_at
            FROM search_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            {
                "query": r["query"],
                "matched_story_id": r["matched_story_id"],
                "searched_at": r["searched_at"],
            }
            for r in rows
        ]


class ImageRepository:
    """Persists verified, unverified, and rejected image records (also used by Admin Mode)."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def upsert_image(self, image: ImageResult) -> None:
        verified_str = image.verified_at.isoformat() if image.verified_at else None
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO images (
                    id, source_id, external_id, title, creator, preview_url,
                    download_url, source_page_url, license_code, license_url,
                    width, height, style, license_status, verified_at, is_downloadable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    image.id,
                    image.source_id,
                    image.external_id,
                    image.title,
                    image.creator,
                    image.preview_url,
                    image.download_url,
                    image.source_page_url,
                    image.license_code,
                    image.license_url,
                    image.width,
                    image.height,
                    image.style,
                    image.license_status,
                    verified_str,
                    1 if image.is_downloadable else 0,
                ),
            )

    def list_by_license_status(self, status: str, limit: int = 50) -> list[ImageResult]:
        rows = self._conn.execute(
            "SELECT * FROM images WHERE license_status = ? ORDER BY rowid DESC LIMIT ?",
            (status, limit),
        ).fetchall()
        results: list[ImageResult] = []
        for r in rows:
            verified_at = datetime.fromisoformat(r["verified_at"]) if r["verified_at"] else None
            results.append(
                ImageResult(
                    id=r["id"],
                    source_id=r["source_id"],
                    external_id=r["external_id"],
                    title=r["title"],
                    creator=r["creator"] or "Unknown",
                    preview_url=r["preview_url"],
                    download_url=r["download_url"],
                    source_page_url=r["source_page_url"],
                    license_code=r["license_code"],
                    license_url=r["license_url"],
                    width=r["width"],
                    height=r["height"],
                    style=r["style"],
                    license_status=r["license_status"],
                    verified_at=verified_at,
                    is_downloadable=bool(r["is_downloadable"]),
                )
            )
        return results


class ActivityRepository:
    """Data access layer for V2.0 Module 3 Preschool Activity Library."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def _get_materials(self, activity_id: str) -> list[ActivityMaterial]:
        rows = self._conn.execute(
            "SELECT name, quantity, advance_prep FROM activity_materials WHERE activity_id = ? ORDER BY id ASC",
            (activity_id,),
        ).fetchall()
        return [
            ActivityMaterial(
                name=r["name"],
                quantity=r["quantity"],
                advance_prep=bool(r["advance_prep"]),
            )
            for r in rows
        ]

    def _row_to_activity(self, row: sqlite3.Row) -> Activity:
        return Activity(
            id=row["id"],
            title_zh=row["title_zh"],
            activity_type=row["activity_type"],
            story_ids=json.loads(row["story_ids"] or '["*"]'),
            themes=json.loads(row["themes"] or "[]"),
            age_groups=json.loads(row["age_groups"] or '["3-4","5-6"]'),
            duration_minutes=int(row["duration_minutes"]),
            min_kids=int(row["min_kids"]),
            max_kids=int(row["max_kids"]),
            prep_minutes=int(row["prep_minutes"]),
            prep_difficulty=row["prep_difficulty"],
            energy_level=row["energy_level"],
            parent_participation=row["parent_participation"],
            solo_child_alternative=row["solo_child_alternative"] or "",
            materials=self._get_materials(row["id"]),
            steps=json.loads(row["steps"] or "[]"),
            safety_notes=row["safety_notes"] or "",
        )

    def list_activities(self, activity_type: Optional[str] = None) -> list[Activity]:
        if activity_type:
            rows = self._conn.execute(
                "SELECT * FROM activities WHERE activity_type = ? ORDER BY id ASC",
                (activity_type,),
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM activities ORDER BY id ASC").fetchall()
        return [self._row_to_activity(r) for r in rows]

    def get_activity(self, activity_id: str) -> Optional[Activity]:
        row = self._conn.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
        return self._row_to_activity(row) if row else None

    def upsert_activity(self, activity: Activity) -> None:
        """Insert or update an activity and replace its material rows atomically."""
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO activities (
                    id, title_zh, activity_type, story_ids, themes, age_groups,
                    duration_minutes, min_kids, max_kids, prep_minutes,
                    prep_difficulty, energy_level, parent_participation,
                    solo_child_alternative, steps, safety_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    activity.id,
                    activity.title_zh,
                    activity.activity_type,
                    json.dumps(activity.story_ids, ensure_ascii=False),
                    json.dumps(activity.themes, ensure_ascii=False),
                    json.dumps(activity.age_groups, ensure_ascii=False),
                    int(activity.duration_minutes),
                    int(activity.min_kids),
                    int(activity.max_kids),
                    int(activity.prep_minutes),
                    activity.prep_difficulty,
                    activity.energy_level,
                    activity.parent_participation,
                    activity.solo_child_alternative,
                    json.dumps(activity.steps, ensure_ascii=False),
                    activity.safety_notes,
                ),
            )
            self._conn.execute("DELETE FROM activity_materials WHERE activity_id = ?", (activity.id,))
            for mat in activity.materials:
                self._conn.execute(
                    """
                    INSERT INTO activity_materials (activity_id, name, quantity, advance_prep)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        activity.id,
                        mat.name,
                        mat.quantity,
                        1 if mat.advance_prep else 0,
                    ),
                )

    def delete_activity(self, activity_id: str) -> bool:
        """Delete an activity and its linked materials. Returns True if a row was deleted."""
        with self._conn:
            self._conn.execute("DELETE FROM activity_materials WHERE activity_id = ?", (activity_id,))
            cur = self._conn.execute("DELETE FROM activities WHERE id = ?", (activity_id,))
            return cur.rowcount > 0

    def export_activities_to_json(self, output_path: Optional[Path] = None) -> Path:
        """Write all activities from SQLite back to data/activities.json for persistent sync."""
        target = output_path or (DATA_DIR / "activities.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "id": act.id,
                "title_zh": act.title_zh,
                "activity_type": act.activity_type,
                "story_ids": act.story_ids,
                "themes": act.themes,
                "age_groups": act.age_groups,
                "duration_minutes": act.duration_minutes,
                "min_kids": act.min_kids,
                "max_kids": act.max_kids,
                "prep_minutes": act.prep_minutes,
                "prep_difficulty": act.prep_difficulty,
                "energy_level": act.energy_level,
                "parent_participation": act.parent_participation,
                "solo_child_alternative": act.solo_child_alternative,
                "materials": [
                    {
                        "name": m.name,
                        "quantity": m.quantity,
                        "advance_prep": m.advance_prep,
                    }
                    for m in act.materials
                ],
                "steps": act.steps,
                "safety_notes": act.safety_notes,
            }
            for act in self.list_activities()
        ]
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return target
