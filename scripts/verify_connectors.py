"""Sprint 2 Live Feasibility Verification: 5 Representative Stories x 3 Image Sources."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.connectors.openclipart import OpenclipartConnector
from app.connectors.openverse import OpenverseConnector
from app.connectors.wikimedia import WikimediaConnector
from app.core.search_engine import SearchEngine
from app.core.story_engine import StoryEngine
from app.database.db import Database
from app.database.repositories import StoryRepository

TARGET_STORY_IDS = ["ot_04", "ot_22", "ot_14", "nt_27", "nt_35"]


def main() -> int:
    db = Database()
    db.initialize()
    db.seed_from_json()
    story_engine = StoryEngine(StoryRepository(db.conn))

    connectors = [
        OpenverseConnector(timeout=10.0),
        WikimediaConnector(timeout=10.0),
        OpenclipartConnector(timeout=10.0),
    ]
    search_engine = SearchEngine(connectors=connectors)

    report_lines = [
        "# Sprint 2 技術驗證報告：5 個代表性故事 × 3 個圖庫 API 實測",
        "",
        "| 故事 | 測試英文關鍵字 | Openverse (CC0/PDM) | Wikimedia Commons (CC0/PDM) | Openclipart (CC0) | 合計去重結果 | 耗時 (ms) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    details_lines = ["", "## 各故事前 3 筆品質優先排序結果", ""]

    try:
        for sid in TARGET_STORY_IDS:
            story, _ = story_engine.get_story_with_scenes(sid)
            if not story:
                continue
            keywords = story_engine.get_english_keywords(sid)
            report = search_engine.search_keywords(keywords, limit_per_source=15)

            def _cell(src: str) -> str:
                if src in report.source_errors:
                    return f"失敗（{report.source_errors[src][:45]}）"
                return f"{report.per_source_counts.get(src, 0)} 筆"

            row = (
                f"| {story.title_zh} | `{report.query_keyword}` | "
                f"{_cell('openverse')} | {_cell('wikimedia')} | {_cell('openclipart')} | "
                f"{len(report.results)} 筆 | {report.elapsed_ms} |"
            )
            report_lines.append(row)
            print(row)

            details_lines.append(f"### {story.title_zh}（`{report.query_keyword}`）")
            if not report.results:
                details_lines.append("- 目前無符合嚴格 CC0 / PDM 條件的結果。")
            for idx, img in enumerate(report.results[:3], 1):
                details_lines.append(
                    f"{idx}. **[{img.source_id}]** {img.title} — 授權：`{img.license_code}`｜風格：`{img.style}`｜格式：`{img.file_format}`｜相關分：`{img.relevance_score}`"
                )
            details_lines.append("")

        out_path = ROOT / "docs" / "sprint2_verification_report.md"
        out_path.write_text("\n".join(report_lines + details_lines) + "\n", encoding="utf-8")
        print(f"\n驗證報告已儲存至：{out_path}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
