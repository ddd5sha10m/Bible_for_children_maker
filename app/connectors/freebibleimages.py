"""FreeBibleimages Preschool & Children's Storybook connector (50/50 full story coverage).

Supports:
- CC0 & CC BY-SA sets (e.g. Sue Bentley Preschool series, Common to All, Sweet Publishing) -> verified & downloadable in-app
- Free teaching / CC BY / CC BY-NC sets (e.g. Lambsongs, Little Zebra, Moody, RG) -> preview + direct link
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

# Verified FreeBibleimages preschool & children's story sets covering ALL 50 stories (25 OT + 25 NT):
# (trigger_keywords, slug, zh_label, default_creator)
PRESCHOOL_STORY_PAGES: list[tuple[tuple[str, ...], str, str, str]] = [
    # --- Old Testament (25/25) ---
    (("creation of the world", "seven days of creation", "genesis 1", "god creates"), "preschool-creation", "學齡前繪本：神創造天地", "Sue Bentley / FreeBibleimages.org"),
    (("adam and eve", "garden of eden", "forbidden fruit", "genesis 3"), "preschool-fall", "學齡前繪本：亞當與夏娃", "Sue Bentley / FreeBibleimages.org"),
    (("cain and abel", "abel offering", "genesis 4", "cain abel"), "ls-cain-abel", "學齡前繪本：該隱與亞伯（Lambsongs）", "Lambsongs / FreeBibleimages.org"),
    (("noah's ark", "noah ark", "great flood", "genesis 6", "genesis 7"), "noah-ark", "兒童繪本：挪亞方舟", "FreeBibleimages.org"),
    (("tower of babel", "babel tower", "genesis 11", "babel"), "tower-babel", "兒童繪本：巴別塔", "Sweet Publishing / FreeBibleimages.org"),
    (("call of abraham", "abraham journey", "abraham counting stars", "genesis 12"), "abraham-lot-preschool", "學齡前繪本：亞伯拉罕蒙召", "Andrea Rau / FreeBibleimages.org"),
    (("abraham and isaac", "sacrifice of isaac", "mount moriah", "genesis 22"), "abraham-isaac", "兒童繪本：亞伯拉罕獻以撒", "FreeBibleimages.org"),
    (("jacob and esau", "esau red stew", "jacob's ladder", "genesis 25", "jacob esau"), "esau-jacob", "兒童繪本：雅各與以掃", "Sweet Publishing / FreeBibleimages.org"),
    (("joseph coat", "joseph dreams", "joseph sold", "genesis 37"), "preschool-joseph-dreamer", "學齡前繪本：約瑟與彩衣", "Sue Bentley / FreeBibleimages.org"),
    (("joseph ruler", "joseph pharaoh", "joseph forgives", "genesis 41"), "preschool-joseph-brothers", "學齡前繪本：約瑟成為埃及宰相", "Sue Bentley / FreeBibleimages.org"),
    (("baby moses", "moses in basket", "finding of moses", "exodus 2"), "baby-moses", "兒童繪本：摩西出生", "FreeBibleimages.org"),
    (("burning bush", "god calls moses", "exodus 3"), "cta-burning-bush", "兒童繪本：摩西與燃燒的荊棘（Common to All）", "Common to All / FreeBibleimages.org"),
    (("ten plagues", "plagues of egypt", "passover exodus", "exodus 7", "exodus 12"), "ls-plagues-1", "學齡前繪本：埃及十災（Lambsongs）", "Lambsongs / FreeBibleimages.org"),
    (("crossing the red sea", "parting of the red sea", "moses parting red sea", "exodus 14"), "cta-red-sea", "兒童繪本：摩西過紅海（Common to All）", "Common to All / FreeBibleimages.org"),
    (("manna from heaven", "manna and quail", "gathering manna", "exodus 16"), "spi-moses-food-water", "兒童繪本：嗎哪與鵪鶉", "Sweet Publishing / FreeBibleimages.org"),
    (("ten commandments", "mount sinai moses", "two stone tablets", "exodus 20"), "bs-ten-commandments", "兒童繪本：十誡", "FreeBibleimages.org"),
    (("fall of jericho", "walls of jericho", "joshua jericho", "joshua 6"), "ls-joshua-jericho", "學齡前繪本：耶利哥城倒塌（Lambsongs）", "Lambsongs / FreeBibleimages.org"),
    (("gideon 300", "gideon torches", "gideon bible", "judges 7"), "gideon-fleece", "兒童繪本：基甸的三百勇士", "FreeBibleimages.org"),
    (("samson", "delilah", "judges 16"), "bpa-samson", "兒童繪本：參孫", "FreeBibleimages.org"),
    (("ruth and naomi", "ruth gleaning", "ruth and boaz", "ruth 1", "ruth 2"), "ruth-2", "兒童繪本：路得與拿俄米", "FreeBibleimages.org"),
    (("boy samuel", "call of samuel", "young samuel", "1 samuel 3"), "rg-young-samuel", "幼兒繪本：撒母耳蒙召", "FreeBibleimages.org"),
    (("david and goliath", "david sling", "goliath giant", "1 samuel 17"), "david-goliath", "兒童繪本：大衛與歌利亞", "Sweet Publishing / FreeBibleimages.org"),
    (("wisdom of solomon", "king solomon", "1 kings 3"), "bpa-solomon", "兒童繪本：所羅門的智慧", "FreeBibleimages.org"),
    (("elijah mount carmel", "prophets of baal", "fire from heaven elijah", "1 kings 18"), "elijah-carmel", "兒童繪本：以利亞與巴力先知", "Sweet Publishing / FreeBibleimages.org"),
    (("daniel in the lions", "daniel lions", "daniel 6"), "dg-daniel-lions", "兒童繪本：但以理在獅子坑", "David & Goliath / FreeBibleimages.org"),
    # --- New Testament (25/25) ---
    (("annunciation", "angel gabriel", "gabriel announces", "luke 1"), "christmas-jesus-birth", "兒童繪本：天使預告耶穌降生", "FreeBibleimages.org"),
    (("nativity of jesus", "birth of jesus", "baby jesus manger", "luke 2"), "birth-jesus-preschool", "學齡前繪本：耶穌降生", "Sue Bentley / FreeBibleimages.org"),
    (("wise men", "three wise men", "adoration of the magi", "matthew 2"), "christmas-wisemen", "兒童繪本：博士朝拜耶穌", "FreeBibleimages.org"),
    (("baptism of jesus", "john baptizing jesus", "jordan river dove", "matthew 3"), "preschool-jesus-baptised", "學齡前繪本：耶穌受洗", "Sue Bentley / FreeBibleimages.org"),
    (("jesus calls disciples", "fishers of men", "peter follows jesus", "matthew 4"), "wdv-four-fishermen", "兒童繪本：耶穌呼召門徒", "Willem de Vink / FreeBibleimages.org"),
    (("wedding at cana", "water into wine", "six stone jars", "john 2"), "wedding-cana-preschool", "學齡前繪本：耶穌在迦拿變水為酒", "Sue Bentley / FreeBibleimages.org"),
    (("jesus heals paralytic", "lower man through roof", "paralyzed man", "mark 2"), "gnpi-026-jesus-paralytic", "兒童繪本：耶穌醫治癱子", "FreeBibleimages.org"),
    (("jesus calms the storm", "storm on sea of galilee", "peace be still", "mark 4"), "jesus-storm", "兒童繪本：耶穌平靜風浪", "FreeBibleimages.org"),
    (("jesus walks on water", "peter walking on water", "jesus saves peter", "matthew 14"), "jesus-water", "兒童繪本：耶穌在水面上行走", "Sweet Publishing / FreeBibleimages.org"),
    (("feeding the 5000", "loaves and fishes", "five loaves two fish", "john 6"), "preschool-jesus-5000", "學齡前繪本：五餅二魚", "Sue Bentley / FreeBibleimages.org"),
    (("good samaritan", "love your neighbor", "luke 10"), "good-samaritan", "兒童繪本：好撒馬利亞人", "FreeBibleimages.org"),
    (("prodigal son", "father hugs prodigal"), "prodigal-son-preschool", "學齡前繪本：浪子回頭", "Sue Bentley / FreeBibleimages.org"),
    (("lost sheep", "good shepherd", "shepherd carrying sheep"), "rg-lost-lamb", "幼兒繪本：失羊的比喻", "FreeBibleimages.org"),
    (("zacchaeus", "sycamore tree", "luke 19"), "jesus-zacchaeus-preschool", "學齡前繪本：撒該", "Sue Bentley / FreeBibleimages.org"),
    (("jesus blesses the children", "jesus loves children", "let the little children", "mark 10"), "zb-jesus-children", "學齡前繪本：耶穌祝福小孩（Little Zebra）", "Little Zebra Books / FreeBibleimages.org"),
    (("raising of lazarus", "lazarus come out", "john 11"), "jesus-lazarus", "兒童繪本：拉撒路復活", "FreeBibleimages.org"),
    (("triumphal entry", "palm sunday", "jesus riding donkey", "hosanna", "matthew 21"), "preschool-palms-hosanna", "學齡前繪本：耶穌騎驢進耶路撒冷", "Sue Bentley / FreeBibleimages.org"),
    (("the last supper", "washing disciples feet", "luke 22"), "preschool-last-supper", "學齡前繪本：最後的晚餐", "Sue Bentley / FreeBibleimages.org"),
    (("crucifixion of jesus", "three crosses calvary", "good friday", "luke 23"), "vb-easter", "兒童繪本：受難與復活節故事", "FreeBibleimages.org"),
    (("resurrection of jesus", "empty tomb easter", "matthew 28"), "preschool-jesus-alive", "學齡前繪本：耶穌復活", "Sue Bentley / FreeBibleimages.org"),
    (("road to emmaus", "supper at emmaus", "breaking bread emmaus"), "disciples-emmaus", "兒童繪本：以馬忤斯的門徒", "FreeBibleimages.org"),
    (("ascension of jesus", "mount of olives ascension", "acts 1"), "jesus-ascension", "兒童繪本：耶穌升天", "FreeBibleimages.org"),
    (("pentecost", "tongues of fire", "acts 2"), "pentecost", "兒童繪本：五旬節聖靈降臨", "FreeBibleimages.org"),
    (("conversion of paul", "road to damascus", "saul blinded", "acts 9"), "sb-saul-damascus", "學齡前繪本：保羅在大馬士革遇見主", "Sue Bentley / FreeBibleimages.org"),
    (("paul and silas", "philippian jailer", "acts 16"), "paul-silas-prison", "兒童繪本：保羅與西拉在監獄中唱詩", "Sweet Publishing / FreeBibleimages.org"),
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
