"""SCADA IDS dashboard -- the IDS operator view.

Deliberately separate from hmi/ (that's the SCADA/PLC control view). This
one is read-only: it polls Pipeline.snapshot() and shows what the detection
pipeline currently sees -- sensor readings, per-stage verdicts, collector
connectivity, recent incidents. It never talks to the PLC.

Runs as a Flask app in its own thread inside the same process as the IDS
(see ids/run.py) so it can read Pipeline's in-memory state directly, with
no IPC. math.inf ages (a collector that hasn't reported yet) are replaced
with None before jsonify -- Python's json module happily emits the
non-standard `Infinity` token, which JS's JSON.parse rejects.

One exception to "never talks to the PLC": /api/gateway/toggle flips the
Security Gateway's enforcement state, and /api/gateway/clear_lockdown
clears a physics-triggered lockdown (see ids/gateway.py, ids/lockdown.py)
by writing gateway.state_path -- still no Modbus traffic from this
process, just a JSON file the separate gateway proxy reads fresh on every
request.

Access: loopback and this laptop's own addresses get everything. When the
HMI runs on another laptop (dashboard.host 0.0.0.0), the IPs in
dashboard.remote_clients may GET /api/status only -- the gateway toggle and
"Clear lockdown" stay local, so nobody else on the network can switch the
defences off.
"""
from __future__ import annotations

import json
import math
import pathlib
from typing import Any

from flask import Flask, jsonify, render_template, request

from ..config import CONFIG
from ..netdetect import local_ipv4s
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

    local_addrs = {"127.0.0.1", "::1", *local_ipv4s()}
    remote_clients = set(CONFIG.get("dashboard", {}).get("remote_clients") or [])

    @app.before_request
    def _restrict_remote():
        ip = request.remote_addr
        if ip in local_addrs:
            return None
        if ip in remote_clients and request.method == "GET" and request.path == "/api/status":
            return None
        return jsonify({"error": f"{ip} may not use this dashboard (see dashboard.remote_clients)"}), 403

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/status")
    def api_status():
        return jsonify(_clean(pipeline.snapshot()))

    gateway_state_path = pathlib.Path(CONFIG.get("gateway", {}).get("state_path", "data/gateway_state.json"))

    def _read_gateway_state() -> dict:
        try:
            return json.loads(gateway_state_path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_gateway_state(state: dict) -> dict:
        gateway_state_path.parent.mkdir(parents=True, exist_ok=True)
        gateway_state_path.write_text(json.dumps(state))
        return state

    def _gateway_response(state: dict):
        return jsonify({
            "security_enabled": bool(state.get("security_enabled", False)),
            "lockdown": bool(state.get("lockdown", False)),
            # WHICH gateway this dashboard controls -- attack scripts print the
            # address they dial ("routing through the gateway at ..."), so the
            # two can be matched by eye. Toggling a dashboard on a different
            # laptop silently does nothing to this laptop's gateway.
            "gateway_address": f'{CONFIG["network"]["ids_host"]}:{CONFIG.get("gateway", {}).get("listen_port", 5502)}',
        })

    @app.get("/api/gateway/state")
    def api_gateway_state():
        return _gateway_response(_read_gateway_state())

    @app.post("/api/gateway/toggle")
    def api_gateway_toggle():
        # Body {"enabled": true|false} SETS the state (what the click meant, as
        # seen on screen). Without a body it still flips, for old clients. A
        # blind flip inverts whatever the file holds, so a stale page, a second
        # tab, or another person's click could turn the gateway the WRONG way.
        state = _read_gateway_state()
        body = request.get_json(silent=True) or {}
        if "enabled" in body:
            state["security_enabled"] = bool(body["enabled"])
        else:
            state["security_enabled"] = not state.get("security_enabled", False)
        if not state["security_enabled"]:
            state["lockdown"] = False   # OFF = passthrough; a stale lockdown banner would be a lie
        return _gateway_response(_write_gateway_state(state))

    @app.post("/api/gateway/clear_lockdown")
    def api_gateway_clear_lockdown():
        state = _read_gateway_state()
        state["lockdown"] = False
        return _gateway_response(_write_gateway_state(state))

    return app
