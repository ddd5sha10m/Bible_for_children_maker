"""Result page: style filters, image cards with thumbnails & license badges, and batch ZIP download."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.image_normalizer import STYLE_LABELS_ZH
from app.core.search_engine import SearchEngine, SearchReport
from app.database.models import ImageResult, Story, StoryScene
from app.services.cache_service import CacheService
from app.services.download_service import DownloadService, sanitize_filename
from app.services.favorite_service import FavoriteService
from app.ui.preview_dialog import PreviewDialog, load_pixmap_safely
from app.ui.workers import BatchDownloadWorker, ImageSearchWorker, ThumbnailWorker


class ResultPage(QWidget):
    back_to_story_requested = Signal()
    add_to_lesson_requested = Signal(object, object)  # ImageResult, Optional[story_id]

    def __init__(
        self,
        search_engine: SearchEngine,
        download_service: DownloadService,
        favorite_service: FavoriteService,
        cache_service: CacheService,
    ) -> None:
        super().__init__()
        self._search_engine = search_engine
        self._download_service = download_service
        self._favorite_service = favorite_service
        self._cache_service = cache_service

        self._current_story: Optional[Story] = None
        self._current_scene: Optional[StoryScene] = None
        self._all_results: list[ImageResult] = []
        self._selected_ids: set[str] = set()
        self._thumb_labels: dict[str, QLabel] = {}
        self._thumb_paths: dict[str, Path] = {}
        self._search_worker: Optional[ImageSearchWorker] = None
        self._thumb_worker: Optional[ThumbnailWorker] = None
        self._zip_worker: Optional[BatchDownloadWorker] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        top_bar = QHBoxLayout()
        back_btn = QPushButton("← 返回情節選擇")
        back_btn.setProperty("secondary", True)
        back_btn.clicked.connect(self.back_to_story_requested.emit)
        top_bar.addWidget(back_btn)

        self.header_label = QLabel("搜尋結果")
        self.header_label.setStyleSheet("font-size: 17px; font-weight: 700; color: #1F3B4D;")
        top_bar.addWidget(self.header_label, 1)

        top_bar.addWidget(QLabel("風格篩選："))
        self.style_combo = QComboBox()
        self.style_combo.addItem("全部風格", "all")
        for code, zh in STYLE_LABELS_ZH.items():
            self.style_combo.addItem(zh, code)
        self.style_combo.currentIndexChanged.connect(self._render_grid)
        top_bar.addWidget(self.style_combo)

        self.batch_btn = QPushButton("批次打包下載 ZIP (0)")
        self.batch_btn.setEnabled(False)
        self.batch_btn.clicked.connect(self._on_batch_download)
        top_bar.addWidget(self.batch_btn)
        layout.addLayout(top_bar)

        self.status_banner = QLabel("")
        self.status_banner.setObjectName("SubtitleLabel")
        self.status_banner.setWordWrap(True)
        layout.addWidget(self.status_banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(14)
        scroll.setWidget(self.grid_container)
        layout.addWidget(scroll, 1)

    def start_search(
        self,
        story: Story,
        scene: Optional[StoryScene],
        keywords: list[str],
    ) -> None:
        self._current_story = story
        self._current_scene = scene
        self._all_results = []
        self._selected_ids.clear()
        self._sync_batch_button()

        label = f"{story.title_zh} — {scene.title_zh}" if scene else story.title_zh
        self.header_label.setText(f"素材結果：{label}")
        self.status_banner.setText(f"正在連線搜尋 CC0 / 公共領域插畫（關鍵字：{keywords[0] if keywords else ''}）...")
        self._clear_grid()

        if self._search_worker and self._search_worker.isRunning():
            self._search_worker.requestInterruption()

        self._search_worker = ImageSearchWorker(
            self._search_engine,
            keywords=keywords,
            style_filter="all",
            verify_licenses=True,
        )
        self._search_worker.finished_search.connect(self._on_search_finished)
        self._search_worker.failed.connect(self._on_search_failed)
        self._search_worker.start()

    def _on_search_finished(self, report: SearchReport) -> None:
        self._all_results = report.results
        verified_cnt = sum(1 for r in report.results if r.is_downloadable)
        msg = (
            f"共找到 {len(report.results)} 張素材（其中 {verified_cnt} 張已通過三層授權驗證可直接下載）"
            f"｜耗時 {report.elapsed_ms / 1000:.1f} 秒"
        )
        if report.source_errors:
            err_sources = "、".join(report.source_errors.keys())
            msg += f"｜提醒：來源 {err_sources} 暫時無法連線，已顯示其他可用圖庫結果。"
        self.status_banner.setText(msg)
        self._render_grid()

    def _on_search_failed(self, error_msg: str) -> None:
        self.status_banner.setText(f"無法取得素材：{error_msg}")
        QMessageBox.warning(self, "連線異常", f"目前無法連線取得圖片素材，請確認網路狀態後重試。\n\n{error_msg}")

    def _clear_grid(self) -> None:
        self._thumb_labels.clear()
        while self.grid_layout.count():
            child = self.grid_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def _render_grid(self) -> None:
        self._clear_grid()
        selected_style = self.style_combo.currentData()
        visible = [
            img
            for img in self._all_results
            if selected_style == "all" or img.style == selected_style
        ]
        if not visible:
            empty = QLabel("目前篩選條件下沒有符合的圖片，請切換「全部風格」或選擇其他情節。")
            empty.setObjectName("SubtitleLabel")
            self.grid_layout.addWidget(empty, 0, 0)
            return

        to_fetch: list[tuple[str, str]] = []
        cols = 3
        for idx, img in enumerate(visible):
            card = self._create_image_card(img)
            self.grid_layout.addWidget(card, idx // cols, idx % cols)
            to_fetch.append((img.id, img.preview_url))

        if self._thumb_worker and self._thumb_worker.isRunning():
            self._thumb_worker.requestInterruption()
        self._thumb_worker = ThumbnailWorker(self._cache_service, to_fetch)
        self._thumb_worker.loaded.connect(self._on_thumb_loaded)
        self._thumb_worker.start()

    def _create_image_card(self, img: ImageResult) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setMinimumWidth(260)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        thumb = QLabel("載入中...")
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setFixedHeight(170)
        thumb.setStyleSheet("background: #F2EFEA; border-radius: 8px;")
        self._thumb_labels[img.id] = thumb
        layout.addWidget(thumb)

        title = QLabel(img.title[:48])
        title.setStyleSheet("font-weight: 700;")
        title.setWordWrap(True)
        layout.addWidget(title)

        if img.is_downloadable:
            badge_text = (
                f"✓ {img.license_code} 可下載（附署名）"
                if img.license_code == "CC BY-SA"
                else f"✓ {img.license_code} 可下載"
            )
        else:
            badge_text = f"僅顯示來源（{img.license_code} 未驗證）"
        badge = QLabel(badge_text)
        badge.setObjectName("BadgeVerified" if img.is_downloadable else "BadgeUnverified")
        layout.addWidget(badge)

        style_zh = STYLE_LABELS_ZH.get(img.style, "其他")
        res_str = f"{img.width}×{img.height}" if img.width and img.height else img.file_format.upper()
        meta = QLabel(f"來源：{img.source_id}｜風格：{style_zh}｜{res_str}")
        meta.setObjectName("SubtitleLabel")
        layout.addWidget(meta)

        actions = QHBoxLayout()
        if img.is_downloadable:
            chk = QCheckBox("勾選打包")
            chk.setChecked(img.id in self._selected_ids)
            chk.stateChanged.connect(
                lambda state, iid=img.id: self._on_toggle_select(iid, state == Qt.CheckState.Checked.value)
            )
            actions.addWidget(chk)

            preview_btn = QPushButton("預覽 / 下載")
            preview_btn.setProperty("secondary", True)
            preview_btn.clicked.connect(lambda _checked=False, image=img: self._open_preview(image))
            actions.addWidget(preview_btn)
        else:
            open_btn = QPushButton("前往原網站下載")
            open_btn.clicked.connect(
                lambda _checked=False, url=img.source_page_url: QDesktopServices.openUrl(QUrl(url))
            )
            actions.addWidget(open_btn)

            preview_btn = QPushButton("預覽")
            preview_btn.setProperty("secondary", True)
            preview_btn.clicked.connect(lambda _checked=False, image=img: self._open_preview(image))
            actions.addWidget(preview_btn)

        add_lesson_btn = QPushButton("＋加入教案")
        add_lesson_btn.setProperty("secondary", True)
        add_lesson_btn.clicked.connect(
            lambda _checked=False, image=img: self.add_to_lesson_requested.emit(
                image, self._current_story.id if self._current_story else None
            )
        )
        layout.addLayout(actions)
        layout.addWidget(add_lesson_btn)
        return card

    def _on_thumb_loaded(self, image_id: str, local_path_str: str) -> None:
        path = Path(local_path_str)
        self._thumb_paths[image_id] = path
        label = self._thumb_labels.get(image_id)
        if not label:
            return
        pix = load_pixmap_safely(path, max_size=240)
        if pix:
            label.setPixmap(pix)

    def _on_toggle_select(self, image_id: str, checked: bool) -> None:
        if checked:
            self._selected_ids.add(image_id)
        else:
            self._selected_ids.discard(image_id)
        self._sync_batch_button()

    def _sync_batch_button(self) -> None:
        count = len(self._selected_ids)
        self.batch_btn.setText(f"批次打包下載 ZIP ({count})")
        self.batch_btn.setEnabled(count > 0)

    def _open_preview(self, img: ImageResult) -> None:
        dlg = PreviewDialog(
            image=img,
            local_preview_path=self._thumb_paths.get(img.id),
            download_service=self._download_service,
            favorite_service=self._favorite_service,
            story_id=self._current_story.id if self._current_story else None,
            parent=self,
        )
        dlg.exec()

    def _on_batch_download(self) -> None:
        selected = [img for img in self._all_results if img.id in self._selected_ids]
        if not selected or not self._current_story:
            return
        default_zip = f"{sanitize_filename(self._current_story.title_zh, 'bible_story')}.zip"
        zip_path, _ = QFileDialog.getSaveFileName(self, "儲存批次素材 ZIP", default_zip, "ZIP 壓縮檔 (*.zip)")
        if not zip_path:
            return
        self.batch_btn.setEnabled(False)
        self.status_banner.setText("正在打包下載圖片與 LICENSES.txt，請稍候...")
        self._zip_worker = BatchDownloadWorker(
            self._download_service,
            images=selected,
            zip_path=Path(zip_path),
            story_title_zh=self._current_story.title_zh,
            bible_reference=self._current_story.bible_reference,
            story_id=self._current_story.id,
        )
        self._zip_worker.completed.connect(self._on_zip_completed)
        self._zip_worker.failed.connect(self._on_zip_failed)
        self._zip_worker.start()

    def _on_zip_completed(self, zip_path: str, skipped: list) -> None:
        self._sync_batch_button()
        msg = f"批次壓縮檔已建立完成（含圖片、LICENSES.txt 與 README.txt）：\n{zip_path}"
        if skipped:
            msg += "\n\n以下項目略過：\n- " + "\n- ".join(skipped)
        self.status_banner.setText("批次 ZIP 下載完成！")
        QMessageBox.information(self, "打包完成", msg)

    def _on_zip_failed(self, err: str) -> None:
        self._sync_batch_button()
        QMessageBox.warning(self, "打包失敗", err)
