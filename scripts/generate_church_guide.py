"""Generate Church Printable & Lamination Reference Guide (Markdown with Mermaid + Print-Ready HTML)."""

from __future__ import annotations

import html
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH

CORE_THEMES = [
    ("T_BRAVE", "勇敢與信心", ("勇敢", "信心", "不懼怕", "倚靠神", "得勝")),
    ("T_GRACE", "恩典與饒恕", ("恩典", "饒恕", "拯救", "救恩", "無條件的愛", "接納", "悔改")),
    ("T_OBEY", "順服與忠心", ("順服", "忠心", "守規矩", "敬畏神", "聆聽神")),
    ("T_PATIENCE", "忍耐與平安", ("忍耐", "平安", "等候神", "保護", "安慰")),
    ("T_THANKS", "創造與感恩", ("創造", "感恩", "讚美", "分享", "天父的供應", "喜樂")),
    ("T_LOVE", "愛人如己與謙卑", ("愛人如己", "憐憫", "謙卑", "愛心", "同心", "友愛", "禱告", "智慧")),
]


def _esc(text: str) -> str:
    return html.escape(text or "")


def _classify_themes(tags: list[str]) -> list[tuple[str, str]]:
    matched: list[tuple[str, str]] = []
    corpus = " ".join(tags)
    for tid, tlabel, keywords in CORE_THEMES:
        if any(k in corpus for k in keywords):
            matched.append((tid, tlabel))
    if not matched:
        matched.append(("T_GRACE", "恩典與饒恕"))
    return matched


def main() -> int:
    stories = json.loads((ROOT / "data" / "stories.json").read_text(encoding="utf-8"))
    scenes = json.loads((ROOT / "data" / "scenes.json").read_text(encoding="utf-8"))
    activities = json.loads((ROOT / "data" / "activities.json").read_text(encoding="utf-8"))

    story_by_id = {s["id"]: s for s in stories}
    scenes_by_story: dict[str, list[dict]] = defaultdict(list)
    for sc in scenes:
        scenes_by_story[sc["story_id"]].append(sc)

    # Map themes -> stories & themes -> activities
    theme_stories: dict[str, list[dict]] = defaultdict(list)
    story_themes_map: dict[str, list[str]] = {}
    for s in stories:
        all_pts = [s["category"]]
        for sc in scenes_by_story[s["id"]]:
            all_pts.extend(sc.get("teaching_points", []))
        t_list = _classify_themes(all_pts)
        story_themes_map[s["id"]] = [lbl for _, lbl in t_list]
        for tid, _ in t_list[:2]:
            theme_stories[tid].append(s)

    theme_activities: dict[str, list[dict]] = defaultdict(list)
    for a in activities:
        t_list = _classify_themes(a.get("themes", []))
        for tid, _ in t_list[:2]:
            theme_activities[tid].append(a)

    # === 1. Build Mermaid Overview Diagram (Themes <-> Stories <-> Activity Categories) ===
    mermaid_lines = [
        "```mermaid",
        "flowchart LR",
        '  ROOT["幼兒主日學 50 故事 × 52 活動總覽"]',
    ]
    for tid, tlabel, _ in CORE_THEMES:
        st_list = theme_stories[tid]
        act_list = theme_activities[tid]
        st_preview = "、".join(s["title_zh"] for s in st_list[:5]) + (f" 等{len(st_list)}則" if len(st_list) > 5 else "")
        act_preview = "、".join(a["title_zh"].split("：")[0] for a in act_list[:4]) + (f" 等{len(act_list)}項" if len(act_list) > 4 else "")
        mermaid_lines.append(f'  {tid}["主題：{tlabel}"]')
        mermaid_lines.append(f'  {tid}_S["代表故事：{st_preview}"]')
        mermaid_lines.append(f'  {tid}_A["對應活動：{act_preview}"]')
        mermaid_lines.append(f"  ROOT --> {tid}")
        mermaid_lines.append(f"  {tid} --> {tid}_S")
        mermaid_lines.append(f"  {tid} --> {tid}_A")
    mermaid_lines.append("```")
    mermaid_block = "\n".join(mermaid_lines)

    # === 2. Build Markdown Guide (docs/CHURCH_LAMINATION_GUIDE.md) ===
    md: list[str] = [
        "# 幼兒主日學（3–6 歲）聖經故事 × 主題 × 活動總手冊（教會列印護貝版）",
        "",
        "> 本手冊收錄 **50 個精選聖經故事（舊約 25＋新約 25）** 與 **52 個短時長（8–15 分鐘）適齡活動（含職能感統與室內團康）**，適合教會列印護貝後放在教室隨時翻閱搭配。",
        "",
        "## 一、主題 × 聖經故事 × 活動總關聯圖（Mermaid）",
        "",
        mermaid_block,
        "",
        "## 二、50 個聖經故事 × 主題 × 推薦活動快速查表",
        "",
        "| # | 約別 | 聖經故事 | 經文 | 核心主題 | 一句核心重點 | 專屬／推薦活動 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for idx, s in enumerate(stories, 1):
        sid = s["id"]
        direct_acts = [a["title_zh"] for a in activities if sid in a.get("story_ids", [])]
        if not direct_acts:
            # Fallback to theme match
            s_tids = [tid for tid, lbl, _ in CORE_THEMES if lbl in story_themes_map[sid]]
            direct_acts = [a["title_zh"] for a in theme_activities[s_tids[0]][:2]] if s_tids else []
        acts_str = "；".join(direct_acts[:3])
        themes_str = "、".join(story_themes_map[sid][:2])
        md.append(
            f"| {idx:02d} | {s['testament']} | **{s['title_zh']}** | {s['bible_reference']} | "
            f"{themes_str} | {s.get('core_message', '')} | {acts_str} |"
        )

    md.extend(["", "## 三、全部 52 個幼兒主日學活動完整詳述（可直接裁切護貝）", ""])

    acts_by_type: dict[str, list[dict]] = defaultdict(list)
    for a in activities:
        acts_by_type[a["activity_type"]].append(a)

    for type_key, type_zh in ACTIVITY_TYPE_LABELS_ZH.items():
        group = acts_by_type.get(type_key, [])
        if not group:
            continue
        md.append(f"### 【{type_zh}】（共 {len(group)} 項）")
        md.append("")
        for a in group:
            s_names = (
                "適用所有相關主題故事"
                if "*" in a.get("story_ids", [])
                else "、".join(story_by_id[sid]["title_zh"] for sid in a.get("story_ids", []) if sid in story_by_id)
            )
            mats = (
                "、".join(f"{m['name']}（{m.get('quantity', '適量')}）" for m in a.get("materials", []))
                if a.get("materials")
                else "免額外材料"
            )
            md.append(f"#### {a['title_zh']}")
            md.append(
                f"- **基本資訊**：約 {a['duration_minutes']} 分鐘｜準備 {a['prep_minutes']} 分鐘（{a['prep_difficulty']}）"
                f"｜{a['energy_level']}｜主題：`{'、'.join(a.get('themes', []))}`"
            )
            md.append(f"- **推薦搭配故事**：{s_names}")
            md.append(f"- **所需材料**：{mats}")
            md.append("- **帶領步驟**：")
            for step_i, step in enumerate(a.get("steps", []), 1):
                md.append(f"  {step_i}. {step}")
            md.append(f"- **幼兒自制力與安全提醒**：{a.get('safety_notes', '')}")
            md.append(f"- **單獨參與替代方式**：{a.get('solo_child_alternative', '')}")
            md.append("")

    md_path = ROOT / "docs" / "CHURCH_LAMINATION_GUIDE.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    # === 3. Build Print-Ready Lamination HTML (docs/CHURCH_LAMINATION_GUIDE.html) ===
    story_rows_html = []
    for idx, s in enumerate(stories, 1):
        sid = s["id"]
        direct_acts = [a["title_zh"] for a in activities if sid in a.get("story_ids", [])]
        if not direct_acts:
            s_tids = [tid for tid, lbl, _ in CORE_THEMES if lbl in story_themes_map[sid]]
            direct_acts = [a["title_zh"] for a in theme_activities[s_tids[0]][:2]] if s_tids else []
        story_rows_html.append(
            f"<tr><td>{idx:02d}</td><td><b>{_esc(s['title_zh'])}</b><br/><span class='sub'>{_esc(s['bible_reference'])}</span></td>"
            f"<td>{_esc('、'.join(story_themes_map[sid][:2]))}</td>"
            f"<td>{_esc(s.get('core_message', ''))}</td>"
            f"<td>{_esc('；'.join(direct_acts[:3]))}</td></tr>"
        )

    act_cards_html = []
    for type_key, type_zh in ACTIVITY_TYPE_LABELS_ZH.items():
        group = acts_by_type.get(type_key, [])
        if not group:
            continue
        act_cards_html.append(f"<h2 class='cat-title'>【{_esc(type_zh)}】（共 {len(group)} 項）</h2>")
        for a in group:
            s_names = (
                "適用相關主題故事"
                if "*" in a.get("story_ids", [])
                else "、".join(story_by_id[sid]["title_zh"] for sid in a.get("story_ids", []) if sid in story_by_id)
            )
            mats = (
                "、".join(f"{m['name']}({m.get('quantity', '適量')})" for m in a.get("materials", []))
                if a.get("materials")
                else "免額外材料"
            )
            steps_li = "".join(f"<li>{_esc(st)}</li>" for st in a.get("steps", []))
            act_cards_html.append(
                f"<div class='card'>"
                f"<div class='card-head'><b>{_esc(a['title_zh'])}</b>"
                f"<span class='tag'>{_esc(type_zh)}｜約 {a['duration_minutes']} 分｜{_esc(a['energy_level'])}</span></div>"
                f"<div class='meta'>主題：{_esc('、'.join(a.get('themes', [])))} ｜ 搭配故事：{_esc(s_names)}</div>"
                f"<div><b>材料：</b>{_esc(mats)}</div>"
                f"<ol>{steps_li}</ol>"
                f"<div class='safe'><b>安全與自制力提醒：</b>{_esc(a.get('safety_notes', ''))}</div>"
                f"</div>"
            )

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>幼兒主日學 50 故事 × 52 活動護貝總手冊</title>
<style>
  @page {{ size: A4; margin: 12mm; }}
  body {{ font-family: "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", sans-serif; color: #222; font-size: 10.5pt; line-height: 1.5; }}
  h1 {{ color: #1C3A4B; font-size: 18pt; border-bottom: 2px solid #2E6B8A; padding-bottom: 6px; }}
  h2 {{ color: #245770; font-size: 13.5pt; margin-top: 16px; }}
  .cat-title {{ page-break-before: always; border-left: 5px solid #2E6B8A; padding-left: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 9.5pt; }}
  th, td {{ border: 1px solid #CFC8BE; padding: 5px 7px; vertical-align: top; }}
  th {{ background: #EBF4F8; color: #1C3A4B; }}
  .sub {{ color: #666; font-size: 8.5pt; }}
  .card {{ border: 1.5px solid #BBD3E0; border-radius: 8px; padding: 10px 14px; margin: 10px 0; break-inside: avoid; page-break-inside: avoid; background: #FCFDFE; }}
  .card-head {{ display: flex; justify-content: space-between; align-items: center; font-size: 11.5pt; color: #1C3A4B; margin-bottom: 4px; }}
  .tag {{ background: #EBF4F8; color: #245770; padding: 2px 8px; border-radius: 10px; font-size: 9pt; }}
  .meta {{ color: #555; font-size: 9.5pt; margin-bottom: 4px; }}
  .safe {{ background: #FFF7E8; border-left: 3px solid #D97706; padding: 4px 8px; margin-top: 4px; font-size: 9.5pt; }}
  ol {{ margin: 4px 0 4px 20px; }}
</style>
</head>
<body>
  <h1>幼兒主日學（3–6 歲）50 聖經故事 × 52 活動護貝總手冊</h1>
  <p>列印建議：使用瀏覽器按 <b>Ctrl+P</b>（Mac 按 <b>Cmd+P</b>）選擇「另存為 PDF」或直接 A4 列印護貝；每張活動卡片皆設有防跨頁切斷，方便直接裁切保存。</p>
  <h2>一、50 個聖經故事 × 核心主題 × 推薦活動總表</h2>
  <table>
    <tr><th style="width:5%;">#</th><th style="width:18%;">故事與經文</th><th style="width:14%;">核心主題</th><th style="width:33%;">一句核心重點</th><th style="width:30%;">推薦活動</th></tr>
    {''.join(story_rows_html)}
  </table>
  {''.join(act_cards_html)}
</body>
</html>
"""
    html_path = ROOT / "docs" / "CHURCH_LAMINATION_GUIDE.html"
    html_path.write_text(html_doc, encoding="utf-8")
    print(f"Generated {md_path} and {html_path} successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
