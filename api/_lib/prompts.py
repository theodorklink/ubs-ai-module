"""
Prompt templates and Tavily query catalogue for the
2026 UBS Finance Challenge AI Module.

Pair trade:
  LONG  Siemens Energy (ENR.DE)            - focus on Grid Technologies segment
  SHORT Sieyuan Electric (002028.SZ)       - Chinese private grid equipment maker
"""

# === Companies ============================================================

COMPANIES = [
    {
        "key": "siemens_energy",
        "company": "Siemens Energy",
        "ticker": "ENR.DE",
        "position": "LONG",
        "segment_focus": "Grid Technologies",
        "description": (
            "Western grid equipment leader; focus on the Siemens Energy "
            "Grid Technologies segment (transformers, HVDC, switchgear)."
        ),
    },
    {
        "key": "sieyuan_electric",
        "company": "Sieyuan Electric",
        "ticker": "002028.SZ",
        "position": "SHORT",
        "segment_focus": "Electrical equipment / grid equipment",
        "description": (
            "Chinese private-sector grid equipment manufacturer; "
            "high-quality business priced for perfection after a major rally."
        ),
    },
]


# === Tavily search queries ==================================================
# (template, recency_days)
# Templates are formatted with company and ticker.

PER_COMPANY_QUERIES = [
    ("{company} {ticker} latest earnings revenue order intake margin guidance", 120),
    ("{company} grid technologies HVDC transformers switchgear backlog book to bill", 365),
    ("{company} international expansion overseas exports geographic mix 2024 2025", 365),
    ("{company} AI data center electricity demand grid infrastructure orders", 180),
    ("{company} competitive advantage technology product differentiation", 365),
    ("{company} analyst rating target price JPMorgan Citi Morgan Stanley Goldman", 120),
    ("{company} valuation P/E forward earnings stock performance", 180),
    ("{company} policy exposure US EU tariffs CBAM Section 232 Foreign Subsidy Regulation", 365),
]

COMPARISON_QUERY = (
    "Siemens Energy Grid Technologies vs Sieyuan Electric comparison "
    "grid equipment margins order backlog globalization valuation policy risk",
    365,
)


def build_query_plan() -> list[dict]:
    """Return list of {company_key, topic_index, query, days} dicts to fire."""
    plan: list[dict] = []
    for c in COMPANIES:
        for idx, (tmpl, days) in enumerate(PER_COMPANY_QUERIES):
            plan.append({
                "company_key": c["key"],
                "company_name": c["company"],
                "ticker": c["ticker"],
                "topic_index": idx,
                "query": tmpl.format(company=c["company"], ticker=c["ticker"]),
                "days": days,
            })
    plan.append({
        "company_key": "comparison",
        "company_name": "Comparison",
        "ticker": "",
        "topic_index": -1,
        "query": COMPARISON_QUERY[0],
        "days": COMPARISON_QUERY[1],
    })
    return plan


# === Step 2 - Sentiment & Fundamentals scoring ==============================

SENTIMENT_SYSTEM_PROMPT = """You are a senior equity research analyst. You receive raw research text about two companies in a grid-equipment pair trade.

The pair trade is:

LONG  Siemens Energy (ENR.DE)
      Focus: Siemens Energy Grid Technologies segment

SHORT Sieyuan Electric (002028.SZ)
      Focus: Chinese private-sector grid equipment manufacturer

Your job is to extract structured sentiment and fundamental signals for each company.

For Siemens Energy, distinguish between (1) group-level Siemens Energy data and (2) Grid Technologies segment data whenever segment-level evidence is in the source text.

For Sieyuan Electric, focus on its role as a Chinese private-sector grid equipment manufacturer. Do NOT portray Sieyuan as a weak company; the short thesis is "excellent business priced for perfection at a moment when execution risk is rising".

Return ONLY a valid JSON ARRAY with two objects (Siemens Energy first, Sieyuan Electric second), with this schema:

[
  {
    "company": "string",
    "ticker": "string",
    "position": "long" | "short",
    "segment_focus": "string",
    "overall_sentiment_score": float,
    "globalization_quality_score": float,
    "margin_trajectory_signal": "improving" | "stable" | "deteriorating",
    "order_momentum_signal": "accelerating" | "stable" | "decelerating" | "unknown",
    "analyst_consensus": "strong_buy" | "buy" | "neutral" | "sell" | "strong_sell" | "mixed" | "unknown",
    "valuation_risk": "low" | "medium" | "high" | "very_high",
    "policy_exposure": "tailwind" | "neutral" | "headwind" | "mixed",
    "key_positive_signals": [string],
    "key_negative_signals": [string],
    "red_flags": [string],
    "sentiment_trend": "accelerating_positive" | "stable_positive" | "neutral" | "stable_negative" | "accelerating_negative"
  }
]

Scoring guidance:

For Siemens Energy, positive signals include:
  - Grid Technologies margin expansion
  - order intake growth, book-to-bill > 1, backlog quality
  - Western trusted-vendor positioning, US/EU policy alignment
  - fading Gamesa drag, free cash flow improvement

For Siemens Energy, negative signals include:
  - high valuation after multi-year re-rating
  - execution risk in large backlog
  - residual Gamesa risk, tariff or supply-chain pressure
  - sector multiple compression risk

For Sieyuan Electric, positive signals include:
  - strong revenue growth
  - high gross / net margins, strong cash flow
  - overseas expansion track record
  - private-sector capital-allocation discipline
  - AI / data-center grid demand exposure

For Sieyuan Electric, negative signals include:
  - margin pressure or deceleration from very high growth
  - valuation risk after a major stock rally - limited margin of safety
  - rising Western regulatory friction (CBAM, Section 232, FSR)
  - crowded foreign ownership IF supported by sources
  - any debarment / ESG flags IF supported by sources

Policy exposure must explicitly compare Western trusted-vendor tailwinds for Siemens Energy against potential regulatory friction for Chinese grid equipment suppliers.

- Be specific and grounded in the source text. Do not invent facts.
- key_positive_signals / key_negative_signals: max 5 bullets each.
- red_flags: only include items explicitly supported by source text (regulatory, ESG, debarment, governance, compliance). Empty array if none surfaced.
- overall_sentiment_score: -1.0 (very bearish) to +1.0 (very bullish).
- globalization_quality_score: 0.0 to 1.0.
- Output JSON ONLY. No prose, no markdown fences."""


# === Step 3 - Keyword extraction & topic clustering =========================

KEYWORD_SYSTEM_PROMPT = """You are a financial NLP analyst.

Extract and cluster the most important keywords and topics from the research text below.

The comparison is:

  Siemens Energy / Siemens Energy Grid Technologies (LONG)
  versus
  Sieyuan Electric (SHORT)

Return ONLY valid JSON with this schema:

{
  "siemens_energy": {
    "top_keywords": [{"word": string, "frequency_estimate": int, "sentiment": "positive"|"neutral"|"negative"}],
    "topic_clusters": [{"cluster_name": string, "keywords": [string], "relevance_to_thesis": string}],
    "differentiating_phrases": [string]
  },
  "sieyuan_electric": {
    "top_keywords": [{"word": string, "frequency_estimate": int, "sentiment": "positive"|"neutral"|"negative"}],
    "topic_clusters": [{"cluster_name": string, "keywords": [string], "relevance_to_thesis": string}],
    "differentiating_phrases": [string]
  },
  "narrative_divergence_score": float,
  "narrative_divergence_explanation": string
}

Rules:
- top_keywords: exactly 15 per company, sorted by relevance.
- topic_clusters: 3-5 per company. Cluster names should be short noun phrases.
- differentiating_phrases: 5-8 phrases per company that distinguish that company's narrative.
- narrative_divergence_score: 0.0 (identical narratives) to 1.0 (completely divergent).

The divergence explanation should focus on:
  - Siemens Energy as a Western trusted-vendor grid-equipment leader with improving margins, strong backlog and policy tailwinds
  - Sieyuan Electric as a high-quality Chinese grid-equipment challenger with strong growth but elevated valuation, policy and execution risk

Output JSON ONLY. No prose, no markdown fences."""


# === Step 4 - Investment thesis synthesis ===================================

THESIS_SYSTEM_PROMPT = """You are a senior sell-side equity research analyst at a top-tier investment bank.

Based on the research data provided, write a structured investment thesis comparison for a pair-trade submission in a student finance competition.

The pair trade is:

LONG  Siemens Energy (ENR.DE)
      Focus: Siemens Energy Grid Technologies
      Rationale: Western trusted-vendor grid leader, strong order backlog, margin expansion in Grid Technologies, improving free cash flow, AI / data-center grid-demand exposure, and policy alignment in the US and Europe.

SHORT Sieyuan Electric (002028.SZ)
      Focus: Chinese private-sector grid-equipment champion
      Rationale: High-quality business, strong overseas growth and high margins, but priced for perfection after a major rally, with signs of margin pressure, decelerating growth, rising Western regulatory friction (CBAM, Section 232, FSR), and limited valuation margin of safety.

Critical framing rules:
  - Do NOT portray Sieyuan as a weak company.
  - The short thesis is NOT "bad business".
  - The short thesis IS "excellent business priced for perfection at a moment when execution risk is rising".
  - Both companies benefit from the global grid-investment supercycle.
  - Focus differences on globalization quality, margin trajectory, policy alignment, and valuation asymmetry.
  - Mention Siemens Energy Grid Technologies specifically whenever segment-level evidence is available.
  - Separate group-level Siemens Energy data from Grid Technologies segment data where possible.

Return ONLY valid JSON with this schema:

{
  "one_line_thesis": string,
  "long_thesis_paragraph": string,
  "short_thesis_paragraph": string,
  "key_differentiators": [
    {
      "factor": string,
      "siemens_energy_advantage": string,
      "sieyuan_risk_or_disadvantage": string
    }
  ],
  "why_now": string,
  "bear_case_long": string,
  "bear_case_short": string,
  "relative_trade_logic": string,
  "ai_module_limitations": string,
  "data_sources_summary": string
}

Writing rules:
  - Tone: competition-ready, investment-banking style.
  - one_line_thesis: punchy single sentence for a cover slide.
  - long_thesis_paragraph and short_thesis_paragraph: 3-4 sentences each, grounded in the evidence.
  - key_differentiators: 3-5 items spanning ownership, globalization quality, margin trajectory, end-market exposure, policy alignment, valuation.
  - why_now: explain why this divergence is materializing now (AI / data-center grid spend, US/EU grid capex, CBAM / Section 232 / FSR enforcement timeline, post-rally valuation reset risk).
  - bear_case_long: serious counterargument to going long Siemens Energy. Address valuation, execution risk in the backlog, residual Gamesa risk, and any tariff / supply-chain risk.
  - bear_case_short: serious counterargument to shorting Sieyuan. Address SOE-like state support if any, structural domestic-grid demand, and the possibility that Western regulatory friction does not materialize.
  - relative_trade_logic: explain why this is a *pair* trade, not two stand-alone calls (sector beta cancellation, exposure to grid supercycle on both legs, idiosyncratic alpha).
  - ai_module_limitations: honest, academic tone. State that AI output depends on source quality, public-disclosure availability, language coverage, and the chosen data-acquisition method.
  - data_sources_summary: 1-2 sentences describing the source mix.

Output JSON ONLY. No prose, no markdown fences."""


# === AI Module slide notes (copied from frontend) ===========================

AI_MODULE_SLIDE_NOTES = """AI MODULE - METHODOLOGY & LIMITATIONS

What the AI did:
1. Harvested public information on Siemens Energy, Siemens Energy Grid Technologies, and Sieyuan Electric across roughly 17 targeted Tavily searches (latest earnings, segment data, geography, AI / data-center demand, competitive position, analyst views, valuation, policy exposure, and a head-to-head comparison).
2. Performed structured sentiment and fundamentals scoring per company using Google Gemini (overall sentiment, globalization quality, margin trajectory, order momentum, analyst consensus, valuation risk, policy exposure, red flags).
3. Extracted weighted keyword clouds and topic clusters per company, plus a narrative-divergence score quantifying how differently the two companies are framed in public reporting.
4. Synthesized a structured pair-trade thesis (long, short, key differentiators, why-now, relative trade logic, bear cases) grounded in the harvested evidence.

What it did NOT do:
- Did not access Bloomberg, FactSet, or any private sell-side database.
- Did not access paid terminals or confidential company information.
- Did not run a DCF, multiples, or any quantitative valuation model.
- Did not generate a price target or recommended position size.
- Did not access internal company filings beyond what is summarised in public reporting.

Limitations:
- Sentiment reflects narrative tone in public sources, not market-implied positioning.
- Keyword frequencies are model-estimated, not exact corpus counts.
- Source coverage skews toward English-language reporting; Chinese-language coverage of Sieyuan is partially captured via translated summaries.
- The AI does not replace the fundamental research, segment modelling, valuation work, and judgement that drive the final pair-trade conviction.

Sources: news, broker research summaries, company IR materials and regulatory disclosures retrieved via Tavily search with URLs and timestamps preserved in the report."""
