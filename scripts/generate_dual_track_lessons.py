#!/usr/bin/env python3
"""Generate digital-first Dual-Track (Kindergarten + Elementary) Lesson Plans for all 50 Bible stories.

Outputs:
- data/dual_track_lessons.json   (structured 50-story dual-track lesson dataset)
- docs/DUAL_TRACK_LESSONS_50.md  (complete Markdown handbook)
- docs/DUAL_TRACK_LESSONS_50.html (offline interactive digital handbook for laptop/tablet/projector)
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DOCS_DIR = ROOT_DIR / "docs"
STORIES_JSON = DATA_DIR / "stories.json"
DUAL_TRACK_JSON = DATA_DIR / "dual_track_lessons.json"
OUT_MD = DOCS_DIR / "DUAL_TRACK_LESSONS_50.md"
OUT_HTML = DOCS_DIR / "DUAL_TRACK_LESSONS_50.html"
WORSHIP_PLAYLIST_URL = (
    "https://youtube.com/playlist?list=PLS_-nbj4pq2brm1ypdrFuGzZEJaeIXkJC&si=Z3zvr1uDKbifTfrN"
)


def _esc(text: str) -> str:
    return html.escape(str(text or ""))


def build_json_from_modules(workspace_dir: Path) -> list[dict]:
    sys.path.insert(0, str(workspace_dir))
    from lessons_nt import NT_LESSONS  # type: ignore
    from lessons_ot import OT_LESSONS  # type: ignore

    merged = {}
    merged.update(OT_LESSONS)
    merged.update(NT_LESSONS)

    stories = json.loads(STORIES_JSON.read_text(encoding="utf-8"))
    records: list[dict] = []

    for idx, st in enumerate(stories, 1):
        sid = st["id"]
        if sid not in merged:
            raise ValueError(f"Missing dual-track lesson for story_id={sid}")
        entry = merged[sid]
        kg = entry["kindergarten"]
        el = entry["elementary"]

        records.append(
            {
                "order": idx,
                "story_id": sid,
                "testament": st["testament"],
                "testament_zh": "舊約" if st["testament"] == "OT" else "新約",
                "category": st["category"],
                "title_zh": st["title_zh"],
                "title_en": st["title_en"],
                "bible_reference": st["bible_reference"],
                "summary": st["summary"],
                "kindergarten": {
                    "group_label": "幼稚園組（3–6 歲）",
                    "core_spirit": "全人發展、生活化、遊戲化",
                    "learning_mode": "做中學、玩中學，透過感官探索與同儕互動建構經驗，認識聖經故事",
                    "core_message": st["core_message"],
                    "memory_verse": st["memory_verse_simple"],
                    "digital_media": kg["digital_media"],
                    "warm_up": kg["warm_up"],
                    "story_beats": kg["story_beats"],
                    "rest_break": kg["rest_break"],
                    "activity_title": kg["activity_title"],
                    "activity_steps": kg["activity_steps"],
                    "prayer": kg["prayer"],
                    "self_control_tip": kg["self_control_tip"],
                    "teaching_notes": st["teaching_notes"],
                },
                "elementary": {
                    "group_label": "國小組（7–12 歲）",
                    "core_spirit": "自發、互動、共好（核心素養）",
                    "learning_mode": "系統性知識學習，結合閱讀理解、數位探究實作與自然／社會科連結，將聖經價值內化於心",
                    "core_value": el["core_value"],
                    "memory_verse": el["memory_verse"],
                    "digital_media": el["digital_media"],
                    "story_arc": el["story_arc"],
                    "reading_questions": el["reading_questions"],
                    "science_link": el["science_link"],
                    "social_link": el["social_link"],
                    "activity_title": el["activity_title"],
                    "activity_steps": el["activity_steps"],
                    "reflection_prompt": el["reflection_prompt"],
                },
            }
        )

    DUAL_TRACK_JSON.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return records


def generate_markdown(records: list[dict]) -> str:
    lines: list[str] = [
        "# 兒童主日學 50 篇雙軌數位教案全集（幼稚園組 × 國小組）",
        "",
        "本教案全集涵蓋舊約 25 篇與新約 25 篇聖經故事（共 100 份分齡教案），全面採取**數位教材為主、零實體耗材**設計，協助教會降低預算支出並可直接透過筆電、平板或投影機帶領課程。",
        "",
        "- **幼稚園組（3–6 歲）**：核心精神為「全人發展、生活化、遊戲化」，透過做中學、玩中學、感官探索與同儕互動認識故事，保留彈性節奏、中間休息調整與自制力培養提醒。",
        "- **國小組（7–12 歲）**：核心精神為「自發、互動、共好（核心素養）」，透過系統性經文脈絡、閱讀理解提問、自然／社會科跨領域數位探究與小組共好行動，將聖經價值內化於心。",
        f"- **🎵 兒童跳舞敬拜歌單（YouTube）**：[點此開啟敬拜歌單]({WORSHIP_PLAYLIST_URL})（可直接投影播放，帶孩子一起跳舞敬拜暖身）",
        "",
        "## 目錄總覽",
        "",
        "| # | 新舊約 | 分類 | 故事名稱 | 聖經出處 |",
        "|---|---|---|---|---|",
    ]

    for r in records:
        lines.append(
            f"| {r['order']:02d} | {r['testament_zh']} | {r['category']} | {r['title_zh']} | {r['bible_reference']} |"
        )
    lines.append("")

    for r in records:
        kg = r["kindergarten"]
        el = r["elementary"]
        lines.extend(
            [
                f"## {r['order']:02d}. 《{r['title_zh']}》（{r['testament_zh']}｜{r['bible_reference']}｜{r['category']}）",
                "",
                f"### 幼稚園組（3–6 歲｜{kg['core_spirit']}）",
                f"- **數位教材準備（零耗材）**：{kg['digital_media']}",
                f"- **一句核心重點**：{kg['core_message']}",
                f"- **幼兒簡短記憶句**：{kg['memory_verse']}",
                f"- **1. 暖身與詩歌**：{kg['warm_up']}（[🎵 兒童跳舞敬拜歌單]({WORSHIP_PLAYLIST_URL})）",
                "- **2. 簡明故事（感官三畫面）**：",
            ]
        )
        for beat in kg["story_beats"]:
            lines.append(f"  - {beat}")
        lines.extend(
            [
                f"- **3. 休息與調整**：{kg['rest_break']}",
                f"- **4. 數位互動活動《{kg['activity_title']}》**：",
            ]
        )
        for i, step in enumerate(kg["activity_steps"], 1):
            lines.append(f"  {i}. {step}")
        lines.extend(
            [
                f"- **一句話禱告**：{kg['prayer']}",
                f"- **自制力與秩序提醒**：{kg['self_control_tip']}",
                f"- **神學與分齡備忘**：{kg['teaching_notes']}",
                "",
                f"### 國小組（7–12 歲｜{el['core_spirit']}）",
                f"- **數位教材準備（零耗材）**：{el['digital_media']}（[🎵 兒童跳舞敬拜歌單]({WORSHIP_PLAYLIST_URL})）",
                f"- **核心信仰價值**：{el['core_value']}",
                f"- **記憶與理解經文**：{el['memory_verse']}",
                f"- **1. 系統性故事脈絡**：{el['story_arc']}",
                "- **2. 閱讀理解與思辨提問**：",
            ]
        )
        for q in el["reading_questions"]:
            lines.append(f"  - {q}")
        lines.extend(
            [
                "- **3. 生活連結小發現（自然 × 社會，老師輕鬆聊）**：",
                f"  - {el['science_link']}",
                f"  - {el['social_link']}",
                f"- **4. 探究與共好活動《{el['activity_title']}》**：",
            ]
        )
        for i, step in enumerate(el["activity_steps"], 1):
            lines.append(f"  {i}. {step}")
        lines.extend(
            [
                f"- **價值內化與靜心默想**：{el['reflection_prompt']}",
                "",
            ]
        )

    return "\n".join(lines)


def generate_html(records: list[dict]) -> str:
    categories = sorted({r["category"] for r in records})
    cat_options = "".join(f'<option value="{_esc(c)}">{_esc(c)}</option>' for c in categories)

    cards_html: list[str] = []
    for r in records:
        kg = r["kindergarten"]
        el = r["elementary"]
        beats_li = "".join(f"<li>{_esc(b)}</li>" for b in kg["story_beats"])
        kg_steps_li = "".join(f"<li>{_esc(s)}</li>" for s in kg["activity_steps"])
        el_q_li = "".join(f"<li>{_esc(q)}</li>" for q in el["reading_questions"])
        el_steps_li = "".join(f"<li>{_esc(s)}</li>" for s in el["activity_steps"])
        search_blob = " ".join(
            [
                r["title_zh"],
                r["title_en"],
                r["bible_reference"],
                r["category"],
                kg["core_message"],
                kg["activity_title"],
                el["core_value"],
                el["science_link"],
                el["social_link"],
                el["activity_title"],
            ]
        ).lower()

        cards_html.append(
            f"""
            <article class="lesson-card" data-testament="{_esc(r['testament'])}" data-category="{_esc(r['category'])}" data-search="{_esc(search_blob)}">
              <header class="card-header">
                <div class="badges">
                  <span class="badge num">#{r['order']:02d}</span>
                  <span class="badge {'ot' if r['testament']=='OT' else 'nt'}">{_esc(r['testament_zh'])}</span>
                  <span class="badge cat">{_esc(r['category'])}</span>
                </div>
                <h2>{_esc(r['title_zh'])} <span class="ref">{_esc(r['bible_reference'])}</span></h2>
              </header>

              <div class="tracks-grid">
                <section class="track track-kg">
                  <div class="track-banner kg-banner">
                    <strong>幼稚園組（3–6 歲）</strong>
                    <span>全人發展・生活化・遊戲化（做中學、玩中學）</span>
                  </div>
                  <div class="media-bar"><b>數位教材（零耗材）：</b>{_esc(kg['digital_media'])}</div>
                  <div class="highlight-box kg-box">
                    <div><b>核心重點：</b>{_esc(kg['core_message'])}</div>
                    <div><b>簡短記憶句：</b>{_esc(kg['memory_verse'])}</div>
                  </div>
                  <div class="stage"><h4>1. 暖身與詩歌</h4><p>{_esc(kg['warm_up'])} <a class="inline-playlist" href="{_esc(WORSHIP_PLAYLIST_URL)}" target="_blank" rel="noopener noreferrer">🎵 跳舞敬拜歌單</a></p></div>
                  <div class="stage"><h4>2. 簡明故事（感官三畫面）</h4><ul>{beats_li}</ul></div>
                  <div class="stage"><h4>3. 休息與調整</h4><p>{_esc(kg['rest_break'])}</p></div>
                  <div class="stage">
                    <h4>4. 數位互動活動《{_esc(kg['activity_title'])}》</h4>
                    <ol>{kg_steps_li}</ol>
                    <p class="prayer"><b>一句話禱告：</b>{_esc(kg['prayer'])}</p>
                  </div>
                  <div class="tip-box">
                    <div><b>自制力與秩序提醒：</b>{_esc(kg['self_control_tip'])}</div>
                    <div class="sub-note"><b>教學備忘：</b>{_esc(kg['teaching_notes'])}</div>
                  </div>
                </section>

                <section class="track track-el">
                  <div class="track-banner el-banner">
                    <strong>國小組（7–12 歲）</strong>
                    <span>自發・互動・共好（核心素養 × 跨領域探究）</span>
                  </div>
                  <div class="media-bar"><b>數位教材（零耗材）：</b>{_esc(el['digital_media'])} <a class="inline-playlist" href="{_esc(WORSHIP_PLAYLIST_URL)}" target="_blank" rel="noopener noreferrer">🎵 跳舞敬拜歌單</a></div>
                  <div class="highlight-box el-box">
                    <div><b>核心信仰價值：</b>{_esc(el['core_value'])}</div>
                    <div><b>記憶與理解經文：</b>{_esc(el['memory_verse'])}</div>
                  </div>
                  <div class="stage">
                    <h4>1. 系統性故事脈絡與閱讀理解</h4>
                    <p class="arc">{_esc(el['story_arc'])}</p>
                    <ul>{el_q_li}</ul>
                  </div>
                  <div class="stage">
                    <h4>2. 生活連結小發現（自然 × 社會，老師輕鬆聊）</h4>
                    <div class="subject-box sci">{_esc(el['science_link'])}</div>
                    <div class="subject-box soc">{_esc(el['social_link'])}</div>
                  </div>
                  <div class="stage">
                    <h4>3. 探究實作與共好活動《{_esc(el['activity_title'])}》</h4>
                    <ol>{el_steps_li}</ol>
                  </div>
                  <div class="reflect-box">
                    <b>4. 價值內化與靜心禱告：</b>{_esc(el['reflection_prompt'])}
                  </div>
                </section>
              </div>
            </article>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>兒童主日學 50 篇雙軌數位教案全集（幼稚園組 × 國小組）</title>
  <style>
    :root {{
      --bg: #f6f8fa;
      --card: #ffffff;
      --ink: #1f2933;
      --muted: #52606d;
      --border: #d9e2ec;
      --kg-accent: #c96a2b;
      --kg-bg: #fff8f1;
      --el-accent: #1d5b79;
      --el-bg: #f0f7fb;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "PingFang TC", "Microsoft JhengHei", "Noto Sans TC", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.6;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      background: #102a43;
      color: #fff;
      padding: 16px 24px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.12);
    }}
    .topbar h1 {{ margin: 0 0 4px 0; font-size: 20px; }}
    .topbar .subtitle {{ margin: 0 0 12px 0; font-size: 13px; color: #bcccdc; }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }}
    .controls input, .controls select, .controls button {{
      padding: 7px 12px;
      border-radius: 6px;
      border: 1px solid #486581;
      font-size: 14px;
      font-family: inherit;
    }}
    .controls input {{ min-width: 240px; flex: 1; max-width: 360px; }}
    .controls button {{
      background: #243b53;
      color: #fff;
      cursor: pointer;
    }}
    .controls button.active {{
      background: #f0b429;
      color: #102a43;
      font-weight: bold;
      border-color: #f0b429;
    }}
    .playlist-btn {{
      display: inline-block;
      padding: 7px 14px;
      border-radius: 6px;
      background: #e12d39;
      color: #fff;
      text-decoration: none;
      font-size: 14px;
      font-weight: bold;
      border: 1px solid #cf1124;
    }}
    .playlist-btn:hover {{ background: #cf1124; }}
    .inline-playlist {{
      display: inline-block;
      margin-left: 6px;
      padding: 2px 8px;
      border-radius: 999px;
      background: #fff0f0;
      color: #c81e1e;
      border: 1px solid #f8b4b4;
      font-size: 12px;
      font-weight: bold;
      text-decoration: none;
    }}
    .inline-playlist:hover {{ background: #fde8e8; }}
    .count-pill {{
      margin-left: auto;
      font-size: 13px;
      background: rgba(255,255,255,0.14);
      padding: 4px 10px;
      border-radius: 999px;
    }}
    main {{
      max-width: 1320px;
      margin: 20px auto 48px;
      padding: 0 16px;
    }}
    .lesson-card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      margin-bottom: 22px;
      overflow: hidden;
      box-shadow: 0 2px 6px rgba(16,42,67,0.05);
    }}
    .card-header {{
      padding: 14px 20px;
      background: #f8fafc;
      border-bottom: 1px solid var(--border);
    }}
    .card-header h2 {{
      margin: 6px 0 0;
      font-size: 20px;
      color: #102a43;
    }}
    .card-header .ref {{
      font-size: 14px;
      font-weight: normal;
      color: var(--muted);
      margin-left: 8px;
    }}
    .badges {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .badge {{
      font-size: 12px;
      padding: 2px 8px;
      border-radius: 999px;
      font-weight: bold;
    }}
    .badge.num {{ background: #e4e7eb; color: #334e68; }}
    .badge.ot {{ background: #e6f4ea; color: #137333; }}
    .badge.nt {{ background: #e8f0fe; color: #1967d2; }}
    .badge.cat {{ background: #fef3c7; color: #92400e; }}
    .tracks-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0;
    }}
    body.mode-kg .tracks-grid, body.mode-el .tracks-grid {{ grid-template-columns: 1fr; }}
    body.mode-kg .track-el {{ display: none; }}
    body.mode-el .track-kg {{ display: none; }}
    .track {{
      padding: 16px 20px;
    }}
    .track-kg {{ border-right: 1px solid var(--border); }}
    body.mode-kg .track-kg {{ border-right: none; }}
    .track-banner {{
      padding: 8px 12px;
      border-radius: 8px;
      margin-bottom: 10px;
      display: flex;
      flex-direction: column;
    }}
    .track-banner span {{ font-size: 12px; opacity: 0.9; }}
    .kg-banner {{ background: var(--kg-accent); color: #fff; }}
    .el-banner {{ background: var(--el-accent); color: #fff; }}
    .media-bar {{
      font-size: 13px;
      background: #f1f5f9;
      padding: 8px 10px;
      border-radius: 6px;
      margin-bottom: 10px;
    }}
    .highlight-box {{
      padding: 10px 12px;
      border-radius: 8px;
      font-size: 14px;
      margin-bottom: 12px;
    }}
    .kg-box {{ background: var(--kg-bg); border-left: 4px solid var(--kg-accent); }}
    .el-box {{ background: var(--el-bg); border-left: 4px solid var(--el-accent); }}
    .stage {{ margin-bottom: 12px; }}
    .stage h4 {{
      margin: 0 0 4px;
      font-size: 14.5px;
      color: #102a43;
    }}
    .stage p, .stage li {{ font-size: 14px; margin: 3px 0; }}
    .stage ul, .stage ol {{ margin: 4px 0 6px 20px; padding: 0; }}
    .arc {{
      background: #f8fafc;
      border: 1px dashed #bcccdc;
      padding: 6px 10px;
      border-radius: 6px;
      font-size: 13.5px !important;
    }}
    .subject-box {{
      font-size: 13.5px;
      padding: 7px 10px;
      border-radius: 6px;
      margin: 5px 0;
    }}
    .subject-box.sci {{ background: #ecfdf5; border-left: 3px solid #059669; }}
    .subject-box.soc {{ background: #eff6ff; border-left: 3px solid #2563eb; }}
    .prayer {{ color: #7c2d12; background: #fffbeb; padding: 6px 10px; border-radius: 6px; margin-top: 6px !important; }}
    .tip-box {{
      background: #fff8eb;
      border: 1px solid #f5d08a;
      border-radius: 8px;
      padding: 9px 12px;
      font-size: 13px;
    }}
    .tip-box .sub-note {{ margin-top: 4px; color: #52606d; }}
    .reflect-box {{
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      border-radius: 8px;
      padding: 9px 12px;
      font-size: 13.5px;
    }}
    @media (max-width: 960px) {{
      .tracks-grid {{ grid-template-columns: 1fr; }}
      .track-kg {{ border-right: none; border-bottom: 1px solid var(--border); }}
    }}
    @media print {{
      .topbar {{ display: none; }}
      body {{ background: #fff; }}
      .lesson-card {{ break-inside: avoid; box-shadow: none; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <h1>兒童主日學 50 篇雙軌數位教案全集（幼稚園組 × 國小組）</h1>
    <p class="subtitle">數位教材優先・零實體耗材設計｜可直接投影、平板閱讀或單篇列印</p>
    <div class="controls">
      <input id="searchInput" type="search" placeholder="搜尋故事、經文、自然或社會關鍵字..." />
      <select id="testamentFilter">
        <option value="ALL">全部聖經（50 篇）</option>
        <option value="OT">舊約（25 篇）</option>
        <option value="NT">新約（25 篇）</option>
      </select>
      <select id="categoryFilter">
        <option value="ALL">全部分類</option>
        {cat_options}
      </select>
      <button type="button" class="mode-btn active" data-mode="both">雙組對照</button>
      <button type="button" class="mode-btn" data-mode="kg">只看幼稚園組</button>
      <button type="button" class="mode-btn" data-mode="el">只看國小組</button>
      <a class="playlist-btn" href="{_esc(WORSHIP_PLAYLIST_URL)}" target="_blank" rel="noopener noreferrer">🎵 兒童跳舞敬拜歌單</a>
      <span class="count-pill" id="countPill">顯示 50 / 50 篇</span>
    </div>
  </header>

  <main id="lessonList">
    {''.join(cards_html)}
  </main>

  <script>
    const searchInput = document.getElementById('searchInput');
    const testamentFilter = document.getElementById('testamentFilter');
    const categoryFilter = document.getElementById('categoryFilter');
    const countPill = document.getElementById('countPill');
    const cards = Array.from(document.querySelectorAll('.lesson-card'));
    const modeBtns = Array.from(document.querySelectorAll('.mode-btn'));

    function applyFilters() {{
      const q = searchInput.value.trim().toLowerCase();
      const t = testamentFilter.value;
      const c = categoryFilter.value;
      let visible = 0;
      for (const card of cards) {{
        const matchT = (t === 'ALL') || (card.dataset.testament === t);
        const matchC = (c === 'ALL') || (card.dataset.category === c);
        const matchQ = !q || card.dataset.search.includes(q);
        const show = matchT && matchC && matchQ;
        card.style.display = show ? '' : 'none';
        if (show) visible++;
      }}
      countPill.textContent = `顯示 ${{visible}} / ${{cards.length}} 篇`;
    }}

    searchInput.addEventListener('input', applyFilters);
    testamentFilter.addEventListener('change', applyFilters);
    categoryFilter.addEventListener('change', applyFilters);

    modeBtns.forEach(btn => {{
      btn.addEventListener('click', () => {{
        modeBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        document.body.classList.remove('mode-kg', 'mode-el');
        if (btn.dataset.mode === 'kg') document.body.classList.add('mode-kg');
        if (btn.dataset.mode === 'el') document.body.classList.add('mode-el');
      }});
    }});
  </script>
</body>
</html>
"""


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--from-workspace":
        workspace_dir = Path(sys.argv[2])
        records = build_json_from_modules(workspace_dir)
    else:
        records = json.loads(DUAL_TRACK_JSON.read_text(encoding="utf-8"))

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(generate_markdown(records), encoding="utf-8")
    OUT_HTML.write_text(generate_html(records), encoding="utf-8")
    print(f"Generated {len(records)} dual-track lessons ->")
    print(f"  JSON: {DUAL_TRACK_JSON} ({DUAL_TRACK_JSON.stat().st_size:,} bytes)")
    print(f"  MD:   {OUT_MD} ({OUT_MD.stat().st_size:,} bytes)")
    print(f"  HTML: {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
