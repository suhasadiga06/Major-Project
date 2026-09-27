# ANNEXURE A: DETECTION THRESHOLDS

The complete list from `ids/config.yaml`. *Calibrated* means set from recorded data; *estimate* means a design value. A tolerance comparison is `|reported − truth| > max(floor, |truth| × pct)`.

Table A.1: Detection thresholds

| Key | Value | Stage | Status | Basis |
|---|---|---|---|---|
| `rpm_max` | 20,000 | 2 | calibrated | Running 16,000–16,841 plus margin (was 3,000) |
| `temp_c_min` / `max` | 15 / 45 °C | 2 | calibrated | Idle 26.9–36.8; running about 33.5–35 |
| `voltage_v_min` / `max` | 3.0 / 260 V | 2 | calibrated; floor to be lowered (R3) | Idle floor 3.41 V at calibration; later readings reach 2.92 V |
| `current_a_max` | 5.0 A | 2 | estimate | Largest value seen 2.29 A |
| `rpm_rate_max_per_s` | 30,000 | 3 | calibrated | Observed −7,343 to +23,521 |
| `temp_rate_max_per_s` | 4 | 3 | calibrated | Steady −0.3 to +0.2; tight for DHT11 glitches |
| `heartbeat_rate` min / max | 20 / 90 per s | 4 | calibrated | Observed 32.9–80.2 at calibration |
| `heartbeat_frozen_after_s` | 1.0 | 4 | estimate | 50 scans |
| `poll_rate_max_per_s` | 55 | 4 | calibrated | Peak 37/s |
| `write_rate_max_per_s` | 5 | 4 | estimate | Baseline 2/s (bridge) |
| `tcp_conns_max` | 6 | 4 | calibrated | Peak 4 |
| `tcp_syn_rate_max_per_s` | 10 | 4 | calibrated | Peak 3/s |
| `min_operator_gap_s` | 1.0 | 5 | estimate | No recorded human timing |
| `state_grace_current_s` | 1.5 | 6a | calibrated | Current settles in under 1 s |
| `state_grace_rpm_up_s` | 6.0 | 6a/6b | calibrated live | Was 4.0; two live false positives |
| `state_grace_rpm_down_s` | 15.0 | 6a/6b | calibrated live | Coast-down about 8 s |
| `current_on_min_a` | 0.3 | 6a | calibrated | Idle 0.06 A, running 0.77 A |
| `rpm_on_min` | 1000 | 6a | calibrated | Stopped 0; running above 13,000 |
| `transient_rpm_rate_min` | 2,500 | 6b | calibrated | Jitter up to 1,188; transients above 10,000 |
| `plc_mirror_max_age_s` | 5.0 | 6c/6e | estimate | Bridge at 2 Hz |
| FDIA tolerances | 10 V or 10 %; 0.15 A or 15 %; 300 RPM or 5 %; 2.5 °C; 3 W or 8 % | 6c/6e | estimate | The stealth margin (Section 4.1.6) |
| `replay_window_s` | 60 | 5 / gateway | estimate | Replay memory |
| `rpm_running_min`, `rpm_stopped_max` | 200, 20 | none | reserved | Not read by any stage |

# ANNEXURE B: ATTACK SCRIPT CATALOGUE

All scripts read the same configuration as the IDS, default to a dry run and need `--yes`. Setting `ATTACK_VIA_GATEWAY=1` routes any of them through the gateway.

Table B.1: Attack scripts

| Script | What it does | Motor? | Runs | Primary stage | Gateway ON |
|---|---|---|---|---|---|
| `unauthorized_write.py` | Writes coil 0 directly, identical to an operator command | Yes | 6 | 1 (source IP) | Rejected (Rule A) |
| `dos_flood.py` (write-flood) | Toggles coil 0 at up to 5/s, leaves it OFF | Yes | 6 | 4 | Rejected (Rule A) |
| `replay.py` | Resends one crafted read-coils request (transaction ID 0xBEEF) over fresh connections | No | 19 | 5 | First allowed, repeats rejected (Rule C) |
| `fdia_inject.py` | Writes a fake value to a mirror register, rewriting every 100 ms for `--hold` seconds | No | 17 | 6 | Rejected (Rule A) |
| `stealthy_creep.py` | Ramps a mirror register from its real value to `--target` at 5 steps/s | No | 4 | 6 | Rejected (Rule A) |

Retired live scripts, kept as historical data: `recon_scan.py` (11 runs) and the read-flood (5 runs) and connection-flood (5 runs) modes of `dos_flood.py`.

# ANNEXURE C: ENGINEERING LOG

Issues found during implementation and verification. *Fixed* means corrected in the code; *Planned* gives the refinement (R) or experiment (E) of Section 4.1.1 that addresses it.

Table C.1: Engineering log

| ID | Finding | Status |
|---|---|---|
| F-01 | Pipeline stopped only on Ctrl+C; crashes lost whole recordings | Fixed |
| F-02 | Long-lived Parquet writer lost everything on a hard kill | Fixed |
| F-03 | Stage 3 silently inert (rates never computed) | Fixed |
| F-04 | Sniffer swallowed capture failures | Fixed |
| F-05 | Initial placeholder thresholds replaced by values calibrated from data | Fixed |
| F-06 | Edge detection raced between two timers; 3 of 4 transitions lost | Fixed |
| F-07 | Replay key gave false alerts, then missed cross-connection replays | Fixed; blind spot documented |
| F-08 | Bridge wrote 10/s and tripped Stage 4; Stage 1 rejected FC 6/16 | Fixed |
| F-09 | Spin-up grace of 4.0 s too short (two live false positives) | Fixed (6.0 s) |
| F-10 | Stage 6b alerted with no rate signal (15,000 false incidents) | Fixed |
| F-11 | Stage 6b latches after an OFF command to a stopped motor | Planned (R2) |
| F-12 | Mirror lags 0.11–0.60 s at every edge: false FDIA alerts; would latch lockdown | Planned (R1) |
| F-13 | Voltage floor of 3.0 V above the lowest idle reading (2.92 V) | Planned (R3) |
| F-14 | Heartbeat-rate check noisy at single-tick level (about 3.4/h) | Planned (R4) |
| F-15 | Stage 3 RPM-rate ceiling very loose (derivative of a staircase) | Review after E3 |
| F-16 | Stage 4 write ceiling only 2.5 times the bridge baseline | Review in E1 |
| F-17 | Stored frame labels always `normal`; labelled by offline time join | Fixed |
| F-18 | Zero-filling missing readings fabricated FDIA-like rows (accuracy 0.25) | Fixed |
| F-19 | Burst attacks labelled over quiet gaps (normal recall fixed at 0.42) | Fixed |
| F-20 | `unauthorized_write` and `dos_write_flood` have no separable signature | Mitigated (excluded) |
| F-21 | Live Stage 7 zero-fills missing features; `skip` stored as `ok = 0` | Planned (R5) |
| F-22 | Development recordings include test activity, so a clean baseline is needed for the false-alarm rate | Planned (E1) |
| F-23 | Passive sniffer cannot see cross-host WiFi traffic from the Kali laptop | Mirrored-port test planned (E4) |
| F-24 | Gateway OFF still blocked under lockdown; toggle flipped instead of set | Fixed |
| F-25 | Gateway bypassable (PLC port reachable) and IP-based | Future scope (inline gateway) |
| F-26 | RPM scale uncertain; RPM latches after rapid switching | Planned (E8) |
| F-27 | No RC snubber, varistor or earth-fault detection built | Planned (hardware) |
| F-28 | Floating voltage node (2.9–10 V) with the SSR open; no bleeder resistor | Planned (hardware) |
| F-29 | DHT11 half-value misreads (caught by Stage 3) | Fixed on the sensor side |
| F-30 | Live Stage 7 false-alert rate 81 % on the first, shadow-mode model | Fixed (retrained) |

# ANNEXURE D: REPRODUCING THE RESULTS

Start-up: `python -m ids.netfix`, `python -m ids.doctor`, `python -m ids.run`, `python hmi/app.py`, and `python attack/menu.py` on the attack laptop. The recorded-data analyses are `reports/analysis/chapter4_analysis.py` (Figures 4.1 to 4.3 and the replay audit), `chapter4b_ml_analysis.py` (Stage 7 splits, sweep, hold-out and ablation), `chapter4b_figures.py` (Figures 4.4 and 4.5), `chapter4c_gateway_tests.py` (gateway rule, lockdown, end-to-end and latency tests) and `make_diagrams.py` with `block_diagram.py` (Figures 3.1, 3.2 and the detection matrix). All are read-only with respect to `data/` and never overwrite the deployed model (`python -m ids.ml.train` does). The `data/` directory (frames, `ids.db`, model) is git-ignored, so **the recorded dataset exists only on the recording machines and must be archived with the report**.

# ANNEXURE E: DATA SCHEMAS

Table E.1: Feature frame (`ids/frame.py`); every field is `None` when not observed

| Field | Unit | Source | Meaning |
|---|---|---|---|
| `ts` | epoch s | Pipeline | Frame assembly time |
| `coil0_cmd`, `coil0_cmd_age` | bool, s | Poller | Commanded SSR state and its age |
| `coil0_edge`, `time_since_edge` | text, s | Pipeline | Transition between consecutive frames; time since the last edge |
| `heartbeat`, `heartbeat_rate`, `heartbeat_frozen` | count, /s, bool | Poller | PLC heartbeat, wrap-corrected rate, unchanged for 1.0 s |
| `rpm`, `rpm_rate`, `rpm_age` | RPM, RPM/s, s | Arduino | Reported speed and its derivative |
| `temp_c`, `temp_rate`, `temp_age` | °C, °C/s, s | Arduino | DHT11 temperature |
| `current_a`, `voltage_v` | A, V | Arduino | ACS712 and ZMPT101B readings |
| `plc_voltage_v`, `plc_current_a`, `plc_rpm`, `plc_temp_c`, `plc_power_w` | V, A, RPM, °C, W | Poller | PLC-reported copies (not ground truth) |
| `plc_mirror_age` | s | Poller | Age of the mirror reading |
| `pkt_rate`, `poll_rate`, `write_rate` | /s | Sniffer | All packets; valid reads; valid writes |
| `unknown_src_pkts`, `bad_fc_pkts`, `bad_addr_pkts`, `malformed_pkts`, `duplicate_pkts` | count per 1 s | Sniffer | Policy violations and exact repeats |
| `tcp_syn_rate`, `tcp_conns` | /s, count | Sniffer | SYN rate; live connections |
| `attack_run_id`, `label` | int, text | Store | From the in-process active run (unreliable; labels come from an offline join) |

Storage: Parquet frames in `data/<run_label>/<date>/frames_<HHMMSS>.parquet` (zstd, one complete file per 30 s), and SQLite `data/ids.db` with tables `attack_runs` (type, parameters, start and end), `incidents` (stage, alert type, confidence, evidence) and `stage_verdicts` (every verdict; a `skip` is stored as `ok = 0` with no alert type). The Stage 7 feature vector has 36 features: 24 raw (`current_a`, `voltage_v`, `rpm`, `rpm_rate`, `temp_c`, `temp_rate`, `heartbeat_rate`, `heartbeat_frozen`, the ten network counts and rates, the five `plc_*` values and a derived `coil_toggle_rate`) and 12 verdict features (an alert flag and a confidence for each of Stages 1–6), over seven classes.

# ANNEXURE F: GLOSSARY

Table F.1: Terms used in the report

| Term | Meaning |
|---|---|
| Allowlist | Source addresses permitted to write to the PLC |
| Bridge | Software that copies the real sensor readings onto PLC holding registers so they can be attacked and checked |
| Chronological split (per class) | Train on the first 70 % of each label's timeline and test on the last 30 % |
| Edge | A change of the commanded coil state between consecutive frames |
| Grace period | Time after a command during which the plant is not yet expected to agree with it |
| Latched RPM | The sensor fault in which reported speed stays near 19,000–20,000 RPM while the motor is off |
| Lockdown | Gateway state in which all writes are rejected, set by a physics FDIA alert |
| Mirror registers | Holding registers 1–5, carrying the copy of the sensor readings |
| Skip | A verdict meaning "could not evaluate": neither alert nor ok |
| Stealth margin | How far an attacker can move a value without a detector firing; for Stage 6e, the tolerance |
| Tier (T1, T2, T3) | Synthetic, recorded-replay and live verification |
| Unknown is not zero | A missing measurement is `None`, never 0 |
| Verdict | A stage's ok, alert or skip result for one tick |

# ANNEXURE G: REPOSITORY LAYOUT

The project is kept in a Git repository (`suhasadiga06/Major-Project`) with a branch-per-feature and pull-request workflow.

Table G.1: Repository structure

| Path | Contents |
|---|---|
| `plc-config/` | OpenPLC target program `scada_target.st`, Modbus address map, runtime settings |
| `ids/collectors/` | Poller, sniffer and Arduino collector |
| `ids/detectors/` | Stages 1–7 (`s1_network.py` to `s7_ml.py`) |
| `ids/` (top level) | Configuration, feature frame, pipeline, fusion, storage, FDIA bridge, gateway, lockdown, `netfix`, `doctor`, entrypoint |
| `ids/ml/` | Dataset construction and training for Stage 7 |
| `ids/dashboard/` | Flask IDS dashboard (port 5051) |
| `hmi/` | Flask operator HMI (port 5050) and PLC client |
| `attack/` | Attack scripts, menu, remote-run labelling |
| `docs/` | Detection design, rationale, wiring reference, project guide |
| `reports/` | This report, earlier reports, analysis scripts and figures |
| `data/` | Recorded frames, `ids.db` and the trained model (**git-ignored**) |

# ANNEXURE H: EXPERIMENT PROCEDURES

Common set-up for every experiment: run `python -m ids.netfix` and `python -m ids.doctor` on each laptop, start `python -m ids.run`, confirm the dashboard shows all collectors live, and note the start and end time of each run. Motor runs need the operator present and an explicit decision to start the motor.

Table H.1: Procedures for the final-evaluation experiments

| ID | Procedure | Recorded result |
|---|---|---|
| E1 | Apply refinements R1–R4. Leave the system running unattended for 6–12 h with the HMI switching the motor on and off at least 20 times at human intervals (at least 5 s apart). Log every operator action with its time. Count incidents per stage outside logged actions | Table 4.8 |
| E2 | From the IDS laptop, write one mirror register once per second for 30 s at 0.5, 2 and 5 times its tolerance, with the motor idle. Label each run with `attack/label_remote_run.py`. Record which stages alert and the first alert time | Table 4.12 |
| E3 | Run `stealthy_creep.py` for each register to at least three targets and durations; compare the first Stage 6 alert with the time the deviation leaves the tolerance band | Table 4.11 |
| E4 | Connect the IDS laptop to a switch port that mirrors the PLC's port. From Kali, run the unauthorised write, write flood, replay and a register scan (five runs each). Record the detecting stages | Table 4.21 |
| E5 | With `ATTACK_VIA_GATEWAY=1`, repeat all five attacks from Kali with the gateway OFF, then ON. Measure 1,000 read round trips directly and through the gateway, idle and during a write flood | Section 4.1.8 |
| E6 | Record at least three new sessions on different days (normal operation plus each trained attack class). Train on all sessions but one and test on the one left out, for each session | Table 4.17 |
| E7 | With the operator present and the motor guarded: turn the shaft by hand while commanded off; briefly restrain it while commanded on. Record Stage 6 alerts and timing | Section 4.1.5 |
| E8 | Run the motor and measure its speed with a tachometer or strobe; compare with the reported RPM and correct `SLOTS_PER_REV` if needed | Section 3.2.4 |

