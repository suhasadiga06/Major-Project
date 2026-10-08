"""Reproduces the recorded-data analysis used in report Chapter 4 (figures 4.1-4.3 and the replay audit).

    python reports/analysis/chapter4_analysis.py

Reads data/normal/**/*.parquet and data/ids.db, drops frames inside labelled attack runs (+2 s before, +15 s after),
replays the rest through Stages 1-6 with the CURRENT ids/config.yaml, and prints alert-episode summaries.
Figures are written to reports/figures/. Read-only with respect to data/.
"""
from __future__ import annotations

import glob
import math
import pathlib
import sqlite3
import sys
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ids.config import CONFIG  # noqa: E402
from ids.detectors.s1_network import NetworkPolicy  # noqa: E402
from ids.detectors.s2_threshold import Threshold  # noqa: E402
from ids.detectors.s3_rate import RateOfChange  # noqa: E402
from ids.detectors.s4_availability import Availability  # noqa: E402
from ids.detectors.s5_sequence import SequenceReplay  # noqa: E402
from ids.detectors.s6_physics import PhysicsValidation  # noqa: E402
from ids.frame import FeatureFrame  # noqa: E402

# The report's labelled dataset ends on 19 September 2026 (local time). The 6 October live session was recorded
# without attack_runs labels, so its frames must not be counted as clean normal data.
DATA_END_TS = pd.Timestamp("2026-09-20 00:00:00").timestamp()

FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3})


def load_clean() -> pd.DataFrame:
    frames, bad = [], 0
    for f in sorted(glob.glob(str(ROOT / "data/normal/**/*.parquet"), recursive=True)):
        try:
            frames.append(pd.read_parquet(f))
        except Exception:
            bad += 1
    df = pd.concat(frames, ignore_index=True).sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    df = df[df.ts < DATA_END_TS].reset_index(drop=True)
    con = sqlite3.connect(ROOT / "data/ids.db")
    runs = pd.read_sql("select start_ts,end_ts from attack_runs where end_ts is not null", con)
    m = np.zeros(len(df), bool)
    for _, r in runs.iterrows():
        m |= ((df.ts >= r.start_ts - 2) & (df.ts <= r.end_ts + 15)).to_numpy()
    print(f"unreadable parquet files: {bad}; rows: {len(df)}; inside attack windows: {m.sum()}; clean: {(~m).sum()}")
    return df[~m].reset_index(drop=True)


def figures(c: pd.DataFrame) -> None:
    edge_ts = c.loc[c.coil0_edge.notna(), "ts"].to_numpy()
    on_tr, off_tr = [], []
    for _, e in c[c.coil0_edge.notna()][["ts", "coil0_edge"]].iterrows():
        t0 = e.ts
        nxt = edge_ts[edge_ts > t0 + 0.05]
        w = c[(c.ts >= t0 - 3) & (c.ts <= min(t0 + 30, nxt[0] - 0.05 if len(nxt) else t0 + 30))].copy()
        w["rel"] = w.ts - t0
        pre, post = w[w.rel < 0], w[w.rel >= 0]
        if len(pre) < 20 or len(post) < 60 or w.rpm.notna().mean() < 0.95:
            continue
        if e.coil0_edge == "off_to_on":
            if pre.rpm.max() < 100 and pre.current_a.max() < 0.3 and post.rpm.max() > 10000:
                on_tr.append(w)
        elif pre.rpm.median() > 10000 and pre.current_a.median() > 0.5:
            off_tr.append(w)
    fig, ax = plt.subplots(2, 2, figsize=(9, 5.6), sharex="col")
    for w in on_tr:
        ax[0, 0].plot(w.rel, w.rpm, lw=1)
        ax[1, 0].plot(w.rel, w.current_a, lw=1)
    for w in off_tr:
        ax[0, 1].plot(w.rel, w.rpm, lw=1)
        ax[1, 1].plot(w.rel, w.current_a, lw=1)
    for a in ax.flat:
        a.axvline(0, color="k", ls="--", lw=0.8)
    ax[0, 0].set_title(f"Start (off-on), n={len(on_tr)}")
    ax[0, 1].set_title(f"Stop (on-off), n={len(off_tr)}")
    ax[0, 0].set_ylabel("RPM (as reported)")
    ax[1, 0].set_ylabel("Current (A)")
    for a in ax[1]:
        a.set_xlabel("Time since recorded coil edge (s)")
    for a in ax[0]:
        a.axhline(1000, color="r", lw=0.7, ls=":")
    for a in ax[1]:
        a.axhline(0.3, color="r", lw=0.7, ls=":")
    fig.suptitle("Recorded motor transients, 10 Hz direct sensors (traces end at the next coil edge)\n"
                 "dotted red = Stage 6 'on' thresholds (1000 RPM, 0.3 A)", fontsize=9.5)
    fig.tight_layout()
    fig.savefig(FIG / "fig4_1_transients.png", dpi=160)
    plt.close(fig)

    hb = c.heartbeat_rate.dropna()
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    ax[0].hist(hb.clip(0, 120), bins=120, color="#2f5fdb")
    ax[0].set_yscale("log")
    for x in (20, 90):
        ax[0].axvline(x, color="r", ls="--", lw=1)
    ax[0].axvline(50, color="k", ls=":", lw=1)
    ax[0].set_xlabel("Heartbeat rate seen by the poller (counts/s)")
    ax[0].set_ylabel("Frames (log)")
    ax[0].set_title("Heartbeat rate; nominal 50/s (dotted), band 20-90 (red)")
    ax[1].hist(c.pkt_rate.clip(0, 100), bins=100, color="#17874d", alpha=0.8, label="pkt_rate")
    ax[1].hist(c.poll_rate.clip(0, 100), bins=100, color="#8a5cf6", alpha=0.8, label="poll_rate")
    ax[1].set_yscale("log")
    ax[1].axvline(55, color="r", ls="--", lw=1)
    ax[1].legend()
    ax[1].set_xlabel("Packets per second (1 s window)")
    ax[1].set_title("Network rates; poll_rate_max = 55 (red)")
    fig.tight_layout()
    fig.savefig(FIG / "fig4_2_rates.png", dpi=160)
    plt.close(fig)

    sens = c[c.rpm.notna() & c.coil0_cmd.notna()]
    idle = sens[sens.coil0_cmd == False]  # noqa: E712
    run = sens[(sens.coil0_cmd == True) & (sens.time_since_edge > 8)]  # noqa: E712
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.2))
    for a, col, lab, xl, lo, hi in ((ax[0], "current_a", "Current", "A", 0, 2.5),
                                   (ax[1], "voltage_v", "Voltage", "V", 0, 260),
                                   (ax[2], "temp_c", "Temperature", "C", 15, 45)):
        a.hist(idle[col].clip(lo, hi).dropna(), bins=80, alpha=0.75, color="#2f5fdb",
               label=f"idle (n={idle[col].notna().sum()})")
        a.hist(run[col].clip(lo, hi).dropna(), bins=80, alpha=0.75, color="#c22b2b",
               label=f"running (n={run[col].notna().sum()})")
        a.set_yscale("log")
        a.set_xlabel(f"{lab} ({xl})")
        a.legend(fontsize=7)
    fig.suptitle("Measured operating envelope (recorded data; values clipped at plot edges)", fontsize=9.5)
    fig.tight_layout()
    fig.savefig(FIG / "fig4_3_envelope.png", dpi=160)
    plt.close(fig)


def replay(c: pd.DataFrame) -> pd.DataFrame:
    fields = set(FeatureFrame.field_names())
    cols = [x for x in c.columns if x in fields]

    def mk(row):
        d = {}
        for k in cols:
            v = row[k]
            if isinstance(v, float) and math.isnan(v):
                v = None
            if k in ("coil0_cmd", "heartbeat_frozen") and v is not None:
                v = bool(v)
            if k == "coil0_edge" and v is not None and not isinstance(v, str):
                v = None
            d[k] = v
        for k in ("coil0_cmd_age", "time_since_edge", "rpm_age", "temp_age", "pzem_age", "plc_mirror_age"):
            if d.get(k) is None:
                d[k] = float("inf")
        for k in ("pkt_rate", "poll_rate", "write_rate", "tcp_syn_rate"):
            if d.get(k) is None:
                d[k] = 0.0
        for k in ("unknown_src_pkts", "bad_fc_pkts", "bad_addr_pkts", "malformed_pkts", "duplicate_pkts", "tcp_conns"):
            if d.get(k) is None:
                d[k] = 0
        return FeatureFrame(**d)

    dets = [NetworkPolicy(CONFIG), Threshold(CONFIG), RateOfChange(CONFIG), Availability(CONFIG),
            SequenceReplay(CONFIG), PhysicsValidation(CONFIG)]
    out = {"ts": c.ts.to_numpy()}
    res = {d.stage: ([], []) for d in dets}
    for r in c.to_dict("records"):
        f = mk(r)
        for d in dets:
            v = d.check(f)
            res[d.stage][0].append(v.state)
            res[d.stage][1].append(v.alert_type)
    for s, (st, ty) in res.items():
        out[s + "_state"], out[s + "_type"] = st, ty
    return pd.DataFrame(out)


def summarise(o: pd.DataFrame) -> None:
    hours = len(o) / 10 / 3600
    print(f"\nreplayed {len(o)} frames = {hours:.2f} h at 10 Hz\n")
    for s in ("s1", "s2", "s3", "s4", "s5", "s6"):
        st = o[s + "_state"]
        idx = np.where(st == "alert")[0]
        eps = 0
        if len(idx):
            eps = 1 + int((np.diff(o.ts.to_numpy()[idx]) > 3.0).sum())
        print(f"{s}: skipped={(st == 'skip').sum():6d} alert_frames={len(idx):5d} episodes(gap>3s)={eps:3d}  "
              f"types={o.loc[st == 'alert', s + '_type'].value_counts().to_dict()}")


if __name__ == "__main__":
    clean = load_clean()
    figures(clean)
    summarise(replay(clean))
