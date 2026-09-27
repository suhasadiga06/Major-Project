<!--
REPORT CONTENT - PART 5 of 7: Chapter 4B -- Stage 6 (physics validation), the FDIA bridge, and Stage 7 (machine learning)
Continues Chapter 4 (Part 4 ended at 4.12 / Table 4.10). Section numbers here start at 4.13.
Evidence tags as in Part 4: [Rec] reproducible from data with reports/analysis/*.py (run 2026-09-26); [Log] from the project record; [Inf] inference.
New figures: reports/figures/fig4_4_mirror_lag.png, fig4_5_stage7.png.  Scripts: chapter4b_ml_analysis.py, chapter4b_figures.py (both read-only; the deployed model is never overwritten).
NOTE FOR THE TEAM: this part reports several problems the analysis found (6b latch, mirror-lag false alarms and their effect on lockdown, skip-as-alert, zero-fill at inference). None has been changed in code.
-->

## 4.13 Stage 6: physics validation

Stage 6 is the reason the testbed has an independent sensor channel at all, and the stage on which the project's central claim rests: that comparing what the network *says* against what the plant *does* detects attacks that network inspection alone cannot. This section describes how it was calibrated and verified, what it is good at, and where its evidence is weaker than its design suggests.

### 4.13.1 Calibration

Stage 6a/6b parameters were calibrated on 2026-09-17 from two real transients (one start, one stop) and then adjusted by live testing.

**Table 4.11 — Stage 6 parameters** [Log unless marked]

| Parameter | Value | Basis |
|---|---|---|
| `state_grace_current_s` | 1.5 s | Current settles in under 1 s in either direction (Table 4.4: stop 0.49–0.94 s) [Rec] |
| `state_grace_rpm_up_s` | **6.0 s** (was 4.0) | Start-up reaches "clearly on" in ≈ 2.3 s, with a settling tail; widened after a live false positive (Section 4.13.3) |
| `state_grace_rpm_down_s` | 15.0 s | Coast-down from full speed takes ≈ 8 s to fall below 1000 RPM (Table 4.4 [Rec]); verified live over a full coast-down |
| `current_on_min_a` | 0.3 A | Between idle (0.06 A) and running (≈ 0.77 A) |
| `rpm_on_min` | 1000 | Between stopped (0) and any real running reading (> 13,000 within ≈ 2.3 s) |
| `transient_rpm_rate_min` | 2,500 RPM/s | Steady-state jitter reached ≈ 1,188 RPM/s; real transients exceed 10,000 RPM/s |
| `plc_mirror_max_age_s` | 5.0 s | The bridge writes at 2 Hz; older than this is a dead bridge, not FDIA |
| FDIA tolerances (6c/6e) | voltage max(10 V, 10 %); current max(0.15 A, 15 %); RPM max(300, 5 %); temperature 2.5 °C; power max(3 W, 8 %) | Design estimates, **not** calibrated against a sweep of corruption magnitudes |

The grace periods are *asymmetric on purpose*: a value cannot be judged "wrong" until the plant has had time to reach it. The 15 s coast-down grace is nearly twice the slowest observed stop (8.3 s); the 6 s spin-up grace is 1.6 times the slowest observed time to 90 % of final speed (3.7 s), but, as the next subsection shows, that margin was not enough.

### 4.13.2 Tier 1: synthetic verification

Hand-built frames confirmed the logic for four cases [Log]:

1. *Commanded on, nothing moved* → `state_mismatch_current`/`state_mismatch_rpm` and `no_transient_after_command`.
2. *Commanded off, still running* → `state_mismatch_*`.
3. *Hand-spun while commanded off* → `unexpected_transient`.
4. *The instant-value replay case*, in which an attacker asserts full RPM or zero RPM instantly rather than following the spin-up curve → flagged by the transient checks, because the curve does not exist.

The same frames confirmed silence on a legitimate start and stop. The physical-desynchronisation attack of the design (spinning the shaft by hand while commanded off, or blocking it while commanded on) was verified *only* in this synthetic tier. It was not recorded as a live attack class, because doing it safely on the bench was not attempted.

### 4.13.3 Tiers 2 and 3: recorded replay and live testing

*Tier 2.* Replayed against the recorded running-state data, 6a/6b produced zero false positives. That proves only consistency with already-settled historical data.

*Tier 3, and the defect it found.* With the motor cycled live and the per-frame verdicts read from `stage_verdicts` at the real 10 Hz, **two genuine false-positive ticks** appeared, of type `unexpected_transient`, at 4.17 s and 4.28 s after the start edge (RPM rate about 3,061 RPM/s). This run's spin-up settling tail had run slightly past the 4.0 s grace, which had been calibrated from an earlier, slightly faster run. This is ordinary session-to-session variability, and it is a case where **neither synthetic nor recorded replay could have found the problem**. The grace was widened from 4.0 to 6.0 s and re-verified: zero alerts in the session that exposed it, and zero alerts across all three independent motor cycles recorded that day combined (1,987 frames). The coast-down grace was verified live over a full coast-down plus a 19 s window with no false alarm [Log].

### 4.13.4 What 6a/6b did well: a real "commanded, but nothing happened" event

The recordings contain an event that no one staged for the purpose. On the morning of 09-19, the coil was commanded on for about 45 s while neither current (0.06 A) nor RPM (0) responded and the sensed voltage stayed at its floating idle level (2.9–7.6 V): the motor circuit was evidently not receiving mains, consistent with a breaker being off [Inf]. Stage 6 raised `state_mismatch_current` and `state_mismatch_rpm` within that period [Rec]. This is precisely the scenario the stage exists for: **the network says "on" and the plant is not on**. Whether the cause is an attack, a tripped protection device or a wiring fault, the inconsistency is real and was detected.

### 4.13.5 Where 6a/6b fall short: two findings from the replay audit

**Finding S6-1: `no_transient_after_command` latches when an OFF command finds the motor already at rest.** Stage 6b's rule is "after an edge, once the settling grace has passed, real movement must have been observed since the edge". That is right for a start. For a *stop of a motor that is already stopped* it is not: there is no coast-down to observe. The stage records an `OFF` edge, resets its "transient seen" flag, and then reports "commanded off but no real movement followed" **for as long as no new edge arrives**. In the recordings this produced a single episode of **331 seconds** on 09-19 (from 11:28:19), accounting for **2,347 of the 4,780 Stage 6 alert frames (49 %)** in the replay [Rec]. It came to light because the Arduino reconnected mid-session, so a rate signal appeared for the first time after a long-past edge. The remedy is to apply the no-transient rule to an OFF edge only if the motor was believed to be running before it (for example, RPM above `rpm_on_min` at the edge).

**Finding S6-2: latched-RPM sensor faults appear as Stage 6 alerts.** `state_mismatch_rpm` accounts for 1,737 further alert frames [Rec], all with current at the 0.06 A idle level while RPM read 14,000–24,800: the documented sensor fault after rapid switching. This is correct behaviour (it is a real inconsistency between the reported speed and the current) and it is also why the lockdown trigger list deliberately excludes `state_mismatch_*` (Section 3.2.7.4): if it did not, a sensor glitch would lock every PLC write.

### 4.13.6 Tolerances and the mirror lag: a false alarm at every motor edge

6c and 6e compare the PLC-reported copy with the direct sensors. The comparison is not instantaneous, because the copy travels: Arduino line → collector → bridge (2 Hz) → Modbus write → poller read. When a physical quantity changes abruptly, as it does at every motor start (voltage jumps from about 7 V to about 230 V; current spikes to 2 A) or stop, the copy lags.

> **[Figure 4.4]** `reports/figures/fig4_4_mirror_lag.png` — Voltage and current at a start (left) and a stop (right): direct sensor (solid) against the PLC-reported copy (dashed) with the Stage 6e tolerance band shaded. The dashed line reaches the new level about half a second after the solid line; during that interval it lies outside the band.

Measured over the eight clean start/stop edges in the recordings [Rec]:

**Table 4.12 — Mirror lag at coil edges**

| Measure | Value |
|---|---|
| Lag of the PLC-reported voltage/current behind the direct reading | 0.11–0.60 s (median 0.43 s) |
| Frames (0.1 s each) in which voltage is outside its tolerance in the 8 s after an edge | 2–6 per edge; every one of the eight edges affected |
| Voltage-mismatch frames within 8 s of an edge, over all recordings | 152 of 195 |
| Current-mismatch frames within 8 s of an edge, over all recordings | 31 of 31 |

**Every motor start and stop therefore produces a burst of about 0.2–0.6 s of false `fdia_voltage_mismatch`/`fdia_current_mismatch` alerts.** The RPM comparison has a settling grace; the voltage, current and temperature comparisons have none. This is a real defect in the calibration, in a check whose tolerances were already labelled "design estimates".

*Consequence for the gateway.* The lockdown controller (Section 3.2.7.4) latches whenever Stage 6 raises an FDIA-class alert at confidence ≥ 0.3. At an edge the mismatch is about 220 V against a tolerance of about 23 V, so the confidence is 1.0. By the logic, **a legitimate operator toggle with the gateway ON would latch a lockdown** that blocks all gateway-routed writes until cleared [Inf: derived from replaying the detector over recorded edges; not observed live]. The effect is limited in this testbed, because the HMI connects to the PLC directly and does not pass through the gateway, but it would be a serious defect in a deployed system. The fix is a short post-edge settling grace (about one second) for the voltage, current and temperature comparisons, or a lag-tolerant comparison window.

Of the other 6e mismatches, `fdia_temp_mismatch` (156 frames, 141 of them more than 8 s from an edge) is a temperature reading differing from its mirrored copy by more than 2.5 °C in bursts of a few frames, up to one 18.6 s episode; the cause is not established. `power_inconsistent` (208 frames) is discussed next.

## 4.14 The false-data-injection bridge and its detection

### 4.14.1 Implementation summary

`ids/bridge.py` runs in a background thread of the IDS process. Twice a second it reads the latest Arduino values from the same collector instance the pipeline reads, refuses to write unless all four values are present ("wait for a fully valid reading rather than writing a fabricated 0"), scales them to fixed-point, clamps to the signed 16-bit range, and writes them to `%QW1`–`%QW5` in **one** Modbus write (function code 16). It computes apparent power as V × I, since no power factor is measured. Design points and two discoveries were described in Section 3.2.1.3: the mirror must use holding rather than input registers, and the registers work without redeploying the PLC program.

### 4.14.2 Two defects found while bringing it up

**Stage 1 did not know the bridge existed.** The Stage 1 function-code allowlist covered only function codes 5 and 15 (coil writes). The bridge's register writes (FC 6/16) triggered a storm of `disallowed_function_code` incidents on start-up. The policy was extended to the register map in full: reads must fall inside the contiguous register span, and register writes must target one of the five mirror registers, never `hr_heartbeat`, which only the PLC's own scan may change.

**The bridge blew through Stage 4's write ceiling.** The first version wrote each register as a separate FC 6 call: five per cycle, ten writes per second, against a Stage 4 ceiling of five writes per second that had been calibrated from a session with no legitimate writes. The result was a `write_flood` incident storm. The fix was made at the source rather than by loosening the threshold: one batched FC 16 write across the contiguous block, cutting the bridge's baseline to about two writes per second. Loosening the ceiling instead would have made the detector correspondingly blind to a real write flood. The baseline of 2/s is visible in Table 4.3.

### 4.14.3 The live true-positive test

The first check of Stages 6c/6e on the running pipeline was designed to involve **no motor and no hardware**. With the pipeline idle and the plant stopped, a wildly wrong value (250 V) was written directly to the voltage mirror register over Modbus, standing in for an attacker. The incident log records what happened [Rec: `incidents` table, 2026-09-17 15:11:48]:

| Time (ticks 100 ms apart) | Stage 6 verdict | Evidence |
|---|---|---|
| 15:11:48.686 – 15:11:49.081 (5 consecutive ticks) | `power_inconsistent`, confidence 1.0 | PLC-reported power 0.4 W; power implied by the PLC's own reported voltage × current = **15.0 W** (250 V × the real 0.06 A); reported voltage 250.0 V; true voltage 7.1 V |
| same ticks | Stage 4 co-alert (`connection_flood`) | The test itself opened extra connections; the incident is tagged multi-stage |

Detection came within about 60 ms of the write [Log], and the alert **cleared by itself the moment the bridge's next legitimate cycle overwrote the attacker's value**, after four further ticks (about 0.4 s). The same value was written again at 15:17:46, and the same alert fired. A false value was never accepted silently.

The evidence shows the identity check working in isolation: the corrupted voltage broke the equation `P = V × I` against the still-correct reported power. That is the design intent of 6c, which needs no ground truth to detect a naive edit of a single register.

**How specific is 6c? An audit of every `power_inconsistent` incident.** All 446 `power_inconsistent` incidents in the database [Rec] carry evidence of an injected value: 324 have a reported voltage of exactly 250, 260 or 999 V, and the remaining 122 have a reported current far from the real one (implied powers of 15–70 W against a reported 0.4–0.5 W). **None arises from an ordinary reading.** Across 8.3 hours of recorded data, and through every start and stop, the power identity never failed on its own. The check is therefore *specific*: whenever it fires, something wrote a wrong number into the registers. (The 208 `power_inconsistent` frames in the non-attack audit are therefore, by this evidence, unlabelled injection tests of the same kind [Inf].)

### 4.14.4 Detection of the false-data-injection attacks

Two attack scripts target the mirror registers, and neither touches coil 0 or the motor. `fdia_inject` writes a fake value to one register for a hold period, rewriting it every 100 ms so that it wins against the bridge's 2 Hz rewrite. `stealthy_creep` ramps a register linearly from its real value to a target over ten seconds, in steps at 5 Hz. Seventeen `fdia_inject` runs (voltage 250/999/22 V, current 0/0.35/5 A, RPM 16,000/600, temperature 42/5 °C; holds of 2–6 s) and four `stealthy_creep` runs (voltage → 30 V, current → 1 A, RPM → 3,000, temperature → 45 °C over 10 s) were recorded, all from the IDS laptop, where the sniffer sees the traffic.

**Table 4.13 — Detection of the FDIA attacks by run** [Rec: stage verdicts in the attack windows, from the live pipeline]

| Attack | Runs | Stage 6 detected | Stage 6 first alert after start | Stage 4 `write_flood` | Any of Stages 1–5 | Stage 7 correct class |
|---|---|---|---|---|---|---|
| `fdia_inject` | 17 | **16** | 0.12–0.40 s (median 0.20 s) | 15 | 15 | 6 |
| `stealthy_creep` | 4 | **4** | 1.13–4.43 s (median 2.0 s) | 4 | 4 | 0 |

Two aspects of this table matter more than the headline.

**The single miss is instructive.** The undetected `fdia_inject` run wrote a current of **0.0 A** while the true idle current was 0.06 A. The difference (0.06 A) is inside the current tolerance's absolute floor (0.15 A), so the corrupted value is, by construction, within the band the stage treats as normal. This is the *stealth margin* in miniature: an attacker who keeps the corrupted value within the tolerance is invisible to Stage 6.

**The creep latencies are predicted by the tolerances.** A register ramping linearly from its true value to a target first leaves the tolerance band at a time set by the tolerance, the distance to the target and the ramp duration. For the four runs, using approximate starting values (about 7 V, 0.06 A, 0 RPM and 29 °C):

**Table 4.14 — Stealth margin: predicted against observed detection time for `stealthy_creep`**

| Register | Target | Tolerance | Predicted first alert | Observed first alert |
|---|---|---|---|---|
| Voltage | 30 V | 10 V | ≈ 4.3 s | 4.43 s |
| Current | 1.0 A | 0.15 A | ≈ 1.6 s | 1.83 s |
| RPM | 3,000 | 300 | ≈ 1.0 s | 1.13 s |
| Temperature | 45 °C | 2.5 °C | ≈ 1.6 s | 2.23 s |

The agreement (within about 0.6 s, the temperature run's difference reflecting the DHT11's slowness) supports a clean conclusion: **the stealth margin of Stage 6e for each quantity is its tolerance.** An attacker can shift voltage by up to about 10 V, current by 0.15 A, RPM by 300 and temperature by 2.5 °C without Stage 6 noticing, and no more. Evaluating that margin across a *sweep* of magnitudes, which the design lists as an evaluation item, has not been done; these runs show only that the margin is what the tolerances predict. Narrowing it is a matter of tightening the tolerances, and the mirror-lag finding of Section 4.13.6 is what prevents that today.

**What Table 4.13 does *not* show.** The design's claim (Chapter 1) is that false-data injection passes the network-level stages and is caught only by the physics stage. The data do not demonstrate this. **Stage 4 detected 15 of the 17 injections and all four creeps** through `write_flood`, and the reason is mundane: `fdia_inject --hold` rewrites the register ten times a second and `stealthy_creep` five times a second, so with the bridge's own two writes per second, the write rate exceeds Stage 4's ceiling of five. These scripts are *noisy*. A patient attacker writing once per second, below Stage 4's ceiling, would not trip Stage 4 at all (and, coming from an allowlisted host, would not trip Stage 1); it is exactly that attacker Stage 6 is meant to catch, and the tolerance analysis above says it will, provided the deviation exceeds the tolerance. But that attacker was **not run**. What the runs establish is that Stage 6 detects every injection whose deviation is beyond the tolerance, quickly (median 0.20 s), and independently of the write rate; they do not establish that the network stages *miss* injection, because the scripts gave them something else to notice. The clean demonstration ("stealth gap") requires the slow-write attacker and is listed as future work.

## 4.15 Stage 7: the machine-learning classifier

### 4.15.1 What the dataset is

Stage 7 is a supervised classifier over 36 features per 100 ms frame (Section 3.2.6.5). Its data are the recorded frames, joined to the stage verdicts logged for the same tick and to the labelled attack windows.

**Table 4.15 — The labelled runs** [Rec: `attack_runs`]

| Label | Runs | Median run length | Trained on? |
|---|---|---|---|
| `normal` | (everything outside attack windows) | – | Yes |
| `recon_scan` | 11 | 1.2 s | Yes |
| `replay` | 19 | 2.5 s | Yes |
| `fdia_inject` | 17 | 4.1 s | Yes |
| `stealthy_creep` | 4 | 10.2 s | Yes |
| `dos_read_flood` | 5 | 8.0 s | Yes |
| `dos_conn_flood` | 5 | 6.1 s | Yes |
| `unauthorized_write` | 6 (5 from the Kali laptop) | 5.0 s | **Excluded** |
| `dos_write_flood` | 6 (5 from the Kali laptop) | 7.2 s | **Excluded** |

Two further points: runs of a given label are repeats at varied parameters, in a few sessions on a few days; and 73 runs of a few seconds each give a dataset with a few hundred attack frames per class (135 to 643 in the retained data) against about 158,000 normal frames.

### 4.15.2 Four problems in building it, and their fixes

The dataset needed four fixes before its results meant anything. They are ordered by how much damage each did.

**P1: the labels in the stored frames are wrong.** The attack script writes its `attack_runs` row from its own process, through its own SQLite connection. The IDS pipeline, in another process, holds an in-memory "active run" that nothing ever sets. Every recorded frame's `label` column therefore reads `normal`, even during a deliberate attack. `ids/ml/dataset.py` ignores that column and labels frames by an **offline time join** against the `attack_runs` windows. This works whether the attack ran on the same laptop or on a different one, which is the real deployment (Kali versus the IDS laptop). Remote runs are added by `attack/label_remote_run.py`.

**P2: fabricating zeros for missing readings.** Most of the recorded history predates the bridge (so `plc_*` is missing throughout) and every session has a start-up period with no Arduino reading. Filling those with 0.0 fabricated readings of 0 RPM, 0 V or 0 °C, and hence a large fake gap against a real `plc_*` value, which looks exactly like an FDIA. This was the dominant cause of a severe regression: **accuracy fell to 0.25 and normal recall to about 20 %**. It was found by ruling out the obvious suspect first: `class_weight="balanced"` was removed and the collapse persisted. The fix was to drop rows with a missing core reading (about 148,600 rows, roughly half of the recorded frames) instead of fabricating them, after which accuracy returned to 0.87 on the data of the time. The cost of the lost history is much smaller than the cost of training on invented data.

**P3: burst attacks labelled over their gaps.** For `replay` and `recon_scan`, the signal is a set of discrete packets. When a run has gaps (a replay every 2.5 s, say), the quiet ticks between packets are identical to normal traffic; labelling them as attack teaches the model contradictions. Adding longer-interval replay runs collapsed normal recall to a fixed 0.42 that **no hyperparameter changed** (`min_samples_leaf` from 1 to 50 made no difference), the signature of a labelling problem rather than a tuning one. A frame now receives these two labels only if it also shows per-tick evidence (`duplicate_pkts > 0`, or `bad_addr_pkts`/`bad_fc_pkts > 0`). `fdia_inject` and `stealthy_creep` are deliberately not treated this way: their corrupted register value persists for the whole window.

**P4: contradictory rows for two attack classes.** `unauthorized_write` and `dos_write_flood`, run from the IDS laptop (the only allowlisted host), are feature-identical to normal operation: the source is allowed, the write is valid, and the motor really did as commanded, so even Stage 6 sees nothing wrong. Training on them put identical features under two labels and damaged the *whole* model (normal recall 74 % → 20 %), not just those two classes. A second attempt used Kali-sourced runs, on the theory that "which host" was the missing signal. That too made precision *worse* monotonically as volume grew (one run: 0.54; four: 0.32; seven: 0.15; seven merged into one window: 0.12) [Log]. The conclusion was that the deciding factor is not the host but whether the attack is fast enough to trip the rate and sequence detectors, and that this class of attack has no separable signature in the recorded features. Both classes are excluded from training. The dataset builder keeps the source-gating machinery for when varied data exist.

### 4.15.3 Splitting: chronological, per class

A *random* split would put adjacent, near-identical frames of one attack run on both sides and inflate every score. A *single global time cutoff* was tried first and failed in a different way: every deliberate attack ran in one block near the end of the timeline, so the earlier 70 % contained **no attack rows at all**; the model learned to always answer "normal" (recall 0.00 on every attack class; all feature importances zero). The split now cuts *each label's own timeline* at 70 %/30 % and concatenates, which respects "test comes after train" within each class and reports each class's row counts so a class present on only one side is visible.

**Table 4.16 — Train and test rows** [Rec]

| Label | Train | Test |
|---|---|---|
| normal | 110,791 | 47,482 |
| replay | 450 | 193 |
| fdia_inject | 380 | 163 |
| dos_read_flood | 289 | 125 |
| stealthy_creep | 276 | 119 |
| dos_conn_flood | 223 | 96 |
| recon_scan | 94 | 41 |
| **Total** | **112,503** | **48,219** |

### 4.15.4 Algorithm and hyperparameters

The design document specifies a Random Forest. On the same dataset and split, Extremely Randomized Trees scored a higher macro-F1 (0.91) than a Random Forest (0.89) or a gradient-boosted model (0.69) [Log], and the estimator was switched: 200 trees, `class_weight="balanced"`, `min_samples_leaf = 8`. Both belong to the same bagged-tree family; the extra randomness of Extremely Randomized Trees is additional regularisation, which is what helped at every tuning step.

**`min_samples_leaf` matters a great deal, and its best value is not a fixed property of the model.** A fresh sweep on the current data [Rec]:

**Table 4.17 — `min_samples_leaf` sweep**

| `min_samples_leaf` | 1 | 2 | 4 | **8** | 15 | 30 |
|---|---|---|---|---|---|---|
| Accuracy | 0.991 | 0.993 | 0.995 | **0.997** | 0.997 | 0.997 |
| Macro-F1 | 0.613 | 0.720 | 0.841 | **0.914** | 0.896 | 0.890 |

With the default of 1, the trees memorise the few hundred attack frames and macro-F1 is 0.61; regularisation alone, with no new data, raises it to 0.91. During development the optimum moved from 15 to 10 to 8 as the dataset and the algorithm changed, which is why the value must be re-swept whenever the data change meaningfully.

### 4.15.5 Results

The model was re-trained for this report on the *current* data, with the deployed hyperparameters, and evaluated on the chronological hold-out. (The deployed model was trained earlier on a smaller dataset, so the numbers differ from those quoted in the development record, accuracy 0.94 and macro-F1 0.87; see below.) [Rec: `chapter4b_ml_analysis.py`]

**Table 4.18 — Stage 7 hold-out results**

| Class | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| normal | 1.00 | 1.00 | 1.00 | 47,482 |
| recon_scan | 1.00 | 0.98 | 0.99 | 41 |
| replay | 0.85 | 1.00 | 0.92 | 193 |
| fdia_inject | 0.96 | 0.82 | 0.88 | 163 |
| stealthy_creep | 0.93 | 0.99 | 0.96 | 119 |
| dos_read_flood | 0.96 | 0.76 | 0.85 | 125 |
| dos_conn_flood | 0.94 | 0.70 | 0.80 | 96 |
| **Accuracy** | **0.997** | | | 48,219 |
| **Macro-F1** | **0.914** | | | |

> **[Figure 4.5]** `reports/figures/fig4_5_stage7.png` — Left: the confusion matrix (counts, shaded by row proportion). Right: macro-F1 under feature-group ablations (Section 4.15.6).

**Reading the table honestly.**

- **Accuracy is a poor summary here.** Normal frames are 98.5 % of the test set, so 0.997 says little. **Macro-F1 (0.914)**, which weights every class equally, is the fair figure, and the per-class recalls tell the real story.
- **The false-alarm behaviour on normal data is good on this split:** 36 of 47,482 normal frames (0.076 %) were misclassified as some attack. Some of those may not be false: the `normal` label includes unlabelled test activity (Section 4.11), and 19 of the 36 were called `replay`, the class of activity that was being tested on the days the test data came from [Inf].
- **The weak classes are the flood classes.** `dos_conn_flood` (recall 0.70) and `dos_read_flood` (0.76) are missed as `normal` in 29 and 21 frames. These are the runs whose alert frames are the *shortest* relative to the labelled window, and both classes are the ones whose live scripts were retired (Chapter 4C).
- **`fdia_inject` (recall 0.82)** loses 19 frames to `normal`: the ticks at the start of a run, before the mirrored value has been corrupted, or after the bridge overwrote it.
- **Small classes.** `recon_scan` has 41 test frames (a handful of runs). Its 0.98 recall rests on very few events.

### 4.15.6 What the model relies on: importance and ablation

**Feature importance.** The most important features are Stage 5's confidence and alert (0.115 and 0.100), Stage 4's confidence (0.088), the raw write rate (0.080), Stage 1's alert (0.079), the packet rate (0.073) and the duplicate-packet count (0.069). Physical features are lower: temperature is the highest at 0.029 [Rec]. The most important features are, in other words, *the verdicts of the rule-based network stages and the network counters they are computed from*.

**Ablation.** Removing feature groups and re-training gives macro-F1:

**Table 4.19 — Feature-group ablation of Stage 7** [Rec]

| Features | Macro-F1 | Notable effect |
|---|---|---|
| All 36 | **0.914** | |
| Without Stage 6 verdicts | 0.906 | `fdia_inject` precision falls 0.96 → 0.81 |
| Without PLC-reported values (`plc_*`) | 0.890 | `stealthy_creep` precision falls 0.93 → 0.73 |
| Without Stage 6 and `plc_*` | 0.879 | `fdia_inject` precision 0.72 |
| Without the twelve verdict features | 0.905 | `replay` recall falls 1.00 → 0.61 |
| **Without network features** | **0.677** | `fdia_inject` precision **0.05**; normal recall 0.95 |
| Verdict features only | 0.698 | `fdia_inject` precision 0.03 |

Three conclusions follow.

1. **Stage 7 mostly re-learns what the network stages already say.** Dropping the physics inputs costs little (0.914 → 0.879); dropping the network inputs costs a great deal (0.914 → 0.677).
2. **The physics inputs are what make the FDIA classes *precise*.** Without Stage 6 and the PLC-reported values, `fdia_inject` precision falls from 0.96 to 0.72, and `stealthy_creep` to 0.73 without `plc_*`; the model confuses corruption with normal operation more often.
3. **Physics alone cannot separate FDIA from normal in this dataset.** Without the network features, `fdia_inject` reaches recall 0.78 but precision 0.05: it flags many normal frames as FDIA. This is consistent with Section 4.13.6: with the mirror-lag false alarms at every motor edge, a physical-only view sees "mismatches" during ordinary operation, and only the network context (was there an unusual write?) disambiguates. Fixing the edge-lag calibration should raise physical-only precision.

### 4.15.7 An out-of-time test of the deployed model

The chronological split still evaluates on the same sessions. A stricter test uses the **deployed** model (saved 2026-09-18 at 12:20) on the frames recorded *after* it was saved, which it cannot have seen [Rec]:

**Table 4.20 — The deployed model on later data**

| Class | Precision | Recall | Frames |
|---|---|---|---|
| normal | 1.00 | 1.00 | 126,407 |
| replay | 0.45 | 1.00 | 73 |
| fdia_inject | 0.82 | 0.71 | 84 |

Normal frames are almost all classified correctly (126,407 frames, about 3.5 hours). The attack classes have very few frames, since only two of the runs after that time have sensor data: `replay`'s low precision (0.45) means about 89 normal frames were called replay, again the class of activity being tested on those days; `fdia_inject` recall (0.71) is lower than the hold-out figure (0.82). Two small classes of about 80 frames cannot establish a trend, but they do not support a claim that the hold-out numbers survive to new data unchanged.

### 4.15.8 What Stage 7 did *live*

The pipeline logged Stage 7's verdict for every tick since it was wired in (293,274 rows). Comparing its live alerts on frames *outside* the attack windows [Rec]:

**Table 4.21 — Live Stage 7 alert rate on non-attack frames, by data condition**

| Condition | Frames | Stage 7 alert rate |
|---|---|---|
| 09-17 (early model, shadow mode) | 2,580 | **81 %** (2,001 of all 2,058 alerts on frames with sensors present were on this day) |
| 09-18, sensors and mirror present | 143,799 | **0.04 %** (57 frames) |
| 09-19, sensors and mirror present | 5,386 | 0 |
| Sensors missing (Arduino not attached), mirror present | 124,265 | 0.28 % (344 frames) |

The early model was the one that justified shadow mode (its false-alarm rate *rose* as more attack variety was added: 26 % → 42 % [Log]). After the dataset fixes and retraining, the false-alarm rate on normal frames with full sensor data was 0.04 %. It was **higher, 0.28 %, when sensors were missing**, and this is expected from a known limitation: at inference, the stage substitutes 0.0 for a missing feature, the very substitution that damaged training (P2). The absent sensor becomes "0 RPM, 0 V", contradicting the PLC-reported copy, and looks like FDIA. The dataset builder drops such rows; the live path does not skip them. A correction (return `skip` when a core reading is missing) is small and is listed in Chapter 5.

Stage 7's live per-class behaviour was mixed: `recon_scan` frames were flagged correctly in 88 % of frames and `replay` in 56 %; `fdia_inject` in 51 % with the right class; and the runs of `unauthorized_write` and `dos_write_flood` (which the model was never trained on) were flagged as *other* classes ("replay", "fdia_inject") in 33 % and 6 % of their frames. It is an unvalidated response, as the decision to go live acknowledged [Log].

### 4.15.9 Further known issues in the Stage 7 path

| Issue | Effect |
|---|---|
| **Skip verdicts stored as `ok = 0`.** `Fusion` logs `ok = (state == "ok")`, so a `skip` verdict is stored as not-ok with no alert type, and the dataset builder derives `alert = not ok`. A skipped Stage 2 or 3 tick therefore reads as an alert in training but as a non-alert live | Re-training with the corrected definition changes macro-F1 by less than 0.01 [Rec], because rows without sensors are already dropped; noted for correctness |
| **Live zero-fill of missing features** (Section 4.15.8) | Raises the false-alarm rate without sensors from 0.04 % to 0.28 % |
| **`normal` is not clean** | Some "false positives" are unlabelled test activity; some "true positive" frames in the test set are labelled by time window, not by evidence |
| **Same-testbed, few-session data** | Hold-out scores do not measure generalisation to other days, motors or networks |
| **Two attack classes excluded** | Stage 7's behaviour on `unauthorized_write` and `dos_write_flood` is unvalidated |
| **Model is retrained by hand** | The deployed file is a snapshot; numbers change with every retrain (0.94 accuracy and 0.87 macro-F1 in the development record; 0.997 and 0.914 on the current data) |

### 4.15.10 What Stage 7 adds

The evaluation gives an honest, modest answer. The rule-based Stages 1–6 already detect essentially every labelled attack run (Chapter 4C consolidates this), so Stage 7 cannot show a gain in *detection*. What it does provide is (i) a **class label** for each alert, by combining the evidence of the other stages, and (ii) a demonstration of the pipeline's data path, with a quantified dependency: it leans on the network stages and gains precision from the physical ones. The design document anticipated this: "an honest 'learning adds little over the rules' is a valid finding". The finding here is that learning adds *classification*, not *coverage*, on this dataset, and that its reliability depends on the dataset being labelled correctly, which cost more effort than the model itself.

## 4.16 Summary of this part

**Table 4.22 — What Part B established**

| Question | Finding |
|---|---|
| Does the physics stage detect commanded-versus-observed inconsistency? | Yes: including one unplanned real case (commanded on, no mains). Two design defects were found: 6b latches after an OFF command to a stopped motor (49 % of Stage 6 alert frames in the replay), and the voltage/current comparisons have no post-edge grace |
| Does it detect false-data injection? | Yes: 16 of 17 injections (0.12–0.40 s) and 4 of 4 creeps (1.1–4.4 s). The one miss was inside the tolerance floor. All 446 `power_inconsistent` incidents correspond to injected values |
| What is its stealth margin? | Its tolerances: 10 V, 0.15 A, 300 RPM, 2.5 °C, 3 W. Predicted and observed creep-detection times agree to about 0.6 s |
| Is it the *only* stage that catches FDIA? | **Not shown.** The attack scripts write fast enough to trip Stage 4. The slow-write attacker needed to demonstrate the stealth gap was not run |
| What is the operational cost of the lag defect? | A false FDIA alert burst at every motor edge (0.2–0.6 s), which would latch the gateway lockdown |
| How good is Stage 7? | Macro-F1 0.91 on the current chronological hold-out; 0.076 % false-alarm on held-out normal; recall 0.70–0.76 on the flood classes. Depends mainly on network features; the physical ones add FDIA precision. On genuinely later data the attack classes are few and lower |
| How much of the ML result is due to modelling and how much to the dataset? | Labelling and missing-data handling changed accuracy between 0.25 and 0.94; hyperparameters between macro-F1 0.61 and 0.91. Model choice mattered least |

The next part covers the active-defense demonstrations, the findings from attacks launched from the Kali laptop, and a consolidated per-attack, per-stage results table.

---
*End of Part 5. Estimated length: about 19–21 pages at 12 pt, 1.5 spacing, including 2 figures and 12 tables. Next: Part 6 (Chapter 4C: active defense results, Kali findings, consolidated results; Chapter 5).*
