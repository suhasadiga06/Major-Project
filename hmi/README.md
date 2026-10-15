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

Opens on `http://localhost:5050`. By default (`hmi.via_gateway: true`) the HMI
reaches the PLC through the Security Gateway at `network.ids_host:5502`, so
`python -m ids.run` must be running on the IDS laptop, and its gateway rules
(allowlist, replay, lockdown) apply to HMI commands too. Set
`hmi.via_gateway: false` in `ids/config.local.yaml` to talk to `plc.ip:502`
directly (the old behaviour: bypasses the gateway).

### HMI on its own laptop (three-laptop setup)

| laptop | runs | per-machine setup |
|---|---|---|
| IDS | `python -m ids.run` (Arduino plugged in here) | `python -m ids.netfix --ids --hmi <HMI laptop IP>`; firewall: allow inbound 5502, and 5051 from the HMI laptop only |
| HMI | `python hmi/app.py` | `python -m ids.netfix --attack <IDS laptop IP>` (same role as Kali: it only needs `network.ids_host`) |
| Attack | `attack/menu.py` | `python -m ids.netfix --attack <IDS laptop IP>` |

`--hmi` adds the HMI laptop to `network.allowlist` (the gateway passes its
commands), sets `dashboard.host: 0.0.0.0` and lists it in
`dashboard.remote_clients`, which may only `GET /api/status`. The gateway
toggle and "Clear lockdown" stay local-only, so nobody on the network can
switch the defences off. Restart `ids.run` afterwards. The HMI prints the
address it dials and where it reads IDS status from when it starts.

### Without hardware attached

```
HMI_MOCK=1 python app.py
```

Swaps in an in-memory fake PLC so the UI can be developed/demoed without the
Pi reachable. Never use mock mode to justify skipping a real coil-write test
before trusting this against the actual bench.

## Files

- `app.py` — Flask routes: `GET /` (dashboard), `GET /api/status`, `POST /api/motor`
- `plc_client.py` — Modbus TCP wrapper (`PLCClient`) + `MockPLCClient` for `HMI_MOCK=1`
- `templates/index.html`, `static/` — the dashboard itself
