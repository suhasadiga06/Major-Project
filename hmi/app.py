"""SCADA HMI — motor on/off control dashboard.

Talks to the PLC over Modbus TCP (coil 0 / %QX0.0 = SSR_Control), using the
same ids/config.yaml every other component reads. Run with HMI_MOCK=1
to drive the UI against a simulated PLC when the bench isn't wired up.

Also does one read-only thing beyond that: /api/status makes a short-timeout
HTTP GET to the IDS dashboard's own /api/status (ids/dashboard/server.py,
same process family as ids/run.py) to source the "IDS status"/"anomalies"/
"alerts" pills. This never writes anything and never touches the PLC through
that path -- if the IDS process isn't running, those pills just read
"offline"/"--" and everything else (motor control, PLC-reported sensors)
keeps working normally.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import time
import urllib.request

from flask import Flask, jsonify, render_template, request

from plc_client import MockPLCClient, PLCClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from ids.config import load as load_config  # noqa: E402

app = Flask(__name__)

_MOCK = os.environ.get("HMI_MOCK") == "1"
plc = MockPLCClient() if _MOCK else PLCClient()

_cfg = load_config()
_dash_cfg = _cfg.get("dashboard", {})
_IDS_STATUS_URL = f"http://{_dash_cfg.get('host', '127.0.0.1')}:{_dash_cfg.get('port', 5051)}/api/status"

_prev_heartbeat: dict = {"value": None, "ts": None}


def _fetch_ids_status() -> dict | None:
    try:
        with urllib.request.urlopen(_IDS_STATUS_URL, timeout=0.5) as resp:
            return json.loads(resp.read())
    except Exception:
        return None


def _verdict(ids_status: dict | None, stage: str) -> str | None:
    if not ids_status:
        return None
    for v in ids_status.get("verdicts") or []:
        if v.get("stage") == stage:
            return v.get("state")
    return None


def _pills(plc_status: dict, ids_status: dict | None) -> dict:
    now = time.time()
    hb = plc_status.get("heartbeat")
    hb_moved = hb is not None and hb != _prev_heartbeat["value"]
    if hb is not None:
        _prev_heartbeat["value"] = hb
        _prev_heartbeat["ts"] = now
    hb_recent = _prev_heartbeat["ts"] is not None and (now - _prev_heartbeat["ts"]) < 5

    s1 = _verdict(ids_status, "s1")
    s4 = _verdict(ids_status, "s4")

    plc_connection = "online" if plc_status.get("connected") else "offline"
    modbus_traffic = "normal" if (hb_moved or hb_recent) and s4 != "alert" else "anomalous"
    network_status = "at_risk" if (s1 == "alert") else "secure"
    ids_active = ids_status is not None and ids_status.get("running")
    ids_state = "active" if ids_active else "offline"
    anomalies = len(ids_status.get("incidents") or []) if ids_status else None
    alerts = (
        sum(1 for v in (ids_status.get("verdicts") or []) if v.get("state") == "alert")
        if ids_status else None
    )

    return {
        "plc_connection": plc_connection,
        "modbus_traffic": modbus_traffic,
        "network_status": network_status,
        "ids_status": ids_state,
        "anomalies": anomalies,
        "alerts": alerts,
    }


@app.get("/")
def index():
    return render_template("index.html", mock=_MOCK)


@app.get("/api/status")
def api_status():
    plc_status = plc.status()
    ids_status = _fetch_ids_status()
    return jsonify({**plc_status, "pills": _pills(plc_status, ids_status)})


@app.post("/api/motor")
def api_motor():
    body = request.get_json(silent=True) or {}
    on = bool(body.get("on"))
    ok = plc.set_motor(on)
    if not ok:
        return jsonify({"ok": False, "error": "write failed — PLC unreachable"}), 502
    return jsonify({"ok": True, **plc.status()})


if __name__ == "__main__":
    # threaded=True matters here: every /api/status call makes an outbound
    # HTTP request to the IDS dashboard (_fetch_ids_status), and Flask's dev
    # server is single-threaded by default -- without this, one slow/stuck
    # request (a flaky network path, or just two browser tabs open on this
    # page) queues up behind it and the whole HMI appears to freeze. PLCClient
    # already guards its Modbus connection with its own lock, so concurrent
    # requests are safe.
    app.run(host="0.0.0.0", port=5050, debug=_MOCK, threaded=True)
