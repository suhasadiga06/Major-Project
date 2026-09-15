"""GridShield HMI — motor on/off control dashboard.

Talks to the PLC over Modbus TCP (coil 0 / %QX0.0 = SSR_Control), using the
same ids/config.yaml every other component reads. Run with GRIDSHIELD_MOCK=1
to drive the UI against a simulated PLC when the bench isn't wired up.
"""
from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request

from plc_client import MockPLCClient, PLCClient

app = Flask(__name__)

_MOCK = os.environ.get("GRIDSHIELD_MOCK") == "1"
plc = MockPLCClient() if _MOCK else PLCClient()


@app.get("/")
def index():
    return render_template("index.html", mock=_MOCK)


@app.get("/api/status")
def api_status():
    return jsonify(plc.status())


@app.post("/api/motor")
def api_motor():
    body = request.get_json(silent=True) or {}
    on = bool(body.get("on"))
    ok = plc.set_motor(on)
    if not ok:
        return jsonify({"ok": False, "error": "write failed — PLC unreachable"}), 502
    return jsonify({"ok": True, **plc.status()})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=_MOCK)
