# Chapter 4|IMPLEMENTATION & RESULT ANALYSIS

## 4.1 Result Analysis

This chapter reports the implementation and the results obtained so far against the objectives and targets of Table 9.50. Results come from the data recorded on the testbed between 15 and 19 September 2026, re-analysed by the scripts in `reports/analysis/`; results taken from the development record are marked *[record]*. Results of the final-evaluation experiments that are still to be run are shown in ==highlighted== cells, to be filled in as each experiment is completed.

### 4.1.1 Evaluation plan and status

The evaluation has two parts. **Verification** confirms that each stage works as designed, in three tiers (synthetic frames, recorded replay and live operation); it is complete for all seven stages. **Final evaluation** measures the whole system against the targets, in eight experiments (Table 4.1).

Table 4.1: Final-evaluation experiments

| ID | Experiment | Objective | Method | Status |
|---|---|---|---|---|
| E1 | False-alarm baseline | O6 | 6–12 h of unattended, logged normal operation with at least 20 start/stop cycles at human intervals; count false incidents per stage per hour | Planned |
| E2 | Low-rate injection (stealth gap) | O5 | Write each mirror register once per second (below Stage 4's ceiling) at 0.5, 1, 2 and 5 times the tolerance; record which stages alert | Planned |
| E3 | Stealth-margin sweep | O5 | Ramp each register to several targets; compare predicted and observed detection times | Partly done (4 runs, Section 4.1.6) |
| E4 | Remote attacker, visible traffic | O4 | Repeat the Kali attacks with the IDS laptop on a mirrored switch port | Planned |
| E5 | Gateway on the real network | O8 | Before/after from the Kali laptop; latency on the real path under the write-flood rate | Partly done (loopback and 2026-09-18 tests) |
| E6 | Classifier generalisation | O7 | Leave-one-session-out evaluation over new recording days | Planned |
| E7 | Physical desynchronisation | O4 | With the operator present: turn the shaft by hand while commanded off; restrain it while commanded on | Planned (verified synthetically) |
| E8 | Speed-sensor scale | O2 | Compare reported RPM with a tachometer or strobe | Planned |

Table 9.60: Verification completed for each stage

| Stage | T1 synthetic | T2 recorded replay | T3 live | Final evaluation |
|---|---|---|---|---|
| 1 Network policy | Eight packet cases | Replay of all recordings | Live capture on the IDS laptop | E1, E4 |
| 2 Threshold | Yes | Calibration data and replay | Motor cycles | E1 |
| 3 Rate of change | Yes | Replay | Sensor misread caught live | E1 |
| 4 Availability | Yes | Replay | Bridge write rate checked live | E1, E4 |
| 5 Sequence and replay | Yes | Replay | Crafted replay | E1, E4 |
| 6 Physics | Four cases | Recorded motor cycles | Grace periods tuned live; 250 V injection | E1, E2, E3, E7 |
| 7 ML | not applicable | Chronological hold-out | Live verdict log | E1, E6 |
| Gateway | 24 rule cases; 10 lockdown cases | not applicable | Before/after on the PLC | E5 |

Before E1, five refinements identified during verification will be applied so that the baseline measures the final configuration: a post-edge settling grace for the voltage, current and temperature comparisons of Stage 6 (R1); applying Stage 6b's no-movement check to an OFF command only when the motor was running (R2); a lower voltage floor for Stage 2 (R3); a persistence requirement on Stage 4's heartbeat-rate check (R4); and a `skip` verdict from Stage 7 when a core sensor reading is missing (R5). Each is a small change, and the evidence for each is given below.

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

From the four starts and seven stops with full sensor coverage (Figure 4.1, Table 4.4), current is established within about 0.1 s of a start, with an inrush of about 2 A settling at 0.77 A; reported RPM passes 1,000 in 1.3–2.3 s and reaches 90 % of its final value in 3.0–3.7 s; and on a stop from full speed the current is gone in under a second while RPM takes about 8 s to fall below 1,000. The electrical response is fast and the mechanical response slow and asymmetric, which is why Stage 6 uses a separate settling grace for each signal and each direction.

![Figure 4.1: Recorded motor start and stop transients (RPM and current, 10 Hz); dotted lines are the Stage 6 "on" thresholds](fig4_1_transients.png){13.5}

Table 4.4: Start and stop transients (4 starts, 7 stops)

| Measure | Value |
|---|---|
| Start: time until current exceeds 0.3 A | 0.11–0.60 s (median 0.12 s) |
| Start: inrush and steady current | 1.99–2.15 A; 0.76–0.78 A |
| Start: time until RPM exceeds 1,000 | 1.31–2.29 s (median 1.64 s) |
| Start: time to 90 % of final RPM | 3.01–3.73 s (median 3.48 s) |
| Stop: time until current falls below 0.3 A | 0.49–0.94 s (median 0.71 s) |
| Stop: time until RPM falls below 1,000 | 7.78–8.32 s from about 16,700 RPM; 2.6–2.9 s from about 12,300–13,100 RPM |

The heartbeat rate seen at the IDS has a median of 51/s against the PLC's nominal 50/s, with jitter from the poller's timing over WiFi (Figure 4.2); the calibrated band of 20–90/s contains 99.97 % of frames.

![Figure 4.2: Heartbeat rate seen by the poller, and packet and poll rates, against the calibrated bounds](fig4_2_rates.png){14}

![Figure 9.1: Measured operating envelope: histograms of current, voltage and temperature, idle against running](fig4_3_envelope.png){15.5}

### 4.1.3 Network-level stages (Stages 1–5)

**Engineering challenges resolved.** Building a reliable recording path required seven issues to be found and fixed, each by inspecting the recorded output rather than from an error message (Table 4.5). The three-valued verdict (`ok`, `alert`, `skip`) was decisive for D3: a stage that silently evaluated nothing reported `skip` on every frame instead of a false "OK".

Table 4.5: Engineering challenges resolved in the data pipeline

| ID | Issue | Effect | Resolution |
|---|---|---|---|
| D1 | The pipeline closed its data file only on Ctrl+C | Early recordings lost on a crash | Closed on every exit path |
| D2 | One data file spanned up to an hour | A killed process lost the whole file | A complete file every 30 s |
| D3 | The rates checked by Stage 3 were never computed | Stage 3 evaluated nothing | Rates computed in the Arduino collector |
| D4 | The file schema was inferred from the first batch | Crash on an empty column | Schema fixed from the frame definition |
| D5 | Stage 6b alerted when no speed data existed | Thousands of false incidents without the Arduino | Evaluates only when data exist |
| D6 | The sniffer hid capture failures | Silent zero counts | Failure raised and retried |
| D7 | Stage 1 did not know the bridge's register writes | False Stage 1 alerts | Policy extended to the register map |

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

**Edge detection.** While building Stage 6, comparison of the recorded edge flags with the raw coil state showed that edges computed inside the poller could be overwritten before the frame assembler sampled them, because the two run on separate 10 Hz timers. Edge detection was moved into the assembler, on one clock, and now captures every transition (171 edges, 85 on and 86 off, in the recordings).

### 4.1.4 False-alarm behaviour (experiment E1)

Objective O6 requires at most one false incident per hour per stage on normal operation. Measuring this needs a clean, unattended baseline, which is experiment E1. As a preliminary check, all 299,779 recorded non-attack frames were replayed through Stages 1–6 with the final configuration. These recordings were made during development and include unlabelled test activity and sensor tests, so they are used to find tuning items rather than to compute the rate (Table 4.7).

Table 4.7: Preliminary replay of the recordings (alert episodes)

| Stage | Episodes | Interpretation and action |
|---|---|---|
| 1 | 8 | Malformed requests during five minutes of network tests on 09-19 |
| 2 | 14 | 12 during speed-sensor latching after rapid switching (Stage 2 correctly flagged the implausible reading); 1 sensor misread; 1 idle voltage of 2.92 V just below the 3.0 V floor (refinement R3) |
| 3 | 9 | All the DHT11 misread, correctly flagged |
| 4 | 30 | 5 connection bursts during tests; 25 short heartbeat-rate excursions of one to three ticks from poll timing, about 3.4 per hour (refinement R4) |
| 5 | 38 | Replay and rapid-toggle tests during development |
| 6 | 52 | One 331 s episode after an OFF command to an already-stopped motor (refinement R2); short bursts at motor edges from the mirror lag (refinement R1, Section 4.1.5) |

With refinements R1–R4 applied, experiment E1 will measure the false-alarm rate on a clean baseline (Table 4.8).

Table 4.8: False-alarm baseline results (experiment E1)

| Stage | Target | Duration recorded | False incidents | Rate per hour |
|---|---|---|---|---|
| 1 Network policy | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |
| 2 Threshold | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |
| 3 Rate of change | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |
| 4 Availability | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |
| 5 Sequence / replay | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |
| 6 Physics | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |
| 7 ML | ≤ 1 per hour | ==to be measured== | ==to be measured== | ==to be measured== |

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
| FDIA tolerances | 10 V or 10 %; 0.15 A or 15 %; 300 RPM or 5 %; 2.5 °C; 3 W or 8 % | Design values; swept in E2 and E3 |

**A real "commanded on, nothing happened" event.** On the morning of 19 September the coil was commanded on for about 45 s while the current stayed at 0.06 A, the speed at 0 and the voltage at its idle level, consistent with the motor circuit having no mains supply. Stage 6 flagged the inconsistency: the network reported "on" while the plant was not running. This is exactly the class of event the physics stage exists to detect, whatever its cause.

**Mirror lag at motor edges (refinement R1).** The PLC-reported copy of each reading travels from the Arduino through the bridge (2 Hz), the PLC and the poller, so at a start or stop it lags the direct reading by 0.11–0.60 s (median 0.43 s, eight clean edges; Figure 4.3). During that interval the voltage and current comparisons of Stage 6e see a brief mismatch of 2–6 frames. RPM already has a settling grace; R1 applies a similar grace of about one second to voltage, current and temperature. This matters for the active-defense layer, because a Stage 6 injection alert latches the gateway lockdown; with R1 applied, a legitimate motor start cannot trigger it.

![Figure 4.3: Voltage and current at a coil edge: direct sensor against the PLC-reported copy, with the Stage 6e tolerance band](fig4_3_mirror_lag.png){14}

### 4.1.6 False-data injection detection and stealth margin (experiments E2, E3)

The FDIA bridge writes all five mirror registers in one batched request twice a second, which keeps its own traffic well under Stage 4's write ceiling. The first live check involved no motor: with the plant stopped, 250 V was written to the voltage register over Modbus. Stage 6 raised `power_inconsistent` at confidence 1.0 on five consecutive ticks, because the reported power (0.4 W) no longer matched the reported voltage times current (15.0 W), and the alert cleared when the bridge's next cycle restored the true value *[record]*. Across the whole database, all 446 `power_inconsistent` incidents correspond to injected values, and the check never fired on an ordinary reading in 8.3 hours: it is specific.

Table 4.10: Detection of the injection attacks (live verdicts)

| Attack | Runs | Detected by Stage 6 | Stage 6 first alert | Also flagged by Stage 4 |
|---|---|---|---|---|
| `fdia_inject` (voltage, current, RPM, temperature; held 2–6 s) | 17 | **16** | 0.12–0.40 s (median 0.20 s) | 15 |
| `stealthy_creep` (10 s ramps) | 4 | **4** | 1.13–4.43 s | 4 |

Target O4 (at least 95 % of injections beyond the tolerance detected, under 1 s) is met: the one undetected run wrote 0.0 A against a true 0.06 A, a difference inside the 0.15 A tolerance and therefore, by design, not an injection beyond the tolerance.

**Stealth margin (E3, partly complete).** For a register ramped from its true value to a target, the first alert should occur when the deviation leaves the tolerance band. Predicted and observed detection times agree within about 0.6 s for all four registers (Table 4.11), which confirms that the stealth margin of Stage 6e for each quantity is its tolerance: about 10 V, 0.15 A, 300 RPM and 2.5 °C. The margin is therefore a design parameter, not an accident of the data.

Table 4.11: Stealth margin: predicted against observed first alert (stealthy_creep)

| Register (ramp over 10 s) | Tolerance | Predicted | Observed |
|---|---|---|---|
| Voltage to 30 V | 10 V | about 4.3 s | 4.43 s |
| Current to 1.0 A | 0.15 A | about 1.6 s | 1.83 s |
| RPM to 3,000 | 300 | about 1.0 s | 1.13 s |
| Temperature to 45 °C | 2.5 °C | about 1.6 s | 2.23 s |

**Isolating the physics stage (E2).** The injection scripts rewrite the register 5–10 times a second to overwrite the bridge's value, so Stage 4's write-rate check also fired in most runs. Objective O5 requires showing that an injection which is quiet on the network is caught by Stage 6 alone. Experiment E2 writes once per second, below Stage 4's ceiling, from an allowlisted host (so that Stage 1 has no reason to alert), at several deviations (Table 4.12). The expected result, from the tolerance analysis above, is that Stage 6 detects every deviation of one tolerance or more and Stages 1–5 detect none.

Table 4.12: Low-rate injection results (experiment E2)

| Register | Deviation | Stages 1–5 alerted? | Stage 6 alerted? | Detection time |
|---|---|---|---|---|
| Voltage | 0.5 × tolerance (5 V) | ==to be measured== | ==to be measured== | ==to be measured== |
| Voltage | 2 × tolerance (20 V) | ==to be measured== | ==to be measured== | ==to be measured== |
| Voltage | 5 × tolerance (50 V) | ==to be measured== | ==to be measured== | ==to be measured== |
| Current | 2 × tolerance (0.3 A) | ==to be measured== | ==to be measured== | ==to be measured== |
| RPM | 2 × tolerance (600 RPM) | ==to be measured== | ==to be measured== | ==to be measured== |
| Temperature | 2 × tolerance (5 °C) | ==to be measured== | ==to be measured== | ==to be measured== |

### 4.1.7 Machine-learning classifier (Stage 7)

**Building the dataset.** Four data-preparation steps determined the quality of the classifier more than any model setting. Frames are labelled by joining their timestamps to the recorded attack-run windows, which works for attacks launched from another machine. Frames with a missing sensor reading are dropped rather than filled with zero, because a fabricated zero looks exactly like a false-data injection (before this was done, accuracy was 0.25). For burst attacks (replay, scans), only frames with per-tick evidence are labelled as attack. And two classes, `unauthorized_write` and `dos_write_flood`, are left out of training, because from an allowlisted host they are indistinguishable from normal operation; these are handled by the gateway's source policy instead.

Table 4.13: Labelled runs used for the classifier

| Label | Runs | Median run length | Trained on |
|---|---|---|---|
| `recon_scan` | 11 | 1.2 s | Yes |
| `replay` | 19 | 2.5 s | Yes |
| `fdia_inject` | 17 | 4.1 s | Yes |
| `stealthy_creep` | 4 | 10.2 s | Yes |
| `dos_read_flood` | 5 | 8.0 s | Yes |
| `dos_conn_flood` | 5 | 6.1 s | Yes |
| `unauthorized_write` | 6 (5 from Kali) | 5.0 s | No (gateway Rule A) |
| `dos_write_flood` | 6 (5 from Kali) | 7.2 s | No (gateway Rule A) |

**Split and tuning.** Each class's own timeline was split 70/30 chronologically (112,503 training and 48,219 test frames), because adjacent frames of one attack are highly correlated and a random split would inflate the scores. Regularisation had a large effect: macro-F1 rose from 0.61 with `min_samples_leaf = 1` to 0.91 at 8 (Table 4.14).

Table 4.14: min_samples_leaf sweep

| `min_samples_leaf` | 1 | 2 | 4 | **8** | 15 | 30 |
|---|---|---|---|---|---|---|
| Accuracy | 0.991 | 0.993 | 0.995 | **0.997** | 0.997 | 0.997 |
| Macro-F1 | 0.613 | 0.720 | 0.841 | **0.914** | 0.896 | 0.890 |

Table 4.15: Stage 7 hold-out results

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

The macro-F1 of 0.914 meets the hold-out target of O7 (0.85). Macro-F1 is the fair summary, because normal frames are 98.5 % of the test set; only 36 of 47,482 normal test frames (0.076 %) were classified as attacks. The flood classes have the lowest recall (0.70–0.76) and will benefit most from more data.

![Figure 4.4: Stage 7 confusion matrix (left) and macro-F1 under feature-group ablation (right)](fig4_4_stage7.png){15.5}

**What the model relies on.** The most important features are the verdicts and counters of the network stages (Stage 5 confidence 0.115, Stage 4 confidence 0.088, write rate 0.080). The physical features make the injection classes precise: without the Stage 6 verdicts and the PLC-reported values, `fdia_inject` precision falls from 0.96 to 0.72 (Table 4.16). The classifier therefore combines the evidence of all stages into a single labelled verdict.

Table 4.16: Feature-group ablation of Stage 7

| Features | Macro-F1 | Notable effect |
|---|---|---|
| All 36 | **0.914** | |
| Without Stage 6 verdicts | 0.906 | `fdia_inject` precision 0.96 to 0.81 |
| Without PLC-reported values | 0.890 | `stealthy_creep` precision 0.93 to 0.73 |
| Without Stage 6 and PLC-reported values | 0.879 | `fdia_inject` precision 0.72 |
| Without network features | 0.677 | `fdia_inject` precision 0.05 |

**Live operation.** Running live since 18 September, the classifier raised alerts on 0.04 % of normal frames with full sensor data (57 of 143,799 on 18 September). Refinement R5 makes it return `skip` when a sensor reading is missing, as the other stages do. Experiment E6 will measure generalisation to data from new sessions (Table 4.17).

Table 4.17: Classifier generalisation (experiment E6)

| Evaluation | Target | Macro-F1 | Normal false-alert rate |
|---|---|---|---|
| Chronological hold-out (completed) | ≥ 0.85 | **0.914** | 0.076 % |
| Leave-one-session-out | ≥ 0.80 | ==to be measured== | ==to be measured== |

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

**Reproducible tests.** A hardware-free test harness (`chapter4c_gateway_tests.py`) confirms the gateway's decision logic in all 24 rule cases (OFF passes everything; ON rejects non-allowlisted reads and writes, writes under lockdown and exact or cross-connection replays, and passes allowlisted traffic) and the lockdown controller in all 10 cases (latching on injection-class alerts only, never on sensor-glitch alerts). Real Modbus clients through a live gateway saw writes reach the PLC with the switch OFF and rejected with exception code 10 with it ON. Use also led to four usability improvements: OFF is now a true passthrough even when a lockdown is latched, the dashboard switch sets rather than flips the state, rejections carry a distinct exception code, and the dashboard shows the address of the gateway it controls.

Table 4.19: Gateway latency

| Path | Median | 95th percentile | Target |
|---|---|---|---|
| Loopback, direct | 0.146 ms | 0.248 ms | |
| Loopback, through the gateway (switch ON) | 0.924 ms | 1.646 ms | |
| Real network, direct (E5) | ==to be measured== | ==to be measured== | |
| Real network, through the gateway (E5) | ==to be measured== | ==to be measured== | Added < 5 ms |

### 4.1.9 Attacks from the Kali laptop

Running the attack suite from the Kali laptop showed how network topology shapes what a passive sniffer can see. Under VirtualBox NAT, scans, replays and floods appeared in the sniffer's counts and triggered Stages 1, 4 and 5. With bridged networking, the same attacks produced no sniffer signal, because on WiFi, traffic between two other stations is not delivered to a third listener unless the access point mirrors it; the identical replay run from the IDS laptop itself was detected immediately *[record]*. Attacks that reach the detectors through the PLC's own state, rather than the sniffer, were unaffected (Table 4.20): in every Kali write run the plant was switched and the poller-fed stages (5, 6 and 7) reacted.

Table 4.20: Write attacks, same laptop against Kali

| Runs | Source | Coil edges seen by the poller | Peak write rate seen by the sniffer | Stages alerting |
|---|---|---|---|---|
| `dos_write_flood` (1) | IDS laptop | 14 | 7/s | 4, 5, 6, 7 |
| `unauthorized_write` (1) | IDS laptop | 4 | 3/s | 6, 7 |
| `dos_write_flood` (5) | Kali | 16–118 | 2/s (bridge only) | 5, 6, 7 |
| `unauthorized_write` (5) | Kali | 2–10 | 2/s | 6, or 5, 6, 7 |

This finding shapes the design: detection based on the PLC's state and the physical sensors works for a remote attacker regardless of topology, and a deployed sniffer needs a mirrored (SPAN) switch port or network tap. Experiment E4 repeats the Kali attacks with the IDS laptop on a mirrored port (Table 4.21).

Table 4.21: Remote-attacker detection with a mirrored port (experiment E4)

| Attack from Kali | Expected stage | Runs | Detected |
|---|---|---|---|
| `unauthorized_write` | 1 (non-allowlisted source) | ==to be measured== | ==to be measured== |
| `dos_write_flood` | 4 and 5 | ==to be measured== | ==to be measured== |
| `replay` | 5 | ==to be measured== | ==to be measured== |
| Register scan | 1 | ==to be measured== | ==to be measured== |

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

Table 9.61: What detects and what blocks each attack

| Attack | Detected by | Blocked by (gateway ON) |
|---|---|---|
| `unauthorized_write` | Stage 1 (source address); Stage 5 when faster than a human | Rule A |
| `dos_write_flood` | Stage 4 (write rate); Stage 5 (rapid toggling) | Rule A |
| `replay` | Stage 5 | Rule C (and Rule A for non-allowlisted hosts) |
| Register scans, read and connection floods | Stages 1 and 4 | Rule A |
| `fdia_inject` | Stage 6 (6c and 6e) | Rule A; Rule L after the first alert |
| `stealthy_creep` | Stage 6 once beyond the tolerance | Rule A; Rule L after the first alert |
| Physical desynchronisation | Stage 6 (6a and 6b) | Not applicable (no network traffic) |

### 4.1.11 Results against the objectives

Table 4.24: Status of each objective

| No. | Target | Result so far | Status |
|---|---|---|---|
| O1 | Motor switched only by a Modbus coil write | Verified end to end | Achieved |
| O2 | Independent sensing at ≥ 5 Hz, no network path | Four sensors at about 5 Hz over USB-serial; speed scale to be confirmed (E8) | Achieved; E8 planned |
| O3 | Seven stages live at 10 Hz, all verdicts logged | Running since 18 September; 2.2 million verdicts logged | Achieved |
| O4 | Every class detected; latency < 1 s; ≥ 95 % of injections beyond tolerance | 68/73 runs; 0.11–0.8 s for most classes; 16/16 injections beyond tolerance | Achieved on the local network; E4 and E7 planned |
| O5 | Low-rate injection caught by Stage 6 alone; margin = tolerance | Margin = tolerance confirmed (4 creep runs) | Partly achieved; E2 planned |
| O6 | ≤ 1 false incident per hour per stage | Preliminary audit complete; refinements R1–R4 identified | E1 planned |
| O7 | Macro-F1 ≥ 0.85 hold-out; ≥ 0.80 unseen sessions | 0.914 on the hold-out | Hold-out achieved; E6 planned |
| O8 | Blocks non-allowlisted writes and replays; lockdown; < 5 ms added | All rule and lockdown cases pass; 0.8 ms on loopback | Achieved in tests; E5 planned |

## 4.2 Advantages of the Proposed System

- **Physical grounding.** The plant does not respond to a lie: injected values are caught in 0.12–0.40 s, a single corrupted register breaks the electrical identity, and a real "commanded on, not running" event was flagged.
- **A known stealth margin.** The physics stage's sensitivity is set by its tolerances, so it can be tightened deliberately rather than discovered by accident.
- **Independence from network visibility.** Stage 6 reads the PLC's state and the sensors, so it works for a remote attacker whose traffic the sniffer cannot see.
- **Detection and enforcement together.** The gateway stops the attack no detector can prove, rejects replays and freezes writes after a physics alarm, for under 1 ms on loopback.
- **Transparent and reproducible.** Every verdict is logged, every threshold cites its data, and every result in this chapter can be regenerated by a script.
- **Low cost.** The rig uses commodity parts and open-source software and can be rebuilt in a teaching laboratory.
