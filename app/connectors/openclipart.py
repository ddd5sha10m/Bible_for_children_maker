"""Openclipart JSON API connector (Sprint 2).

Openclipart releases works under CC0 1.0 Public Domain Dedication (SVG vector graphics).
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import fetch_json
from app.core.image_normalizer import classify_style, compute_relevance_score
from app.database.models import ImageResult

OPENCLIPART_API_URL = "https://openclipart.org/search/json/"
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"


class OpenclipartConnector(ImageSourceConnector):
    source_id = "openclipart"
    source_name = "Openclipart"

    def __init__(
        self,
        timeout: float = 8.0,
        fetcher: Callable[..., dict[str, Any]] = fetch_json,
    ) -> None:
        self._timeout = timeout
        self._fetcher = fetcher

    def _item_to_image_result(self, item: dict[str, Any], keyword: str) -> Optional[ImageResult]:
        svg_info = item.get("svg") or {}
        download_url = str(svg_info.get("url") or "").strip()
        preview_url = str(
            svg_info.get("png_thumb") or svg_info.get("png_full_lossy") or download_url
        ).strip()
        source_page_url = str(item.get("detail_link") or "").strip()
        if not download_url or not source_page_url:
            return None

        title = str(item.get("title") or "Untitled Clipart").strip()
        creator = str(item.get("uploader") or "Openclipart Contributor").strip()
        tags = [str(t) for t in (item.get("tags_array") or []) if t]
        style = classify_style(title, tags, file_format="svg")
        relevance = compute_relevance_score(
            keyword=keyword,
            title=title,
            tags=tags,
            has_download_url=True,
            file_format="svg",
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
            license_code="CC0",
            license_url=CC0_URL,
            style=style,
            file_format="svg",
            license_status="verified",
            is_downloadable=True,
            relevance_score=relevance,
        )

    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        filters = filters or {}
        limit = int(filters.get("limit", 20))
        params: dict[str, Any] = {
            "query": keyword,
            "amount": min(max(limit, 1), 20),
            "sort": "downloads",
        }
        data = self._fetcher(OPENCLIPART_API_URL, params=params, timeout=self._timeout)
        payload = data.get("payload") or []
        results: list[ImageResult] = []
        for item in payload:
            if isinstance(item, dict):
                normalized = self._item_to_image_result(item, keyword)
                if normalized is not None:
                    results.append(normalized)
        return results

    def get_details(self, image_id: str) -> Optional[ImageResult]:
        # Openclipart does not expose a separate JSON detail endpoint by ID
        return None

    def verify_license(self, image: ImageResult) -> bool:
        return image.license_code == "CC0" and "openclipart.org" in image.source_page_url

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return image.download_url if image.is_downloadable else None
