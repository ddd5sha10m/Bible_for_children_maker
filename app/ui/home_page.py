"""Home page: minimal Traditional Chinese story search, autocomplete, multi-story themes, and history."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.story_engine import StoryEngine
from app.database.repositories import StoryRepository

QUICK_THEMES = ["勇敢", "忍耐", "恩典", "順服", "饒恕", "感恩", "愛人如己", "禱告"]


class HomePage(QWidget):
    story_query_submitted = Signal(str)
    story_id_selected = Signal(str)

    def __init__(self, story_engine: StoryEngine, story_repo: StoryRepository) -> None:
        super().__init__()
        self._engine = story_engine
        self._repo = story_repo
        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        title = QLabel("聖經故事素材搜尋器")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("輸入中文故事名稱、俗稱（如「耶穌變出食物」）或品格主題（如「勇敢」、「恩典」），快速找到兒童繪本插畫")
        subtitle.setObjectName("SubtitleLabel")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Search bar
        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("請輸入聖經故事名稱或主題，例如：挪亞方舟、五餅二魚、勇敢、恩典...")
        self.search_input.setMinimumHeight(42)
        self.search_input.returnPressed.connect(self._on_submit)
        self.search_input.textChanged.connect(self._on_text_changed)

        self.search_btn = QPushButton("搜尋故事")
        self.search_btn.setMinimumHeight(42)
        self.search_btn.clicked.connect(self._on_submit)

        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.search_btn)
        layout.addLayout(search_row)

        # Autocomplete suggestions (FR-004)
        self.suggest_list = QListWidget()
        self.suggest_list.setMaximumHeight(130)
        self.suggest_list.hide()
        self.suggest_list.itemClicked.connect(self._on_suggestion_clicked)
        layout.addWidget(self.suggest_list)

        # Quick teaching theme chips
        theme_row = QHBoxLayout()
        theme_label = QLabel("依兒主品格／真理主題列出全部相關故事：")
        theme_label.setObjectName("SubtitleLabel")
        theme_row.addWidget(theme_label)
        for theme in QUICK_THEMES:
            btn = QPushButton(theme)
            btn.setProperty("chip", True)
            btn.clicked.connect(lambda _checked=False, t=theme: self.show_theme_results(t))
            theme_row.addWidget(btn)
        theme_row.addStretch(1)
        layout.addLayout(theme_row)

        # Bottom split: OT/NT/Theme catalog + Recent Search History
        body_row = QHBoxLayout()
        body_row.setSpacing(16)

        catalog_card = QFrame()
        catalog_card.setObjectName("Card")
        catalog_layout = QVBoxLayout(catalog_card)
        catalog_layout.setContentsMargins(14, 14, 14, 14)

        self.tabs = QTabWidget()
        self.ot_list = QListWidget()
        self.nt_list = QListWidget()
        self.theme_list = QListWidget()
        self.ot_list.itemClicked.connect(self._on_story_item_clicked)
        self.nt_list.itemClicked.connect(self._on_story_item_clicked)
        self.theme_list.itemClicked.connect(self._on_story_item_clicked)
        self.tabs.addTab(self.ot_list, "舊約精選（25）")
        self.tabs.addTab(self.nt_list, "新約精選（25）")
        self.theme_tab_index = self.tabs.addTab(self.theme_list, "主題篩選結果")
        catalog_layout.addWidget(self.tabs)

        history_card = QFrame()
        history_card.setObjectName("Card")
        history_card.setFixedWidth(280)
        history_layout = QVBoxLayout(history_card)
        history_layout.setContentsMargins(14, 14, 14, 14)
        history_title = QLabel("最近搜尋紀錄")
        history_title.setStyleSheet("font-weight: 700; font-size: 15px;")
        self.history_list = QListWidget()
        self.history_list.itemClicked.connect(self._on_history_clicked)
        history_layout.addWidget(history_title)
        history_layout.addWidget(self.history_list)

        body_row.addWidget(catalog_card, 1)
        body_row.addWidget(history_card)
        layout.addLayout(body_row, 1)

    def refresh_data(self) -> None:
        self.ot_list.clear()
        self.nt_list.clear()
        for story in self._engine.list_stories(testament="OT"):
            item = QListWidgetItem(f"{story.title_zh}（{story.bible_reference}）")
            item.setData(Qt.ItemDataRole.UserRole, story.id)
            self.ot_list.addItem(item)
        for story in self._engine.list_stories(testament="NT"):
            item = QListWidgetItem(f"{story.title_zh}（{story.bible_reference}）")
            item.setData(Qt.ItemDataRole.UserRole, story.id)
            self.nt_list.addItem(item)

        self.history_list.clear()
        for entry in self._repo.get_recent_searches(limit=12):
            q = entry.get("query") or ""
            if q:
                self.history_list.addItem(q)

    def show_theme_results(self, theme: str) -> int:
        """List ALL stories matching a teaching theme instead of jumping to only one story."""
        self.search_input.setText(theme)
        self.suggest_list.hide()
        themed = self._engine.search_by_teaching_point(theme)
        self.theme_list.clear()

        if not themed:
            self.tabs.setTabText(self.theme_tab_index, f"主題「{theme}」（0）")
            self.theme_list.addItem(f"找不到包含主題「{theme}」的故事。")
            self.tabs.setCurrentIndex(self.theme_tab_index)
            return 0

        self._repo.record_search(theme, matched_story_id=None)
        self.tabs.setTabText(self.theme_tab_index, f"主題「{theme}」（{len(themed)} 個故事）")
        for story, matched_scenes in themed:
            scene_names = "、".join(sc.title_zh for sc in matched_scenes[:2])
            suffix = "…" if len(matched_scenes) > 2 else ""
            item = QListWidgetItem(
                f"[{story.testament}] {story.title_zh}（{story.bible_reference}）｜相關情節：{scene_names}{suffix}"
            )
            item.setData(Qt.ItemDataRole.UserRole, story.id)
            self.theme_list.addItem(item)

        self.tabs.setCurrentIndex(self.theme_tab_index)
        return len(themed)

    def _on_text_changed(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            self.suggest_list.hide()
            return
        suggestions = self._engine.suggest(cleaned, limit=6)
        self.suggest_list.clear()
        if not suggestions:
            self.suggest_list.hide()
            return
        for s in suggestions:
            item = QListWidgetItem(f"{s.title_zh} — {s.bible_reference}")
            item.setData(Qt.ItemDataRole.UserRole, s.id)
            self.suggest_list.addItem(item)
        self.suggest_list.show()

    def _on_submit(self) -> None:
        q = self.search_input.text().strip()
        if q:
            self.suggest_list.hide()
            self.story_query_submitted.emit(q)

    def _on_suggestion_clicked(self, item: QListWidgetItem) -> None:
        story_id = item.data(Qt.ItemDataRole.UserRole)
        self.suggest_list.hide()
        if story_id:
            self.story_id_selected.emit(str(story_id))

    def _on_story_item_clicked(self, item: QListWidgetItem) -> None:
        story_id = item.data(Qt.ItemDataRole.UserRole)
        if story_id:
            self.story_id_selected.emit(str(story_id))

    def _on_history_clicked(self, item: QListWidgetItem) -> None:
        self.search_input.setText(item.text())
        self.story_query_submitted.emit(item.text())
