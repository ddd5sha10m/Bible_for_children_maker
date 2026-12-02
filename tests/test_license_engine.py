"""Unit tests for Sprint 3 strict 3-tier CC0 / PDM license verification engine (AC-006, AC-007)."""

from __future__ import annotations

import unittest

from app.connectors.http_client import ConnectorNetworkError
from app.core.license_engine import LicenseEngine, detect_page_license
from app.database.db import Database
from app.database.models import ImageResult
from app.database.repositories import ImageRepository


def _sample_image(**overrides: object) -> ImageResult:
    base = dict(
        id="img_1",
        source_id="openverse",
        external_id="ext_1",
        title="Noah's Ark Illustration",
        creator="Public Author",
        preview_url="mock://preview/noah.png",
        download_url="mock://download/noah.svg",
        source_page_url="mock://source/1",
        license_code="CC0",
        license_url="mock://license/cc0",
        file_format="jpg",
    )
    base.update(overrides)
    return ImageResult(**base)  # type: ignore[arg-type]


class TestLicenseEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = LicenseEngine()

    def test_ac007_verified_cc0_and_pdm_allowed(self) -> None:
        img_cc0 = self.engine.evaluate(_sample_image(license_code="cc0-1.0"), source_page_license="CC0")
        self.assertEqual(img_cc0.license_status, "verified")
        self.assertTrue(img_cc0.is_downloadable)

        img_pdm = self.engine.evaluate(
            _sample_image(license_code="Public Domain Mark", file_format="svg"),
            source_page_license="PDM",
        )
        self.assertEqual(img_pdm.license_status, "verified")
        self.assertTrue(img_pdm.is_downloadable)

    def test_ac006_disallowed_or_unverified_blocked(self) -> None:
        img_ccby = self.engine.evaluate(_sample_image(license_code="CC BY 4.0"), source_page_license="CC BY 4.0")
        self.assertEqual(img_ccby.license_status, "rejected")
        self.assertFalse(img_ccby.is_downloadable)

        img_unverified = self.engine.evaluate(_sample_image(license_code="CC0"), source_page_license=None)
        self.assertEqual(img_unverified.license_status, "unverified")
        self.assertFalse(img_unverified.is_downloadable)

        img_conflict = self.engine.evaluate(_sample_image(license_code="CC0"), source_page_license="CC BY-NC")
        self.assertEqual(img_conflict.license_status, "rejected")
        self.assertFalse(img_conflict.is_downloadable)

    def test_detect_page_license_html_markers(self) -> None:
        code_cc0, _ = detect_page_license("<html><body>Licensed under CC0 1.0 Universal</body></html>")
        self.assertEqual(code_cc0, "CC0")

        code_pd, _ = detect_page_license("<html><body>This work is in the public domain.</body></html>")
        self.assertEqual(code_pd, "PDM")

        code_bad, _ = detect_page_license("<html><body>All Rights Reserved by Studio</body></html>")
        self.assertEqual(code_bad, "DISALLOWED")

        code_none, _ = detect_page_license("<html><body>Just a plain gallery page</body></html>")
        self.assertIsNone(code_none)

    def test_verify_live_and_batch_cross_checks_source_page(self) -> None:
        pages = {
            "mock://source/ok": "<html>Creative Commons Zero (CC0 1.0)</html>",
            "mock://source/conflict": "<html>All Rights Reserved</html>",
        }

        def fake_page_fetcher(url: str, timeout: float = 6.0) -> str:
            if url not in pages:
                raise ConnectorNetworkError("unreachable")
            return pages[url]

        engine = LicenseEngine(page_fetcher=fake_page_fetcher)
        images = [
            _sample_image(id="img_ok", source_page_url="mock://source/ok"),
            _sample_image(id="img_conflict", source_page_url="mock://source/conflict"),
            _sample_image(id="img_unreachable", source_page_url="mock://source/missing"),
        ]
        audits = engine.verify_batch(images)
        self.assertEqual([a.status for a in audits], ["verified", "rejected", "unverified"])
        self.assertTrue(audits[0].image.is_downloadable)
        self.assertFalse(audits[1].image.is_downloadable)
        self.assertFalse(audits[2].image.is_downloadable)

    def test_admin_image_repository_persists_rejected_and_verified(self) -> None:
        db = Database(":memory:")
        db.initialize()
        repo = ImageRepository(db.conn)
        verified_img = self.engine.evaluate(_sample_image(id="v1"), source_page_license="CC0")
        rejected_img = self.engine.evaluate(_sample_image(id="r1", license_code="CC BY"), source_page_license="CC BY")
        repo.upsert_image(verified_img)
        repo.upsert_image(rejected_img)

        self.assertEqual(len(repo.list_by_license_status("verified")), 1)
        self.assertEqual(len(repo.list_by_license_status("rejected")), 1)
        db.close()


if __name__ == "__main__":
    unittest.main()
