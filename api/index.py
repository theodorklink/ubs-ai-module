"""
Vercel Python serverless entrypoint.

FastAPI app exposing POST /api/run -> runs the full research pipeline
and returns the ResearchReport as JSON.

Project layout (Vercel-conformant):
  api/index.py    <- this file (entrypoint, exports `app`)
  lib/            <- helper modules (imported via project-root sys.path)
"""

from __future__ import annotations

import os
import sys
import traceback

# Make the project-root `lib` package importable.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from lib.research_engine import ResearchEngine  # noqa: E402

app = FastAPI(title="UBS AI Module - Research Intelligence")


@app.post("/api/run")
async def run_pipeline():
    try:
        engine = ResearchEngine()
        report = engine.run_full()
        return report
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "error": True,
                "type": type(e).__name__,
                "message": str(e),
                "trace": traceback.format_exc()[-1500:],
            },
        )


@app.get("/api/run")
async def run_pipeline_get_hint():
    raise HTTPException(
        status_code=405,
        detail="POST /api/run to trigger the pipeline.",
        headers={"Allow": "POST"},
    )


@app.get("/api/health")
async def health():
    return {"ok": True, "service": "ubs-ai-module"}
