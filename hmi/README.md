# hmi

Custom motor/SSR control dashboard — a small Flask app, not OpenPLC's built-in
Monitoring tab. Talks to the PLC over Modbus TCP using the shared
`ids/config.yaml` (same `PLC_IP`/coil/unit-id as the IDS and attack scripts).

Single control: a toggle that writes coil 0 (`%QX0.0`, SSR_Control). The
motor graphic ramps its spin up/down smoothly on state changes rather than
snapping instantly, and the panel polls `/api/status` once a second so it
reflects the PLC's actual state (including changes made from elsewhere, e.g.
an attack script) — the toggle isn't just a local UI flag.

## Run

```
cd hmi
python app.py
```

Opens on `http://localhost:5050`. Requires `ids/config.yaml`'s `plc.ip` to be
filled in (see `plc-config/README.md`).

### Without hardware attached

```
GRIDSHIELD_MOCK=1 python app.py
```

Swaps in an in-memory fake PLC so the UI can be developed/demoed without the
Pi reachable. Never use mock mode to justify skipping a real coil-write test
before trusting this against the actual bench.

## Files

- `app.py` — Flask routes: `GET /` (dashboard), `GET /api/status`, `POST /api/motor`
- `plc_client.py` — Modbus TCP wrapper (`PLCClient`) + `MockPLCClient` for `GRIDSHIELD_MOCK=1`
- `templates/index.html`, `static/` — the dashboard itself
