"""Pydantic response models."""
from typing import Optional
from pydantic import BaseModel, field_validator


class SkillOut(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}


class SkillRequirementOut(BaseModel):
    skill_id: int
    skill_name: str
    level_required: int
    is_boostable: int

    model_config = {"from_attributes": True}


class QuestRequirementOut(BaseModel):
    required_quest: str

    model_config = {"from_attributes": True}


class ContentMethodOut(BaseModel):
    id: int
    name: str
    content_type: str
    skill_id: Optional[int]
    wiki_url: Optional[str]
    is_members: int
    xp_per_hour: Optional[float]
    gp_per_hour: Optional[float]
    intensity: Optional[str]
    skill_requirements: list[SkillRequirementOut] = []
    quest_requirements: list[QuestRequirementOut] = []

    model_config = {"from_attributes": True}


class QuestOut(BaseModel):
    id: int
    name: str
    wiki_url: Optional[str]
    is_members: int
    quest_points: int
    difficulty: Optional[str]
    length: Optional[str]
    series: Optional[str]
    skill_requirements: list[SkillRequirementOut] = []
    quest_requirements: list[QuestRequirementOut] = []

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Tranche 2 — player profile + filter response
# ---------------------------------------------------------------------------

class PlayerProfile(BaseModel):
    username: Optional[str] = None
    is_members: bool = True
    levels: dict[str, int] = {}       # {"Attack": 70, "Strength": 80, ...}
    completed_quests: list[str] = []
    gp_budget: int = 0                # GP available to invest in gear

    @field_validator("levels")
    @classmethod
    def clamp_levels(cls, v: dict[str, int]) -> dict[str, int]:
        return {k: max(1, min(99, val)) for k, val in v.items()}

    @field_validator("gp_budget")
    @classmethod
    def non_negative_budget(cls, v: int) -> int:
        return max(0, v)


class MissingRequirement(BaseModel):
    type: str         # "skill" | "quest" | "membership"
    description: str  # "Attack 60 (have 45)" or "Quest: Dragon Slayer I"


class AccessibleItem(BaseModel):
    id: int
    name: str
    wiki_url: Optional[str]
    content_type: Optional[str]   # "training" | "money_making" | "quest"
    skill_name: Optional[str]     # primary skill for training methods
    xp_per_hour: Optional[float]
    gp_per_hour: Optional[float]
    quest_points: Optional[int]   # for quests
    difficulty: Optional[str]     # for quests
    length: Optional[str]         # for quests: Short / Medium / Long / Very Long
    series: Optional[str]         # for quests: quest series name
    intensity: Optional[str]
    description: Optional[str]    # wiki description snippet
    is_members: int
    skill_requirements: list[SkillRequirementOut] = []   # all reqs (met + unmet)
    quest_requirements: list[QuestRequirementOut] = []
    missing: list[MissingRequirement] = []  # empty = fully accessible


class ProfileCheckResponse(BaseModel):
    accessible_training: list[AccessibleItem]
    accessible_money: list[AccessibleItem]
    accessible_quests: list[AccessibleItem]
    nearly_accessible_training: list[AccessibleItem]   # exactly 1 missing req
    nearly_accessible_quests: list[AccessibleItem]
    counts: dict[str, int]   # summary counts for the UI
    profile: PlayerProfile
