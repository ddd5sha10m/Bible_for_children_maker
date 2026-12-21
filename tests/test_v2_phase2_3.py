"""Unit tests for V2.0 Phase 2 & 3: 52 short activities, 60-min LessonBuilder, LessonRepository, and ExportManager."""

from __future__ import annotations

import unittest

from app.core.export_manager import ExportManager
from app.core.lesson_builder import LessonBuilder, LessonRepository
from app.core.recommendation_engine import RecommendationEngine
from app.database.db import ACTIVITIES_JSON_PATH, Database
from app.database.models import ImageResult, LessonConditions
from app.database.repositories import ActivityRepository, StoryRepository


class TestV2Phase2And3(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database(":memory:")
        self.db.initialize()
        self.db.seed_from_json(activities_path=ACTIVITIES_JSON_PATH)
        self.story_repo = StoryRepository(self.db.conn)
        self.activity_repo = ActivityRepository(self.db.conn)
        self.lesson_repo = LessonRepository(self.db.conn)
        self.rec_engine = RecommendationEngine(self.story_repo, self.activity_repo)
        self.builder = LessonBuilder(self.story_repo, self.activity_repo, self.rec_engine)
        self.exporter = ExportManager()

    def tearDown(self) -> None:
        self.db.close()

    def test_52_short_activities_include_ot_and_group_games(self) -> None:
        activities = self.activity_repo.list_activities()
        self.assertGreaterEqual(len(activities), 50)
        for act in activities:
            self.assertLessEqual(act.duration_minutes, 15, f"{act.id} exceeds 15 minutes")
            self.assertGreaterEqual(act.duration_minutes, 8, f"{act.id} too short")
        ot_ids = [a.id for a in activities if a.id.startswith("act_ot_")]
        group_ids = [a.id for a in activities if a.id.startswith("act_group_")]
        self.assertEqual(len(ot_ids), 10)
        self.assertEqual(len(group_ids), 10)

    def test_lesson_builder_save_load_duplicate_and_attach_asset(self) -> None:
        lesson, _rec = self.builder.build_default_lesson(
            LessonConditions(story_id="nt_35", prep_minutes=30, teacher_count=2, age_profile="平均", parent_mode="不安排")
        )
        # 4 flexible stages with rest & regulation time, no rigid timer and no 親子回應
        self.assertEqual(len(lesson.stages), 4)
        stage_names = [s.name for s in lesson.stages]
        self.assertIn("休息與調整", stage_names)
        self.assertNotIn("親子回應", stage_names)
        self.assertIn("自制力", lesson.teacher_notes)
        self.lesson_repo.save_lesson(lesson)

        sample_img = ImageResult(
            id="freebibleimages:preschool-jesus-5000_01",
            source_id="freebibleimages",
            external_id="preschool-jesus-5000_01",
            title="學齡前繪本：五餅二魚 #01",
            creator="Sue Bentley / FreeBibleimages.org",
            preview_url="mock://preview/5000_01.jpg",
            download_url="mock://download/5000_01.jpg",
            source_page_url="mock://source/5000",
            license_code="CC BY-SA",
            license_url="mock://license/cc-by-sa",
            license_status="verified",
            is_downloadable=True,
        )
        self.lesson_repo.attach_asset(lesson.id, sample_img)

        loaded = self.lesson_repo.get_lesson(lesson.id)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.story_id, "nt_35")
        self.assertEqual(len(loaded.assets), 1)

        duplicated = self.lesson_repo.duplicate_lesson(lesson.id)
        self.assertIsNotNone(duplicated)
        assert duplicated is not None
        self.assertNotEqual(duplicated.id, lesson.id)
        self.assertIn("複本", duplicated.title_zh)
        self.assertEqual(len(duplicated.assets), 1)

    def test_export_manager_generates_simplified_traditional_chinese_documents(self) -> None:
        lesson, _rec = self.builder.build_default_lesson(LessonConditions(story_id="ot_22", parent_mode="不安排"))
        story = self.story_repo.get_story("ot_22")
        assert story is not None
        scenes = self.story_repo.get_scenes_for_story("ot_22")

        teacher_html = self.exporter.render_teacher_plan_html(lesson, story, scenes)
        slides_html = self.exporter.render_slides_html(lesson, story)

        self.assertIn("大衛與歌利亞", teacher_html)
        self.assertIn("自制力", teacher_html)
        self.assertIn("休息與調整", teacher_html)
        self.assertIn("今天記住一句話", slides_html)

    def test_age_profile_maps_to_elementary_and_mixed_dual_track_curricula(self) -> None:
        # Elementary track
        el_lesson, _ = self.builder.build_default_lesson(
            LessonConditions(story_id="ot_04", age_profile="國小組（7–12歲）", parent_mode="不安排")
        )
        self.assertEqual(el_lesson.curriculum_track, "elementary")
        self.assertIn("國小組", el_lesson.title_zh)
        self.assertIn("生活自然×社會", [s.name for s in el_lesson.stages])
        story = self.story_repo.get_story("ot_04")
        assert story is not None
        scenes = self.story_repo.get_scenes_for_story("ot_04")
        el_html = self.exporter.render_teacher_plan_html(el_lesson, story, scenes)
        el_slides = self.exporter.render_slides_html(el_lesson, story)
        self.assertIn("生活連結小發現", el_html)
        self.assertIn("生活小發現（自然 × 社會）", el_slides)

        # Mixed Kindergarten + Elementary track
        mix_lesson, _ = self.builder.build_default_lesson(
            LessonConditions(story_id="ot_04", age_profile="幼小混齡（幼稚園＋國小）", parent_mode="不安排")
        )
        self.assertEqual(mix_lesson.curriculum_track, "mixed")
        self.assertIn("幼小混齡", mix_lesson.title_zh)
        mix_html = self.exporter.render_teacher_plan_html(mix_lesson, story, scenes)
        self.assertIn("幼稚園組感官三畫面故事", mix_html)
        self.assertIn("國小組生活連結小發現", mix_html)


if __name__ == "__main__":
    unittest.main()
