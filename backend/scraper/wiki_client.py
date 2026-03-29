"""Rate-limited MediaWiki API client for the OSRS wiki."""
import logging
import time
from typing import Any

import requests

from backend.config import settings

logger = logging.getLogger(__name__)


class WikiClient:
    """Thin wrapper around the OSRS wiki MediaWiki API.

    Enforces a configurable delay between every request so we don't
    hammer the wiki servers (their robots.txt asks for politeness).
    """

    def __init__(self, rate_limit: float | None = None) -> None:
        self._delay = rate_limit if rate_limit is not None else settings.wiki_rate_limit
        self._last_request: float = 0.0
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": settings.wiki_user_agent})

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self._delay:
            time.sleep(self._delay - elapsed)

    def _get(self, params: dict[str, Any]) -> dict:
        self._wait()
        params.setdefault("format", "json")
        response = self._session.get(settings.wiki_api_url, params=params, timeout=30)
        self._last_request = time.monotonic()
        response.raise_for_status()
        return response.json()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_wikitext(self, page: str) -> str:
        """Return raw wikitext for *page* (e.g. 'Cook's_Assistant')."""
        data = self._get({
            "action": "parse",
            "page": page,
            "prop": "wikitext",
            "redirects": 1,
        })
        try:
            return data["parse"]["wikitext"]["*"]
        except KeyError:
            logger.warning("No wikitext found for page %r", page)
            return ""

    def get_page_html(self, page: str) -> str:
        """Return rendered HTML for *page* (used for table parsing)."""
        data = self._get({
            "action": "parse",
            "page": page,
            "prop": "text",
            "redirects": 1,
        })
        try:
            return data["parse"]["text"]["*"]
        except KeyError:
            logger.warning("No HTML found for page %r", page)
            return ""

    def get_category_members(
        self,
        category: str,
        namespace: int | None = None,
        limit: int = 500,
    ) -> list[str]:
        """Return all page titles in *category* (e.g. 'Category:Quests').

        Handles API continuation automatically so the full list is returned
        even when the category has more than *limit* members.
        """
        titles: list[str] = []
        params: dict[str, Any] = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": category,
            "cmlimit": limit,
            "cmtype": "page",
        }
        if namespace is not None:
            params["cmnamespace"] = namespace

        while True:
            data = self._get(params)
            members = data.get("query", {}).get("categorymembers", [])
            titles.extend(m["title"] for m in members)

            # Follow continuation cursor if present
            cont = data.get("continue", {}).get("cmcontinue")
            if cont:
                params["cmcontinue"] = cont
            else:
                break

        return titles

    def page_exists(self, page: str) -> bool:
        """Return True if the wiki page exists (not a redirect to a missing page)."""
        data = self._get({
            "action": "query",
            "titles": page,
            "redirects": 1,
        })
        pages = data.get("query", {}).get("pages", {})
        return "-1" not in pages
