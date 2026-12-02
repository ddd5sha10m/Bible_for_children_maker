"""Unit tests for Sprint 1: 50-story dataset, scenes with teaching fields, SQLite seeding, and StoryEngine."""

from __future__ import annotations

import json
import unittest

from app.config import SCENES_JSON_PATH, STORIES_JSON_PATH
from app.core.story_engine import StoryEngine
from app.database.db import Database
from app.database.models import Story
from app.database.repositories import StoryRepository


class TestStoryDatabaseAndEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database(":memory:")
        self.db.initialize()
        self.stories_count, self.scenes_count = self.db.seed_from_json(
            STORIES_JSON_PATH, SCENES_JSON_PATH
        )
        self.repo = StoryRepository(self.db.conn)
        self.engine = StoryEngine(self.repo)

    def tearDown(self) -> None:
        self.db.close()

    def test_ac003_fifty_stories_and_scenes_completeness(self) -> None:
        """AC-003: Exactly 50 stories (25 OT + 25 NT), each with >= 3 narrative scenes, teaching points & key verses."""
        stories = self.engine.list_stories()
        self.assertEqual(len(stories), 50)
        self.assertEqual(self.stories_count, 50)

        ot = [s for s in stories if s.testament == "OT"]
        nt = [s for s in stories if s.testament == "NT"]
        self.assertEqual(len(ot), 25)
        self.assertEqual(len(nt), 25)

        for story in stories:
            self.assertTrue(story.title_zh.strip())
            self.assertTrue(story.title_en.strip())
            self.assertTrue(story.bible_reference.strip())
            self.assertTrue(story.summary.strip())
            self.assertGreaterEqual(len(story.aliases), 3, f"{story.id} should have >= 3 aliases")
            self.assertGreaterEqual(len(story.keywords_en), 3, f"{story.id} should have >= 3 English keywords")

            scenes = self.repo.get_scenes_for_story(story.id)
            self.assertGreaterEqual(len(scenes), 3, f"{story.id} must have >= 3 scenes")
            sequences = [sc.sequence for sc in scenes]
            self.assertEqual(sequences, list(range(1, len(scenes) + 1)), f"{story.id} scenes must be sequential")
            for sc in scenes:
                self.assertGreaterEqual(len(sc.keywords_en), 2, f"{sc.id} must have English keywords")
                self.assertTrue(sc.bible_reference.strip())
                self.assertTrue(sc.key_verse.strip(), f"{sc.id} must have key_verse")
                self.assertGreaterEqual(len(sc.teaching_points), 2, f"{sc.id} must have >= 2 teaching_points")
                self.assertTrue(sc.life_application.strip(), f"{sc.id} must have life_application")

    def test_ac001_exact_chinese_title_search(self) -> None:
        """AC-001: Searching by exact Traditional Chinese title finds the right story as #1."""
        for title, expected_id in [
            ("挪亞方舟", "ot_04"),
            ("大衛與歌利亞", "ot_22"),
            ("過紅海", "ot_14"),
            ("耶穌降生", "nt_27"),
            ("五餅二魚", "nt_35"),
        ]:
            matches = self.engine.search(title)
            self.assertTrue(matches, f"Expected match for {title}")
            self.assertEqual(matches[0].story.id, expected_id)
            self.assertEqual(matches[0].match_type, "exact_title")

    def test_ac002_alias_and_colloquial_search(self) -> None:
        """AC-002: Colloquial queries & aliases map to the right story (including spec example)."""
        cases = [
            ("耶穌變出食物", "nt_35"),
            ("諾亞方舟", "ot_04"),
            ("大衛打巨人", "ot_22"),
            ("摩西過紅海", "ot_14"),
            ("爬桑樹的撒該", "nt_39"),
            ("拆屋頂", "nt_32"),
            ("棕枝主日", "nt_42"),
            ("掃羅歸主", "nt_49"),
            ("紅豆湯", "ot_08"),
            ("馬槽裡的嬰孩", "nt_27"),
        ]
        for query, expected_id in cases:
            matches = self.engine.search(query)
            self.assertTrue(matches, f"No match for alias query: {query}")
            self.assertEqual(matches[0].story.id, expected_id, f"Wrong story for {query}")

        suggestion = self.engine.did_you_mean("耶穌變出食物")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.story.title_zh, "五餅二魚")

    def test_teaching_point_search(self) -> None:
        """Teachers can search stories/scenes by Sunday-school teaching points like 勇敢, 忍耐, 恩典."""
        for theme in ["勇敢", "忍耐", "恩典"]:
            themed = self.engine.search_by_teaching_point(theme)
            self.assertGreaterEqual(len(themed), 5, f"Expected multiple stories for theme '{theme}'")
            direct = self.engine.search(theme, limit=5, record_history=False)
            self.assertTrue(direct, f"Expected search() matches for theme '{theme}'")

    def test_english_keyword_extraction_for_story_and_scene(self) -> None:
        """FR-003: Scene keywords come before story anchor keywords and are deduplicated."""
        keywords = self.engine.get_english_keywords("ot_04", scene_id="ot_04_s3")
        self.assertIn("animals entering noah's ark", keywords)
        self.assertEqual(keywords[0], "animals entering noah's ark")
        self.assertIn("noah's ark", keywords)
        self.assertEqual(len(keywords), len(set(k.lower() for k in keywords)))

    def test_search_history_and_suggestions(self) -> None:
        """FR-004 & FR-006: Autocomplete suggestions and search history persistence."""
        suggestions = self.engine.suggest("耶穌")
        self.assertGreaterEqual(len(suggestions), 3)

        self.engine.search("五餅二魚")
        self.engine.search("挪亞方舟")
        history = self.repo.get_recent_searches(limit=5)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["query"], "挪亞方舟")
        self.assertEqual(history[0]["matched_story_id"], "ot_04")

    def test_admin_mode_upsert_story(self) -> None:
        """Section 9C: Admin mode can add/update stories without touching source code."""
        new_story = Story(
            id="ot_51",
            testament="OT",
            title_zh="約拿與大魚",
            title_en="Jonah and the Big Fish",
            aliases=["約拿在魚肚裡", "尼尼微城", "約拿逃跑"],
            bible_reference="約拿書 1–4 章",
            summary="先知約拿躲避神的呼召被大魚吞進腹中三天三夜，禱告悔改後前往尼尼微傳講神的信息。",
            keywords_en=["jonah and the whale", "jonah big fish bible"],
            category="信心與順服",
            is_active=True,
        )
        self.repo.upsert_story(new_story)
        matches = self.engine.search("約拿在魚肚裡")
        self.assertTrue(matches)
        self.assertEqual(matches[0].story.id, "ot_51")

    def test_json_referential_integrity(self) -> None:
        """Ensure every scene in scenes.json references a valid story in stories.json."""
        stories = json.loads(STORIES_JSON_PATH.read_text(encoding="utf-8"))
        scenes = json.loads(SCENES_JSON_PATH.read_text(encoding="utf-8"))
        story_ids = {s["id"] for s in stories}
        self.assertEqual(len(story_ids), 50)
        for sc in scenes:
            self.assertIn(sc["story_id"], story_ids)


if __name__ == "__main__":
    unittest.main()
