"""FreeBibleimages Preschool & Children's Storybook connector.

Supports:
- CC0 & CC BY-SA sets (e.g. Sue Bentley Preschool series, Common to All) -> verified & downloadable in-app
- Free teaching / CC BY-NC sets (e.g. Lambsongs, Moody, RG) -> preview + direct link to original page
  so teachers can freely open the website in their browser to copy or download.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import fetch_text
from app.database.models import ImageResult

FREEBIBLEIMAGES_BASE_URL = "https://www.freebibleimages.org/illustrations/"
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
CC_BY_SA_3_URL = "https://creativecommons.org/licenses/by-sa/3.0/"

# Verified FreeBibleimages preschool & children's story sets:
# (trigger_keywords, slug, zh_label, default_creator)
PRESCHOOL_STORY_PAGES: list[tuple[tuple[str, ...], str, str, str]] = [
    # --- Old Testament ---
    (("creation", "genesis 1", "god creates"), "preschool-creation", "學齡前繪本：神創造天地", "Sue Bentley / FreeBibleimages.org"),
    (("adam", "eve", "eden", "genesis 3", "forbidden fruit"), "preschool-fall", "學齡前繪本：亞當與夏娃", "Sue Bentley / FreeBibleimages.org"),
    (("noah", "ark", "genesis 6", "genesis 7", "great flood"), "noah-ark", "兒童繪本：挪亞方舟", "FreeBibleimages.org"),
    (("call of abraham", "abraham journey", "genesis 12"), "abraham-lot-preschool", "學齡前繪本：亞伯拉罕", "Andrea Rau / FreeBibleimages.org"),
    (("abraham and isaac", "sacrifice of isaac", "genesis 22", "mount moriah"), "abraham-isaac", "兒童繪本：亞伯拉罕獻以撒", "FreeBibleimages.org"),
    (("joseph coat", "joseph dreams", "genesis 37", "joseph sold"), "preschool-joseph-dreamer", "學齡前繪本：約瑟與彩衣", "Sue Bentley / FreeBibleimages.org"),
    (("joseph ruler", "joseph pharaoh", "genesis 41", "joseph forgives"), "preschool-joseph-brothers", "學齡前繪本：約瑟成為埃及宰相", "Sue Bentley / FreeBibleimages.org"),
    (("baby moses", "moses in basket", "exodus 2", "nile river"), "baby-moses", "兒童繪本：摩西出生", "FreeBibleimages.org"),
    (("burning bush", "exodus 3", "god calls moses"), "cta-burning-bush", "兒童繪本：摩西與燃燒的荊棘（Common to All）", "Common to All / FreeBibleimages.org"),
    (("red sea", "exodus 14", "parting of the red sea"), "cta-red-sea", "兒童繪本：摩西過紅海（Common to All）", "Common to All / FreeBibleimages.org"),
    (("ten commandments", "mount sinai", "exodus 20", "stone tablets"), "bs-ten-commandments", "兒童繪本：十誡", "FreeBibleimages.org"),
    (("jericho", "joshua 6", "walls of jericho"), "ls-joshua-jericho", "學齡前繪本：耶利哥城倒塌（Lambsongs）", "Lambsongs / FreeBibleimages.org"),
    (("gideon", "judges 7", "300 men"), "gideon-fleece", "兒童繪本：基甸", "FreeBibleimages.org"),
    (("samson", "delilah", "judges 16"), "bpa-samson", "兒童繪本：參孫", "FreeBibleimages.org"),
    (("ruth", "naomi", "boaz", "ruth 2"), "ruth-2", "兒童繪本：路得與拿俄米", "FreeBibleimages.org"),
    (("samuel", "1 samuel 3", "boy samuel"), "rg-young-samuel", "幼兒繪本：撒母耳蒙召", "FreeBibleimages.org"),
    (("solomon", "1 kings 3", "wisdom of solomon"), "bpa-solomon", "兒童繪本：所羅門的智慧", "FreeBibleimages.org"),
    (("daniel", "lions den", "daniel 6"), "dg-daniel-lions", "兒童繪本：但以理在獅子坑", "David & Goliath / FreeBibleimages.org"),
    # --- New Testament ---
    (("annunciation", "angel gabriel", "luke 1"), "christmas-jesus-birth", "兒童繪本：天使預告耶穌降生", "FreeBibleimages.org"),
    (("nativity", "birth of jesus", "baby jesus", "manger", "luke 2", "bethlehem"), "birth-jesus-preschool", "學齡前繪本：耶穌降生", "Sue Bentley / FreeBibleimages.org"),
    (("wise men", "magi", "matthew 2", "star bethlehem"), "christmas-wisemen", "兒童繪本：博士朝拜耶穌", "FreeBibleimages.org"),
    (("baptism of jesus", "john baptizing", "matthew 3", "jordan river"), "preschool-jesus-baptised", "學齡前繪本：耶穌受洗", "Sue Bentley / FreeBibleimages.org"),
    (("paralytic", "lower man through roof", "mark 2"), "gnpi-026-jesus-paralytic", "兒童繪本：耶穌醫治癱子", "FreeBibleimages.org"),
    (("calms the storm", "storm on sea", "mark 4", "peace be still"), "jesus-storm", "兒童繪本：耶穌平靜風浪", "FreeBibleimages.org"),
    (("feeding the 5000", "loaves and fishes", "five loaves", "john 6", "jesus bread fish"), "preschool-jesus-5000", "學齡前繪本：五餅二魚", "Sue Bentley / FreeBibleimages.org"),
    (("good samaritan", "luke 10", "love your neighbor"), "good-samaritan", "兒童繪本：好撒馬利亞人", "FreeBibleimages.org"),
    (("prodigal son", "lost son"), "prodigal-son-preschool", "學齡前繪本：浪子回頭", "Sue Bentley / FreeBibleimages.org"),
    (("lost sheep", "good shepherd", "shepherd carrying sheep"), "rg-lost-lamb", "幼兒繪本：失羊的比喻", "FreeBibleimages.org"),
    (("zacchaeus", "sycamore", "luke 19"), "jesus-zacchaeus-preschool", "學齡前繪本：撒該", "Sue Bentley / FreeBibleimages.org"),
    (("lazarus", "john 11"), "jesus-lazarus", "兒童繪本：拉撒路復活", "FreeBibleimages.org"),
    (("triumphal entry", "palm sunday", "riding donkey", "hosanna", "matthew 21"), "preschool-palms-hosanna", "學齡前繪本：耶穌騎驢進耶路撒冷", "Sue Bentley / FreeBibleimages.org"),
    (("last supper", "luke 22", "washing disciples feet"), "preschool-last-supper", "學齡前繪本：最後的晚餐", "Sue Bentley / FreeBibleimages.org"),
    (("crucifixion", "calvary", "luke 23", "good friday"), "vb-easter", "兒童繪本：受難與復活節故事", "FreeBibleimages.org"),
    (("resurrection", "empty tomb", "matthew 28"), "preschool-jesus-alive", "學齡前繪本：耶穌復活", "Sue Bentley / FreeBibleimages.org"),
    (("emmaus", "two disciples walking"), "disciples-emmaus", "兒童繪本：以馬忤斯的門徒", "FreeBibleimages.org"),
    (("ascension", "acts 1", "mount of olives ascension"), "jesus-ascension", "兒童繪本：耶穌升天", "FreeBibleimages.org"),
    (("pentecost", "acts 2", "tongues of fire"), "pentecost", "兒童繪本：五旬節聖靈降臨", "FreeBibleimages.org"),
]

_SOURCE_JPG_RE = re.compile(
    r"https://media\.freebibleimages\.org/stories/[^\"'<>\s]+/source-jpeg/[^\"'<>\s]+\.jpg",
    re.IGNORECASE,
)


def _detect_fbi_license(html: str, page_url: str) -> tuple[str, str, str, bool]:
    """Return (license_code, license_url, license_status, is_downloadable)."""
    lower = html.lower()
    if "cc-0" in lower or "cc0" in lower or "publicdomain/zero/1.0" in lower:
        return "CC0", CC0_URL, "verified", True
    if ("attribution-sharealike" in lower or "cc by-sa" in lower or "cc by sa" in lower) and (
        "noncommercial" not in lower and "by-nc" not in lower
    ):
        return "CC BY-SA", CC_BY_SA_3_URL, "verified", True
    if "by-nc" in lower or "noncommercial" in lower:
        return "CC BY-NC（前往原網站免費教學下載）", page_url, "unverified", False
    return "免費教學授權（前往原網站下載）", page_url, "unverified", False


class FreeBibleimagesPreschoolConnector(ImageSourceConnector):
    source_id = "freebibleimages"
    source_name = "FreeBibleimages 學齡前與兒童繪本"

    def __init__(
        self,
        timeout: float = 8.0,
        page_fetcher: Callable[..., str] = fetch_text,
    ) -> None:
        self._timeout = timeout
        self._page_fetcher = page_fetcher

    def _match_page(self, keyword: str) -> Optional[tuple[str, str, str]]:
        kw_l = keyword.strip().lower()
        if not kw_l:
            return None
        for triggers, slug, zh_label, creator in PRESCHOOL_STORY_PAGES:
            if any(t in kw_l for t in triggers):
                return f"{FREEBIBLEIMAGES_BASE_URL}{slug}/", zh_label, creator
        return None

    def search(self, keyword: str, filters: Optional[dict[str, Any]] = None) -> list[ImageResult]:
        filters = filters or {}
        all_keywords = filters.get("all_keywords") or [keyword]
        matched = None
        for kw in all_keywords:
            matched = self._match_page(str(kw))
            if matched:
                break
        if not matched:
            return []
        page_url, zh_label, creator = matched
        limit = int(filters.get("limit", 12))

        html = self._page_fetcher(page_url, timeout=self._timeout)
        license_code, license_url, license_status, is_downloadable = _detect_fbi_license(html, page_url)

        raw_urls = _SOURCE_JPG_RE.findall(html)
        seen: set[str] = set()
        results: list[ImageResult] = []
        for idx, img_url in enumerate(raw_urls, 1):
            if img_url in seen:
                continue
            seen.add(img_url)
            thumb_url = img_url.replace("/source-jpeg/", "/overview-thumbnails/").replace(
                "_1024.jpg", "_Thumbnail.jpg"
            )
            ext_id = f"{page_url.rstrip('/').split('/')[-1]}_{idx:02d}"
            results.append(
                ImageResult(
                    id=f"{self.source_id}:{ext_id}",
                    source_id=self.source_id,
                    external_id=ext_id,
                    title=f"{zh_label} #{idx:02d}",
                    creator=creator,
                    preview_url=thumb_url,
                    download_url=img_url,
                    source_page_url=page_url,
                    license_code=license_code,
                    license_url=license_url,
                    width=1024,
                    height=768,
                    style="watercolor",
                    file_format="jpg",
                    license_status=license_status,
                    is_downloadable=is_downloadable,
                    relevance_score=98.0 if is_downloadable else 90.0,
                )
            )
            if len(results) >= limit:
                break
        return results

    def get_details(self, image_id: str) -> Optional[ImageResult]:
        return None

    def verify_license(self, image: ImageResult) -> bool:
        return image.is_downloadable and image.license_code in {"CC0", "CC BY-SA"}

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return image.download_url if image.is_downloadable else None
