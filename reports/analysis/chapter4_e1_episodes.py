"""False-alarm audit for report Section 4.1.4 (experiment E1, as far as the recorded data allow).

    python reports/analysis/chapter4_e1_episodes.py

Replays every clean (non-attack) recorded frame of 15-19 September 2026 through Stages 1-6 with the CURRENT
ids/config.yaml and ids/detectors/, groups consecutive alert frames (gap <= 3 s) into episodes, and prints:
  * the evaluated hours per stage (a stage that returned `skip` is not counted),
  * every episode: stage, local start time, duration, alert types,
  * the per-stage episode count and rate per evaluated hour.
Read-only with respect to data/. The replay is cached in the scratchpad-independent file reports/analysis/_e1_cache.pkl
(git-ignored) so that re-running only re-prints.
"""
from __future__ import annotations

import pathlib
import pickle
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chapter4_analysis as c4  # noqa: E402

CACHE = HERE / "_e1_cache.pkl"
STAGES = ("s1", "s2", "s3", "s4", "s5", "s6")
GAP_S = 3.0


def get_replay() -> pd.DataFrame:
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    clean = c4.load_clean()
    out = c4.replay(clean)
    CACHE.write_bytes(pickle.dumps(out))
    return out


def episodes(o: pd.DataFrame) -> pd.DataFrame:
    rows = []
    ts = o.ts.to_numpy()
    for s in STAGES:
        idx = np.where(o[s + "_state"] == "alert")[0]
        if not len(idx):
            continue
        start = prev = idx[0]
        for i in idx[1:]:
            if ts[i] - ts[prev] > GAP_S:
                rows.append((s, start, prev))
                start = i
            prev = i
        rows.append((s, start, prev))
    ep = []
    for s, a, b in rows:
        types = o[s + "_type"].iloc[a:b + 1]
        types = types[o[s + "_state"].iloc[a:b + 1] == "alert"].value_counts().to_dict()
        ep.append({"stage": s, "start": pd.Timestamp(ts[a], unit="s"), "end": pd.Timestamp(ts[b], unit="s"),
                   "dur_s": round(ts[b] - ts[a] + 0.1, 1), "types": types})
    return pd.DataFrame(ep).sort_values(["stage", "start"]).reset_index(drop=True)


if __name__ == "__main__":
    o = get_replay()
    print("frames", len(o), "hours", round(len(o) / 36000, 2))
    hrs = {s: (o[s + "_state"] != "skip").sum() / 36000 for s in STAGES}
    ep = episodes(o)
    # replay timestamps are epoch seconds; show them as local time
    off = pd.Timestamp.now() - pd.Timestamp.utcnow().tz_localize(None)
    ep["start"] = ep["start"] + off
    ep["end"] = ep["end"] + off
    print("\nevaluated hours per stage:", {k: round(v, 2) for k, v in hrs.items()})
    print("\nepisodes per stage:")
    for s in STAGES:
        n = int((ep.stage == s).sum())
        print(f"  {s}: {n:3d} episodes over {hrs[s]:.2f} h evaluated = {n / hrs[s]:.2f}/h")
    pd.set_option("display.width", 250, "display.max_colwidth", 90, "display.max_rows", 500)
    print("\n", ep.to_string())
