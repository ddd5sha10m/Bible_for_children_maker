"""Strict 3-tier CC0 / Public Domain Mark (PDM) license verification engine (Sprint 3)."""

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
    "licensetpl_short",
    "public domain",
    "pd-old",
    "pd-us",
    "pd-art",
)

_DISALLOWED_PAGE_MARKERS = (
    "creativecommons.org/licenses/by-nc",
    "creativecommons.org/licenses/by-nd",
    "creativecommons.org/licenses/by-sa",
    "creativecommons.org/licenses/by/",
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
    if "cc0" in cleaned or "zero/1.0" in cleaned:
        return "CC0"
    if "public domain" in cleaned or "pdm" in cleaned or cleaned.startswith("pd-"):
        return "PDM"
    return raw_code.strip().upper()


def detect_page_license(html: str) -> tuple[Optional[str], str]:
    """Inspect original source page HTML for CC0, PDM, or conflicting license evidence.

    Returns:
        (detected_license_code_or_None, evidence_description)
    """
    if not html or not html.strip():
        return None, "原始頁面內容空白"

    lower = html.lower()

    # Check explicit CC0 first
    for marker in _CC0_PAGE_MARKERS:
        if marker in lower:
            return "CC0", f"原始頁面包含 CC0 標示 ({marker})"

    # Check explicit Public Domain / PDM markers
    for marker in _PDM_PAGE_MARKERS:
        if marker in lower:
            # Make sure a conflicting CC BY-NC / BY-ND isn't the sole license
            if "creativecommons.org/licenses/by-nc" in lower or "creativecommons.org/licenses/by-nd" in lower:
                return "CONFLICT", "原始頁面同時出現 Public Domain 與限制性 CC 授權，依嚴格策略排除"
            return "PDM", f"原始頁面包含 Public Domain 標示 ({marker})"

    # Check disallowed licenses
    for marker in _DISALLOWED_PAGE_MARKERS:
        if marker in lower:
            return "DISALLOWED", f"原始頁面為非允許授權 ({marker})"

    return None, "原始頁面未找到明確 CC0 / Public Domain 授權證據"


class LicenseEngine:
    """Enforces the 3-tier strict license verification policy (Section 4.2 & 4.4)."""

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
        """Evaluate an ImageResult given API metadata and an already-extracted source page license.

        Tier 1: API license code must be CC0 or PDM.
        Tier 2: Source page license must match CC0 or PDM (and not conflict with disallowed terms).
        Tier 3: Missing evidence, unknown license, or conflicts -> unverified or rejected.
        """
        api_code = normalize_license_code(image.license_code)
        image.license_code = api_code

        if image.file_format.lower() == "svg" and not self._policy.allow_svg_download:
            image.license_status = "rejected"
            image.is_downloadable = False
            return image

        # Tier 1: Reject explicitly disallowed licenses (CC BY, CC BY-SA, CC BY-NC, etc.)
        if api_code not in self._policy.allowed_licenses:
            image.license_status = "rejected" if api_code != "UNKNOWN" else "unverified"
            image.is_downloadable = False
            return image

        # Must have verifiable source page, license URL, and download URL
        if not image.source_page_url or not image.license_url or not image.download_url:
            image.license_status = "unverified"
            image.is_downloadable = False
            return image

        # Tier 2: Cross-check original source page license
        if source_page_license is None:
            image.license_status = "unverified"
            image.is_downloadable = False
            return image

        page_code = normalize_license_code(source_page_license)
        if page_code not in self._policy.allowed_licenses:
            image.license_status = "rejected"
            image.is_downloadable = False
            return image

        # Allow CC0 <-> PDM compatibility only if both are strictly in allowed_licenses,
        # except when caller explicitly requires exact match (both CC0 and PDM are public-domain equivalents).
        if page_code != api_code:
            # Spec Section 4.2: CC0 and PDM are distinct tools; if page contradicts API, flag rejected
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

        # Tier 1 fast-fail
        if api_code not in self._policy.allowed_licenses:
            image.license_status = "rejected" if api_code != "UNKNOWN" else "unverified"
            image.is_downloadable = False
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=None,
                status=image.license_status,
                evidence=f"API 授權 ({api_code}) 不符合嚴格 CC0 / PDM 政策",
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

        # Wikimedia Commons extmetadata is extracted directly from Commons page license templates;
        # still allow live page fetch if desired, or verify directly if already from Wikimedia API.
        if image.source_id == "wikimedia" and image.license_status == "verified" and image.is_downloadable:
            image.verified_at = datetime.now(timezone.utc)
            return LicenseAuditResult(
                image=image,
                api_license=api_code,
                page_license=api_code,
                status="verified",
                evidence="Wikimedia Commons 檔案頁機器可讀授權模板 (extmetadata) 驗證通過",
            )

        # Tier 2: Fetch original source page HTML and detect license evidence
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

        # Both API and original page confirm CC0 or PDM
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
