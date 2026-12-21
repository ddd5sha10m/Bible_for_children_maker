"""V2.0 Lesson Planner & Export Center: dual-track (Kindergarten + Elementary) digital-first planner.

Includes click-only dropdowns (mouse wheel scrolling never accidentally changes selections)
and automatic curriculum mapping based on the selected age profile.
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.export_manager import ExportManager
from app.core.lesson_builder import LessonBuilder, LessonPlan, LessonRepository
from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH, RecommendationEngine
from app.database.models import Activity, ImageResult, LessonConditions
from app.database.repositories import ActivityRepository, StoryRepository
from app.services.cache_service import CacheService
from app.services.download_service import sanitize_filename

DEFAULT_WORSHIP_PLAYLIST_URL = (
    "https://youtube.com/playlist?list=PLS_-nbj4pq2brm1ypdrFuGzZEJaeIXkJC&si=Z3zvr1uDKbifTfrN"
)

AGE_PROFILE_OPTIONS = [
    "幼稚園組（3–6歲混齡）",
    "幼稚園組（3–4歲較多）",
    "幼稚園組（5–6歲較多）",
    "國小組（7–12歲）",
    "幼小混齡（幼稚園＋國小）",
]


class NoWheelComboBox(QComboBox):
    """QComboBox that ignores mouse wheel events so hovering & scrolling never accidentally changes selections."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()


def _esc(text: str) -> str:
    return html.escape(text or "")


def _format_activity_preview_html(act: Optional[Activity]) -> str:
    """Format a concise, scannable HTML summary of an activity so teachers can decide immediately."""
    if not act:
        return "<span style='color:#777;'>尚未選擇活動，請從上方下拉選單挑選。</span>"

    type_zh = ACTIVITY_TYPE_LABELS_ZH.get(act.activity_type, act.activity_type)
    mat_str = "、".join(f"{m.name}({m.quantity})" for m in act.materials) if act.materials else "免額外材料"
    steps_html = "".join(f"<li>{_esc(s)}</li>" for s in act.steps)
    return (
        f"<div style='line-height:1.5;'>"
        f"<div style='color:#245770; font-weight:700; margin-bottom:4px;'>"
        f"類型：{type_zh} ｜ 約 {act.duration_minutes} 分鐘 ｜ 準備：{act.prep_difficulty} ｜ {act.energy_level}"
        f"</div>"
        f"<div><b>所需材料：</b>{_esc(mat_str)}</div>"
        f"<div style='margin-top:4px;'><b>帶領步驟：</b><ol style='margin:2px 0 4px 18px;'>{steps_html}</ol></div>"
        f"<div style='color:#9A5B13;'><b>自制力與安全提醒：</b>{_esc(act.safety_notes)}</div>"
        f"</div>"
    )


def _format_curriculum_preview_html(lesson: LessonPlan) -> str:
    """Render the matched Kindergarten / Elementary / Mixed digital curriculum highlights."""
    dt = lesson.dual_track_data
    track = getattr(lesson, "curriculum_track", "kindergarten")
    if not dt:
        return "<span style='color:#777;'>此故事尚未載入雙軌數位教案資料。</span>"

    if track == "elementary":
        el = dt["elementary"]
        qs = "".join(f"<li>{_esc(q)}</li>" for q in el.get("reading_questions", []))
        steps = "".join(f"<li>{_esc(s)}</li>" for s in el.get("activity_steps", []))
        return (
            f"<div style='line-height:1.55;'>"
            f"<div style='color:#1D5B79; font-weight:700; margin-bottom:6px;'>"
            f"📘 目前對應：國小組（7–12 歲）｜核心精神：自發、互動、共好（數位零耗材）</div>"
            f"<div><b>數位教材準備：</b>{_esc(el.get('digital_media', ''))}</div>"
            f"<div style='margin-top:4px;'><b>故事脈絡：</b>{_esc(el.get('story_arc', ''))}</div>"
            f"<div style='margin-top:4px;'><b>閱讀理解提問：</b><ul style='margin:2px 0 4px 18px;'>{qs}</ul></div>"
            f"<div style='background:#ECFDF5; padding:6px 8px; border-radius:4px; margin-top:4px;'>"
            f"{_esc(el.get('science_link', ''))}</div>"
            f"<div style='background:#EFF6FF; padding:6px 8px; border-radius:4px; margin-top:4px;'>"
            f"{_esc(el.get('social_link', ''))}</div>"
            f"<div style='margin-top:6px;'><b>數位探究共好活動《{_esc(el.get('activity_title', ''))}》：</b>"
            f"<ol style='margin:2px 0 4px 18px;'>{steps}</ol></div>"
            f"<div style='color:#1D5B79;'><b>價值內化與靜心默想：</b>{_esc(el.get('reflection_prompt', ''))}</div>"
            f"</div>"
        )

    if track == "mixed":
        kg = dt["kindergarten"]
        el = dt["elementary"]
        beats = "".join(f"<li>{_esc(b)}</li>" for b in kg.get("story_beats", []))
        return (
            f"<div style='line-height:1.55;'>"
            f"<div style='color:#6B46C1; font-weight:700; margin-bottom:6px;'>"
            f"🤝 目前對應：幼小混齡雙軌（幼稚園感官遊戲 × 國小生活探索）</div>"
            f"<div><b>【幼稚園】感官三畫面：</b><ul style='margin:2px 0 4px 18px;'>{beats}</ul></div>"
            f"<div style='background:#ECFDF5; padding:6px 8px; border-radius:4px; margin-top:4px;'>"
            f"<b>【國小】</b>{_esc(el.get('science_link', ''))}</div>"
            f"<div style='background:#EFF6FF; padding:6px 8px; border-radius:4px; margin-top:4px;'>"
            f"<b>【國小】</b>{_esc(el.get('social_link', ''))}</div>"
            f"<div style='margin-top:4px; color:#9A5B13;'><b>混齡帶班小提醒：</b>{_esc(kg.get('self_control_tip', ''))}</div>"
            f"</div>"
        )

    kg = dt["kindergarten"]
    beats = "".join(f"<li>{_esc(b)}</li>" for b in kg.get("story_beats", []))
    steps = "".join(f"<li>{_esc(s)}</li>" for s in kg.get("activity_steps", []))
    return (
        f"<div style='line-height:1.55;'>"
        f"<div style='color:#C96A2B; font-weight:700; margin-bottom:6px;'>"
        f"🧸 目前對應：幼稚園組（3–6 歲）｜核心精神：全人發展、生活化、遊戲化（做中學、玩中學）</div>"
        f"<div><b>數位教材準備（零耗材）：</b>{_esc(kg.get('digital_media', ''))}</div>"
        f"<div style='margin-top:4px;'><b>簡明故事（感官三畫面）：</b><ul style='margin:2px 0 4px 18px;'>{beats}</ul></div>"
        f"<div style='margin-top:4px;'><b>數位互動活動《{_esc(kg.get('activity_title', ''))}》：</b>"
        f"<ol style='margin:2px 0 4px 18px;'>{steps}</ol></div>"
        f"<div style='color:#9A5B13;'><b>一句話禱告：</b>{_esc(kg.get('prayer', ''))}</div>"
        f"</div>"
    )


class LessonPage(QWidget):
    """Streamlined 3-step Dual-Track Lesson Planner with click-only dropdowns & sticky export bar."""

    search_images_for_story_requested = Signal(str)  # story_id

    def __init__(
        self,
        story_repo: StoryRepository,
        activity_repo: ActivityRepository,
        lesson_repo: LessonRepository,
        cache_service: CacheService,
    ) -> None:
        super().__init__()
        self._story_repo = story_repo
        self._activity_repo = activity_repo
        self._lesson_repo = lesson_repo
        self._cache_service = cache_service
        self._rec_engine = RecommendationEngine(story_repo, activity_repo)
        self._builder = LessonBuilder(story_repo, activity_repo, self._rec_engine)
        self._exporter = ExportManager()

        self._current_lesson: Optional[LessonPlan] = None
        self._stage_edits: list[QLineEdit] = []
        self._build_ui()
        self.refresh_dropdowns()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 18, 24, 24)
        layout.setSpacing(16)

        # Top header + saved lessons quick bar
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel("主日學雙軌數位教案產生器（幼稚園組 × 國小組）")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("依年齡比例自動切換幼稚園感官遊戲或國小生活化自然／社會課程；下拉選單須點擊才會切換，不誤觸")
        subtitle.setObjectName("SubtitleLabel")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header_row.addLayout(title_col, 1)

        self.saved_combo = NoWheelComboBox()
        self.saved_combo.setMinimumWidth(230)
        load_btn = QPushButton("開啟舊教案")
        load_btn.setProperty("secondary", True)
        load_btn.clicked.connect(self._on_load_saved)
        dup_btn = QPushButton("複製")
        dup_btn.setProperty("secondary", True)
        dup_btn.clicked.connect(self._on_duplicate_saved)
        header_row.addWidget(self.saved_combo)
        header_row.addWidget(load_btn)
        header_row.addWidget(dup_btn)
        layout.addLayout(header_row)

        # === STEP 1: Story & Prep Conditions ===
        step1_card = QFrame()
        step1_card.setObjectName("Card")
        s1_layout = QVBoxLayout(step1_card)
        s1_layout.setContentsMargins(18, 14, 18, 14)
        s1_layout.setSpacing(10)

        s1_badge = QLabel("步驟 1｜選擇聖經故事與年齡組別（點選「年齡比例」自動對應幼稚園／國小課程）")
        s1_badge.setObjectName("SectionBadge")
        s1_badge.setFixedWidth(540)
        s1_layout.addWidget(s1_badge)

        story_row = QHBoxLayout()
        self.story_combo = NoWheelComboBox()
        self.story_combo.setMinimumHeight(38)
        gen_btn = QPushButton("一鍵產生對應組別教案")
        gen_btn.setMinimumHeight(38)
        gen_btn.clicked.connect(self._on_generate_lesson)
        story_row.addWidget(self.story_combo, 1)
        story_row.addWidget(gen_btn)
        s1_layout.addLayout(story_row)

        cond_grid = QGridLayout()
        cond_grid.setHorizontalSpacing(14)
        cond_grid.setVerticalSpacing(8)

        self.prep_combo = NoWheelComboBox()
        for mins in (15, 30, 60, 120):
            self.prep_combo.addItem(f"備課 {mins} 分鐘", mins)
        self.prep_combo.setCurrentIndex(1)

        self.teacher_combo = NoWheelComboBox()
        for n in (1, 2, 3):
            self.teacher_combo.addItem(f"教師 {n} 人" + ("以上" if n == 3 else ""), n)
        self.teacher_combo.setCurrentIndex(1)

        self.age_combo = NoWheelComboBox()
        self.age_combo.addItems(AGE_PROFILE_OPTIONS)
        self.age_combo.currentIndexChanged.connect(self._on_generate_lesson)

        self.craft_combo = NoWheelComboBox()
        self.craft_combo.addItems(["可選", "避免", "希望安排"])

        self.energy_combo = NoWheelComboBox()
        self.energy_combo.addItems(["混合", "靜態", "動態"])

        cond_items = [
            ("備課時間", self.prep_combo),
            ("教師人數", self.teacher_combo),
            ("年齡比例", self.age_combo),
            ("手作需求", self.craft_combo),
            ("動靜偏好", self.energy_combo),
        ]
        for idx, (lbl, widget) in enumerate(cond_items):
            r, c = idx // 3, (idx % 3) * 2
            cond_grid.addWidget(QLabel(f"{lbl}："), r, c)
            cond_grid.addWidget(widget, r, c + 1)
        s1_layout.addLayout(cond_grid)
        layout.addWidget(step1_card)

        # === Dual-Track Curriculum Preview Card (Kindergarten / Elementary / Mixed) ===
        track_card = QFrame()
        track_card.setObjectName("Card")
        t_layout = QVBoxLayout(track_card)
        t_layout.setContentsMargins(18, 14, 18, 14)
        t_layout.setSpacing(10)

        t_head = QHBoxLayout()
        t_badge = QLabel("對應組別數位課程重點（依「年齡比例」自動切換）")
        t_badge.setObjectName("SectionBadge")
        t_badge.setFixedWidth(360)
        playlist_btn = QPushButton("🎵 開啟兒童跳舞敬拜歌單（YouTube）")
        playlist_btn.setProperty("secondary", True)
        playlist_btn.clicked.connect(self._on_open_worship_playlist)
        t_head.addWidget(t_badge)
        t_head.addStretch(1)
        t_head.addWidget(playlist_btn)
        t_layout.addLayout(t_head)

        self.curriculum_preview = QLabel()
        self.curriculum_preview.setTextFormat(Qt.TextFormat.RichText)
        self.curriculum_preview.setWordWrap(True)
        self.curriculum_preview.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        t_layout.addWidget(self.curriculum_preview)
        layout.addWidget(track_card)

        # === STEP 2: Activity Selection with Live Preview Cards ===
        step2_card = QFrame()
        step2_card.setObjectName("Card")
        s2_layout = QVBoxLayout(step2_card)
        s2_layout.setContentsMargins(18, 14, 18, 14)
        s2_layout.setSpacing(12)

        s2_badge = QLabel("步驟 2｜挑選與即時預覽教學活動（切換選單即看玩法、材料與安全提醒）")
        s2_badge.setObjectName("SectionBadge")
        s2_badge.setFixedWidth(480)
        s2_layout.addWidget(s2_badge)

        worship_row = QHBoxLayout()
        worship_lbl = QLabel("暖身詩歌：")
        worship_lbl.setStyleSheet("font-weight: 700;")
        self.worship_combo = NoWheelComboBox()
        self.worship_combo.currentIndexChanged.connect(self._on_activity_swapped)
        worship_row.addWidget(worship_lbl)
        worship_row.addWidget(self.worship_combo, 1)
        s2_layout.addLayout(worship_row)

        self.worship_preview = QLabel()
        self.worship_preview.setObjectName("SubtitleLabel")
        self.worship_preview.setWordWrap(True)
        s2_layout.addWidget(self.worship_preview)

        # Side-by-side Primary & Backup Activity Preview Cards
        acts_row = QHBoxLayout()
        acts_row.setSpacing(14)

        primary_box = QFrame()
        primary_box.setObjectName("ActivityPreviewBox")
        p_layout = QVBoxLayout(primary_box)
        p_layout.setContentsMargins(14, 12, 14, 12)
        p_layout.setSpacing(8)
        p_title = QLabel("★ 主要活動")
        p_title.setStyleSheet("font-weight: 700; font-size: 15px; color: #1C3A4B;")
        self.primary_combo = NoWheelComboBox()
        self.primary_combo.currentIndexChanged.connect(self._on_activity_swapped)
        self.primary_preview = QLabel()
        self.primary_preview.setTextFormat(Qt.TextFormat.RichText)
        self.primary_preview.setWordWrap(True)
        self.primary_preview.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        p_layout.addWidget(p_title)
        p_layout.addWidget(self.primary_combo)
        p_layout.addWidget(self.primary_preview, 1)

        backup_box = QFrame()
        backup_box.setObjectName("ActivityPreviewBox")
        b_layout = QVBoxLayout(backup_box)
        b_layout.setContentsMargins(14, 12, 14, 12)
        b_layout.setSpacing(8)
        b_title = QLabel("☆ 備用活動（視孩子狀況彈性替換）")
        b_title.setStyleSheet("font-weight: 700; font-size: 15px; color: #1C3A4B;")
        self.backup_combo = NoWheelComboBox()
        self.backup_combo.currentIndexChanged.connect(self._on_activity_swapped)
        self.backup_preview = QLabel()
        self.backup_preview.setTextFormat(Qt.TextFormat.RichText)
        self.backup_preview.setWordWrap(True)
        self.backup_preview.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        b_layout.addWidget(b_title)
        b_layout.addWidget(self.backup_combo)
        b_layout.addWidget(self.backup_preview, 1)

        acts_row.addWidget(primary_box, 1)
        acts_row.addWidget(backup_box, 1)
        s2_layout.addLayout(acts_row)
        layout.addWidget(step2_card)

        # === STEP 3: Simplified Story Focus, Flexible 4-Stage Flow & Images ===
        step3_card = QFrame()
        step3_card.setObjectName("Card")
        s3_layout = QVBoxLayout(step3_card)
        s3_layout.setContentsMargins(18, 14, 18, 14)
        s3_layout.setSpacing(12)

        s3_badge = QLabel("步驟 3｜核心重點、彈性流程與簡報插畫")
        s3_badge.setObjectName("SectionBadge")
        s3_badge.setFixedWidth(320)
        s3_layout.addWidget(s3_badge)

        form = QFormLayout()
        form.setVerticalSpacing(8)
        self.title_edit = QLineEdit()
        self.core_edit = QLineEdit()
        self.memory_edit = QLineEdit()
        self.notes_edit = QTextEdit()
        self.notes_edit.setMaximumHeight(82)
        form.addRow("教案名稱：", self.title_edit)
        form.addRow("核心重點／信仰價值：", self.core_edit)
        form.addRow("記憶句／經文：", self.memory_edit)
        form.addRow("帶領與數位教材提醒：", self.notes_edit)
        s3_layout.addLayout(form)

        split_row = QHBoxLayout()
        split_row.setSpacing(16)

        # Left: Flexible 4-Stage Flow (No rigid minute spinboxes!)
        sched_col = QVBoxLayout()
        flow_lbl = QLabel("彈性課程流程（無硬性時間限制，可自由修改文字）")
        flow_lbl.setStyleSheet("font-weight: 700; font-size: 14px; color: #1C3A4B;")
        sched_col.addWidget(flow_lbl)
        self.stages_box = QVBoxLayout()
        self.stages_box.setSpacing(8)
        sched_col.addLayout(self.stages_box)
        sched_col.addStretch(1)

        # Right: Attached Images + Quick Materials Check
        right_col = QVBoxLayout()
        right_col.setSpacing(8)

        asset_head = QHBoxLayout()
        asset_title = QLabel("已加入簡報的故事插畫")
        asset_title.setStyleSheet("font-weight: 700;")
        find_img_btn = QPushButton("去搜尋插畫")
        find_img_btn.setProperty("secondary", True)
        find_img_btn.clicked.connect(self._on_jump_to_images)
        rm_asset_btn = QPushButton("移除")
        rm_asset_btn.setProperty("secondary", True)
        rm_asset_btn.clicked.connect(self._on_remove_selected_asset)
        asset_head.addWidget(asset_title, 1)
        asset_head.addWidget(find_img_btn)
        asset_head.addWidget(rm_asset_btn)
        right_col.addLayout(asset_head)

        self.assets_list = QListWidget()
        self.assets_list.setMaximumHeight(110)
        right_col.addWidget(self.assets_list)

        mat_title = QLabel("本堂課材料一覽（備課參考）")
        mat_title.setStyleSheet("font-weight: 700;")
        right_col.addWidget(mat_title)
        self.materials_list = QListWidget()
        self.materials_list.setMaximumHeight(100)
        right_col.addWidget(self.materials_list)

        split_row.addLayout(sched_col, 3)
        split_row.addLayout(right_col, 2)
        s3_layout.addLayout(split_row)
        layout.addWidget(step3_card)

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        # === Sticky Bottom Action Bar (3 crisp buttons only) ===
        bottom_bar = QFrame()
        bottom_bar.setObjectName("BottomActionBar")
        b_row = QHBoxLayout(bottom_bar)
        b_row.setContentsMargins(24, 12, 24, 12)
        b_row.setSpacing(12)

        save_btn = QPushButton("儲存教案草稿")
        save_btn.setProperty("secondary", True)
        save_btn.setMinimumHeight(40)
        save_btn.clicked.connect(self._on_save_lesson)

        pdf_plan_btn = QPushButton("匯出教師版教案 PDF")
        pdf_plan_btn.setMinimumHeight(40)
        pdf_plan_btn.clicked.connect(lambda: self._on_export_pdf("teacher"))

        pdf_slides_btn = QPushButton("匯出教學簡報 PDF")
        pdf_slides_btn.setMinimumHeight(40)
        pdf_slides_btn.clicked.connect(lambda: self._on_export_pdf("slides"))

        b_row.addWidget(save_btn)
        b_row.addStretch(1)
        b_row.addWidget(pdf_plan_btn)
        b_row.addWidget(pdf_slides_btn)
        outer.addWidget(bottom_bar)

    def refresh_dropdowns(self) -> None:
        self.story_combo.blockSignals(True)
        current_story_id = self.story_combo.currentData()
        self.story_combo.clear()
        for st in self._story_repo.list_stories():
            self.story_combo.addItem(f"[{st.testament}] {st.title_zh}（{st.bible_reference}）", st.id)
        if current_story_id:
            idx = self.story_combo.findData(current_story_id)
            if idx >= 0:
                self.story_combo.setCurrentIndex(idx)
        self.story_combo.blockSignals(False)

        self._reload_activity_combos()
        self._reload_saved_lessons()
        if self._current_lesson is None:
            self._on_generate_lesson()

    def _reload_activity_combos(self) -> None:
        all_acts = self._activity_repo.list_activities()
        worship_acts = [a for a in all_acts if a.activity_type == "worship"]
        main_acts = [a for a in all_acts if a.activity_type != "worship"]

        for combo, pool in [
            (self.worship_combo, worship_acts),
            (self.primary_combo, main_acts),
            (self.backup_combo, main_acts),
        ]:
            combo.blockSignals(True)
            combo.clear()
            for a in pool:
                type_zh = ACTIVITY_TYPE_LABELS_ZH.get(a.activity_type, a.activity_type)
                combo.addItem(f"[{type_zh}] {a.title_zh}", a.id)
            combo.blockSignals(False)

    def _reload_saved_lessons(self) -> None:
        self.saved_combo.clear()
        items = self._lesson_repo.list_lessons()
        if not items:
            self.saved_combo.addItem("（尚無已儲存教案）", None)
            return
        for item in items:
            self.saved_combo.addItem(item["title_zh"], item["id"])

    def start_lesson_for_story(self, story_id: str) -> None:
        idx = self.story_combo.findData(story_id)
        if idx >= 0:
            self.story_combo.setCurrentIndex(idx)
        self._on_generate_lesson()

    def attach_image(self, image: ImageResult, story_id: Optional[str] = None) -> str:
        if self._current_lesson is None:
            if story_id:
                self.start_lesson_for_story(story_id)
            else:
                self._on_generate_lesson()
        assert self._current_lesson is not None
        self._lesson_repo.save_lesson(self._current_lesson)
        self._lesson_repo.attach_asset(self._current_lesson.id, image)
        self._current_lesson.assets = self._lesson_repo.list_lesson_assets(self._current_lesson.id)
        self._refresh_assets_list()
        return self._current_lesson.title_zh

    def _on_open_worship_playlist(self) -> None:
        url = DEFAULT_WORSHIP_PLAYLIST_URL
        if self._current_lesson and self._current_lesson.dual_track_data:
            url = self._current_lesson.dual_track_data.get("worship_playlist_url") or url
        QDesktopServices.openUrl(QUrl(url))

    def _on_generate_lesson(self) -> None:
        story_id = self.story_combo.currentData()
        if not story_id:
            return
        cond = LessonConditions(
            story_id=str(story_id),
            prep_minutes=int(self.prep_combo.currentData() or 30),
            teacher_count=int(self.teacher_combo.currentData() or 2),
            age_profile=self.age_combo.currentText(),
            parent_mode="不安排",
            craft_pref=self.craft_combo.currentText(),
            energy_pref=self.energy_combo.currentText(),
        )
        lesson, _rec = self._builder.build_default_lesson(cond)
        self._current_lesson = lesson
        self._render_lesson(lesson)

    def _update_activity_previews(self) -> None:
        if not self._current_lesson:
            return
        w = self._current_lesson.worship_activity
        if w:
            w_steps = " → ".join(w.steps[:2])
            self.worship_preview.setText(f"玩法預覽：{w_steps}（安全提醒：{w.safety_notes}）")
        else:
            self.worship_preview.setText("")

        self.primary_preview.setText(_format_activity_preview_html(self._current_lesson.primary_activity))
        self.backup_preview.setText(_format_activity_preview_html(self._current_lesson.backup_activity))

    def _render_lesson(self, lesson: LessonPlan) -> None:
        self.title_edit.setText(lesson.title_zh)
        self.core_edit.setText(lesson.core_message)
        self.memory_edit.setText(lesson.memory_verse)
        self.notes_edit.setPlainText(lesson.teacher_notes)
        self.curriculum_preview.setText(_format_curriculum_preview_html(lesson))

        for combo, act in [
            (self.worship_combo, lesson.worship_activity),
            (self.primary_combo, lesson.primary_activity),
            (self.backup_combo, lesson.backup_activity),
        ]:
            combo.blockSignals(True)
            if act:
                idx = combo.findData(act.id)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            combo.blockSignals(False)

        self._update_activity_previews()

        # Render flexible stages without rigid time spinboxes
        while self.stages_box.count():
            child = self.stages_box.takeAt(0)
            if child.layout():
                while child.layout().count():
                    w = child.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        self._stage_edits.clear()

        for st in lesson.stages:
            row = QHBoxLayout()
            name_lbl = QLabel(st.name)
            name_lbl.setFixedWidth(116)
            name_lbl.setStyleSheet("font-weight: 700; color: #245770;")

            edit = QLineEdit(st.content)
            row.addWidget(name_lbl)
            row.addWidget(edit, 1)
            self.stages_box.addLayout(row)
            self._stage_edits.append(edit)

        self._refresh_materials_list()
        self._refresh_assets_list()

    def _on_activity_swapped(self) -> None:
        if not self._current_lesson:
            return
        w_id = self.worship_combo.currentData()
        p_id = self.primary_combo.currentData()
        b_id = self.backup_combo.currentData()
        self._current_lesson.worship_activity = self._activity_repo.get_activity(str(w_id)) if w_id else None
        self._current_lesson.primary_activity = self._activity_repo.get_activity(str(p_id)) if p_id else None
        self._current_lesson.backup_activity = self._activity_repo.get_activity(str(b_id)) if b_id else None

        if len(self._stage_edits) >= 4 and self._current_lesson.curriculum_track == "kindergarten":
            if self._current_lesson.worship_activity:
                self._stage_edits[0].setText(
                    f"輕鬆開場、唱詩歌《{self._current_lesson.worship_activity.title_zh}》，練習跟著老師做動作與安靜坐好。"
                )
            if self._current_lesson.primary_activity:
                b_txt = (
                    f"（備用：{self._current_lesson.backup_activity.title_zh}）"
                    if self._current_lesson.backup_activity
                    else ""
                )
                self._stage_edits[3].setText(
                    f"進行《{self._current_lesson.primary_activity.title_zh}》{b_txt}，練習排隊輪流與聽指令停頓，最後用 1 句簡短禱告結束。"
                )

        self._update_activity_previews()
        self._builder.collect_materials(self._current_lesson)
        self._refresh_materials_list()

    def _refresh_materials_list(self) -> None:
        self.materials_list.clear()
        if not self._current_lesson or not self._current_lesson.materials:
            self.materials_list.addItem("本堂課採數位零耗材設計，無需額外購買材料！")
            return
        for mat in self._current_lesson.materials:
            tag = "【需提前準備】" if mat.advance_prep else "【現場取用】"
            self.materials_list.addItem(f"{tag} {mat.name}（{mat.quantity}）")

    def _refresh_assets_list(self) -> None:
        self.assets_list.clear()
        if not self._current_lesson or not self._current_lesson.assets:
            self.assets_list.addItem("尚未加入圖片（可點上方「去搜尋插畫」挑選並點「＋加入教案」）")
            return
        for idx, img in enumerate(self._current_lesson.assets, 1):
            item = QListWidgetItem(f"{idx}. {img.title}（{img.source_id}｜{img.license_code}）")
            item.setData(Qt.ItemDataRole.UserRole, img.id)
            self.assets_list.addItem(item)

    def _on_jump_to_images(self) -> None:
        story_id = self.story_combo.currentData()
        if story_id:
            self.search_images_for_story_requested.emit(str(story_id))

    def _on_remove_selected_asset(self) -> None:
        if not self._current_lesson:
            return
        item = self.assets_list.currentItem()
        if not item:
            return
        image_id = item.data(Qt.ItemDataRole.UserRole)
        if image_id:
            self._lesson_repo.remove_asset(self._current_lesson.id, str(image_id))
            self._current_lesson.assets = self._lesson_repo.list_lesson_assets(self._current_lesson.id)
            self._refresh_assets_list()

    def _sync_form_to_lesson(self) -> Optional[LessonPlan]:
        if not self._current_lesson:
            self._on_generate_lesson()
        if not self._current_lesson:
            return None
        lesson = self._current_lesson
        lesson.title_zh = self.title_edit.text().strip() or lesson.title_zh
        lesson.core_message = self.core_edit.text().strip()
        lesson.memory_verse = self.memory_edit.text().strip()
        lesson.teacher_notes = self.notes_edit.toPlainText().strip()
        for st, ed in zip(lesson.stages, self._stage_edits):
            st.minutes = 0
            st.content = ed.text().strip()
        lesson.total_minutes = 0
        return lesson

    def _on_save_lesson(self) -> None:
        lesson = self._sync_form_to_lesson()
        if not lesson:
            return
        self._lesson_repo.save_lesson(lesson)
        self._reload_saved_lessons()
        QMessageBox.information(self, "已儲存教案", f"教案《{lesson.title_zh}》已儲存至本機資料庫。")

    def _on_load_saved(self) -> None:
        lid = self.saved_combo.currentData()
        if not lid:
            return
        loaded = self._lesson_repo.get_lesson(str(lid))
        if loaded:
            self._current_lesson = loaded
            idx = self.story_combo.findData(loaded.story_id)
            if idx >= 0:
                self.story_combo.setCurrentIndex(idx)
            self._render_lesson(loaded)

    def _on_duplicate_saved(self) -> None:
        lid = self.saved_combo.currentData()
        if not lid:
            return
        dup = self._lesson_repo.duplicate_lesson(str(lid))
        if dup:
            self._current_lesson = dup
            self._reload_saved_lessons()
            self._render_lesson(dup)
            QMessageBox.information(self, "已複製教案", f"已建立新版本：《{dup.title_zh}》。")

    def _on_export_pdf(self, doc_type: str) -> None:
        lesson = self._sync_form_to_lesson()
        if not lesson:
            return
        story = self._story_repo.get_story(lesson.story_id)
        if not story:
            return
        scenes = self._story_repo.get_scenes_for_story(story.id)

        suffix_map = {
            "teacher": ("教師版教案", False),
            "slides": ("教學簡報", True),
        }
        label, is_landscape = suffix_map[doc_type]
        default_name = f"{sanitize_filename(story.title_zh)}_{label}.pdf"
        out_path, _ = QFileDialog.getSaveFileName(self, f"匯出{label} PDF", default_name, "PDF 文件 (*.pdf)")
        if not out_path:
            return

        try:
            if doc_type == "teacher":
                html_str = self._exporter.render_teacher_plan_html(lesson, story, scenes)
            else:
                local_imgs: dict[str, Path] = {}
                for img in lesson.assets:
                    try:
                        local_imgs[img.id] = self._cache_service.get_or_fetch(img.preview_url, timeout=8.0)
                    except Exception:
                        continue
                html_str = self._exporter.render_slides_html(lesson, story, local_imgs)

            saved = self._exporter.export_html_to_pdf(html_str, Path(out_path), landscape=is_landscape)
            QMessageBox.information(self, "匯出成功", f"{label} PDF 已儲存至：\n{saved}")
        except Exception as exc:
            QMessageBox.warning(self, "匯出失敗", f"產生 PDF 時發生錯誤：\n{exc}")
