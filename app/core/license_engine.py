"""Strict 3-tier open-license verification engine (CC0 / PDM / CC BY-SA for children's storybooks)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional

from app.config import DEFAULT_POLICY, ProductPolicy
from app.connectors.http_client import ConnectorNetworkError, fetch_text
from app.database.models import ImageResult

NORMALIZED_LICENSE_MAP = {
    "cc0": "CC0",
    "cc0-1.0": "CC0",
    "cc0 1.0": "CC0",
    "publicdomain/zero/1.0": "CC0",
    "pdm": "PDM",
    "public domain": "PDM",
    "public-domain": "PDM",
    "public domain mark": "PDM",
    "pd": "PDM",
    "by-sa": "CC BY-SA",
    "cc-by-sa": "CC BY-SA",
    "cc by-sa": "CC BY-SA",
    "cc by-sa 3.0": "CC BY-SA",
    "cc by-sa 4.0": "CC BY-SA",
    "cc-by-sa-3.0": "CC BY-SA",
    "cc-by-sa-4.0": "CC BY-SA",
}

_CC0_PAGE_MARKERS = (
    "creativecommons.org/publicdomain/zero/1.0",
    "cc0 1.0 universal",
    "cc0 1.0",
    "creative commons zero",
    "public domain dedication",
)

_PDM_PAGE_MARKERS = (
    "creativecommons.org/publicdomain/mark/1.0",
    "public domain mark",
    "this work is in the public domain",
    "no known copyright restrictions",
    "public domain",
    "pd-old",
    "pd-us",
    "pd-art",
)

_CC_BY_SA_PAGE_MARKERS = (
    "creativecommons.org/licenses/by-sa/",
    "attribution-sharealike",
    "cc by-sa 4.0",
    "cc by-sa 3.0",
    "cc-by-sa",
)

_DISALLOWED_PAGE_MARKERS = (
    "creativecommons.org/licenses/by-nc",
    "creativecommons.org/licenses/by-nd",
    "all rights reserved",
)


@dataclass
class LicenseAuditResult:
    """Detailed outcome of a 3-tier license verification check."""

    image: ImageResult
    api_license: str
    page_license: Optional[str]
    status: str  # "verified" | "unverified" | "rejected"
    evidence: str


def normalize_license_code(raw_code: Optional[str]) -> str:
    if not raw_code:
        return "UNKNOWN"
    cleaned = raw_code.strip().lower()
    if cleaned in NORMALIZED_LICENSE_MAP:
        return NORMALIZED_LICENSE_MAP[cleaned]
    if "by-nc" in cleaned or "by-nd" in cleaned:
        return raw_code.strip().upper()
    if "cc0" in cleaned or "zero/1.0" in cleaned:
        return "CC0"
    if "by-sa" in cleaned or "attribution-sharealike" in cleaned:
        return "CC BY-SA"
    if "public domain" in cleaned or "pdm" in cleaned or cleaned.startswith("pd-"):
        return "PDM"
    return raw_code.strip().upper()


def detect_page_license(html: str) -> tuple[Optional[str], str]:
    """Inspect original source page HTML for CC0, PDM, CC BY-SA, or disallowed license evidence."""
    if not html or not html.strip():
        return None, "原始頁面內容空白"

    lower = html.lower()

    # Check disallowed non-commercial / no-derivatives / all-rights-reserved first
    for marker in _DISALLOWED_PAGE_MARKERS:
        if marker in lower:
            return "DISALLOWED", f"原始頁面包含非允許授權 ({marker})"

    for marker in _CC0_PAGE_MARKERS:
        if marker in lower:
            return "CC0", f"原始頁面包含 CC0 標示 ({marker})"

    for marker in _CC_BY_SA_PAGE_MARKERS:
        if marker in lower:
            return "CC BY-SA", f"原始頁面包含 CC BY-SA 授權標示 ({marker})"

    for marker in _PDM_PAGE_MARKERS:
        if marker in lower:
            return "PDM", f"原始頁面包含 Public Domain 標示 ({marker})"

    return None, "原始頁面未找到明確 CC0 / Public Domain / CC BY-SA 授權證據"


class LicenseEngine:
    """Enforces the 3-tier strict open-license verification policy."""

    def __init__(
        self,
        policy: ProductPolicy = DEFAULT_POLICY,
        page_fetcher: Callable[..., str] = fetch_text,
    ) -> None:
        self._policy = policy
        self._page_fetcher = page_fetcher

    def evaluate(
        self,
        image: ImageResult,
        source_page_license: Optional[str] = None,
    ) -> ImageResult:
        """Evaluate an ImageResult against Tier 1 + Tier 2 + Tier 3 license rules."""
        api_code = normalize_license_code(image.license_code)
        image.license_code = api_code

        if image.file_format.lower() == "svg" and not self._policy.allow_svg_download:
            image.license_status = "rejected"
            image.is_downloadable = False
            return image

        if api_code not in self._policy.allowed_licenses:
            image.license_status = "rejected" if api_code != "UNKNOWN" else "unverified"
            image.is_downloadable = False
            return image

        if not image.source_page_url or not image.license_url or not image.download_url:
            image.license_status = "unverified"
            image.is_downloadable = False
            return image

        if source_page_license is None:
            image.license_status = "unverified"
            image.is_downloadable = False
            return image

        page_code = normalize_license_code(source_page_license)
        if page_code not in self._policy.allowed_licenses or page_code != api_code:
            image.license_status = "rejected"
            image.is_downloadable = False
            return image

        image.license_status = "verified"
        image.is_downloadable = True
        image.verified_at = datetime.now(timezone.utc)
        return image

    def verify_live(self, image: ImageResult, timeout: float = 6.0) -> LicenseAuditResult:
        """Run full 3-tier verification including fetching the original source page."""
        api_code = normalize_license_code(image.license_code)
        image.license_code = api_code

        if api_code not in self._policy.allowed_licenses:
            image.license_status = "rejected" if api_code != "UNKNOWN" else "unverified"
            image.is_downloadable = False
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=None,
                status=image.license_status,
                evidence=f"API 授權 ({api_code}) 不符合允許清單 {self._policy.allowed_licenses}",
            )

        if not image.source_page_url or not image.license_url or not image.download_url:
            image.license_status = "unverified"
            image.is_downloadable = False
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=None,
                status="unverified",
                evidence="缺少原始頁面、授權網址或下載連結",
            )

        # Sources whose connectors already verified machine-readable / live page license templates
        if (
            image.source_id in {"wikimedia", "sweet_publishing", "freebibleimages"}
            and image.license_status == "verified"
            and image.is_downloadable
        ):
            image.verified_at = datetime.now(timezone.utc)
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=api_code,
                status="verified",
                evidence=f"{image.source_id} 原始來源頁授權模板驗證通過 ({api_code})",
            )

        try:
            html = self._page_fetcher(image.source_page_url, timeout=timeout)
        except (ConnectorNetworkError, Exception) as exc:
            image.license_status = "unverified"
            image.is_downloadable = False
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=None,
                status="unverified",
                evidence=f"無法連線檢查原始頁面：{exc}",
            )

        detected, evidence = detect_page_license(html)
        if detected is None:
            image.license_status = "unverified"
            image.is_downloadable = False
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=None,
                status="unverified",
                evidence=evidence,
            )

        if detected in {"DISALLOWED", "CONFLICT"}:
            image.license_status = "rejected"
            image.is_downloadable = False
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=detected,
                status="rejected",
                evidence=evidence,
            )

        if detected in self._policy.allowed_licenses:
            image.license_status = "verified"
            image.is_downloadable = True
            image.verified_at = datetime.now(timezone.utc)
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=detected,
                status="verified",
                evidence=evidence,
            )

        image.license_status = "rejected"
        image.is_downloadable = False
        return LicenseAuditResult(
            image=image,
            api_license=api_code,
            page_license=detected,
            status="rejected",
            evidence=f"授權不一致：API={api_code}, Page={detected}",
        )

    def verify_batch(
        self,
        images: list[ImageResult],
        max_workers: int = 5,
        timeout: float = 6.0,
    ) -> list[LicenseAuditResult]:
        """Verify multiple images concurrently while preserving input order."""
        if not images:
            return []
        results_by_idx: dict[int, LicenseAuditResult] = {}
        with ThreadPoolExecutor(max_workers=min(max_workers, len(images))) as pool:
            future_map = {
                pool.submit(self.verify_live, img, timeout): idx
                for idx, img in enumerate(images)
            }
            for future in as_completed(future_map):
                idx = future_map[future]
                results_by_idx[idx] = future.result()
        return [results_by_idx[i] for i in range(len(images))]
