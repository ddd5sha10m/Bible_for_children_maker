"""Unified image normalization, rule-based style classifier, and kid-friendly quality ranking."""

from __future__ import annotations

import re
from typing import Optional

STYLE_LABELS_ZH = {
    "watercolor": "水彩繪本",
    "cartoon": "卡通插畫",
    "vector": "向量插畫",
    "classic": "古典宗教藝術",
    "realistic": "寫實風格",
    "sketch": "手繪素描",
    "other": "其他",
}

_STYLE_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("watercolor", ("watercolor", "watercolour", "aquarelle", "storybook", "preschool", "sue bentley")),
    ("cartoon", ("cartoon", "comic", "chibi", "cute", "children", "kids", "sweet media", "sweet publishing")),
    ("vector", ("vector", "svg", "clipart", "flat illustration")),
    (
        "classic",
        (
            "oil painting",
            "fresco",
            "renaissance",
            "baroque",
            "engraving",
            "gustave dore",
            "doré",
            "rembrandt",
            "tissot",
            "schnorr",
            "stained glass",
            "mosaic",
            "altarpiece",
            "manuscript",
            "painting",
        ),
    ),
    ("sketch", ("sketch", "pencil", "line art", "coloring page", "ink drawing", "woodcut", "etching", "drawing")),
    ("realistic", ("realistic", "photorealistic", "detailed painting")),
]

_STOP_WORDS = {"the", "of", "and", "in", "on", "at", "to", "a", "an", "bible", "for", "with"}
_TOKEN_RE = re.compile(r"[a-z0-9']+")


def classify_style(title: str, tags: list[str] | None = None, file_format: str = "") -> str:
    """Rule-based auxiliary style classification (no AI in v1)."""
    if file_format.lower() == "svg":
        return "vector"
    corpus = " ".join([title, *(tags or [])]).lower()
    for style_code, keywords in _STYLE_KEYWORDS:
        if any(kw in corpus for kw in keywords):
            return style_code
    return "other"


def infer_file_format(url: str, mime: str = "") -> str:
    mime_l = (mime or "").lower()
    if "svg" in mime_l:
        return "svg"
    if "png" in mime_l:
        return "png"
    if "webp" in mime_l:
        return "webp"
    if "jpeg" in mime_l or "jpg" in mime_l:
        return "jpg"

    lower_url = (url or "").split("?")[0].lower()
    for ext in ("svg", "png", "jpg", "jpeg", "webp"):
        if lower_url.endswith(f".{ext}"):
            return "jpg" if ext == "jpeg" else ext
    return "jpg"


def compute_relevance_score(
    keyword: str,
    title: str,
    tags: list[str] | None = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    has_download_url: bool = True,
    file_format: str = "jpg",
    style: Optional[str] = None,
) -> float:
    """Section 9A: Kid-friendly quality-first relevance score (0-100)."""
    score = 0.0
    kw_tokens = [t for t in _TOKEN_RE.findall(keyword.lower()) if t not in _STOP_WORDS]
    title_l = (title or "").lower()
    tags_l = " ".join(tags or []).lower()
    corpus = f"{title_l} {tags_l}"

    if kw_tokens:
        title_hits = sum(1 for t in kw_tokens if t in title_l)
        corpus_hits = sum(1 for t in kw_tokens if t in corpus)
        score += (title_hits / len(kw_tokens)) * 50.0
        score += (corpus_hits / len(kw_tokens)) * 18.0
        if keyword.lower() in title_l:
            score += 8.0

    # Reward usable image dimensions (or scalable SVG)
    if file_format == "svg":
        score += 10.0
    elif width and height:
        min_dim = min(width, height)
        if min_dim >= 600:
            score += 10.0
        elif min_dim >= 300:
            score += 6.0
        else:
            score += 2.0

    if has_download_url:
        score += 5.0

    # Kid-friendly style priority: surface colorful storybook / cartoon / vector above dark oil paintings
    resolved_style = style or classify_style(title, tags, file_format)
    if resolved_style in {"watercolor", "cartoon", "vector"}:
        score += 14.0
    elif resolved_style == "classic":
        score -= 8.0

    return round(max(0.0, min(score, 100.0)), 2)
