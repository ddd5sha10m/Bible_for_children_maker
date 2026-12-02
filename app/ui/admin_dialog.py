"""Hidden Admin Mode dialog (Section 9C): manage stories, scenes, keywords, sources, and failed licenses."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.database.models import Story, StoryScene
from app.database.repositories import ImageRepository, StoryRepository


class AdminDialog(QDialog):
    """Hidden maintainer console triggered via Ctrl+Shift+A (Section 9C)."""

    def __init__(
        self,
        story_repo: StoryRepository,
        image_repo: ImageRepository,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._story_repo = story_repo
        self._image_repo = image_repo
        self.setWindowTitle("管理者模式 — Bible Story Finder")
        self.resize(760, 560)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_story_tab(), "故事與英文關鍵字維護")
        tabs.addTab(self._build_scene_tab(), "情節與金句維護")
        tabs.addTab(self._build_audit_tab(), "授權驗證失敗檢視")
        layout.addWidget(tabs)

    def _build_story_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        picker_row = QHBoxLayout()
        self.story_combo = QComboBox()
        self._reload_story_combo()
        self.story_combo.currentIndexChanged.connect(self._load_selected_story)
        picker_row.addWidget(QLabel("選擇現有故事（或輸入新 ID 新增）："))
        picker_row.addWidget(self.story_combo, 1)
        layout.addLayout(picker_row)

        form = QFormLayout()
        self.s_id = QLineEdit()
        self.s_testament = QComboBox()
        self.s_testament.addItems(["OT", "NT"])
        self.s_title_zh = QLineEdit()
        self.s_title_en = QLineEdit()
        self.s_ref = QLineEdit()
        self.s_category = QLineEdit()
        self.s_aliases = QLineEdit()
        self.s_keywords = QLineEdit()
        self.s_summary = QTextEdit()
        self.s_summary.setMaximumHeight(80)

        form.addRow("故事 ID：", self.s_id)
        form.addRow("約別：", self.s_testament)
        form.addRow("中文名稱：", self.s_title_zh)
        form.addRow("英文名稱：", self.s_title_en)
        form.addRow("經文範圍：", self.s_ref)
        form.addRow("分類：", self.s_category)
        form.addRow("中文別名（逗號分隔）：", self.s_aliases)
        form.addRow("英文關鍵字（逗號分隔）：", self.s_keywords)
        form.addRow("摘要：", self.s_summary)
        layout.addLayout(form)

        save_btn = QPushButton("儲存故事資料")
        save_btn.clicked.connect(self._save_story)
        layout.addWidget(save_btn)
        self._load_selected_story()
        return w

    def _build_scene_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        form = QFormLayout()
        self.sc_id = QLineEdit()
        self.sc_story_id = QLineEdit()
        self.sc_seq = QLineEdit("1")
        self.sc_title_zh = QLineEdit()
        self.sc_ref = QLineEdit()
        self.sc_keywords = QLineEdit()
        self.sc_points = QLineEdit()
        self.sc_verse = QLineEdit()
        self.sc_app = QLineEdit()

        form.addRow("情節 ID（如 ot_04_s6）：", self.sc_id)
        form.addRow("所屬故事 ID（如 ot_04）：", self.sc_story_id)
        form.addRow("敘事順序：", self.sc_seq)
        form.addRow("中文情節名稱：", self.sc_title_zh)
        form.addRow("對應經文：", self.sc_ref)
        form.addRow("英文關鍵字（逗號分隔）：", self.sc_keywords)
        form.addRow("教學重點（逗號分隔）：", self.sc_points)
        form.addRow("兒主金句：", self.sc_verse)
        form.addRow("生活應用：", self.sc_app)
        layout.addLayout(form)

        save_btn = QPushButton("新增 / 更新情節")
        save_btn.clicked.connect(self._save_scene)
        layout.addWidget(save_btn)
        layout.addStretch(1)
        return w

    def _build_audit_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        info = QLabel("檢視三層授權驗證未通過（rejected / unverified）的素材紀錄：")
        layout.addWidget(info)

        self.audit_list = QListWidget()
        layout.addWidget(self.audit_list, 1)

        refresh_btn = QPushButton("重新整理失敗／未驗證清單")
        refresh_btn.clicked.connect(self._refresh_audit_list)
        layout.addWidget(refresh_btn)
        self._refresh_audit_list()
        return w

    def _reload_story_combo(self) -> None:
        self.story_combo.clear()
        for st in self._story_repo.list_stories(active_only=False):
            self.story_combo.addItem(f"[{st.id}] {st.title_zh}", st.id)

    def _load_selected_story(self) -> None:
        sid = self.story_combo.currentData()
        if not sid:
            return
        st = self._story_repo.get_story(str(sid))
        if not st:
            return
        self.s_id.setText(st.id)
        self.s_testament.setCurrentText(st.testament)
        self.s_title_zh.setText(st.title_zh)
        self.s_title_en.setText(st.title_en)
        self.s_ref.setText(st.bible_reference)
        self.s_category.setText(st.category)
        self.s_aliases.setText(", ".join(st.aliases))
        self.s_keywords.setText(", ".join(st.keywords_en))
        self.s_summary.setPlainText(st.summary)

    def _save_story(self) -> None:
        sid = self.s_id.text().strip()
        if not sid or not self.s_title_zh.text().strip():
            QMessageBox.warning(self, "欄位不完整", "請填寫故事 ID 與中文名稱。")
            return
        story = Story(
            id=sid,
            testament=self.s_testament.currentText(),
            title_zh=self.s_title_zh.text().strip(),
            title_en=self.s_title_en.text().strip(),
            aliases=[a.strip() for a in self.s_aliases.text().split(",") if a.strip()],
            bible_reference=self.s_ref.text().strip(),
            summary=self.s_summary.toPlainText().strip(),
            keywords_en=[k.strip() for k in self.s_keywords.text().split(",") if k.strip()],
            category=self.s_category.text().strip() or "其他",
            is_active=True,
        )
        self._story_repo.upsert_story(story)
        self._reload_story_combo()
        QMessageBox.information(self, "已儲存", f"故事《{story.title_zh}》已更新至資料庫。")

    def _save_scene(self) -> None:
        scid = self.sc_id.text().strip()
        sid = self.sc_story_id.text().strip()
        if not scid or not sid or not self.sc_title_zh.text().strip():
            QMessageBox.warning(self, "欄位不完整", "請填寫情節 ID、所屬故事 ID 與中文名稱。")
            return
        scene = StoryScene(
            id=scid,
            story_id=sid,
            title_zh=self.sc_title_zh.text().strip(),
            keywords_en=[k.strip() for k in self.sc_keywords.text().split(",") if k.strip()],
            sequence=int(self.sc_seq.text().strip() or "1"),
            bible_reference=self.sc_ref.text().strip(),
            key_verse=self.sc_verse.text().strip(),
            teaching_points=[p.strip() for p in self.sc_points.text().split(",") if p.strip()],
            life_application=self.sc_app.text().strip(),
        )
        self._story_repo.upsert_scene(scene)
        QMessageBox.information(self, "已儲存", f"情節《{scene.title_zh}》已更新。")

    def _refresh_audit_list(self) -> None:
        self.audit_list.clear()
        for status in ("rejected", "unverified"):
            for img in self._image_repo.list_by_license_status(status, limit=30):
                self.audit_list.addItem(
                    f"[{status.upper()}] ({img.source_id}) {img.title} | 授權:{img.license_code} | {img.source_page_url}"
                )
