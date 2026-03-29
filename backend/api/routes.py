"""API routes — Tranche 2: player profile filtering + hiscores import."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.logic.filters import get_content_for_profile, get_quests_for_profile
from backend.logic.hiscores import fetch_hiscores
from backend.models import orm
from backend.models.schema import (
    ContentMethodOut,
    PlayerProfile,
    ProfileCheckResponse,
    QuestOut,
    SkillOut,
)

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------

@router.get("/skills", response_model=list[SkillOut])
def list_skills(db: Session = Depends(get_db)):
    """Return all 23 OSRS skills."""
    return db.query(orm.Skill).order_by(orm.Skill.name).all()


@router.get("/quests", response_model=list[QuestOut])
def list_quests(
    members: Optional[bool] = None,
    difficulty: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Return all quests with optional filtering."""
    q = db.query(orm.Quest)
    if members is not None:
        q = q.filter(orm.Quest.is_members == int(members))
    if difficulty:
        q = q.filter(orm.Quest.difficulty.ilike(difficulty))
    return q.order_by(orm.Quest.name).all()


@router.get("/quests/{quest_id}", response_model=QuestOut)
def get_quest(quest_id: int, db: Session = Depends(get_db)):
    quest = db.query(orm.Quest).filter_by(id=quest_id).first()
    if not quest:
        raise HTTPException(404, "Quest not found")
    return quest


@router.get("/content", response_model=list[ContentMethodOut])
def list_content(
    skill: Optional[str] = None,
    type: Optional[str] = None,
    members: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    """Return content methods with optional filtering."""
    q = db.query(orm.ContentMethod)
    if skill:
        skill_row = db.query(orm.Skill).filter_by(name=skill).first()
        if not skill_row:
            raise HTTPException(404, f"Skill '{skill}' not found")
        q = q.filter(orm.ContentMethod.skill_id == skill_row.id)
    if type:
        q = q.filter(orm.ContentMethod.content_type == type)
    if members is not None:
        q = q.filter(orm.ContentMethod.is_members == int(members))
    return q.order_by(orm.ContentMethod.xp_per_hour.desc().nullslast()).all()


# ---------------------------------------------------------------------------
# Player profile — core Tranche 2 endpoint
# ---------------------------------------------------------------------------

@router.post("/player/check", response_model=ProfileCheckResponse)
def check_player(profile: PlayerProfile, db: Session = Depends(get_db)):
    """Given a player profile, return accessible + nearly-accessible content.

    Returns:
      accessible_training    — training methods the player can do right now
      accessible_money       — money-making methods available right now
      accessible_quests      — quests the player can start right now
      nearly_accessible_*    — content missing exactly 1 requirement
      counts                 — summary counts for the UI header
    """
    accessible_t, nearly_t = get_content_for_profile(profile, db, "training")
    accessible_m, nearly_m = get_content_for_profile(profile, db, "money_making")
    accessible_q, nearly_q = get_quests_for_profile(profile, db)

    return ProfileCheckResponse(
        accessible_training=accessible_t,
        accessible_money=accessible_m,
        accessible_quests=accessible_q,
        nearly_accessible_training=nearly_t,
        nearly_accessible_quests=nearly_q,
        counts={
            "training": len(accessible_t),
            "money": len(accessible_m),
            "quests": len(accessible_q),
            "nearly_training": len(nearly_t),
            "nearly_quests": len(nearly_q),
        },
        profile=profile,
    )


# ---------------------------------------------------------------------------
# OSRS hiscores import
# ---------------------------------------------------------------------------

@router.get("/hiscores/{username}")
def get_hiscores(username: str):
    """Proxy OSRS hiscores — returns {skill_name: level} dict.

    Used by the frontend 'Import from hiscores' button.
    """
    return fetch_hiscores(username)


# ---------------------------------------------------------------------------
# Recommendations stub (Tranche 4)
# ---------------------------------------------------------------------------

@router.get("/recommend")
def recommend(
    skill: Optional[str] = None,
    goal: Optional[str] = None,
):
    return {
        "status": "stub — recommendations coming in Tranche 4",
        "params": {"skill": skill, "goal": goal},
    }
