"""Church of Jesus Christ Scripture Stories connector (Old & New Testament illustrated stories).

Source: https://www.churchofjesuschrist.org/study/scriptures/scripture-stories?lang=yue
Copyright note: Illustrations are © Intellectual Reserve, Inc. (All Rights Reserved).
Therefore this connector strictly returns preview thumbnails + direct links to the official
Traditional Chinese story page (`is_downloadable=False`, `license_status="unverified"`),
matching the app's strict license policy.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Optional

from app.connectors.base import ImageSourceConnector
from app.connectors.http_client import fetch_text
from app.database.models import ImageResult

CHURCH_STORIES_BASE = "https://www.churchofjesuschrist.org/study/manual/"
CHURCH_TERMS_URL = "https://www.churchofjesuschrist.org/legal/terms-of-use?lang=yue"
DEFAULT_LANG = "yue"

# Verified chapter paths under old-testament-stories-2022 & new-testament-scripture-stories:
# (trigger_keywords, manual_and_slug, zh_label)
SCRIPTURE_STORY_PAGES: list[tuple[tuple[str, ...], str, str]] = [
    # --- Old Testament (old-testament-stories-2022) ---
    (("creation of the world", "seven days of creation", "genesis 1", "god creates", "創造"), "old-testament-stories-2022/the-creation-of-the-earth", "經文故事繪本：大地的創造"),
    (("adam and eve", "garden of eden", "forbidden fruit", "genesis 3", "亞當"), "old-testament-stories-2022/adam-and-eve", "經文故事繪本：亞當與夏娃"),
    (("cain and abel", "abel offering", "genesis 4", "該隱"), "old-testament-stories-2022/adam-and-eves-family", "經文故事繪本：亞當和夏娃的家庭"),
    (("noah's ark", "noah ark", "great flood", "genesis 6", "genesis 7", "挪亞"), "old-testament-stories-2022/noah-and-his-family", "經文故事繪本：挪亞和他的家人"),
    (("tower of babel", "babel tower", "genesis 11", "巴別塔"), "old-testament-stories-2022/the-tower-of-babel", "經文故事繪本：巴別塔"),
    (("call of abraham", "abraham journey", "abraham counting stars", "genesis 12", "亞伯拉罕"), "old-testament-stories-2022/abraham-and-sarah", "經文故事繪本：亞伯拉罕和撒拉"),
    (("abraham and isaac", "sacrifice of isaac", "mount moriah", "genesis 22", "以撒"), "old-testament-stories-2022/abraham-and-isaac", "經文故事繪本：亞伯拉罕和以撒"),
    (("jacob and esau", "esau red stew", "jacob's ladder", "genesis 25", "雅各"), "old-testament-stories-2022/jacob-and-esau", "經文故事繪本：雅各和以掃"),
    (("joseph coat", "joseph dreams", "joseph sold", "genesis 37", "約瑟與彩衣"), "old-testament-stories-2022/josephs-inspired-dreams", "經文故事繪本：約瑟受到啟發的夢"),
    (("joseph ruler", "joseph pharaoh", "joseph forgives", "genesis 41", "約瑟在埃及"), "old-testament-stories-2022/joseph-in-egypt", "經文故事繪本：約瑟在埃及"),
    (("baby moses", "moses in basket", "finding of moses", "exodus 2", "摩西出生"), "old-testament-stories-2022/baby-moses", "經文故事繪本：嬰孩摩西"),
    (("burning bush", "god calls moses", "exodus 3", "燃燒的荊棘"), "old-testament-stories-2022/moses-the-prophet", "經文故事繪本：先知摩西"),
    (("ten plagues", "plagues of egypt", "exodus 7", "十災"), "old-testament-stories-2022/the-plagues-of-egypt", "經文故事繪本：埃及的災禍"),
    (("passover exodus", "crossing the red sea", "parting of the red sea", "exodus 12", "exodus 14", "過紅海"), "old-testament-stories-2022/the-passover", "經文故事繪本：逾越節與過紅海"),
    (("manna from heaven", "manna and quail", "gathering manna", "exodus 16", "嗎哪"), "old-testament-stories-2022/the-israelites-in-the-wilderness", "經文故事繪本：以色列人在曠野"),
    (("ten commandments", "mount sinai moses", "two stone tablets", "exodus 20", "十誡"), "old-testament-stories-2022/moses-on-mount-sinai", "經文故事繪本：摩西上西奈山"),
    (("fall of jericho", "walls of jericho", "joshua jericho", "joshua 6", "耶利哥"), "old-testament-stories-2022/joshua-the-prophet", "經文故事繪本：先知約書亞"),
    (("gideon 300", "gideon torches", "gideon bible", "judges 7", "基甸"), "old-testament-stories-2022/the-army-of-gideon", "經文故事繪本：基甸的軍隊"),
    (("ruth and naomi", "ruth gleaning", "ruth and boaz", "ruth 1", "ruth 2", "路得"), "old-testament-stories-2022/ruth-and-naomi", "經文故事繪本：路得和拿俄米"),
    (("boy samuel", "call of samuel", "young samuel", "1 samuel 3", "撒母耳"), "old-testament-stories-2022/samuel-the-prophet", "經文故事繪本：先知撒母耳"),
    (("david and goliath", "david sling", "goliath giant", "1 samuel 17", "歌利亞"), "old-testament-stories-2022/david-and-goliath", "經文故事繪本：大衛與歌利亞"),
    (("elijah mount carmel", "prophets of baal", "fire from heaven elijah", "1 kings 18", "以利亞"), "old-testament-stories-2022/elijah-and-the-priests-of-baal", "經文故事繪本：以利亞和巴力的祭司"),
    (("jonah", "whale", "big fish", "約拿"), "old-testament-stories-2022/jonah-the-prophet", "經文故事繪本：先知約拿"),
    (("daniel in the lions", "daniel lions", "daniel 6", "但以理"), "old-testament-stories-2022/daniel-and-the-lions-den", "經文故事繪本：但以理和獅子坑"),
    (("esther", "queen esther", "以斯帖"), "old-testament-stories-2022/queen-esther", "經文故事繪本：以斯帖王后"),
    # --- New Testament (new-testament-scripture-stories) ---
    (("annunciation", "angel gabriel", "gabriel announces", "luke 1", "天使預告"), "new-testament-scripture-stories/03-angels-visit-mary-and-joseph", "經文故事繪本：天使拜訪馬利亞和約瑟"),
    (("nativity of jesus", "birth of jesus", "baby jesus manger", "luke 2", "wise men", "three wise men", "matthew 2", "耶穌降生"), "new-testament-scripture-stories/04-savior-is-born", "經文故事繪本：救主降生"),
    (("baptism of jesus", "john baptizing jesus", "jordan river dove", "matthew 3", "耶穌受洗"), "new-testament-scripture-stories/06-jesus-is-baptized", "經文故事繪本：耶穌受洗"),
    (("jesus calls disciples", "fishers of men", "peter follows jesus", "matthew 4", "呼召門徒"), "new-testament-scripture-stories/09-jesus-chooses-apostles", "經文故事繪本：耶穌揀選使徒"),
    (("jesus heals paralytic", "lower man through roof", "paralyzed man", "mark 2", "癱子"), "new-testament-scripture-stories/13-heals-man-who-couldnt-walk", "經文故事繪本：耶穌醫治無法行走的人"),
    (("jesus calms the storm", "storm on sea of galilee", "peace be still", "mark 4", "平靜風浪"), "new-testament-scripture-stories/14-calms-the-storm", "經文故事繪本：耶穌平靜風浪"),
    (("sower", "parable of the sower", "matthew 13", "撒種"), "new-testament-scripture-stories/19-soils-seeds-breads-and-pearls", "經文故事繪本：撒種與天國比喻"),
    (("feeding the 5000", "loaves and fishes", "five loaves two fish", "john 6", "五餅二魚"), "new-testament-scripture-stories/21-jesus-feeds-thousands", "經文故事繪本：耶穌餵飽數千人"),
    (("jesus walks on water", "peter walking on water", "jesus saves peter", "matthew 14", "水面行走"), "new-testament-scripture-stories/22-walking-on-water", "經文故事繪本：在水面上行走"),
    (("good samaritan", "love your neighbor", "luke 10", "好撒馬利亞人"), "new-testament-scripture-stories/26-good-samaritan", "經文故事繪本：好撒馬利亞人"),
    (("lost sheep", "prodigal son", "father hugs prodigal", "luke 15", "失羊", "浪子"), "new-testament-scripture-stories/28-lost-sheep-coin-son", "經文故事繪本：迷失的羊、失錢與浪子"),
    (("raising of lazarus", "lazarus come out", "john 11", "拉撒路"), "new-testament-scripture-stories/30-lazarus", "經文故事繪本：拉撒路復活"),
    (("jesus blesses the children", "jesus loves children", "let the little children", "mark 10", "祝福小孩"), "new-testament-scripture-stories/32-jesus-blesses-little-children", "經文故事繪本：耶穌祝福小孩"),
    (("good shepherd", "shepherd carrying sheep", "john 10", "好牧人"), "new-testament-scripture-stories/35-good-shepherd", "經文故事繪本：好牧人"),
    (("zacchaeus", "sycamore tree", "luke 19", "撒該"), "new-testament-scripture-stories/36-zacchaeus", "經文故事繪本：稅吏撒該"),
    (("triumphal entry", "palm sunday", "jesus riding donkey", "hosanna", "matthew 21", "進耶路撒冷"), "new-testament-scripture-stories/37-jerusalem", "經文故事繪本：耶穌進入耶路撒冷"),
    (("the last supper", "washing disciples feet", "luke 22", "最後的晚餐"), "new-testament-scripture-stories/42-last-supper", "經文故事繪本：最後的晚餐"),
    (("crucifixion of jesus", "three crosses calvary", "good friday", "luke 23", "十架", "受難"), "new-testament-scripture-stories/45-jesus-gives-his-life", "經文故事繪本：耶穌為我們獻出生命"),
    (("resurrection of jesus", "empty tomb easter", "matthew 28", "耶穌復活"), "new-testament-scripture-stories/46-he-is-risen", "經文故事繪本：祂已復活"),
    (("road to emmaus", "supper at emmaus", "breaking bread emmaus", "以馬忤斯"), "new-testament-scripture-stories/47-jesus-comforts-two-disciples", "經文故事繪本：耶穌安慰兩位門徒"),
    (("ascension of jesus", "pentecost", "acts 1", "acts 2", "升天", "五旬節"), "new-testament-scripture-stories/49-apostles-lead-his-church", "經文故事繪本：使徒帶領教會"),
    (("conversion of paul", "road to damascus", "saul blinded", "acts 9", "大馬士革"), "new-testament-scripture-stories/52-jesus-appears-to-saul", "經文故事繪本：耶穌向掃羅顯現"),
    (("paul and silas", "philippian jailer", "acts 16", "保羅與西拉"), "new-testament-scripture-stories/56-paul-and-silas", "經文故事繪本：保羅和西拉"),
    # --- Epistles (Romans & 1 Corinthians — supports 2027 Q1 curriculum) ---
    (("romans 3", "romans 4", "relying on christ", "羅馬書"), "new-testament-scripture-stories/58-relying-on-christ-not-the-law", "經文故事繪本：倚靠基督而非律法"),
    (("romans 8", "love of christ"), "new-testament-scripture-stories/59-nothing-can-separate-us-from-the-love-of-christ", "經文故事繪本：沒有什麼能使我們與基督的愛隔絕"),
    (("1 corinthians 6", "body is a temple", "身體是聖靈的殿"), "new-testament-scripture-stories/60-paul-compares-our-bodies-to-the-temple", "經文故事繪本：保羅將身體比喻為聖殿"),
    (("1 corinthians 12", "body of christ", "基督的身體"), "new-testament-scripture-stories/61-paul-compares-church-to-the-body-of-christ", "經文故事繪本：保羅將教會比喻為基督的身體"),
    (("1 corinthians 15", "all shall be made alive", "哥林多前書"), "new-testament-scripture-stories/62-in-christ-all-shall-be-made-alive", "經文故事繪本：在基督裡眾人也都要復活"),
]

_IMG_HASH_RE = re.compile(
    r"https://www\.churchofjesuschrist\.org/imgs/([a-zA-Z0-9]+)/full/",
    re.IGNORECASE,
)


class ChurchScriptureStoriesConnector(ImageSourceConnector):
    """Link-only storybook connector for ChurchofJesusChrist.org Scripture Stories (Traditional Chinese)."""

    source_id = "church_scripture_stories"
    source_name = "經文故事兒童繪本（ChurchofJesusChrist.org）"

    def __init__(
        self,
        timeout: float = 8.0,
        lang: str = DEFAULT_LANG,
        page_fetcher: Callable[..., str] = fetch_text,
    ) -> None:
        self._timeout = timeout
        self._lang = lang
        self._page_fetcher = page_fetcher

    def _match_page(self, keyword: str) -> Optional[tuple[str, str, str]]:
        kw_l = keyword.strip().lower()
        if not kw_l:
            return None
        for triggers, path_slug, zh_label in SCRIPTURE_STORY_PAGES:
            if any(t in kw_l for t in triggers):
                page_url = f"{CHURCH_STORIES_BASE}{path_slug}?lang={self._lang}"
                slug_key = path_slug.split("/")[-1]
                return page_url, zh_label, slug_key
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

        page_url, zh_label, slug_key = matched
        limit = int(filters.get("limit", 12))

        html = self._page_fetcher(page_url, timeout=self._timeout)
        hashes = _IMG_HASH_RE.findall(html)

        seen: set[str] = set()
        results: list[ImageResult] = []
        for idx, img_hash in enumerate(hashes, 1):
            if img_hash in seen:
                continue
            seen.add(img_hash)
            thumb_url = f"https://www.churchofjesuschrist.org/imgs/{img_hash}/full/!320%2C/0/default"
            full_url = f"https://www.churchofjesuschrist.org/imgs/{img_hash}/full/!1000%2C/0/default"
            ext_id = f"{slug_key}_{len(results) + 1:02d}"
            results.append(
                ImageResult(
                    id=f"{self.source_id}:{ext_id}",
                    source_id=self.source_id,
                    external_id=ext_id,
                    title=f"{zh_label} #{len(results) + 1:02d}",
                    creator="Intellectual Reserve, Inc. / ChurchofJesusChrist.org",
                    preview_url=thumb_url,
                    download_url=full_url,
                    source_page_url=page_url,
                    license_code="版權受保護（前往原網站檢視／教學使用）",
                    license_url=CHURCH_TERMS_URL,
                    width=1000,
                    height=750,
                    style="watercolor",
                    file_format="jpg",
                    license_status="unverified",
                    is_downloadable=False,
                    relevance_score=91.0,
                )
            )
            if len(results) >= limit:
                break
        return results

    def get_details(self, image_id: str) -> Optional[ImageResult]:
        return None

    def verify_license(self, image: ImageResult) -> bool:
        return False

    def get_download_url(self, image: ImageResult) -> Optional[str]:
        return None
