"""Label an attack run that was executed on a machine other than the IDS
laptop (e.g. Kali) -- one with no shared filesystem, so `attack/lib.py`'s
`labelled_run()` couldn't write to `data/ids.db` live.

Run this on the IDS laptop AFTER the remote run finishes. It only inserts
into `attack_runs`; `ids/ml/dataset.py` labels frames by joining against
that table's [start_ts, end_ts] windows offline, so no already-recorded
frame needs to be touched -- see its module docstring.

Two ways to use it:

1. From Kali's run log (preferred). Since 2026-10-13, every attack script
   run on a machine without data/ids.db appends one line per run to
   `attack/remote_runs.jsonl` there (type, params incl. source=kali, start
   and end epoch seconds). Copy that file to the IDS laptop, then:

       python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <s> --dry-run
       python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <s>

   `--offset` is added to every Kali timestamp to get IDS-laptop time
   (IDS clock minus Kali clock; measure it with `date +%s.%N` on Kali and
   `python -c "import time; print(time.time())"` on the IDS laptop at the
   same moment). Runs already in attack_runs (same type, start within 1 s)
   are skipped, so importing the same file twice is safe.

2. One run by hand, from noted times:

       python attack/label_remote_run.py unauthorized_write \\
           --start 1758123456.0 --end 1758123468.5 \\
           --param source=kali --notes "run from Kali, non-allowlisted host"

   For unauthorized_write and dos_write_flood, `--param source=kali` is
   required, or ids/ml/dataset.py leaves the frames labelled normal.

Timestamps are Unix epoch seconds (float). If you only noted wall-clock
time on the remote machine, convert with e.g.:
    python -c "import time; print(time.mktime(time.strptime('2026-09-18 14:32:00', '%Y-%m-%d %H:%M:%S')))"
Only meaningful if both machines' clocks were in sync (a few seconds off is
fine; minutes is not -- Stage 5/6 windows are second-scale).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ids.config import load as load_config  # noqa: E402


def _already_labelled(db: sqlite3.Connection, attack_type: str, start: float) -> bool:
    row = db.execute("SELECT 1 FROM attack_runs WHERE attack_type = ? AND ABS(start_ts - ?) < 1.0",
                     (attack_type, start)).fetchone()
    return row is not None


def _from_file(path: pathlib.Path, offset: float) -> list[dict]:
    runs = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("end_ts") is None:
            print(f"[label_remote_run] line {n}: no end_ts (run interrupted?) -- skipped")
            continue
        runs.append({"attack_type": r["attack_type"], "params": r.get("params") or {},
                     "start": r["start_ts"] + offset, "end": r["end_ts"] + offset,
                     "notes": r.get("notes") or f"imported from {path.name} (host {r.get('host')}, offset {offset:+.2f}s)"})
    return runs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("attack_type", nargs="?", help="e.g. unauthorized_write, dos_write_flood (not with --from-file)")
    parser.add_argument("--start", type=float, help="run start, Unix epoch seconds")
    parser.add_argument("--end", type=float, help="run end, Unix epoch seconds")
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE",
                         help="attack parameter to record, repeatable (e.g. --param count=3 --param interval=2)")
    parser.add_argument("--notes", default=None)
    parser.add_argument("--from-file", type=pathlib.Path, help="import every run in a Kali remote_runs.jsonl")
    parser.add_argument("--offset", type=float, default=0.0,
                        help="seconds added to the file's timestamps (IDS clock minus Kali clock)")
    parser.add_argument("--dry-run", action="store_true", help="print what would be inserted, change nothing")
    args = parser.parse_args()

    if args.from_file:
        if args.attack_type or args.start is not None or args.end is not None:
            parser.error("--from-file takes no attack_type/--start/--end")
        runs = _from_file(args.from_file, args.offset)
    else:
        if not args.attack_type or args.start is None or args.end is None:
            parser.error("give attack_type, --start and --end (or --from-file)")
        params = {}
        for kv in args.param:
            if "=" not in kv:
                parser.error(f"--param must be KEY=VALUE, got {kv!r}")
            k, v = kv.split("=", 1)
            params[k] = v
        runs = [{"attack_type": args.attack_type, "params": params,
                 "start": args.start, "end": args.end, "notes": args.notes}]

    now = time.time()
    for r in runs:
        if r["end"] <= r["start"]:
            parser.error(f"{r['attack_type']}: end must be after start")
        if r["end"] > now + 60:
            parser.error(f"{r['attack_type']}: end ({r['end']}) is in the future -- epoch seconds? right --offset?")

    cfg = load_config()
    db_path = pathlib.Path(cfg["storage"]["db_path"])
    if not db_path.exists():
        sys.exit(f"{db_path} not found -- run this on the IDS laptop, where ids.run writes its database.")

    db = sqlite3.connect(db_path)
    try:
        for r in runs:
            when = f"{r['end'] - r['start']:.1f}s from {time.ctime(r['start'])}"
            if _already_labelled(db, r["attack_type"], r["start"]):
                print(f"[label_remote_run] already labelled, skipped: {r['attack_type']} {when}")
                continue
            if args.dry_run:
                print(f"[label_remote_run] would record: {r['attack_type']} {when} params={r['params']}")
                continue
            cur = db.execute(
                "INSERT INTO attack_runs (attack_type, params, start_ts, end_ts, notes) VALUES (?, ?, ?, ?, ?)",
                (r["attack_type"], json.dumps(r["params"]), r["start"], r["end"], r["notes"]),
            )
            db.commit()
            print(f"[label_remote_run] attack_run {cur.lastrowid} ({r['attack_type']}) recorded: {when}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
