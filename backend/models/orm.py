"""SQLAlchemy ORM models for the OSRS advisor database."""
from sqlalchemy import (
    Column, Integer, String, Float, Text, ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import relationship

from backend.database import Base


class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)

    content_methods = relationship("ContentMethod", back_populates="skill")
    skill_requirements = relationship("SkillRequirement", back_populates="skill")

    def __repr__(self) -> str:
        return f"<Skill {self.name}>"


class ContentMethod(Base):
    """A training method or money-making method."""
    __tablename__ = "content_methods"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    content_type = Column(String, nullable=False)  # 'training' | 'money_making'
    skill_id = Column(Integer, ForeignKey("skills.id"), nullable=True)
    description = Column(Text)
    wiki_url = Column(String)
    is_members = Column(Integer, nullable=False, default=1)  # 1=P2P, 0=F2P
    xp_per_hour = Column(Float)
    gp_per_hour = Column(Float)
    intensity = Column(String)  # 'afk' | 'semi-afk' | 'click-intensive'
    raw_wiki_data = Column(Text)  # JSON blob

    skill = relationship("Skill", back_populates="content_methods")
    training_tiers = relationship("TrainingTier", back_populates="content_method", cascade="all, delete-orphan")
    skill_requirements = relationship(
        "SkillRequirement",
        primaryjoin="and_(SkillRequirement.entity_type=='content', foreign(SkillRequirement.entity_id)==ContentMethod.id)",
        cascade="all, delete-orphan",
        overlaps="skill_requirements",
    )
    quest_requirements = relationship(
        "QuestRequirement",
        primaryjoin="and_(QuestRequirement.entity_type=='content', foreign(QuestRequirement.entity_id)==ContentMethod.id)",
        cascade="all, delete-orphan",
        overlaps="quest_requirements",
    )
    item_requirements = relationship(
        "ItemRequirement",
        primaryjoin="and_(ItemRequirement.entity_type=='content', foreign(ItemRequirement.entity_id)==ContentMethod.id)",
        cascade="all, delete-orphan",
        overlaps="item_requirements",
    )


class TrainingTier(Base):
    """Per-level-band XP/GP rates for a training method (e.g. 40-60 Fishing at Barbarian)."""
    __tablename__ = "training_tiers"

    id = Column(Integer, primary_key=True)
    content_id = Column(Integer, ForeignKey("content_methods.id"), nullable=False)
    level_min = Column(Integer)
    level_max = Column(Integer)
    xp_per_hour = Column(Float)
    gp_per_hour = Column(Float)
    notes = Column(Text)

    content_method = relationship("ContentMethod", back_populates="training_tiers")


class Quest(Base):
    __tablename__ = "quests"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)
    wiki_url = Column(String)
    is_members = Column(Integer, nullable=False, default=1)
    quest_points = Column(Integer, default=0)
    difficulty = Column(String)   # Novice / Intermediate / Experienced / Master / Grandmaster
    length = Column(String)       # Short / Medium / Long / Very Long
    series = Column(String)
    description = Column(Text)
    raw_wiki_data = Column(Text)  # JSON blob

    skill_requirements = relationship(
        "SkillRequirement",
        primaryjoin="and_(SkillRequirement.entity_type=='quest', foreign(SkillRequirement.entity_id)==Quest.id)",
        cascade="all, delete-orphan",
        overlaps="skill_requirements",
    )
    quest_requirements = relationship(
        "QuestRequirement",
        primaryjoin="and_(QuestRequirement.entity_type=='quest', foreign(QuestRequirement.entity_id)==Quest.id)",
        cascade="all, delete-orphan",
        overlaps="quest_requirements",
    )
    item_requirements = relationship(
        "ItemRequirement",
        primaryjoin="and_(ItemRequirement.entity_type=='quest', foreign(ItemRequirement.entity_id)==Quest.id)",
        cascade="all, delete-orphan",
        overlaps="item_requirements",
    )


class SkillRequirement(Base):
    """A skill level required by a content method or quest."""
    __tablename__ = "skill_requirements"

    id = Column(Integer, primary_key=True)
    entity_type = Column(String, nullable=False)   # 'content' | 'quest'
    entity_id = Column(Integer, nullable=False)
    skill_id = Column(Integer, ForeignKey("skills.id"), nullable=False)
    level_required = Column(Integer, nullable=False)
    is_boostable = Column(Integer, default=0)

    skill = relationship("Skill", back_populates="skill_requirements")

    @property
    def skill_name(self) -> str:
        return self.skill.name if self.skill else ""

    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "skill_id", name="uq_skill_req"),
    )


class QuestRequirement(Base):
    """A quest that must be completed before accessing content or another quest."""
    __tablename__ = "quest_requirements"

    id = Column(Integer, primary_key=True)
    entity_type = Column(String, nullable=False)   # 'content' | 'quest'
    entity_id = Column(Integer, nullable=False)
    required_quest = Column(String, nullable=False)  # quest name

    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "required_quest", name="uq_quest_req"),
    )


class ItemRequirement(Base):
    """An item needed for a content method or quest."""
    __tablename__ = "item_requirements"

    id = Column(Integer, primary_key=True)
    entity_type = Column(String, nullable=False)   # 'content' | 'quest'
    entity_id = Column(Integer, nullable=False)
    item_name = Column(String, nullable=False)
    quantity = Column(Integer, default=1)
    is_consumed = Column(Integer, default=0)
