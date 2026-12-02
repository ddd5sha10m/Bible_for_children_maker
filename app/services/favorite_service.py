"""Local SQLite favorites service (Section 2.5 & AC-011)."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from app.database.models import ImageResult
from app.database.repositories import ImageRepository


class FavoriteService:
    """Manages local user favorites stored in SQLite without requiring an account."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._image_repo = ImageRepository(conn)

    def add(self, image: ImageResult, note: Optional[str] = None) -> None:
        """Persist the image record and bookmark it in favorites."""
        self._image_repo.upsert_image(image)
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO favorites (image_id, note) VALUES (?, ?)",
                (image.id, note),
            )

    def remove(self, image_id: str) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM favorites WHERE image_id = ?", (image_id,))

    def is_favorite(self, image_id: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM favorites WHERE image_id = ?", (image_id,)
        ).fetchone()
        return row is not None

    def list_ids(self) -> list[str]:
        rows = self._conn.execute(
            "SELECT image_id FROM favorites ORDER BY created_at DESC, rowid DESC"
        ).fetchall()
        return [r["image_id"] for r in rows]

    def list_favorites(self) -> list[ImageResult]:
        """Return full ImageResult records for all bookmarked images."""
        rows = self._conn.execute(
            """
            SELECT i.*
            FROM favorites f
            JOIN images i ON i.id = f.image_id
            ORDER BY f.created_at DESC, f.rowid DESC
            """
        ).fetchall()
        results: list[ImageResult] = []
        for r in rows:
            verified_at = datetime.fromisoformat(r["verified_at"]) if r["verified_at"] else None
            results.append(
                ImageResult(
                    id=r["id"],
                    source_id=r["source_id"],
                    external_id=r["external_id"],
                    title=r["title"],
                    creator=r["creator"] or "Unknown",
                    preview_url=r["preview_url"],
                    download_url=r["download_url"],
                    source_page_url=r["source_page_url"],
                    license_code=r["license_code"],
                    license_url=r["license_url"],
                    width=r["width"],
                    height=r["height"],
                    style=r["style"],
                    license_status=r["license_status"],
                    verified_at=verified_at,
                    is_downloadable=bool(r["is_downloadable"]),
                )
            )
        return results
