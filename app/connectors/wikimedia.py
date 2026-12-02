"""Wikimedia Commons MediaWiki API connector (Sprint 2).

Queries File namespace (ns=6) with imageinfo & machine-readable extmetadata,
strictly filtering for CC0 and Public Domain works.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import fetch_json, strip_html
from app.core.image_normalizer import classify_style, compute_relevance_score, infer_file_format
from app.database.models import ImageResult

WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"
SUPPORTED_MIMES = {"image/jpeg", "image/png", "image/svg+xml", "image/webp"}
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
PDM_URL = "https://creativecommons.org/publicdomain/mark/1.0/"
CC_BY_SA_URL = "https://creativecommons.org/licenses/by-sa/4.0/"


def _parse_wikimedia_license(extmeta: dict[str, Any]) -> tuple[str, str]:
    """Return (normalized_code, license_url) or ('REJECTED', '') if not CC0/PDM/CC BY-SA."""
    short_name = strip_html((extmeta.get("LicenseShortName") or {}).get("value", "")).lower()
    license_key = strip_html((extmeta.get("License") or {}).get("value", "")).lower()
    license_url = strip_html((extmeta.get("LicenseUrl") or {}).get("value", ""))
    combined = f"{short_name} {license_key}"

    if "by-nc" in combined or "by-nd" in combined:
        return "REJECTED", license_url
    if "cc0" in combined or "cc-zero" in combined:
        return "CC0", license_url or CC0_URL
    if "by-sa" in combined or "attribution-sharealike" in combined:
        return "CC BY-SA", license_url or CC_BY_SA_URL
    if "public domain" in combined or combined.startswith("pd") or " pd-" in combined or "pdm" in combined:
        return "PDM", license_url or PDM_URL
    return "REJECTED", license_url


class WikimediaConnector(ImageSourceConnector):
    source_id = "wikimedia"
    source_name = "Wikimedia Commons"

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
        if mime not in SUPPORTED_MIMES:
            return None

        extmeta = info.get("extmetadata") or {}
        license_code, license_url = _parse_wikimedia_license(extmeta)
        if license_code not in {"CC0", "PDM", "CC BY-SA"}:
            return None

        download_url = str(info.get("url") or "").strip()
        preview_url = str(info.get("thumburl") or download_url).strip()
        source_page_url = str(info.get("descriptionurl") or "").strip()
        if not download_url or not source_page_url:
            return None

        raw_title = str(page.get("title") or "").removeprefix("File:")
        object_name = strip_html((extmeta.get("ObjectName") or {}).get("value", ""))
        title = object_name or raw_title.rsplit(".", 1)[0].replace("_", " ").strip()
        creator = strip_html((extmeta.get("Artist") or {}).get("value", "")) or "Unknown"
        description = strip_html((extmeta.get("ImageDescription") or {}).get("value", ""))
        categories_raw = strip_html((extmeta.get("Categories") or {}).get("value", ""))
        tags = [c.strip() for c in categories_raw.split("|") if c.strip()]
        if description:
            tags.append(description[:200])

        file_format = infer_file_format(download_url, mime)
        width = info.get("width")
        height = info.get("height")
        style = classify_style(title, tags, file_format)
        relevance = compute_relevance_score(
            keyword=keyword,
            title=f"{title} {raw_title}",
            tags=tags,
            width=width,
            height=height,
            has_download_url=bool(download_url),
            file_format=file_format,
        )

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
            license_code=license_code,
            license_url=license_url,
            width=int(width) if isinstance(width, int) else None,
            height=int(height) if isinstance(height, int) else None,
            style=style,
            file_format=file_format,
            # Wikimedia extmetadata comes directly from the file's Commons page templates
            license_status="verified",
            is_downloadable=True,
            relevance_score=relevance,
        )

    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        filters = filters or {}
        limit = int(filters.get("limit", 20))
        params: dict[str, Any] = {
            "action": "query",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": keyword,
            "gsrlimit": min(max(limit, 1), 30),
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
        ext_id = image_id.split(":", 1)[-1]
        params: dict[str, Any] = {
            "action": "query",
            "pageids": ext_id,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 480,
            "format": "json",
        }
        data = self._fetcher(WIKIMEDIA_API_URL, params=params, timeout=self._timeout)
        pages = (data.get("query") or {}).get("pages") or {}
        for page in pages.values():
            if isinstance(page, dict):
                return self._page_to_image_result(page, keyword="")
        return None

    def verify_license(self, image: ImageResult) -> bool:
        return image.license_code in {"CC0", "PDM"} and bool(image.source_page_url)

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return image.download_url if image.is_downloadable else None
