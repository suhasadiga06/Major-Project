"""Figures 4.4 (PLC-mirror lag at a coil edge) and 4.5 (Stage 7 confusion matrix + ablation) for report Chapter 4B.

    python reports/analysis/chapter4b_figures.py

Read-only with respect to data/ and the deployed model (trains a fresh model in memory, never saves it).
"""
from __future__ import annotations

import glob
import os
import pathlib
import sqlite3
import sys
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import confusion_matrix, f1_score

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
from ids.ml import dataset as ds  # noqa: E402
from ids.ml.train import _EXCLUDED_LABELS, chronological_split  # noqa: E402

FIG = ROOT / "reports" / "figures"
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3})


def mirror_lag_figure() -> None:
    frames = []
    for f in sorted(glob.glob("data/normal/**/*.parquet", recursive=True)):
        try:
            frames.append(pd.read_parquet(f))
        except Exception:
            pass
    c = pd.concat(frames, ignore_index=True).sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    con = sqlite3.connect("data/ids.db")
    runs = pd.read_sql("select start_ts,end_ts from attack_runs where end_ts is not null", con)
    m = np.zeros(len(c), bool)
    for _, r in runs.iterrows():
        m |= ((c.ts >= r.start_ts - 2) & (c.ts <= r.end_ts + 15)).to_numpy()
    c = c[~m].reset_index(drop=True)
    edge_ts = c.loc[c.coil0_edge.notna(), "ts"].to_numpy()
    pick = []
    for _, e in c[c.coil0_edge.notna()][["ts", "coil0_edge"]].iterrows():
        t0 = e.ts
        nxt = edge_ts[edge_ts > t0 + 0.05]
        w = c[(c.ts >= t0 - 1) & (c.ts <= min(t0 + 3, nxt[0] - 0.05 if len(nxt) else t0 + 3))].copy()
        w["rel"] = w.ts - t0
        if len(w) < 35 or w.rpm.notna().mean() < 0.95 or w.plc_voltage_v.notna().mean() < 0.95:
            continue
        pre, post = w[w.rel < 0], w[w.rel >= 0]
        if e.coil0_edge == "off_to_on" and pre.rpm.max() < 100 and post.rpm.max() > 5000:
            pick.append(("start", w))
        elif e.coil0_edge == "on_to_off" and pre.rpm.median() > 10000:
            pick.append(("stop", w))
    starts = [w for k, w in pick if k == "start"][:1]
    stops = [w for k, w in pick if k == "stop"][:1]
    fig, ax = plt.subplots(2, 2, figsize=(9.2, 5.4), sharex="col")
    for j, (name, ws) in enumerate((("Start (off→on)", starts), ("Stop (on→off)", stops))):
        if not ws:
            continue
        w = ws[0]
        ax[0, j].plot(w.rel, w.voltage_v, label="direct sensor", color="#2f5fdb", lw=1.6)
        ax[0, j].plot(w.rel, w.plc_voltage_v, label="PLC-reported (mirror)", color="#8a5cf6", lw=1.4, ls="--")
        tol = np.maximum(10, 0.10 * w.voltage_v.abs())
        ax[0, j].fill_between(w.rel, w.voltage_v - tol, w.voltage_v + tol, color="#2f5fdb", alpha=0.12,
                              label="Stage 6e tolerance band")
        ax[1, j].plot(w.rel, w.current_a, color="#2f5fdb", lw=1.6)
        ax[1, j].plot(w.rel, w.plc_current_a, color="#8a5cf6", lw=1.4, ls="--")
        tolc = np.maximum(0.15, 0.15 * w.current_a.abs())
        ax[1, j].fill_between(w.rel, w.current_a - tolc, w.current_a + tolc, color="#2f5fdb", alpha=0.12)
        ax[0, j].set_title(name)
        ax[0, j].axvline(0, color="k", ls=":", lw=0.8)
        ax[1, j].axvline(0, color="k", ls=":", lw=0.8)
        ax[1, j].set_xlabel("Time since recorded coil edge (s)")
    ax[0, 0].set_ylabel("Voltage (V)")
    ax[1, 0].set_ylabel("Current (A)")
    ax[0, 0].legend(fontsize=7, loc="center right")
    fig.suptitle("The PLC-reported copy lags the direct sensors at a coil edge; while it lags, Stage 6e sees a mismatch",
                 fontsize=9.5)
    fig.tight_layout()
    fig.savefig(FIG / "fig4_4_mirror_lag.png", dpi=160)
    plt.close(fig)


def stage7_figure() -> None:
    df = ds.build_dataset()
    df = df.dropna(subset=ds.feature_columns(df), how="all")
    df = df[~df["label"].isin(_EXCLUDED_LABELS)]
    train, test = chronological_split(df)
    feats = ds.feature_columns(df)
    S = ("s1", "s2", "s3", "s4", "s5", "s6")

    def fit(keep):
        clf = ExtraTreesClassifier(n_estimators=200, class_weight="balanced", min_samples_leaf=8,
                                   random_state=42, n_jobs=-1)
        clf.fit(train[keep].fillna(0.0), train["label"])
        return clf.predict(test[keep].fillna(0.0))

    pred = fit(feats)
    labels = ["normal", "recon_scan", "replay", "fdia_inject", "stealthy_creep", "dos_read_flood", "dos_conn_flood"]
    cm = confusion_matrix(test["label"], pred, labels=labels)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    variants = {
        "all 36 features": feats,
        "no Stage-6 verdicts": [c for c in feats if not c.startswith("s6_")],
        "no PLC-reported (plc_*)": [c for c in feats if not c.startswith("plc_")],
        "no Stage-6, no plc_*": [c for c in feats if not (c.startswith("s6_") or c.startswith("plc_"))],
        "no network features": [c for c in feats if c not in (
            "pkt_rate", "poll_rate", "write_rate", "tcp_conns", "tcp_syn_rate", "unknown_src_pkts", "bad_fc_pkts",
            "bad_addr_pkts", "malformed_pkts", "duplicate_pkts", "coil_toggle_rate")],
        "verdict features only": [c for c in feats if c[:2] in S and c[2] == "_"],
    }
    scores = {}
    for name, keep in variants.items():
        p = pred if name == "all 36 features" else fit(keep)
        scores[name] = f1_score(test["label"], p, average="macro", zero_division=0)
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.2), gridspec_kw={"width_ratios": [1.15, 1]})
    im = ax[0].imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    ax[0].set_xticks(range(len(labels)))
    ax[0].set_yticks(range(len(labels)))
    ax[0].set_xticklabels([l.replace("_", "\n") for l in labels], fontsize=7)
    ax[0].set_yticklabels(labels, fontsize=7)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax[0].text(j, i, f"{cm[i, j]}", ha="center", va="center", fontsize=6.5,
                       color="white" if cmn[i, j] > 0.5 else "black")
    ax[0].set_xlabel("predicted")
    ax[0].set_ylabel("true")
    ax[0].set_title("Confusion matrix (counts; shade = row-normalised)")
    ax[0].grid(False)
    names = list(scores)
    ax[1].barh(names[::-1], [scores[n] for n in names[::-1]], color="#2f5fdb")
    for i, n in enumerate(names[::-1]):
        ax[1].text(scores[n] + 0.01, i, f"{scores[n]:.2f}", va="center", fontsize=8)
    ax[1].set_xlim(0, 1.05)
    ax[1].set_xlabel("macro-F1 on the held-out split")
    ax[1].set_title("Feature-group ablation")
    fig.tight_layout()
    fig.savefig(FIG / "fig4_5_stage7.png", dpi=160)
    plt.close(fig)
    print({k: round(v, 3) for k, v in scores.items()})


if __name__ == "__main__":
    mirror_lag_figure()
    stage7_figure()
