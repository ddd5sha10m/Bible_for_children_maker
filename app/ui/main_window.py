"""Main desktop window for Bible Story Finder & Sunday School Toolkit V2.0."""

from __future__ import annotations

from typing import Optional

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import ASSETS_DIR, DEFAULT_POLICY
from app.connectors.church_scripture_stories import ChurchScriptureStoriesConnector
from app.connectors.freebibleimages import FreeBibleimagesPreschoolConnector
from app.connectors.openverse import OpenverseConnector
from app.connectors.sweet_publishing import SweetPublishingConnector
from app.connectors.wikimedia import WikimediaConnector
from app.core.lesson_builder import LessonRepository
from app.core.search_engine import SearchEngine
from app.core.story_engine import StoryEngine
from app.database.db import Database
from app.database.models import ImageResult
from app.database.repositories import ActivityRepository, ImageRepository, StoryRepository
from app.services.cache_service import CacheService
from app.services.download_service import DownloadService
from app.services.favorite_service import FavoriteService
from app.ui.activities_page import ActivitiesPage
from app.ui.admin_dialog import AdminDialog
from app.ui.favorites_page import FavoritesPage
from app.ui.home_page import HomePage
from app.ui.lesson_page import LessonPage
from app.ui.result_page import ResultPage
from app.ui.search_page import SearchPage


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self._db = db
        self._story_repo = StoryRepository(db.conn)
        self._image_repo = ImageRepository(db.conn)
        self._activity_repo = ActivityRepository(db.conn)
        self._lesson_repo = LessonRepository(db.conn)
        self._story_engine = StoryEngine(self._story_repo)
        self._search_engine = SearchEngine(
            connectors=[
                FreeBibleimagesPreschoolConnector(),
                ChurchScriptureStoriesConnector(),
                SweetPublishingConnector(),
                OpenverseConnector(),
                WikimediaConnector(),
            ]
        )
        self._download_service = DownloadService(conn=db.conn)
        self._favorite_service = FavoriteService(db.conn)
        self._cache_service = CacheService()

        self.setWindowTitle("Sunday School Toolkit｜聖經故事素材與幼兒教案備課工具")
        self.resize(1180, 800)
        self._load_stylesheet()
        self._build_ui()
        self._setup_hidden_admin_shortcut()
        self._set_active_nav("home")

    def _load_stylesheet(self) -> None:
        qss_path = ASSETS_DIR / "styles" / "main.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Top navigation bar with active-tab state
        nav = QFrame()
        nav.setObjectName("TopNavBar")
        nav_layout = QHBoxLayout(nav)
        nav_layout.setContentsMargins(20, 10, 20, 10)
        nav_layout.setSpacing(10)

        brand = QLabel("Sunday School Toolkit｜幼兒主日學備課工具")
        brand.setStyleSheet("font-size: 16px; font-weight: 700; color: #1C3A4B;")
        nav_layout.addWidget(brand)
        nav_layout.addStretch(1)

        self.home_nav_btn = QPushButton("1. 找故事與插畫")
        self.home_nav_btn.clicked.connect(self._go_home)

        self.lesson_nav_btn = QPushButton("2. 教案產生器與匯出")
        self.lesson_nav_btn.clicked.connect(self._go_lesson_planner)

        self.activities_nav_btn = QPushButton("3. 活動管理與編輯")
        self.activities_nav_btn.clicked.connect(self._go_activities)

        self.fav_nav_btn = QPushButton("我的收藏")
        self.fav_nav_btn.clicked.connect(self._go_favorites)

        nav_layout.addWidget(self.home_nav_btn)
        nav_layout.addWidget(self.lesson_nav_btn)
        nav_layout.addWidget(self.activities_nav_btn)
        nav_layout.addWidget(self.fav_nav_btn)
        root_layout.addWidget(nav)

        # Stacked pages
        self.stack = QStackedWidget()
        self.home_page = HomePage(self._story_engine, self._story_repo)
        self.search_page = SearchPage()
        self.result_page = ResultPage(
            self._search_engine,
            self._download_service,
            self._favorite_service,
            self._cache_service,
        )
        self.lesson_page = LessonPage(
            self._story_repo,
            self._activity_repo,
            self._lesson_repo,
            self._cache_service,
        )
        self.activities_page = ActivitiesPage(self._activity_repo)
        self.favorites_page = FavoritesPage(self._favorite_service, self._download_service)

        self.stack.addWidget(self.home_page)
        self.stack.addWidget(self.search_page)
        self.stack.addWidget(self.result_page)
        self.stack.addWidget(self.lesson_page)
        self.stack.addWidget(self.activities_page)
        self.stack.addWidget(self.favorites_page)
        root_layout.addWidget(self.stack, 1)

        self.setCentralWidget(root)

        # Signals
        self.home_page.story_query_submitted.connect(self._on_query_submitted)
        self.home_page.story_id_selected.connect(self._on_story_selected)
        self.search_page.back_requested.connect(self._go_home)
        self.search_page.search_images_requested.connect(self._on_search_images_requested)
        self.search_page.create_lesson_requested.connect(self._on_create_lesson_for_story)
        self.result_page.back_to_story_requested.connect(
            lambda: self.stack.setCurrentWidget(self.search_page)
        )
        self.result_page.add_to_lesson_requested.connect(self._on_add_image_to_lesson)
        self.lesson_page.search_images_for_story_requested.connect(
            lambda sid: self._on_search_images_requested(sid, None)
        )
        self.activities_page.activities_updated.connect(self._on_activities_updated)

    def _set_active_nav(self, active: str) -> None:
        mapping = {
            "home": self.home_nav_btn,
            "lesson": self.lesson_nav_btn,
            "activities": self.activities_nav_btn,
            "favorites": self.fav_nav_btn,
        }
        for key, btn in mapping.items():
            is_active = key == active
            btn.setProperty("nav_active", is_active)
            btn.setProperty("secondary", not is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _setup_hidden_admin_shortcut(self) -> None:
        if not DEFAULT_POLICY.enable_admin_mode:
            return
        shortcut = QShortcut(QKeySequence("Ctrl+Shift+A"), self)
        shortcut.activated.connect(self._open_admin_dialog)

    def _open_admin_dialog(self) -> None:
        dlg = AdminDialog(self._story_repo, self._image_repo, parent=self)
        dlg.exec()
        self.home_page.refresh_data()
        self.lesson_page.refresh_dropdowns()

    def _go_home(self) -> None:
        self.home_page.refresh_data()
        self._set_active_nav("home")
        self.stack.setCurrentWidget(self.home_page)

    def _go_lesson_planner(self) -> None:
        self.lesson_page.refresh_dropdowns()
        self._set_active_nav("lesson")
        self.stack.setCurrentWidget(self.lesson_page)

    def _go_activities(self) -> None:
        self.activities_page.refresh_list()
        self._set_active_nav("activities")
        self.stack.setCurrentWidget(self.activities_page)

    def _on_activities_updated(self) -> None:
        self.lesson_page.refresh_dropdowns()

    def _go_favorites(self) -> None:
        self.favorites_page.refresh()
        self._set_active_nav("favorites")
        self.stack.setCurrentWidget(self.favorites_page)

    def _on_query_submitted(self, query: str) -> None:
        matches = self._story_engine.search(query, limit=5)
        if not matches:
            QMessageBox.information(
                self,
                "找不到相符故事",
                f"目前故事庫中找不到與「{query}」相符的故事，請換個關鍵字或從首頁清單挑選。",
            )
            return

        top = matches[0]
        if top.match_type not in {"exact_title", "exact_alias"}:
            themed = self._story_engine.search_by_teaching_point(query)
            if len(themed) > 1:
                self.home_page.show_theme_results(query)
                self._set_active_nav("home")
                self.stack.setCurrentWidget(self.home_page)
                return

        self.search_page.show_story(top.story, top.scenes, match=top, original_query=query)
        self._set_active_nav("home")
        self.stack.setCurrentWidget(self.search_page)

    def _on_story_selected(self, story_id: str) -> None:
        story, scenes = self._story_engine.get_story_with_scenes(story_id)
        if not story:
            return
        self.search_page.show_story(story, scenes)
        self._set_active_nav("home")
        self.stack.setCurrentWidget(self.search_page)

    def _on_search_images_requested(self, story_id: str, scene_id: Optional[str]) -> None:
        story, scenes = self._story_engine.get_story_with_scenes(story_id)
        if not story:
            return
        scene = next((sc for sc in scenes if sc.id == scene_id), None) if scene_id else None
        keywords = self._story_engine.get_english_keywords(story_id, scene_id=scene_id)
        self._set_active_nav("home")
        self.stack.setCurrentWidget(self.result_page)
        self.result_page.start_search(story, scene, keywords)

    def _on_create_lesson_for_story(self, story_id: str) -> None:
        self.lesson_page.start_lesson_for_story(story_id)
        self._set_active_nav("lesson")
        self.stack.setCurrentWidget(self.lesson_page)

    def _on_add_image_to_lesson(self, image: ImageResult, story_id: Optional[str]) -> None:
        lesson_title = self.lesson_page.attach_image(image, story_id=story_id)
        QMessageBox.information(
            self,
            "已加入教案",
            f"已將圖片「{image.title[:40]}」加入《{lesson_title}》，\n"
            "可切到「2. 教案產生器與匯出」一鍵匯出教學簡報 PDF！",
        )
