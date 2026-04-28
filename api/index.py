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
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402

from lib.research_engine import ResearchEngine  # noqa: E402

app = FastAPI(title="UBS AI Module - Research Intelligence")


# ---------- Static file routes (Vercel routes everything here, so FastAPI
#            has to serve index.html and the snapshot itself).

@app.get("/")
async def root():
    path = os.path.join(_PROJECT_ROOT, "index.html")
    if not os.path.exists(path):
        raise HTTPException(404, "index.html not found")
    return FileResponse(path, media_type="text/html")


@app.get("/data/last_snapshot.json")
async def snapshot():
    path = os.path.join(_PROJECT_ROOT, "data", "last_snapshot.json")
    if not os.path.exists(path):
        raise HTTPException(404, "snapshot not found")
    return FileResponse(path, media_type="application/json")


# ---------- API routes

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
