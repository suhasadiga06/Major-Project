"""Stage 7 evaluation and ablations for report Chapter 4 (part B).

    python reports/analysis/chapter4b_ml_analysis.py

Re-builds the labelled dataset with the project's own ids/ml/dataset.py, applies the project's own chronological
per-class split and the deployed hyper-parameters (ExtraTrees, 200 trees, min_samples_leaf=100, balanced; ids/ml/train.py as of 2026-10-08), and reports
metrics. It NEVER writes data/models/stage7_rf.joblib. Experiments:
  E0  as deployed                                  E1  skip verdicts NOT counted as alerts (fix)
  E2  ablations of feature groups                  E3  min_samples_leaf sweep
"""
from __future__ import annotations

import pathlib
import sqlite3
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import os

os.chdir(ROOT)

from ids.ml import dataset as ds  # noqa: E402
from ids.ml.train import _EXCLUDED_LABELS, chronological_split  # noqa: E402

STAGES = ("s1", "s2", "s3", "s4", "s5", "s6")
# Report dataset ends 19 Sep 2026; the 6 Oct session has no attack_runs labels (see chapter4_analysis.py).
DATA_END_TS = pd.Timestamp("2026-09-20 00:00:00").timestamp()   # end of the first labelled period (stages 1-6 analyses)
DATASET_END_TS = None   # Stage 7 uses every labelled frame: 15-19 Sep and the labelled 8 Oct session (ids/ml/dataset.py excludes 20 Sep - 8 Oct)


def build(fix_skip: bool) -> pd.DataFrame:
    if not fix_skip:
        return ds.build_dataset(until_ts=DATASET_END_TS)
    orig = ds._load_verdicts_wide

    def fixed(db_path):
        con = sqlite3.connect(db_path)
        long_df = pd.read_sql_query("SELECT ts, stage, ok, alert_type, confidence FROM stage_verdicts", con)
        con.close()
        long_df["alert"] = ((long_df["ok"] == 0) & long_df["alert_type"].notna()).astype(int)
        wide = long_df.pivot_table(index="ts", columns="stage", values=["alert", "confidence"], aggfunc="first")
        wide.columns = [f"{stage}_{metric}" for metric, stage in wide.columns]
        wide = wide.reset_index()
        for s in STAGES:
            for m in ("alert", "confidence"):
                if f"{s}_{m}" not in wide.columns:
                    wide[f"{s}_{m}"] = 0.0
        return wide

    ds._load_verdicts_wide = fixed
    try:
        return ds.build_dataset(until_ts=DATASET_END_TS)
    finally:
        ds._load_verdicts_wide = orig


def prep(df: pd.DataFrame):
    df = df.dropna(subset=ds.feature_columns(df), how="all")
    df = df[~df["label"].isin(_EXCLUDED_LABELS)]
    return chronological_split(df), ds.feature_columns(df)


def fit_eval(train, test, feats, leaf=100, verbose=False):
    clf = ExtraTreesClassifier(n_estimators=200, class_weight="balanced", min_samples_leaf=leaf,
                               random_state=42, n_jobs=-1)
    clf.fit(train[feats].fillna(0.0), train["label"])
    pred = clf.predict(test[feats].fillna(0.0))
    labels = sorted(set(test["label"]) | set(pred))
    rep = classification_report(test["label"], pred, labels=labels, zero_division=0, output_dict=True)
    if verbose:
        print(classification_report(test["label"], pred, labels=labels, zero_division=0))
        cm = confusion_matrix(test["label"], pred, labels=labels)
        print(pd.DataFrame(cm, index=labels, columns=[l[:10] for l in labels]).to_string())
        imp = sorted(zip(feats, clf.feature_importances_), key=lambda kv: -kv[1])[:12]
        print("top importances:", [(n, round(v, 3)) for n, v in imp])
    return rep, clf


def line(name, rep):
    r = {k: v for k, v in rep.items() if k not in ("accuracy", "macro avg", "weighted avg")}
    cells = "  ".join(f"{k[:9]}:{v['recall']:.2f}/{v['precision']:.2f}" for k, v in r.items())
    print(f"{name:34} acc={rep['accuracy']:.3f} macroF1={rep['macro avg']['f1-score']:.3f} | {cells}")


if __name__ == "__main__":
    for fix in (False,):   # the 2026-10-08 dataset builder replays the current detectors, so the old skip-verdict variant no longer exists
        print("\n=================== E%d: %s ===================" % (1 if fix else 0, "skip fixed" if fix else "as deployed"))
        df = build(fix)
        (train, test), feats = prep(df)
        print("rows train/test:", len(train), len(test), " features:", len(feats))
        cnt = pd.DataFrame({"train": train.label.value_counts(), "test": test.label.value_counts()}).fillna(0).astype(int)
        print(cnt.to_string())
        rep, _ = fit_eval(train, test, feats, verbose=True)
        if not fix:
            base_train, base_test, base_feats = train, test, feats
            print("\n--- E2 feature-group ablations (recall/precision per class) ---")
            line("all 36 features", rep)
            groups = {
                "drop stage-6 verdicts": [c for c in feats if c.startswith("s6_")],
                "drop all 12 verdict features": [c for c in feats if c[:2] in STAGES and c[2] == "_"],
                "drop PLC-reported (plc_*)": [c for c in feats if c.startswith("plc_")],
                "drop s6 + plc_*": [c for c in feats if c.startswith("s6_") or c.startswith("plc_")],
                "drop network features": ["pkt_rate", "poll_rate", "write_rate", "tcp_conns", "tcp_syn_rate", "unknown_src_pkts",
                                          "bad_fc_pkts", "bad_addr_pkts", "malformed_pkts", "duplicate_pkts", "coil_toggle_rate"],
                "verdict features only": [c for c in feats if not (c[:2] in STAGES and c[2] == "_")],
            }
            for name, drop in groups.items():
                keep = [c for c in feats if c not in drop]
                r2, _ = fit_eval(train, test, keep)
                line(name, r2)
            print("\n--- E3 min_samples_leaf sweep ---")
            for leaf in (1, 8, 25, 50, 100, 150, 200):
                r3, _ = fit_eval(train, test, feats, leaf=leaf)
                print(f"leaf={leaf:2d} acc={r3['accuracy']:.3f} macroF1={r3['macro avg']['f1-score']:.3f} normal recall={r3['normal']['recall']:.3f}")
