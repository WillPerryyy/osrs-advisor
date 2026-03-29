"""Parser for OSRS skill training guide pages.

Each skill has a wiki page "{Skill} training" with H3 sections per method:
  === Levels 20–47/58: Fly fishing ===
  Content describing XP rates, requirements, notes.

We parse the wikitext, split by H3 (===) and H2 (==) headings, and extract:
  - Method name from heading
  - Min/max level from heading ("Levels 20–47/58:")
  - Skill requirements from {{SCP|Skill|Level}} templates in content
  - Quest requirements from [[wikilinks]] in content
  - XP rate from text patterns ("X,XXX XP/hr", "X,XXX experience per hour")
  - Members status from H2 section context
  - Intensity from "AFK"/"tick manipulation" keywords
"""
import json
import logging
import re
from typing import Any

import mwparserfromhell

from backend.config import settings
from backend.parsers.base import (
    OSRS_SKILLS,
    BaseParser,
    extract_number,
    normalise_skill,
    strip_wikitext,
)
from backend.scraper.wiki_client import WikiClient

logger = logging.getLogger(__name__)

# Regex for H2 and H3 headings in wikitext
_H2_RE = re.compile(r'^==\s*(.+?)\s*==$', re.MULTILINE)
_H3_RE = re.compile(r'^===\s*(.+?)\s*===$', re.MULTILINE)

# "Levels 20–47/58: Fly fishing" → groups: (min, max_range, name)
_LEVEL_HEADING_RE = re.compile(
    r'[Ll]evels?\s+'
    r'(\d+)'               # min level
    r'(?:[\u2013\u2014\uFFFD\-–]|\s+to\s+)?'  # optional dash/ndash/replacement char/"to"
    r'(\d*)'               # optional max
    r'[/\d]*'             # optional alternative max
    r'(?:\+)?'            # optional +
    r'\s*[:\-\u2013\u2014\uFFFD]?\s*'  # separator
    r'(.+)',               # method name
)

# XP rate patterns in prose text
_XP_RATE_RE = re.compile(
    r'([\d,]+(?:\.\d+)?)\s*'
    r'(?:–|to|-)\s*'
    r'([\d,]+(?:\.\d+)?)?\s*'  # optional range end
    r'(?:XP|xp|experience|exp)\s*(?:/\s*h(?:our|r)?|per\s*hour)',
    re.IGNORECASE,
)

# Wikilinks for quest detection
_WIKILINK_RE = re.compile(r'\[\[([^\]|#]+)(?:\|[^\]]+)?\]\]')

# Known non-quest wikilink targets (skills, items, locations that share names with pages)
_NON_QUEST_WORDS = {
    "experience", "training", "guild", "shop", "area", "zone", "miniquest",
    "strategy", "strategies", "method", "guide", "equipment", "outfit",
    "blessing", "prayer", "minigame", "diary", "reward", "bonus",
}


class SkillTrainingParser(BaseParser):
    def __init__(self, client: WikiClient) -> None:
        super().__init__(client)

    def parse_all(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for skill in OSRS_SKILLS:
            page = f"{skill} training"
            try:
                methods = self._parse_skill_page(skill, page)
                results.extend(methods)
                logger.info("  %s: %d methods", skill, len(methods))
            except Exception:
                logger.exception("Failed to parse training page %r", page)
        logger.info("Parsed %d total training methods", len(results))
        return results

    def _parse_skill_page(self, skill: str, page: str) -> list[dict[str, Any]]:
        wikitext = self.client.get_wikitext(page)
        if not wikitext:
            return []

        # Split into H2 then H3 sections
        methods: list[dict[str, Any]] = []
        current_h2 = ""
        current_is_members = True  # default P2P; set False when inside F2P section

        # Split on H2 first to track F2P/P2P context.
        # Use negative lookahead/lookbehind to match exactly == (not ===)
        h2_parts = re.split(r'^==(?!=)\s*(.+?)\s*(?<!=)==$', wikitext, flags=re.MULTILINE)
        # h2_parts: [pre, h2_heading, content, h2_heading, content, ...]

        for i, chunk in enumerate(h2_parts):
            if i % 2 == 1:
                # This is an H2 heading
                current_h2 = chunk.strip()
                h2_lower = current_h2.lower()
                if "free" in h2_lower or "f2p" in h2_lower:
                    current_is_members = False
                else:
                    current_is_members = True
                continue

            # This is H2 body content — split into H3 sections
            h3_parts = re.split(r'^===(?!=)\s*(.+?)\s*(?<!=)===$', chunk, flags=re.MULTILINE)
            for j, h3_chunk in enumerate(h3_parts):
                if j % 2 == 1:
                    # H3 heading
                    current_h3 = h3_chunk.strip()
                    continue
                if j == 0:
                    # Pre-H3 content in this H2 section — skip
                    continue

                # j is even and >0 — this is H3 body content
                h3_heading = h3_parts[j - 1].strip()
                method = self._parse_method_section(
                    skill, h3_heading, h3_chunk, current_is_members, current_h2
                )
                if method:
                    methods.append(method)

        return methods

    def _parse_method_section(
        self,
        skill: str,
        heading: str,
        content: str,
        default_members: bool,
        section_name: str,
    ) -> dict[str, Any] | None:
        """Parse one H3 method section into a structured record."""

        # --- Extract method name and level from heading ---
        level_match = _LEVEL_HEADING_RE.match(heading)
        if level_match:
            min_level = int(level_match.group(1))
            method_name = level_match.group(3).strip()
        else:
            # Heading doesn't follow level pattern — still worth capturing
            min_level = 1
            method_name = heading.strip()

        method_name = _clean_name(method_name)
        if not method_name or len(method_name) < 3:
            return None

        # Skip "Questing" pseudo-methods (these are quest XP reward guides)
        if "quest" in method_name.lower() and min_level < 5:
            return None

        # --- Parse content with mwparserfromhell ---
        wikicode = mwparserfromhell.parse(content)

        # Skill requirements: {{SCP|SkillName|Level}} in the content
        skill_reqs = _extract_scp_reqs(wikicode, skill, min_level)

        # Quest requirements: wikilinks to known quest pages
        quest_reqs = _extract_quest_links(content, skill, method_name)

        # XP per hour: from text patterns
        xp_per_hour = _extract_xp_rate(content)

        # GP per hour: look for profit/cost mentions
        gp_per_hour = _extract_gp_rate(content, section_name)

        # Intensity from keywords
        intensity = _infer_intensity(heading + " " + content[:300])

        # Members: check if content says "members" or "P2P"
        is_members = default_members
        content_lower = content.lower()
        if "members only" in content_lower or "p2p only" in content_lower:
            is_members = True
        elif "free-to-play" in content_lower or "f2p" in content_lower:
            is_members = False

        # Link to the skill training page (the actual wiki page), not a made-up page
        wiki_url = f"{settings.wiki_base_url}/{skill.replace(' ', '_')}_training"

        return {
            "name": method_name,
            "content_type": "training",
            "skill_name": skill,
            "wiki_url": wiki_url,
            "is_members": int(is_members),
            "xp_per_hour": xp_per_hour,
            "gp_per_hour": gp_per_hour,
            "intensity": intensity,
            "description": strip_wikitext(content[:300]).strip() or None,
            "raw_wiki_data": json.dumps({
                "heading": heading,
                "section": section_name,
                "level_min": min_level,
            }),
            "skill_requirements": skill_reqs,
            "quest_requirements": quest_reqs,
            "item_requirements": [],
            "training_tiers": [
                {
                    "level_min": min_level,
                    "level_max": None,
                    "xp_per_hour": xp_per_hour,
                    "gp_per_hour": gp_per_hour,
                    "notes": heading,
                }
            ] if min_level > 1 else [],
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean_name(name: str) -> str:
    """Strip wiki markup, footnotes, and extra whitespace from a method name."""
    # Remove [[...]] wikilinks, keeping display text
    name = re.sub(r'\[\[(?:[^\]|]+\|)?([^\]]+)\]\]', r'\1', name)
    # Remove {{...}} templates
    name = re.sub(r'\{\{[^}]+\}\}', '', name)
    # Remove HTML tags
    name = re.sub(r'<[^>]+>', '', name)
    # Remove footnote markers like [1], [n 1]
    name = re.sub(r'\[\w*\s*\d*\]', '', name)
    return name.strip()


def _extract_scp_reqs(wikicode: Any, primary_skill: str, min_level: int) -> list[dict]:
    """Extract {{SCP|Skill|Level}} templates from section content."""
    reqs: list[dict] = []
    seen: set = set()

    for tpl in wikicode.filter_templates():
        if tpl.name.strip().upper() != "SCP":
            continue
        params = [str(p.value).strip() for p in tpl.params]
        if len(params) < 2:
            # SCP with just skill name and no level (just a link)
            continue
        skill_raw, level_raw = params[0], params[1]
        skill_name = normalise_skill(skill_raw)
        if not skill_name:
            continue
        try:
            level = int(level_raw.replace(",", ""))
        except ValueError:
            continue
        if not (1 <= level <= 99):
            continue
        key = (skill_name, level)
        if key not in seen:
            seen.add(key)
            reqs.append({"skill_name": skill_name, "level_required": level, "is_boostable": 0})

    # Always include the primary skill at min_level if not already present
    primary_in_reqs = any(r["skill_name"] == primary_skill for r in reqs)
    if not primary_in_reqs and min_level > 1:
        reqs.insert(0, {
            "skill_name": primary_skill,
            "level_required": min_level,
            "is_boostable": 0,
        })

    return reqs


def _extract_quest_links(content: str, skill: str, method_name: str) -> list[str]:
    """Extract quest prerequisites from wikilinks in the content.

    Heuristic: if the content says 'requires completion of [[Quest]]' or
    'after completing [[Quest]]', extract the quest name.
    """
    quest_reqs: list[str] = []
    # Look for completion-style phrasing + wikilink
    completion_patterns = [
        r'(?:requires?|after|upon|having?|complet\w+|unlock\w+)\s+(?:the\s+)?(?:completion\s+of\s+)?\[\[([^\]|#]+)\]\]',
        r'\[\[([^\]|#]+)\]\]\s+(?:must\s+be|is|are)\s+(?:required|completed|finished)',
        r'(?:partial|full)\s+completion\s+of\s+\[\[([^\]|#]+)\]\]',
    ]
    for pattern in completion_patterns:
        for match in re.finditer(pattern, content, re.IGNORECASE):
            candidate = match.group(1).strip()
            if _looks_like_quest(candidate):
                quest_reqs.append(candidate)

    return list(set(quest_reqs))


def _looks_like_quest(name: str) -> bool:
    """Heuristic: is this wikilink likely a quest name?"""
    name_lower = name.lower()
    # Skip file/category links
    if ":" in name:
        return False
    # Skip if it contains skill names (skill training articles)
    if any(s.lower() in name_lower for s in OSRS_SKILLS):
        return False
    # Skip single-word generic terms
    if name_lower in _NON_QUEST_WORDS:
        return False
    # Skip very short names
    if len(name) < 4:
        return False
    return True


def _extract_xp_rate(content: str) -> float | None:
    """Extract XP per hour from text. Takes the highest value mentioned."""
    matches = _XP_RATE_RE.findall(content)
    rates: list[float] = []
    for m in matches:
        # m is (rate1, rate2) where rate2 may be empty
        for r in m:
            if r:
                val = extract_number(r.replace(",", ""))
                if val and 1_000 <= val <= 2_000_000:
                    rates.append(val)
    return max(rates) if rates else None


def _extract_gp_rate(content: str, section_name: str) -> float | None:
    """Extract GP per hour profit from text."""
    # Check section context — "Money-making" sections are GP-primary
    is_money_section = any(
        kw in section_name.lower() for kw in ["money", "profit", "gp", "gold", "coin"]
    )
    # Look for GP/profit patterns
    gp_pattern = re.compile(
        r'([\d,]+(?:\.\d+)?[km]?)\s*'
        r'(?:gp|gold|coins?)\s*(?:/\s*h(?:our|r)?|per\s*hour)',
        re.IGNORECASE,
    )
    rates: list[float] = []
    for match in gp_pattern.finditer(content):
        val = extract_number(match.group(1))
        if val and val > 0:
            rates.append(val)
    if rates:
        return max(rates)
    return None


def _infer_intensity(text: str) -> str | None:
    t = text.lower()
    if "3-tick" in t or "2-tick" in t or "click-intensive" in t or "intensive" in t:
        return "click-intensive"
    if "semi-afk" in t or "semi afk" in t or "minimal effort" in t or "low effort" in t:
        return "semi-afk"
    if "afk" in t:
        return "afk"
    return None
