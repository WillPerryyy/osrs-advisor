"""OSRS hiscores API proxy.

Fetches skill levels for a given username from the official OSRS hiscores
and returns a clean {skill_name: level} dict.

API: https://secure.runescape.com/m=hiscore_oldschool/index_lite.json?player=X
Returns JSON with a "skills" array ordered by OSRS skill index.
"""
import logging

import requests
from fastapi import HTTPException

logger = logging.getLogger(__name__)

HISCORES_URL = "https://secure.runescape.com/m=hiscore_oldschool/index_lite.json"

# OSRS skill order from the hiscores API (index 0 = Overall, then 1..23)
SKILL_ORDER = [
    "Overall",
    "Attack", "Defence", "Strength", "Hitpoints", "Ranged",
    "Prayer", "Magic", "Cooking", "Woodcutting", "Fletching",
    "Fishing", "Firemaking", "Crafting", "Smithing", "Mining",
    "Herblore", "Agility", "Thieving", "Slayer", "Farming",
    "Runecrafting", "Hunter", "Construction",
]


def fetch_hiscores(username: str) -> dict[str, int]:
    """Return {skill_name: level} dict for the given OSRS username.

    Raises HTTPException 404 if the player is not found,
    or 502 if the hiscores API is unreachable.
    """
    try:
        resp = requests.get(
            HISCORES_URL,
            params={"player": username},
            timeout=10,
            headers={"User-Agent": "osrs-advisor/1.0"},
        )
    except requests.RequestException as e:
        logger.warning("Hiscores request failed for %r: %s", username, e)
        raise HTTPException(502, "OSRS hiscores API unreachable") from e

    if resp.status_code == 404:
        raise HTTPException(404, f"Player '{username}' not found on hiscores")
    if not resp.ok:
        raise HTTPException(502, f"OSRS hiscores returned {resp.status_code}")

    try:
        data = resp.json()
        skills_raw = data.get("skills", [])
    except Exception as e:
        raise HTTPException(502, "Unexpected hiscores response format") from e

    result: dict[str, int] = {}
    for entry in skills_raw:
        name = entry.get("name", "")
        level = entry.get("level", 1)
        if name in SKILL_ORDER and name != "Overall":
            result[name] = max(1, int(level))

    if not result:
        raise HTTPException(404, f"No skill data found for '{username}'")

    return result
