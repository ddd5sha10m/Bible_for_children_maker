"""V2.0 Phase 3: Export Center using PySide6 native HTML/CSS -> PDF rendering (simplified & flexible)."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Optional

from app.core.lesson_builder import LessonPlan
from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH
from app.database.models import Story, StoryScene

_BASE_CSS = """
body {
    font-family: "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", sans-serif;
    color: #262523;
    font-size: 11pt;
    line-height: 1.55;
    margin: 0;
}
h1 { font-size: 18pt; color: #1C3A4B; margin: 0 0 6px 0; }
h2 { font-size: 13pt; color: #245770; border-bottom: 1.5px solid #D8E4EC; padding-bottom: 4px; margin-top: 15px; }
h3 { font-size: 11.5pt; color: #1C3A4B; margin: 10px 0 4px 0; }
.meta { color: #666; font-size: 10pt; margin-bottom: 10px; }
.box { background: #F5F9FC; border: 1px solid #C8DDE9; border-radius: 6px; padding: 10px 14px; margin: 8px 0; }
.warn { background: #FFF8EB; border: 1px solid #F0D29C; border-radius: 6px; padding: 8px 12px; margin: 8px 0; }
table { width: 100%; border-collapse: collapse; margin: 8px 0; }
th, td { border: 1px solid #D8D1C7; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #EEF5F9; color: #1C3A4B; }
ul, ol { margin: 4px 0 8px 18px; }
.slide { page-break-after: always; padding: 24px; text-align: center; }
.slide:last-child { page-break-after: auto; }
.slide-title { font-size: 26pt; color: #1C3A4B; font-weight: bold; margin: 14px 0; }
.slide-body { font-size: 17pt; color: #262523; margin: 12px auto; max-width: 90%; line-height: 1.6; }
"""


def _esc(text: str) -> str:
    return html.escape(text or "")


class ExportManager:
    """Renders simplified, flexible Traditional Chinese teaching documents and exports them to PDF via PySide6."""

    def render_teacher_plan_html(
        self,
        lesson: LessonPlan,
        story: Story,
        scenes: list[StoryScene],
    ) -> str:
        stage_rows = "".join(
            f"<tr><td style='width:22%;'><b>{_esc(st.name)}</b></td><td>{_esc(st.content)}</td></tr>"
            for st in lesson.stages
        )
        dt = lesson.dual_track_data
        track = getattr(lesson, "curriculum_track", "kindergarten")
        playlist_url = (dt or {}).get("worship_playlist_url", "")
        playlist_html = (
            f"<div><b>兒童跳舞敬拜歌單（YouTube）：</b><a href='{_esc(playlist_url)}'>{_esc(playlist_url)}</a></div>"
            if playlist_url
            else ""
        )

        # Elementary Track (國小組：自發、互動、共好 + 生活化自然/社會連結)
        if track == "elementary" and dt and "elementary" in dt:
            el = dt["elementary"]
            q_html = "".join(f"<li>{_esc(q)}</li>" for q in el.get("reading_questions", []))
            steps_html = "".join(f"<li>{_esc(s)}</li>" for s in el.get("activity_steps", []))
            return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>
  <h1>{_esc(lesson.title_zh)}</h1>
  <div class="meta">
    聖經出處：{_esc(story.bible_reference)} ｜ 對象：{_esc(lesson.target_age)} ｜
    核心精神：自發、互動、共好（生活化數位教案）
  </div>

  <div class="box">
    <b>核心信仰價值：</b>{_esc(lesson.core_message)}<br/>
    <b>記憶與理解經文：</b>{_esc(lesson.memory_verse)}<br/>
    <b>數位教材（零耗材）：</b>{_esc(el.get("digital_media", ""))}
    {playlist_html}
  </div>

  <h2>一、系統性故事脈絡與閱讀理解</h2>
  <p><b>故事脈絡：</b>{_esc(el.get("story_arc", ""))}</p>
  <ul>{q_html}</ul>

  <h2>二、生活連結小發現（自然 × 社會，老師輕鬆聊）</h2>
  <div class="box">{_esc(el.get("science_link", ""))}</div>
  <div class="box">{_esc(el.get("social_link", ""))}</div>

  <h2>三、彈性課程流程</h2>
  <table>
    <tr><th>階段</th><th>帶領內容（可依現場節奏彈性調整）</th></tr>
    {stage_rows}
  </table>

  <h2>四、數位探究共好活動：{_esc(el.get("activity_title", ""))}</h2>
  <ol>{steps_html}</ol>
  <div class="warn">
    <b>價值內化與靜心禱告：</b>{_esc(el.get("reflection_prompt", ""))}
  </div>
</body>
</html>"""

        # Mixed Track (幼小混齡：幼稚園感官＋國小生活化自然社會)
        if track == "mixed" and dt and "kindergarten" in dt and "elementary" in dt:
            kg = dt["kindergarten"]
            el = dt["elementary"]
            beats_html = "".join(f"<li>{_esc(b)}</li>" for b in kg.get("story_beats", []))
            q_html = "".join(f"<li>{_esc(q)}</li>" for q in el.get("reading_questions", []))
            return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>
  <h1>{_esc(lesson.title_zh)}</h1>
  <div class="meta">
    聖經出處：{_esc(story.bible_reference)} ｜ 對象：{_esc(lesson.target_age)} ｜
    節奏：彈性時間（大帶小雙軌共好）
  </div>

  <div class="box">
    <b>核心重點：</b>{_esc(lesson.core_message)}<br/>
    <b>記憶句與經文：</b>{_esc(lesson.memory_verse)}<br/>
    <b>數位教材（零耗材）：</b>{_esc(kg.get("digital_media", ""))}
    {playlist_html}
  </div>

  <div class="warn">
    <b>自制力與混齡帶領提醒：</b><br/>
    {_esc(lesson.teacher_notes)}
  </div>

  <h2>一、幼稚園組感官三畫面故事</h2>
  <ul>{beats_html}</ul>

  <h2>二、國小組生活連結小發現（自然 × 社會，老師輕鬆聊）</h2>
  <div class="box">{_esc(el.get("science_link", ""))}</div>
  <div class="box">{_esc(el.get("social_link", ""))}</div>
  <ul>{q_html}</ul>

  <h2>三、彈性課程流程</h2>
  <table>
    <tr><th>階段</th><th>帶領內容（可依現場節奏彈性增減）</th></tr>
    {stage_rows}
  </table>
</body>
</html>"""

        # Kindergarten Track (default preschool layout)
        scene_items = "".join(
            f"<li><b>{_esc(sc.title_zh)}</b>（重點：{_esc('、'.join(sc.teaching_points[:2]))}）</li>"
            for sc in scenes[:4]
        )

        act_blocks = []
        for label, act in [
            ("暖身詩歌活動", lesson.worship_activity),
            ("主要教學活動", lesson.primary_activity),
            ("備用輔助活動", lesson.backup_activity),
        ]:
            if not act:
                continue
            type_zh = ACTIVITY_TYPE_LABELS_ZH.get(act.activity_type, act.activity_type)
            mat_str = "、".join(f"{m.name}({m.quantity})" for m in act.materials) if act.materials else "免額外材料"
            steps_html = "".join(f"<li>{_esc(step)}</li>" for step in act.steps)
            act_blocks.append(
                f"<h3>{label}：{_esc(act.title_zh)}（{type_zh}｜約 {act.duration_minutes} 分鐘）</h3>"
                f"<div><b>所需材料：</b>{_esc(mat_str)}</div>"
                f"<ol>{steps_html}</ol>"
                f"<div class='warn'><b>幼兒安全與秩序提醒：</b>{_esc(act.safety_notes)}</div>"
            )

        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>
  <h1>{_esc(lesson.title_zh)}</h1>
  <div class="meta">
    聖經出處：{_esc(story.bible_reference)} ｜ 對象：{_esc(lesson.target_age)} ｜
    節奏：彈性時間（依孩子專注度與休息需求自由調整）
  </div>

  <div class="box">
    <b>一句核心重點：</b>{_esc(lesson.core_message)}<br/>
    <b>幼兒簡短記憶句：</b>{_esc(lesson.memory_verse)}
    {playlist_html}
  </div>

  <div class="warn">
    <b>幼兒自制力與秩序培養提醒：</b><br/>
    {_esc(lesson.teacher_notes or story.teaching_notes)}
  </div>

  <h2>一、故事重點速覽（精簡好懂版）</h2>
  <ol>{scene_items}</ol>
  <table>
    <tr><th style="width:22%;">3–4 歲簡化引導</th><td>{_esc(story.age_3_4_guide)}</td></tr>
    <tr><th>5–6 歲簡化引導</th><td>{_esc(story.age_5_6_guide)}</td></tr>
  </table>

  <h2>二、彈性課程流程（含中間休息調整）</h2>
  <table>
    <tr><th>階段</th><th>帶領內容（可依現場節奏彈性增減）</th></tr>
    {stage_rows}
  </table>

  <h2>三、教學活動玩法與材料</h2>
  {''.join(act_blocks)}
</body>
</html>"""

    def render_materials_html(self, lesson: LessonPlan) -> str:
        rows = []
        for idx, mat in enumerate(lesson.materials, 1):
            prep_tag = "需要提前準備" if mat.advance_prep else "現場取用即可"
            rows.append(
                f"<tr><td>[ ]</td><td>{idx}</td><td><b>{_esc(mat.name)}</b></td>"
                f"<td>{_esc(mat.quantity)}</td><td>{prep_tag}</td></tr>"
            )
        if not rows:
            rows.append("<tr><td colspan='5'>本堂課所選活動無需額外購買材料！</td></tr>")

        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>
  <h1>材料準備清單 — {_esc(lesson.title_zh)}</h1>
  <table>
    <tr><th style="width:8%;">核對</th><th style="width:8%;">#</th><th>道具／材料名稱</th><th style="width:18%;">數量</th><th style="width:24%;">準備方式</th></tr>
    {''.join(rows)}
  </table>
</body>
</html>"""

    def render_parent_guide_html(self, lesson: LessonPlan, story: Story) -> str:
        pg = lesson.parent_guide
        if not pg:
            return f"<html><body><h1>{_esc(story.title_zh)} 親子延伸卡</h1><p>{_esc(story.summary)}</p></body></html>"

        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>
  <div class="box" style="padding: 18px 22px;">
    <h1>親子延伸卡：{_esc(pg.story_title_zh)}</h1>
    <p><b>{_esc(pg.core_message)}</b></p>
    <p>{_esc(pg.memory_verse)}</p>
  </div>
</body>
</html>"""

    def render_slides_html(
        self,
        lesson: LessonPlan,
        story: Story,
        local_image_paths: Optional[dict[str, Path]] = None,
    ) -> str:
        """Simplified preschool slides: large clear font, 1 visual/message per slide."""
        local_image_paths = local_image_paths or {}
        slides: list[str] = []

        # Slide 1: Simple Cover
        slides.append(
            f"<div class='slide'>"
            f"<div class='slide-title'>{_esc(story.title_zh)}</div>"
            f"<div class='slide-body'>{_esc(story.bible_reference)}</div>"
            f"</div>"
        )

        # Slides 2..N: Story Picture Slides
        for idx, img in enumerate(lesson.assets, 1):
            local_path = local_image_paths.get(img.id)
            img_tag = (
                f"<img src='file:///{local_path.as_posix().lstrip('/')}' style='max-height:390px; max-width:92%;' />"
                if local_path and local_path.exists()
                else f"<p style='color:#666;'>[圖片：{_esc(img.title)}]</p>"
            )
            credit = f"{img.creator} / {img.license_code}"
            slides.append(
                f"<div class='slide'>"
                f"{img_tag}"
                f"<div class='meta' style='margin-top:8px;'>{_esc(img.title)} ｜ {_esc(credit)}</div>"
                f"</div>"
            )

        # Simple 1-Sentence Takeaway Slide
        slides.append(
            f"<div class='slide'>"
            f"<div class='slide-title'>今天記住一句話</div>"
            f"<div class='slide-body'><b>{_esc(lesson.core_message)}</b><br/><br/>{_esc(lesson.memory_verse)}</div>"
            f"</div>"
        )

        # Elementary / Mixed Life Discovery & Inquiry Slides
        dt = lesson.dual_track_data
        track = getattr(lesson, "curriculum_track", "kindergarten")
        if track in ("elementary", "mixed") and dt and "elementary" in dt:
            el = dt["elementary"]
            slides.append(
                f"<div class='slide' style='text-align:left;'>"
                f"<div class='slide-title' style='text-align:center;'>生活小發現（自然 × 社會）</div>"
                f"<div class='box' style='font-size:15pt;'>{_esc(el.get('science_link', ''))}</div>"
                f"<div class='box' style='font-size:15pt;'>{_esc(el.get('social_link', ''))}</div>"
                f"</div>"
            )
            el_steps = "".join(f"<li>{_esc(s)}</li>" for s in el.get("activity_steps", []))
            slides.append(
                f"<div class='slide' style='text-align:left;'>"
                f"<div class='slide-title' style='text-align:center;'>動動腦一起做：{_esc(el.get('activity_title', ''))}</div>"
                f"<ol style='font-size:15pt;'>{el_steps}</ol>"
                f"<div class='warn' style='font-size:14pt;'>靜心想想：{_esc(el.get('reflection_prompt', ''))}</div>"
                f"</div>"
            )
        elif lesson.primary_activity:
            act = lesson.primary_activity
            short_steps = "".join(f"<li>{_esc(s)}</li>" for s in act.steps[:2])
            slides.append(
                f"<div class='slide' style='text-align:left;'>"
                f"<div class='slide-title' style='text-align:center;'>一起玩：{_esc(act.title_zh)}</div>"
                f"<ol style='font-size:16pt;'>{short_steps}</ol>"
                f"<div class='warn' style='font-size:13pt;'>小約定：排隊輪流、聽老師口令停下來，玩完一起深呼吸！</div>"
                f"</div>"
            )

        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>{''.join(slides)}</body>
</html>"""

    def export_html_to_pdf(
        self,
        html_content: str,
        output_path: Path,
        landscape: bool = False,
    ) -> Path:
        """Export Traditional Chinese HTML directly to PDF using PySide6 native QTextDocument + QPrinter."""
        from PySide6.QtGui import QPageLayout, QPageSize, QTextDocument
        from PySide6.QtPrintSupport import QPrinter

        output_path.parent.mkdir(parents=True, exist_ok=True)
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(str(output_path))
        orientation = (
            QPageLayout.Orientation.Landscape if landscape else QPageLayout.Orientation.Portrait
        )
        printer.setPageOrientation(orientation)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))

        doc = QTextDocument()
        doc.setHtml(html_content)
        doc.print_(printer)
        return output_path
