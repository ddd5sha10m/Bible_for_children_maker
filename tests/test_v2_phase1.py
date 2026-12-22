"""Unit tests for V2.0 Phase 1: 50 stories age-tiering, 32 activities, SQLite migration & RecommendationEngine."""

from __future__ import annotations

import unittest

from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH, RecommendationEngine
from app.database.db import ACTIVITIES_JSON_PATH, Database
from app.database.models import LessonConditions
from app.database.repositories import ActivityRepository, StoryRepository


class TestV2Phase1Foundation(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database(":memory:")
        self.db.initialize()
        self.db.seed_from_json(activities_path=ACTIVITIES_JSON_PATH)
        self.story_repo = StoryRepository(self.db.conn)
        self.activity_repo = ActivityRepository(self.db.conn)
        self.rec_engine = RecommendationEngine(self.story_repo, self.activity_repo)

    def tearDown(self) -> None:
        self.db.close()

    def test_all_50_stories_have_v2_age_tiering_fields(self) -> None:
        stories = self.story_repo.list_stories()
        self.assertEqual(len(stories), 50)
        for st in stories:
            self.assertTrue(st.core_message.strip(), f"{st.id} missing core_message")
            self.assertTrue(st.memory_verse_simple.strip(), f"{st.id} missing memory_verse_simple")
            self.assertTrue(st.age_3_4_guide.strip(), f"{st.id} missing age_3_4_guide")
            self.assertTrue(st.age_5_6_guide.strip(), f"{st.id} missing age_5_6_guide")
            self.assertTrue(st.teaching_notes.strip(), f"{st.id} missing teaching_notes")

    def test_activity_library_covers_all_9_categories_and_materials(self) -> None:
        activities = self.activity_repo.list_activities()
        self.assertGreaterEqual(len(activities), 137)
        types_present = {a.activity_type for a in activities}
        self.assertEqual(types_present, set(ACTIVITY_TYPE_LABELS_ZH.keys()))
        sensory_acts = [a for a in activities if a.activity_type == "sensory"]
        self.assertEqual(len(sensory_acts), 85)
        for act in activities:
            self.assertTrue(act.steps, f"{act.id} missing steps")
            self.assertTrue(act.safety_notes.strip(), f"{act.id} missing safety_notes")
            self.assertTrue(act.solo_child_alternative.strip(), f"{act.id} missing solo_child_alternative")

    def test_recommendation_engine_respects_craft_and_story_match(self) -> None:
        # David & Goliath with avoid craft -> should recommend a direct ot_22 match, NOT a craft
        rec_no_craft = self.rec_engine.recommend(
            LessonConditions(story_id="ot_22", prep_minutes=15, teacher_count=1, craft_pref="避免")
        )
        self.assertIsNotNone(rec_no_craft.worship_activity)
        self.assertIsNotNone(rec_no_craft.primary_activity)
        self.assertIsNotNone(rec_no_craft.backup_activity)
        assert rec_no_craft.primary_activity is not None
        self.assertNotEqual(rec_no_craft.primary_activity.activity_type, "craft")
        self.assertIn("ot_22", rec_no_craft.primary_activity.story_ids)
        self.assertIsNotNone(rec_no_craft.parent_guide)
        assert rec_no_craft.parent_guide is not None
        self.assertEqual(rec_no_craft.parent_guide.estimated_minutes, "3–5 分鐘")

        # Noah's Ark with craft preferred -> should boost craft
        rec_craft = self.rec_engine.recommend(
            LessonConditions(story_id="ot_04", prep_minutes=60, teacher_count=2, craft_pref="希望安排")
        )
        assert rec_craft.primary_activity is not None
        self.assertEqual(rec_craft.primary_activity.activity_type, "craft")
        self.assertTrue(rec_craft.materials_summary)

        # Sensory activity recommendation for 3-4 age profile
        rec_sensory = self.rec_engine.recommend(
            LessonConditions(story_id="ot_22", prep_minutes=15, teacher_count=1, age_profile="3-4較多", craft_pref="避免")
        )
        assert rec_sensory.primary_activity is not None
        self.assertIn("ot_22", rec_sensory.primary_activity.story_ids)
        self.assertIn(rec_sensory.primary_activity.activity_type, {"sensory", "movement", "story_interaction"})


if __name__ == "__main__":
    unittest.main()
