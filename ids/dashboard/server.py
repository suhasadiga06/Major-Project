"""GridShield IDS dashboard -- the IDS operator view.

Deliberately separate from hmi/ (that's the SCADA/PLC control view). This
one is read-only: it polls Pipeline.snapshot() and shows what the detection
pipeline currently sees -- sensor readings, per-stage verdicts, collector
connectivity, recent incidents. It never talks to the PLC.

Runs as a Flask app in its own thread inside the same process as the IDS
(see ids/run.py) so it can read Pipeline's in-memory state directly, with
no IPC. math.inf ages (a collector that hasn't reported yet) are replaced
with None before jsonify -- Python's json module happily emits the
non-standard `Infinity` token, which JS's JSON.parse rejects.
"""
from __future__ import annotations

import math
from typing import Any

from flask import Flask, jsonify, render_template

from ..pipeline import Pipeline


def _clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj


def create_app(pipeline: Pipeline) -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/status")
    def api_status():
        return jsonify(_clean(pipeline.snapshot()))

    return app
