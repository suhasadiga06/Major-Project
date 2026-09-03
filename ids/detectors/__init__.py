"""Detection stages. Each is a pure function of one FeatureFrame (plus a little
internal state for windowed stages) returning a Verdict.

  s1_network.py       Stage 1  network / protocol policy
  s2_threshold.py     Stage 2  static physical bounds
  s3_rate.py          Stage 3  rate-of-change plausibility
  s4_availability.py  Stage 4  heartbeat + connection-flood
  s5_sequence.py      Stage 5  Modbus-traffic automaton / replay
  s6_physics.py       Stage 6  physics validation (6a state, 6b transient, 6c thermal, 6d FDIA)
  s7_ml.py            Stage 7  Random Forest over engineered features

Build order (see docs/detection-design.md): s1 + s4 first, then s2 + s3, then s6,
then s5, then s7.
"""
from .base import Detector, Verdict

__all__ = ["Detector", "Verdict"]
