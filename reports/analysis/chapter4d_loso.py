"""Leave-one-session-out evaluation of Stage 7 for report Table 4.17 (experiment E6) and the Stage 7 false-alert audit.

    python reports/analysis/chapter4d_loso.py

A "session" is one recording day (15-19 September and 8 October 2026). For each day that contains labelled attacks, the classifier
is trained on every OTHER day and tested on that day (same deployed hyper-parameters as ids/ml/train.py: ExtraTrees,
200 trees, min_samples_leaf=100, balanced). Classes absent from the held-out day, or absent from the training days, are
reported but excluded from that fold's macro-F1. Never writes data/models/stage7_rf.joblib.
Also prints the Stage 7 alert episodes on clean (non-attack) frames, from the verdicts logged live.
"""
from __future__ import annotations

import os
import pathlib
import sqlite3
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import classification_report

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from ids.ml import dataset as ds  # noqa: E402
from ids.ml.train import _EXCLUDED_LABELS  # noqa: E402

DATA_END_TS = pd.Timestamp("2026-09-20 00:00:00").timestamp()


def load() -> pd.DataFrame:
    df = ds.build_dataset()   # all labelled frames: 15-19 Sep and the labelled 8 Oct session
    df = df[~df["label"].isin(_EXCLUDED_LABELS)].copy()
    df["day"] = pd.to_datetime(df["ts"], unit="s").dt.strftime("%m-%d")  # UTC day; sessions do not straddle midnight
    return df


def fit(train: pd.DataFrame, feats: list[str]) -> ExtraTreesClassifier:
    clf = ExtraTreesClassifier(n_estimators=200, class_weight="balanced", min_samples_leaf=100, random_state=42, n_jobs=-1)
    clf.fit(train[feats].fillna(0.0), train["label"])
    return clf


def loso(df: pd.DataFrame) -> None:
    feats = [c for c in ds.feature_columns(df) if c != "day"]
    print("rows per day and label:")
    print(pd.crosstab(df["label"], df["day"]).to_string(), "\n")
    for day in sorted(df["day"].unique()):
        test = df[df["day"] == day]
        train = df[df["day"] != day]
        attack_in_test = sorted(set(test["label"]) - {"normal"})
        clf = fit(train, feats)
        if not attack_in_test:
            pred = clf.predict(test[feats].fillna(0.0))
            fa = int((pred != "normal").sum())
            print(f"--- hold out {day}: normal only, {len(test)} rows: false alerts {fa} = {100 * fa / len(test):.3f} %")
            continue
        pred = clf.predict(test[feats].fillna(0.0))
        learnable = sorted((set(test["label"]) & set(train["label"])))
        unseen = sorted(set(test["label"]) - set(train["label"]))
        rep = classification_report(test["label"], pred, labels=learnable, zero_division=0, output_dict=True)
        macro = np.mean([rep[c]["f1-score"] for c in learnable])
        normal_mask = test["label"] == "normal"
        fa = int((pred[normal_mask.to_numpy()] != "normal").sum())
        print(f"--- hold out {day}: train {len(train)} rows, test {len(test)} rows")
        print(f"    classes scored: {learnable}   attack classes with NO training examples in other days: {unseen}")
        print(f"    macro-F1 over scored classes = {macro:.3f}")
        print(f"    normal false alerts: {fa} of {int(normal_mask.sum())} = {100 * fa / max(1, normal_mask.sum()):.3f} %")
        for c in learnable:
            r = rep[c]
            print(f"      {c:15s} P={r['precision']:.2f} R={r['recall']:.2f} F1={r['f1-score']:.2f} n={int(r['support'])}")


def s7_clean_episodes() -> None:
    con = sqlite3.connect(ROOT / "data/ids.db")
    runs = pd.read_sql("select start_ts,end_ts from attack_runs where end_ts is not null", con)
    v = pd.read_sql("select ts, ok, alert_type from stage_verdicts where stage='s7' and ts < ?", con, params=(DATA_END_TS,))
    con.close()
    m = np.zeros(len(v), bool)
    for _, r in runs.iterrows():
        m |= ((v.ts >= r.start_ts - 2) & (v.ts <= r.end_ts + 15)).to_numpy()
    c = v[~m]
    ev = c[(c.ok == 0) & c.alert_type.notna()]
    hours = len(c) / 10 / 3600
    ts = ev.ts.to_numpy()
    eps = 0 if not len(ts) else 1 + int((np.diff(ts) > 3.0).sum())
    print(f"\nStage 7 live verdicts on clean frames: {len(c)} verdict rows ({hours:.2f} h), "
          f"{len(ev)} alert frames, {eps} episodes (gap>3s) = {eps / hours:.2f}/h; types {ev.alert_type.value_counts().to_dict()}")


def holdout_false_alert_rate(df: pd.DataFrame) -> None:
    """Chronological per-class 70/30 split (as deployed): false-alert EPISODES per hour on the held-out normal frames."""
    from ids.ml.train import chronological_split

    feats = [c for c in ds.feature_columns(df) if c != "day"]
    train, test = chronological_split(df)
    clf = fit(train, feats)
    n = test[test["label"] == "normal"].copy()
    n["pred"] = clf.predict(n[feats].fillna(0.0))
    n = n.sort_values("ts")
    # hours of held-out normal data: count contiguous time (gaps > 5 s between kept frames are not counted)
    dt = np.diff(n["ts"].to_numpy())
    hours = float(dt[dt < 5.0].sum()) / 3600
    bad = n[n["pred"] != "normal"]
    ts = bad["ts"].to_numpy()
    eps = 0 if not len(ts) else 1 + int((np.diff(ts) > 3.0).sum())
    print(f"\nHold-out normal frames: {len(n)} ({hours:.2f} h contiguous); false-alert frames {len(bad)} "
          f"({100 * len(bad) / len(n):.3f} %); episodes (gap>3s) {eps} = {eps / hours:.2f}/h; predicted as {bad['pred'].value_counts().to_dict()}")


if __name__ == "__main__":
    _df = load()
    holdout_false_alert_rate(_df)
    loso(_df)
    s7_clean_episodes()
