"""Unit tests for quarterly data packs, draft/approved lifecycle, and ChurchScriptureStoriesConnector."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.config import CORE_DATA_DIR, QUARTERS_DIR
from app.connectors.church_scripture_stories import ChurchScriptureStoriesConnector
from app.core.recommendation_engine import RecommendationEngine
from app.core.search_engine import SearchEngine
from app.database.db import ACTIVITIES_JSON_PATH, Database
from app.database.models import LessonConditions
from app.database.repositories import ActivityRepository, StoryRepository


class TestQuarterlyPacksAndDraftLifecycle(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self._tmpdir.name) / "test.db")
        self.db.initialize()
        self.db.seed_from_json(activities_path=ACTIVITIES_JSON_PATH, quarters_dir=None)
        self.story_repo = StoryRepository(self.db.conn)
        self.activity_repo = ActivityRepository(self.db.conn)
        self.rec_engine = RecommendationEngine(self.story_repo, self.activity_repo)

    def tearDown(self) -> None:
        self.db.close()
        self._tmpdir.cleanup()

    def test_core_and_quarterly_directories_exist(self) -> None:
        self.assertTrue((CORE_DATA_DIR / "stories.json").is_file())
        self.assertTrue((CORE_DATA_DIR / "scenes.json").is_file())
        self.assertTrue((CORE_DATA_DIR / "activities.json").is_file())
        self.assertTrue((QUARTERS_DIR / "2027_Q1" / "manifest.json").is_file())
        self.assertTrue((QUARTERS_DIR / "2027_Q1" / "curriculum.json").is_file())

    def test_quarterly_pack_defaults_to_draft_and_does_not_affect_approved_queries(self) -> None:
        quarters_root = Path(self._tmpdir.name) / "quarters"
        pack_dir = quarters_root / "2027_Q2"
        pack_dir.mkdir(parents=True)
        (pack_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "quarter_tag": "2027_Q2",
                    "title": "2027 Q2 測試季度包",
                    "enabled": True,
                    "default_status": "draft",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (pack_dir / "activities.json").write_text(
            json.dumps(
                [
                    {
                        "id": "act_q2_draft_01",
                        "title_zh": "季度草稿測試活動",
                        "activity_type": "sensory",
                        "story_ids": ["ot_22"],
                        "themes": ["勇氣", "信靠"],
                        "age_groups": ["3-4", "5-6"],
                        "duration_minutes": 10,
                        "min_kids": 2,
                        "max_kids": 12,
                        "prep_minutes": 5,
                        "prep_difficulty": "低",
                        "energy_level": "靜態",
                        "parent_participation": "可選",
                        "solo_child_alternative": "一對一引導",
                        "materials": [{"name": "軟墊", "quantity": "1張", "advance_prep": False}],
                        "steps": ["步驟一：一起探索"],
                        "safety_notes": "全程留意安全。",
                    }
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        before_approved = len(self.activity_repo.list_activities())
        summary = self.db.seed_quarterly_packs(quarters_dir=quarters_root)
        self.assertEqual(summary["2027_Q2"]["activities"], 1)

        # Default list_activities() only returns approved rows -> unchanged!
        self.assertEqual(len(self.activity_repo.list_activities()), before_approved)
        self.assertIsNone(
            next((a for a in self.activity_repo.list_activities() if a.id == "act_q2_draft_01"), None)
        )

        # include_drafts=True sees the draft item
        all_with_drafts = self.activity_repo.list_activities(include_drafts=True)
        draft_item = next((a for a in all_with_drafts if a.id == "act_q2_draft_01"), None)
        self.assertIsNotNone(draft_item)
        assert draft_item is not None
        self.assertEqual(draft_item.status, "draft")
        self.assertEqual(draft_item.quarter_tag, "2027_Q2")

        # Approve the quarter pack -> now visible in normal queries & recommendation engine
        promoted = self.activity_repo.approve_quarter_pack("2027_Q2")
        self.assertEqual(promoted["activities"], 1)
        self.assertEqual(len(self.activity_repo.list_activities()), before_approved + 1)

        rec = self.rec_engine.recommend(LessonConditions(story_id="ot_22"))
        self.assertIsNotNone(rec.primary_activity)


class TestChurchScriptureStoriesConnector(unittest.TestCase):
    def test_parses_and_deduplicates_imgs_with_copyright_link_only_policy(self) -> None:
        sample_html = """
        <html><body>
          <img src="https://www.churchofjesuschrist.org/imgs/32fa80065e8d11ecbcd2eeeeac1e6b88b4901b96/full/!320%2C/0/default" />
          <img src="https://www.churchofjesuschrist.org/imgs/32fa80065e8d11ecbcd2eeeeac1e6b88b4901b96/full/!640%2C/0/default" />
          <img src="https://www.churchofjesuschrist.org/imgs/8fb4ea3c2cc6eac0337f98b89ea9475447cf6ab8/full/!500%2C/0/default" />
        </body></html>
        """
        connector = ChurchScriptureStoriesConnector(page_fetcher=lambda _url, timeout=8.0: sample_html)
        results = connector.search("noah's ark")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].source_id, "church_scripture_stories")
        self.assertFalse(results[0].is_downloadable)
        self.assertEqual(results[0].license_status, "unverified")
        self.assertIn("lang=yue", results[0].source_page_url)
        self.assertIn("32fa80065e8d11ecbcd2eeeeac1e6b88b4901b96/full/!320%2C/0/default", results[0].preview_url)
        self.assertIn("32fa80065e8d11ecbcd2eeeeac1e6b88b4901b96/full/!1000%2C/0/default", results[0].download_url)
        self.assertIsNone(connector.get_download_url(results[0]))

        # Also verify SearchEngine keeps link-only storybook previews when verify_licenses=True
        engine = SearchEngine(connectors=[connector])
        report = engine.search_keywords(["noah's ark"], verify_licenses=True)
        self.assertEqual(len(report.results), 2)
        self.assertEqual(len(report.rejected_results), 0)

    def test_matches_epistles_for_2027_q1_curriculum(self) -> None:
        connector = ChurchScriptureStoriesConnector(page_fetcher=lambda _url, timeout=8.0: "")
        matched = connector._match_page("1 corinthians 12")
        self.assertIsNotNone(matched)
        assert matched is not None
        self.assertIn("61-paul-compares-church-to-the-body-of-christ", matched[0])


class TestQuarterPackToolCLI(unittest.TestCase):
    def test_init_validate_import_and_approve_workflow(self) -> None:
        from scripts import quarter_pack_tool as qtool

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            quarters_dir = tmp / "quarters"
            quarters_dir.mkdir()
            db_path = tmp / "workflow.db"
            backups_dir = tmp / "backups"

            # Prepare DB with core seed
            db = Database(db_path)
            db.initialize()
            db.seed_from_json(activities_path=ACTIVITIES_JSON_PATH, quarters_dir=None)
            base_count = len(ActivityRepository(db.conn).list_activities())
            db.close()

            # 1. init from template
            pack_dir = qtool.init_pack(
                "2027_Q3",
                title="2027 Q3 測試季",
                date_range="2027-07-04 ~ 2027-09-26",
                quarters_dir=quarters_dir,
            )
            self.assertTrue((pack_dir / "manifest.json").is_file())

            # 2. write one valid activity into the new quarter pack
            (pack_dir / "activities.json").write_text(
                json.dumps(
                    [
                        {
                            "id": "q27q3_act_01",
                            "title_zh": "CLI 測試活動",
                            "activity_type": "sensory",
                            "story_ids": ["ot_01"],
                            "themes": ["創造", "感謝"],
                            "age_groups": ["3-4", "5-6"],
                            "duration_minutes": 10,
                            "min_kids": 2,
                            "max_kids": 12,
                            "prep_minutes": 5,
                            "prep_difficulty": "低",
                            "energy_level": "動態",
                            "parent_participation": "可選",
                            "solo_child_alternative": "一對一互動",
                            "materials": [{"name": "色卡", "quantity": "1組", "advance_prep": False}],
                            "steps": ["孩子挑選色卡並跳到對應顏色地墊，全班一起拍手歡呼。"],
                            "safety_notes": "留意跑跳空間。",
                            "engagement_indicators": ["即時回饋", "身體參與", "有選擇權"],
                        }
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            # 3. validate passes
            errors = qtool.validate_pack("2027_Q3", quarters_dir=quarters_dir)
            self.assertEqual(errors, [])

            # 4. import as draft -> approved count unchanged
            imported = qtool.import_pack("2027_Q3", db_path=db_path, quarters_dir=quarters_dir)
            self.assertEqual(imported["activities"], 1)

            db = Database(db_path)
            self.assertEqual(len(ActivityRepository(db.conn).list_activities()), base_count)
            db.close()

            # 5. approve -> creates backup and promotes draft to approved
            backup_path, promoted = qtool.approve_pack(
                "2027_Q3", db_path=db_path, backups_dir=backups_dir
            )
            self.assertIsNotNone(backup_path)
            assert backup_path is not None
            self.assertTrue(backup_path.is_file())
            self.assertEqual(promoted["activities"], 1)

            db = Database(db_path)
            self.assertEqual(len(ActivityRepository(db.conn).list_activities()), base_count + 1)
            db.close()


if __name__ == "__main__":
    unittest.main()
