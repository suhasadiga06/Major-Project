"""The 14 October FDIA campaign: what more varied injection data does to Stage 7.

    python reports/analysis/chapter4f_campaign_fdia.py

This is an EVALUATION-ONLY finding, not the deployed model. The deployed Stage 7
(data/models/stage7_rf.joblib) is trained on 15-19 Sep + the 8 Oct Kali session
and is blind to FDIA on an unseen day (fdia_inject recall 0). On 14 Oct a varied
Kali FDIA campaign was recorded (74 fdia / 24 creep / 12 replay runs, all five
mirror registers at three magnitudes). Two things were needed to use it without
making the model trigger-happy:

  1. The FDIA evidence gate (ids/ml/dataset.py's fdia_evidence_gate): a frame
     keeps its fdia_inject label only if the injected register actually deviates
     from ground truth beyond Stage 6 tolerance. A small-magnitude injection
     that lands within tolerance is indistinguishable from normal at that tick;
     labelling it attack is label noise. Naive (ungated) training took the
     normal false-alarm rate from 0.4% to ~13%.
  2. A re-swept min_samples_leaf (200, not the deployed 100): the larger, more
     varied dataset needs more regularisation (train.py says to re-sweep on any
     dataset change).

Result (chronological per-class hold-out): FDIA detection goes from 0.00 to
~0.73 recall and macro-F1 from 0.687 to ~0.74, at the cost of the normal
false-alarm rate rising to ~3.8%. That recall/false-alarm trade is why the
deployed model is left as-is and this is reported as a finding: Stage 7 CAN be
made to catch FDIA with more data, but not without more false alarms, and the
deterministic Stage 6 + the gateway remain the real FDIA defence.

Never writes data/models/stage7_rf.joblib.
"""
from __future__ import annotations

import os
import pathlib
import sys
import warnings

import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import classification_report, f1_score

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from ids.ml import dataset as ds  # noqa: E402
from ids.ml import train as T  # noqa: E402

# Include 14 Oct; still exclude the unlabelled 2026-09-20..10-08 gap and the
# 13 Oct IEC-104 day. (The module default excludes 13 AND 14 Oct.)
EXCLUDE = [
    (pd.Timestamp("2026-09-20 00:00:00").timestamp(), pd.Timestamp("2026-10-08 00:00:00").timestamp()),
    (pd.Timestamp("2026-10-13 00:00:00", tz="Asia/Kolkata").timestamp(),
     pd.Timestamp("2026-10-14 00:00:00", tz="Asia/Kolkata").timestamp()),
]
LEAF = 200  # re-swept for this dataset; the deployed model uses 100


def run(gate: bool, leaf: int) -> None:
    df = ds.build_dataset(exclude_windows=EXCLUDE, fdia_evidence_gate=gate)
    df = df[~df["label"].isin(T._EXCLUDED_LABELS)]
    tr, te = T.chronological_split(df)
    feats = T.feature_columns(df)
    clf = ExtraTreesClassifier(n_estimators=200, class_weight="balanced",
                               min_samples_leaf=leaf, random_state=42, n_jobs=-1)
    clf.fit(tr[feats].fillna(0.0), tr["label"])
    pred = clf.predict(te[feats].fillna(0.0))
    y = te["label"].to_numpy()
    n_norm = (y == "normal").sum()
    fa = ((y == "normal") & (pred != "normal")).sum()
    fdia_rec = ((y == "fdia_inject") & (pred == "fdia_inject")).sum() / max((y == "fdia_inject").sum(), 1)
    atk_rec = ((y != "normal") & (pred != "normal")).sum() / max((y != "normal").sum(), 1)
    tag = f"gate={'on' if gate else 'off'} leaf={leaf}"
    print(f"\n=== {tag} ===")
    print(f"macro-F1           : {f1_score(y, pred, average='macro', zero_division=0):.3f}")
    print(f"fdia_inject recall : {fdia_rec:.2f}")
    print(f"attack ticks caught: {atk_rec:.1%}")
    print(f"normal false-alarm : {fa}/{n_norm} = {fa / max(n_norm, 1):.2%}")
    print(classification_report(y, pred, zero_division=0))


def main() -> None:
    print("14 Oct FDIA campaign -- evaluation only; deployed model untouched.")
    print("Reference: deployed model (no 14 Oct) hold-out macro-F1 0.687, fdia recall 0.00, false-alarm 0.40%.")
    run(gate=False, leaf=100)   # naive: the trigger-happy failure
    run(gate=True, leaf=LEAF)   # the finding
    print("\nDeployed data/models/stage7_rf.joblib is NOT modified by this script.")


if __name__ == "__main__":
    main()
