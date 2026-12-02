"""Local thumbnail cache service (Section 5.4)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable, Optional

from app.config import CACHE_DIR
from app.services.download_service import fetch_binary


class CacheService:
    """Caches preview thumbnails locally so repeated browsing stays fast."""

    def __init__(
        self,
        cache_dir: Path = CACHE_DIR,
        downloader: Callable[..., bytes] = fetch_binary,
    ) -> None:
        self._cache_dir = cache_dir
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._downloader = downloader

    def path_for_url(self, url: str, ext: str = ".img") -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
        return self._cache_dir / f"{digest}{ext}"

    def get(self, url: str, ext: str = ".img") -> Optional[Path]:
        path = self.path_for_url(url, ext)
        return path if path.exists() and path.stat().st_size > 0 else None

    def get_or_fetch(self, url: str, ext: str = ".img", timeout: float = 10.0) -> Path:
        existing = self.get(url, ext)
        if existing is not None:
            return existing
        data = self._downloader(url, timeout=timeout)
        path = self.path_for_url(url, ext)
        path.write_bytes(data)
        return path
