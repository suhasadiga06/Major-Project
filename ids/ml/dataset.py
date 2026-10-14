"""Builds the labeled training table for Stage 7 from recorded data.

Two joins, both against data/ids.db (never trust FeatureFrame's own
`label`/`attack_run_id` columns for this -- see the note below):

1. **Attack labels**, from the `attack_runs` table: attack/lib.py's
   `labelled_run()` writes start_ts/end_ts there from the ATTACK SCRIPT's
   own process, completely separate from the IDS pipeline process that's
   actually recording frames. Nothing syncs the pipeline's in-memory
   `FrameStore._active_run` across that process boundary -- confirmed by
   reading the code, not assumed -- so every frame's stored `label` column
   reads "normal" even during a real, deliberately-run attack. The only
   correct way to label a frame is to check which `attack_runs` window its
   timestamp falls inside, which is exactly what this module does. This
   works regardless of whether the attack script ran on the same machine or
   a separate one (the real Kali-laptop-vs-IDS-laptop split) -- it's a
   time-based join, not a process-based one.
2. **Stage 1-6 verdicts**, from the `stage_verdicts` table: per
   docs/detection-design.md's own description, Stage 7 is "a classifier
   over engineered features from stages 1-6," not raw telemetry alone. Each
   detector's per-tick ok/alert_type/confidence is logged there with the
   exact same `frame.ts` used to store the frame itself (see
   ids/pipeline.py's `fusion.process(frame.ts, verdicts)`), so this is an
   exact-timestamp join, pivoted from long (one row per stage per tick) to
   wide (one column per stage per tick).
"""
from __future__ import annotations

import glob
import json
import pathlib
import sqlite3
import warnings

import numpy as np
import pandas as pd

from .features import (MIRROR_STD_FEATURES, MIRROR_STD_GAP_S, MIRROR_STD_MIN,
                       MIRROR_STD_WINDOW)

_STAGES = ("s1", "s2", "s3", "s4", "s5", "s6")

# Raw signals to carry through as features alongside the stage verdicts --
# the same underlying data the rule-based stages look at, given directly to
# the model too so it can find patterns the per-stage thresholds miss.
_RAW_FEATURES = [
    "current_a", "voltage_v", "rpm", "rpm_rate", "temp_c", "temp_rate",
    "heartbeat_rate", "heartbeat_frozen",
    "pkt_rate", "poll_rate", "write_rate", "tcp_conns", "tcp_syn_rate",
    "unknown_src_pkts", "bad_fc_pkts", "bad_addr_pkts", "malformed_pkts", "duplicate_pkts",
    "plc_voltage_v", "plc_current_a", "plc_rpm", "plc_temp_c", "plc_power_w",
    "coil_toggle_rate",
]


def _load_frames(data_dir: pathlib.Path) -> pd.DataFrame:
    files = sorted(glob.glob(str(data_dir / "**" / "*.parquet"), recursive=True))
    frames = []
    skipped = []
    for f in files:
        try:
            frames.append(pd.read_parquet(f))
        except Exception:  # noqa: BLE001 -- a corrupt file (e.g. a footerless one from a hard kill) shouldn't kill the whole build
            skipped.append(f)
    if skipped:
        print(f"[dataset] skipped {len(skipped)} unreadable parquet file(s): {skipped}")
    if not frames:
        raise FileNotFoundError(f"no readable parquet files under {data_dir}")
    df = pd.concat(frames, ignore_index=True).sort_values("ts").reset_index(drop=True)
    return df.drop_duplicates(subset="ts", keep="first")


def _load_attack_runs(db_path: pathlib.Path) -> pd.DataFrame:
    con = sqlite3.connect(db_path)
    try:
        return pd.read_sql_query(
            "SELECT attack_type, params, start_ts, end_ts FROM attack_runs WHERE end_ts IS NOT NULL", con
        )
    finally:
        con.close()


def _load_verdicts_wide(db_path: pathlib.Path) -> pd.DataFrame:
    con = sqlite3.connect(db_path)
    try:
        long_df = pd.read_sql_query("SELECT ts, stage, ok, alert_type, confidence FROM stage_verdicts", con)
    finally:
        con.close()
    if long_df.empty:
        return pd.DataFrame(columns=["ts"])

    # one row per (ts, stage) already (fusion logs each stage once per tick) --
    # pivot stage into columns: s{N}_alert (0/1) and s{N}_confidence.
    long_df["alert"] = (~long_df["ok"].astype(bool)).astype(int)
    wide = long_df.pivot_table(index="ts", columns="stage", values=["alert", "confidence"], aggfunc="first")
    wide.columns = [f"{stage}_{metric}" for metric, stage in wide.columns]
    wide = wide.reset_index()
    for stage in _STAGES:
        for metric in ("alert", "confidence"):
            col = f"{stage}_{metric}"
            if col not in wide.columns:
                wide[col] = 0.0
    return wide


# Attack types whose real signal is a discrete packet burst, not a
# persistent state -- for these, whole-`attack_runs`-window labeling is
# WRONG whenever the run has gaps between packets (e.g. attack/replay.py run
# with a long --interval): the quiet ticks in between look, and ARE,
# genuinely indistinguishable from normal traffic, so labeling them as the
# attack anyway is pure noise. Confirmed the hard way (2026-09-17): adding
# more `replay` runs with longer intervals collapsed normal recall to a
# FIXED ~0.42 regardless of min_samples_leaf (1 through 50) -- a
# hyperparameter can't fix a labeling problem. fdia_inject/stealthy_creep
# are deliberately NOT here: the corrupted register value persists for the
# whole window even between bridge-write cycles, so whole-window labeling is
# correct for those. dos_read_flood/dos_conn_flood weren't affected this
# round (all runs were short/tight), so left as whole-window for now --
# revisit the same way if a future long-gap variant causes the same issue.
_BURST_EVIDENCE = {
    "replay": lambda f: f.get("duplicate_pkts", 0) > 0,
    "recon_scan": lambda f: (f.get("bad_addr_pkts", 0) > 0) | (f.get("bad_fc_pkts", 0) > 0),
}

# unauthorized_write/dos_write_flood run from THIS laptop (the only host in
# network.allowlist) are physically indistinguishable from a genuine normal
# run -- s1_alert=0, unknown_src_pkts=0, and the motor really did spin up
# exactly as commanded, so even Stage 6 sees nothing wrong. Training on those
# rows was tried and made everything worse (see ids/ml/train.py's git
# history) -- feature-identical rows with contradictory labels are pure
# noise. Confirmed 2026-09-18 from a genuinely separate host (Kali, tagged
# `source=kali` via attack/label_remote_run.py): a slow 2s-interval toggle
# run was STILL feature-identical to normal (the gap is slower than
# thresholds.min_operator_gap_s, so nothing trips), but a write-flood run
# from the same host tripped Stage 5's machine_speed_toggle and Stage 6 on
# nearly every frame -- so the real gate isn't "which host," it's whether
# the run is fast enough to trip the rate/sequence detectors. Rather than a
# blanket per-label exclusion, gate these two labels on the run's own
# `params.source` so a same-laptop run (no distinguishing signal, correctly
# excluded) and a Kali run (real signal, when the attack is fast enough)
# aren't lumped into one bucket.
_SOURCE_GATED_LABELS = {"unauthorized_write", "dos_write_flood"}


def _run_source(params_json: str | None) -> str | None:
    if not params_json:
        return None
    try:
        return json.loads(params_json).get("source")
    except (json.JSONDecodeError, AttributeError):
        return None


def _rolling_std_exact(s: pd.Series) -> pd.Series:
    """Trailing-window sample std (ddof=1) computed from each window's own
    values. NOT pandas' rolling().std(): that updates a running sum as values
    enter/leave the window, so after a huge outlier (e.g. the 3276.7 voltage
    overflow injection) leaves the window it keeps a residual error (seen:
    0.12 off a true spread of ~0.05, ~8% of rows). The live detector uses
    statistics.stdev, which is exact, and the two must agree."""
    x = s.to_numpy(dtype=float)
    pad = np.full(MIRROR_STD_WINDOW - 1, np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(np.concatenate([pad, x]), MIRROR_STD_WINDOW)
    count = np.sum(~np.isnan(windows), axis=1)
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)   # all-NaN / 1-value warm-up windows
        std = np.nanstd(windows, axis=1, ddof=1)
    std[count < MIRROR_STD_MIN] = 0.0
    return pd.Series(np.nan_to_num(std, nan=0.0), index=s.index)


def _coil_toggle_rate(frames: pd.DataFrame, window_s: float = 1.0) -> pd.Series:
    """Coil0 toggle rate (edges/sec) in the trailing `window_s`, computed
    purely from the already-recorded `coil0_edge`/`ts` columns -- NOT from
    the sniffer's `write_rate`. write_rate is always 0 for a host the
    passive sniffer can't see (confirmed 2026-09-18: Kali's write-flood
    traffic never crosses the IDS laptop's Ethernet segment), so it's
    identical for a real flood and genuine idle traffic from that host --
    an actively misleading feature, not just a missing one. This one
    reflects the coil's real physical state, polled directly from the PLC,
    so it works regardless of network visibility. Computed here as a
    derived feature (not a live FeatureFrame field) so it applies
    retroactively to already-recorded data with no schema migration --
    same reasoning as not fabricating 0.0 for a missing plc_* reading
    above."""
    ts = frames["ts"].to_numpy()
    if "coil0_edge" not in frames.columns:
        return pd.Series(0.0, index=frames.index)
    edge_ts = ts[frames["coil0_edge"].notna().to_numpy()]
    right = np.searchsorted(edge_ts, ts, side="right")
    left = np.searchsorted(edge_ts, ts - window_s, side="right")
    return pd.Series((right - left) / window_s, index=frames.index)


# FDIA evidence gate (opt-in; see build_dataset). Same idea as _BURST_EVIDENCE
# but per-run, because the signal is in the injected register: a frame only
# keeps its fdia_inject label if that register's PLC-mirror value actually
# deviates from ground truth beyond its Stage 6 tolerance. A small-magnitude
# injection that lands within tolerance is physically indistinguishable from
# normal at that tick, so labelling it attack is label noise (the naive 14 Oct
# retrain's 0.4%->13% false-alarm blow-up). Reverts such frames to "normal".
def _fdia_evidence_gate(frames: pd.DataFrame, attack_runs: pd.DataFrame) -> pd.Series:
    import numpy as np
    from ..config import CONFIG
    th = CONFIG["thresholds"]
    # register -> (mirror col, ground-truth col or None for power, floor, pct)
    reg_map = {
        "voltage": ("plc_voltage_v", "voltage_v", th["fdia_voltage_tol_v"], th["fdia_voltage_tol_pct"]),
        "current": ("plc_current_a", "current_a", th["fdia_current_tol_a"], th["fdia_current_tol_pct"]),
        "rpm": ("plc_rpm", "rpm", th["fdia_rpm_tol_rpm"], th["fdia_rpm_tol_pct"]),
        "temp": ("plc_temp_c", "temp_c", th["fdia_temp_tol_c"], 0.0),
        "power": ("plc_power_w", None, th["fdia_power_tol_w"], th["fdia_power_tol_pct"]),
    }
    label = frames["label"].copy()
    ts = frames["ts"]
    for _, run in attack_runs.iterrows():
        if run["attack_type"] != "fdia_inject":
            continue
        reg = (_parse_params(run.get("params")) or {}).get("register")
        spec = reg_map.get(reg)
        if spec is None:
            continue
        mcol, tcol, floor, pct = spec
        if mcol not in frames.columns:
            continue
        in_win = (ts >= run["start_ts"]) & (ts <= run["end_ts"]) & (label == "fdia_inject")
        if reg == "power":
            expected = frames["plc_voltage_v"] * frames["plc_current_a"]
            dev = (frames["plc_power_w"] - expected).abs()
            tol = np.maximum(floor, expected.abs() * pct)
        else:
            dev = (frames[mcol] - frames[tcol]).abs()
            tol = np.maximum(floor, frames[tcol].abs() * pct)
        label[in_win & ~(dev > tol)] = "normal"
    return label


def _parse_params(params) -> dict:
    import json
    if not params:
        return {}
    try:
        return json.loads(params) if isinstance(params, str) else dict(params)
    except (ValueError, TypeError):
        return {}


def _assign_label(frames: pd.DataFrame, attack_runs: pd.DataFrame) -> pd.Series:
    frame_ts = frames["ts"]
    label = pd.Series("normal", index=frame_ts.index, dtype=object)
    for _, run in attack_runs.iterrows():
        attack_type = run["attack_type"]
        if attack_type in _SOURCE_GATED_LABELS and _run_source(run.get("params")) != "kali":
            # same-laptop run (or untagged legacy run) -- no distinguishing
            # signal exists for these two labels from an allowlisted host,
            # so leave these frames labeled "normal" rather than injecting a
            # contradictory attack label onto normal-looking features.
            continue
        in_window = (frame_ts >= run["start_ts"]) & (frame_ts <= run["end_ts"])
        evidence = _BURST_EVIDENCE.get(attack_type)
        if evidence is not None:
            in_window = in_window & evidence(frames)
        label[in_window] = attack_type
    return label


# Recording stretches kept OUT of the dataset (pass exclude_windows=[] to
# override):
#  1. 2026-09-20 .. 2026-10-08 00:00 UTC (05:30 IST): attacks run from Kali on
#     2026-10-06 have no attack_runs labels (Kali has no copy of data/ids.db,
#     so attack/lib.py could not label them). Their frames read "normal" even
#     where real attacks were happening -- label noise, not data. Starts where
#     the report's analysis scripts stop (DATA_END_TS = 2026-09-20); it ends
#     before the labelled 2026-10-08 Kali session (14:10-14:22 IST), which IS
#     part of the deployed model's training data.
#  2. 2026-10-13 and 2026-10-14 (IST): both recorded after the deployed model
#     was trained. 13 Oct is the IEC 104 test day (coil-ON-with-no-current runs
#     from a rig power fault, a ~55 s Pi-reboot outage). 14 Oct is the Kali FDIA
#     campaign (74 fdia / 24 creep / 12 replay runs): training on it NAIVELY
#     makes the model trigger-happy (normal false-alarm 0.4% -> 13%), because
#     the small-magnitude injections land within Stage 6 tolerance and so look
#     like normal. Both are kept OUT of the DEFAULT dataset so `ids.ml.train`
#     reproduces the deployed model. The 14 Oct campaign IS used, with the FDIA
#     evidence gate (fdia_evidence_gate=True) and re-swept min_samples_leaf, in
#     reports/analysis/chapter4f_campaign_fdia.py -- an evaluation-only finding
#     (0.73 fdia recall / 0.74 macro-F1 at a 3.8% false-alarm cost), not the
#     deployed model. See CLAUDE.md "14 Oct campaign".
UNLABELLED_WINDOWS = [(pd.Timestamp("2026-09-20 00:00:00").timestamp(),
                       pd.Timestamp("2026-10-08 00:00:00").timestamp()),
                      (pd.Timestamp("2026-10-13 00:00:00", tz="Asia/Kolkata").timestamp(),
                       pd.Timestamp("2026-10-15 00:00:00", tz="Asia/Kolkata").timestamp())]


def _py(v):
    """Parquet row value -> what the live pipeline would have held: NaN/NA ->
    None, numpy scalars -> plain Python."""
    if v is None:
        return None
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, np.generic):
        v = v.item()
        if isinstance(v, float) and v != v:
            return None
    return v


def _replay_verdicts(frames: pd.DataFrame) -> pd.DataFrame:
    """Stage 1-6 verdict features recomputed by running the CURRENT detectors
    over the recorded frames, in order, with fresh detector state per
    contiguous recording (a >2 s gap in ts = a new session).

    Why not read the verdicts that were recorded live (stage_verdicts)? Those
    were produced by whatever detector code was running that day, and training
    on them bakes obsolete bugs into the features: 2,494 ticks of the old
    Stage 6 `no_transient_after_command` bug (alerted every tick after an OFF
    command to a stopped motor, fixed 2026-10-08) taught the model that a
    Stage 6 alert means an attack, which made ~2,400 held-out normal rows read
    as stealthy_creep. It also removes a train/serve skew: the recorded
    `ok` flag was False for *skipped* verdicts too, so the old "alert" feature
    counted skips as alerts, while live Stage 7 only counts real alerts.
    Features here are defined exactly as Stage 7 builds them live."""
    from ..config import CONFIG
    from ..detectors.s1_network import NetworkPolicy
    from ..detectors.s2_threshold import Threshold
    from ..detectors.s3_rate import RateOfChange
    from ..detectors.s4_availability import Availability
    from ..detectors.s5_sequence import SequenceReplay
    from ..detectors.s6_physics import PhysicsValidation
    from ..frame import FeatureFrame

    classes = (NetworkPolicy, Threshold, RateOfChange, Availability, SequenceReplay, PhysicsValidation)
    fields = [f for f in FeatureFrame.field_names() if f in frames.columns]
    ts = frames["ts"].to_numpy()
    new_session = np.concatenate([[True], np.diff(ts) > MIRROR_STD_GAP_S])
    records = frames[fields].to_dict("records")

    out = np.zeros((len(frames), 2 * len(classes)), dtype=float)
    dets = None
    for i, rec in enumerate(records):
        if new_session[i]:
            dets = [c(CONFIG) for c in classes]
        frame = FeatureFrame(**{k: _py(v) for k, v in rec.items() if _py(v) is not None or k in ("coil0_cmd", "coil0_edge")})
        for j, d in enumerate(dets):
            v = d.check(frame)
            if v.is_alert:
                out[i, 2 * j] = 1.0
                out[i, 2 * j + 1] = v.confidence
    cols = [f"{s}_{m}" for s in _STAGES for m in ("alert", "confidence")]
    res = pd.DataFrame(out, columns=cols)
    res.insert(0, "ts", ts)
    return res


def build_dataset(data_dir: str = "data", db_path: str = "data/ids.db", until_ts: float | None = None,
                  exclude_windows: list[tuple[float, float]] | None = None,
                  replay_verdicts: bool = True, fdia_evidence_gate: bool = False) -> pd.DataFrame:
    """One row per recorded frame, with a correct `label` column and the
    full engineered feature set (stage verdicts + raw signals).

    `until_ts` (epoch seconds) drops every frame at or after that time. Used to
    keep a recording session that has no attack_runs labels (frames would all
    read "normal") out of a labelled dataset.

    `fdia_evidence_gate` (default off; see _fdia_evidence_gate): revert an
    fdia_inject frame to "normal" when the injected register is within Stage 6
    tolerance -- only used by reports/analysis/chapter4f_campaign_fdia.py for
    the 14 Oct campaign finding, NOT by the deployed training pipeline."""
    data_dir = pathlib.Path(data_dir)
    db_path = pathlib.Path(db_path)

    frames = _load_frames(data_dir)
    if until_ts is not None:
        frames = frames[frames["ts"] < until_ts].reset_index(drop=True)
    for lo, hi in (UNLABELLED_WINDOWS if exclude_windows is None else exclude_windows):
        frames = frames[(frames["ts"] < lo) | (frames["ts"] >= hi)]
    frames = frames.reset_index(drop=True)
    frames["coil_toggle_rate"] = _coil_toggle_rate(frames)
    attack_runs = _load_attack_runs(db_path)

    frames["label"] = _assign_label(frames, attack_runs)
    if fdia_evidence_gate:
        frames["label"] = _fdia_evidence_gate(frames, attack_runs)

    verdict_cols = [f"{s}_{m}" for s in _STAGES for m in ("alert", "confidence")]

    # Drop rows where a core sensor or its FDIA-mirror counterpart is
    # genuinely missing (see the long history in git: filling these with 0.0
    # fabricated fake FDIA mismatches and collapsed normal recall to ~20%).
    # Done BEFORE the detector replay so it only walks usable rows; the
    # detectors' per-session state is unaffected (the dropped rows are
    # session-start warm-up and the whole pre-bridge history).
    _core = ["current_a", "voltage_v", "rpm", "temp_c",
             "plc_current_a", "plc_voltage_v", "plc_rpm", "plc_temp_c"]
    before = len(frames)
    frames = frames.dropna(subset=[c for c in _core if c in frames.columns]).reset_index(drop=True)
    dropped = before - len(frames)
    if dropped:
        print(f"[dataset] dropped {dropped} rows with a missing core sensor reading "
              f"(startup warmup, not fabricated as 0.0)")

    if replay_verdicts:
        verdicts = _replay_verdicts(frames)
    else:
        verdicts = _load_verdicts_wide(db_path)
    df = frames.merge(verdicts, on="ts", how="left")
    for col in verdict_cols:
        # 0.0 is a genuinely correct fill here -- "no alert this tick" really
        # is the meaningful default, unlike the raw sensor columns above.
        df[col] = df[col].fillna(0.0)

    feature_cols = [c for c in _RAW_FEATURES if c in df.columns] + verdict_cols
    df[feature_cols] = df[feature_cols].apply(pd.to_numeric, errors="coerce")

    # Rolling spread of each PLC mirror register (see ids/ml/features.py --
    # the live detector computes the identical thing tick by tick). Computed
    # after the core-sensor drop, per contiguous recording (a >2 s ts gap
    # starts a new group), so a window never straddles two sessions.
    df = df.sort_values("ts").reset_index(drop=True)
    group = (df["ts"].diff() > MIRROR_STD_GAP_S).cumsum()
    for name, col in MIRROR_STD_FEATURES.items():
        df[name] = df.groupby(group)[col].transform(_rolling_std_exact)
    feature_cols = feature_cols + list(MIRROR_STD_FEATURES)

    return df[["ts", "label"] + feature_cols]


def feature_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in ("ts", "label")]
