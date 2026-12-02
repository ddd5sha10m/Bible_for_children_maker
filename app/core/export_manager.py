"""V2.0 Phase 3: Export Center using PySide6 native HTML/CSS -> PDF rendering (zero font-garble risk)."""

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
    color: #2C2A29;
    font-size: 11pt;
    line-height: 1.55;
    margin: 0;
}
h1 { font-size: 18pt; color: #1F3B4D; margin: 0 0 6px 0; }
h2 { font-size: 13pt; color: #2C5770; border-bottom: 1.5px solid #D8E4EC; padding-bottom: 4px; margin-top: 16px; }
h3 { font-size: 11.5pt; color: #1F3B4D; margin: 10px 0 4px 0; }
.meta { color: #666; font-size: 10pt; margin-bottom: 10px; }
.box { background: #F5F9FC; border: 1px solid #C8DDE9; border-radius: 6px; padding: 10px 14px; margin: 8px 0; }
.warn { background: #FFF8EB; border: 1px solid #F0D29C; border-radius: 6px; padding: 8px 12px; margin: 8px 0; }
table { width: 100%; border-collapse: collapse; margin: 8px 0; }
th, td { border: 1px solid #D8D1C7; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #EEF5F9; color: #1F3B4D; }
ul, ol { margin: 4px 0 8px 18px; }
.slide { page-break-after: always; padding: 24px; text-align: center; }
.slide:last-child { page-break-after: auto; }
.slide-title { font-size: 24pt; color: #1F3B4D; font-weight: bold; margin: 14px 0; }
.slide-body { font-size: 15pt; color: #2C2A29; margin: 10px auto; max-width: 90%; }
"""


def _esc(text: str) -> str:
    return html.escape(text or "")


class ExportManager:
    """Renders 4 print-ready Traditional Chinese documents and exports them to PDF via PySide6."""

    def render_teacher_plan_html(
        self,
        lesson: LessonPlan,
        story: Story,
        scenes: list[StoryScene],
    ) -> str:
        stage_rows = "".join(
            f"<tr><td><b>{_esc(st.name)}</b></td><td>{st.minutes} 分鐘</td><td>{_esc(st.content)}</td></tr>"
            for st in lesson.stages
        )
        scene_items = "".join(
            f"<li><b>{_esc(sc.title_zh)}</b>（{_esc(sc.bible_reference)}）— "
            f"重點：{_esc('、'.join(sc.teaching_points))}；金句：{_esc(sc.key_verse)}</li>"
            for sc in scenes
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
            steps_html = "".join(f"<li>{_esc(step)}</li>" for step in act.steps)
            act_blocks.append(
                f"<h3>{label}：{_esc(act.title_zh)}（{type_zh}｜{act.duration_minutes} 分鐘｜準備 {act.prep_minutes} 分鐘）</h3>"
                f"<ol>{steps_html}</ol>"
                f"<div class='warn'><b>幼兒安全提醒：</b>{_esc(act.safety_notes)}<br/>"
                f"<b>無家長陪同替代方案：</b>{_esc(act.solo_child_alternative)}</div>"
            )

        return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head><meta charset="utf-8"><style>{_BASE_CSS}</style></head>
<body>
  <h1>{_esc(lesson.title_zh)}</h1>
  <div class="meta">
    聖經出處：{_esc(story.bible_reference)} ｜ 對象：{_esc(lesson.target_age)} ｜
    總時長：{lesson.total_minutes} 分鐘 ｜ 教師：{lesson.teacher_count} 人 ｜ 備課預估：{lesson.prep_minutes} 分鐘
  </div>

  <div class="box">
    <b>核心信息：</b>{_esc(lesson.core_message)}<br/>
    <b>幼兒記憶句：</b>{_esc(lesson.memory_verse)}
  </div>

  <h2>一、聖經故事摘要與年齡分層引導</h2>
  <p>{_esc(story.summary)}</p>
  <table>
    <tr><th style="width:22%;">3–4 歲幼兒引導</th><td>{_esc(story.age_3_4_guide)}</td></tr>
    <tr><th>5–6 歲大班引導</th><td>{_esc(story.age_5_6_guide)}</td></tr>
    <tr><th>教學與神學注意事項</th><td>{_esc(lesson.teacher_notes or story.teaching_notes)}</td></tr>
  </table>

  <h2>二、{lesson.total_minutes} 分鐘課程流程表</h2>
  <table>
    <tr><th style="width:20%;">課程階段</th><th style="width:15%;">時間</th><th>內容與帶領重點</th></tr>
    {stage_rows}
  </table>

  <h2>三、故事情節與講述提示</h2>
  <ol>{scene_items}</ol>

  <h2>四、教學活動步驟與安全注意事項</h2>
  {''.join(act_blocks)}
</body>
</html>"""

    def render_materials_html(self, lesson: LessonPlan) -> str:
        rows = []
        for idx, mat in enumerate(lesson.materials, 1):
            prep_tag = "需要提前製作／準備" if mat.advance_prep else "現場取用即可"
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
  <div class="meta">對象：{_esc(lesson.target_age)} ｜ 備課預估：{lesson.prep_minutes} 分鐘</div>
  <table>
    <tr><th style="width:8%;">核對</th><th style="width:8%;">#</th><th>道具／材料名稱</th><th style="width:18%;">數量</th><th style="width:24%;">提前準備</th></tr>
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
    <div class="meta">經文：{_esc(story.bible_reference)} ｜ 建議互動時間：{_esc(pg.estimated_minutes)}（不需額外購買材料）</div>
    <h3>本週故事摘要</h3>
    <p>{_esc(pg.story_summary)}</p>
    <h3>一句核心信息</h3>
    <p><b>{_esc(pg.core_message)}</b></p>
    <h3>本週記憶句</h3>
    <p>{_esc(pg.memory_verse)}</p>
    <h3>親子聊一聊（1 個溫馨問題）</h3>
    <p>{_esc(pg.discussion_question)}</p>
    <h3>家庭 3 分鐘小活動</h3>
    <p>{_esc(pg.home_activity)}</p>
    <h3>一起簡短禱告</h3>
    <p>{_esc(pg.prayer_prompt)}</p>
  </div>
</body>
</html>"""

    def render_slides_html(
        self,
        lesson: LessonPlan,
        story: Story,
        local_image_paths: Optional[dict[str, Path]] = None,
    ) -> str:
        local_image_paths = local_image_paths or {}
        slides: list[str] = []

        # Slide 1: Cover
        slides.append(
            f"<div class='slide'>"
            f"<div class='slide-title'>{_esc(story.title_zh)}</div>"
            f"<div class='slide-body'>{_esc(story.bible_reference)}<br/><br/>{_esc(lesson.target_age)}</div>"
            f"</div>"
        )

        # Slides 2..N: Attached Story Images
        for idx, img in enumerate(lesson.assets, 1):
            local_path = local_image_paths.get(img.id)
            img_tag = (
                f"<img src='file:///{local_path.as_posix().lstrip('/')}' style='max-height:360px; max-width:90%;' />"
                if local_path and local_path.exists()
                else f"<p style='color:#666;'>[圖片預覽請連網開啟：{_esc(img.title)}]</p>"
            )
            credit = f"{img.creator} / {img.license_code}"
            slides.append(
                f"<div class='slide'>"
                f"<h2>故事畫面 {idx}：{_esc(img.title)}</h2>"
                f"{img_tag}"
                f"<div class='meta' style='margin-top:8px;'>來源署名：{_esc(credit)}</div>"
                f"</div>"
            )

        # Core Message & Memory Verse slide
        slides.append(
            f"<div class='slide'>"
            f"<div class='slide-title'>今天我們學到</div>"
            f"<div class='slide-body'><b>{_esc(lesson.core_message)}</b><br/><br/>記憶句：{_esc(lesson.memory_verse)}</div>"
            f"</div>"
        )

        # Activity slide
        if lesson.primary_activity:
            act = lesson.primary_activity
            steps_li = "".join(f"<li>{_esc(s)}</li>" for s in act.steps)
            slides.append(
                f"<div class='slide' style='text-align:left;'>"
                f"<div class='slide-title' style='text-align:center;'>唱遊活動：{_esc(act.title_zh)}</div>"
                f"<ol style='font-size:14pt;'>{steps_li}</ol>"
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
