"""
Research engine - orchestrates the full pipeline.

Pipeline steps:
  1. Research harvest (Tavily search)
  2. Sentiment & fundamentals scoring (LLM)
  3. Keyword extraction & topic clustering (LLM)
  4. Investment thesis synthesis (LLM)
  5. Compile final ResearchReport
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from .data_sources import harvest as tavily_harvest
from .llm_client import LLMClient
from .prompts import (
    COMPANIES,
    KEYWORD_SYSTEM_PROMPT,
    SENTIMENT_SYSTEM_PROMPT,
    THESIS_SYSTEM_PROMPT,
    build_query_plan,
)


@dataclass
class ResearchReport:
    generated_at: str
    siemens_energy_sentiment: dict
    sieyuan_sentiment: dict
    keyword_analysis: dict
    thesis_synthesis: dict
    raw_research: list[dict] = field(default_factory=list)
    raw_citations: list[dict] = field(default_factory=list)
    data_acquisition_method: str = "tavily_search_api"
    pipeline_duration_seconds: float = 0.0


class ResearchEngine:
    def __init__(self, llm: LLMClient | None = None):
        self.llm = llm or LLMClient()

    # ---------------- Pipeline ----------------

    def run_full(self, on_step: Any = None) -> dict:
        """
        Run pipeline end-to-end and return the report as a dict.

        on_step: optional callable(step_index, status, label) for progress logs.
        """
        def emit(step: int, status: str, label: str) -> None:
            if on_step:
                on_step(step, status, label)

        start = time.perf_counter()

        emit(1, "running", "Harvesting research via Tavily...")
        raw_research = self._harvest()
        emit(1, "done", f"Harvest complete - {len(raw_research)} sources collected.")

        emit(2, "running", "Scoring sentiment & fundamentals with Gemini...")
        siemens_sent, sieyuan_sent = self._score_sentiment(raw_research)
        emit(2, "done", "Sentiment scored.")

        emit(3, "running", "Extracting keywords & topic clusters...")
        keyword_analysis = self._extract_keywords(raw_research)
        emit(3, "done", "Keywords extracted.")

        emit(4, "running", "Synthesizing pair-trade thesis...")
        thesis = self._synthesize_thesis(
            siemens_sent, sieyuan_sent, keyword_analysis, raw_research
        )
        emit(4, "done", "Thesis synthesized.")

        duration = time.perf_counter() - start

        report = ResearchReport(
            generated_at=datetime.now(timezone.utc).isoformat(),
            siemens_energy_sentiment=siemens_sent,
            sieyuan_sentiment=sieyuan_sent,
            keyword_analysis=keyword_analysis,
            thesis_synthesis=thesis,
            raw_research=raw_research,
            raw_citations=self._collect_citations(raw_research),
            data_acquisition_method="tavily_search_api",
            pipeline_duration_seconds=round(duration, 2),
        )
        emit(5, "complete", "Report ready.")
        return asdict(report)

    # ---------------- Step 1 - harvest ----------------

    def _harvest(self) -> list[dict]:
        return tavily_harvest(build_query_plan())

    # ---------------- Step 2 - sentiment ----------------

    def _score_sentiment(self, raw_research: list[dict]) -> tuple[dict, dict]:
        siemens_text = self._format_for_llm(raw_research, "Siemens Energy", limit_chars=50000)
        sieyuan_text = self._format_for_llm(raw_research, "Sieyuan Electric", limit_chars=50000)
        comparison_text = self._format_comparison_for_llm(raw_research, limit_chars=10000)

        user_message = (
            "RESEARCH TEXT - SIEMENS ENERGY (ENR.DE), focus on Grid Technologies:\n\n"
            + siemens_text
            + "\n\n=================\n\n"
            + "RESEARCH TEXT - SIEYUAN ELECTRIC (002028.SZ):\n\n"
            + sieyuan_text
            + "\n\n=================\n\n"
            + "HEAD-TO-HEAD COMPARISON SOURCES:\n\n"
            + comparison_text
            + "\n\nReturn the JSON ARRAY now (Siemens Energy first, Sieyuan Electric second)."
        )

        result = self.llm.complete_json(SENTIMENT_SYSTEM_PROMPT, user_message)
        if not isinstance(result, list) or len(result) < 2:
            raise RuntimeError(
                f"Sentiment response did not return a 2-item array: {type(result).__name__}"
            )
        return result[0], result[1]

    # ---------------- Step 3 - keywords ----------------

    def _extract_keywords(self, raw_research: list[dict]) -> dict:
        siemens_text = self._format_for_llm(raw_research, "Siemens Energy", limit_chars=50000)
        sieyuan_text = self._format_for_llm(raw_research, "Sieyuan Electric", limit_chars=50000)

        user_message = (
            "RESEARCH TEXT - SIEMENS ENERGY:\n\n"
            + siemens_text
            + "\n\n=================\n\n"
            + "RESEARCH TEXT - SIEYUAN ELECTRIC:\n\n"
            + sieyuan_text
            + "\n\nReturn the JSON object now."
        )
        return self.llm.complete_json(KEYWORD_SYSTEM_PROMPT, user_message)

    # ---------------- Step 4 - thesis ----------------

    def _synthesize_thesis(
        self,
        siemens_sentiment: dict,
        sieyuan_sentiment: dict,
        keyword_analysis: dict,
        raw_research: list[dict],
    ) -> dict:
        siemens_text = self._format_for_llm(raw_research, "Siemens Energy", limit_chars=18000)
        sieyuan_text = self._format_for_llm(raw_research, "Sieyuan Electric", limit_chars=18000)
        comparison_text = self._format_comparison_for_llm(raw_research, limit_chars=6000)

        prior = {
            "siemens_energy_sentiment": siemens_sentiment,
            "sieyuan_sentiment": sieyuan_sentiment,
            "keyword_analysis": keyword_analysis,
        }

        user_message = (
            "PRIOR STRUCTURED OUTPUTS:\n"
            + json.dumps(prior, indent=2)
            + "\n\n=================\n\n"
            + "KEY RAW SNIPPETS - SIEMENS ENERGY:\n\n"
            + siemens_text
            + "\n\n=================\n\n"
            + "KEY RAW SNIPPETS - SIEYUAN ELECTRIC:\n\n"
            + sieyuan_text
            + "\n\n=================\n\n"
            + "HEAD-TO-HEAD COMPARISON SNIPPETS:\n\n"
            + comparison_text
            + "\n\nWrite the structured pair-trade thesis JSON now."
        )
        return self.llm.complete_json(THESIS_SYSTEM_PROMPT, user_message)

    # ---------------- Step 5 - citations ----------------

    def _collect_citations(self, raw_research: list[dict]) -> list[dict]:
        seen: set[str] = set()
        out: list[dict] = []
        for item in raw_research:
            url = item.get("source_url", "")
            if not url or url in seen:
                continue
            seen.add(url)
            out.append({
                "url": url,
                "title": item.get("source_title", "") or url,
                "publisher": item.get("publisher", ""),
                "published_or_accessed_at": item.get("published_or_accessed_at", ""),
                "source_type": item.get("source_type", "news"),
                "company": item.get("company", ""),
            })
        return out

    # ---------------- Formatters ----------------

    def _format_for_llm(
        self, raw: list[dict], company_name: str, limit_chars: int = 50000
    ) -> str:
        blocks: list[str] = []
        for item in raw:
            if item.get("company") != company_name:
                continue
            block = (
                f"--- TOPIC: {item.get('topic', '')} | URL: {item.get('source_url', '')}\n"
                f"TITLE: {item.get('source_title', '')}\n"
                f"PUBLISHED/ACCESSED: {item.get('published_or_accessed_at', '')}\n"
                f"EXCERPT: {item.get('raw_text_excerpt', '')}\n"
            )
            blocks.append(block)
        text = "\n".join(blocks)
        return text[:limit_chars]

    def _format_comparison_for_llm(self, raw: list[dict], limit_chars: int = 10000) -> str:
        blocks: list[str] = []
        for item in raw:
            if item.get("topic") != "comparison":
                continue
            block = (
                f"--- COMPARISON | URL: {item.get('source_url', '')}\n"
                f"TITLE: {item.get('source_title', '')}\n"
                f"EXCERPT: {item.get('raw_text_excerpt', '')}\n"
            )
            blocks.append(block)
        text = "\n".join(blocks)
        return text[:limit_chars]
