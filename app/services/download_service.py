"""Download service: verified single-file download, batch ZIP packaging, and LICENSES.txt generation."""

from __future__ import annotations

import re
import sqlite3
import ssl
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Optional

from app.config import DEFAULT_POLICY, ProductPolicy
from app.connectors.http_client import USER_AGENT
from app.database.models import ImageResult

_UNSAFE_FILENAME_RE = re.compile(r'[\\/:*?"<>|]+')


def sanitize_filename(name: str, fallback: str = "story") -> str:
    cleaned = _UNSAFE_FILENAME_RE.sub("_", (name or "").strip()).strip(". ")
    return cleaned[:60] or fallback


def fetch_binary(url: str, timeout: float = 15.0) -> bytes:
    """Download raw image bytes from a verified URL."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    context = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
        return resp.read()


def format_license_entry(image: ImageResult, saved_filename: str) -> str:
    """Format a single image's attribution & provenance record for LICENSES.txt (Section 2.4)."""
    extra_note = ""
    if image.license_code == "CC BY-SA":
        extra_note = (
            f"署名提醒（CC BY-SA）：使用於教材或簡報時，請標示作者「{image.creator or 'Unknown'}」"
            "並保留授權連結，衍生作品亦請採相同授權分享。\n"
        )
    return (
        f"檔案名稱：{saved_filename}\n"
        f"原始名稱：{image.title}\n"
        f"作者：{image.creator or 'Unknown'}\n"
        f"原始來源：{image.source_id}\n"
        f"授權類型：{image.license_code}\n"
        f"授權網址：{image.license_url}\n"
        f"原始頁面：{image.source_page_url}\n"
        f"原始圖片網址：{image.download_url}\n"
        f"{extra_note}"
    )


def generate_licenses_text(entries: list[tuple[ImageResult, str]]) -> str:
    """Build LICENSES.txt content for a batch ZIP export."""
    header = (
        "Bible Story Finder — 素材授權紀錄 (LICENSES.txt)\n"
        "本壓縮檔內所有圖片皆經過開放授權（CC0 / PDM / CC BY-SA）篩選與驗證。\n"
        "若含 CC BY-SA 兒童繪本素材，請依下方紀錄標示作者與來源。\n"
        "============================================================\n\n"
    )
    body = "\n------------------------------------------------------------\n\n".join(
        format_license_entry(img, fname) for img, fname in entries
    )
    return header + body + "\n"


class DownloadService:
    """Handles verified single-file and batch ZIP downloads (Section 2.4 & AC-006~AC-010)."""

    def __init__(
        self,
        conn: Optional[sqlite3.Connection] = None,
        policy: ProductPolicy = DEFAULT_POLICY,
        downloader: Callable[..., bytes] = fetch_binary,
    ) -> None:
        self._conn = conn
        self._policy = policy
        self._downloader = downloader

    def ensure_downloadable(self, image: ImageResult) -> None:
        if not image.is_downloadable or image.license_status != "verified":
            raise PermissionError(
                f"圖片「{image.title}」尚未通過嚴格授權驗證（狀態：{image.license_status}），不提供程式內下載。"
            )
        if image.file_format.lower() == "svg" and not self._policy.allow_svg_download:
            raise PermissionError("目前設定不允許下載 SVG 格式檔案。")

    def build_readme_text(self, story_title_zh: str, bible_reference: str, count: int) -> str:
        return (
            f"故事名稱：{story_title_zh}\n"
            f"經文範圍：{bible_reference}\n"
            f"素材數量：{count} 張\n\n"
            "使用提醒：\n"
            "- 請參閱同目錄下的 LICENSES.txt 以確認每張圖片的原始來源與授權資訊。\n"
            "- 若包含 SVG 向量圖檔，可直接於簡報或向量編輯工具放大使用。\n"
        )

    def _record_download(
        self,
        file_path: Path,
        download_type: str,
        image_id: Optional[str] = None,
        story_id: Optional[str] = None,
    ) -> None:
        if self._conn is None:
            return
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO downloads (image_id, story_id, file_path, download_type)
                VALUES (?, ?, ?, ?)
                """,
                (image_id, story_id, str(file_path), download_type),
            )

    def download_single(
        self,
        image: ImageResult,
        target_path: Path,
        story_id: Optional[str] = None,
    ) -> Path:
        """Download a single verified image to target_path (AC-008)."""
        self.ensure_downloadable(image)
        data = self._downloader(image.download_url)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)
        if self._conn is not None:
            from app.database.repositories import ImageRepository

            ImageRepository(self._conn).upsert_image(image)
        self._record_download(target_path, "single", image_id=image.id, story_id=story_id)
        return target_path

    def download_batch_zip(
        self,
        images: list[ImageResult],
        zip_path: Path,
        story_title_zh: str,
        bible_reference: str = "",
        story_id: Optional[str] = None,
    ) -> tuple[Path, list[str]]:
        """Download multiple verified images into a structured ZIP with LICENSES.txt & README.txt (AC-009, AC-010).

        Returns:
            (zip_path, list_of_failed_image_titles)
        """
        if not images:
            raise ValueError("請至少勾選一張已驗證的圖片進行批次下載。")

        verified_images = []
        skipped: list[str] = []
        for img in images:
            try:
                self.ensure_downloadable(img)
                verified_images.append(img)
            except PermissionError:
                skipped.append(f"{img.title}（未通過授權驗證）")

        if not verified_images:
            raise PermissionError("勾選的圖片皆未通過嚴格授權驗證，無法建立下載壓縮檔。")

        downloaded: list[tuple[ImageResult, str, bytes]] = []
        folder_name = sanitize_filename(story_title_zh, fallback="bible_story")

        def _fetch_one(idx: int, img: ImageResult) -> tuple[int, ImageResult, str, bytes]:
            ext = (img.file_format or "jpg").lower().lstrip(".")
            filename = f"{folder_name}_{idx:03d}.{ext}"
            raw = self._downloader(img.download_url)
            return idx, img, filename, raw

        workers = min(self._policy.max_concurrent_downloads, len(verified_images))
        temp_results: list[tuple[int, ImageResult, str, bytes]] = []
        with ThreadPoolExecutor(max_workers=max(workers, 1)) as pool:
            future_map = {
                pool.submit(_fetch_one, i, img): img
                for i, img in enumerate(verified_images, 1)
            }
            for future in as_completed(future_map):
                img = future_map[future]
                try:
                    temp_results.append(future.result())
                except Exception as exc:
                    skipped.append(f"{img.title}（下載失敗：{exc}）")

        if not temp_results:
            raise RuntimeError("所有勾選圖片皆下載失敗，請檢查網路連線後重試。")

        temp_results.sort(key=lambda item: item[0])
        for _, img, fname, raw in temp_results:
            downloaded.append((img, fname, raw))

        zip_path.parent.mkdir(parents=True, exist_ok=True)
        license_entries = [(img, fname) for img, fname, _ in downloaded]
        licenses_txt = generate_licenses_text(license_entries)
        readme_txt = self.build_readme_text(story_title_zh, bible_reference, len(downloaded))

        with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for _, fname, raw in downloaded:
                zf.writestr(f"{folder_name}/images/{fname}", raw)
            zf.writestr(f"{folder_name}/LICENSES.txt", licenses_txt.encode("utf-8"))
            zf.writestr(f"{folder_name}/README.txt", readme_txt.encode("utf-8"))

        self._record_download(zip_path, "batch_zip", story_id=story_id)
        return zip_path, skipped
