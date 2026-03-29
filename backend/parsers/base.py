"""Abstract base parser."""
import re
from abc import ABC, abstractmethod
from typing import Any

import mwparserfromhell

from backend.scraper.wiki_client import WikiClient

# All 23 OSRS skills in canonical form
OSRS_SKILLS = [
    "Attack", "Strength", "Defence", "Ranged", "Prayer", "Magic",
    "Runecrafting", "Construction", "Hitpoints", "Agility", "Herblore",
    "Thieving", "Crafting", "Fletching", "Slayer", "Hunter", "Mining",
    "Smithing", "Fishing", "Cooking", "Firemaking", "Woodcutting", "Farming",
]

# Normalise skill names found in wiki text (handles alternate spellings/casing)
_SKILL_NORMALISE: dict[str, str] = {s.lower(): s for s in OSRS_SKILLS}
# Common alternate spellings on the wiki
_SKILL_NORMALISE.update({
    "defense": "Defence",
    "rc": "Runecrafting",
    "con": "Construction",
    "hp": "Hitpoints",
    "wc": "Woodcutting",
    "fm": "Firemaking",
})


def normalise_skill(raw: str) -> str | None:
    """Return canonical skill name or None if unrecognised."""
    return _SKILL_NORMALISE.get(raw.strip().lower())


def strip_wikitext(raw: str) -> str:
    """Strip wikitext markup from a string, leaving plain text."""
    wikicode = mwparserfromhell.parse(raw)
    return wikicode.strip_code().strip()


def parse_yes_no(value: str) -> bool:
    """Convert 'Yes'/'No'/'yes'/'no' etc. to bool (defaults True)."""
    return value.strip().lower() not in {"no", "f2p", "free", "false", "0"}


def extract_number(text: str) -> float | None:
    """Extract first numeric value (supports commas and k/m suffixes) from text."""
    text = text.replace(",", "").strip()
    match = re.search(r"([\d.]+)\s*([km]?)", text, re.IGNORECASE)
    if not match:
        return None
    val = float(match.group(1))
    suffix = match.group(2).lower()
    if suffix == "k":
        val *= 1_000
    elif suffix == "m":
        val *= 1_000_000
    return val


class BaseParser(ABC):
    def __init__(self, client: WikiClient) -> None:
        self.client = client

    @abstractmethod
    def parse_all(self) -> list[dict[str, Any]]:
        """Fetch and parse all relevant wiki pages, returning structured records."""
        ...
