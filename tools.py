"""Search tool setup — Tavily with DuckDuckGo fallback."""

import os
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

# ─── normalised result shape ────────────────────────────────────────────────
# Every search result is returned as:
#   {"title": str, "url": str, "content": str}


def _normalize_tavily(raw: list[dict]) -> list[dict]:
    results = []
    for item in raw:
        results.append(
            {
                "title": item.get("title", "No title"),
                "url": item.get("url", ""),
                "content": item.get("content", item.get("raw_content", ""))[:1000],
            }
        )
    return results


def _normalize_duckduckgo(raw: str) -> list[dict]:
    """DuckDuckGoSearchResults returns a JSON string."""
    try:
        items = json.loads(raw)
        results = []
        for item in items:
            results.append(
                {
                    "title": item.get("title", "No title"),
                    "url": item.get("link", ""),
                    "content": item.get("snippet", "")[:1000],
                }
            )
        return results
    except (json.JSONDecodeError, TypeError):
        # If raw is a plain string (DuckDuckGoSearchRun), wrap it
        return [{"title": "Search Result", "url": "", "content": str(raw)[:1000]}]


# ─── public API ─────────────────────────────────────────────────────────────

class SearchTool:
    """Thin wrapper that normalises results regardless of the backend."""

    def __init__(self) -> None:
        tavily_key = os.environ.get("TAVILY_API_KEY", "").strip()
        if tavily_key:
            try:
                from langchain_tavily import TavilySearch

                self._backend = TavilySearch(max_results=5)
                self._mode = "tavily"
                logger.info("Search backend: Tavily")
            except Exception as exc:
                logger.warning("Tavily unavailable (%s), falling back to DuckDuckGo", exc)
                self._backend = self._build_ddg()
                self._mode = "duckduckgo"
        else:
            self._backend = self._build_ddg()
            self._mode = "duckduckgo"
            logger.info("Search backend: DuckDuckGo (TAVILY_API_KEY not set)")

    @staticmethod
    def _build_ddg() -> Any:
        from langchain_community.tools import DuckDuckGoSearchResults

        return DuckDuckGoSearchResults(num_results=5)

    @property
    def backend_name(self) -> str:
        return self._mode

    def search(self, query: str) -> list[dict]:
        """Run a query and return a normalised list of results."""
        try:
            raw = self._backend.run(query)
            if self._mode == "tavily":
                # TavilySearchResults.run() returns a list when invoked this way
                if isinstance(raw, str):
                    raw = json.loads(raw)
                return _normalize_tavily(raw)
            else:
                return _normalize_duckduckgo(raw)
        except Exception as exc:
            logger.error("Search error for query '%s': %s", query, exc)
            return []


# Singleton — imported by agent.py
search_tool = SearchTool()
