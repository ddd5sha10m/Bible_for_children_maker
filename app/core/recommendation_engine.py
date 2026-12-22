"""Rule-based preschool activity recommendation engine (V2.0 Section 6, no AI required)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from app.database.models import Activity, ActivityMaterial, LessonConditions, ParentGuide, Story, StoryScene
from app.database.repositories import ActivityRepository, StoryRepository

ACTIVITY_TYPE_LABELS_ZH = {
    "worship": "詩歌與敬拜",
    "movement": "肢體遊戲",
    "story_interaction": "故事互動",
    "picture_book": "品格繪本",
    "role_play": "角色扮演",
    "craft": "美勞手作",
    "parent_child": "親子互動",
    "discussion": "情境討論",
    "sensory": "感統探索",
}


@dataclass
class ActivityRecommendation:
    """Output of the rule-based recommendation engine (Section 6.3)."""

    story: Story
    worship_activity: Optional[Activity]
    primary_activity: Optional[Activity]
    backup_activity: Optional[Activity]
    materials_summary: list[ActivityMaterial] = field(default_factory=list)
    parent_guide: Optional[ParentGuide] = None
    notes: list[str] = field(default_factory=list)


class RecommendationEngine:
    """Recommends age-appropriate 3-6 year-old activities based on story, themes, and prep constraints."""

    def __init__(
        self,
        story_repo: StoryRepository,
        activity_repo: ActivityRepository,
    ) -> None:
        self._story_repo = story_repo
        self._activity_repo = activity_repo

    def _collect_story_themes(self, story: Story, scenes: list[StoryScene]) -> set[str]:
        themes = {story.category}
        for sc in scenes:
            themes.update(sc.teaching_points)
        return {t.strip() for t in themes if t.strip()}

    def _score_activity(
        self,
        act: Activity,
        story: Story,
        story_themes: set[str],
        cond: LessonConditions,
    ) -> float:
        score = 20.0

        # 1. Direct story match vs theme overlap
        if story.id in act.story_ids:
            score += 45.0
        elif "*" in act.story_ids:
            score += 10.0

        overlap = sum(
            1 for t in act.themes if any(t in st or st in t for st in story_themes)
        )
        score += min(overlap * 14.0, 35.0)

        # 2. Prep time & difficulty constraint (Section 6.2)
        if act.prep_minutes <= cond.prep_minutes:
            score += 10.0
        else:
            score -= 25.0
        if cond.prep_minutes <= 15:
            if act.prep_difficulty == "低":
                score += 15.0
            elif act.prep_difficulty == "高":
                score -= 25.0

        # 3. Teacher count (1 teacher -> favor easy-to-manage, low-prep activities)
        if cond.teacher_count <= 1:
            if act.prep_difficulty == "低" and act.activity_type != "craft":
                score += 10.0
            elif act.activity_type == "craft":
                score -= 10.0

        # 4. Age profile (Section 6.2)
        if cond.age_profile == "3-4較多":
            if "3-4" in act.age_groups:
                score += 10.0
            if act.activity_type in {"movement", "story_interaction", "worship", "sensory"}:
                score += 12.0
            if act.activity_type == "discussion":
                score -= 12.0
        elif cond.age_profile == "5-6較多":
            if "5-6" in act.age_groups:
                score += 10.0
            if act.activity_type in {"role_play", "discussion", "picture_book"}:
                score += 12.0

        # 5. Craft preference
        if cond.craft_pref == "希望安排" and act.activity_type == "craft":
            score += 22.0

        # 6. Energy preference
        if cond.energy_pref != "混合":
            if act.energy_level == cond.energy_pref:
                score += 10.0
            elif act.energy_level != "混合":
                score -= 8.0

        # 7. Parent participation preference
        if cond.parent_mode == "部分共同參與" and act.activity_type == "parent_child":
            score += 12.0

        return score

    def build_parent_guide(self, story: Story, scenes: list[StoryScene]) -> ParentGuide:
        """Module 5: Auto-generate a 3-5 minute zero-purchase family extension card."""
        first_scene = scenes[0] if scenes else None
        key_points = []
        for sc in scenes:
            for pt in sc.teaching_points:
                if pt not in key_points:
                    key_points.append(pt)
        theme_str = "、".join(key_points[:3]) if key_points else "愛與信靠"
        memory = story.memory_verse_simple or (first_scene.key_verse if first_scene else "")
        core = story.core_message or story.summary

        return ParentGuide(
            story_title_zh=story.title_zh,
            story_summary=story.summary,
            core_message=core,
            memory_verse=memory,
            discussion_question=f"在《{story.title_zh}》的故事裡，你最喜歡哪一個畫面？我們這週可以怎麼練習「{theme_str}」呢？",
            home_activity=f"睡前花 3 分鐘，請孩子用自己的話或動作演一段《{story.title_zh}》，家長只需開心拍手鼓勵，不需準備任何材料。",
            prayer_prompt=f"親愛的天父，謝謝你透過《{story.title_zh}》提醒我們「{core}」，求你這週陪伴我們全家人平安喜樂。奉耶穌的名禱告，阿們！",
            estimated_minutes="3–5 分鐘",
        )

    def recommend(self, cond: LessonConditions) -> ActivityRecommendation:
        story = self._story_repo.get_story(cond.story_id)
        if not story:
            raise ValueError(f"找不到故事 ID：{cond.story_id}")
        scenes = self._story_repo.get_scenes_for_story(story.id)
        story_themes = self._collect_story_themes(story, scenes)
        all_activities = self._activity_repo.list_activities()

        # Separate worship activities vs main/backup candidates
        worship_pool = [a for a in all_activities if a.activity_type == "worship"]
        main_pool = [a for a in all_activities if a.activity_type != "worship"]

        if cond.craft_pref == "避免":
            main_pool = [a for a in main_pool if a.activity_type != "craft"]
        if cond.parent_mode == "不安排":
            main_pool = [a for a in main_pool if a.activity_type != "parent_child"]

        worship_ranked = sorted(
            worship_pool,
            key=lambda a: (-self._score_activity(a, story, story_themes, cond), a.id),
        )
        main_ranked = sorted(
            main_pool,
            key=lambda a: (-self._score_activity(a, story, story_themes, cond), a.id),
        )

        worship = worship_ranked[0] if worship_ranked else None
        primary = main_ranked[0] if main_ranked else None
        # Choose a backup activity with a different activity_type from primary for variety
        backup = next(
            (a for a in main_ranked[1:] if primary is None or a.activity_type != primary.activity_type),
            main_ranked[1] if len(main_ranked) > 1 else None,
        )

        # Merge unique materials from worship + primary
        materials_map: dict[str, ActivityMaterial] = {}
        for chosen in (worship, primary):
            if chosen:
                for mat in chosen.materials:
                    if mat.name not in materials_map:
                        materials_map[mat.name] = mat

        notes: list[str] = []
        if cond.teacher_count <= 1:
            notes.append("單一教師帶領模式：已優先挑選低準備、單一空間易控場的活動。")
        if cond.parent_mode != "部分共同參與":
            notes.append("無須家長全程陪同：所有推薦活動皆支援幼兒獨立參與。")
        if primary and primary.duration_minutes > 20:
            notes.append(f"提醒：主要活動《{primary.title_zh}》預計 {primary.duration_minutes} 分鐘，建議彈性調整時間避免超時。")

        return ActivityRecommendation(
            story=story,
            worship_activity=worship,
            primary_activity=primary,
            backup_activity=backup,
            materials_summary=list(materials_map.values()),
            parent_guide=self.build_parent_guide(story, scenes),
            notes=notes,
        )
