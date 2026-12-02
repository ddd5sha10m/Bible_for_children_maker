"""Sprint 3 Acceptance Tool: Sample 30 Verified Downloadable Images for Manual License Audit (Section 7)."""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.connectors.openverse import OpenverseConnector
from app.connectors.wikimedia import WikimediaConnector
from app.core.license_engine import LicenseAuditResult
from app.core.search_engine import SearchEngine
from app.core.story_engine import StoryEngine
from app.database.db import Database
from app.database.repositories import ImageRepository, StoryRepository

AUDIT_STORY_IDS = ["ot_04", "ot_22", "ot_14", "nt_27", "nt_35", "ot_01", "ot_25", "nt_33"]


def main() -> int:
    db = Database()
    db.initialize()
    db.seed_from_json(replace_existing=True)
    story_engine = StoryEngine(StoryRepository(db.conn))
    image_repo = ImageRepository(db.conn)
    search_engine = SearchEngine(connectors=[OpenverseConnector(timeout=10.0), WikimediaConnector(timeout=10.0)])

    verified_pool: list[tuple[str, LicenseAuditResult]] = []
    seen_ids: set[str] = set()
    total_checked = 0
    total_unverified = 0
    total_rejected = 0

    try:
        for sid in AUDIT_STORY_IDS:
            story, _ = story_engine.get_story_with_scenes(sid)
            if not story:
                continue
            keywords = story_engine.get_english_keywords(sid)
            report = search_engine.search_keywords(
                keywords,
                limit_per_source=12,
                min_target_results=10,
                max_keyword_attempts=3,
                verify_licenses=True,
                verify_top_n=10,
            )
            print(
                f"[{story.title_zh}] 使用關鍵字: {report.keywords_used} | "
                f"總結果: {len(report.results)} | 驗證項目: {len(report.audit_results)} | "
                f"耗時: {report.elapsed_ms} ms"
            )
            for audit in report.audit_results:
                total_checked += 1
                image_repo.upsert_image(audit.image)
                if audit.status == "verified" and audit.image.is_downloadable and audit.image.id not in seen_ids:
                    seen_ids.add(audit.image.id)
                    verified_pool.append((story.title_zh, audit))
                elif audit.status == "unverified":
                    total_unverified += 1
                elif audit.status == "rejected":
                    total_rejected += 1

            if len(verified_pool) >= 36:
                break

        rng = random.Random(42)
        sample = verified_pool if len(verified_pool) <= 30 else rng.sample(verified_pool, 30)

        lines = [
            "# Sprint 3 授權驗收抽查表（隨機 30 張可下載圖片）",
            "",
            f"- 抽查來源圖庫：`Openverse` + `Wikimedia Commons`（`Openclipart` 依決策暫停使用）",
            f"- 本次驗證總數：**{total_checked} 張**（通過可下載：`{len(verified_pool)}`｜授權證據不足轉僅顯示來源：`{total_unverified}`｜授權衝突排除：`{total_rejected}`）",
            f"- 隨機抽取待人工確認：**{len(sample)} 張**（依規格書第 7 節：30 張全部確認通過後即可作為正式版授權驗收基準）",
            "",
            "| # | 故事 | 來源 | 圖片名稱 | 授權 | 系統驗證證據 | 原始頁面連結 | 人工確認 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for idx, (story_title, audit) in enumerate(sample, 1):
            img = audit.image
            safe_title = img.title.replace("|", " ").strip()[:55]
            safe_evidence = audit.evidence.replace("|", " ").strip()
            lines.append(
                f"| {idx} | {story_title} | {img.source_id} | {safe_title} | `{img.license_code}` | "
                f"{safe_evidence} | [原始頁]({img.source_page_url}) | [ ] 通過 |"
            )

        out_path = ROOT / "docs" / "sprint3_license_audit_30.md"
        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n已完成 Sprint 3 驗證！通過可下載 {len(verified_pool)} 張，已輸出 30 張抽查表：{out_path}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
