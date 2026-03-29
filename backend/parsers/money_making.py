"""Parser for OSRS money-making guide pages.

Money-making method pages are at 'Money making guide/<Method name>'.
They use a {{Mmgtable}} (or {{Mmgtable recurring}}) template with fields:
  Activity    — method name
  Skill       — {{SCP|SkillName|Level}} requirements
  Quest       — [[Quest name]] prerequisite links
  Item        — item requirements
  Members     — Yes/No
  Intensity   — High/Medium/Low
  Category    — e.g. 'Combat/High', 'Skilling', 'Processing'
  Details     — description prose

GP/hr is not directly parseable from the template (it's calculated from
item prices). We store None and note this is a future enhancement.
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
from backend.parsers.quests import _extract_wikilinks, _parse_items
from backend.scraper.wiki_client import WikiClient

logger = logging.getLogger(__name__)

# Maps intensity strings to canonical values
_INTENSITY_MAP = {
    "low": "afk",
    "medium": "semi-afk",
    "high": "click-intensive",
    "very high": "click-intensive",
    "afk": "afk",
    "semi-afk": "semi-afk",
}

# Category subpages to skip (these are index pages, not individual methods)
_INDEX_PAGES = {
    "Money making guide",
    "Money making guide/Collecting",
    "Money making guide/Combat",
    "Money making guide/Free-to-play",
    "Money making guide/Processing",
    "Money making guide/Recurring",
    "Money making guide/Skilling",
}


class MoneyMakingParser(BaseParser):
    def __init__(self, client: WikiClient) -> None:
        super().__init__(client)

    def parse_all(self) -> list[dict[str, Any]]:
        all_titles = self.client.get_category_members("Category:Money making guides")
        titles = [
            t for t in all_titles
            if t not in _INDEX_PAGES and "/" in t  # individual method pages
        ]
        logger.info("Found %d money-making method pages to parse", len(titles))

        results: list[dict[str, Any]] = []
        for i, title in enumerate(titles, 1):
            try:
                record = self._parse_method(title)
                if record:
                    results.append(record)
            except Exception:
                logger.exception("Failed to parse money-making page %r", title)
            if i % 50 == 0:
                logger.info("  Parsed %d / %d money-making methods", i, len(titles))

        logger.info("Parsed %d money-making methods successfully", len(results))
        return results

    def _parse_method(self, title: str) -> dict[str, Any] | None:
        wikitext = self.client.get_wikitext(title)
        if not wikitext:
            return None

        wikicode = mwparserfromhell.parse(wikitext)

        # Find {{Mmgtable}} or {{Mmgtable recurring}}
        mmg = None
        for tpl in wikicode.filter_templates():
            tpl_name = tpl.name.strip().lower()
            if tpl_name.startswith("mmgtable"):
                mmg = tpl
                break

        if not mmg:
            return None

        def _get(param: str, default: str = "") -> str:
            try:
                return str(mmg.get(param).value).strip()
            except ValueError:
                return default

        # --- Core fields ---
        # Method name: use Activity param, fall back to page title suffix
        activity_raw = _get("Activity", "")
        name = strip_wikitext(activity_raw) if activity_raw else title.split("/", 1)[-1]
        if not name:
            name = title

        members_raw = _get("Members", "Yes")
        is_members = parse_yes_no(members_raw)

        intensity_raw = _get("Intensity", "").lower()
        intensity = _INTENSITY_MAP.get(intensity_raw)

        description = strip_wikitext(_get("Details", "") or _get("Category", ""))
        if description:
            description = description[:300]

        # --- Skill requirements from {{SCP|Skill|Level}} in Skill param ---
        skill_reqs = _parse_mmg_scp_reqs(wikicode, _get("Skill", ""))

        # --- Quest requirements ---
        quest_raw = _get("Quest", "")
        quest_reqs: list[str] = []
        if quest_raw:
            links = _extract_wikilinks(quest_raw)
            quest_reqs = [
                l for l in links
                if l.lower() not in {"none", "no", "-"}
            ]

        # --- Item requirements ---
        item_raw = _get("Item", "")
        item_reqs = _parse_items(item_raw) if item_raw else []

        wiki_url = f"{settings.wiki_base_url}/{title.replace(' ', '_')}"

        return {
            "name": name,
            "content_type": "money_making",
            "skill_name": None,
            "wiki_url": wiki_url,
            "is_members": int(is_members),
            "xp_per_hour": None,
            "gp_per_hour": None,   # requires live GE price data
            "intensity": intensity,
            "description": description or None,
            "raw_wiki_data": json.dumps({
                "page": title,
                "category": _get("Category"),
            }),
            "skill_requirements": skill_reqs,
            "quest_requirements": quest_reqs,
            "item_requirements": item_reqs,
        }


def _parse_mmg_scp_reqs(wikicode: Any, skill_block: str) -> list[dict]:
    """Extract {{SCP|Skill|Level}} from the Skill requirements block."""
    reqs: list[dict] = []
    seen: set = set()

    # Parse the skill block as wikicode to get SCP templates
    if skill_block:
        block_wikicode = mwparserfromhell.parse(skill_block)
        for tpl in block_wikicode.filter_templates():
            if tpl.name.strip().upper() != "SCP":
                continue
            params = [str(p.value).strip() for p in tpl.params]
            if len(params) < 2:
                continue
            skill_raw = params[0]
            level_raw = re.sub(r'[^\d]', '', params[1])  # strip "43+" → "43"
            skill_name = normalise_skill(skill_raw)
            if not skill_name:
                continue
            try:
                level = int(level_raw)
            except ValueError:
                continue
            if not (1 <= level <= 99):
                continue
            key = (skill_name, level)
            if key not in seen:
                seen.add(key)
                reqs.append({
                    "skill_name": skill_name,
                    "level_required": level,
                    "is_boostable": 0,
                })

    return reqs
