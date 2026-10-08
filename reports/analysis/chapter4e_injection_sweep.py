"""Offline injection sweep for report Table 4.12 (stands in for the live low-rate injection experiment E2).

    python reports/analysis/chapter4e_injection_sweep.py

Method (a REPLAY injection, not a live attack): take clean recorded frames in which the PLC-mirror registers are fresh
and the plant is steady (idle, or running past its start-up transient). For each 5 s window, add a constant offset to
ONE PLC-reported register (voltage, current, RPM or temperature) -- exactly what a one-write-per-second injector would
leave in that register -- and run the real Stage 6 over the window. Reports, per state and offset:
  windows with any Stage 6 alert / windows tested, the median time to the first Stage 6 alert, and the same windows WITHOUT injection
  (control: Stage 6 false alerts on identical frames).
Network features are left untouched, so Stages 1-5 see nothing by construction: this isolates what the physics stage
does with a value-only injection that is quiet on the network. Whether such an injector stays below Stage 4's write
ceiling live is a property of the traffic, shown by the one-write-per-second argument in the report, not measured here.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chapter4_analysis as c4  # noqa: E402
from ids.config import CONFIG  # noqa: E402

TH = CONFIG["thresholds"]
WIN = 50  # frames = 5 s at 10 Hz
PER_STATE = 30

REG = {  # register -> (reported column, true column, tolerance floor, alert types that count)
    "voltage": ("plc_voltage_v", "voltage_v", TH["fdia_voltage_tol_v"], {"fdia_voltage_mismatch", "power_inconsistent"}),
    "current": ("plc_current_a", "current_a", TH["fdia_current_tol_a"], {"fdia_current_mismatch", "power_inconsistent"}),
    "rpm": ("plc_rpm", "rpm", TH["fdia_rpm_tol_rpm"], {"fdia_rpm_mismatch"}),
    "temp": ("plc_temp_c", "temp_c", TH["fdia_temp_tol_c"], {"fdia_temp_mismatch"}),
}
MULTS = (0.5, 1.0, 2.0, 5.0)


def pick_windows(c: pd.DataFrame, state: str) -> list[int]:
    cols = ["plc_voltage_v", "plc_current_a", "plc_rpm", "plc_temp_c", "plc_power_w", "voltage_v", "current_a", "rpm", "temp_c"]
    ok = c[cols].notna().all(axis=1) & (c["plc_mirror_age"] <= TH["plc_mirror_max_age_s"]) & c["coil0_cmd"].notna()
    ok &= c["time_since_edge"] > (20.0 if state == "idle" else 7.0)
    if state == "idle":
        ok &= (c["coil0_cmd"] == 0) & (c["current_a"] < 0.2) & (c["rpm"] < 500)
    else:
        ok &= (c["coil0_cmd"] == 1) & (c["current_a"] > 0.4) & (c["rpm"] > 5000)
    contiguous = (c["ts"].diff().fillna(0.1) < 0.25)
    good = (ok & contiguous).astype(int)
    run = good.rolling(WIN).sum().to_numpy()
    ends = np.where(run == WIN)[0]
    starts = [e - WIN + 1 for e in ends]
    chosen, last = [], -10**9
    for s in starts:
        if s - last >= (200 if state == "idle" else WIN):  # idle: 20 s apart; running: non-overlapping (runs are short)
            chosen.append(s)
            last = s
    if len(chosen) > PER_STATE:
        chosen = [chosen[i] for i in np.linspace(0, len(chosen) - 1, PER_STATE).astype(int)]
    return chosen


def context_start(c: pd.DataFrame, start: int) -> int | None:
    """First frame to replay for a window: just before the coil edge that preceded it, so Stage 6's per-edge state
    (has real movement been seen since the edge?) is warm. None if the stretch is not contiguous."""
    tse = float(c["time_since_edge"].iloc[start])
    if not np.isfinite(tse) or tse > 60:
        return None
    lead = int(tse * 10) + 10
    a = start - lead
    if a < 0 or (c["ts"].iloc[a:start + 1].diff().iloc[1:] > 0.25).any():
        return None
    return a


def run_window(c: pd.DataFrame, start: int, reg: str, offset: float) -> float | None:
    """Time (s) of the first Stage 6 alert inside the 5 s window, or None. The offset is applied only inside the window.
    Idle windows need no edge context (Stage 6b only checks movement after an ON command)."""
    a = context_start(c, start)
    if a is None:
        a = max(0, start - 20)
    seg = c.iloc[a:start + WIN].copy().reset_index(drop=True)
    inside = np.arange(len(seg)) >= (start - a)
    if offset:
        seg.loc[inside, REG[reg][0]] = seg.loc[inside, REG[reg][0]] + offset
    out = c4.replay(seg)
    w = out.iloc[start - a:]
    hit = np.where(w["s6_state"].to_numpy() == "alert")[0]
    return round(float(hit[0]) * 0.1, 1) if len(hit) else None


if __name__ == "__main__":
    c = c4.load_clean()
    for state in ("idle", "running"):
        starts = pick_windows(c, state)
        if state == "running":
            starts = [x for x in starts if context_start(c, x) is not None]
        # keep only windows whose un-injected control is silent, so every alert below is caused by the injection
        n_all = len(starts)
        starts = [x for x in starts if all(run_window(c, x, r, 0.0) is None for r in REG)]
        print(f"[{state}: {n_all} candidate windows, {n_all - len(starts)} dropped because Stage 6 already alerts on the unmodified frames]")
        print(f"\n=== state: {state}: {len(starts)} windows of {WIN} frames ===")
        if not starts:
            continue
        for reg, (rep_col, true_col, floor, counts) in REG.items():
            true_med = float(np.median(np.concatenate([c[true_col].iloc[s:s + WIN].to_numpy() for s in starts])))
            tol = max(floor, abs(true_med) * (TH.get(f"fdia_{reg}_tol_pct", 0.0)))
            ctrl = [run_window(c, s, reg, 0.0) for s in starts]
            print(f"{reg:8s} true median {true_med:9.2f}  effective tolerance {tol:7.2f}  "
                  f"control false alerts {sum(x is not None for x in ctrl)}/{len(starts)}")
            for m in MULTS:
                off = m * floor
                res = [run_window(c, s, reg, off) for s in starts]
                det = [x for x in res if x is not None]
                med = f"{np.median(det):.1f} s" if det else "-"
                print(f"   offset {off:9.2f} ({m:>3}x floor): detected {len(det):2d}/{len(res)}  median first alert {med}")
