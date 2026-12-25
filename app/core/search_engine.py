"""Multi-source parallel search orchestrator with keyword fallback, fault isolation, and Sprint 3 license verification."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError, as_completed
from dataclasses import dataclass, field
from typing import Optional

from app.config import DEFAULT_POLICY, ProductPolicy
from app.connectors.base import ImageSourceConnector
from app.core.license_engine import LicenseAuditResult, LicenseEngine
from app.database.models import ImageResult


@dataclass
class SearchReport:
    """Structured outcome of a parallel multi-source image search."""

    query_keyword: str
    keywords_used: list[str] = field(default_factory=list)
    results: list[ImageResult] = field(default_factory=list)
    rejected_results: list[ImageResult] = field(default_factory=list)
    audit_results: list[LicenseAuditResult] = field(default_factory=list)
    per_source_counts: dict[str, int] = field(default_factory=dict)
    source_errors: dict[str, str] = field(default_factory=dict)
    elapsed_ms: int = 0


class SearchEngine:
    """Queries multiple connectors concurrently with keyword fallback and isolated fault handling."""

    def __init__(
        self,
        connectors: list[ImageSourceConnector],
        license_engine: Optional[LicenseEngine] = None,
        policy: ProductPolicy = DEFAULT_POLICY,
    ) -> None:
        self._connectors = connectors
        self._license_engine = license_engine or LicenseEngine(policy)
        self._policy = policy

    def _run_single_keyword(
        self,
        keyword: str,
        style_filter: Optional[str],
        limit_per_source: int,
        all_keywords: Optional[list[str]] = None,
    ) -> tuple[list[ImageResult], dict[str, int], dict[str, str]]:
        raw_results: list[ImageResult] = []
        per_source_counts: dict[str, int] = {c.source_id: 0 for c in self._connectors}
        source_errors: dict[str, str] = {}

        pool = ThreadPoolExecutor(max_workers=max(len(self._connectors), 1))
        future_map = {
            pool.submit(
                conn.search,
                keyword,
                {
                    "style": style_filter,
                    "limit": limit_per_source,
                    "all_keywords": all_keywords or [keyword],
                },
            ): conn
            for conn in self._connectors
        }

        try:
            for future in as_completed(future_map, timeout=self._policy.source_timeout_seconds + 3.0):
                conn = future_map[future]
                try:
                    items = future.result()
                    per_source_counts[conn.source_id] = len(items)
                    raw_results.extend(items)
                except Exception as exc:
                    source_errors[conn.source_id] = str(exc)
        except FutureTimeoutError:
            for future, conn in future_map.items():
                if not future.done():
                    source_errors[conn.source_id] = "來源連線逾時"
                    future.cancel()
        finally:
            pool.shutdown(wait=False)

        return raw_results, per_source_counts, source_errors

    def search_keywords(
        self,
        keywords: list[str],
        style_filter: Optional[str] = None,
        limit_per_source: int = 15,
        min_target_results: int = 8,
        max_keyword_attempts: int = 3,
        verify_licenses: bool = False,
        verify_top_n: int = 12,
    ) -> SearchReport:
        """Search connectors in parallel, falling back to additional keywords when results are sparse."""
        started = time.monotonic()
        cleaned_keywords = [k.strip() for k in keywords if k and k.strip()]
        if not cleaned_keywords or not self._connectors:
            return SearchReport(query_keyword="")

        seen: set[str] = set()
        merged: list[ImageResult] = []
        total_counts: dict[str, int] = {c.source_id: 0 for c in self._connectors}
        last_errors: dict[str, str] = {}
        used_keywords: list[str] = []

        for kw in cleaned_keywords[:max_keyword_attempts]:
            used_keywords.append(kw)
            raw_items, counts, errors = self._run_single_keyword(
                kw, style_filter, limit_per_source, all_keywords=cleaned_keywords
            )
            for src, cnt in counts.items():
                total_counts[src] = total_counts.get(src, 0) + cnt
            last_errors.update(errors)

            for img in raw_items:
                is_link_only_storybook = (
                    img.source_id in {"freebibleimages", "church_scripture_stories"}
                    and not img.is_downloadable
                    and img.license_status == "unverified"
                )
                if not is_link_only_storybook and img.license_code not in self._policy.allowed_licenses:
                    continue
                if img.file_format.lower() == "svg" and not self._policy.allow_svg_download:
                    continue
                dedup_key = img.download_url or img.id
                if dedup_key in seen:
                    continue
                seen.add(dedup_key)
                if style_filter and style_filter != "all" and img.style != style_filter:
                    continue
                merged.append(img)

            if len(merged) >= min_target_results:
                break

        if self._policy.quality_first_ranking:
            merged.sort(key=lambda img: (-img.relevance_score, img.source_id, img.title))

        rejected: list[ImageResult] = []
        audit_results: list[LicenseAuditResult] = []
        if verify_licenses and merged:
            to_verify = merged[:verify_top_n]
            remaining = merged[verify_top_n:]
            need_check = [
                img for img in to_verify
                if not (img.source_id in {"freebibleimages", "church_scripture_stories"} and not img.is_downloadable)
            ]
            link_only = [
                img for img in to_verify
                if (img.source_id in {"freebibleimages", "church_scripture_stories"} and not img.is_downloadable)
            ]
            audit_results = self._license_engine.verify_batch(need_check)
            kept: list[ImageResult] = list(link_only)
            for audit in audit_results:
                if audit.status == "rejected":
                    rejected.append(audit.image)
                else:
                    kept.append(audit.image)
            # Prioritize verified (downloadable) items first, then link-only storybooks / unverified
            kept.sort(
                key=lambda img: (
                    0 if img.license_status == "verified" else 1,
                    -img.relevance_score,
                    img.title,
                )
            )
            merged = kept + remaining

        elapsed_ms = int((time.monotonic() - started) * 1000)
        return SearchReport(
            query_keyword=used_keywords[0],
            keywords_used=used_keywords,
            results=merged,
            rejected_results=rejected,
            audit_results=audit_results,
            per_source_counts=total_counts,
            source_errors=last_errors,
            elapsed_ms=elapsed_ms,
        )
