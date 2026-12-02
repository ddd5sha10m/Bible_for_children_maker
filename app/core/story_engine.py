"""Story Engine: Chinese search, alias resolution, teaching-point lookup, and English keyword mapping."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Optional

from app.database.models import Story, StoryScene, StorySearchMatch
from app.database.repositories import StoryRepository

try:
    from rapidfuzz import fuzz as _rapidfuzz
except ImportError:  # pragma: no cover - fallback when rapidfuzz is not installed yet
    _rapidfuzz = None


def _normalize_text(text: str) -> str:
    return "".join(text.strip().lower().split())


def _similarity_score(a: str, b: str) -> float:
    """Return a 0-100 similarity score using RapidFuzz when available, else difflib + char overlap."""
    if not a or not b:
        return 0.0
    if _rapidfuzz is not None:
        return float(max(_rapidfuzz.WRatio(a, b), _rapidfuzz.partial_ratio(a, b) * 0.9))

    seq_ratio = SequenceMatcher(None, a, b).ratio() * 100.0
    set_a, set_b = set(a), set(b)
    overlap = (len(set_a & set_b) / max(len(set_a), 1)) * 100.0
    return max(seq_ratio, overlap * 0.78)


class StoryEngine:
    """Core story index, Chinese-to-English keyword mapper, and scene lookup service."""

    def __init__(self, repository: StoryRepository) -> None:
        self._repo = repository

    def list_stories(self, testament: Optional[str] = None) -> list[Story]:
        return self._repo.list_stories(active_only=True, testament=testament)

    def get_story_with_scenes(self, story_id: str) -> tuple[Optional[Story], list[StoryScene]]:
        story = self._repo.get_story(story_id)
        if not story:
            return None, []
        scenes = self._repo.get_scenes_for_story(story_id)
        return story, scenes

    def search(
        self,
        query: str,
        limit: int = 5,
        min_score: float = 45.0,
        record_history: bool = True,
    ) -> list[StorySearchMatch]:
        """Search stories by Traditional Chinese title, aliases, scenes, teaching points, or English terms."""
        norm_q = _normalize_text(query)
        if not norm_q:
            return []

        stories = self._repo.list_stories(active_only=True)
        matches: list[StorySearchMatch] = []

        for story in stories:
            scenes = self._repo.get_scenes_for_story(story.id)
            best_score = 0.0
            best_type = ""
            best_text = ""

            norm_title = _normalize_text(story.title_zh)
            norm_en = _normalize_text(story.title_en)
            norm_ref = _normalize_text(story.bible_reference)

            # 1. Exact Chinese title
            if norm_q == norm_title:
                best_score, best_type, best_text = 100.0, "exact_title", story.title_zh
            # 2. Exact Chinese alias
            else:
                for alias in story.aliases:
                    norm_alias = _normalize_text(alias)
                    if norm_q == norm_alias:
                        best_score, best_type, best_text = 96.0, "exact_alias", alias
                        break

            # 3. Substring matches on title / alias / Bible reference / English title
            if best_score < 95.0:
                if norm_q in norm_title or norm_title in norm_q:
                    score = 92.0 if norm_q in norm_title else 88.0
                    if score > best_score:
                        best_score, best_type, best_text = score, "substring", story.title_zh

                for alias in story.aliases:
                    norm_alias = _normalize_text(alias)
                    if norm_q in norm_alias or norm_alias in norm_q:
                        score = 89.0 if norm_q in norm_alias else 85.0
                        if score > best_score:
                            best_score, best_type, best_text = score, "substring", alias

                if norm_q in norm_ref:
                    if 82.0 > best_score:
                        best_score, best_type, best_text = 82.0, "bible_reference", story.bible_reference

                if norm_q in norm_en or any(norm_q in _normalize_text(k) for k in story.keywords_en):
                    if 84.0 > best_score:
                        best_score, best_type, best_text = 84.0, "keyword", story.title_en

            # 4. Scene teaching points (e.g., 勇敢、忍耐、恩典), key verses, scene titles & summary
            if best_score < 84.0:
                for scene in scenes:
                    for pt in scene.teaching_points:
                        norm_pt = _normalize_text(pt)
                        if norm_q == norm_pt:
                            if 86.0 > best_score:
                                best_score, best_type, best_text = 86.0, "teaching_point", pt
                        elif norm_q in norm_pt or norm_pt in norm_q:
                            if 81.0 > best_score:
                                best_score, best_type, best_text = 81.0, "teaching_point", pt
                    if norm_q in _normalize_text(scene.title_zh) and 80.0 > best_score:
                        best_score, best_type, best_text = 80.0, "scene", scene.title_zh
                    if norm_q in _normalize_text(scene.key_verse) and 78.0 > best_score:
                        best_score, best_type, best_text = 78.0, "key_verse", scene.key_verse
                if norm_q in _normalize_text(story.summary) and 74.0 > best_score:
                    best_score, best_type, best_text = 74.0, "summary", story.title_zh

            # 5. Fuzzy similarity on title & aliases
            if best_score < 80.0:
                candidates = [story.title_zh, *story.aliases, *(s.title_zh for s in scenes)]
                for candidate in candidates:
                    sim = _similarity_score(norm_q, _normalize_text(candidate))
                    if sim > best_score:
                        best_score, best_type, best_text = sim, "fuzzy", candidate

            if best_score >= min_score:
                matches.append(
                    StorySearchMatch(
                        story=story,
                        score=round(best_score, 2),
                        match_type=best_type,
                        matched_text=best_text,
                        scenes=scenes,
                    )
                )

        matches.sort(key=lambda m: (-m.score, m.story.id))
        top_matches = matches[:limit]

        if record_history:
            top_id = top_matches[0].story.id if top_matches else None
            self._repo.record_search(query, matched_story_id=top_id)

        return top_matches

    def search_by_teaching_point(self, teaching_point: str) -> list[tuple[Story, list[StoryScene]]]:
        """Find all stories and specific scenes that highlight a teaching theme (e.g., 勇敢, 忍耐, 恩典)."""
        norm_q = _normalize_text(teaching_point)
        if not norm_q:
            return []
        results: list[tuple[Story, list[StoryScene]]] = []
        for story in self._repo.list_stories(active_only=True):
            matched_scenes = [
                sc
                for sc in self._repo.get_scenes_for_story(story.id)
                if any(norm_q in _normalize_text(pt) for pt in sc.teaching_points)
            ]
            if matched_scenes:
                results.append((story, matched_scenes))
        return results

    def suggest(self, prefix: str, limit: int = 6) -> list[Story]:
        """FR-004: Fast autocomplete suggestions while the user types."""
        matches = self.search(prefix, limit=limit, min_score=40.0, record_history=False)
        return [m.story for m in matches]

    def did_you_mean(self, query: str) -> Optional[StorySearchMatch]:
        """Return a suggested story when the user enters a colloquial description or alias."""
        matches = self.search(query, limit=1, min_score=50.0, record_history=False)
        if not matches:
            return None
        top = matches[0]
        if top.match_type == "exact_title":
            return None
        return top

    def get_english_keywords(self, story_id: str, scene_id: Optional[str] = None) -> list[str]:
        """FR-003: Return ordered, deduplicated English keywords for external image connectors."""
        story = self._repo.get_story(story_id)
        if not story:
            return []

        keywords: list[str] = []
        if scene_id:
            scene = self._repo.get_scene(scene_id)
            if scene and scene.story_id == story_id:
                keywords.extend(scene.keywords_en)

        keywords.extend(story.keywords_en)

        seen: set[str] = set()
        ordered: list[str] = []
        for kw in keywords:
            key = kw.strip().lower()
            if key and key not in seen:
                seen.add(key)
                ordered.append(kw.strip())
        return ordered
