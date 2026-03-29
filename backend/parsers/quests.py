"""Parser for OSRS quest pages.

The OSRS wiki splits quest data across three templates:
  {{Infobox Quest}}    — basic metadata (name, number, members, series)
  {{Quest details}}    — requirements (wikitext block), items, difficulty, length
  {{Quest rewards}}    — quest points (qp=), XP rewards

Skill requirements live inside the `requirements` param of {{Quest details}}
as {{SCP|SkillName|Level}} templates.
Quest prerequisites appear as wikilinks in the same block.
"""
import json
import logging
import re
from typing import Any

import mwparserfromhell

from backend.config import settings
from backend.parsers.base import (
    BaseParser,
    extract_number,
    normalise_skill,
    parse_yes_no,
    strip_wikitext,
)
from backend.scraper.wiki_client import WikiClient

logger = logging.getLogger(__name__)

# Matches "[[Some Quest Name]]" or "[[Some Quest Name|display]]"
_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")


def _extract_wikilinks(text: str) -> list[str]:
    """Return all link targets from wikitext (strips File: and Category: prefixes)."""
    links = []
    for match in _WIKILINK_RE.finditer(text):
        target = match.group(1).strip()
        if ":" in target:  # skip File:, Category:, etc.
            continue
        links.append(target)
    return links


def _parse_scp_skill_reqs(wikitext_block: str) -> list[dict]:
    """Extract {{SCP|SkillName|Level}} templates from a requirements block.

    SCP = Skill/Combat/Prayer requirement template used throughout the OSRS wiki.
    Examples:
      {{SCP|Crafting|8}}  → Crafting 8
      {{SCP|Quest|32}}    → 32 Quest Points (skip — not a skill)
      {{SCP|Combat|45}}   → skip — combat level, not a trainable skill
    """
    reqs: list[dict] = []
    seen: set[tuple] = set()

    wikicode = mwparserfromhell.parse(wikitext_block)
    for tpl in wikicode.filter_templates():
        if tpl.name.strip().upper() != "SCP":
            continue
        params = [str(p.value).strip() for p in tpl.params]
        if len(params) < 2:
            continue
        skill_raw, level_raw = params[0], params[1]
        skill_name = normalise_skill(skill_raw)
        if not skill_name:
            continue  # Quest points, Combat, etc.
        try:
            level = int(level_raw.replace(",", ""))
        except ValueError:
            continue
        if not (1 <= level <= 99):
            continue
        # Check if the surrounding text mentions "boost"
        is_boostable = 0
        key = (skill_name, level)
        if key not in seen:
            seen.add(key)
            reqs.append({
                "skill_name": skill_name,
                "level_required": level,
                "is_boostable": is_boostable,
            })
    return reqs


def _parse_quest_prereqs_from_block(wikitext_block: str) -> list[str]:
    """Extract quest prerequisites from a requirements wikitext block.

    On the OSRS wiki, quest prereqs appear as [[WikiLinks]] in the bullet list
    BEFORE any {{SCP|SkillName|Level}} skill requirement templates. We extract
    only those early links.
    """
    # Take only the portion before the first {{SCP|...}} or {{Questreqstart}}
    cutoff = len(wikitext_block)
    for marker in ["{{SCP|", "{{Questreqstart", "{{scp|"]:
        idx = wikitext_block.find(marker)
        if idx != -1:
            cutoff = min(cutoff, idx)

    prereq_section = wikitext_block[:cutoff]
    if not prereq_section.strip():
        return []

    prereqs: list[str] = []
    skip_patterns = [
        "quest point", "combat level", "skill", "champion", "guild",
        "altar", "rune", "fairy", "port", "requirement",
    ]
    for link in _extract_wikilinks(prereq_section):
        if any(p in link.lower() for p in skip_patterns):
            continue
        prereqs.append(link)
    return list(set(prereqs))


class QuestParser(BaseParser):
    def __init__(self, client: WikiClient) -> None:
        super().__init__(client)

    def parse_all(self) -> list[dict[str, Any]]:
        titles = self.client.get_category_members("Category:Quests")
        logger.info("Found %d quest pages to parse", len(titles))

        results: list[dict[str, Any]] = []
        for i, title in enumerate(titles, 1):
            try:
                record = self._parse_quest(title)
                if record:
                    results.append(record)
            except Exception:
                logger.exception("Failed to parse quest %r", title)
            if i % 20 == 0:
                logger.info("  Parsed %d / %d quests", i, len(titles))

        logger.info("Parsed %d quests successfully", len(results))
        return results

    def _parse_quest(self, title: str) -> dict[str, Any] | None:
        wikitext = self.client.get_wikitext(title)
        if not wikitext:
            return None

        wikicode = mwparserfromhell.parse(wikitext)

        # Collect all templates by name for quick lookup
        templates: dict[str, Any] = {}
        for tpl in wikicode.filter_templates():
            name = tpl.name.strip()
            templates.setdefault(name, tpl)

        infobox = templates.get("Infobox Quest")
        details = templates.get("Quest details")
        rewards = templates.get("Quest rewards")

        if not infobox and not details:
            logger.debug("No quest templates found for %r", title)
            return None

        def _get(tpl, param: str, default: str = "") -> str:
            if tpl is None:
                return default
            try:
                return str(tpl.get(param).value).strip()
            except ValueError:
                return default

        # --- From Infobox Quest ---
        members_raw = _get(infobox, "members", "Yes")
        is_members = parse_yes_no(members_raw)
        series = strip_wikitext(_get(infobox, "series", ""))
        if series.lower() in {"none", "n/a", "-", ""}:
            series = None

        # --- From Quest details ---
        difficulty = strip_wikitext(_get(details, "difficulty", ""))
        length = strip_wikitext(_get(details, "length", ""))
        description = strip_wikitext(_get(details, "description", ""))

        requirements_block = _get(details, "requirements", "")
        items_block = _get(details, "items", "")

        # --- From Quest rewards ---
        qp_raw = _get(rewards, "qp", "0")
        quest_points = int(extract_number(qp_raw) or 0)

        # --- Parse requirements ---
        skill_reqs = _parse_scp_skill_reqs(requirements_block)
        quest_reqs = _parse_quest_prereqs_from_block(requirements_block)
        item_reqs = _parse_items(items_block)

        # Check boostable markers in requirements block
        if "Boostable" in requirements_block:
            boostable_names = set()
            req_wikicode = mwparserfromhell.parse(requirements_block)
            for tpl in req_wikicode.filter_templates():
                if tpl.name.strip() == "Boostable":
                    # The Boostable template usually follows an SCP template
                    boostable_names = {r["skill_name"] for r in skill_reqs}  # best-effort
            for sr in skill_reqs:
                if sr["skill_name"] in boostable_names:
                    sr["is_boostable"] = 1

        wiki_url = f"{settings.wiki_base_url}/{title.replace(' ', '_')}"

        raw_data = {
            "infobox": {p.name.strip(): str(p.value).strip() for p in (infobox.params if infobox else [])},
            "details": {p.name.strip(): str(p.value).strip()[:200] for p in (details.params if details else [])},
        }

        return {
            "name": title,
            "wiki_url": wiki_url,
            "is_members": int(is_members),
            "quest_points": quest_points,
            "difficulty": difficulty or None,
            "length": length or None,
            "series": series or None,
            "description": description[:500] if description else None,
            "raw_wiki_data": json.dumps(raw_data),
            "skill_requirements": skill_reqs,
            "quest_requirements": quest_reqs,
            "item_requirements": item_reqs,
        }


def _parse_items(raw: str) -> list[dict]:
    """Best-effort parse of freeform item requirements text."""
    if not raw:
        return []
    plain = strip_wikitext(raw)
    items = []
    for part in re.split(r"[\n*]", plain):
        part = part.strip().strip("*").strip()
        if not part or len(part) < 2:
            continue
        # Try to extract quantity (e.g. "3 Iron bars" or "Iron bar x3")
        qty_match = re.match(r"^(\d+)\s+(.+)$", part)
        if qty_match:
            qty = int(qty_match.group(1))
            name = qty_match.group(2).strip()
        else:
            qty_match2 = re.match(r"^(.+?)\s*[xX×](\d+)$", part)
            if qty_match2:
                name = qty_match2.group(1).strip()
                qty = int(qty_match2.group(2))
            else:
                qty = 1
                name = part
        # Skip very long text (likely a sentence, not an item name)
        if name and len(name) <= 60:
            items.append({"item_name": name, "quantity": qty, "is_consumed": 0})
    return items
