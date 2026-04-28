# UBS Finance Challenge 2026 — AI Research Intelligence Module

Full-stack AI research tool for the **AI Module** of the 2026 UBS Finance Challenge.

**Pair Trade**

- **LONG** Siemens Energy (`ENR.DE`) — focus on the Grid Technologies segment
- **SHORT** Sieyuan Electric (`002028.SZ`) — Chinese private-sector grid equipment maker

The tool runs a 5-step research pipeline (Tavily search → Gemini analysis) and produces a structured, exportable research brief that can be embedded directly into the mandatory AI Module slide section.

## Stack

| Layer | Choice | Why |
|---|---|---|
| Search / news | **Tavily** | 1000 free searches/month, structured results with URL + timestamp |
| LLM | **Google Gemini Flash** (default) | Free tier (15 RPM, 1500/day); provider is swappable to Anthropic/OpenAI via env var |
| Backend | Python serverless on Vercel | One function (`/api/run`), 60s max duration |
| Frontend | Single self-contained `index.html` | No build step, no React |
| Hosting | Vercel Hobby Free Tier | $0 |

**Total realistic cost for the entire competition: $0** if you stay in the Tavily and Gemini free tiers.

---

## Local Setup

```bash
git clone <your-repo-url>
cd ubs-ai-module

python3 -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env and paste your TAVILY_API_KEY and GEMINI_API_KEY
```

Get the keys (both free):

- **Tavily**: <https://tavily.com> → Settings → API Keys
- **Gemini**: <https://aistudio.google.com/apikey>

### Generate a snapshot

Before the live demo, run the pipeline once locally to produce `data/last_snapshot.json`. The deployed dashboard uses this as a fallback if the live API call fails (slow venue Wi-Fi, rate limit, etc.).

```bash
python fetch_locally.py
```

This writes `data/last_snapshot.json`. Commit it; Vercel will serve it as a static fallback.

### Local preview

Quickest way to preview `index.html` locally is just to open it in a browser. The live `/api/run` won't work locally without a Vercel-style runner, but the snapshot fallback does.

For full local backend testing, use Vercel CLI:

```bash
npm i -g vercel
vercel dev
```

---

## Deploy to Vercel

1. Push this repo to GitHub (see below).
2. Go to <https://vercel.com> → "Add New" → "Project" → import your GitHub repo.
3. **Set environment variables** in the Vercel project settings:
   - `TAVILY_API_KEY`
   - `GEMINI_API_KEY`
   - (optional) `LLM_PROVIDER`, `LLM_MODEL` to override defaults.
4. Deploy. Vercel auto-detects:
   - `api/run.py` → serverless function at `/api/run`
   - `index.html` at root → served at `/`
   - `data/last_snapshot.json` → served at `/data/last_snapshot.json`

That's it. Your dashboard will be live at `https://<project>.vercel.app`.

---

## Project Structure

```
ubs-ai-module/
├── api/
│   ├── run.py                  # Vercel serverless function: POST /api/run
│   └── _lib/
│       ├── data_sources.py     # Tavily adapter
│       ├── llm_client.py       # Provider-agnostic LLM (Gemini default)
│       ├── prompts.py          # All system prompts + Tavily query catalogue
│       └── research_engine.py  # Pipeline orchestrator
├── data/
│   └── last_snapshot.json      # Cached fallback (committed)
├── index.html                  # Single-file dashboard
├── fetch_locally.py            # Local snapshot generator
├── vercel.json                 # Python runtime config (60s timeout)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Pipeline

```
1. Research Harvest    Tavily search × 17 queries (8 per company + 1 comparison)
2. Sentiment Score     Gemini → structured JSON per company
3. Keyword Cluster     Gemini → keyword cloud + topic clusters + divergence
4. Thesis Synthesis    Gemini → one-line thesis + long/short paragraphs +
                                 key differentiators + why-now + bear cases
5. Compile             ResearchReport with all outputs + sources
```

Typical pipeline duration: **15–45 seconds** end-to-end.

---

## Configuration

| Env var | Purpose | Default |
|---|---|---|
| `TAVILY_API_KEY` | Tavily search API (required) | — |
| `GEMINI_API_KEY` | Google Gemini API (required if using Gemini) | — |
| `LLM_PROVIDER` | `gemini` \| `anthropic` \| `openai` | `gemini` |
| `LLM_MODEL` | Model alias for the chosen provider | `gemini-2.0-flash` |
| `ANTHROPIC_API_KEY` | Required if `LLM_PROVIDER=anthropic` | — |
| `OPENAI_API_KEY` | Required if `LLM_PROVIDER=openai` | — |

To upgrade to Claude (better thesis quality, ~$5–10 spend total):

```bash
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-6
ANTHROPIC_API_KEY=sk-ant-...
```

---

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Dashboard (`index.html`) |
| POST | `/api/run` | Run the pipeline; returns full `ResearchReport` JSON |
| GET | `/data/last_snapshot.json` | Static cached fallback |

The dashboard always tries `POST /api/run` first; on failure it falls back to the snapshot and shows a banner.

---

## How It Integrates with the Competition

The competition's AI Module section requires teams to use AI to process information beyond manual research capacity, document methodology, and disclose limitations. This tool produces all three:

- **Beyond manual capacity** — 17 parallel Tavily queries plus four Gemini analyses across both companies in under 60 seconds.
- **Methodology disclosure** — every step is logged in the dashboard stepper and described in the Markdown export. Source URLs and timestamps are preserved per item.
- **Limitation disclosure** — the **AI Module Slide Notes** button copies the exact slide-ready paragraph: what the AI did, what it did not do, where its outputs are weakest.

### Slide-ready note (in advance)

> The AI module orchestrates a Tavily search-API harvest (~17 queries spanning earnings, segment data, geography, AI/data-center demand, valuation, and policy exposure) and then uses Google Gemini for structured sentiment, keyword clustering, and pair-trade thesis synthesis. It does **not** access Bloomberg, FactSet, paid terminals, or confidential company information, and does not generate price targets or position-sizing. Sentiment reflects narrative tone in public sources, not market-implied positioning. The AI's role is to compress and structure public research; final pair-trade conviction rests on the team's own fundamental and valuation work.

---

## Pre-Presentation Checklist

1. [ ] `python fetch_locally.py` — generate fresh `data/last_snapshot.json`.
2. [ ] Commit and push.
3. [ ] Vercel auto-deploys; visit your URL and click **Run Analysis** to confirm live mode works.
4. [ ] Open the production URL in advance from the venue Wi-Fi (or use a phone hotspot as backup).
5. [ ] If the venue Wi-Fi is bad, the snapshot fallback kicks in automatically — no panic.
