"""V2.0 Phase 2: 60-minute Sunday School Lesson Builder and SQLite LessonRepository."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from app.config import DUAL_TRACK_LESSONS_JSON_PATH
from app.core.recommendation_engine import ActivityRecommendation, RecommendationEngine
from app.database.models import (
    Activity,
    ActivityMaterial,
    ImageResult,
    LessonConditions,
    ParentGuide,
    Story,
)
from app.database.repositories import ActivityRepository, ImageRepository, StoryRepository

_DUAL_TRACK_CACHE: Optional[dict[str, dict]] = None


def load_dual_track_map() -> dict[str, dict]:
    """Load and cache the 50-story digital-first Kindergarten/Elementary lesson dataset."""
    global _DUAL_TRACK_CACHE
    if _DUAL_TRACK_CACHE is not None:
        return _DUAL_TRACK_CACHE
    mapping: dict[str, dict] = {}
    if DUAL_TRACK_LESSONS_JSON_PATH.is_file():
        try:
            items = json.loads(DUAL_TRACK_LESSONS_JSON_PATH.read_text(encoding="utf-8"))
            for item in items:
                sid = item.get("story_id")
                if sid:
                    mapping[str(sid)] = item
        except Exception:
            mapping = {}
    _DUAL_TRACK_CACHE = mapping
    return mapping


def resolve_curriculum_track(age_profile: str) -> str:
    """Map the user-selected age ratio option to 'kindergarten', 'elementary', or 'mixed'."""
    text = (age_profile or "").strip()
    if "幼小" in text or ("幼稚園" in text and "國小" in text):
        return "mixed"
    if "國小" in text:
        return "elementary"
    return "kindergarten"


@dataclass
class LessonStage:
    name: str
    minutes: int
    content: str
    activity_id: Optional[str] = None


@dataclass
class LessonPlan:
    id: str
    story_id: str
    title_zh: str
    target_age: str = "幼稚園組（3–6 歲混齡）"
    total_minutes: int = 60
    teacher_count: int = 2
    prep_minutes: int = 30
    core_message: str = ""
    memory_verse: str = ""
    stages: list[LessonStage] = field(default_factory=list)
    worship_activity: Optional[Activity] = None
    primary_activity: Optional[Activity] = None
    backup_activity: Optional[Activity] = None
    materials: list[ActivityMaterial] = field(default_factory=list)
    parent_guide: Optional[ParentGuide] = None
    assets: list[ImageResult] = field(default_factory=list)
    teacher_notes: str = ""
    status: str = "draft"
    created_at: str = ""
    updated_at: str = ""
    curriculum_track: str = "kindergarten"  # "kindergarten" | "elementary" | "mixed"
    dual_track_data: Optional[dict] = None

    def recompute_total_minutes(self) -> int:
        self.total_minutes = sum(max(0, int(s.minutes)) for s in self.stages)
        return self.total_minutes


class LessonBuilder:
    """Assembles flexible digital-first Sunday School lesson plans for Kindergarten, Elementary, or Mixed ages."""

    def __init__(
        self,
        story_repo: StoryRepository,
        activity_repo: ActivityRepository,
        recommendation_engine: RecommendationEngine,
    ) -> None:
        self._story_repo = story_repo
        self._activity_repo = activity_repo
        self._rec_engine = recommendation_engine

    def build_default_lesson(self, conditions: LessonConditions) -> tuple[LessonPlan, ActivityRecommendation]:
        rec = self._rec_engine.recommend(conditions)
        story = rec.story
        scenes = self._story_repo.get_scenes_for_story(story.id)
        dt = load_dual_track_map().get(story.id)
        track = resolve_curriculum_track(conditions.age_profile)

        key_beats = [sc.title_zh for sc in scenes[:3]] if scenes else [story.title_zh]
        short_flow = " → ".join(key_beats)

        worship_title = rec.worship_activity.title_zh if rec.worship_activity else "兒童讚美詩歌"
        primary_title = rec.primary_activity.title_zh if rec.primary_activity else "故事互動遊戲"
        backup_note = f"（備用：{rec.backup_activity.title_zh}）" if rec.backup_activity else ""

        age_label = {
            "3-4較多": "幼稚園組（3–4 歲較多）",
            "5-6較多": "幼稚園組（5–6 歲較多）",
            "平均": "幼稚園組（3–6 歲混齡）",
            "幼稚園組（3–4歲較多）": "幼稚園組（3–4 歲較多）",
            "幼稚園組（5–6歲較多）": "幼稚園組（5–6 歲較多）",
            "幼稚園組（3–6歲混齡）": "幼稚園組（3–6 歲混齡）",
            "國小組（7–12歲）": "國小組（7–12 歲）",
            "幼小混齡（幼稚園＋國小）": "幼小混齡（幼稚園＋國小）",
        }.get(conditions.age_profile, conditions.age_profile or "幼稚園組（3–6 歲混齡）")

        if track == "elementary" and dt:
            el = dt["elementary"]
            q1 = el["reading_questions"][0] if el.get("reading_questions") else ""
            stages = [
                LessonStage(
                    name="閱讀理解導入",
                    minutes=0,
                    content=f"故事脈絡：{el['story_arc']}｜思辨提問：{q1}",
                ),
                LessonStage(
                    name="生活自然×社會",
                    minutes=0,
                    content=f"{el['science_link']} ／ {el['social_link']}",
                ),
                LessonStage(
                    name="探究共好活動",
                    minutes=0,
                    content=f"進行《{el['activity_title']}》（數位零耗材討論實作），鼓勵自主發言與小組互助共好。",
                    activity_id=rec.primary_activity.id if rec.primary_activity else None,
                ),
                LessonStage(
                    name="內化與靜心禱告",
                    minutes=0,
                    content=el["reflection_prompt"],
                ),
            ]
            title_zh = f"《{story.title_zh}》國小組核心素養數位教案"
            core_msg = el["core_value"]
            mem_verse = el["memory_verse"]
            combined_notes = (
                "【核心精神：自發、互動、共好】以生活日常自然聊出話題，不需背誦艱深名詞，鼓勵孩子主動發問與分享。\n"
                f"【數位教材（零耗材）】{el['digital_media']}"
            )
        elif track == "mixed" and dt:
            kg = dt["kindergarten"]
            el = dt["elementary"]
            stages = [
                LessonStage(
                    name="暖身與跳舞敬拜",
                    minutes=0,
                    content=f"播放兒童跳舞敬拜歌單與《{worship_title}》，由國小大哥哥大姊姊當小幫手帶幼稚園一起律動。",
                    activity_id=rec.worship_activity.id if rec.worship_activity else None,
                ),
                LessonStage(
                    name="雙軌故事時間",
                    minutes=0,
                    content=f"【幼】用 3 畫面講《{story.title_zh}》：{short_flow}｜【小】延伸脈絡：{el['story_arc']}",
                ),
                LessonStage(
                    name="休息與生活發現",
                    minutes=0,
                    content=f"【幼】{kg['rest_break']}｜【小】老師用生活例子輕鬆聊：{el['science_link']}",
                ),
                LessonStage(
                    name="大帶小活動禱告",
                    minutes=0,
                    content=f"大小混齡進行《{kg['activity_title']}》或《{primary_title}》{backup_note}，最後合十禱告與靜心默想。",
                    activity_id=rec.primary_activity.id if rec.primary_activity else None,
                ),
            ]
            title_zh = f"《{story.title_zh}》幼小混齡雙軌數位教案"
            core_msg = f"【幼】{kg['core_message']} ｜ 【小】{el['core_value']}"
            mem_verse = f"{kg['memory_verse']}（國小延伸：{el['memory_verse']}）"
            combined_notes = (
                f"【幼兒自制力提醒】{kg['self_control_tip']}\n"
                f"【國小共好引導】邀請國小生照顧幼稚園弟妹，並用生活小發現自然引發討論。\n"
                f"【數位教材（零耗材）】{kg['digital_media']}"
            )
        else:
            kg = dt["kindergarten"] if dt else None
            warm_txt = (
                kg["warm_up"]
                if kg
                else f"輕鬆開場、唱詩歌《{worship_title}》，練習跟著老師做動作與安靜坐好。"
            )
            story_txt = (
                " ／ ".join(kg["story_beats"])
                if kg and kg.get("story_beats")
                else f"用 3 個重點畫面講《{story.title_zh}》：{short_flow}（核心：{story.core_message or story.title_zh}）"
            )
            rest_txt = (
                kg["rest_break"]
                if kg
                else "彈性喝水、上廁所、伸懶腰或深呼吸數到 3，讓孩子緩和情緒並準備好進入遊戲。"
            )
            act_name = kg["activity_title"] if kg else primary_title
            prayer_txt = f"禱告：{kg['prayer']}" if kg else "最後用 1 句簡短禱告結束。"
            stages = [
                LessonStage(
                    name="暖身與詩歌",
                    minutes=0,
                    content=warm_txt,
                    activity_id=rec.worship_activity.id if rec.worship_activity else None,
                ),
                LessonStage(
                    name="簡明故事",
                    minutes=0,
                    content=story_txt,
                ),
                LessonStage(
                    name="休息與調整",
                    minutes=0,
                    content=rest_txt,
                ),
                LessonStage(
                    name="主題活動與禱告",
                    minutes=0,
                    content=f"進行《{act_name}》或《{primary_title}》{backup_note}，練習排隊輪流與聽指令停頓；{prayer_txt}",
                    activity_id=rec.primary_activity.id if rec.primary_activity else None,
                ),
            ]
            title_zh = f"《{story.title_zh}》幼稚園組數位彈性教案"
            core_msg = (kg["core_message"] if kg else None) or story.core_message or story.summary
            mem_verse = (kg["memory_verse"] if kg else None) or story.memory_verse_simple or (scenes[0].key_verse if scenes else "")
            self_control_tip = (
                f"【自制力培養提醒】{kg['self_control_tip']}"
                if kg
                else (
                    "【自制力培養提醒】3–6 歲幼兒自制力仍在發展中：活動前先用一句話約定規則，"
                    "多練習「排隊輪流、聽指令停頓、玩完慢慢深呼吸收心」，並隨時依孩子狀態安排短暫休息。"
                )
            )
            media_line = f"\n【數位教材（零耗材）】{kg['digital_media']}" if kg else ""
            combined_notes = f"{self_control_tip}{media_line}\n{story.teaching_notes}".strip()

        lesson = LessonPlan(
            id=f"lesson_{uuid.uuid4().hex[:10]}",
            story_id=story.id,
            title_zh=title_zh,
            target_age=age_label,
            total_minutes=0,
            teacher_count=conditions.teacher_count,
            prep_minutes=conditions.prep_minutes,
            core_message=core_msg,
            memory_verse=mem_verse,
            stages=stages,
            worship_activity=rec.worship_activity,
            primary_activity=rec.primary_activity,
            backup_activity=rec.backup_activity,
            materials=list(rec.materials_summary),
            parent_guide=rec.parent_guide,
            teacher_notes=combined_notes,
            status="draft",
            curriculum_track=track,
            dual_track_data=dt,
        )
        return lesson, rec

    def collect_materials(self, lesson: LessonPlan) -> list[ActivityMaterial]:
        """Re-aggregate deduplicated materials from worship + primary + backup (if any)."""
        materials_map: dict[str, ActivityMaterial] = {}
        for act in (lesson.worship_activity, lesson.primary_activity):
            if act:
                for mat in act.materials:
                    if mat.name not in materials_map:
                        materials_map[mat.name] = mat
        lesson.materials = list(materials_map.values())
        return lesson.materials


class LessonRepository:
    """Persists V2.0 lesson plans, associated activities, selected story images, and parent guides."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._activity_repo = ActivityRepository(conn)
        self._image_repo = ImageRepository(conn)

    def save_lesson(self, lesson: LessonPlan) -> None:
        lesson.recompute_total_minutes()
        now = datetime.now().isoformat(timespec="seconds")
        schedule_json = json.dumps(
            [
                {
                    "name": st.name,
                    "minutes": st.minutes,
                    "content": st.content,
                    "activity_id": st.activity_id,
                }
                for st in lesson.stages
            ],
            ensure_ascii=False,
        )

        with self._conn:
            self._conn.execute(
                """
                INSERT INTO lessons (
                    id, story_id, title_zh, target_age, total_minutes,
                    teacher_count, prep_minutes, core_message, memory_verse,
                    schedule_json, teacher_notes, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title_zh=excluded.title_zh,
                    target_age=excluded.target_age,
                    total_minutes=excluded.total_minutes,
                    teacher_count=excluded.teacher_count,
                    prep_minutes=excluded.prep_minutes,
                    core_message=excluded.core_message,
                    memory_verse=excluded.memory_verse,
                    schedule_json=excluded.schedule_json,
                    teacher_notes=excluded.teacher_notes,
                    status=excluded.status,
                    updated_at=excluded.updated_at
                """,
                (
                    lesson.id,
                    lesson.story_id,
                    lesson.title_zh,
                    lesson.target_age,
                    lesson.total_minutes,
                    lesson.teacher_count,
                    lesson.prep_minutes,
                    lesson.core_message,
                    lesson.memory_verse,
                    schedule_json,
                    lesson.teacher_notes,
                    lesson.status,
                    lesson.created_at or now,
                    now,
                ),
            )

            self._conn.execute("DELETE FROM lesson_activities WHERE lesson_id = ?", (lesson.id,))
            for role, stage_name, act in [
                ("worship", "詩歌敬拜", lesson.worship_activity),
                ("primary", "唱遊活動", lesson.primary_activity),
                ("backup", "唱遊活動", lesson.backup_activity),
            ]:
                if act:
                    self._conn.execute(
                        """
                        INSERT OR REPLACE INTO lesson_activities (lesson_id, activity_id, role, stage_name, custom_minutes)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (lesson.id, act.id, role, stage_name, act.duration_minutes),
                    )

            if lesson.parent_guide:
                pg = lesson.parent_guide
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO parent_guides (
                        lesson_id, story_summary, core_message, memory_verse,
                        discussion_question, home_activity, prayer_prompt, estimated_minutes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lesson.id,
                        pg.story_summary,
                        pg.core_message,
                        pg.memory_verse,
                        pg.discussion_question,
                        pg.home_activity,
                        pg.prayer_prompt,
                        pg.estimated_minutes,
                    ),
                )

    def attach_asset(self, lesson_id: str, image: ImageResult, caption: str = "") -> None:
        self._image_repo.upsert_image(image)
        row = self._conn.execute(
            "SELECT COALESCE(MAX(sequence), 0) AS max_seq FROM lesson_assets WHERE lesson_id = ?",
            (lesson_id,),
        ).fetchone()
        next_seq = int(row["max_seq"]) + 1 if row else 1
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO lesson_assets (lesson_id, image_id, sequence, caption)
                VALUES (?, ?, ?, ?)
                """,
                (lesson_id, image.id, next_seq, caption or image.title),
            )

    def remove_asset(self, lesson_id: str, image_id: str) -> None:
        with self._conn:
            self._conn.execute(
                "DELETE FROM lesson_assets WHERE lesson_id = ? AND image_id = ?",
                (lesson_id, image_id),
            )

    def list_lesson_assets(self, lesson_id: str) -> list[ImageResult]:
        rows = self._conn.execute(
            """
            SELECT i.*
            FROM lesson_assets la
            JOIN images i ON i.id = la.image_id
            WHERE la.lesson_id = ?
            ORDER BY la.sequence ASC
            """,
            (lesson_id,),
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

    def get_lesson(self, lesson_id: str) -> Optional[LessonPlan]:
        row = self._conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not row:
            return None

        raw_stages = json.loads(row["schedule_json"] or "[]")
        stages = [
            LessonStage(
                name=s["name"],
                minutes=int(s["minutes"]),
                content=s["content"],
                activity_id=s.get("activity_id"),
            )
            for s in raw_stages
        ]

        act_rows = self._conn.execute(
            "SELECT activity_id, role FROM lesson_activities WHERE lesson_id = ?",
            (lesson_id,),
        ).fetchall()
        acts_by_role: dict[str, Optional[Activity]] = {"worship": None, "primary": None, "backup": None}
        for ar in act_rows:
            acts_by_role[ar["role"]] = self._activity_repo.get_activity(ar["activity_id"])

        pg_row = self._conn.execute(
            "SELECT * FROM parent_guides WHERE lesson_id = ?", (lesson_id,)
        ).fetchone()
        story_row = self._conn.execute(
            "SELECT title_zh FROM stories WHERE id = ?", (row["story_id"],)
        ).fetchone()
        story_title = story_row["title_zh"] if story_row else ""
        parent_guide = (
            ParentGuide(
                story_title_zh=story_title,
                story_summary=pg_row["story_summary"],
                core_message=pg_row["core_message"],
                memory_verse=pg_row["memory_verse"],
                discussion_question=pg_row["discussion_question"],
                home_activity=pg_row["home_activity"],
                prayer_prompt=pg_row["prayer_prompt"],
                estimated_minutes=pg_row["estimated_minutes"],
            )
            if pg_row
            else None
        )

        lesson = LessonPlan(
            id=row["id"],
            story_id=row["story_id"],
            title_zh=row["title_zh"],
            target_age=row["target_age"],
            total_minutes=int(row["total_minutes"]),
            teacher_count=int(row["teacher_count"]),
            prep_minutes=int(row["prep_minutes"]),
            core_message=row["core_message"],
            memory_verse=row["memory_verse"],
            stages=stages,
            worship_activity=acts_by_role["worship"],
            primary_activity=acts_by_role["primary"],
            backup_activity=acts_by_role["backup"],
            parent_guide=parent_guide,
            assets=self.list_lesson_assets(lesson_id),
            teacher_notes=row["teacher_notes"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            curriculum_track=resolve_curriculum_track(row["target_age"]),
            dual_track_data=load_dual_track_map().get(row["story_id"]),
        )
        # Reconstruct materials
        mat_map: dict[str, ActivityMaterial] = {}
        for act in (lesson.worship_activity, lesson.primary_activity):
            if act:
                for m in act.materials:
                    if m.name not in mat_map:
                        mat_map[m.name] = m
        lesson.materials = list(mat_map.values())
        return lesson

    def list_lessons(self, limit: int = 30) -> list[dict[str, str]]:
        rows = self._conn.execute(
            "SELECT id, story_id, title_zh, total_minutes, updated_at FROM lessons ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "story_id": r["story_id"],
                "title_zh": r["title_zh"],
                "total_minutes": str(r["total_minutes"]),
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]

    def duplicate_lesson(self, lesson_id: str) -> Optional[LessonPlan]:
        original = self.get_lesson(lesson_id)
        if not original:
            return None
        original.id = f"lesson_{uuid.uuid4().hex[:10]}"
        original.title_zh = f"{original.title_zh}（複本）"
        original.created_at = ""
        self.save_lesson(original)
        for img in original.assets:
            self.attach_asset(original.id, img)
        return self.get_lesson(original.id)
