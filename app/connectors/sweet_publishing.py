"""Sweet Publishing Children's Bible Illustrations connector (via Wikimedia Commons CC BY-SA 3.0).

Sweet Publishing / Distant Shores Media provides full-color children's Bible storybook
illustrations across Old and New Testament chapters under CC BY-SA 3.0.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import fetch_json, strip_html
from app.core.image_normalizer import infer_file_format
from app.database.models import ImageResult

WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"
CC_BY_SA_3_URL = "https://creativecommons.org/licenses/by-sa/3.0/"


class SweetPublishingConnector(ImageSourceConnector):
    source_id = "sweet_publishing"
    source_name = "Sweet Publishing 兒童聖經繪本"

    def __init__(
        self,
        timeout: float = 8.0,
        fetcher: Callable[..., dict[str, Any]] = fetch_json,
    ) -> None:
        self._timeout = timeout
        self._fetcher = fetcher

    def _page_to_image_result(self, page: dict[str, Any], keyword: str) -> Optional[ImageResult]:
        info_list = page.get("imageinfo") or []
        if not info_list:
            return None
        info = info_list[0]
        mime = str(info.get("mime") or "").lower()
        if mime not in {"image/jpeg", "image/png", "image/webp"}:
            return None

        raw_title = str(page.get("title") or "").removeprefix("File:")
        if "sweet" not in raw_title.lower():
            return None

        extmeta = info.get("extmetadata") or {}
        short_name = strip_html((extmeta.get("LicenseShortName") or {}).get("value", "")).lower()
        if "by-sa" not in short_name and "cc0" not in short_name and "public domain" not in short_name:
            return None

        download_url = str(info.get("url") or "").strip()
        preview_url = str(info.get("thumburl") or download_url).strip()
        source_page_url = str(info.get("descriptionurl") or "").strip()
        if not download_url or not source_page_url:
            return None

        license_url = strip_html((extmeta.get("LicenseUrl") or {}).get("value", "")) or CC_BY_SA_3_URL
        title = raw_title.rsplit(".", 1)[0].replace("_", " ").strip()
        creator = "Sweet Publishing / Distant Shores Media"
        file_format = infer_file_format(download_url, mime)
        width = info.get("width")
        height = info.get("height")

        ext_id = str(page.get("pageid") or raw_title)
        return ImageResult(
            id=f"{self.source_id}:{ext_id}",
            source_id=self.source_id,
            external_id=ext_id,
            title=title,
            creator=creator,
            preview_url=preview_url,
            download_url=download_url,
            source_page_url=source_page_url,
            license_code="CC BY-SA",
            license_url=license_url,
            width=int(width) if isinstance(width, int) else None,
            height=int(height) if isinstance(height, int) else None,
            style="cartoon",
            file_format=file_format,
            license_status="verified",
            is_downloadable=True,
            # High kid-friendly priority so colorful children's storybooks surface first
            relevance_score=94.0,
        )

    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        filters = filters or {}
        limit = int(filters.get("limit", 12))
        all_keywords = filters.get("all_keywords") or [keyword]
        # Prefer Bible book+chapter keyword (e.g., "Genesis 6", "1 Samuel 17", "John 6") for Sweet Publishing
        import re

        chapter_kw = next(
            (k for k in all_keywords if re.search(r"[A-Za-z]+\s+\d+$", str(k).strip())),
            keyword,
        )
        query = f'"Sweet Media" {chapter_kw}'
        params: dict[str, Any] = {
            "action": "query",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": query,
            "gsrlimit": min(max(limit, 1), 20),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 480,
            "format": "json",
        }
        data = self._fetcher(WIKIMEDIA_API_URL, params=params, timeout=self._timeout)
        pages = (data.get("query") or {}).get("pages") or {}
        results: list[ImageResult] = []
        for page in pages.values():
            if isinstance(page, dict):
                normalized = self._page_to_image_result(page, keyword)
                if normalized is not None:
                    results.append(normalized)
        return results

    def get_details(self, image_id: str) -> Optional[ImageResult]:
        return None

    def verify_license(self, image: ImageResult) -> bool:
        return image.license_code == "CC BY-SA" and bool(image.source_page_url)

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return image.download_url if image.is_downloadable else None
