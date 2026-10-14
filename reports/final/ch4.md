# Chapter 4|IMPLEMENTATION & RESULT ANALYSIS

## 4.1 Result Analysis

This chapter reports the implementation and the final results against the objectives and targets of Table 9.50. The scored results come from the labelled data recorded on the testbed between 15 and 19 September 2026, re-analysed with the final code and configuration by the scripts in `reports/analysis/`; the one exception is Stage 7, which also uses a labelled session of 8 October 2026 recorded after those analyses were completed (Section 4.1.7); results taken from the development record are marked *[record]*. A last live session on 6 October 2026, with a separate non-allowlisted attack host, is reported in Section 4.1.11 but is not scored, because its attack runs were not recorded in the label table. The project was closed on 6 October 2026 with the hardware frozen: experiments that needed further hardware work or a mirrored switch port were not performed, and each is marked as such in the text instead of being estimated.

### 4.1.1 Evaluation plan and status

The evaluation has two parts. **Verification** confirms that each stage works as designed, in three tiers (synthetic frames, recorded replay and live operation); it is complete for all seven stages. **Final evaluation** measures the whole system against the targets, in eight experiments (Table 4.1). Four were completed in a form the recorded data allow (E1, E2, E3, E6), one in part (E5), and three were not performed because they needed hardware work or a network change that was ruled out when the hardware was frozen (E4, E7, E8).

Table 4.1: Final-evaluation experiments

| ID | Experiment | Objective | Method | Status |
|---|---|---|---|---|
| E1 | False-alarm baseline | O6 | 6–12 h unattended run (set aside); done instead: replay of 8.33 h of recorded non-attack frames through Stages 1–6 | Completed on recorded data (Section 4.1.4) |
| E2 | Low-rate injection (stealth gap) | O5 | Live writes once per second (not run); done instead: an offset of 0.5–5 times the tolerance added to one PLC-reported register of recorded frames and run through Stage 6 | Completed offline (Section 4.1.6) |
| E3 | Stealth-margin sweep | O5 | Ramp each register to several targets; compare predicted and observed detection times | Completed: 4 live ramps and the offline sweep |
| E4 | Remote attacker, visible traffic | O4 | Repeat the Kali attacks with the IDS laptop on a mirrored switch port | Not performed (no mirrored port) |
| E5 | Gateway on the real network | O8 | Before/after from the Kali laptop; latency on the real path under the write-flood rate | Partly done: before/after from Kali (18 September); 39 live rejections (6 October); latency on loopback only |
| E6 | Classifier generalisation | O7 | Leave-one-session-out evaluation over the recording days | Completed (Section 4.1.7); target not met |
| E7 | Physical desynchronisation | O4 | With the operator present: turn the shaft by hand while commanded off; restrain it while commanded on | Not performed; verified synthetically only |
| E8 | Speed-sensor scale | O2 | Compare reported RPM with a tachometer or strobe | Not performed (hardware frozen); stated as a limitation |

Before E1, five refinements found during verification were applied, so that the replay measures the final configuration: a 1.0 s post-edge grace for the voltage, current and temperature comparisons of Stage 6 (R1); Stage 6b's no-movement check applied to an ON command only (R2); a lower Stage 2 voltage floor of 2.0 V (R3); three consecutive ticks required for Stage 4's heartbeat-rate alert (R4); and a `skip` verdict from Stage 7 when a core sensor reading is missing (R5). Two changes from the last live session complete the set: the gateway lockdown engages only after an injection-class alert has held for three consecutive ticks, and one incident is written per burst of the same alert (same stage and type within 3 s).

### 4.1.2 Characterising the plant

Every physical threshold describes the behaviour of this particular motor and sensor set, so the first task was to characterise them. The recordings hold 299,779 non-attack frames (8.33 h at 10 Hz), with sensor data for 4.69 h and running-motor data for 326 s across 171 recorded coil edges (Table 4.2).

Table 4.2: Coverage of the recordings

| Date (2026) | Frames | Duration | With Arduino sensors | With PLC-mirror registers | Running, with sensors | Coil edges |
|---|---|---|---|---|---|---|
| 09-15 | 3,234 | 0.09 h | 0.07 h | none (no bridge) | 0 s | 0 |
| 09-17 | 17,273 | 0.48 h | 0.44 h | 0.09 h | 228 s | 8 |
| 09-18 | 157,066 | 4.36 h | 4.03 h | 4.20 h | 54 s | 94 |
| 09-19 | 122,206 | 3.39 h | 0.15 h | 3.39 h | 44 s | 69 |
| **Total** | **299,779** | **8.33 h** | **4.69 h** | **7.68 h** | **326 s** | **171** |

Table 4.3: Measured behaviour in the two plant states (median, 1st to 99th percentile)

| Quantity | Idle (coil off) | Running (coil on, incl. start-up) | Note |
|---|---|---|---|
| Motor-side voltage | 7.28 V (4.18–7.52) | 229.9 V (3.6–238.8) | Idle is the floating node of the load-side sensing |
| Current | 0.060 A (0.060–0.070) | 0.770 A (0.06–1.99) | Idle sits at the sensor's resolution floor |
| RPM (as reported) | 0 (0–7,733) | 16,101 (0–16,827) | Idle tail: coast-down frames and sensor latching |
| Temperature | 29.4 °C (26.9–36.1) | 31.1 °C (15.1–35.0) | 15.1 °C is a DHT11 misread caught by Stage 3 |
| Heartbeat rate | 51.1/s (42.1–58.4) | 51.3/s (42.1–59.0) | Nominal 50/s |
| Poll rate | 18/s (0–18) | 18/s (0–19) | Poller 10 Hz times two reads, plus the HMI |
| Write rate | 2/s (0–2) | 0 (0–2) | The FDIA bridge's own two writes per second |

From the four starts and seven stops with full sensor coverage (Figure 4.1), current exceeds 0.3 A within 0.11–0.60 s of a start (median 0.12 s), with an inrush of 1.99–2.15 A settling at 0.76–0.78 A; reported RPM passes 1,000 in 1.31–2.29 s and reaches 90 % of its final value in 3.01–3.73 s. On a stop from full speed the current falls below 0.3 A in 0.49–0.94 s, but RPM takes 7.78–8.32 s to fall below 1,000 (2.6–2.9 s from about 12,300–13,100 RPM). The electrical response is fast and the mechanical response slow and asymmetric, which is why Stage 6 uses a separate settling grace for each signal and each direction.

![Figure 4.1: Recorded motor start and stop transients (RPM and current, 10 Hz); dotted lines are the Stage 6 "on" thresholds](fig4_1_transients.png){13.5}

The heartbeat rate seen at the IDS has a median of 51/s against the PLC's nominal 50/s, with jitter from the poller's timing over WiFi; the calibrated band of 20–90/s contains 99.97 % of frames.

### 4.1.3 Network-level stages (Stages 1–5)

**Engineering challenges resolved.** Building a reliable recording path required seven issues to be found and fixed, each by inspecting the recorded output rather than from an error message: the pipeline closed its data file only on Ctrl+C and kept one file open for up to an hour (so crashes and hard kills lost recordings), the rates checked by Stage 3 were never computed, the file schema was inferred from the first batch, Stage 6b alerted when no speed data existed, the sniffer hid capture failures, and Stage 1 did not know the bridge's register writes (Annex C, F-01 to F-10). The three-valued verdict (`ok`, `alert`, `skip`) was decisive: a stage that silently evaluated nothing reported `skip` on every frame instead of a false "OK".

**Stage 1 (network policy)** was verified with eight synthetic packet cases and, on 17 September on the IDS laptop, against live traffic: a legitimate poll, a legitimate allowlisted write and two violating requests (a discrete-input read and an out-of-range register read) were classified correctly through to the Stage 1 alert *[record]*.

**Stages 2–4** were calibrated from the recordings, replacing initial placeholder bounds (Table 4.6). Two placeholders would have alerted on every legitimate running frame and every motor start, which shows why calibration from real data was required. Stage 3's temperature-rate check proved its value by catching a DHT11 misread (the sensor reporting exactly half the true value for a few readings), which lies inside the sensor's own valid range and can only be caught by a rate-of-change check.

Table 4.6: Calibration of Stages 2–4

| Parameter | Placeholder | Calibrated | Evidence |
|---|---|---|---|
| `rpm_max` | 3,000 | 20,000 | Running RPM 16,000–16,841 |
| `rpm_rate_max` | 4,000/s | 30,000/s | Transients −7,343 to +23,521 RPM/s |
| `temp_rate_max` | 5 | 4 °C/s | Steady −0.3 to +0.2 °C/s; tight enough to catch sensor misreads |
| Heartbeat-rate band | 30–70/s | 20–90/s | Observed 32.9–80.2/s |
| `tcp_syn_rate_max` | 20/s | 10/s | Peak 3/s |
| `write_rate_max` | 5/s | 5/s | Bridge baseline 2/s |

**Stage 5 (sequence and replay)** was refined in three steps as testing showed how legitimate clients behave. The first design, keyed on source, transaction ID and payload, was verified live (a crafted request replayed over one connection gave one poll, one duplicate and a `replay_duplicate_pdu` alert) but also flagged the IDS laptop's own poller, bridge and HMI, which each number their requests from 1 on their own connection. Keying on the TCP connection removed those false alerts, and a further rule restored detection of replays sent over fresh connections (the first request on a new connection whose transaction ID repeats an earlier one from another port). The machine-speed-toggle check (coil edges less than 1.0 s apart) is verified synthetically.

**Edge detection.** Comparison of the recorded edge flags with the raw coil state showed that edges computed inside the poller could be overwritten before the frame assembler sampled them, because the two run on separate 10 Hz timers. Edge detection now runs in the assembler, on one clock, and captures every transition (171 edges, 85 on and 86 off).

### 4.1.4 False-alarm behaviour (experiment E1)

Objective O6 requires at most one false incident per hour per stage over a 6–12 h unattended baseline. That baseline was not recorded; it was set aside when the project was closed. In its place, all 299,779 recorded non-attack frames (8.33 h at 10 Hz; every frame outside a labelled attack run, plus 2 s before and 15 s after it) were replayed through the final Stages 1–6, and consecutive alert frames less than 3 s apart were counted as one episode (`reports/analysis/chapter4_e1_episodes.py`).

The result is an **upper bound, not a clean false-alarm rate**. The recordings were made during development and contain unlabelled test activity (replay and flood tests, register injections, network probes, speed-sensor tests) that a correct detector should flag, but that the data label as normal. Table 4.7 gives, for each stage, the hours in which it evaluated frames (Stages 2 and 3 skip frames without Arduino data), the episodes before and after refinements R1–R5, the rate, and what the episodes were.

Table 4.7: Replay of the recordings through the final Stages 1–6 (experiment E1; upper bounds)

| Stage | Hours | Episodes before → now | Per hour (target ≤ 1) | What the episodes were |
|---|---|---|---|---|
| 1 Network policy | 8.33 | 8 → 8 | 0.96 | All malformed requests, in five minutes of deliberate network tests |
| 2 Threshold | 4.70 | 14 → 13 | 2.77 | 12 speed-sensor latches after rapid switching and 1 temperature misread (real sensor faults, correctly flagged); R3 removed the 2.92 V idle-voltage episode |
| 3 Rate of change | 4.31 | 9 → 9 | 2.09 | All DHT11 half-value misreads, correctly flagged |
| 4 Availability | 8.33 | 30 → 12 | 1.44 | 5 connection bursts during tests; 7 one-to-few-tick heartbeat excursions (0.84 per hour; R4 cut them from 25) |
| 5 Sequence and replay | 8.33 | 38 → 38 | 4.56 | 29 repeated-request and 9 rapid-toggle alerts, clustered in the replay and toggle test sessions |
| 6 Physics | 8.33 | 52 → 49 | 5.88 | 25 brief mirror-versus-sensor mismatches (motor edges, DHT11 misreads, register tests); 12 state mismatches (speed-sensor latch, or the motor circuit without mains); 11 `power_inconsistent` bursts (register-injection tests); 1 no-movement alert. R1 cut voltage-mismatch frames from 195 to 63 and current-mismatch frames from 31 to 22 |
| 7 ML (held-out normal frames) | 1.32 | n/a → 6 | 4.5 | Normal frames classified as replay, stealthy creep or injection (36 of 47,482 frames, 0.076 %); small sample |

**Reading the table.** The target of O6 is *not demonstrated*. Only Stage 1 is inside it, and only because its alerts fall in a single test. The causes that dominate Stages 2 and 3 are physical faults of the sensors, which the detectors rightly flagged and which cannot be removed in software with the hardware frozen. For Stages 5 and 6 the figures are inflated by unlabelled test activity. A clean unattended baseline is needed to say how many of the Stage 4–6 episodes are genuinely false; this is stated as a limitation in Chapter 5.

### 4.1.5 Physics validation (Stage 6)

**Verification.** Synthetic frames confirmed the four target cases (commanded on with nothing moving; commanded off but running; shaft turned by hand while off; an instantaneous replayed value that reproduces no spin-up curve) and silence during legitimate starts and stops. Recorded running data produced no false alerts. Live testing at 10 Hz then showed that one spin-up's settling tail ran past the initial 4.0 s grace, producing two alert ticks at 4.17 s and 4.28 s; the grace was widened to 6.0 s and re-verified with zero alerts across three independent motor cycles (1,987 frames), and the 15 s coast-down grace was verified live *[record]*. This is the value of live testing: neither synthetic nor recorded data could have revealed it.

Table 4.9: Stage 6 parameters

| Parameter | Value | Basis |
|---|---|---|
| Current settling grace | 1.5 s | Current settles in under 1 s |
| RPM settling grace, after a start | 6.0 s | Verified live |
| RPM settling grace, after a stop | 15.0 s | Coast-down about 8 s; verified live |
| "On" thresholds | 0.3 A; 1,000 RPM | Between idle and running values |
| Movement floor (6b) | 2,500 RPM/s | Jitter up to 1,188; transients above 10,000 |
| Mirror freshness limit | 5.0 s | Bridge writes at 2 Hz |
| Edge grace for voltage, current and temperature mirror comparisons (R1) | 1.0 s | Mirror lag 0.11–0.60 s (median 0.43 s) |
| FDIA tolerances | 10 V or 10 %; 0.15 A or 15 %; 300 RPM or 5 %; 2.5 °C; 3 W or 8 % | Design values; swept offline in Table 4.12 and against four live ramps |

**A real "commanded on, nothing happened" event.** On the morning of 19 September the coil was commanded on for about 45 s while the current stayed at 0.06 A, the speed at 0 and the voltage at its idle level, consistent with the motor circuit having no mains supply. Stage 6 flagged the inconsistency: the network reported "on" while the plant was not running. This is exactly the class of event the physics stage exists to detect, whatever its cause.

**Mirror lag at motor edges (refinement R1).** The PLC-reported copy of each reading travels from the Arduino through the bridge (2 Hz), the PLC and the poller, so at a start or stop it lags the direct reading by 0.11–0.60 s (median 0.43 s, eight clean edges; Figure 4.3). During that interval the voltage and current comparisons of Stage 6e see a brief mismatch of 2–6 frames. RPM already has a settling grace; R1 applies a similar grace of 1.0 s (`fdia_edge_grace_s`) to voltage, current and temperature. This matters for the active-defense layer, because a Stage 6 injection alert latches the gateway lockdown. With R1 applied the replay of all recordings shows the voltage-mismatch frames falling from 195 to 63 and the current-mismatch frames from 31 to 22, and the lockdown now also needs the alert to hold for three consecutive ticks. The price is a one-second window after each coil edge in which a voltage, current or temperature injection is not compared; it is accepted because a legitimate edge produces the same mismatch.

![Figure 4.3: Voltage and current at a coil edge: direct sensor against the PLC-reported copy, with the Stage 6e tolerance band](fig4_3_mirror_lag.png){14}

### 4.1.6 False-data injection detection and stealth margin (experiments E2, E3)

The FDIA bridge writes all five mirror registers in one batched request twice a second, which keeps its own traffic well under Stage 4's write ceiling. The first live check involved no motor: with the plant stopped, 250 V was written to the voltage register over Modbus. Stage 6 raised `power_inconsistent` at confidence 1.0 on five consecutive ticks, because the reported power (0.4 W) no longer matched the reported voltage times current (15.0 W), and the alert cleared when the bridge's next cycle restored the true value *[record]*. Across the whole database, all 446 `power_inconsistent` incidents correspond to injected values, and the check never fired on an ordinary reading in 8.3 hours: it is specific.

Table 4.10: Detection of the injection attacks (live verdicts)

| Attack | Runs | Detected by Stage 6 | Stage 6 first alert | Also flagged by Stage 4 |
|---|---|---|---|---|
| `fdia_inject` (voltage, current, RPM, temperature; held 2–6 s) | 17 | **16** | 0.12–0.40 s (median 0.20 s) | 15 |
| `stealthy_creep` (10 s ramps) | 4 | **4** | 1.13–4.43 s | 4 |

Target O4 (at least 95 % of injections beyond the tolerance detected, under 1 s) is met: the one undetected run wrote 0.0 A against a true 0.06 A, inside the 0.15 A tolerance.

**Stealth margin (E3).** For a register ramped from its true value to a target, the first alert should occur when the deviation leaves the tolerance band. Predicted and observed detection times agree within about 0.6 s for all four registers (Table 4.11), which confirms that the stealth margin of Stage 6e for each quantity is its tolerance: about 10 V, 0.15 A, 300 RPM and 2.5 °C.

Table 4.11: Stealth margin: predicted against observed first alert (stealthy_creep)

| Register (ramp over 10 s) | Tolerance | Predicted | Observed |
|---|---|---|---|
| Voltage to 30 V | 10 V | about 4.3 s | 4.43 s |
| Current to 1.0 A | 0.15 A | about 1.6 s | 1.83 s |
| RPM to 3,000 | 300 | about 1.0 s | 1.13 s |
| Temperature to 45 °C | 2.5 °C | about 1.6 s | 2.23 s |

**Isolating the physics stage (E2).** The injection scripts rewrite the register 5–10 times a second, so Stage 4's write-rate check also fired in most runs. Objective O5 requires showing that an injection quiet on the network is caught by Stage 6 alone. A live injector writing once per second adds one write to the bridge's two, giving 3 writes/s against Stage 4's ceiling of 5, and from an allowlisted host Stage 1 has no reason to alert. The live experiment was not run. In its place the condition was reproduced offline (`reports/analysis/chapter4e_injection_sweep.py`): in recorded frames with fresh mirror registers, a constant offset was added to one PLC-reported register for 5 s and the real Stage 6 was run over the window. Network features are untouched, so Stages 1–5 see nothing by construction. There were 30 idle windows and 8 running windows (from 7 s after a motor start); windows in which Stage 6 already alerted on the unmodified frames (2 of 10 running candidates) were excluded, so every alert below is caused by the injection.

Table 4.12: Offline low-rate injection sweep (windows with a Stage 6 alert out of windows tested; offset in multiples of the tolerance floor)

| State and register | True value (median) | Effective tolerance | 0.5 × | 1 × | 2 × | 5 × |
|---|---|---|---|---|---|---|
| Idle, voltage (floor 10 V) | 7.3 V | 10 V | 0/30 | 29/30 | 30/30 | 30/30 |
| Idle, current (floor 0.15 A) | 0.06 A | 0.15 A | 0/30 | 6/30 | 30/30 | 30/30 |
| Idle, RPM (floor 300) | 0 | 300 | 0/30 | 0/30 | 30/30 | 30/30 |
| Idle, temperature (floor 2.5 °C) | 29.6 °C | 2.5 °C | 0/30 | 6/30 | 30/30 | 30/30 |
| Running, voltage | 231.8 V | 23.2 V | 0/8 | 1/8 | 8/8 | 8/8 |
| Running, current | 0.77 A | 0.15 A | 8/8 | 8/8 | 8/8 | 8/8 |
| Running, RPM | 16,190 | 810 | 1/8 | 8/8 | 8/8 | 8/8 |
| Running, temperature | 30.4 °C | 2.5 °C | 0/8 | 7/8 | 8/8 | 8/8 |

Detected windows alerted at once (median 0.0 s; borderline cases took 1–3.8 s). Three results follow. First, **below the tolerance almost nothing is detected**: when idle, no register alerts at half the floor (0/30 in each), and at twice the floor every window alerts. This confirms the stealth margin over a range of offsets, not only from the four ramps of Table 4.11. Second, **the margin depends on the plant state**: the relative tolerance makes the running voltage margin 23 V against 10 V idle. Third, **the electrical identity of 6c narrows the margin when the motor runs**: at 232 V a current offset of 0.075 A changes the implied power by 17 W, more than the 14 W allowed, so the current register is protected well below its 0.15 A tolerance, and a 20 V voltage offset is caught by the same identity although it is below the 23 V tolerance. For RPM the ordinary difference between the bridge's copy and the direct reading is already several hundred RPM when running (16,387 reported against 15,805 measured), so a 300 RPM offset pushes some frames past the tolerance. Two limits apply: the offset is held for 5 s, whereas a once-per-second writer in a 2 Hz bridge cycle holds it about half the time (detection time rises by at most about 1 s); and the sweep is an offline injection into recorded frames, not a live attack.

### 4.1.7 Machine-learning classifier (Stage 7)

**Building the dataset.** Five data-preparation steps determined the quality of the classifier more than any model setting. Frames are labelled by joining their timestamps to the recorded attack-run windows, which works for attacks launched from another machine. Frames with a missing sensor reading are dropped rather than filled with zero, because a fabricated zero looks exactly like a false-data injection (before this was done, accuracy was 0.25). For burst attacks (replay, scans), only frames with per-tick evidence are labelled as attack. The Stage 1–6 verdict features are recomputed by replaying the current detectors over the recorded frames, not read from the verdicts logged live on the day: a since-fixed Stage 6 fault had logged 2,494 spurious alerts that taught the model "Stage 6 alert means attack", and the logged flag counted skipped verdicts as alerts, unlike the live Stage 7. And two classes, `unauthorized_write` and `dos_write_flood`, are left out of training, because from an allowlisted host they are indistinguishable from normal operation; these are handled by the gateway's source policy instead.

The classifier uses every labelled frame: the recordings of 15 to 19 September and a session of 8 October 2026 in which the attacks were launched from the separate Kali laptop and labelled afterwards. That last session was recorded and labelled after the Stage 1–6 analyses of this chapter were completed, so those analyses still end on 19 September; it is used here for Stage 7 only. It adds 8 `fdia_inject`, 5 `stealthy_creep` and 1 `replay` runs, which are the data that matter most for the classes that were weakest before (Table 4.13).

Table 4.13: Labelled runs used for the classifier

| Label | Runs | Median run length | Trained on |
|---|---|---|---|
| `recon_scan` | 11 | 1.2 s | Yes |
| `replay` | 20 | 3.4 s | Yes |
| `fdia_inject` | 25 (8 from Kali on 8 October) | 4.1 s | Yes |
| `stealthy_creep` | 9 (5 from Kali on 8 October) | 10.3 s | Yes |
| `dos_read_flood` | 5 | 8.0 s | Yes |
| `dos_conn_flood` | 5 | 6.1 s | Yes |
| `unauthorized_write` | 6 (5 from Kali) | 5.0 s | No (gateway Rule A) |
| `dos_write_flood` | 6 (5 from Kali) | 7.2 s | No (gateway Rule A) |

**Split and tuning.** Each class's own timeline was split 70/30 chronologically (153,452 training and 65,769 test frames), because adjacent frames of one attack are highly correlated and a random split would inflate the scores. The deployed model is an `ExtraTreesClassifier` (200 trees, balanced class weights) over 40 features: 24 raw signals, the 12 verdict features of Stages 1–6 and four rolling-spread features of the PLC-reported registers. Regularisation had a large effect and its best value depends on the data. With `min_samples_leaf` = 1, 8, 25, 50, 100, 150 and 200 the macro-F1 was 0.38, 0.65, 0.62, 0.68, 0.69, 0.71 and 0.70, and the recall on normal frames was 0.61, 0.64, 0.94, 0.995, 0.996, 0.997 and 0.997. At a leaf size of 8 or less, more than a third of the normal frames are classified as attacks on this dataset, so 100 was chosen: inside the plateau of 50 to 200 rather than at its edge (150 scored slightly higher, 0.71, a small difference). On the 15 to 19 September data alone the best value was 8 (macro-F1 0.91); the 8 October session moved the optimum, which is why the value must be swept again whenever the data change.

Table 4.15: Stage 7 hold-out results

| Class | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| normal | 1.00 | 1.00 | 1.00 | 64,680 |
| recon_scan | 0.61 | 1.00 | 0.76 | 41 |
| replay | 0.72 | 1.00 | 0.84 | 193 |
| fdia_inject | 0.00 | 0.00 | 0.00 | 278 |
| stealthy_creep | 0.44 | 0.73 | 0.55 | 356 |
| dos_read_flood | 1.00 | 0.82 | 0.90 | 125 |
| dos_conn_flood | 0.86 | 0.70 | 0.77 | 96 |
| **Accuracy 0.990; macro-F1 0.687** | | | | 65,769 |

The macro-F1 of 0.687 does not meet the hold-out target of O7 (0.85). Macro-F1 is the fair summary, because normal frames are 98.3 % of the test set and accuracy is therefore high whatever the attack classes do. Of the normal test frames, 241 of 64,680 (0.37 %) were classified as attacks, in 31 separate episodes over 2.0 h of held-out normal operation (about 15 per hour). The scan, replay and flood classes are found (recall 0.70 to 1.00) but their precision is mixed, mostly because some normal frames are labelled as `stealthy_creep` (132), `replay` (70) or `recon_scan` (26). The failure is `fdia_inject`: none of its 278 test frames is recognised, 203 of them being called `stealthy_creep`. The test frames of a class are the last 30 % of its timeline, which for the injection classes falls in the 8 October session, whose injections use registers and values (current, temperature, a voltage overflow value) that the earlier sessions never injected, so the model has no example of them. On the 15 to 19 September data alone, with the same settings, the macro-F1 was 0.87 and `fdia_inject` was found at precision and recall 0.81; the drop is therefore a lack of variety in the injections, not a change in the model.

**What the model relies on.** The most important features are the verdicts and counters of the network stages (Stage 5 confidence 0.143 and alert 0.135, Stage 1 alert 0.072, duplicate packets 0.070). Table 4.16 shows what each group of features contributes.

Table 4.16: Feature-group ablation of Stage 7

| Features | Macro-F1 | Notable effect |
|---|---|---|
| All 40 | **0.687** | |
| Without Stage 6 verdicts | 0.598 | `stealthy_creep` recall 0.73 to 0.00 |
| Without PLC-reported values | 0.682 | little change; `stealthy_creep` precision stays 0.44 |
| Without Stage 6 and PLC-reported values | 0.602 | `stealthy_creep` recall 0.10; normal recall 0.90 |
| Without network features | 0.640 | `dos_read_flood` recall 0.82 to 0.45; `recon_scan` precision 0.61 to 0.54 |
| Without the 12 verdict features | 0.658 | normal recall falls to 0.73 (accuracy 0.725) |
| Verdict features only | 0.588 | `fdia_inject` still 0.00 |

The classifier therefore does combine the evidence of the stages: the Stage 6 verdicts are what lets it recognise the slow ramp of `stealthy_creep`, the network features carry the floods and scans, and without the verdicts it misreads a quarter of the normal frames (the macro-F1 hides this, because it is dominated by the small classes).

**Live operation.** Earlier versions of the classifier ran live from 18 September and raised alerts on 0.04 % of normal frames with full sensor data (57 of 143,799 on 18 September); refinement R5 makes it return `skip` when a sensor reading is missing, as the other stages do. After the final retraining, its predictions on 20,000 recorded frames were identical when computed by the live detector and by the offline code, which confirms that the deployed model sees the same features as the one evaluated here. Its false-alert rate on a new day is measured next.

**Generalisation to unseen sessions (E6).** A session is one recording day. For each day with usable data, the classifier was trained on the other days with the deployed settings and tested on that day (`reports/analysis/chapter4d_loso.py`). Attacks exist on 17 and 18 September and on 8 October; 19 September holds normal data only (its attacks fall in data without Arduino readings, which the dataset builder drops), and 15 and 16 September hold normal data only as well. The folds are therefore few and uneven (Table 4.17).

Table 4.17: Classifier generalisation (experiment E6)

| Evaluation | Train rows | Test rows | Target | Macro-F1 | Normal false-alert rate |
|---|---|---|---|---|---|
| Chronological hold-out (same sessions) | 153,452 | 65,769 | ≥ 0.85 | **0.687** | 0.37 % (241 of 64,680) |
| Leave out 17 September | 210,299 | 8,922 | ≥ 0.80 | 0.305 | 31.8 % (2,141 of 6,739) |
| Leave out 18 September | 72,807 | 146,414 | ≥ 0.80 | 0.559 | 0.80 % (1,170 of 146,148) |
| Leave out 8 October | 160,722 | 58,499 | ≥ 0.80 | 0.330 | 0.16 % (90 of 57,327) |
| Leave out 19 September (normal frames only) | n/a | 5,386 | n/a | not defined | 1.10 % (59 of 5,386) |

**Neither target of O7 is met.** The macro-F1 is 0.687 on the hold-out and 0.31, 0.56 and 0.33 on the three unseen days, against targets of 0.85 and 0.80. The folds show where the weakness lies. On 8 October the model, trained on the earlier days, recognises none of the injections (`fdia_inject` and `stealthy_creep` recall 0.00), although it keeps the normal false-alert rate at 0.16 %. On 17 September, trained mainly on the long 18 September recording and the 8 October session, it misclassifies 32 % of that day's normal frames, and the small `recon_scan` and `dos_conn_flood` classes are lost. On 18 September most classes are found (`replay` recall 1.00, `fdia_inject` 0.71) at low precision. In each case the held-out day contains attack parameters that the other days do not, and with only three days of attacks the classifier has no way to learn them. The scores therefore describe how well these particular recordings were covered, not how Stage 7 will behave on a new attack. Stage 7 is accordingly the least trustworthy stage, and its alerts should be read as corroboration of the deterministic stages and the gateway. It left shadow mode on 18 September on the strength of an earlier, within-session hold-out; this residual risk is stated in Chapter 5.

**More injection data, and the recall/false-alarm trade (experiment E9).** The hold-out weakness above is that the model never saw the held-out day's injection parameters. To test whether that is a data problem, a varied FDIA campaign was recorded on 14 October from the Kali host (74 `fdia_inject`, 24 `stealthy_creep` and 12 `replay` runs, covering all five mirror registers at three magnitudes each). Adding it naively made the model worse, not better: the normal false-alarm rate rose from 0.40 % to 6–13 %, because the small-magnitude injections land within the Stage 6 tolerance and are indistinguishable from normal at the tick level, so labelling their whole window as attack teaches the classifier to fire on ordinary sensor jitter. Two corrections fix this: an evidence gate that keeps a frame's `fdia_inject` label only when the injected register actually deviates beyond tolerance (the same principle as the replay burst gate of Section 4.1.7), and a re-swept `min_samples_leaf` of 200 for the larger dataset. With both, the chronological hold-out `fdia_inject` recall rises from 0.00 to 0.74 and the macro-F1 from 0.687 to 0.734, at the cost of the normal false-alarm rate rising to 3.85 % (Table 4.18). This is a genuine trade, not a free gain: the classifier can be made to detect false-data injection, but only by accepting more false alarms. The deployed model is therefore left as it is (quiet, but blind to unseen injections), and this result is reported as evidence of what more data does rather than as a new deployed model. The deterministic Stage 6 and the gateway remain the primary FDIA defence; Stage 7 is corroboration. The finding is reproduced by `reports/analysis/chapter4f_campaign_fdia.py`.

Table 4.18: The 14 October FDIA campaign (chronological hold-out; evaluation only, not the deployed model)

| Model | Training data | `fdia_inject` recall | Macro-F1 | Normal false-alarm |
|---|---|---|---|---|
| Deployed | 15–19 Sep + 8 Oct | 0.00 | 0.687 | 0.40 % |
| + 14 Oct, naive labelling | above + 14 Oct | 0.15 | 0.688 | 6.34 % |
| + 14 Oct, evidence-gated, `min_samples_leaf` 200 | above + 14 Oct | 0.74 | 0.734 | 3.85 % |

### 4.1.8 Active defense

**Before and after.** On 18 September each of the five live attacks was run twice against the real PLC from a non-allowlisted source, with the gateway switch OFF and then ON *[record]* (Table 4.18). Two results were checked against independent evidence: the voltage register held its true value throughout the blocked injection, and a rejected write was followed by a successful read from the same source.

Table 4.18: Before and after

| Attack | Switch OFF | Switch ON |
|---|---|---|
| `unauthorized_write` | Motor switches | Rejected with a Modbus exception; the coil never changes |
| `dos_write_flood` | Rapid cycling reaches the PLC | Every write rejected |
| `replay` | All five resends succeed | First request passes; every exact repeat rejected |
| `fdia_inject` | Reported value jumps to the fake | Register held at its true value |
| `stealthy_creep` | Value drifts to the target | Every step rejected |

**Reproducible tests.** A hardware-free test harness (`chapter4c_gateway_tests.py`) confirms the gateway's decision logic in all 24 rule cases (OFF passes everything; ON rejects non-allowlisted reads and writes, writes under lockdown and exact or cross-connection replays, and passes allowlisted traffic) and the lockdown controller in all 12 cases (latching on injection-class alerts only when they hold for three consecutive ticks, never on a single-tick blip or on sensor-glitch alerts). Real Modbus clients through a live gateway saw writes reach the PLC with the switch OFF and rejected with exception code 10 with it ON. The latency target (under 5 ms added per request on the real network) was not measured on the real path, because that measurement needed the rig after the hardware was frozen; the loopback figures of Table 4.19 (0.6 ms added, 3,000 sequential reads) are the only latency evidence, and WiFi round trips will dominate on the real path. Use also led to four usability improvements: OFF is now a true passthrough even when a lockdown is latched, the dashboard switch sets rather than flips the state, rejections carry a distinct exception code, and the dashboard shows the address of the gateway it controls.

Table 4.19: Gateway latency

| Path | Median | 95th percentile | Target |
|---|---|---|---|
| Loopback, direct | 0.068 ms | 0.151 ms | |
| Loopback, through the gateway (switch ON) | 0.703 ms | 1.543 ms | Added 0.63 ms (median) |
| Real network, direct and through the gateway (E5) | not measured | not measured | Added < 5 ms: not demonstrated on the real path |

### 4.1.9 Attacks from the Kali laptop

Running the attack suite from the Kali laptop showed how network topology shapes what a passive sniffer can see. Under VirtualBox NAT, scans, replays and floods appeared in the sniffer's counts and triggered Stages 1, 4 and 5. With bridged networking, the same attacks produced no sniffer signal, because on WiFi, traffic between two other stations is not delivered to a third listener unless the access point mirrors it; the identical replay run from the IDS laptop itself was detected immediately *[record]*. Attacks that reach the detectors through the PLC's own state, rather than the sniffer, were unaffected (Table 4.20): in every Kali write run the plant was switched and the poller-fed stages (5, 6 and 7) reacted.

Table 4.20: Write attacks, same laptop against Kali

| Runs | Source | Coil edges seen by the poller | Peak write rate seen by the sniffer | Stages alerting |
|---|---|---|---|---|
| `dos_write_flood` (1) | IDS laptop | 14 | 7/s | 4, 5, 6, 7 |
| `unauthorized_write` (1) | IDS laptop | 4 | 3/s | 6, 7 |
| `dos_write_flood` (5) | Kali | 16–118 | 2/s (bridge only) | 5, 6, 7 |
| `unauthorized_write` (5) | Kali | 2–10 | 2/s | 6, or 5, 6, 7 |

This finding shapes the design: detection based on the PLC's state and the physical sensors works for a remote attacker regardless of topology, and a deployed sniffer needs a mirrored (SPAN) switch port or network tap. Experiment E4 would repeat the Kali attacks with the IDS laptop on a mirrored port. It was **not performed**, because no switch with a mirror port was available and the network was not changed when the project was closed. The evidence available for a remote attacker is therefore limited to the runs above.

In short: a remote `unauthorized_write` or `dos_write_flood` is still detected without sniffer visibility, by Stages 5 to 7 through the coil edges it causes (and blocked by gateway Rule A), but a remote replay, scan or flood is seen only if the traffic is visible, so Stages 1, 4 and 5 would need the mirrored port. Value-corrupting and actuating attacks do not depend on it.

### 4.1.10 Consolidated detection results

For each of the 73 labelled attack runs, the verdicts logged live during the run were checked (Table 4.22, Figure 9.2). A stage alerting in a window is not always a detection of that attack (for example, speed-sensor latching during some scans), so Table 4.23 lists the credible detection by each attack's primary evidence.

Table 4.22: Runs in which each stage raised at least one alert

| Attack | Runs | S1 | S2 | S3 | S4 | S5 | S6 | S7 |
|---|---|---|---|---|---|---|---|---|
| recon_scan | 11 | **11** | 1 | 0 | 1 | 3 | 6* | 7 |
| dos_read_flood | 5 | 0 | 0 | 0 | **5** | 5 | 0 | 1 |
| dos_conn_flood | 5 | 0 | 0 | 0 | **5** | 4 | 0 | 1 |
| replay | 19 | 0 | 0 | 0 | 12 | **18** | 7* | 15 |
| fdia_inject | 17 | 0 | 0 | 0 | 15 | 1 | **16** | 6 |
| stealthy_creep | 4 | 0 | 0 | 0 | 4 | 0 | **4** | 0 |
| unauthorized_write | 6 | 0 | 0 | 0 | 0 | 3 | 6† | 4 |
| dos_write_flood | 6 | 0 | 0 | 1 | 1 | **6** | 6† | 6 |

Bold: the design's primary stage. \* coincident sensor alerts. † alerts at the motor edges the writes caused (mirror lag, R1).

![Figure 9.2: Detection matrix: runs in which each stage raised at least one alert, by attack (number of runs in brackets)](fig4_5_detection.png){15}

Table 4.23: Credible detection by primary evidence

| Attack | Credible detection | Latency |
|---|---|---|
| recon_scan, dos_read_flood, dos_conn_flood | 11/11, 5/5, 5/5 | Within about 1 s |
| replay | 18/19 (Stage 5) | Median 0.11 s |
| fdia_inject, stealthy_creep | 16/17, 4/4 (Stage 6) | Median 0.20 s; 1.1–4.4 s (tolerance-limited) |
| dos_write_flood | 6/6 (Stage 5, rapid toggling; Stage 4 on the same laptop) | About 0.8 s |
| unauthorized_write | 3/6 (Stage 5, when faster than 1 s); all blocked by gateway Rule A | About 1.7 s |

In total, 68 of the 73 runs were credibly detected. Volumetric and structural attacks are caught by the network stages, value-corrupting attacks by the physical stage independently of the network path, and the one attack that no detector can prove (a slow, valid-looking command) is stopped by the gateway's source policy. The three layers are complementary, which is the central design argument of the project.

### 4.1.11 Final live session with a separate attack host (6 October 2026)

The last session ran the full system for about 50 minutes (15:03 to 15:53) with the attack suite launched from a second laptop that is not on the allowlist. **It is not scored.** The attack scripts ran on the attack laptop, which holds no copy of the label table, so no attack-run windows were recorded; the session's frames read `normal` in the recordings and are therefore excluded from every table above (all use data to 19 September) and from the training data of Stage 7. What the session provides is the incident log.

The gateway log is direct evidence, because the gateway sees the source of every request. Whenever the switch was ON (five bursts between 15:30 and 15:38) it rejected requests from one non-allowlisted address (100.99.140.94), and none of the 39 reached the PLC: 20 coil writes (FC5) and 13 register writes (FC6), rejected as `unauthorized_write_rejected`, and 6 reads (FC1, FC3), rejected as `unauthorized_source_rejected`.

Each class of attack produced the alert type designed for it. Stage 6 logged 113 `fdia_temp_mismatch` incidents between 15:03 and 15:34, while the temperature register was driven from 0 to about 49.6 °C and the real sensor stayed at 27.4–27.5 °C; at 15:33 the power identity was broken (22 `power_inconsistent` incidents), the signature of a corrupted register; Stage 5 logged 39 repeated-request and 13 rapid-toggle incidents; and Stage 4 logged 150 `write_flood` incidents (15:33–15:36). Because the runs are unlabelled, these counts say nothing about detection rates.

**A false alarm found in the session.** At 15:23:19 the direct current reading jumped to 6.00 A for about 0.5 s with the motor commanded off and then returned to 0.06 A: a current-sensor glitch, since an attacker cannot reach the serial link. Stages 2 and 6 rightly flagged it. The bridge had copied the spike into the PLC register, so for two further ticks the PLC copy read 6.00 A while the sensor had returned to 0.06 A, which Stage 6e reported as `fdia_current_mismatch`; that alert latched the gateway lockdown. This is the mirror-lag failure anticipated in Section 4.1.5. The lockdown now requires an injection-class alert to hold for three consecutive ticks, which a two-tick mismatch does not meet; two cases in the test harness of Section 4.1.8 confirm it.

### 4.1.12 Results against the objectives

Table 4.26: Final status of each objective

| No. | Target | Result | Status |
|---|---|---|---|
| O1 | Motor switched only by a Modbus coil write | Verified end to end | Achieved |
| O2 | Independent sensing at ≥ 5 Hz, no network path | Four sensors at about 5 Hz over USB-serial. The absolute RPM scale is unverified (second magnet added, `SLOTS_PER_REV` unchanged; measured 16,000–16,800 RPM) | Achieved for rate and independence; speed scale a stated limitation |
| O3 | Seven stages live at 10 Hz, all verdicts logged | Running since 18 September; 2.4 million verdicts logged | Achieved |
| O4 | Every class detected; latency < 1 s; ≥ 95 % of injections beyond tolerance | 68 of 73 runs; 0.11–0.8 s for most classes; 16 of 16 injections beyond the tolerance. Physical desynchronisation verified synthetically only; replays, scans and floods from a remote host need a mirrored port | Achieved on the local network; two cases not demonstrated live |
| O5 | Low-rate injection caught by Stage 6 alone; margin = tolerance | Margin = tolerance confirmed by 4 live ramps and an offline sweep of 38 windows (Table 4.12); the quiet injection was reproduced offline, not live | Achieved offline; live low-rate injection not run |
| O6 | ≤ 1 false incident per hour per stage over a 6–12 h baseline | No clean baseline recorded. Replay upper bounds 0.96–5.88 per hour per stage; only Stage 1 is inside the target (Table 4.7) | Not demonstrated |
| O7 | Macro-F1 ≥ 0.85 hold-out; ≥ 0.80 unseen sessions | 0.687 on the hold-out (0.87 on the 15–19 September data alone); 0.31, 0.56 and 0.33 on three unseen days | Not met on either target |
| O8 | Blocks non-allowlisted writes and replays; lockdown; < 5 ms added | 24 of 24 rule cases and 12 of 12 lockdown cases pass; 39 of 39 requests from a separate host rejected live; 0.6 ms added on loopback | Achieved in tests; latency on the real path not measured |

## 4.2 Advantages of the Proposed System

- **Physical grounding.** The plant does not respond to a lie: injected values are caught in 0.12–0.40 s, a single corrupted register breaks the electrical identity, and a real "commanded on, not running" event was flagged.
- **A known stealth margin.** The physics stage's sensitivity is set by its tolerances, so it can be tightened deliberately.
- **Independence from network visibility.** Stage 6 reads the PLC's state and the sensors, so it works for a remote attacker whose traffic the sniffer cannot see.
- **Detection and enforcement together.** The gateway stops the attack no detector can prove, rejects replays and freezes writes after a physics alarm, for under 1 ms on loopback.
- **Transparent and reproducible.** Every verdict is logged, every threshold cites its data, and every result in this chapter can be regenerated by a script.
- **Low cost.** Commodity parts and open-source software; reproducible in a teaching laboratory.
