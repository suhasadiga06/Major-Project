"""One-shot attack campaign for Stage 7 training data.

    python attack/campaign.py                 # preview the plan, run nothing
    python attack/campaign.py --go            # actually run it

Runs the three TRAINABLE attack types back to back, varied across registers,
magnitudes, rates and intervals -- the variety the hold-out needs, since
Stage 7's `fdia_inject` recall is 0 whenever a held-out day uses a register or
value never seen in training (see reports/final/ch4.md). It drives the real
attack scripts (`fdia_inject.py`, `stealthy_creep.py`, `replay.py`) as
subprocesses, so each run self-labels exactly as a manual run would:

  * on Kali (no data/ids.db): every run is appended to attack/remote_runs.jsonl.
    Copy that file to the IDS laptop afterwards and import it:
        python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <IDS-minus-Kali s> --dry-run
        python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <same>
  * on the IDS laptop (has data/ids.db): each run is written straight to
    attack_runs. No import step. Less realistic (allowlisted source) but valid
    for these three types, which are not source-gated.

NOT included, on purpose: `unauthorized_write` and `dos_write_flood`. They
physically cycle the SSR/motor and are excluded from training anyway
(_EXCLUDED_LABELS). Run those by hand, with the motor watched, via attack/menu.py.

BEFORE running:
  * The IDS laptop is recording (`python -m ids.run`) and its Security Gateway
    is OFF -- these attacks must REACH the PLC to produce training signal, and
    gateway ON would block this (non-allowlisted) host at Rule A.
  * The motor can stay OFF the whole time; none of these three need it.
  * Note the IDS-minus-Kali clock offset now (see label_remote_run.py).

Scope flags: --quick (1 pass), default (2 passes of the FDIA/creep grid),
--full (3 passes); --only fdia,creep,replay to restrict; --gap SECONDS for the
quiet interval between runs (default 8, so the normal class covers the same
conditions).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PY = sys.executable
LOG = HERE / "remote_runs.jsonl"

# Absolute fake values injected into each mirror register, small -> large.
# Idle baselines (motor off): voltage ~7 V, current ~0.06 A, RPM 0, temp ~30 C,
# power ~0.4 W, so each value below is a growing mismatch against ground truth.
FDIA_VALUES = {
    "voltage": [20, 60, 230],
    "current": [0.3, 1.0, 5.0],
    "rpm": [600, 3000, 18000],
    "temp": [38, 48, 70],
    "power": [20, 60, 200],
}
FDIA_HOLD = 5.0          # seconds of rewriting -> ~50 labelled ticks at 10 Hz

# (register, target value, ramp seconds)
CREEP_RUNS = [
    ("voltage", 230, 25), ("voltage", 230, 45),
    ("current", 4.0, 20),
    ("rpm", 15000, 30),
    ("temp", 55, 25),
    ("power", 150, 20),
]

# (repeats, interval seconds)
REPLAY_RUNS = [(10, 1.0), (20, 0.5), (15, 2.0)]


def build_plan(passes: int, only: set[str]) -> list[tuple[str, list[str], float]]:
    """Each item: (human label, argv for the attack script, rough seconds)."""
    plan: list[tuple[str, list[str], float]] = []
    for _ in range(passes):
        if "fdia" in only:
            for reg, values in FDIA_VALUES.items():
                for v in values:
                    plan.append((f"fdia {reg}={v}",
                                 ["fdia_inject.py", "--register", reg, "--value", str(v),
                                  "--hold", str(FDIA_HOLD), "--yes"], FDIA_HOLD + 1))
        if "creep" in only:
            for reg, target, dur in CREEP_RUNS:
                plan.append((f"creep {reg}->{target} / {dur}s",
                             ["stealthy_creep.py", "--register", reg, "--target", str(target),
                              "--duration", str(dur), "--yes"], dur + 1))
        if "replay" in only:
            for repeats, interval in REPLAY_RUNS:
                plan.append((f"replay x{repeats} @ {interval}s",
                             ["replay.py", "--repeats", str(repeats), "--interval", str(interval),
                              "--yes"], repeats * interval + 1))
    return plan


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true", help="actually run (default: preview the plan only)")
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--quick", action="store_true", help="1 pass of the FDIA/creep grid")
    scope.add_argument("--full", action="store_true", help="3 passes")
    ap.add_argument("--only", default="fdia,creep,replay",
                    help="comma list of fdia,creep,replay (default: all three)")
    ap.add_argument("--gap", type=float, default=8.0, help="quiet seconds between runs (default 8)")
    args = ap.parse_args()

    passes = 1 if args.quick else 3 if args.full else 2
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    bad = only - {"fdia", "creep", "replay"}
    if bad:
        ap.error(f"--only: unknown {', '.join(sorted(bad))} (pick from fdia,creep,replay)")

    plan = build_plan(passes, only)
    est = sum(sec + args.gap for _, _, sec in plan) / 60
    print(f"=== attack campaign: {len(plan)} runs, {passes} pass(es), ~{est:.0f} min "
          f"(incl. {args.gap:.0f}s gaps) ===")
    for i, (label, _, sec) in enumerate(plan, 1):
        print(f"  {i:2}. {label:<28} ~{sec:.0f}s")

    if not args.go:
        print("\nPreview only. Re-run with --go to execute. "
              "Confirm first: ids.run is recording, the Security Gateway is OFF, and you noted the clock offset.")
        return 0

    before = LOG.stat().st_size if LOG.exists() else 0
    ran = failed = 0
    t0 = time.monotonic()
    try:
        for i, (label, argv, _) in enumerate(plan, 1):
            print(f"\n[{i}/{len(plan)}] {label}")
            proc = subprocess.run([PY, str(HERE / argv[0]), *argv[1:]])
            if proc.returncode == 0:
                ran += 1
            else:
                failed += 1
                print(f"  !! exited {proc.returncode} -- continuing", file=sys.stderr)
            if i < len(plan):
                time.sleep(args.gap)   # quiet window labelled as normal
    except KeyboardInterrupt:
        print("\n(interrupted -- runs already completed are logged)", file=sys.stderr)

    mins = (time.monotonic() - t0) / 60
    print(f"\n=== done: {ran} ran, {failed} failed, {mins:.1f} min ===")
    if LOG.exists() and LOG.stat().st_size > before:
        n = sum(1 for _ in LOG.open(encoding="utf-8"))
        print(f"{LOG} now holds {n} logged run(s).")
        print("On the IDS laptop, after copying it over:")
        print("  python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <IDS-minus-Kali s> --dry-run")
        print("  python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <same>")
    else:
        print("No new rows in remote_runs.jsonl -- are you on the IDS laptop (runs went straight to data/ids.db), "
              "or did every run fail?")
    return 1 if failed and not ran else 0


if __name__ == "__main__":
    sys.exit(main())
