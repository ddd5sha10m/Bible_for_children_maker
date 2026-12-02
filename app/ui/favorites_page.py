"""Favorites page: view, open source, re-download, or remove locally saved images (Section 2.5)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.database.models import ImageResult
from app.services.download_service import DownloadService, sanitize_filename
from app.services.favorite_service import FavoriteService


class FavoritesPage(QWidget):
    def __init__(
        self,
        favorite_service: FavoriteService,
        download_service: DownloadService,
    ) -> None:
        super().__init__()
        self._favorite_service = favorite_service
        self._download_service = download_service
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("我的收藏素材")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("收藏資料儲存在本機 SQLite，關閉程式後仍會保留。")
        subtitle.setObjectName("SubtitleLabel")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.container = QWidget()
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setSpacing(10)
        scroll.setWidget(self.container)
        layout.addWidget(scroll, 1)

    def refresh(self) -> None:
        while self.list_layout.count():
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        favorites = self._favorite_service.list_favorites()
        if not favorites:
            empty = QLabel("目前還沒有收藏任何素材，搜尋故事後可在圖片預覽視窗點選「加入收藏」。")
            empty.setObjectName("SubtitleLabel")
            self.list_layout.addWidget(empty)
            self.list_layout.addStretch(1)
            return

        for img in favorites:
            self.list_layout.addWidget(self._create_row(img))
        self.list_layout.addStretch(1)

    def _create_row(self, img: ImageResult) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)

        info = QVBoxLayout()
        t = QLabel(img.title)
        t.setStyleSheet("font-weight: 700; font-size: 15px;")
        meta = QLabel(f"來源：{img.source_id}｜作者：{img.creator}｜授權：{img.license_code}（{img.license_status}）")
        meta.setObjectName("SubtitleLabel")
        info.addWidget(t)
        info.addWidget(meta)
        row.addLayout(info, 1)

        src_btn = QPushButton("開啟原始來源")
        src_btn.setProperty("secondary", True)
        src_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(img.source_page_url)))
        row.addWidget(src_btn)

        dl_btn = QPushButton("重新下載")
        dl_btn.setEnabled(img.is_downloadable)
        dl_btn.clicked.connect(lambda _checked=False, image=img: self._redownload(image))
        row.addWidget(dl_btn)

        rm_btn = QPushButton("移除收藏")
        rm_btn.setProperty("secondary", True)
        rm_btn.clicked.connect(lambda _checked=False, iid=img.id: self._remove(iid))
        row.addWidget(rm_btn)
        return card

    def _redownload(self, img: ImageResult) -> None:
        ext = (img.file_format or "jpg").lower().lstrip(".")
        path, _ = QFileDialog.getSaveFileName(self, "儲存收藏圖片", f"{sanitize_filename(img.title)}.{ext}")
        if not path:
            return
        try:
            saved = self._download_service.download_single(img, Path(path))
            QMessageBox.information(self, "下載完成", f"圖片已儲存至：\n{saved}")
        except Exception as exc:
            QMessageBox.warning(self, "下載失敗", str(exc))

    def _remove(self, image_id: str) -> None:
        self._favorite_service.remove(image_id)
        self.refresh()
