"""V2.0 Phase 2 & 3 GUI: 60-Minute Lesson Planner, Activity Swapper, and HTML-to-PDF Export Center."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.export_manager import ExportManager
from app.core.lesson_builder import LessonBuilder, LessonPlan, LessonRepository
from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH, RecommendationEngine
from app.database.models import ImageResult, LessonConditions
from app.database.repositories import ActivityRepository, StoryRepository
from app.services.cache_service import CacheService
from app.services.download_service import sanitize_filename


class LessonPage(QWidget):
    """Unified 60-minute Sunday School Lesson Planner & Export Center."""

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
        self._stage_spinboxes: list[QSpinBox] = []
        self._stage_edits: list[QLineEdit] = []
        self._build_ui()
        self.refresh_dropdowns()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 18, 24, 24)
        layout.setSpacing(14)

        # Header
        title = QLabel("60 分鐘幼兒主日學教案產生器與教材輸出中心")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("選擇聖經故事與備課條件，系統自動推薦 8–15 分鐘適齡活動（含職能感統與團康遊戲）並一鍵匯出 PDF。")
        subtitle.setObjectName("SubtitleLabel")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Saved lessons bar
        saved_row = QHBoxLayout()
        saved_row.addWidget(QLabel("已儲存教案："))
        self.saved_combo = QComboBox()
        saved_row.addWidget(self.saved_combo, 1)
        load_btn = QPushButton("開啟教案")
        load_btn.setProperty("secondary", True)
        load_btn.clicked.connect(self._on_load_saved)
        dup_btn = QPushButton("複製為新版本")
        dup_btn.setProperty("secondary", True)
        dup_btn.clicked.connect(self._on_duplicate_saved)
        saved_row.addWidget(load_btn)
        saved_row.addWidget(dup_btn)
        layout.addLayout(saved_row)

        # Step 1: Story & Prep Conditions Card
        cond_card = QFrame()
        cond_card.setObjectName("Card")
        cond_layout = QVBoxLayout(cond_card)
        cond_layout.setContentsMargins(16, 14, 16, 14)
        cond_layout.setSpacing(10)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("本週聖經故事："))
        self.story_combo = QComboBox()
        row1.addWidget(self.story_combo, 1)

        gen_btn = QPushButton("一鍵推薦活動並產生 60 分鐘教案")
        gen_btn.clicked.connect(self._on_generate_lesson)
        row1.addWidget(gen_btn)
        cond_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.prep_combo = QComboBox()
        for mins in (15, 30, 60, 120):
            self.prep_combo.addItem(f"備課 {mins} 分鐘", mins)
        self.prep_combo.setCurrentIndex(1)

        self.teacher_combo = QComboBox()
        for n in (1, 2, 3):
            self.teacher_combo.addItem(f"教師 {n} 人" + ("以上" if n == 3 else ""), n)
        self.teacher_combo.setCurrentIndex(1)

        self.age_combo = QComboBox()
        self.age_combo.addItems(["平均", "3-4較多", "5-6較多"])

        self.parent_combo = QComboBox()
        self.parent_combo.addItems(["鼓勵", "不安排", "部分共同參與"])

        self.craft_combo = QComboBox()
        self.craft_combo.addItems(["可選", "避免", "希望安排"])

        self.energy_combo = QComboBox()
        self.energy_combo.addItems(["混合", "靜態", "動態"])

        for lbl, box in [
            ("備課：", self.prep_combo),
            ("師資：", self.teacher_combo),
            ("年齡：", self.age_combo),
            ("家長：", self.parent_combo),
            ("手作：", self.craft_combo),
            ("動靜：", self.energy_combo),
        ]:
            row2.addWidget(QLabel(lbl))
            row2.addWidget(box)
        cond_layout.addLayout(row2)
        layout.addWidget(cond_card)

        # Step 2: Lesson Core & Activity Swapper Card
        edit_card = QFrame()
        edit_card.setObjectName("Card")
        edit_layout = QFormLayout(edit_card)
        edit_layout.setContentsMargins(16, 14, 16, 14)

        self.title_edit = QLineEdit()
        self.core_edit = QLineEdit()
        self.memory_edit = QLineEdit()
        self.worship_combo = QComboBox()
        self.primary_combo = QComboBox()
        self.backup_combo = QComboBox()
        self.worship_combo.currentIndexChanged.connect(self._on_activity_swapped)
        self.primary_combo.currentIndexChanged.connect(self._on_activity_swapped)
        self.backup_combo.currentIndexChanged.connect(self._on_activity_swapped)
        self.notes_edit = QTextEdit()
        self.notes_edit.setMaximumHeight(68)

        edit_layout.addRow("教案名稱：", self.title_edit)
        edit_layout.addRow("核心信息：", self.core_edit)
        edit_layout.addRow("幼兒記憶句：", self.memory_edit)
        edit_layout.addRow("暖身詩歌（可替換）：", self.worship_combo)
        edit_layout.addRow("主要活動（可替換）：", self.primary_combo)
        edit_layout.addRow("備用活動（可替換）：", self.backup_combo)
        edit_layout.addRow("教學與安全提醒：", self.notes_edit)
        layout.addWidget(edit_card)

        # Step 3: 5-Stage 60-Min Schedule Card
        sched_card = QFrame()
        sched_card.setObjectName("Card")
        sched_layout = QVBoxLayout(sched_card)
        sched_layout.setContentsMargins(16, 14, 16, 14)
        self.total_time_label = QLabel("60 分鐘標準課程流程（可自由調整各階段分鐘數）")
        self.total_time_label.setStyleSheet("font-weight: 700; font-size: 15px; color: #1F3B4D;")
        sched_layout.addWidget(self.total_time_label)

        self.stages_box = QVBoxLayout()
        sched_layout.addLayout(self.stages_box)
        layout.addWidget(sched_card)

        # Step 4: Materials & Attached Images Preview Row
        bottom_split = QHBoxLayout()
        bottom_split.setSpacing(14)

        mat_card = QFrame()
        mat_card.setObjectName("Card")
        mat_layout = QVBoxLayout(mat_card)
        mat_layout.setContentsMargins(14, 12, 14, 12)
        mat_title = QLabel("自動彙整材料準備清單")
        mat_title.setStyleSheet("font-weight: 700;")
        self.materials_list = QListWidget()
        self.materials_list.setMaximumHeight(130)
        mat_layout.addWidget(mat_title)
        mat_layout.addWidget(self.materials_list)

        asset_card = QFrame()
        asset_card.setObjectName("Card")
        asset_layout = QVBoxLayout(asset_card)
        asset_layout.setContentsMargins(14, 12, 14, 12)
        asset_head = QHBoxLayout()
        asset_title = QLabel("已加入教案的故事插畫（用於教學簡報 PDF）")
        asset_title.setStyleSheet("font-weight: 700;")
        rm_asset_btn = QPushButton("移除選取圖片")
        rm_asset_btn.setProperty("secondary", True)
        rm_asset_btn.clicked.connect(self._on_remove_selected_asset)
        asset_head.addWidget(asset_title, 1)
        asset_head.addWidget(rm_asset_btn)
        self.assets_list = QListWidget()
        self.assets_list.setMaximumHeight(130)
        asset_layout.addLayout(asset_head)
        asset_layout.addWidget(self.assets_list)

        bottom_split.addWidget(mat_card, 1)
        bottom_split.addWidget(asset_card, 1)
        layout.addLayout(bottom_split)

        # Step 5: Save & Export Center Bar
        export_card = QFrame()
        export_card.setObjectName("Card")
        export_row = QHBoxLayout(export_card)
        export_row.setContentsMargins(16, 12, 16, 12)

        save_btn = QPushButton("儲存教案草稿")
        save_btn.setProperty("secondary", True)
        save_btn.clicked.connect(self._on_save_lesson)

        pdf_plan_btn = QPushButton("匯出教師版教案 PDF")
        pdf_plan_btn.clicked.connect(lambda: self._on_export_pdf("teacher"))

        pdf_slides_btn = QPushButton("匯出教學簡報 PDF")
        pdf_slides_btn.clicked.connect(lambda: self._on_export_pdf("slides"))

        pdf_mat_btn = QPushButton("匯出材料清單 PDF")
        pdf_mat_btn.setProperty("secondary", True)
        pdf_mat_btn.clicked.connect(lambda: self._on_export_pdf("materials"))

        pdf_parent_btn = QPushButton("匯出親子延伸卡 PDF")
        pdf_parent_btn.setProperty("secondary", True)
        pdf_parent_btn.clicked.connect(lambda: self._on_export_pdf("parent"))

        for b in (save_btn, pdf_plan_btn, pdf_slides_btn, pdf_mat_btn, pdf_parent_btn):
            export_row.addWidget(b)
        layout.addWidget(export_card)

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def refresh_dropdowns(self) -> None:
        self.story_combo.blockSignals(True)
        self.story_combo.clear()
        for st in self._story_repo.list_stories():
            self.story_combo.addItem(f"[{st.testament}] {st.title_zh}（{st.bible_reference}）", st.id)
        self.story_combo.blockSignals(False)

        self._reload_activity_combos()
        self._reload_saved_lessons()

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
                combo.addItem(f"[{type_zh}] {a.title_zh}（{a.duration_minutes}分｜準備{a.prep_minutes}分）", a.id)
            combo.blockSignals(False)

    def _reload_saved_lessons(self) -> None:
        self.saved_combo.clear()
        for item in self._lesson_repo.list_lessons():
            self.saved_combo.addItem(
                f"{item['title_zh']}（{item['total_minutes']}分｜{item['updated_at'][:16]}）",
                item["id"],
            )

    def start_lesson_for_story(self, story_id: str) -> None:
        idx = self.story_combo.findData(story_id)
        if idx >= 0:
            self.story_combo.setCurrentIndex(idx)
        self._on_generate_lesson()

    def attach_image(self, image: ImageResult, story_id: Optional[str] = None) -> str:
        """Attach a searched story illustration to the current lesson (auto-creating a draft if needed)."""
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

    def _on_generate_lesson(self) -> None:
        story_id = self.story_combo.currentData()
        if not story_id:
            return
        cond = LessonConditions(
            story_id=str(story_id),
            prep_minutes=int(self.prep_combo.currentData() or 30),
            teacher_count=int(self.teacher_combo.currentData() or 2),
            age_profile=self.age_combo.currentText(),
            parent_mode=self.parent_combo.currentText(),
            craft_pref=self.craft_combo.currentText(),
            energy_pref=self.energy_combo.currentText(),
        )
        lesson, _rec = self._builder.build_default_lesson(cond)
        self._current_lesson = lesson
        self._render_lesson(lesson)

    def _render_lesson(self, lesson: LessonPlan) -> None:
        self.title_edit.setText(lesson.title_zh)
        self.core_edit.setText(lesson.core_message)
        self.memory_edit.setText(lesson.memory_verse)
        self.notes_edit.setPlainText(lesson.teacher_notes)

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

        # Render 5 stages
        while self.stages_box.count():
            child = self.stages_box.takeAt(0)
            if child.layout():
                while child.layout().count():
                    w = child.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
        self._stage_spinboxes.clear()
        self._stage_edits.clear()

        for st in lesson.stages:
            row = QHBoxLayout()
            name_lbl = QLabel(st.name)
            name_lbl.setFixedWidth(84)
            name_lbl.setStyleSheet("font-weight: 600;")

            spin = QSpinBox()
            spin.setRange(0, 60)
            spin.setSuffix(" 分")
            spin.setValue(st.minutes)
            spin.valueChanged.connect(self._on_stage_time_changed)

            edit = QLineEdit(st.content)
            row.addWidget(name_lbl)
            row.addWidget(spin)
            row.addWidget(edit, 1)
            self.stages_box.addLayout(row)
            self._stage_spinboxes.append(spin)
            self._stage_edits.append(edit)

        self._on_stage_time_changed()
        self._refresh_materials_list()
        self._refresh_assets_list()

    def _on_stage_time_changed(self) -> None:
        total = sum(sp.value() for sp in self._stage_spinboxes)
        if total > 60:
            self.total_time_label.setText(f"課程總計：{total} 分鐘（提醒：已超過 60 分鐘，建議微調各階段時間）")
            self.total_time_label.setStyleSheet("font-weight: 700; font-size: 15px; color: #B45309;")
        else:
            self.total_time_label.setText(f"課程總計：{total} 分鐘（60 分鐘標準課程流程）")
            self.total_time_label.setStyleSheet("font-weight: 700; font-size: 15px; color: #1F3B4D;")

    def _on_activity_swapped(self) -> None:
        if not self._current_lesson:
            return
        w_id = self.worship_combo.currentData()
        p_id = self.primary_combo.currentData()
        b_id = self.backup_combo.currentData()
        self._current_lesson.worship_activity = self._activity_repo.get_activity(str(w_id)) if w_id else None
        self._current_lesson.primary_activity = self._activity_repo.get_activity(str(p_id)) if p_id else None
        self._current_lesson.backup_activity = self._activity_repo.get_activity(str(b_id)) if b_id else None

        # Update stage descriptions for worship (0) and main activity (2)
        if len(self._stage_edits) >= 3:
            if self._current_lesson.worship_activity:
                self._stage_edits[0].setText(f"暖身詩歌與禱告：{self._current_lesson.worship_activity.title_zh}")
            if self._current_lesson.primary_activity:
                b_txt = (
                    f"（備用活動：{self._current_lesson.backup_activity.title_zh}）"
                    if self._current_lesson.backup_activity
                    else ""
                )
                self._stage_edits[2].setText(f"主要活動：{self._current_lesson.primary_activity.title_zh}{b_txt}")

        self._builder.collect_materials(self._current_lesson)
        self._refresh_materials_list()

    def _refresh_materials_list(self) -> None:
        self.materials_list.clear()
        if not self._current_lesson or not self._current_lesson.materials:
            self.materials_list.addItem("本堂課所選活動無需額外購買材料！")
            return
        for mat in self._current_lesson.materials:
            tag = "【需提前準備】" if mat.advance_prep else "【現場取用】"
            self.materials_list.addItem(f"{tag} {mat.name}（{mat.quantity}）")

    def _refresh_assets_list(self) -> None:
        self.assets_list.clear()
        if not self._current_lesson or not self._current_lesson.assets:
            self.assets_list.addItem("尚未加入圖片（可在「素材結果頁」點圖片卡片上的「＋加入教案」）")
            return
        for idx, img in enumerate(self._current_lesson.assets, 1):
            item = QListWidgetItem(f"{idx}. {img.title}（{img.source_id}｜{img.license_code}）")
            item.setData(Qt.ItemDataRole.UserRole, img.id)
            self.assets_list.addItem(item)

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
        for st, sp, ed in zip(lesson.stages, self._stage_spinboxes, self._stage_edits):
            st.minutes = sp.value()
            st.content = ed.text().strip()
        lesson.recompute_total_minutes()
        if lesson.parent_guide:
            lesson.parent_guide.core_message = lesson.core_message
            lesson.parent_guide.memory_verse = lesson.memory_verse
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
            "materials": ("材料準備清單", False),
            "parent": ("親子延伸卡", False),
        }
        label, is_landscape = suffix_map[doc_type]
        default_name = f"{sanitize_filename(story.title_zh)}_{label}.pdf"
        out_path, _ = QFileDialog.getSaveFileName(self, f"匯出{label} PDF", default_name, "PDF 文件 (*.pdf)")
        if not out_path:
            return

        try:
            if doc_type == "teacher":
                html_str = self._exporter.render_teacher_plan_html(lesson, story, scenes)
            elif doc_type == "materials":
                html_str = self._exporter.render_materials_html(lesson)
            elif doc_type == "parent":
                html_str = self._exporter.render_parent_guide_html(lesson, story)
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
