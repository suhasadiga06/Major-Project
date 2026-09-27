# Chapter 4|IMPLEMENTATION & RESULT ANALYSIS

## 4.1 Result Analysis

Evidence in this chapter is of three kinds: results reproducible from the recorded data by scripts in `reports/analysis/` (unmarked), results taken from the project's development record (marked *[record]*), and inferences (marked *[inference]*). The implementation phase took five days (2026-09-15 to 2026-09-19) after a design day on 2026-09-03, and the dataset was recorded in the same sessions in which the software was being written and repaired; that shapes how several results must be read.

Table 9.7: Development timeline (repository history)

| Date (2026) | Milestone |
|---|---|
| 08-15, 09-03 | Repository created; OpenPLC target and detection design written; repository scaffold, configuration, storage and pipeline backbone |
| 09-15 | HMI; Arduino collector, sniffer and first attack scripts; sniffer adapter corrected to Ethernet |
| 09-16 | Stages 2, 3 and 4; IDS dashboard; documentation corrected for the unbuilt snubber |
| 09-17 | Sniffer live-verified; Stages 2–4 calibrated; Stages 5 and 6 and the FDIA bridge built and live-verified; edge detection moved to the assembler |
| 09-18 | Stage 7 trained; Kali runs; Security Gateway and lockdown; Kali networking finding; Stage 7 taken out of shadow mode |
| 09-19 | Replay detection reworked; Stage 6 fixed for missing sensors; gateway toggle semantics; `ids.netfix` |

### 4.1.1 Characterising the plant

The non-attack recordings hold 299,779 frames (8.33 h at 10 Hz). Sensor data cover 4.69 h, PLC-mirror data 7.68 h and **running-motor data only 326 s (5.4 minutes)**, in 171 recorded coil edges; on 2026-09-19 the Arduino was on another laptop for most of the day. Table 2.5 gives the measured envelope. From the four starts and seven stops with full sensor coverage, clean baselines and no other edge in the window (Figure 4.1), current crosses 0.3 A within 0.11–0.60 s of a start with an inrush of about 2 A and settles at 0.77 A; reported RPM passes 1,000 in 1.3–2.3 s and reaches 90 % of its final value in 3.0–3.7 s; and on a stop from full speed, current is gone in under a second but RPM takes about 8 s to fall below 1,000. Two consequences follow. The electrical response is fast and the mechanical one slow and asymmetric, which is why Stage 6 needs separate grace periods per signal and direction. And reported RPM is a staircase, because it is a one-second pulse count median-filtered over three windows.

Table 9.8: Coverage of the non-attack recordings

| Date (2026) | Frames | Duration | With Arduino sensors | With PLC-mirror registers | Running, with sensors | Coil edges |
|---|---|---|---|---|---|---|
| 09-15 | 3,234 | 0.09 h | 0.07 h | none (no bridge) | 0 s | 0 |
| 09-17 | 17,273 | 0.48 h | 0.44 h | 0.09 h | 228 s | 8 |
| 09-18 | 157,066 | 4.36 h | 4.03 h | 4.20 h | 54 s | 94 |
| 09-19 | 122,206 | 3.39 h | 0.15 h | 3.39 h | 44 s | 69 |
| **Total** | **299,779** | **8.33 h** | **4.69 h** | **7.68 h** | **326 s** | **171** |

Table 9.9: Measured behaviour in the two plant states (median, 1st to 99th percentile)

| Quantity | Idle (coil off) | Running (coil on, incl. start-up) | Note |
|---|---|---|---|
| Motor-side voltage | 7.28 V (4.18–7.52) | 229.9 V (3.6–238.8) | Idle is the floating node; the running low tail is "on" with no mains |
| Current | 0.060 A (0.060–0.070) | 0.770 A (0.06–1.99) | Idle sits at the sensor's resolution floor |
| RPM (as reported) | 0 (0–7,733) | 16,101 (0–16,827) | Idle tail: latched RPM and coast-down frames |
| Temperature | 29.4 °C (26.9–36.1) | 31.1 °C (15.1–35.0) | 15.1 °C is the DHT11 half-value misread |
| Heartbeat rate | 51.1/s (42.1–58.4) | 51.3/s (42.1–59.0) | Nominal 50/s |
| Poll rate | 18/s (0–18) | 18/s (0–19) | Poller 10 Hz times two reads, plus the HMI |
| Concurrent TCP connections | 4 (0–4) | 2 (0–4) | |
| Write rate | 2/s (0–2) | 0 (0–2) | **The bridge's own two writes per second** |

![Figure 4.1: Recorded motor start and stop transients (RPM and current, 10 Hz); dotted lines are the Stage 6 "on" thresholds](fig4_1_transients.png){13.5}

Table 9.10: Start and stop transients (4 starts, 7 stops)

| Measure | Value |
|---|---|
| Start: time until current exceeds 0.3 A | 0.11–0.60 s (median 0.12 s) |
| Start: inrush and steady current | 1.99–2.15 A; 0.76–0.78 A |
| Start: time until RPM exceeds 1,000 | 1.31–2.29 s (median 1.64 s) |
| Start: time to 90 % of final RPM | 3.01–3.73 s (median 3.48 s) |
| Stop: time until current falls below 0.3 A | 0.49–0.94 s (median 0.71 s) |
| Stop: time until RPM falls below 1,000 | 7.78–8.32 s from about 16,700 RPM (five stops); 2.6–2.9 s from about 12,300–13,100 RPM (two stops) |

The heartbeat rate seen at the IDS has median 51/s against the PLC's nominal 50/s, but a long tail (extremes 18 and 169), because the rate is computed from two successive reads whose interval jitters with WiFi and scheduling (Figure 4.2). The baseline write rate is not zero but **2 per second**, from the FDIA bridge.

![Figure 4.2: Heartbeat rate seen by the poller, and packet and poll rates, against the calibrated bounds](fig4_2_rates.png){14}

![Figure 9.1: Measured operating envelope: histograms of current, voltage and temperature, idle against running](fig4_3_envelope.png){15.5}

### 4.1.2 Defects in the data pipeline

None of the defects in Table 4.1 was visible without inspecting the recorded output, and the largest lesson of the implementation phase is that a pipeline that runs without error can still produce wrong or missing data. Defect D3 is the most telling: Stage 3 returned a valid verdict on every frame with no error, but always `skip`, because the field it read was never populated. The three-valued verdict is what exposed it; a two-valued design would have reported "OK".

Table 4.1: Data-pipeline defects [record unless noted]

| ID | Defect | Effect | Fix |
|---|---|---|---|
| D1 | The pipeline was stopped (Parquet footer written) only on Ctrl+C | 4 of 9 early recordings unreadable | `finally:` on every exit path |
| D2 | One Parquet writer spanned up to an hour | A fifth recording lost to a process kill | A complete closed file per 30 s flush |
| D3 | `rpm_rate` and `temp_rate` were checked by Stage 3 but never computed | Stage 3 silently inert since it was built | Computed in the Arduino collector |
| D4 | Parquet schema inferred from the first batch | Writer crash on an all-`None` column | Schema fixed from the dataclass |
| D5 | Stage 6b alerted "no movement" whenever no RPM rate existed | 15,000+ false incidents on a laptop with no Arduino | Evaluate only if a rate exists |
| D6 | The sniffer swallowed capture failures (Npcap absent) | Silent zero-violation reporting | Exception re-raised and retried |
| D7 | Stage 1 policy did not allow the bridge's FC 6/16 writes | Storm of false Stage 1 incidents | Policy extended to the register map |

### 4.1.3 Stages 1–5: calibration and verification

**Stage 1** was verified with eight synthetic cases (T1) and, on 2026-09-17 on the real IDS laptop, against live traffic: a legitimate poll, a legitimate allowlisted write and two violating requests (a discrete-input read and an out-of-range register read) were classified correctly through to the Stage 1 alert *[record]*.

**Stages 2–4** had placeholder bounds that were replaced by values calibrated from recordings, and two placeholders were actively wrong (Table 4.2). The RPM-rate ceiling of 30,000 RPM/s is very loose (about 1.8 times full running speed per second) because the derivative is taken between Arduino lines 0.2 s apart while the reported RPM changes only about once a second, inflating a step roughly five-fold *[inference]*; Stage 3 is therefore of little use against an RPM spoof, and the RPM checks that matter are Stage 6's. Stage 3's temperature-rate check earned its place by catching the DHT11 half-value misread, which lies inside the sensor's own range gate: only a rate-of-change check can catch a plausible but corrupted value.

Table 4.2: Calibration of Stages 2–4

| Parameter | Placeholder | Calibrated | Evidence |
|---|---|---|---|
| `rpm_max` | 3,000 | 20,000 | Running RPM was 16,000–16,841; the placeholder alerted on every running frame |
| `rpm_rate_max` | 4,000/s | 30,000/s | Observed transients −7,343 to +23,521 |
| `temp_rate_max` | 5 | 4 °C/s | Steady −0.3 to +0.2; left tight so DHT11 glitches trip it |
| Heartbeat rate band | 30–70/s | 20–90/s | Observed 32.9–80.2 at calibration; the old ceiling was below an observed value |
| `tcp_syn_rate_max` | 20/s | 10/s | Peak 3/s; the old ceiling was 6–7 times the real peak |
| `write_rate_max` | 5/s | 5/s (estimate) | No writes in the calibration data; baseline is now 2/s, so the margin is only 2.5 times |

**Stage 5's replay check went through three designs.** Keying on `(source, transaction ID, payload)` was live-verified (a crafted read replayed over one connection gave one poll plus one duplicate and a `replay_duplicate_pdu` alert), but produced false alerts because the poller, the bridge and the HMI on one laptop each count transaction IDs from 1 on their own connection. Keying on the TCP connection removed the false alerts and also removed detection of `attack/replay.py`, which resends over fresh connections. A narrow cross-connection rule restored it: a repeat is also a replay if it is the first request on a newly seen connection, its transaction ID is not 1, and it was previously seen from a different port. A replay that is not first on its connection and uses a new port remains a documented blind spot. The machine-speed-toggle check (edges closer than 1.0 s) is verified synthetically only, and its 1.0 s value is an estimate because no human click timing was recorded.

**The edge-detection race.** While building Stage 6b, comparison of `coil0_edge` against the raw coil state in a real recording showed that three of four genuine transitions had been lost. Edge detection lived in the poller, whose timer is independent of the frame assembler's, so a single-tick "edge" could be overwritten before the assembler sampled it. Detection now compares consecutive assembled frames on one deterministic clock, and every transition is caught (171 edges, 85 off-to-on and 86 on-to-off, in the recorded set). The general lesson: events derived from a quantity sampled by two loops (edges, deltas) must be computed in one place on one clock.

### 4.1.4 A replay audit, and why there is no false-positive rate

All 299,779 non-attack frames were replayed through Stages 1–6 with the final configuration (Table 4.3). This is **not** a false-positive measurement, and dividing the counts by 8.3 hours would be wrong: the `normal` recordings are not clean. They were made while the software was being repaired and contain unlabelled test activity (crafted packets, hand toggles, deliberate false-value writes, connection bursts), real sensor faults and periods of a degraded network path.

Table 4.3: Replay of the non-attack recordings (alert episodes; gaps under 3 s merged)

| Stage | Episodes | Classification of the episodes |
|---|---|---|
| 1 | 8 | All `malformed_pdu`, within five minutes on 09-19 while the mirror age reached 43 s (degraded path); crafted test packets or segmentation artefacts *[inference]* |
| 2 | 14 | 12 latched-RPM episodes (RPM 20,100–24,800 at 0.06 A); 1 DHT11; 1 **voltage-floor miss**: idle readings reached 2.92 V against a 3.0 V floor |
| 3 | 9 | All `temp_rate_exceeded` around motor edges: the DHT11 half-value misread |
| 4 | 30 | 5 connection bursts (8–30 connections; tests or extra HMI tabs *[inference]*); 25 heartbeat-rate episodes, mostly one to three ticks: **about 3.4 spurious alerts per hour** from poller jitter |
| 5 | 38 | 30 `replay_duplicate_pdu` and 8 `machine_speed_toggle` episodes, consistent with replay and rapid-toggle tests that were not labelled *[inference]* |

What the audit establishes is that Stage 4's heartbeat-rate check is noisy at the single-tick level (a persistence requirement would remove almost all of it), that Stage 2's voltage floor is too tight by about 0.1 V, and that Stages 2 and 3 fired on real physical anomalies while staying quiet on settled running data. Earlier "zero false positive" statements were true only of the data they examined. A clean, unattended, logged recording of 6 to 12 hours is the most valuable dataset still to be made.

### 4.1.5 Stage 6: physics validation

**Calibration and verification.** The grace periods were calibrated from two recorded transients, then tested. T1 synthetic frames confirmed the four target cases (commanded on with nothing moving; commanded off but running; hand-spun while off; an instant-value replay that reproduces no spin-up curve) and silence on a legitimate start and stop. A recorded replay gave no false positives. The live run at 10 Hz then found **two genuine false-positive ticks** at 4.17 s and 4.28 s after a start, because that spin-up's settling tail ran past the 4.0 s grace calibrated from a faster run; neither earlier tier could have found it. The grace was widened to 6.0 s and re-verified (zero alerts in that session and across three independent motor cycles, 1,987 frames), and the 15 s coast-down grace was verified live *[record]*.

Table 9.11: Stage 6 parameters

| Parameter | Value | Basis |
|---|---|---|
| Current settling grace | 1.5 s | Current settles in under 1 s |
| RPM settling grace, after a start | **6.0 s** (was 4.0) | Widened after a live false positive |
| RPM settling grace, after a stop | 15.0 s | Coast-down about 8 s; verified live |
| "On" thresholds | 0.3 A; 1,000 RPM | Between idle and running values |
| Movement floor (6b) | 2,500 RPM/s | Jitter up to 1,188; transients above 10,000 |
| Mirror freshness limit | 5.0 s | Bridge writes at 2 Hz |
| FDIA tolerances | 10 V or 10 %; 0.15 A or 15 %; 300 RPM or 5 %; 2.5 °C; 3 W or 8 % | Design estimates, not swept |

**A real "commanded on, nothing happened" event.** On the morning of 09-19 the coil was commanded on for about 45 s while current stayed at 0.06 A, RPM at 0 and the sensed voltage at its floating idle level, consistent with the motor circuit having no mains *[inference]*. Stage 6 flagged the inconsistency: the network said "on" and the plant was not on, whatever the cause.

**Two defects found by the audit.** *(i) The no-transient rule latches.* After an OFF command to a motor that is already stopped there is no coast-down to observe, yet 6b reports "commanded off but no movement followed" until the next edge. One 331 s episode accounts for **2,347 of 4,780 Stage 6 alert frames (49 %)** in the replay; the rule should apply to an OFF edge only if the motor was running. *(ii) The mirror lags at every edge.* The PLC-reported copy travels Arduino, collector, bridge (2 Hz), Modbus write and poller read, so at each start or stop (Figure 4.3) it lags the direct reading by 0.11–0.60 s (median 0.43 s), and 152 of 195 voltage-mismatch frames and all 31 current-mismatch frames fall within 8 s of an edge. Every one of the eight clean edges produced a burst of 2–6 false FDIA frames; RPM has a settling grace, but voltage, current and temperature do not.

![Figure 4.3: Voltage and current at a coil edge: direct sensor against the PLC-reported copy, with the Stage 6e tolerance band](fig4_3_mirror_lag.png){14}

Table 9.12: Mirror lag at coil edges (eight clean edges)

| Measure | Value |
|---|---|
| Lag of the PLC-reported voltage and current behind the direct reading | 0.11–0.60 s (median 0.43 s) |
| Frames out of tolerance in the 8 s after an edge | 2–6 per edge, at every one of the eight edges |
| Voltage-mismatch frames within 8 s of an edge, all recordings | 152 of 195 |
| Current-mismatch frames within 8 s of an edge, all recordings | 31 of 31 |

*Consequence for the gateway.* Lockdown latches on an FDIA-class alert of confidence at least 0.3, and at an edge the mismatch is about 220 V against a tolerance of about 23 V, so the confidence is 1.0. By the logic, a legitimate motor toggle with the gateway ON would latch a lockdown that blocks all gateway-routed writes until cleared. This was derived from replaying the detector over recorded edges and not observed live; the effect is limited here because the HMI bypasses the gateway. A post-edge grace of about one second for voltage, current and temperature is the fix.

### 4.1.6 The FDIA bridge and detection of injected values

Bringing the bridge up exposed two defects. Stage 1's policy did not know function codes 6/16, and the first version wrote each register separately (ten writes a second) against a Stage 4 ceiling of five, causing a `write_flood` storm; the fix was one batched FC 16 write (about two a second) rather than loosening the ceiling, which would have blinded Stage 4 to a real flood.

The first live check involved no motor. With the plant stopped, 250 V was written to the voltage mirror register over Modbus. The incident log records five consecutive ticks (15:11:48.686 to 15:11:49.081) of `power_inconsistent` with confidence 1.0: reported power 0.4 W, but reported voltage times current implied 15.0 W (250 V × the real 0.06 A), with true voltage 7.1 V. Detection came about 60 ms after the write *[record]*, and the alert cleared when the bridge's next cycle overwrote the fake value. All 446 `power_inconsistent` incidents in the database carry evidence of an injected value (voltages of exactly 250, 260 or 999 V, or a current far from the real one): the identity never failed on an ordinary reading in 8.3 hours, so the check is specific.

Table 4.4: Detection of the FDIA attacks by run (live verdicts in the run window)

| Attack | Runs | Stage 6 detected | Stage 6 first alert | Stage 4 `write_flood` | Any of Stages 1–5 |
|---|---|---|---|---|---|
| `fdia_inject` (voltage, current, RPM, temperature; holds 2–6 s) | 17 | **16** | 0.12–0.40 s (median 0.20 s) | 15 | 15 |
| `stealthy_creep` (10 s ramps) | 4 | **4** | 1.13–4.43 s | 4 | 4 |

Table 9.33: The 21 FDIA runs (all from the IDS laptop)

| Run | Attack | Register and value | Length | Stage 4 write flood | Stage 6 first alert | Stage 7 alert |
|---|---|---|---|---|---|---|
| 5 | inject | voltage 250 V | 6 s | yes | 0.15 s | no |
| 6 | inject | RPM 16,000 | 6 s | yes | 0.13 s | no |
| 7 | inject | current 0.0 A | 6 s | yes | **not detected** | no |
| 20, 21 | inject | voltage 22 V; voltage 250 V | 4 s | yes | 0.20 s; 0.30 s | no |
| 22, 23 | inject | current 0.35 A; current 5.0 A | 4 s | yes | 0.29 s; 0.26 s | no |
| 24, 25 | inject | RPM 600; RPM 16,000 | 4 s | yes | 0.21 s; 0.20 s | no |
| 26, 27 | inject | temperature 42 °C; 5 °C | 4 s | yes | 0.14 s; 0.23 s | no |
| 63, 64, 65, 70 | inject | voltage 250 V (three runs), 999 V | 2–4 s | yes | 0.21, 0.17, 0.16, 0.12 s | yes |
| 72, 75 | inject | voltage 250 V | 3–4 s | **no** | 0.40 s; 0.37 s | yes |
| 28 to 31 | creep | voltage to 30 V; current to 1.0 A; RPM to 3,000; temperature to 45 °C | 10 s | yes | 4.43 s; 1.83 s; 1.13 s; 2.23 s | no |

**The single miss** wrote 0.0 A while the true idle current was 0.06 A; the difference lies inside the current tolerance floor of 0.15 A. This is the stealth margin in miniature. **The creep latencies are predicted by the tolerances**: a linear ramp leaves the band at a time set by tolerance, distance and ramp length. Predicted against observed first alerts were 4.3 s against 4.43 s (voltage to 30 V, tolerance 10 V), 1.6 against 1.83 s (current to 1.0 A, 0.15 A), 1.0 against 1.13 s (RPM to 3,000, 300) and 1.6 against 2.23 s (temperature to 45 °C, 2.5 °C). **The stealth margin of Stage 6e for each quantity is its tolerance**: an attacker can shift voltage by up to about 10 V, current by 0.15 A, RPM by 300 and temperature by 2.5 °C unseen. A sweep across magnitudes was not run.

Table 9.13: Stealth margin: predicted against observed first alert for `stealthy_creep`

| Register (ramp to target over 10 s) | Tolerance | Predicted | Observed |
|---|---|---|---|
| Voltage to 30 V | 10 V | about 4.3 s | 4.43 s |
| Current to 1.0 A | 0.15 A | about 1.6 s | 1.83 s |
| RPM to 3,000 | 300 | about 1.0 s | 1.13 s |
| Temperature to 45 °C | 2.5 °C | about 1.6 s | 2.23 s |

**What the table does not show.** The design claims injection passes the network stages and is caught only by physics. The data do not demonstrate this: Stage 4 caught 15 of 17 injections and all four creeps through `write_flood`, because `fdia_inject --hold` rewrites the register ten times a second and `stealthy_creep` five, on top of the bridge's two. A patient attacker writing once a second would evade Stage 4 (and, from an allowlisted host, Stage 1); that attacker is the one Stage 6 is meant to catch, but he was not run.

### 4.1.7 Stage 7: the machine-learning classifier

**Building the dataset took four fixes, in order of damage.** (P1) Stored frame labels are always `normal`, because the attack script writes `attack_runs` from its own process and the pipeline's in-memory active run is never told; frames are labelled by an offline time join against the run windows, which works for a remote Kali run. (P2) Filling missing readings with 0.0 fabricated 0 RPM and 0 V against a real PLC-reported value, which looks exactly like an FDIA; accuracy fell to 0.25 and normal recall to 20 %, and removing class weighting did not help. Rows with a missing core reading (about 148,600, half of the frames) are dropped instead. (P3) Labelling burst attacks over their quiet gaps taught the model contradictions and fixed normal recall at 0.42 whatever the hyperparameters; `replay` and `recon_scan` frames now need per-tick evidence. (P4) `unauthorized_write` and `dos_write_flood` are feature-identical to normal operation (allowed source, valid write, the motor did as commanded); training on them damaged the whole model (normal recall 74 % to 20 %) and using Kali-sourced runs made precision fall as volume grew (0.54, 0.32, 0.15, 0.12), so both are excluded.

Table 9.14: The labelled runs and what was trained on

| Label | Runs | Median run length | Trained on |
|---|---|---|---|
| `recon_scan` | 11 | 1.2 s | Yes |
| `replay` | 19 | 2.5 s | Yes |
| `fdia_inject` | 17 | 4.1 s | Yes |
| `stealthy_creep` | 4 | 10.2 s | Yes |
| `dos_read_flood` | 5 | 8.0 s | Yes |
| `dos_conn_flood` | 5 | 6.1 s | Yes |
| `unauthorized_write` | 6 (5 from Kali) | 5.0 s | **No** |
| `dos_write_flood` | 6 (5 from Kali) | 7.2 s | **No** |

Train and test rows (chronological, per class): normal 110,791 / 47,482; replay 450 / 193; fdia_inject 380 / 163; dos_read_flood 289 / 125; stealthy_creep 276 / 119; dos_conn_flood 223 / 96; recon_scan 94 / 41; total 112,503 / 48,219.

**Split and tuning.** A single global time cutoff put no attack rows in training (the model answered "normal" always); each label's own timeline is now split 70/30. With the deployed settings the best `min_samples_leaf` was 8: macro-F1 was 0.61 at 1, 0.84 at 4, **0.91 at 8** and 0.89 at 30, so regularisation alone, with no new data, moved it from 0.61 to 0.91, and the optimum shifts whenever data or algorithm change.

Table 9.15: `min_samples_leaf` sweep (fresh, current data)

| `min_samples_leaf` | 1 | 2 | 4 | **8** | 15 | 30 |
|---|---|---|---|---|---|---|
| Accuracy | 0.991 | 0.993 | 0.995 | **0.997** | 0.997 | 0.997 |
| Macro-F1 | 0.613 | 0.720 | 0.841 | **0.914** | 0.896 | 0.890 |

Table 4.5: Stage 7 hold-out results (re-trained on the current data, deployed settings)

| Class | Precision | Recall | F1 | Test rows |
|---|---|---|---|---|
| normal | 1.00 | 1.00 | 1.00 | 47,482 |
| recon_scan | 1.00 | 0.98 | 0.99 | 41 |
| replay | 0.85 | 1.00 | 0.92 | 193 |
| fdia_inject | 0.96 | 0.82 | 0.88 | 163 |
| stealthy_creep | 0.93 | 0.99 | 0.96 | 119 |
| dos_read_flood | 0.96 | 0.76 | 0.85 | 125 |
| dos_conn_flood | 0.94 | 0.70 | 0.80 | 96 |
| **Accuracy 0.997; macro-F1 0.914** | | | | 48,219 |

Accuracy is a poor summary because normal frames are 98.5 % of the test set; macro-F1 (0.914) and per-class recall are the fair figures. Of 47,482 normal test frames 36 (0.076 %) were called attacks, and some of these may be unlabelled test activity. The weak classes are the floods (recall 0.70–0.76). The development record's figures (accuracy 0.94, macro-F1 0.87) were for a smaller dataset.

![Figure 4.4: Stage 7 confusion matrix (left) and macro-F1 under feature-group ablation (right)](fig4_4_stage7.png){15.5}

**What the model relies on.** The most important features are Stage 5's confidence and alert (0.115 and 0.100), Stage 4's confidence, the raw write rate and Stage 1's alert; temperature is the highest physical feature at 0.029. Ablations (Figure 4.4) show that removing the network features drops macro-F1 from 0.914 to 0.677, whereas removing Stage 6 and the PLC-reported values costs little (0.879) but lowers FDIA precision from 0.96 to 0.72. Physical features alone cannot separate FDIA from normal (precision 0.05), consistent with the mirror-lag false alarms of Section 4.1.5. Stage 7 mostly re-learns what the network stages already say and gains FDIA precision from the physical ones.

Table 9.16: Feature-group ablation of Stage 7

| Features | Macro-F1 | Notable effect |
|---|---|---|
| All 36 | **0.914** | |
| Without Stage 6 verdicts | 0.906 | `fdia_inject` precision 0.96 to 0.81 |
| Without PLC-reported values | 0.890 | `stealthy_creep` precision 0.93 to 0.73 |
| Without Stage 6 and PLC-reported values | 0.879 | `fdia_inject` precision 0.72 |
| Without the twelve verdict features | 0.905 | `replay` recall 1.00 to 0.61 |
| Without network features | **0.677** | `fdia_inject` precision 0.05 |
| Verdict features only | 0.698 | `fdia_inject` precision 0.03 |

**Out of time and live.** The deployed model scored on the 126,564 frames recorded after it was saved: normal 1.00/1.00, `fdia_inject` recall 0.71 (precision 0.82) and `replay` precision 0.45, on only 84 and 73 attack frames, which does not support a claim that hold-out figures survive to new data unchanged. Its live alert rate on non-attack frames was 0.04 % with full sensor data (57 of 143,799 frames on 09-18) but 0.28 % when the Arduino was absent, because live inference substitutes 0.0 for a missing feature, the same fabrication that hurt training (the fix, returning `skip`, is small). On its first, shadow-mode model the rate was 81 %. Stage 7 adds *classification*, not *coverage*: the rule stages already detect essentially every labelled run.

Table 9.17: Live Stage 7 alert rate on non-attack frames

| Condition | Frames | Alert rate |
|---|---|---|
| 09-17, first model (shadow mode) | 2,580 | **81 %** |
| 09-18, sensors and mirror present | 143,799 | **0.04 %** (57 frames) |
| 09-19, sensors and mirror present | 5,386 | 0 |
| Sensors missing (Arduino not attached) | 124,265 | 0.28 % (344 frames) |

### 4.1.8 Active defense

*Before and after.* On 2026-09-18 each of the five live attacks was run twice against the real PLC from a non-allowlisted source (loopback stand-in for Kali) *[record]* (Table 4.6). Two results were checked against independent evidence, since a script can claim success when a request was silently rejected: the voltage register held its true value (about 6.0 V) throughout, and a rejected write was followed by a successful read from the same source. A fully networked repeat from Kali was recommended but is not in the record.

Table 4.6: Before and after (2026-09-18)

| Attack | Switch OFF | Switch ON |
|---|---|---|
| `unauthorized_write` | Motor switches | Rejected with a Modbus exception; the coil never changes |
| `dos_write_flood` | Rapid cycling reaches the PLC | Every write rejected |
| `replay` | All five resends succeed | The first request passes; every exact repeat rejected |
| `fdia_inject` | Reported value jumps to the fake | Register held at its true value |
| `stealthy_creep` | Value drifts to the target | Every step rejected |

*Reproducible tests* (`chapter4c_gateway_tests.py`, no hardware, fake upstream on loopback): the decision function passed **24 of 24** rule cases (OFF passes everything, including with lockdown latched; ON rejects non-allowlisted reads and writes, allowlisted writes under lockdown and exact or cross-connection replays, and passes allowlisted reads and a first request with transaction ID 1); the lockdown controller passed **10 of 10** (latching on `fdia_*_mismatch` and `power_inconsistent` with the gateway ON and confidence of at least 0.3, and never for the sensor-glitch class or for Stage 4, 5 or 7 alerts); and real pymodbus clients showed a write reaching the upstream with the switch OFF and being rejected with exception code 10 with it ON. The gateway added about **0.5 ms (OFF) to 0.8 ms (ON)** to the median loopback round trip (0.146 ms direct, 0.664 ms OFF, 0.924 ms ON; 3,000 reads each), a lower bound since it excludes WiFi and a real PLC.

Table 9.18: Gateway rule-matrix results (24 cases, all as designed)

| Group | Cases | Outcome |
|---|---|---|
| Switch OFF: any source, FC 1, 3, 5, 6, 15, 16, and a latched lockdown | 7 | All allowed: OFF is a pure passthrough |
| ON, non-allowlisted source: reads (2), writes (4) | 6 | Rejected (`unauthorized_source_rejected`, `unauthorized_write_rejected`) |
| ON, allowlisted source, FC 1, 3, 5, 6 | 4 | Allowed |
| ON + lockdown: allowlisted write; allowlisted read; non-allowlisted read | 3 | Rejected; allowed; rejected by Rule A |
| Replay: same-connection repeat; different txn; cross-connection repeat; first request with txn 1 | 4 | Rejected; allowed; rejected; allowed |

Table 9.19: Added round-trip latency (loopback, 3,000 sequential reads per row)

| Path | Median | 95th percentile | 99th percentile |
|---|---|---|---|
| Direct to the upstream | 0.146 ms | 0.248 ms | 0.333 ms |
| Through the gateway, switch OFF | 0.664 ms | 1.060 ms | 1.447 ms |
| Through the gateway, switch ON | 0.924 ms | 1.646 ms | 2.150 ms |

*What use revealed* (2026-09-19): a latched lockdown blocked writes even with the switch OFF; the dashboard button flipped instead of set the state, so a stale page or second tab could turn it the wrong way; a rejection was indistinguishable from a PLC error (now code 0x0A, printed as `BLOCKED BY SECURITY GATEWAY`); and toggling the dashboard on the wrong laptop silently did nothing, so the dashboard now shows the gateway address it controls. The last is the origin of `ids.netfix`.

### 4.1.9 Attacks from the Kali laptop

Running the suite from the Kali VM exposed a deployment limit, not a code defect *[record]*. Under VirtualBox NAT, scans, replays and floods appeared correctly in the sniffer's counts. After switching the VM to bridged networking (to permit SSH), the same attacks produced **no signal in any sniffer-derived feature**, while attacks that reach the detectors through the poller kept working; switching back to NAT did not reliably restore visibility. The explanation is that on WiFi, unicast frames between two stations are not delivered to a third listener (the IDS laptop is on Ethernet) unless the access point mirrors them. A controlled test confirmed it: the identical replay run from the IDS laptop fired Stage 5 immediately.

The recorded write attacks show it directly (Table 4.7). In every one of the ten Kali runs the plant was cycled (2 to 118 coil edges) but the sniffer counted **no unauthorised source and no write rate above the bridge's baseline**, and Stage 1 produced zero alerts; only the poller-fed stages (5, 6, 7) reacted.

Table 4.7: Write attacks, same laptop against Kali

| Runs | Source | Real coil edges (poller) | Peak `write_rate` (sniffer) | Peak `unknown_src` (sniffer) | Stage 4 write flood | Stages alerting |
|---|---|---|---|---|---|---|
| `dos_write_flood` (1) | IDS laptop | 14 | 7 | 0 | Yes | 4, 5, 6, 7 |
| `unauthorized_write` (1) | IDS laptop | 4 | 3 | 0 | No | 6, 7 |
| `dos_write_flood` (5) | Kali | 16–118 | 2 (bridge only) | 0 | No | 5, 6, 7 |
| `unauthorized_write` (5) | Kali | 2–10 | 2 | 0 | No | 6, or 5, 6, 7 |

Consequently the live scripts for `recon_scan` and the read and connection floods were retired on 2026-09-18 (their detector code and historical data were kept). The design lesson is that detection depending on the sniffer is topology-dependent, whereas detection depending on the poller and the physical sensors is not (Stage 6 works for a remote attacker); this is also the strongest argument for the two components that do not share the limit, the physical-evidence stage and the inline gateway. A related observation: an attempt to give the IDS laptop shell access to the Kali VM worked once and was then refused at TCP level even from a raw socket, which suggests adaptive monitoring on the college network reacting to a host running attack tooling. That is not something to circumvent, and the testbed should be run with the institution's knowledge.

### 4.1.10 Consolidated detection results

For each of the 73 runs the verdicts logged live in the run window were scanned for alerts. A stage alerting in a window is not the same as detecting the attack: the Stage 6 alerts in six `recon_scan` windows come from the latched-RPM fault, and those in `unauthorized_write` and `dos_write_flood` windows come from the mirror lag at the motor edges the writes caused, not from recognising an unauthorised write. Table 4.8 therefore gives raw counts with the primary stage in bold, and Table 4.9 the credible detections.

Table 4.8: Runs in which each stage raised at least one alert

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

\* latched-RPM coincidences. † mirror-lag artefacts.

![Figure 9.2: Detection matrix: runs in which each stage raised at least one alert, by attack (number of runs in brackets)](fig4_5_detection.png){15}

Table 4.9: Credible detection by primary evidence

| Attack | Credible detection | Comment |
|---|---|---|
| recon_scan, dos_read_flood, dos_conn_flood | 11/11, 5/5, 5/5 (all same-laptop) | Within about 1 s; invisible from Kali (Section 4.1.9) |
| replay | 18/19 (Stage 5) | Median first alert 0.11 s; the miss matches the documented blind spot |
| fdia_inject, stealthy_creep | 16/17, 4/4 (Stage 6) | Median 0.20 s and 1.1–4.4 s (tolerance-limited); Stage 4 also fired on the write rate |
| dos_write_flood | 1/6 by Stage 4; 6/6 by Stage 5 | Stage 4 sees only the same-laptop run; the five Kali runs are caught through the poller-based edge check |
| unauthorized_write | 0/6 by Stage 1; 3/6 by Stage 5 | Slow toggles (3 s apart) exceed the 1.0 s operator gap. **No physical stage can prove a write unauthorised**, because the plant does what was commanded |

Three conclusions follow. Volumetric and structural attacks are detected quickly by the network stages when the sniffer can see them; value-corrupting attacks are detected by the physical stage, quickly and independently of network path and write rate, down to the tolerance; and the hard case is the authorised-looking command from a host the IDS cannot see at human pace, which no detector stops. Only the source policy at the gateway (Rule A) does, which is the case for the active-defense layer in one sentence.

The design names Stage 6 on versus off as the headline comparison. It is modest and qualified: runs detected by Stages 1–5 against 1–6 rise from 15 to 17 for `fdia_inject` (+2 genuine), stay at 4 for `stealthy_creep`, and rise from 3 to 6 for `unauthorized_write` only by the mirror-lag artefact. On these scripts the network stages already saturate the labelled set. That shows the scripts do not exercise the case the physical stage exists for, an injection that is quiet on the network, not that the stage is unnecessary.

### 4.1.11 Summary of findings

Table 9.34: What the result analysis established

| Question | Finding |
|---|---|
| What does the plant do? | Idle 0.06 A, about 7 V (floating), 0 RPM. Running 0.77 A (about 2 A inrush), about 230 V, about 16,100 RPM (as reported). Current responds in 0.1 s, RPM reaches 1,000 in about 1.6 s and stops in about 8 s |
| Is the data pipeline trustworthy? | Only after seven defects found by inspecting output (Table 4.1); the worst made a whole stage inert without an error |
| Do Stages 1–5 work? | Yes; verified at tiers T1 and, where possible, T3. Calibrated from data, with one bound too tight (voltage floor), one check noisy (heartbeat rate) and one ceiling very loose (RPM rate) |
| Is there a measured false-positive rate? | **No.** The recordings are not clean, and the report says so |
| Does the physics stage detect injection? | Yes: 16 of 17 injections (median 0.20 s) and 4 of 4 creeps; the one miss was inside the tolerance floor. All 446 `power_inconsistent` incidents correspond to injected values |
| What is the stealth margin? | The tolerance (10 V, 0.15 A, 300 RPM, 2.5 °C, 3 W); predicted and observed creep-detection times agree to about 0.6 s |
| Is physics the only stage that catches injection? | **Not shown**: the attack scripts write fast enough to trip Stage 4 |
| What does the mirror lag cost? | A burst of false FDIA alerts at every motor edge, which would latch the gateway lockdown |
| How good is Stage 7? | Macro-F1 0.91 on the chronological hold-out; weakest on the flood classes (recall 0.70–0.76); relies mainly on network features; adds classification, not coverage |
| What does the gateway achieve? | Blocks the attack no detector can (the authorised-looking command) at about 0.5–0.8 ms on loopback; not a security boundary while the PLC port is reachable |
| What limits passive sniffing? | Cross-host WiFi traffic is invisible to a sniffer on another adapter; state-derived detection is unaffected |

Table 9.36: Verification tiers reached by each stage

| Stage | T1 synthetic | T2 recorded replay | T3 live | Main remaining weakness |
|---|---|---|---|---|
| 1 Network policy | Eight packet cases | Replay audit (8 malformed episodes) | Live capture on the IDS laptop | Blind to remote WiFi attackers; no unit-ID check |
| 2 Threshold | Yes | Calibration data and audit | Motor cycles | Voltage floor too tight |
| 3 Rate of change | Yes | Audit | DHT11 misread found live | RPM-rate ceiling very loose |
| 4 Availability | Yes | Audit | Bridge write storm found live | Noisy heartbeat check; small write margin |
| 5 Sequence and replay | Yes | Audit | Crafted replay | Cross-connection blind spot; toggle check synthetic only |
| 6 Physics | Four cases | Recorded cycles; audit | Grace false positives found; 250 V injection | 6b latch; mirror lag; tolerances not swept; 6d not built |
| 7 ML | not applicable | Chronological hold-out | Live verdict log | Zero-fill at inference; small dataset; two classes excluded |
| Gateway | 24-case matrix; 10-case lockdown | not applicable | 2026-09-18 before/after | Bypassable; latency measured on loopback only |

Table 9.37: Attack coverage: what detects and what blocks each attack

| Attack | Best detector | Gateway rule | Visible from Kali? | Residual risk |
|---|---|---|---|---|
| `unauthorized_write` | Stage 1 (source IP); Stage 5 if faster than 1 s | A | Stage 1 no; Stage 5 yes | A slow command from an allowlisted host |
| `dos_write_flood` | Stage 4 (same laptop); Stage 5 (edges) | A | Partly | None beyond the rate cap |
| `replay` | Stage 5 | C (and A) | No | A replay not first on its connection |
| Scans, read and connection floods | Stages 1 and 4 | A | No (scripts retired) | Not testable from Kali here |
| `fdia_inject` | Stage 6 (6c, 6e); Stage 4 on the rate | A; L after an alert | Yes (Stage 6) | A value inside the tolerance |
| `stealthy_creep` | Stage 6 | A; L after an alert | Yes | A drift inside the tolerance |
| Physical desynchronisation | Stage 6 (6a, 6b), synthetic only | none | Yes | Not tested live |

## 4.2 Advantages of the Proposed System

- **Physical grounding.** The plant does not respond to a lie: injected values were caught in 0.12–0.40 s, the electrical identity exposed the corruption of a single register with no spurious alerts in 8.3 h, and a real "commanded on, no mains" event was flagged.
- **Independence from network visibility.** Stage 6 reads the poller and the sensors, so it works where the passive sniffer cannot (Kali runs).
- **Detection and enforcement together.** Rule A stops the attack no detector can, Rule C stops replays and Rule L turns a physics finding into a write freeze, for about 0.5–0.8 ms on loopback.
- **A three-valued verdict with per-stage logging** exposed a silently inert stage and makes every table here reproducible.
- **Honest, low-cost and reproducible:** thresholds cite their data, the analyses are re-runnable scripts, and the rig uses commodity parts and open-source software.
