"""Unit tests for ActivityRepository CRUD & JSON sync (Activity Editor feature)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.database.db import Database
from app.database.models import Activity, ActivityMaterial
from app.database.repositories import ActivityRepository


class TestActivityEditorRepository(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmpdir.name) / "test.db"
        self.db = Database(db_path=db_path)
        self.db.initialize()
        self.repo = ActivityRepository(self.db.conn)

    def tearDown(self) -> None:
        self.db.close()
        self._tmpdir.cleanup()

    def _sample_activity(self, act_id: str = "act_test_001", title: str = "測試活動") -> Activity:
        return Activity(
            id=act_id,
            title_zh=title,
            activity_type="movement",
            story_ids=["ot_001"],
            themes=["愛", "分享"],
            age_groups=["3-4", "5-6"],
            duration_minutes=12,
            min_kids=2,
            max_kids=15,
            prep_minutes=5,
            prep_difficulty="低",
            energy_level="動態",
            parent_participation="不需要",
            solo_child_alternative="改為老師與孩子兩人輪流。",
            materials=[
                ActivityMaterial(name="軟球", quantity="1顆", advance_prep=False),
                ActivityMaterial(name="貼紙", quantity="每人1張", advance_prep=True),
            ],
            steps=["先圍成小圈圈", "跟著音樂傳球"],
            safety_notes="提醒輕輕傳遞，避免丟擲。",
        )

    def test_upsert_insert_and_update_replaces_materials(self) -> None:
        act = self._sample_activity()
        self.repo.upsert_activity(act)

        loaded = self.repo.get_activity(act.id)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.title_zh, "測試活動")
        self.assertEqual(len(loaded.materials), 2)
        self.assertTrue(loaded.materials[1].advance_prep)

        # Update title and replace materials
        updated = self._sample_activity(title="更新後的測試活動")
        updated.materials = [ActivityMaterial(name="絲巾", quantity="每人1條", advance_prep=False)]
        updated.steps = ["步驟一"]
        self.repo.upsert_activity(updated)

        reloaded = self.repo.get_activity(act.id)
        self.assertIsNotNone(reloaded)
        assert reloaded is not None
        self.assertEqual(reloaded.title_zh, "更新後的測試活動")
        self.assertEqual(len(reloaded.materials), 1)
        self.assertEqual(reloaded.materials[0].name, "絲巾")
        self.assertEqual(reloaded.steps, ["步驟一"])

    def test_delete_activity_removes_record_and_materials(self) -> None:
        act = self._sample_activity()
        self.repo.upsert_activity(act)
        self.assertTrue(self.repo.delete_activity(act.id))
        self.assertIsNone(self.repo.get_activity(act.id))
        self.assertFalse(self.repo.delete_activity(act.id))

        mat_count = self.db.conn.execute(
            "SELECT COUNT(*) FROM activity_materials WHERE activity_id = ?",
            (act.id,),
        ).fetchone()[0]
        self.assertEqual(mat_count, 0)

    def test_export_activities_to_json(self) -> None:
        act1 = self._sample_activity("act_a", "活動甲")
        act2 = self._sample_activity("act_b", "活動乙")
        self.repo.upsert_activity(act1)
        self.repo.upsert_activity(act2)

        out_path = Path(self._tmpdir.name) / "activities_export.json"
        saved_path = self.repo.export_activities_to_json(output_path=out_path)
        self.assertEqual(saved_path, out_path)
        self.assertTrue(out_path.exists())

        payload = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertEqual(len(payload), 2)
        self.assertEqual(payload[0]["id"], "act_a")
        self.assertEqual(payload[0]["title_zh"], "活動甲")
        self.assertEqual(payload[0]["materials"][0]["name"], "軟球")
        self.assertEqual(payload[1]["id"], "act_b")


if __name__ == "__main__":
    unittest.main()
