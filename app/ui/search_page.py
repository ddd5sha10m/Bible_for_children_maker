"""Search confirmation & narrative scene selector page (FR-005, Section 2.2 + teaching points)."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.database.models import Story, StoryScene, StorySearchMatch


class SearchPage(QWidget):
    """Displays matched story, '你是不是想搜尋這個故事？' prompt, and narrative-ordered scenes."""

    back_requested = Signal()
    search_images_requested = Signal(str, object)  # story_id, Optional[scene_id]
    create_lesson_requested = Signal(str)          # story_id

    def __init__(self) -> None:
        super().__init__()
        self._current_story: Optional[Story] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        top_bar = QHBoxLayout()
        back_btn = QPushButton("← 返回首頁")
        back_btn.setProperty("secondary", True)
        back_btn.clicked.connect(self.back_requested.emit)
        top_bar.addWidget(back_btn)
        top_bar.addStretch(1)

        self.create_lesson_btn = QPushButton("以此故事建立 60 分鐘教案")
        self.create_lesson_btn.setProperty("secondary", True)
        self.create_lesson_btn.clicked.connect(self._on_create_lesson)
        top_bar.addWidget(self.create_lesson_btn)

        self.search_all_btn = QPushButton("搜尋整個故事的插畫素材")
        self.search_all_btn.clicked.connect(self._on_search_whole_story)
        top_bar.addWidget(self.search_all_btn)
        layout.addLayout(top_bar)

        # '你是不是想搜尋這個故事？' banner
        self.did_you_mean_banner = QLabel()
        self.did_you_mean_banner.setStyleSheet(
            "background-color: #EEF5F9; color: #1F4E6A; padding: 10px 14px; "
            "border-radius: 8px; font-weight: 600;"
        )
        self.did_you_mean_banner.hide()
        layout.addWidget(self.did_you_mean_banner)

        # Story header card
        self.story_card = QFrame()
        self.story_card.setObjectName("Card")
        card_layout = QVBoxLayout(self.story_card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        self.story_title_label = QLabel()
        self.story_title_label.setObjectName("TitleLabel")
        self.story_ref_label = QLabel()
        self.story_ref_label.setObjectName("SubtitleLabel")
        self.story_summary_label = QLabel()
        self.story_summary_label.setWordWrap(True)
        card_layout.addWidget(self.story_title_label)
        card_layout.addWidget(self.story_ref_label)
        card_layout.addWidget(self.story_summary_label)
        layout.addWidget(self.story_card)

        scenes_header = QLabel("請選擇想教學的故事情節（依聖經敘事順序，附兒主金句與品格重點）：")
        scenes_header.setStyleSheet("font-weight: 700; font-size: 15px;")
        layout.addWidget(scenes_header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scenes_container = QWidget()
        self.scenes_layout = QVBoxLayout(self.scenes_container)
        self.scenes_layout.setSpacing(10)
        self.scenes_layout.setContentsMargins(0, 0, 8, 0)
        scroll.setWidget(self.scenes_container)
        layout.addWidget(scroll, 1)

    def show_story(
        self,
        story: Story,
        scenes: list[StoryScene],
        match: Optional[StorySearchMatch] = None,
        original_query: str = "",
    ) -> None:
        self._current_story = story
        if match and match.match_type != "exact_title" and original_query:
            self.did_you_mean_banner.setText(
                f"你是不是想搜尋這個故事？「{original_query}」已自動對應至《{story.title_zh}》"
            )
            self.did_you_mean_banner.show()
        else:
            self.did_you_mean_banner.hide()

        self.story_title_label.setText(f"{story.title_zh}（{story.title_en}）")
        self.story_ref_label.setText(
            f"經文：{story.bible_reference}｜分類：{story.category}｜英文搜尋詞：{', '.join(story.keywords_en[:4])}"
        )
        self.story_summary_label.setText(story.summary)

        # Rebuild scene cards
        while self.scenes_layout.count():
            child = self.scenes_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for scene in scenes:
            self.scenes_layout.addWidget(self._create_scene_card(story.id, scene))
        self.scenes_layout.addStretch(1)

    def _create_scene_card(self, story_id: str, scene: StoryScene) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        header = QLabel(f"情節 {scene.sequence}：{scene.title_zh}（{scene.bible_reference}）")
        header.setStyleSheet("font-weight: 700; font-size: 15px; color: #1F3B4D;")
        info_col.addWidget(header)

        if scene.teaching_points:
            pts = QLabel(f"教學重點：{'、'.join(scene.teaching_points)}")
            pts.setStyleSheet("color: #2C5770; font-weight: 600;")
            info_col.addWidget(pts)
        if scene.key_verse:
            verse = QLabel(f"金句：{scene.key_verse}")
            verse.setWordWrap(True)
            info_col.addWidget(verse)
        if scene.life_application:
            app_lbl = QLabel(f"生活應用：{scene.life_application}")
            app_lbl.setObjectName("SubtitleLabel")
            app_lbl.setWordWrap(True)
            info_col.addWidget(app_lbl)

        btn = QPushButton("找此情節插畫")
        btn.setMinimumWidth(130)
        btn.clicked.connect(
            lambda _checked=False, sid=story_id, scid=scene.id: self.search_images_requested.emit(sid, scid)
        )

        row.addLayout(info_col, 1)
        row.addWidget(btn)
        return card

    def _on_search_whole_story(self) -> None:
        if self._current_story:
            self.search_images_requested.emit(self._current_story.id, None)

    def _on_create_lesson(self) -> None:
        if self._current_story:
            self.create_lesson_requested.emit(self._current_story.id)
