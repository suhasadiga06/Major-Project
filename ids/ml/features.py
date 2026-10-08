"""Engineered Stage 7 features whose definition must be IDENTICAL offline
(ids/ml/dataset.py, training) and live (ids/detectors/s7_ml.py, inference).
Kept dependency-free so the live detector can import it without pulling in
the training stack.

plc_*_std -- sample standard deviation (ddof=1) of a PLC mirror register over
its last MIRROR_STD_WINDOW ticks (~2 s at 10 Hz), 0.0 until MIRROR_STD_MIN
readings exist, and restarted after a MIRROR_STD_GAP_S pause in the frame
stream (a new recording session, not a continuation). A flat injected value
held between bridge writes (fdia_inject) has near-zero spread; a slow drift
(stealthy_creep) has a clearly positive one. Added 2026-10-08 because the
model otherwise confused the two (fdia_inject recall 0.00).
"""
from __future__ import annotations

MIRROR_STD_WINDOW = 20
MIRROR_STD_MIN = 3
MIRROR_STD_GAP_S = 2.0

# feature name -> the FeatureFrame / dataset column it summarises
MIRROR_STD_FEATURES = {
    "plc_voltage_std": "plc_voltage_v",
    "plc_current_std": "plc_current_a",
    "plc_rpm_std": "plc_rpm",
    "plc_temp_std": "plc_temp_c",
}
