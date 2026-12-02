"""Openverse API connector (Sprint 2).

Uses the public Openverse v1 Images API filtered strictly to CC0 and Public Domain Mark (PDM).
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import fetch_json, strip_html
from app.core.image_normalizer import classify_style, compute_relevance_score, infer_file_format
from app.core.license_engine import normalize_license_code
from app.database.models import ImageResult

OPENVERSE_API_URL = "https://api.openverse.org/v1/images/"
ALLOWED_OPENVERSE_LICENSES = {"cc0", "pdm"}


class OpenverseConnector(ImageSourceConnector):
    source_id = "openverse"
    source_name = "Openverse"

    def __init__(
        self,
        timeout: float = 8.0,
        fetcher: Callable[..., dict[str, Any]] = fetch_json,
    ) -> None:
        self._timeout = timeout
        self._fetcher = fetcher

    def _to_image_result(self, item: dict[str, Any], keyword: str) -> Optional[ImageResult]:
        raw_license = str(item.get("license") or "").strip().lower()
        if raw_license not in ALLOWED_OPENVERSE_LICENSES:
            return None

        download_url = str(item.get("url") or "").strip()
        preview_url = str(item.get("thumbnail") or download_url).strip()
        source_page_url = str(item.get("foreign_landing_url") or "").strip()
        license_url = str(item.get("license_url") or "").strip()
        if not download_url or not source_page_url:
            return None

        title = strip_html(str(item.get("title") or "")) or "Untitled"
        creator = strip_html(str(item.get("creator") or "")) or "Unknown"
        tags = [str(t.get("name", "")) for t in (item.get("tags") or []) if isinstance(t, dict)]
        file_format = infer_file_format(download_url, str(item.get("filetype") or ""))
        width = item.get("width")
        height = item.get("height")
        style = classify_style(title, tags, file_format)
        relevance = compute_relevance_score(
            keyword=keyword,
            title=title,
            tags=tags,
            width=width,
            height=height,
            has_download_url=bool(download_url),
            file_format=file_format,
        )

        ext_id = str(item.get("id") or "")
        return ImageResult(
            id=f"{self.source_id}:{ext_id}",
            source_id=self.source_id,
            external_id=ext_id,
            title=title,
            creator=creator,
            preview_url=preview_url,
            download_url=download_url,
            source_page_url=source_page_url,
            license_code=normalize_license_code(raw_license),
            license_url=license_url,
            width=int(width) if isinstance(width, int) else None,
            height=int(height) if isinstance(height, int) else None,
            style=style,
            file_format=file_format,
            # Openverse aggregates third-party sources; keep unverified until Sprint 3 page check
            license_status="unverified",
            is_downloadable=False,
            relevance_score=relevance,
        )

    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        filters = filters or {}
        limit = int(filters.get("limit", 20))
        params: dict[str, Any] = {
            "q": keyword,
            "license": "cc0,pdm",
            "category": "illustration,digitized_artwork",
            "page_size": min(max(limit, 1), 20),
            "mature": "false",
        }
        data = self._fetcher(OPENVERSE_API_URL, params=params, timeout=self._timeout)
        results: list[ImageResult] = []
        for item in data.get("results") or []:
            if isinstance(item, dict):
                normalized = self._to_image_result(item, keyword)
                if normalized is not None:
                    results.append(normalized)
        return results

    def get_details(self, image_id: str) -> Optional[ImageResult]:
        ext_id = image_id.split(":", 1)[-1]
        data = self._fetcher(f"{OPENVERSE_API_URL}{ext_id}/", timeout=self._timeout)
        return self._to_image_result(data, keyword=str(data.get("title") or ""))

    def verify_license(self, image: ImageResult) -> bool:
        return (
            normalize_license_code(image.license_code) in {"CC0", "PDM"}
            and bool(image.license_url)
            and bool(image.source_page_url)
        )

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return image.download_url if image.is_downloadable else None
