"""Unit tests for Sprint 4: single download, batch ZIP + LICENSES.txt, favorites persistence, and cache (AC-006~AC-011)."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from app.database.db import Database
from app.database.models import ImageResult
from app.services.cache_service import CacheService
from app.services.download_service import DownloadService, generate_licenses_text
from app.services.favorite_service import FavoriteService


def _verified_image(idx: int = 1, fmt: str = "jpg") -> ImageResult:
    return ImageResult(
        id=f"wikimedia:img_{idx}",
        source_id="wikimedia",
        external_id=f"img_{idx}",
        title=f"Feeding the 5000 Illustration {idx}",
        creator="Public Artist",
        preview_url=f"mock://preview/{idx}.{fmt}",
        download_url=f"mock://download/{idx}.{fmt}",
        source_page_url=f"mock://source/{idx}",
        license_code="CC0",
        license_url="mock://license/cc0",
        file_format=fmt,
        license_status="verified",
        is_downloadable=True,
    )


class TestDownloadFavoritesAndCache(unittest.TestCase):
    def test_ac006_unverified_image_cannot_be_downloaded(self) -> None:
        service = DownloadService(downloader=lambda url, timeout=15.0: b"fake")
        img = ImageResult(
            id="img_unverified",
            source_id="openverse",
            external_id="123",
            title="Test",
            creator="Author",
            preview_url="mock://preview/test.png",
            download_url="mock://download/test.svg",
            source_page_url="mock://source/123",
            license_code="CC0",
            license_url="mock://license/cc0",
            license_status="unverified",
            is_downloadable=False,
        )
        with self.assertRaises(PermissionError):
            service.ensure_downloadable(img)

    def test_ac008_single_download_and_sqlite_log(self) -> None:
        db = Database(":memory:")
        db.initialize()
        service = DownloadService(conn=db.conn, downloader=lambda url, timeout=15.0: b"JPEGDATA")
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "feeding_001.jpg"
            saved = service.download_single(_verified_image(1), out_file)
            self.assertTrue(saved.exists())
            self.assertEqual(saved.read_bytes(), b"JPEGDATA")
            row = db.conn.execute("SELECT download_type FROM downloads").fetchone()
            self.assertEqual(row["download_type"], "single")
        db.close()

    def test_ac009_ac010_batch_zip_structure_and_licenses_txt(self) -> None:
        db = Database(":memory:")
        db.initialize()
        service = DownloadService(conn=db.conn, downloader=lambda url, timeout=15.0: b"<svg/>")
        images = [_verified_image(1, "jpg"), _verified_image(2, "svg")]
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "五餅二魚.zip"
            created, skipped = service.download_batch_zip(
                images,
                zip_path,
                story_title_zh="五餅二魚",
                bible_reference="約翰福音 6:1–14",
            )
            self.assertEqual(skipped, [])
            self.assertTrue(created.exists())
            with zipfile.ZipFile(created, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("五餅二魚/images/五餅二魚_001.jpg", names)
                self.assertIn("五餅二魚/images/五餅二魚_002.svg", names)
                self.assertIn("五餅二魚/LICENSES.txt", names)
                self.assertIn("五餅二魚/README.txt", names)
                licenses_text = zf.read("五餅二魚/LICENSES.txt").decode("utf-8")
                self.assertIn("Feeding the 5000 Illustration 1", licenses_text)
                self.assertIn("Feeding the 5000 Illustration 2", licenses_text)
                self.assertIn("CC0", licenses_text)
                self.assertIn("mock://download/2.svg", licenses_text)
        db.close()

    def test_ac011_favorites_persist_across_reopen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "test.db"
            db1 = Database(db_file)
            db1.initialize()
            fav1 = FavoriteService(db1.conn)
            img = _verified_image(1)
            fav1.add(img)
            self.assertTrue(fav1.is_favorite(img.id))
            db1.close()

            # Reopen SQLite file to verify persistence after closing the app
            db2 = Database(db_file)
            db2.initialize()
            fav2 = FavoriteService(db2.conn)
            saved_list = fav2.list_favorites()
            self.assertEqual(len(saved_list), 1)
            self.assertEqual(saved_list[0].id, img.id)
            fav2.remove(img.id)
            self.assertFalse(fav2.is_favorite(img.id))
            db2.close()

    def test_thumbnail_cache_avoids_duplicate_fetches(self) -> None:
        calls = {"n": 0}

        def fake_dl(url: str, timeout: float = 10.0) -> bytes:
            calls["n"] += 1
            return b"THUMB"

        with tempfile.TemporaryDirectory() as tmp:
            cache = CacheService(cache_dir=Path(tmp), downloader=fake_dl)
            p1 = cache.get_or_fetch("mock://thumb/1.jpg")
            p2 = cache.get_or_fetch("mock://thumb/1.jpg")
            self.assertEqual(p1, p2)
            self.assertEqual(calls["n"], 1)

    def test_licenses_txt_contains_all_required_fields(self) -> None:
        img = _verified_image(9, "svg")
        content = generate_licenses_text([(img, "feeding_009.svg")])
        for expected in [
            "feeding_009.svg",
            "Feeding the 5000 Illustration 9",
            "Public Artist",
            "wikimedia",
            "CC0",
            "mock://license/cc0",
            "mock://download/9.svg",
        ]:
            self.assertIn(expected, content)


if __name__ == "__main__":
    unittest.main()
