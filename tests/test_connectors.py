"""Unit tests for Sprint 2 connectors and fault-isolated parallel SearchEngine (AC-005)."""

from __future__ import annotations

import unittest
from typing import Any, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import ConnectorNetworkError
from app.connectors.openclipart import OpenclipartConnector
from app.connectors.openverse import OpenverseConnector
from app.connectors.wikimedia import WikimediaConnector
from app.core.search_engine import SearchEngine
from app.database.models import ImageResult


class _FailingConnector(ImageSourceConnector):
    source_id = "failing_source"
    source_name = "Failing Source"

    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        raise ConnectorNetworkError("Simulated timeout")

    def get_details(self, image_id: str) -> Optional[ImageResult]:
        return None

    def verify_license(self, image: ImageResult) -> bool:
        return False

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return None


class TestSprint2ConnectorsAndSearchEngine(unittest.TestCase):
    def test_openverse_connector_filters_strict_cc0_pdm(self) -> None:
        def fake_fetcher(url: str, params: Any = None, timeout: float = 8.0) -> dict[str, Any]:
            return {
                "results": [
                    {
                        "id": "ov1",
                        "title": "Noah's Ark Watercolor",
                        "creator": "Alice",
                        "url": "mock://openverse/noah.jpg",
                        "thumbnail": "mock://openverse/noah_thumb.jpg",
                        "foreign_landing_url": "mock://openverse/page/1",
                        "license": "cc0",
                        "license_url": "mock://license/cc0",
                        "width": 1200,
                        "height": 800,
                        "filetype": "jpg",
                        "tags": [{"name": "watercolor"}, {"name": "noah"}],
                    },
                    {
                        "id": "ov2",
                        "title": "Excluded CC BY Image",
                        "creator": "Bob",
                        "url": "mock://openverse/ccby.jpg",
                        "foreign_landing_url": "mock://openverse/page/2",
                        "license": "by",
                        "license_url": "mock://license/ccby",
                    },
                ]
            }

        conn = OpenverseConnector(fetcher=fake_fetcher)
        results = conn.search("noah's ark")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].license_code, "CC0")
        self.assertEqual(results[0].style, "watercolor")
        self.assertGreater(results[0].relevance_score, 50.0)

    def test_wikimedia_connector_parses_extmetadata_and_excludes_non_pd(self) -> None:
        def fake_fetcher(url: str, params: Any = None, timeout: float = 8.0) -> dict[str, Any]:
            return {
                "query": {
                    "pages": {
                        "101": {
                            "pageid": 101,
                            "title": "File:Gustave_Dore_Noahs_Ark.jpg",
                            "imageinfo": [
                                {
                                    "url": "mock://wikimedia/dore_noah.jpg",
                                    "thumburl": "mock://wikimedia/dore_noah_thumb.jpg",
                                    "descriptionurl": "mock://wikimedia/File:Dore_Noah",
                                    "width": 1600,
                                    "height": 1200,
                                    "mime": "image/jpeg",
                                    "extmetadata": {
                                        "LicenseShortName": {"value": "Public domain"},
                                        "Artist": {"value": "<span>Gustave Doré</span>"},
                                        "Categories": {"value": "Noah's Ark|Bible engravings"},
                                    },
                                }
                            ],
                        },
                        "102": {
                            "pageid": 102,
                            "title": "File:Modern_CCBYNC_Photo.jpg",
                            "imageinfo": [
                                {
                                    "url": "mock://wikimedia/ccbync.jpg",
                                    "descriptionurl": "mock://wikimedia/File:CCBYNC",
                                    "mime": "image/jpeg",
                                    "extmetadata": {
                                        "LicenseShortName": {"value": "CC BY-NC 4.0"},
                                    },
                                }
                            ],
                        },
                    }
                }
            }

        conn = WikimediaConnector(fetcher=fake_fetcher)
        results = conn.search("noah's ark")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].license_code, "PDM")
        self.assertEqual(results[0].creator, "Gustave Doré")
        self.assertEqual(results[0].style, "classic")
        self.assertTrue(results[0].is_downloadable)

    def test_openclipart_connector_parses_svg_cc0(self) -> None:
        def fake_fetcher(url: str, params: Any = None, timeout: float = 8.0) -> dict[str, Any]:
            return {
                "msg": "success",
                "payload": [
                    {
                        "id": 999,
                        "title": "Five Loaves Two Fish Vector",
                        "uploader": "ClipArtist",
                        "detail_link": "mock://openclipart/detail/999",
                        "tags_array": ["bible", "bread", "fish"],
                        "svg": {
                            "url": "mock://openclipart/999.svg",
                            "png_thumb": "mock://openclipart/999_thumb.png",
                        },
                    }
                ],
            }

        conn = OpenclipartConnector(fetcher=fake_fetcher)
        results = conn.search("five loaves two fish")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].file_format, "svg")
        self.assertEqual(results[0].style, "vector")
        self.assertEqual(results[0].license_code, "CC0")

    def test_ac005_parallel_search_fault_isolation_and_quality_ranking(self) -> None:
        """AC-005: When one image source fails, remaining sources still return quality-ranked results."""
        def fake_ov(url: str, params: Any = None, timeout: float = 8.0) -> dict[str, Any]:
            return {
                "results": [
                    {
                        "id": "ov_low",
                        "title": "Random Boat",
                        "creator": "X",
                        "url": "mock://ov/boat.jpg",
                        "foreign_landing_url": "mock://ov/page/boat",
                        "license": "cc0",
                        "license_url": "mock://license/cc0",
                        "width": 400,
                        "height": 300,
                    }
                ]
            }

        def fake_oc(url: str, params: Any = None, timeout: float = 8.0) -> dict[str, Any]:
            return {
                "payload": [
                    {
                        "id": 77,
                        "title": "Noah's Ark with Animals",
                        "uploader": "Y",
                        "detail_link": "mock://openclipart/detail/77",
                        "tags_array": ["noah", "ark", "animals"],
                        "svg": {
                            "url": "mock://oc/77.svg",
                            "png_thumb": "mock://oc/77.png",
                        },
                    }
                ]
            }

        engine = SearchEngine(
            connectors=[
                OpenverseConnector(fetcher=fake_ov),
                OpenclipartConnector(fetcher=fake_oc),
                _FailingConnector(),
            ]
        )
        report = engine.search_keywords(["noah's ark"])
        self.assertIn("failing_source", report.source_errors)
        self.assertEqual(len(report.results), 2)
        # Quality-first ranking puts exact Noah's Ark match above generic "Random Boat"
        self.assertEqual(report.results[0].title, "Noah's Ark with Animals")


if __name__ == "__main__":
    unittest.main()
