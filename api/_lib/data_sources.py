"""
Data acquisition layer.

Default: Tavily Search API (https://tavily.com).
- Free tier: 1000 searches/month.
- Returns structured results with URL, title, snippet, published_date, score.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any


class DataSourceError(RuntimeError):
    pass


class TavilyClient:
    """Thin wrapper around the Tavily SDK with sensible defaults."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("TAVILY_API_KEY", "")
        if not self.api_key:
            raise DataSourceError("TAVILY_API_KEY is not set")
        from tavily import TavilyClient as _Tavily  # type: ignore
        self._client = _Tavily(api_key=self.api_key)

    def search(self, query: str, days: int = 365, max_results: int = 5) -> dict:
        try:
            response = self._client.search(
                query=query,
                search_depth="basic",
                max_results=max_results,
                days=days,
                include_raw_content=False,
            )
        except Exception as e:
            return {"query": query, "error": str(e), "results": []}

        return {
            "query": query,
            "results": [
                {
                    "title": r.get("title", "") or "",
                    "url": r.get("url", "") or "",
                    "content": r.get("content", "") or "",
                    "score": r.get("score", 0.0) or 0.0,
                    "published_date": r.get("published_date", "") or "",
                }
                for r in (response.get("results") or [])
            ],
        }


def harvest(plan: list[dict], max_workers: int = 6) -> list[dict]:
    """
    Run a list of search queries in parallel.

    Each plan item is a dict with keys:
      company_key, company_name, ticker, topic_index, query, days

    Returns a list of dicts shaped per the spec:
      { company, ticker, topic, query_or_url, source_title, source_url,
        publisher, published_or_accessed_at, raw_text_excerpt, summary,
        relevance_score, source_type }
    """
    from datetime import datetime, timezone

    client = TavilyClient()
    accessed_at = datetime.now(timezone.utc).isoformat()

    def _run(item: dict) -> list[dict]:
        result = client.search(item["query"], days=item.get("days", 365), max_results=5)
        out: list[dict] = []
        for r in result.get("results", []):
            url = r.get("url", "")
            publisher = _publisher_from_url(url)
            out.append({
                "company": item["company_name"],
                "ticker": item["ticker"],
                "topic": _topic_label(item["topic_index"]),
                "query_or_url": item["query"],
                "source_title": r.get("title", ""),
                "source_url": url,
                "publisher": publisher,
                "published_or_accessed_at": r.get("published_date") or accessed_at,
                "raw_text_excerpt": (r.get("content") or "")[:1500],
                "summary": (r.get("content") or "")[:600],
                "relevance_score": float(r.get("score") or 0.0),
                "source_type": _classify_source_type(url, r.get("title", "")),
            })
        return out

    flat: list[dict] = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        for sublist in ex.map(_run, plan):
            flat.extend(sublist)
    return flat


# ---------- Helpers ----------

TOPIC_LABELS = {
    0: "earnings_revenue_orders",
    1: "grid_segment_backlog",
    2: "international_expansion",
    3: "ai_data_center_demand",
    4: "competitive_advantage",
    5: "analyst_ratings",
    6: "valuation",
    7: "policy_exposure",
    -1: "comparison",
}


def _topic_label(idx: int) -> str:
    return TOPIC_LABELS.get(idx, "other")


def _publisher_from_url(url: str) -> str:
    if not url:
        return ""
    try:
        from urllib.parse import urlparse
        host = urlparse(url).netloc
        return host.replace("www.", "").split(".")[0] if host else ""
    except Exception:
        return ""


_OFFICIAL_HINTS = ("siemens-energy.com", "siemensenergy.com", "investor",
                   "irmat", "annualreport", "annual-report", "ir.")
_REGULATORY_HINTS = ("sec.gov", "eu.europa", "europa.eu", "bundesanzeiger", "edgar")
_FILING_HINTS = ("10-k", "10-q", "20-f", "form-", "filing", "prospectus")
_PRESS_HINTS = ("press-release", "press release", "/press/", "news/press")


def _classify_source_type(url: str, title: str) -> str:
    u = (url or "").lower()
    t = (title or "").lower()
    blob = u + " " + t
    if any(h in u for h in _REGULATORY_HINTS):
        return "regulatory"
    if any(h in blob for h in _FILING_HINTS):
        return "company_filing"
    if "annualreport" in u.replace("-", "") or "annual-report" in u or "annual report" in t:
        return "annual_report"
    if any(h in blob for h in _PRESS_HINTS):
        return "press_release"
    if any(h in u for h in _OFFICIAL_HINTS):
        return "annual_report"
    if any(d in u for d in ("yahoo", "marketwatch", "bloomberg.com", "reuters", "ft.com",
                            "wsj", "cnbc", "barrons", "investing.com", "seekingalpha")):
        return "news"
    return "news"
