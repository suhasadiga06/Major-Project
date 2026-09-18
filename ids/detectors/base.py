"""Detector base class + Verdict.

A detector sees every FeatureFrame in order. Windowed stages (4, 5) keep their
own ring buffers. A stage that cannot evaluate (missing signal) returns
``Verdict.skip()`` -- that is not an alert and not an "ok".
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any

from ..frame import FeatureFrame


@dataclass
class Verdict:
    stage: str
    state: str = "ok"                       # "ok" | "alert" | "skip"
    alert_type: str | None = None
    confidence: float = 0.0                 # 0..1
    evidence: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def ok(cls, stage: str) -> "Verdict":
        return cls(stage=stage, state="ok")

    @classmethod
    def skip(cls, stage: str, why: str = "") -> "Verdict":
        return cls(stage=stage, state="skip", evidence={"why": why} if why else {})

    @classmethod
    def alert(cls, stage: str, alert_type: str, confidence: float,
              **evidence: Any) -> "Verdict":
        return cls(stage=stage, state="alert", alert_type=alert_type,
                   confidence=confidence, evidence=evidence)

    @property
    def is_alert(self) -> bool:
        return self.state == "alert"


class Detector(abc.ABC):
    stage: str = "sX"
    name: str = "detector"

    # True only for Stage 7 (ids/detectors/s7_ml.py) -- it's trained on the
    # OTHER stages' own verdicts for the same tick ("a classifier over
    # engineered features from stages 1-6", per docs/detection-design.md),
    # so unlike every other detector it needs them as input. Pipeline.run()
    # checks this flag to decide whether to pass verdicts_by_stage.
    needs_prior_verdicts: bool = False

    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.th = cfg.get("thresholds", {})

    @abc.abstractmethod
    def check(self, frame: FeatureFrame) -> Verdict:
        ...
