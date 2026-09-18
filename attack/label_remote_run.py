"""Label an attack run that was executed on a machine other than the IDS
laptop (e.g. Kali) -- one with no shared filesystem, so `attack/lib.py`'s
`labelled_run()` couldn't write to `data/ids.db` live.

Run this on the IDS laptop AFTER the remote run finishes, using the
start/end wall-clock times you noted on the remote machine. It only inserts
into `attack_runs`; `ids/ml/dataset.py` labels frames by joining against
that table's [start_ts, end_ts] windows offline, so no already-recorded
frame needs to be touched -- see its module docstring.

    python attack/label_remote_run.py unauthorized_write \\
        --start 1758123456.0 --end 1758123468.5 \\
        --notes "run from Kali, non-allowlisted host"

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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("attack_type", help="e.g. unauthorized_write, dos_write_flood")
    parser.add_argument("--start", type=float, required=True, help="run start, Unix epoch seconds")
    parser.add_argument("--end", type=float, required=True, help="run end, Unix epoch seconds")
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE",
                         help="attack parameter to record, repeatable (e.g. --param count=3 --param interval=2)")
    parser.add_argument("--notes", default=None)
    args = parser.parse_args()

    if args.end <= args.start:
        parser.error("--end must be after --start")
    now = time.time()
    if args.end > now + 60:
        parser.error(f"--end ({args.end}) is in the future -- check you passed epoch seconds, not a wall-clock string")

    params = {}
    for kv in args.param:
        if "=" not in kv:
            parser.error(f"--param must be KEY=VALUE, got {kv!r}")
        k, v = kv.split("=", 1)
        params[k] = v

    cfg = load_config()
    db_path = pathlib.Path(cfg["storage"]["db_path"])
    if not db_path.exists():
        sys.exit(f"{db_path} not found -- run this on the IDS laptop, where ids.run writes its database.")

    db = sqlite3.connect(db_path)
    try:
        cur = db.execute(
            "INSERT INTO attack_runs (attack_type, params, start_ts, end_ts, notes) VALUES (?, ?, ?, ?, ?)",
            (args.attack_type, json.dumps(params), args.start, args.end, args.notes),
        )
        db.commit()
        run_id = cur.lastrowid
    finally:
        db.close()

    duration = args.end - args.start
    print(f"[label_remote_run] attack_run {run_id} ({args.attack_type}) recorded: "
          f"{duration:.1f}s window starting at {time.ctime(args.start)}")


if __name__ == "__main__":
    main()
