"""Main ingestion orchestrator.

Runs all parsers in sequence and writes results to the SQLite database.
Uses a delete-and-reinsert strategy per category so reruns are idempotent.
"""
import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.database import SessionLocal, init_db
from backend.models.orm import (
    ContentMethod,
    ItemRequirement,
    Quest,
    QuestRequirement,
    Skill,
    SkillRequirement,
    TrainingTier,
)
from backend.parsers.base import OSRS_SKILLS
from backend.parsers.money_making import MoneyMakingParser
from backend.parsers.quests import QuestParser
from backend.parsers.training import SkillTrainingParser
from backend.scraper.wiki_client import WikiClient

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Skill seeding
# ---------------------------------------------------------------------------

def seed_skills(db: Session) -> dict[str, int]:
    """Ensure all 23 OSRS skills exist, return name→id map."""
    existing = {s.name: s.id for s in db.query(Skill).all()}
    for name in OSRS_SKILLS:
        if name not in existing:
            skill = Skill(name=name)
            db.add(skill)
    db.commit()
    return {s.name: s.id for s in db.query(Skill).all()}


# ---------------------------------------------------------------------------
# Quest insertion
# ---------------------------------------------------------------------------

def _insert_quests(db: Session, records: list[dict[str, Any]], skill_map: dict[str, int]) -> None:
    logger.info("Clearing existing quests...")
    db.query(SkillRequirement).filter_by(entity_type="quest").delete()
    db.query(QuestRequirement).filter_by(entity_type="quest").delete()
    db.query(ItemRequirement).filter_by(entity_type="quest").delete()
    db.query(Quest).delete()
    db.commit()

    for rec in records:
        quest = Quest(
            name=rec["name"],
            wiki_url=rec.get("wiki_url"),
            is_members=rec.get("is_members", 1),
            quest_points=rec.get("quest_points", 0),
            difficulty=rec.get("difficulty"),
            length=rec.get("length"),
            series=rec.get("series"),
            description=rec.get("description"),
            raw_wiki_data=rec.get("raw_wiki_data"),
        )
        db.add(quest)
        db.flush()  # get quest.id

        seen_skills: set[int] = set()
        for sr in rec.get("skill_requirements", []):
            skill_id = skill_map.get(sr["skill_name"])
            if skill_id and skill_id not in seen_skills:
                seen_skills.add(skill_id)
                db.add(SkillRequirement(
                    entity_type="quest",
                    entity_id=quest.id,
                    skill_id=skill_id,
                    level_required=sr["level_required"],
                    is_boostable=sr.get("is_boostable", 0),
                ))

        seen_quests: set[str] = set()
        for qr in rec.get("quest_requirements", []):
            if qr not in seen_quests:
                seen_quests.add(qr)
                db.add(QuestRequirement(
                    entity_type="quest",
                    entity_id=quest.id,
                    required_quest=qr,
                ))

        for ir in rec.get("item_requirements", []):
            db.add(ItemRequirement(
                entity_type="quest",
                entity_id=quest.id,
                item_name=ir["item_name"],
                quantity=ir.get("quantity", 1),
                is_consumed=ir.get("is_consumed", 0),
            ))

    db.commit()
    logger.info("Inserted %d quests", len(records))


# ---------------------------------------------------------------------------
# Content method insertion (training + money making)
# ---------------------------------------------------------------------------

def _insert_content_methods(
    db: Session,
    records: list[dict[str, Any]],
    skill_map: dict[str, int],
    content_type: str,
) -> None:
    logger.info("Clearing existing %s methods...", content_type)
    existing_ids = [
        row[0] for row in
        db.query(ContentMethod.id).filter_by(content_type=content_type).all()
    ]
    if existing_ids:
        db.query(SkillRequirement).filter(
            SkillRequirement.entity_type == "content",
            SkillRequirement.entity_id.in_(existing_ids),
        ).delete(synchronize_session=False)
        db.query(QuestRequirement).filter(
            QuestRequirement.entity_type == "content",
            QuestRequirement.entity_id.in_(existing_ids),
        ).delete(synchronize_session=False)
        db.query(ItemRequirement).filter(
            ItemRequirement.entity_type == "content",
            ItemRequirement.entity_id.in_(existing_ids),
        ).delete(synchronize_session=False)
        db.query(TrainingTier).filter(
            TrainingTier.content_id.in_(existing_ids),
        ).delete(synchronize_session=False)
    db.query(ContentMethod).filter_by(content_type=content_type).delete()
    db.commit()

    inserted = 0
    for rec in records:
        skill_name = rec.get("skill_name")
        skill_id = skill_map.get(skill_name) if skill_name else None

        method = ContentMethod(
            name=rec["name"],
            content_type=content_type,
            skill_id=skill_id,
            description=rec.get("description"),
            wiki_url=rec.get("wiki_url"),
            is_members=rec.get("is_members", 1),
            xp_per_hour=rec.get("xp_per_hour"),
            gp_per_hour=rec.get("gp_per_hour"),
            intensity=rec.get("intensity"),
            raw_wiki_data=rec.get("raw_wiki_data"),
        )
        db.add(method)
        db.flush()

        seen_skills: set[int] = set()
        for sr in rec.get("skill_requirements", []):
            sid = skill_map.get(sr["skill_name"])
            if sid and sid not in seen_skills:
                seen_skills.add(sid)
                db.add(SkillRequirement(
                    entity_type="content",
                    entity_id=method.id,
                    skill_id=sid,
                    level_required=sr["level_required"],
                    is_boostable=sr.get("is_boostable", 0),
                ))

        for qr in rec.get("quest_requirements", []):
            db.add(QuestRequirement(
                entity_type="content",
                entity_id=method.id,
                required_quest=qr,
            ))

        for ir in rec.get("item_requirements", []):
            db.add(ItemRequirement(
                entity_type="content",
                entity_id=method.id,
                item_name=ir["item_name"],
                quantity=ir.get("quantity", 1),
                is_consumed=ir.get("is_consumed", 0),
            ))

        for tier in rec.get("training_tiers", []):
            db.add(TrainingTier(
                content_id=method.id,
                level_min=tier.get("level_min"),
                level_max=tier.get("level_max"),
                xp_per_hour=tier.get("xp_per_hour"),
                gp_per_hour=tier.get("gp_per_hour"),
                notes=tier.get("notes"),
            ))

        inserted += 1

    db.commit()
    logger.info("Inserted %d %s methods", inserted, content_type)


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------

def run_ingestion(
    do_quests: bool = True,
    do_training: bool = True,
    do_money: bool = True,
    rate_limit: float | None = None,
) -> None:
    """Run the full ingestion pipeline."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    logger.info("=== OSRS Advisor — Data Ingestion ===")
    init_db()

    client = WikiClient(rate_limit=rate_limit)
    db = SessionLocal()

    try:
        skill_map = seed_skills(db)
        logger.info("Skills seeded: %d", len(skill_map))

        if do_quests:
            logger.info("--- Ingesting Quests ---")
            records = QuestParser(client).parse_all()
            _insert_quests(db, records, skill_map)

        if do_training:
            logger.info("--- Ingesting Training Methods ---")
            records = SkillTrainingParser(client).parse_all()
            _insert_content_methods(db, records, skill_map, "training")

        if do_money:
            logger.info("--- Ingesting Money-Making Methods ---")
            records = MoneyMakingParser(client).parse_all()
            _insert_content_methods(db, records, skill_map, "money_making")

        logger.info("=== Ingestion complete ===")

    finally:
        db.close()
