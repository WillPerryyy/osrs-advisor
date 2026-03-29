"""Accessibility filtering engine.

Given a PlayerProfile, determines which content methods and quests are:
  - accessible   : all requirements met right now
  - nearly       : exactly 1 requirement unmet (actionable "work towards" list)
  - inaccessible : 2+ requirements unmet (not surfaced to player)
"""
from typing import Optional

from sqlalchemy.orm import Session

from backend.models.orm import ContentMethod, Quest, SkillRequirement, QuestRequirement
from backend.models.schema import (
    AccessibleItem,
    MissingRequirement,
    PlayerProfile,
    SkillRequirementOut,
    QuestRequirementOut,
)


# ---------------------------------------------------------------------------
# Core requirement checker
# ---------------------------------------------------------------------------

def _check_requirements(
    profile: PlayerProfile,
    skill_reqs: list[SkillRequirement],
    quest_reqs: list[QuestRequirement],
    is_members: int,
) -> list[MissingRequirement]:
    """Return list of unmet requirements. Empty list = fully accessible."""
    missing: list[MissingRequirement] = []

    # Membership gate
    if is_members and not profile.is_members:
        missing.append(MissingRequirement(
            type="membership",
            description="Members (P2P) only",
        ))

    # Skill requirements
    for sr in skill_reqs:
        have = profile.levels.get(sr.skill.name, 1)
        if have < sr.level_required:
            missing.append(MissingRequirement(
                type="skill",
                description=f"{sr.skill.name} {sr.level_required} (have {have})",
            ))

    # Quest requirements
    completed = set(profile.completed_quests)
    for qr in quest_reqs:
        if qr.required_quest not in completed:
            missing.append(MissingRequirement(
                type="quest",
                description=f"Quest: {qr.required_quest}",
            ))

    return missing


# ---------------------------------------------------------------------------
# Content methods (training + money making)
# ---------------------------------------------------------------------------

def get_content_for_profile(
    profile: PlayerProfile,
    db: Session,
    content_type: Optional[str] = None,
) -> tuple[list[AccessibleItem], list[AccessibleItem]]:
    """Return (accessible, nearly_accessible) for content methods.

    nearly_accessible = exactly 1 unmet requirement.
    """
    q = db.query(ContentMethod)
    if content_type:
        q = q.filter(ContentMethod.content_type == content_type)

    accessible: list[AccessibleItem] = []
    nearly: list[AccessibleItem] = []

    for method in q.all():
        skill_reqs = db.query(SkillRequirement).filter_by(
            entity_type="content", entity_id=method.id
        ).all()
        quest_reqs = db.query(QuestRequirement).filter_by(
            entity_type="content", entity_id=method.id
        ).all()

        missing = _check_requirements(
            profile, skill_reqs, quest_reqs, method.is_members
        )

        item = AccessibleItem(
            id=method.id,
            name=method.name,
            wiki_url=method.wiki_url,
            content_type=method.content_type,
            skill_name=method.skill.name if method.skill else None,
            xp_per_hour=method.xp_per_hour,
            gp_per_hour=method.gp_per_hour,
            quest_points=None,
            difficulty=None,
            length=None,
            series=None,
            intensity=method.intensity,
            description=method.description,
            is_members=method.is_members,
            skill_requirements=[
                SkillRequirementOut(
                    skill_id=sr.skill_id,
                    skill_name=sr.skill.name,
                    level_required=sr.level_required,
                    is_boostable=sr.is_boostable,
                ) for sr in skill_reqs
            ],
            quest_requirements=[
                QuestRequirementOut(required_quest=qr.required_quest)
                for qr in quest_reqs
            ],
            missing=missing,
        )

        if not missing:
            accessible.append(item)
        elif len(missing) == 1:
            nearly.append(item)

    # Sort: training by xp_per_hour desc; money by gp_per_hour desc
    def sort_key(i: AccessibleItem) -> float:
        if content_type == "money_making":
            return -(i.gp_per_hour or 0)
        return -(i.xp_per_hour or 0)

    accessible.sort(key=sort_key)
    nearly.sort(key=sort_key)

    return accessible, nearly


# ---------------------------------------------------------------------------
# Quests
# ---------------------------------------------------------------------------

def get_quests_for_profile(
    profile: PlayerProfile,
    db: Session,
) -> tuple[list[AccessibleItem], list[AccessibleItem]]:
    """Return (accessible, nearly_accessible) quests.

    Completed quests are excluded from both lists.
    """
    completed = set(profile.completed_quests)
    accessible: list[AccessibleItem] = []
    nearly: list[AccessibleItem] = []

    for quest in db.query(Quest).all():
        if quest.name in completed:
            continue

        skill_reqs = db.query(SkillRequirement).filter_by(
            entity_type="quest", entity_id=quest.id
        ).all()
        quest_reqs = db.query(QuestRequirement).filter_by(
            entity_type="quest", entity_id=quest.id
        ).all()

        missing = _check_requirements(
            profile, skill_reqs, quest_reqs, quest.is_members
        )

        item = AccessibleItem(
            id=quest.id,
            name=quest.name,
            wiki_url=quest.wiki_url,
            content_type="quest",
            skill_name=None,
            xp_per_hour=None,
            gp_per_hour=None,
            quest_points=quest.quest_points,
            difficulty=quest.difficulty,
            length=quest.length,
            series=quest.series,
            intensity=None,
            description=quest.description,
            is_members=quest.is_members,
            skill_requirements=[
                SkillRequirementOut(
                    skill_id=sr.skill_id,
                    skill_name=sr.skill.name,
                    level_required=sr.level_required,
                    is_boostable=sr.is_boostable,
                ) for sr in skill_reqs
            ],
            quest_requirements=[
                QuestRequirementOut(required_quest=qr.required_quest)
                for qr in quest_reqs
            ],
            missing=missing,
        )

        if not missing:
            accessible.append(item)
        elif len(missing) == 1:
            nearly.append(item)

    # Sort accessible by quest_points desc, then name
    accessible.sort(key=lambda q: (-( q.quest_points or 0), q.name))
    nearly.sort(key=lambda q: q.missing[0].description)

    return accessible, nearly
