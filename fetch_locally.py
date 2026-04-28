"""
Local snapshot generator.

Run this once before the presentation to produce a fresh
`data/last_snapshot.json` that the deployed dashboard will use as a fallback
if the live `/api/run` call fails (slow venue Wi-Fi, rate-limit, etc.).

Usage:
    cp .env.example .env       # paste TAVILY_API_KEY and GEMINI_API_KEY
    pip install -r requirements.txt
    python fetch_locally.py

The script writes data/last_snapshot.json. Commit it; Vercel will serve it.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "api"))

try:
    from dotenv import load_dotenv  # type: ignore
    # override=True: replace any pre-existing (empty) shell vars with .env values
    load_dotenv(ROOT / ".env", override=True)
except Exception:
    pass

from _lib.research_engine import ResearchEngine  # noqa: E402


def main() -> int:
    if not os.getenv("TAVILY_API_KEY"):
        print("ERROR: TAVILY_API_KEY not set. Put it in .env or export it.", file=sys.stderr)
        return 1
    if not os.getenv("GEMINI_API_KEY") and (os.getenv("LLM_PROVIDER") or "gemini") == "gemini":
        print("ERROR: GEMINI_API_KEY not set. Put it in .env or export it.", file=sys.stderr)
        return 1

    def progress(step: int, status: str, label: str) -> None:
        print(f"  [step {step}/{5}] {status:>8s}  {label}")

    print("Running pipeline...")
    engine = ResearchEngine()
    report = engine.run_full(on_step=progress)

    out_path = ROOT / "data" / "last_snapshot.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}")
    print(f"Pipeline duration: {report.get('pipeline_duration_seconds', 0)}s")
    print(f"Citations:         {len(report.get('raw_citations', []))}")
    print("\nNow commit data/last_snapshot.json so Vercel serves it as fallback.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
