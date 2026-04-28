"""
Vercel Python serverless function: POST /api/run

Runs the research pipeline and returns the full ResearchReport as JSON.
Pipeline duration is typically 15-45s; Vercel function maxDuration is 60s
(see vercel.json).
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler

# Make `_lib` importable when this file runs as a Vercel function.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _lib.research_engine import ResearchEngine  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (Vercel naming)
        try:
            engine = ResearchEngine()
            report = engine.run_full()
            body = json.dumps(report, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except Exception as e:
            err_body = json.dumps({
                "error": True,
                "type": type(e).__name__,
                "message": str(e),
                "trace": traceback.format_exc()[-1500:],
            }).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(err_body)

    def do_GET(self):  # noqa: N802
        # Friendly hint for accidental browser GETs.
        self.send_response(405)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Allow", "POST")
        self.end_headers()
        self.wfile.write(json.dumps({
            "error": True,
            "message": "POST /api/run to trigger the pipeline.",
        }).encode("utf-8"))
