"""CLI helper for safe quarterly data expansion (init / validate / import / approve).

Usage:
    python3 scripts/quarter_pack_tool.py init 2027_Q2 --title "2027 Q2 使徒行傳"
    python3 scripts/quarter_pack_tool.py validate 2027_Q2
    python3 scripts/quarter_pack_tool.py import 2027_Q2
    python3 scripts/quarter_pack_tool.py approve 2027_Q2
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import ACTIVITIES_JSON_PATH, DATA_DIR, DEFAULT_DB_PATH, QUARTERS_DIR, STORIES_JSON_PATH
from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH
from app.database.db import Database
from app.database.repositories import ActivityRepository

TEMPLATE_DIR = QUARTERS_DIR / "_template"
BACKUPS_DIR = DATA_DIR / "backups"
VALID_STATUSES = {"draft", "approved", "archived"}
VALID_ENGAGEMENT_INDICATORS = {
    "即時回饋",
    "可預測中帶有驚喜",
    "身體參與",
    "有選擇權",
    "有故事與角色",
    "成功率適中",
    "社交互動",
    "正向情緒與安全感",
}


def init_pack(quarter_tag: str, title: str, date_range: str, quarters_dir: Path = QUARTERS_DIR) -> Path:
    target_dir = quarters_dir / quarter_tag
    if target_dir.exists():
        raise FileExistsError(f"季度資料夾已存在：{target_dir}")
    template_src = quarters_dir / "_template"
    if not template_src.exists():
        template_src = TEMPLATE_DIR
    shutil.copytree(template_src, target_dir)

    manifest_path = target_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["quarter_tag"] = quarter_tag
    manifest["title"] = title or f"{quarter_tag} 季度主日學教材"
    manifest["date_range"] = date_range or ""
    manifest["enabled"] = True
    manifest["default_status"] = "draft"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target_dir


def validate_pack(
    quarter_tag: str,
    quarters_dir: Path = QUARTERS_DIR,
    core_stories_path: Path = STORIES_JSON_PATH,
    core_activities_path: Path = ACTIVITIES_JSON_PATH,
) -> list[str]:
    errors: list[str] = []
    pack_dir = quarters_dir / quarter_tag
    if not pack_dir.is_dir():
        return [f"找不到季度資料夾：{pack_dir}"]

    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.exists():
        errors.append("缺少 manifest.json")
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not manifest.get("quarter_tag"):
                errors.append("manifest.json 缺少 quarter_tag")
            default_status = manifest.get("default_status", "draft")
            if default_status not in VALID_STATUSES:
                errors.append(f"manifest.json 的 default_status 無效：{default_status}")
        except Exception as exc:
            errors.append(f"manifest.json JSON 格式錯誤：{exc}")

    core_story_ids = {
        s["id"] for s in json.loads(core_stories_path.read_text(encoding="utf-8"))
    } if core_stories_path.exists() else set()
    core_act_ids = {
        a["id"] for a in json.loads(core_activities_path.read_text(encoding="utf-8"))
    } if core_activities_path.exists() else set()

    pack_story_ids: set[str] = set()
    stories_file = pack_dir / "stories.json"
    if stories_file.exists():
        try:
            stories = json.loads(stories_file.read_text(encoding="utf-8"))
            for idx, st in enumerate(stories):
                sid = st.get("id", "")
                if not sid:
                    errors.append(f"stories.json 第 {idx + 1} 筆缺少 id")
                elif sid in core_story_ids or sid in pack_story_ids:
                    errors.append(f"stories.json 故事 id 重複：{sid}")
                else:
                    pack_story_ids.add(sid)
                if st.get("testament") not in {"OT", "NT"}:
                    errors.append(f"stories.json [{sid}] testament 必須為 OT 或 NT")
                for req in ("title_zh", "title_en", "bible_reference", "summary"):
                    if not str(st.get(req, "")).strip():
                        errors.append(f"stories.json [{sid}] 缺少必填欄位 {req}")
        except Exception as exc:
            errors.append(f"stories.json JSON 格式錯誤：{exc}")

    all_valid_story_ids = core_story_ids | pack_story_ids

    scenes_file = pack_dir / "scenes.json"
    if scenes_file.exists():
        try:
            scenes = json.loads(scenes_file.read_text(encoding="utf-8"))
            seen_scene_ids: set[str] = set()
            for idx, sc in enumerate(scenes):
                scid = sc.get("id", "")
                if not scid or scid in seen_scene_ids:
                    errors.append(f"scenes.json 第 {idx + 1} 筆 id 缺失或重複：{scid}")
                seen_scene_ids.add(scid)
                if sc.get("story_id") not in all_valid_story_ids:
                    errors.append(f"scenes.json [{scid}] 參照了不存在的 story_id：{sc.get('story_id')}")
        except Exception as exc:
            errors.append(f"scenes.json JSON 格式錯誤：{exc}")

    acts_file = pack_dir / "activities.json"
    if acts_file.exists():
        try:
            acts = json.loads(acts_file.read_text(encoding="utf-8"))
            seen_act_ids: set[str] = set()
            for idx, act in enumerate(acts):
                aid = act.get("id", "")
                if not aid:
                    errors.append(f"activities.json 第 {idx + 1} 筆缺少 id")
                elif aid in core_act_ids or aid in seen_act_ids:
                    errors.append(f"activities.json 活動 id 重複：{aid}")
                else:
                    seen_act_ids.add(aid)
                atype = act.get("activity_type", "")
                if atype not in ACTIVITY_TYPE_LABELS_ZH:
                    errors.append(f"activities.json [{aid}] 未知 activity_type：{atype}")
                dur = int(act.get("duration_minutes", 0))
                if not (8 <= dur <= 15):
                    errors.append(f"activities.json [{aid}] duration_minutes 建議介於 8–15 分鐘（目前：{dur}）")
                if not act.get("steps"):
                    errors.append(f"activities.json [{aid}] 缺少 steps")
                if not str(act.get("safety_notes", "")).strip():
                    errors.append(f"activities.json [{aid}] 缺少 safety_notes")
                for sid in act.get("story_ids", []):
                    if sid != "*" and sid not in all_valid_story_ids:
                        errors.append(f"activities.json [{aid}] 參照了不存在的 story_id：{sid}")
                indicators = act.get("engagement_indicators")
                if indicators is not None:
                    invalid_ind = [x for x in indicators if x not in VALID_ENGAGEMENT_INDICATORS]
                    if invalid_ind:
                        errors.append(f"activities.json [{aid}] 含未知互動指標：{invalid_ind}")
                    if len(indicators) < 3:
                        errors.append(f"activities.json [{aid}] engagement_indicators 至少需 3 項")
        except Exception as exc:
            errors.append(f"activities.json JSON 格式錯誤：{exc}")

    return errors


def backup_database(db_path: Path = DEFAULT_DB_PATH, backups_dir: Path = BACKUPS_DIR) -> Path | None:
    if str(db_path) == ":memory:" or not db_path.exists():
        return None
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backups_dir / f"{db_path.stem}_{stamp}{db_path.suffix}"
    shutil.copy2(db_path, dst)
    return dst


def import_pack(
    quarter_tag: str,
    db_path: Path = DEFAULT_DB_PATH,
    quarters_dir: Path = QUARTERS_DIR,
    replace_existing: bool = False,
) -> dict[str, int]:
    errors = validate_pack(quarter_tag, quarters_dir=quarters_dir)
    if errors:
        raise ValueError("驗證未通過：\n- " + "\n- ".join(errors))

    db = Database(db_path=db_path)
    try:
        db.initialize()
        summary = db.seed_quarterly_packs(quarters_dir=quarters_dir, replace_existing=replace_existing)
        return summary.get(quarter_tag, {"stories": 0, "scenes": 0, "activities": 0})
    finally:
        db.close()


def approve_pack(
    quarter_tag: str,
    db_path: Path = DEFAULT_DB_PATH,
    backups_dir: Path = BACKUPS_DIR,
) -> tuple[Path | None, dict[str, int]]:
    backup_path = backup_database(db_path=db_path, backups_dir=backups_dir)
    db = Database(db_path=db_path)
    try:
        db.initialize()
        repo = ActivityRepository(db.conn)
        promoted = repo.approve_quarter_pack(quarter_tag)
        return backup_path, promoted
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="季度教材包擴充與審核發布工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="從範本建立新季度資料夾（預設為草稿狀態）")
    p_init.add_argument("quarter_tag", help="季度代碼，例如 2027_Q2")
    p_init.add_argument("--title", default="", help="季度課程標題")
    p_init.add_argument("--dates", default="", help="日期範圍，例如 2027-04-04 ~ 2027-06-27")

    p_val = sub.add_parser("validate", help="驗證指定季度包的 JSON 格式、ID 唯一性與欄位完整性")
    p_val.add_argument("quarter_tag", help="季度代碼，例如 2027_Q2")

    p_imp = sub.add_parser("import", help="驗證並以草稿狀態匯入 SQLite（不影響正式教案）")
    p_imp.add_argument("quarter_tag", help="季度代碼，例如 2027_Q2")
    p_imp.add_argument("--replace", action="store_true", help="覆寫同 ID 的既有季度草稿")

    p_app = sub.add_parser("approve", help="自動備份資料庫後，將指定季度的草稿批次核准發布")
    p_app.add_argument("quarter_tag", help="季度代碼，例如 2027_Q2")

    args = parser.parse_args(argv)

    if args.command == "init":
        path = init_pack(args.quarter_tag, title=args.title, date_range=args.dates)
        print(f"已建立新季度教材包：{path}")
        return 0

    if args.command == "validate":
        errors = validate_pack(args.quarter_tag)
        if errors:
            print(f"[驗證失敗] {args.quarter_tag} 共有 {len(errors)} 項問題：")
            for err in errors:
                print(f"  - {err}")
            return 1
        print(f"[驗證通過] {args.quarter_tag} 格式與關聯檢查完全正確！")
        return 0

    if args.command == "import":
        counts = import_pack(args.quarter_tag, replace_existing=args.replace)
        print(f"已以草稿狀態匯入 {args.quarter_tag}：{counts}")
        print("請開啟桌面程式「3. 活動管理與編輯」篩選「草稿」進行預覽與審核。")
        return 0

    if args.command == "approve":
        backup_path, promoted = approve_pack(args.quarter_tag)
        if backup_path:
            print(f"已建立發布前備份：{backup_path}")
        print(f"已核准發布 {args.quarter_tag}：{promoted}")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
