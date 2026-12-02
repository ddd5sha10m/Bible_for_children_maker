"""Image preview dialog with safe SVG-to-PNG rendering, license info, and single download (Section 2.4 & 9B)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.core.image_normalizer import STYLE_LABELS_ZH
from app.database.models import ImageResult
from app.services.download_service import DownloadService, sanitize_filename
from app.services.favorite_service import FavoriteService


def load_pixmap_safely(image_path: Path, max_size: int = 520) -> Optional[QPixmap]:
    """Load raster images directly or render SVG safely into an offscreen QImage/QPixmap."""
    if not image_path.exists():
        return None
    if image_path.suffix.lower() == ".svg":
        try:
            from PySide6.QtSvg import QSvgRenderer

            renderer = QSvgRenderer(str(image_path))
            if not renderer.isValid():
                return None
            img = QImage(max_size, max_size, QImage.Format.Format_ARGB32)
            img.fill(Qt.GlobalColor.transparent)
            painter = QPainter(img)
            renderer.render(painter)
            painter.end()
            return QPixmap.fromImage(img)
        except Exception:
            return None

    pix = QPixmap(str(image_path))
    if pix.isNull():
        return None
    return pix.scaled(
        max_size,
        max_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class PreviewDialog(QDialog):
    def __init__(
        self,
        image: ImageResult,
        local_preview_path: Optional[Path],
        download_service: DownloadService,
        favorite_service: FavoriteService,
        story_id: Optional[str] = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._image = image
        self._download_service = download_service
        self._favorite_service = favorite_service
        self._story_id = story_id
        self.setWindowTitle(f"素材預覽 — {image.title[:40]}")
        self.resize(640, 680)
        self._build_ui(local_preview_path)

    def _build_ui(self, local_preview_path: Optional[Path]) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        self.preview_label = QLabel("載入預覽圖中...")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumHeight(340)
        self.preview_label.setStyleSheet("background: #F0ECE6; border-radius: 10px;")
        if local_preview_path:
            pix = load_pixmap_safely(local_preview_path, max_size=540)
            if pix:
                self.preview_label.setPixmap(pix)
            else:
                self.preview_label.setText("無法顯示此圖片預覽，請點選「開啟原始頁面」檢視。")
        layout.addWidget(self.preview_label, 1)

        title_lbl = QLabel(self._image.title)
        title_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        title_lbl.setWordWrap(True)
        layout.addWidget(title_lbl)

        style_zh = STYLE_LABELS_ZH.get(self._image.style, "其他")
        res_text = f"{self._image.width} × {self._image.height}" if self._image.width and self._image.height else "未提供"
        status_text = "已通過三層授權驗證（可下載）" if self._image.is_downloadable else "授權證據不足（僅顯示原始來源，不提供下載）"

        meta = QLabel(
            f"來源：{self._image.source_id}｜作者：{self._image.creator or 'Unknown'}\n"
            f"授權：{self._image.license_code}（{status_text}）\n"
            f"風格：{style_zh}｜格式：{self._image.file_format.upper()}｜解析度：{res_text}"
        )
        meta.setObjectName("SubtitleLabel")
        meta.setWordWrap(True)
        layout.addWidget(meta)

        btn_row = QHBoxLayout()
        self.fav_btn = QPushButton()
        self.fav_btn.setProperty("secondary", True)
        self._sync_fav_label()
        self.fav_btn.clicked.connect(self._toggle_favorite)

        source_btn = QPushButton("開啟原始頁面")
        source_btn.setProperty("secondary", True)
        source_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(self._image.source_page_url))
        )

        self.download_btn = QPushButton("下載這張圖片")
        self.download_btn.setEnabled(self._image.is_downloadable)
        self.download_btn.clicked.connect(self._on_download)

        btn_row.addWidget(self.fav_btn)
        btn_row.addWidget(source_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.download_btn)
        layout.addLayout(btn_row)

    def _sync_fav_label(self) -> None:
        is_fav = self._favorite_service.is_favorite(self._image.id)
        self.fav_btn.setText("★ 已收藏（點擊移除）" if is_fav else "☆ 加入收藏")

    def _toggle_favorite(self) -> None:
        if self._favorite_service.is_favorite(self._image.id):
            self._favorite_service.remove(self._image.id)
        else:
            self._favorite_service.add(self._image)
        self._sync_fav_label()

    def _on_download(self) -> None:
        ext = (self._image.file_format or "jpg").lower().lstrip(".")
        default_name = f"{sanitize_filename(self._image.title, 'bible_image')}.{ext}"
        file_path, _ = QFileDialog.getSaveFileName(self, "選擇儲存位置", default_name)
        if not file_path:
            return
        try:
            saved = self._download_service.download_single(
                self._image, Path(file_path), story_id=self._story_id
            )
            QMessageBox.information(self, "下載完成", f"圖片已儲存至：\n{saved}")
        except Exception as exc:
            QMessageBox.warning(self, "下載失敗", str(exc))
