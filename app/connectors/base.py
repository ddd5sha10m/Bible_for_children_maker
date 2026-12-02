"""Abstract connector interface for external free image libraries (Section 4.3)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from app.database.models import ImageResult


class ImageSourceConnector(ABC):
    """Unified interface that every image source connector must implement."""

    source_id: str = ""
    source_name: str = ""

    @abstractmethod
    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        """Search images by English keyword and optional filters."""

    @abstractmethod
    def get_details(self, image_id: str) -> Optional[ImageResult]:
        """Fetch full metadata for a single image."""

    @abstractmethod
    def verify_license(self, image: ImageResult) -> bool:
        """Verify license metadata against the original source page."""

    @abstractmethod
    def get_download_url(self, image: ImageResult) -> Optional[str]:
        """Return a verified, legal download URL or None."""
