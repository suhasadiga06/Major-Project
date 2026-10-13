"""Stage 7 -- ML (ExtraTrees; a Random Forest until 2026-10-08), per docs/detection-design.md: "supervised
classifier over engineered features from stages 1-6." That's the reason
this detector's check() signature isn't like the other six -- it needs
THIS SAME TICK's s1-s6 verdicts as part of its own input, since that's
exactly what it was trained on (ids/ml/dataset.py joins stage_verdicts onto
each frame by its exact timestamp). ids/pipeline.py special-cases this
detector to pass those verdicts in; see its _assemble()/run() comments.

Loads the model ids/ml/train.py saved to data/models/stage7_rf.joblib. If
that file doesn't exist yet (nobody has run `python -m ids.ml.train`), this
detector logs once and returns Verdict.skip() forever rather than crashing
the pipeline -- Stage 7 is additive, the other six stages must keep working
without it.

STATUS: wired into the live pipeline since 2026-09-17. Started in shadow
mode (ids/pipeline.py's Fusion excluded 's7' from incident-triggering, see
fusion.py's `shadow_stages`) because the first trained model's
false-positive rate on normal traffic got WORSE as more attack variety was
added to training (26% -> 42%) -- severe class imbalance (a few hundred
rows per attack class against ~14k normal) plus class_weight="balanced"
made it trigger-happy.

Taken OFF shadow mode 2026-09-18 (ids/run.py now passes shadow_stages=
frozenset()), after two dataset bugs were found and fixed (a burst-attack
labeling bug in ids/ml/dataset.py's _BURST_EVIDENCE, and a
fillna(0.0)-fabricating-FDIA-mismatches bug) and the model retrained:
accuracy 0.94, normal precision 0.97 / recall 0.95, macro F1 0.87 (that
model is superseded: the deployed one is ExtraTrees, 200 trees, balanced,
min_samples_leaf=100, 40 features, hold-out macro-F1 0.687 and
leave-one-day-out 0.31/0.56/0.33 -- reports/final/ch4.md). Real
residual risk accepted deliberately, not overlooked: this is still a
same-testbed, few-session dataset (nowhere near the design doc's "6-12h of
varied normal operation"), and two attack types (unauthorized_write,
dos_write_flood) are excluded from training entirely -- see
ids/ml/train.py's _EXCLUDED_LABELS docstring -- so Stage 7 has never seen
an example of either and its behaviour on them is unvalidated.
"""
from __future__ import annotations

import logging
import pathlib
import statistics
from collections import deque

from ..frame import FeatureFrame
from ..ml.features import (MIRROR_STD_FEATURES, MIRROR_STD_GAP_S, MIRROR_STD_MIN,
                           MIRROR_STD_WINDOW)
from .base import Detector, Verdict

log = logging.getLogger("detector.s7_ml")

_MODEL_PATH = pathlib.Path("data/models/stage7_rf.joblib")
_STAGES = ("s1", "s2", "s3", "s4", "s5", "s6")
# ids/ml/dataset.py's _coil_toggle_rate is computed OFFLINE from the whole
# recorded frame history and was part of the trained model's feature set --
# nothing in the live pipeline ever computed it, so every live tick hit the
# "missing raw feature" skip added for the zero-fill fix below, meaning
# Stage 7 skipped literally every tick since that fix landed (confirmed
# 2026-10-08: 6614/6614 ticks skipped over a 13-minute attack session).
# Reproduced live here with the same trailing-1s-window edge count, kept in
# the detector's own state since it is the only place with a per-tick hook.
_TOGGLE_WINDOW_S = 1.0


class MLClassifier(Detector):
    stage = "s7"
    name = "ml_classifier"
    needs_prior_verdicts = True

    def __init__(self, cfg: dict) -> None:
        super().__init__(cfg)
        self._model = None
        self._features: list[str] = []
        self._warned_missing = False
        self._edge_ts: deque[float] = deque()  # trailing window for coil_toggle_rate
        # trailing windows for the plc_*_std features (definition: ids/ml/features.py)
        self._mirror_hist = {name: deque(maxlen=MIRROR_STD_WINDOW) for name in MIRROR_STD_FEATURES}
        self._last_ts: float | None = None
        if _MODEL_PATH.exists():
            import joblib

            saved = joblib.load(_MODEL_PATH)
            self._model = saved["model"]
            self._features = saved["features"]
            # Trained with n_jobs=-1 for a fast full-dataset fit; inferring
            # one row per tick gets nothing from that and only pays for the
            # joblib parallel-backend warning every single call.
            self._model.n_jobs = 1
            log.info("loaded %s (%d features, classes=%s)",
                      _MODEL_PATH, len(self._features), list(self._model.classes_))

    def _coil_toggle_rate(self, frame: FeatureFrame) -> float:
        """Edges/sec in the trailing _TOGGLE_WINDOW_S, mirroring
        ids/ml/dataset.py's offline version but kept as running state here
        since this is the only live call site with a per-tick hook. Updates
        the window on every tick (not just on an edge) so it decays once
        toggling stops, the same as the offline rolling-window computation."""
        if frame.coil0_edge is not None:
            self._edge_ts.append(frame.ts)
        cutoff = frame.ts - _TOGGLE_WINDOW_S
        while self._edge_ts and self._edge_ts[0] < cutoff:
            self._edge_ts.popleft()
        return len(self._edge_ts) / _TOGGLE_WINDOW_S

    def _mirror_std(self, frame: FeatureFrame) -> dict[str, float]:
        """Live twin of the offline rolling std in ids/ml/dataset.py: sample
        std (ddof=1) of the last MIRROR_STD_WINDOW readings of each PLC mirror
        register, 0.0 until MIRROR_STD_MIN exist, history restarted after a
        MIRROR_STD_GAP_S pause. Updated every tick, scored or not."""
        if self._last_ts is not None and frame.ts - self._last_ts > MIRROR_STD_GAP_S:
            for h in self._mirror_hist.values():
                h.clear()
        self._last_ts = frame.ts
        out = {}
        for name, col in MIRROR_STD_FEATURES.items():
            value = getattr(frame, col, None)
            hist = self._mirror_hist[name]
            if value is not None:
                hist.append(float(value))
            out[name] = statistics.stdev(hist) if len(hist) >= MIRROR_STD_MIN else 0.0
        return out

    def _feature_row(self, frame: FeatureFrame, verdicts_by_stage: dict[str, Verdict],
                      toggle_rate: float, mirror_std: dict[str, float]) -> dict[str, float]:
        row = {}
        for name in self._features:
            if name.startswith(_STAGES) and (name.endswith("_alert") or name.endswith("_confidence")):
                stage, _, metric = name.partition("_")
                v = verdicts_by_stage.get(stage)
                if v is None:
                    row[name] = 0.0
                elif metric == "alert":
                    row[name] = 1.0 if v.is_alert else 0.0
                else:
                    row[name] = v.confidence if v.is_alert else 0.0
            elif name == "coil_toggle_rate":
                row[name] = toggle_rate
            elif name in MIRROR_STD_FEATURES:
                row[name] = mirror_std[name]
            else:
                # Caller guarantees every raw feature is present (see check());
                # never substitute a fabricated 0 for a missing reading -- that
                # is exactly what made the training data look like FDIA.
                row[name] = float(getattr(frame, name))
        return row

    def _missing_raw(self, frame: FeatureFrame) -> list[str]:
        return [name for name in self._features
                if not (name.startswith(_STAGES) and (name.endswith("_alert") or name.endswith("_confidence")))
                and name != "coil_toggle_rate"  # computed live, never "missing" -- see _coil_toggle_rate
                and name not in MIRROR_STD_FEATURES  # computed live from plc_* history -- see _mirror_std
                and getattr(frame, name, None) is None]

    def check(self, frame: FeatureFrame, verdicts_by_stage: dict[str, Verdict] | None = None) -> Verdict:
        if self._model is None:
            if not self._warned_missing:
                log.warning("%s not found -- run `python -m ids.ml.train` first; Stage 7 skipped until then", _MODEL_PATH)
                self._warned_missing = True
            return Verdict.skip(self.stage, "no trained model yet")

        # Always update the toggle-rate window, even on a tick that ends up
        # skipped below -- it tracks wall-clock time, not scored ticks.
        toggle_rate = self._coil_toggle_rate(frame)
        mirror_std = self._mirror_std(frame)

        missing = self._missing_raw(frame)
        if missing:
            # Same rule as ids/ml/dataset.py: a tick with a missing sensor or
            # PLC reading is not scored at all, rather than scored on fake zeros.
            return Verdict.skip(self.stage, f"missing readings: {', '.join(missing[:3])}")

        import pandas as pd

        # A DataFrame with the training-time column names, not a bare list --
        # RandomForestClassifier was fit on named columns and otherwise warns
        # (loudly, every single tick) that it can't verify column identity.
        x = pd.DataFrame([self._feature_row(frame, verdicts_by_stage or {}, toggle_rate, mirror_std)], columns=self._features)
        predicted = self._model.predict(x)[0]
        if predicted == "normal":
            return Verdict.ok(self.stage)

        proba = self._model.predict_proba(x)[0]
        class_idx = list(self._model.classes_).index(predicted)
        return Verdict.alert(self.stage, alert_type=str(predicted), confidence=float(proba[class_idx]))
