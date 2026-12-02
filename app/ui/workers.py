"""Background QThread workers so network search, thumbnails, and downloads never block the GUI."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QThread, Signal

from app.core.search_engine import SearchEngine, SearchReport
from app.database.models import ImageResult
from app.services.cache_service import CacheService
from app.services.download_service import DownloadService


class ImageSearchWorker(QThread):
    finished_search = Signal(object)  # SearchReport
    failed = Signal(str)

    def __init__(
        self,
        search_engine: SearchEngine,
        keywords: list[str],
        style_filter: str = "all",
        verify_licenses: bool = True,
    ) -> None:
        super().__init__()
        self._search_engine = search_engine
        self._keywords = keywords
        self._style_filter = style_filter
        self._verify_licenses = verify_licenses

    def run(self) -> None:
        try:
            report: SearchReport = self._search_engine.search_keywords(
                self._keywords,
                style_filter=self._style_filter,
                verify_licenses=self._verify_licenses,
            )
            self.finished_search.emit(report)
        except Exception as exc:
            self.failed.emit(f"搜尋時發生錯誤（請檢查網路連線）：{exc}")


class ThumbnailWorker(QThread):
    loaded = Signal(str, str)  # image_id, local_file_path

    def __init__(self, cache_service: CacheService, items: list[tuple[str, str]]) -> None:
        super().__init__()
        self._cache = cache_service
        self._items = items

    def run(self) -> None:
        for image_id, url in self._items:
            if self.isInterruptionRequested():
                break
            try:
                local_path = self._cache.get_or_fetch(url, timeout=8.0)
                self.loaded.emit(image_id, str(local_path))
            except Exception:
                continue


class BatchDownloadWorker(QThread):
    completed = Signal(str, list)  # zip_path, skipped_reasons
    failed = Signal(str)

    def __init__(
        self,
        download_service: DownloadService,
        images: list[ImageResult],
        zip_path: Path,
        story_title_zh: str,
        bible_reference: str,
        story_id: Optional[str] = None,
    ) -> None:
        super().__init__()
        self._service = download_service
        self._images = images
        self._zip_path = zip_path
        self._story_title_zh = story_title_zh
        self._bible_reference = bible_reference
        self._story_id = story_id

    def run(self) -> None:
        try:
            out_path, skipped = self._service.download_batch_zip(
                self._images,
                self._zip_path,
                story_title_zh=self._story_title_zh,
                bible_reference=self._bible_reference,
                story_id=self._story_id,
            )
            self.completed.emit(str(out_path), skipped)
        except Exception as exc:
            self.failed.emit(str(exc))
