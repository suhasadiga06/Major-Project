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
import os
import pathlib
import socket
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ids.config import load as load_config  # noqa: E402
from pymodbus.client import ModbusTcpClient  # noqa: E402

# Set ATTACK_VIA_GATEWAY=1 to route every attack script through the active
# defense layer (ids/gateway.py) instead of hitting the PLC directly -- the
# "after" side of the before/after security demo. Same attack, same flags;
# only the wire path changes. The gateway forwards allowed traffic to the
# real PLC unchanged, so this is a single env var, not a config edit, and
# nothing about the attack scripts themselves needs to know it's happening.
_VIA_GATEWAY = os.environ.get("ATTACK_VIA_GATEWAY") == "1"


def target(cfg: dict | None = None) -> tuple[str, int]:
    """(ip, port) to dial for Modbus traffic -- the real PLC directly, or
    the active-defense gateway when ATTACK_VIA_GATEWAY=1 (see module
    docstring). Every attack script gets its connection target from here
    rather than reading plc['ip']/plc['port'] directly, so the env var
    reliably covers scripts that open their own raw socket too, not just
    the ones going through plc_client(). Needs the FULL config (not a
    partial {"plc": ...} dict) -- callers that only have the plc sub-block
    in hand should pass the whole cfg they already loaded, or omit it here
    to load fresh."""
    cfg = cfg or load_config()
    if _VIA_GATEWAY:
        gw = cfg["gateway"]
        # The gateway runs ON THE IDS LAPTOP, not the PLC -- it usually binds
        # 0.0.0.0 (all interfaces), which isn't itself a dialable address for
        # a remote client, so a real IP to connect TO has to come from
        # network.ids_host (documented there as "this laptop's Ethernet IP"),
        # never from listen_host.
        ip = gw["listen_host"] if gw["listen_host"] not in ("0.0.0.0", "::") else cfg["network"]["ids_host"]
        print(f"[lib] ATTACK_VIA_GATEWAY=1 -- routing through the gateway at {ip}:{gw['listen_port']} instead of the PLC directly")
        return ip, gw["listen_port"]
    return cfg["plc"]["ip"], cfg["plc"]["port"]


# ids/gateway.py answers a policy rejection with this Modbus exception code, so
# an attack script can tell "the security gateway blocked me" apart from a PLC
# error, a timeout or a dropped connection (all of which used to print the same
# bare "FAILED").
GATEWAY_REJECT_CODE = 0x0A


def is_gateway_block(result) -> bool:
    return getattr(result, "exception_code", None) == GATEWAY_REJECT_CODE


def describe_failure(result) -> str:
    if is_gateway_block(result):
        return "BLOCKED BY SECURITY GATEWAY"
    return f"FAILED ({result})"


def plc_client(cfg: dict | None = None) -> tuple[ModbusTcpClient, dict]:
    """A connected ModbusTcpClient + the `plc:` config block it was built from."""
    cfg = cfg or load_config()
    plc = cfg["plc"]
    ip, port = target(cfg)
    client = ModbusTcpClient(ip, port=port)
    if not client.connect():
        raise ConnectionError(f"could not reach {'gateway' if _VIA_GATEWAY else 'PLC'} at {ip}:{port}")
    return client, plc


@contextlib.contextmanager
def labelled_run(attack_type: str, params: dict | None = None, notes: str | None = None):
    """Best-effort attack_runs bookkeeping (see ids/store.py's schema).

    Only works when `storage.db_path` (data/ids.db) is reachable on
    THIS machine -- i.e. when this script runs on the same laptop as
    `ids.run`. Kali and the IDS laptop are separate machines with no shared
    filesystem, so a Kali-side run is NOT labelled automatically; this
    prints a clear notice and yields None rather than silently pretending it
    worked. Correlate by wall-clock time in that case, or run this script
    from the IDS laptop for a properly self-labelling capture.
    """
    import json

    cfg = load_config()
    db_path = pathlib.Path(cfg["storage"]["db_path"])
    if not db_path.exists():
        # Remote (Kali) run: no database here, so append the run to a local
        # JSON-lines log instead. Copy that file to the IDS laptop and import
        # it with `python attack/label_remote_run.py --from-file <file>`.
        log_path = pathlib.Path(__file__).resolve().parent / "remote_runs.jsonl"
        record = {"attack_type": attack_type, "params": {**(params or {}), "source": "kali"},
                  "notes": notes, "host": socket.gethostname(), "start_ts": time.time()}
        print(f"[lib] {db_path} not found -- logging this run to {log_path} "
              "(import it on the IDS laptop with label_remote_run.py --from-file)", file=sys.stderr)
        try:
            yield None
        finally:
            record["end_ts"] = time.time()
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, default=str) + "\n")
            print(f"[lib] run logged: {attack_type} {record['start_ts']:.3f} -> {record['end_ts']:.3f}")
        return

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
