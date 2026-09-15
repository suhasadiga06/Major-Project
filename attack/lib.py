"""Shared helpers for attack/ scripts.

Deliberately dependency-light -- this runs on the Kali attack laptop, not
just the IDS laptop, so it only needs `pymodbus` + `PyYAML` (both already
required project-wide), not the IDS's heavier deps (pyarrow/pandas/sklearn).
Importing `ids.config` directly is safe for that reason -- `ids/__init__.py`
is empty, so it pulls in nothing beyond `yaml`. Every script here reads the
PLC address the same way the IDS and the HMI do: `ids/config.yaml`, the
single source of truth -- never hardcode an IP in an attack script.
"""
from __future__ import annotations

import contextlib
import pathlib
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ids.config import load as load_config  # noqa: E402
from pymodbus.client import ModbusTcpClient  # noqa: E402


def plc_client(cfg: dict | None = None) -> tuple[ModbusTcpClient, dict]:
    """A connected ModbusTcpClient + the `plc:` config block it was built from."""
    cfg = cfg or load_config()
    plc = cfg["plc"]
    client = ModbusTcpClient(plc["ip"], port=plc["port"])
    if not client.connect():
        raise ConnectionError(f"could not reach PLC at {plc['ip']}:{plc['port']}")
    return client, plc


@contextlib.contextmanager
def labelled_run(attack_type: str, params: dict | None = None, notes: str | None = None):
    """Best-effort attack_runs bookkeeping (see ids/store.py's schema).

    Only works when `storage.db_path` (data/gridshield.db) is reachable on
    THIS machine -- i.e. when this script runs on the same laptop as
    `ids.run`. Kali and the IDS laptop are separate machines with no shared
    filesystem, so a Kali-side run is NOT labelled automatically; this
    prints a clear notice and yields None rather than silently pretending it
    worked. Correlate by wall-clock time in that case, or run this script
    from the IDS laptop for a properly self-labelling capture.
    """
    cfg = load_config()
    db_path = pathlib.Path(cfg["storage"]["db_path"])
    if not db_path.exists():
        print(
            f"[lib] {db_path} not found on this machine -- attack_runs NOT labelled. "
            "Run this from the IDS laptop, or correlate by timestamp instead.",
            file=sys.stderr,
        )
        yield None
        return

    import json

    db = sqlite3.connect(db_path)
    try:
        cur = db.execute(
            "INSERT INTO attack_runs (attack_type, params, start_ts, notes) VALUES (?, ?, ?, ?)",
            (attack_type, json.dumps(params or {}), time.time(), notes),
        )
        db.commit()
        run_id = cur.lastrowid
        print(f"[lib] attack_run {run_id} ({attack_type}) started")
        yield run_id
    finally:
        db.execute("UPDATE attack_runs SET end_ts = ? WHERE id = ?", (time.time(), run_id))
        db.commit()
        db.close()
        print(f"[lib] attack_run {run_id} ({attack_type}) ended")
