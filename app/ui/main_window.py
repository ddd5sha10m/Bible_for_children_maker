"""Main desktop window for Bible Story Finder (Sprint 4 PySide6 Traditional Chinese GUI)."""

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
from app.connectors.freebibleimages import FreeBibleimagesPreschoolConnector
from app.connectors.openverse import OpenverseConnector
from app.connectors.sweet_publishing import SweetPublishingConnector
from app.connectors.wikimedia import WikimediaConnector
from app.core.search_engine import SearchEngine
from app.core.story_engine import StoryEngine
from app.database.db import Database
from app.database.repositories import ImageRepository, StoryRepository
from app.services.cache_service import CacheService
from app.services.download_service import DownloadService
from app.services.favorite_service import FavoriteService
from app.ui.admin_dialog import AdminDialog
from app.ui.favorites_page import FavoritesPage
from app.ui.home_page import HomePage
from app.ui.result_page import ResultPage
from app.ui.search_page import SearchPage


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self._db = db
        self._story_repo = StoryRepository(db.conn)
        self._image_repo = ImageRepository(db.conn)
        self._story_engine = StoryEngine(self._story_repo)
        self._search_engine = SearchEngine(
            connectors=[
                FreeBibleimagesPreschoolConnector(),
                SweetPublishingConnector(),
                OpenverseConnector(),
                WikimediaConnector(),
            ]
        )
        self._download_service = DownloadService(conn=db.conn)
        self._favorite_service = FavoriteService(db.conn)
        self._cache_service = CacheService()

        self.setWindowTitle("Bible Story Finder｜聖經故事素材搜尋器")
        self.resize(1120, 760)
        self._load_stylesheet()
        self._build_ui()
        self._setup_hidden_admin_shortcut()

    def _load_stylesheet(self) -> None:
        qss_path = ASSETS_DIR / "styles" / "main.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Top navigation bar
        nav = QFrame()
        nav.setObjectName("TopNavBar")
        nav_layout = QHBoxLayout(nav)
        nav_layout.setContentsMargins(20, 10, 20, 10)

        brand = QLabel("Bible Story Finder｜聖經故事素材搜尋器")
        brand.setStyleSheet("font-size: 16px; font-weight: 700; color: #1F3B4D;")
        nav_layout.addWidget(brand)
        nav_layout.addStretch(1)

        home_btn = QPushButton("首頁搜尋")
        home_btn.setProperty("secondary", True)
        home_btn.clicked.connect(self._go_home)

        fav_btn = QPushButton("我的收藏")
        fav_btn.setProperty("secondary", True)
        fav_btn.clicked.connect(self._go_favorites)

        nav_layout.addWidget(home_btn)
        nav_layout.addWidget(fav_btn)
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
        self.favorites_page = FavoritesPage(self._favorite_service, self._download_service)

        self.stack.addWidget(self.home_page)
        self.stack.addWidget(self.search_page)
        self.stack.addWidget(self.result_page)
        self.stack.addWidget(self.favorites_page)
        root_layout.addWidget(self.stack, 1)

        self.setCentralWidget(root)

        # Signals
        self.home_page.story_query_submitted.connect(self._on_query_submitted)
        self.home_page.story_id_selected.connect(self._on_story_selected)
        self.search_page.back_requested.connect(self._go_home)
        self.search_page.search_images_requested.connect(self._on_search_images_requested)
        self.result_page.back_to_story_requested.connect(
            lambda: self.stack.setCurrentWidget(self.search_page)
        )

    def _setup_hidden_admin_shortcut(self) -> None:
        if not DEFAULT_POLICY.enable_admin_mode:
            return
        shortcut = QShortcut(QKeySequence("Ctrl+Shift+A"), self)
        shortcut.activated.connect(self._open_admin_dialog)

    def _open_admin_dialog(self) -> None:
        dlg = AdminDialog(self._story_repo, self._image_repo, parent=self)
        dlg.exec()
        self.home_page.refresh_data()

    def _go_home(self) -> None:
        self.home_page.refresh_data()
        self.stack.setCurrentWidget(self.home_page)

    def _go_favorites(self) -> None:
        self.favorites_page.refresh()
        self.stack.setCurrentWidget(self.favorites_page)

    def _on_query_submitted(self, query: str) -> None:
        matches = self._story_engine.search(query, limit=3)
        if not matches:
            QMessageBox.information(
                self,
                "找不到相符故事",
                f"目前故事庫中找不到與「{query}」相符的故事，請換個關鍵字或從首頁清單挑選。",
            )
            return
        top = matches[0]
        self.search_page.show_story(top.story, top.scenes, match=top, original_query=query)
        self.stack.setCurrentWidget(self.search_page)

    def _on_story_selected(self, story_id: str) -> None:
        story, scenes = self._story_engine.get_story_with_scenes(story_id)
        if not story:
            return
        self.search_page.show_story(story, scenes)
        self.stack.setCurrentWidget(self.search_page)

    def _on_search_images_requested(self, story_id: str, scene_id: Optional[str]) -> None:
        story, scenes = self._story_engine.get_story_with_scenes(story_id)
        if not story:
            return
        scene = next((sc for sc in scenes if sc.id == scene_id), None) if scene_id else None
        keywords = self._story_engine.get_english_keywords(story_id, scene_id=scene_id)
        self.stack.setCurrentWidget(self.result_page)
        self.result_page.start_search(story, scene, keywords)
