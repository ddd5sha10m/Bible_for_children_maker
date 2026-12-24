"""Bible Story Finder entry point.

Sprint 1-3 CLI mode supports testing:
- 50-story database & 203 narrative scenes (with key verses, teaching points, and Bible chapter keywords)
- Chinese title, alias, and teaching-point search
- Live parallel image search (Openverse + Wikimedia Commons; Openclipart disabled for v1)
- 3-tier strict CC0 / PDM license verification
Sprint 4 will launch the PySide6 Traditional Chinese desktop GUI from here.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure the directory containing main.py always takes precedence over any
# globally installed package named `app` (and works regardless of CWD).
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

if not (_PROJECT_ROOT / "app" / "connectors" / "freebibleimages.py").is_file():
    print(f"[錯誤] 找不到必要模組資料夾：{_PROJECT_ROOT / 'app' / 'connectors'}")
    print("請確認複製或解壓縮到這台電腦時，整個 app/ 子資料夾（包含 connectors、core、database、services、ui）都有完整複製。")
    raise SystemExit(1)

from app.connectors.church_scripture_stories import ChurchScriptureStoriesConnector
from app.connectors.freebibleimages import FreeBibleimagesPreschoolConnector
from app.connectors.openverse import OpenverseConnector
from app.connectors.sweet_publishing import SweetPublishingConnector
from app.connectors.wikimedia import WikimediaConnector
from app.core.search_engine import SearchEngine
from app.core.story_engine import StoryEngine
from app.database.db import Database
from app.database.repositories import ImageRepository, StoryRepository


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bible Story Finder｜聖經故事素材搜尋器")
    parser.add_argument("--query", "-q", type=str, help="以繁體中文、別名或教學重點搜尋（例如：耶穌變出食物）")
    parser.add_argument("--theme", "-t", type=str, help="依兒童主日學教學重點查詢（例如：勇敢、忍耐、恩典）")
    parser.add_argument("--scene", "-s", type=int, help="搭配 --search-images 指定情節順序編號（例如：3）")
    parser.add_argument("--search-images", action="store_true", help="連網平行搜尋公開圖庫 CC0 / PDM 素材")
    parser.add_argument("--verify-licenses", action="store_true", help="執行 Sprint 3 三層授權原始頁面驗證")
    parser.add_argument("--style", type=str, default="all", help="篩選風格：watercolor/cartoon/vector/classic/realistic/sketch/other/all")
    parser.add_argument("--list", action="store_true", help="列出目前資料庫中所有聖經故事")
    parser.add_argument("--reseed", action="store_true", help="從 data/stories.json 與 data/scenes.json 重新同步 SQLite")
    args = parser.parse_args(argv)

    db = Database()
    db.initialize()
    stories_count, scenes_count = db.seed_from_json(replace_existing=args.reseed)
    engine = StoryEngine(StoryRepository(db.conn))
    image_repo = ImageRepository(db.conn)

    try:
        if args.list:
            stories = engine.list_stories()
            print(f"共載入 {len(stories)} 個聖經故事（{scenes_count} 個情節）：")
            for s in stories:
                print(f"  [{s.id}] ({s.testament}) {s.title_zh} — {s.bible_reference}")
            return 0

        if args.theme:
            themed = engine.search_by_teaching_point(args.theme)
            if not themed:
                print(f"找不到包含教學重點「{args.theme}」的情節。")
                return 0
            print(f"包含教學重點「{args.theme}」的故事共 {len(themed)} 個：")
            for story, matched_scenes in themed:
                print(f"  - {story.title_zh}（{story.bible_reference}）")
                for sc in matched_scenes:
                    print(f"      情節 {sc.sequence}：{sc.title_zh}｜重點：{'、'.join(sc.teaching_points)}")
                    print(f"      金句：{sc.key_verse}")
            return 0

        if args.query:
            matches = engine.search(args.query, limit=3)
            if not matches:
                print(f"找不到與「{args.query}」相關的聖經故事。")
                return 0
            top = matches[0]
            if top.match_type != "exact_title":
                print(f"你是不是想搜尋這個故事？ -> {top.story.title_zh}（{top.story.bible_reference}）")
            else:
                print(f"符合故事：{top.story.title_zh}（{top.story.bible_reference}）")
            print(f"摘要：{top.story.summary}")
            print(f"英文關鍵字：{', '.join(top.story.keywords_en)}")

            selected_scene = None
            if args.scene:
                for sc in top.scenes:
                    if sc.sequence == args.scene:
                        selected_scene = sc
                        break

            if not args.search_images:
                print("故事情節（依聖經敘事順序）：")
                for scene in top.scenes:
                    print(f"  {scene.sequence}. {scene.title_zh} ({scene.bible_reference})")
                    print(f"     重點：{'、'.join(scene.teaching_points)}")
                    print(f"     金句：{scene.key_verse}")
                    print(f"     應用：{scene.life_application}")
                    print(f"     英文：{', '.join(scene.keywords_en)}")
                return 0

            # Active connectors (Openclipart temporarily disabled per Sprint 3 decision)
            keywords = engine.get_english_keywords(
                top.story.id, scene_id=selected_scene.id if selected_scene else None
            )
            label = f"{top.story.title_zh} / {selected_scene.title_zh}" if selected_scene else top.story.title_zh
            print(f"\n正在平行搜尋圖庫素材：{label}（備選關鍵字：{', '.join(keywords[:3])}）...")
            search_engine = SearchEngine(
                connectors=[
                    FreeBibleimagesPreschoolConnector(),
                    ChurchScriptureStoriesConnector(),
                    SweetPublishingConnector(),
                    OpenverseConnector(),
                    WikimediaConnector(),
                ]
            )
            report = search_engine.search_keywords(
                keywords,
                style_filter=args.style,
                verify_licenses=args.verify_licenses,
            )
            if args.verify_licenses:
                for img in report.results[:12] + report.rejected_results:
                    image_repo.upsert_image(img)

            print(
                f"搜尋完成（{report.elapsed_ms} ms）｜使用關鍵字：{report.keywords_used}｜"
                f"各來源筆數：{report.per_source_counts}"
            )
            if report.rejected_results:
                print(f"已依嚴格授權政策排除：{len(report.rejected_results)} 筆")
            if report.source_errors:
                print(f"部分來源異常（不影響其他結果）：{report.source_errors}")
            for idx, img in enumerate(report.results[:8], 1):
                dl_tag = "可下載" if img.is_downloadable else "僅顯示來源"
                print(
                    f"  {idx}. [{img.source_id}] {img.title} | 授權:{img.license_code}({img.license_status}/{dl_tag}) "
                    f"| 風格:{img.style} | 相關分:{img.relevance_score}"
                )
            return 0

        # Launch PySide6 Desktop GUI when run without CLI arguments (Sprint 4)
        try:
            from PySide6.QtWidgets import QApplication
            from app.ui.main_window import MainWindow
        except ImportError:
            print(f"Bible Story Finder Sprint 1–4 已就緒：{stories_count} 個故事、{scenes_count} 個情節。")
            print("尚未安裝 PySide6，請先執行：pip install -r requirements.txt")
            print("或使用 CLI 模式測試：python3 main.py --query \"五餅二魚\" --search-images --verify-licenses")
            return 0

        qt_app = QApplication(sys.argv)
        window = MainWindow(db)
        window.show()
        return qt_app.exec()
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
