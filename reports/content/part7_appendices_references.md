<!--
REPORT CONTENT - PART 7 of 7: Appendices A-G, consolidated list of figures and tables, final reference list, and (at the end, NOT for the report) assembly notes.
Sources: ids/config.yaml, ids/frame.py, ids/store.py, ids/ml/*, attack/*, plc-config/*, data/ids.db (queried 2026-09-26), reports/analysis/*.py.
Reference details for [7]-[9], [11], [22], [25], [26] and others marked (verified) were checked against the publishers' or agencies' pages on 2026-09-26; the rest are from memory/project notes and must be verified before submission.
-->

# APPENDIX A — CONFIGURATION AND THRESHOLD REFERENCE

All values are read from `ids/config.yaml` (committed, shared) and, for per-machine values only, `ids/config.local.yaml` (git-ignored). The *status* column says whether a value was set from recorded data ("calibrated"), from a design estimate ("estimate") or is unused ("reserved"). Sections and tables of the report where each value is discussed are in the last column.

## A.1 PLC and register map

| Key | Value | Meaning | Discussed |
|---|---|---|---|
| `plc.ip` | per-machine (Pi's DHCP address) | PLC address; the committed default may be stale | §3.2.5 |
| `plc.port` | 502 | Modbus TCP | §2.4.5 |
| `plc.unit_id` | 1 | Modbus unit ID (OpenPLC default; to be confirmed) | §3.2.1.5 |
| `plc.coil_ssr` | 0 | `%QX0.0`, `SSR_Control` | Table 3.1 |
| `plc.hr_heartbeat` | 0 | `%QW0`, free-running counter, 0–30000 | Table 3.1 |
| `plc.hr_voltage` / `hr_current` / `hr_rpm` / `hr_temp` / `hr_power` | 1 / 2 / 3 / 4 / 5 | Mirror registers `%QW1`–`%QW5` (× 10 V, × 100 A, RPM, × 10 °C, × 10 W) | Table 3.1 |

## A.2 Network, serial, frame and storage

| Key | Value | Notes |
|---|---|---|
| `network.ids_host` | per-machine | This laptop's address (IDS) or the IDS laptop's address (attack laptop) |
| `network.allowlist` | per-machine (`= [ids_host]`) | Sources allowed to write; gateway Rule A |
| `network.sniff_interface` | per-machine (`"Ethernet"` on the IDS laptop) | The adapter that holds `ids_host` |
| `network.sniff_bpf` | `tcp port 502` | Capture filter |
| `network.replay_window_s` | 60 | Stage 5 and Rule C memory |
| `serial.arduino.port` / `baud` | per-machine / 115200 | Sensor hub |
| `serial.pzem.enabled` | false | PZEM abandoned |
| `frame.rate_hz` | 10 | Feature-frame and pipeline rate |
| `storage.data_dir` / `db_path` / `run_label` | `data` / `data/ids.db` / `normal` | Parquet root, SQLite, sub-folder name |
| `dashboard.host` / `port` | `127.0.0.1` / 5051 | Loopback only |
| `gateway.enabled` / `listen_host` / `listen_port` / `state_path` | true / `0.0.0.0` / 5502 / `data/gateway_state.json` | Proxy settings |

## A.3 Detection thresholds

| Key | Value | Stage | Status | Basis (short) |
|---|---|---|---|---|
| `rpm_max` | 20,000 | 2 | calibrated | Running 16,000–16,841 + margin (was 3,000) |
| `temp_c_min` / `temp_c_max` | 15 / 45 | 2 | calibrated | Idle 26.9–36.8 °C; running ≈ 33.5–35 |
| `voltage_v_min` / `voltage_v_max` | 3.0 / 260 | 2 | calibrated (floor too tight) | Floor from idle 3.41 V; later idle readings reach 2.92 V (F-13) |
| `current_a_max` | 5.0 | 2 | estimate | Largest seen 2.29 A |
| `rpm_rate_max_per_s` | 30,000 | 3 | calibrated | Observed −7,343 to +23,521 (was 4,000) |
| `temp_rate_max_per_s` | 4 | 3 | calibrated | Steady −0.3 to +0.2 °C/s; left tight for DHT11 glitches |
| `heartbeat_rate_min_per_s` / `max_per_s` | 20 / 90 | 4 | calibrated | Observed 32.9–80.2 at calibration (was 30–70) |
| `heartbeat_frozen_after_s` | 1.0 | 4 | estimate | 50 scans |
| `poll_rate_max_per_s` | 55 | 4 | calibrated | Peak 37/s |
| `write_rate_max_per_s` | 5 | 4 | estimate | Baseline is 2/s from the bridge (F-16) |
| `tcp_conns_max` | 6 | 4 | calibrated | Peak 4 at calibration |
| `tcp_syn_rate_max_per_s` | 10 | 4 | calibrated | Peak 3/s (was 20) |
| `min_operator_gap_s` | 1.0 | 5 | estimate | No recorded human click timing |
| `state_grace_current_s` | 1.5 | 6a | calibrated | Current settles < 1 s |
| `state_grace_rpm_up_s` | 6.0 | 6a/6b | calibrated live | Was 4.0; two live false positives |
| `state_grace_rpm_down_s` | 15.0 | 6a/6b | calibrated live | Coast-down ≈ 8 s |
| `current_on_min_a` | 0.3 | 6a | calibrated | Idle 0.06 A, running 0.77 A |
| `rpm_on_min` | 1000 | 6a | calibrated | Stopped 0; running > 13,000 |
| `transient_rpm_rate_min` | 2,500 | 6b | calibrated | Jitter ≤ 1,188; transients > 10,000 |
| `plc_mirror_max_age_s` | 5.0 | 6c/6e | estimate | Bridge at 2 Hz |
| `fdia_voltage_tol_v` / `_pct` | 10.0 / 0.10 | 6e | estimate | Stealth margin (Table 4.14) |
| `fdia_current_tol_a` / `_pct` | 0.15 / 0.15 | 6e | estimate | |
| `fdia_rpm_tol_rpm` / `_pct` | 300 / 0.05 | 6e | estimate | |
| `fdia_temp_tol_c` | 2.5 | 6e | estimate | DHT11 ±2 °C |
| `fdia_power_tol_w` / `_pct` | 3.0 / 0.08 | 6c | estimate | |
| `rpm_running_min` / `rpm_stopped_max` | 200 / 20 | — | **reserved, unused** | Not read by any stage (6a uses `rpm_on_min`) |

A tolerance comparison is `|reported − truth| > max(floor, |truth| × pct)`.

---

# APPENDIX B — DATA SCHEMAS

## B.1 The feature frame (`ids/frame.py`)

Every field is `None` when not observed (never zero). Ages are seconds since the source last reported (∞ if never).

| Field | Type / unit | Source | Meaning |
|---|---|---|---|
| `ts` | float, epoch s | Pipeline | Frame assembly time |
| `coil0_cmd` | bool | Poller | Commanded SSR state read from the PLC |
| `coil0_cmd_age` | s | Poller | Age of that reading |
| `coil0_edge` | `off_to_on` / `on_to_off` | Pipeline | Transition detected between consecutive frames |
| `time_since_edge` | s | Pipeline | Since the last edge (∞ if none) |
| `heartbeat` | int, 0–30000 | Poller | PLC heartbeat register |
| `heartbeat_rate` | counts/s | Poller | Increments per second, wrap-corrected |
| `heartbeat_frozen` | bool | Poller | Unchanged for ≥ 1.0 s |
| `rpm`, `rpm_age`, `rpm_rate` | RPM, s, RPM/s | Arduino | Reported speed and its derivative |
| `temp_c`, `humidity`, `temp_age`, `temp_rate` | °C, %, s, °C/s | Arduino | DHT11 (humidity unused) |
| `current_a`, `voltage_v` | A, V | Arduino | ACS712, ZMPT101B |
| `power_w`, `pf` | — | (unused) | Not measured; `None` |
| `pzem_age` | s | Arduino | Age of the serial link (name kept from the PZEM design) |
| `plc_voltage_v`, `plc_current_a`, `plc_rpm`, `plc_temp_c`, `plc_power_w` | V, A, RPM, °C, W | Poller (mirror registers) | **PLC-reported** copies; not ground truth |
| `plc_mirror_age` | s | Poller | Age of that reading |
| `pkt_rate` | pkts/s | Sniffer | All Modbus/TCP packets, both directions |
| `poll_rate`, `write_rate` | reqs/s | Sniffer | Valid reads; valid writes |
| `unknown_src_pkts` | count / 1 s | Sniffer | Writes from a non-allowlisted source |
| `bad_fc_pkts`, `bad_addr_pkts`, `malformed_pkts` | count / 1 s | Sniffer | Policy violations |
| `duplicate_pkts` | count / 1 s | Sniffer | Exact `(src, txn, payload)` repeat within the window |
| `tcp_syn_rate`, `tcp_conns` | /s, count | Sniffer | SYN rate; live connections |
| `attack_run_id`, `label` | int, str | Store | From the in-process active run (unreliable; see §4.15.2 P1) |

## B.2 Storage

**Parquet frames.** `data/<run_label>/<YYYY-MM-DD>/frames_<HHMMSS>.parquet`, zstd-compressed, a complete closed file per 30-second flush; the schema is fixed from the dataclass's type hints.

**SQLite (`data/ids.db`).**

| Table | Columns |
|---|---|
| `attack_runs` | `id`, `attack_type`, `params` (JSON), `start_ts`, `end_ts`, `notes` |
| `incidents` | `id`, `ts`, `stage`, `alert_type`, `confidence`, `evidence` (JSON), `attack_run_id` |
| `stage_verdicts` | `id`, `ts`, `stage`, `ok`, `alert_type`, `confidence`, `attack_run_id` (a `skip` is stored as `ok = 0` with no `alert_type`) |

At the time of writing the database holds 73 attack runs, about 2.2 million stage verdicts and about 32,000 incidents (a large share of the incidents are development artefacts; see §4.5 D5).

**Gateway state file.** `data/gateway_state.json`: `{"security_enabled": bool, "lockdown": bool}`.

## B.3 The Stage 7 feature vector (36 features)

*Raw (24):* `current_a`, `voltage_v`, `rpm`, `rpm_rate`, `temp_c`, `temp_rate`, `heartbeat_rate`, `heartbeat_frozen`, `pkt_rate`, `poll_rate`, `write_rate`, `tcp_conns`, `tcp_syn_rate`, `unknown_src_pkts`, `bad_fc_pkts`, `bad_addr_pkts`, `malformed_pkts`, `duplicate_pkts`, `plc_voltage_v`, `plc_current_a`, `plc_rpm`, `plc_temp_c`, `plc_power_w`, `coil_toggle_rate` (dataset-derived: coil edges per second over the trailing second).

*Verdicts (12):* `s1_alert`, `s1_confidence`, … `s6_alert`, `s6_confidence`.

*Classes (7):* `normal`, `recon_scan`, `replay`, `fdia_inject`, `stealthy_creep`, `dos_read_flood`, `dos_conn_flood`.

## B.4 Modbus function-code policy

| Function code | Name | Sniffer / Stage 1 | Gateway (switch ON) |
|---|---|---|---|
| 1, 3, 4 | Read coils / holding / input registers | Allowed from any source if within the map | Allowed from allowlisted sources; **rejected** from others |
| 2 | Read discrete inputs | Always `bad_addr` (no such object) | As above |
| 5, 15 | Write coil(s) | Coil 0 only; allowlisted source only | Allowlisted only; and not during lockdown |
| 6, 16 | Write register(s) | Mirror registers only (never the heartbeat); allowlisted only | Allowlisted only; and not during lockdown |
| any other | — | `bad_fc` | From an allowlisted source, passed to the PLC (the gateway parses only the header and function code, so it does not police function codes as such); from any other source, rejected by Rule A |

---

# APPENDIX C — ATTACK SCRIPT CATALOGUE

All scripts read the same configuration as the IDS, run **dry by default**, and need `--yes` to touch the PLC. Set `ATTACK_VIA_GATEWAY=1` to route any of them through the gateway. All are launched through `attack/menu.py` (interactive, or `python attack/menu.py <name> <flags>`). Each records an `attack_runs` row when the IDS database is on the same machine; remote runs are labelled afterwards with `attack/label_remote_run.py`.

| Script (menu name) | What it does | Flags (defaults) | Actuates the motor? | Runs in dataset | Primary stage | Gateway (ON) |
|---|---|---|---|---|---|---|
| `unauthorized_write.py` (`unauthorized-write`) | Writes coil 0 directly, identical on the wire to an operator command | `--state on/off/toggle` (on), `--count` (1), `--interval` (1.0 s) | **Yes** | 6 (5 from Kali) | 1 (source IP) | Rejected (Rule A) |
| `dos_flood.py` (`write-flood`) | Toggles coil 0 at up to 5/s (hard cap), leaves the coil OFF at the end | `--duration` (5 s) | **Yes** | 6 (5 from Kali) | 4 | Rejected (Rule A) |
| `replay.py` (`replay`) | Hand-crafts one read-coils request with transaction ID `0xBEEF` and resends the identical bytes over fresh connections | `--repeats` (5), `--interval` (1.0 s) | No (read only) | 19 | 5 | First allowed, repeats rejected (Rule C); from a non-allowlisted source, all rejected (Rule A) |
| `fdia_inject.py` (`fdia-inject`) | Writes a fake value to one mirror register, optionally rewriting it every 100 ms for `--hold` seconds (faster than the bridge's 2 Hz) | `--register voltage/current/rpm/temp/power`, `--value`, `--hold` (0) | No (never touches coil 0) | 17 | 6 | Rejected (Rule A) |
| `stealthy_creep.py` (`stealthy-creep`) | Ramps a mirror register linearly from its real value to `--target` in steps at 5 Hz | `--register`, `--target`, `--duration` (20 s) | No | 4 | 6 | Rejected (Rule A) |

**Retired live scripts (kept as historical data):** `recon_scan.py` (address sweeps; 11 runs with `addr_range` 12–40 and `delay` 0.01–0.05 s) and the read-flood (5 runs, 60–300 reads/s over 10 connections) and connection-flood (5 runs, 8–25 connections) modes of `dos_flood.py`. Removed on 2026-09-18 because their detection depends on the passive sniffer seeing an external host's traffic (§4.18).

**Run parameters used** (from `attack_runs`): `fdia_inject`: voltage 22/250/999 V, current 0/0.35/5 A, RPM 600/16,000, temperature 5/42 °C, holds 2–6 s. `stealthy_creep`: voltage → 30 V, current → 1.0 A, RPM → 3,000, temperature → 45 °C, each over 10 s. `replay`: 3–20 repeats at 0.2–1.5 s intervals.

---

# APPENDIX D — REPRODUCING THE RESULTS

## D.1 Environment and start-up

```
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt          # Python 3.11+; Npcap installed for the sniffer
python -m ids.netfix                      # every session, every laptop
python -m ids.doctor                      # read-only preflight
python -m ids.run                         # pipeline + bridge + gateway + dashboard (:5051)
python hmi/app.py                         # HMI (:5050)
python attack/menu.py                     # on the attack laptop
```

## D.2 Regenerating each analysis in the report

All scripts are read-only with respect to `data/` and never overwrite the deployed model. **`python -m ids.ml.train` does overwrite `data/models/stage7_rf.joblib`; use the analysis scripts below instead when only evaluating.**

| Script | Regenerates |
|---|---|
| `reports/analysis/chapter4_analysis.py` | Figures 4.1–4.3; the replay audit (Tables 4.8–4.9 counts) |
| `reports/analysis/chapter4b_ml_analysis.py` | Tables 4.16–4.19 (splits, `min_samples_leaf` sweep, hold-out, ablation) |
| `reports/analysis/chapter4b_figures.py` | Figures 4.4 and 4.5 |
| `reports/analysis/chapter4c_gateway_tests.py` | Tables 4.24–4.26 (rule matrix, lockdown, end-to-end, latency) |

Some figures in Chapter 4 (Tables 4.2–4.4, 4.12, 4.13, 4.21, 4.27, 4.29) were produced by short queries over `data/ids.db` and the frames, described in the text; the queries follow directly from the definitions given there.

## D.3 The data are not in the repository

The `data/` directory (frames, `ids.db`, the model) is git-ignored, so **the recorded dataset exists only on the machine(s) that recorded it.** The analyses above cannot be re-run from a clean clone. Archive `data/` (for example as a compressed release or a shared drive folder) together with the report, together with the model file and a note of the date and git commit. Five Parquet files in `data/normal/` are unreadable and are skipped by the loader.

---

# APPENDIX E — GLOSSARY

| Term | Meaning |
|---|---|
| **Active defense / gateway** | The Modbus proxy that rejects requests according to policy, as opposed to the passive IDS that only alerts |
| **Allowlist** | The list of source addresses permitted to write to the PLC |
| **Alert / incident** | A stage's per-tick verdict of "alert" / the fused record written when at least one non-shadow stage alerts |
| **Bridge** | `ids/bridge.py`: copies the real sensor readings onto PLC holding registers so that they can be attacked and checked |
| **Chronological split (per class)** | Train on the first 70 % of each label's timeline, test on the last 30 % |
| **Collector** | A background thread owning one input source and exposing its latest reading |
| **Edge** | A change of the commanded coil state between consecutive frames |
| **Feature frame** | The 10 Hz record every detector reads |
| **Grace period** | Time after a command during which the plant is not yet expected to agree with it |
| **Heartbeat** | The PLC register that increments every scan; frozen means the runtime is not scanning |
| **Latched RPM** | The sensor fault in which the reported speed stays near 19,000–20,000 RPM while the motor is off |
| **Lockdown** | The state in which the gateway rejects all writes, set by a physics FDIA alert |
| **Mirror registers** | Holding registers 1–5, carrying the copy of the sensor readings |
| **Physics validation** | Stage 6: comparing commanded state and PLC-reported values against the independent sensors |
| **Shadow mode** | A stage is computed and logged but excluded from raising incidents |
| **Skip** | A verdict meaning "could not evaluate": neither alert nor OK |
| **Stealth margin** | How far an attacker can move a value without a detector firing; for Stage 6e, the tolerance |
| **Tolerance band** | `max(absolute floor, relative percentage of the true value)` |
| **Tier (T1/T2/T3)** | Synthetic, recorded-replay and live verification |
| **Unknown ≠ zero** | The rule that a missing measurement is `None`/`NaN`, never 0 |
| **Verdict** | A stage's `ok` / `alert` / `skip` result for one tick |

---

# APPENDIX F — MASTER LISTS OF FIGURES AND TABLES

(Page numbers to be inserted at assembly. Chapter-local numbers as used in the text; tables and figures will be renumbered globally in the final document only if the college template requires it.)

## F.1 List of figures

| Figure | Description | Page |
|---|---|---|
| Figure 1.1 | Position of the testbed in the Purdue-style ICS hierarchy | |
| Figure 1.2 | Taxonomy of intrusion-detection approaches and where the seven stages sit | |
| Figure 1.3 | The build–calibrate–verify cycle | |
| Figure 3.1 | System block diagram: physical process, SCADA/PLC and intrusion detection | |
| Figure 3.2 | Security Gateway request sequence (rules A, L, C) | |
| Figure 4.1 | Recorded motor start and stop transients (RPM and current) | |
| Figure 4.2 | Heartbeat-rate and network-rate distributions against their ceilings | |
| Figure 4.3 | Measured operating envelope: idle versus running | |
| Figure 4.4 | PLC-reported copy lagging the direct sensors at a coil edge | |
| Figure 4.5 | Stage 7 confusion matrix and feature-group ablation | |

Figures still to be produced or captured: **Figure 3.1** (redraw `reports/figure_3_1_block_diagram.png` to include the gateway, the bridge and the four channels); **Figures 1.1, 1.2, 1.3, 3.2** (diagrams described in the text); a photograph of the bench, the mains wiring, the sensor mounting and the relay/driver board; screenshots of the IDS dashboard (idle, during an FDIA attack with the direct and PLC-reported traces diverging, and with the lockdown banner) and of the HMI (idle and running).

## F.2 List of tables

| Table | Title | Page |
|---|---|---|
| Table 1.1 | Selected real-world ICS incidents and what each implies for detection | |
| Table 1.1a | SDG mapping | |
| Table 1.2 | Comparison of intrusion-detection approaches against the threats studied here | |
| Table 1.3 | Threat model | |
| Table 1.4 | Traceability from objectives to chapters | |
| Table 1.5 | Scope decisions and their rationale | |
| Table 2.1 | Hardware bill of materials | |
| Table 2.2 | Software and tools | |
| Table 2.3 | Key rates and latencies | |
| Table 2.4 | Measured operating envelope (from recorded normal-operation sessions) | |
| Table 2.5 | Summary of calibrated thresholds | |
| Table 3.1 | Modbus / PLC register map (the contract between `ids/`, `attack/` and `hmi/`) | |
| Table 3.2 | Raspberry Pi GPIO pin mapping | |
| Table 3.3 | High-voltage connections and why each is made as it is | |
| Table 3.4 | Sensor hub summary | |
| Table 3.5 | Sensor findings and their status | |
| Table 3.6 | Per-machine values and how each is set | |
| Table 3.7 | Structure of the `ids/` package | |
| Table 3.8 | Sniffer classification policy (requests *to* the PLC only) | |
| Table 3.9 | Feature-frame field groups | |
| Table 3.10 | The seven stages at a glance | |
| Table 3.11 | IDS dashboard API | |
| Table 3.12 | Which test exercises which stage | |
| Table 4.1 | Development timeline | |
| Table 4.2 | Coverage of the non-attack recordings | |
| Table 4.3 | Measured behaviour in the two plant states | |
| Table 4.4 | Start and stop transients | |
| Table 4.5 | Data-pipeline defects | |
| Table 4.6 | Calibration of Stages 2 and 3 | |
| Table 4.7 | Calibration of Stage 4 | |
| Table 4.8 | Replay of the non-attack recordings, Stages 1–5 | |
| Table 4.9 | Classification of the Stage 1–5 episodes | |
| Table 4.10 | What Part A established | |
| Table 4.11 | Stage 6 parameters | |
| Table 4.12 | Mirror lag at coil edges | |
| Table 4.13 | Detection of the FDIA attacks by run | |
| Table 4.14 | Stealth margin: predicted against observed detection time for `stealthy_creep` | |
| Table 4.15 | The labelled runs | |
| Table 4.16 | Train and test rows | |
| Table 4.17 | `min_samples_leaf` sweep | |
| Table 4.18 | Stage 7 hold-out results | |
| Table 4.19 | Feature-group ablation of Stage 7 | |
| Table 4.20 | The deployed model on later data | |
| Table 4.21 | Live Stage 7 alert rate on non-attack frames, by data condition | |
| Table 4.22 | What Part B established | |
| Table 4.23 | Before/after behaviour of the five live attacks | |
| Table 4.24 | Rule-matrix results, `Gateway._evaluate` | |
| Table 4.25 | Lockdown trigger tests, `LockdownController.consider` | |
| Table 4.26 | Added round-trip latency | |
| Table 4.27 | Write attacks: same-laptop versus Kali, sniffer-derived and state-derived signals | |
| Table 4.28 | Which channel each stage's evidence depends on | |
| Table 4.29 | Runs in which each stage raised at least one alert | |
| Table 4.30 | Credible detection of each attack by its primary evidence | |
| Table 4.31 | Effect of Stage 6 on run-level detection | |
| Table 4.32 | Findings register | |
| Table 5.1 | Objectives and outcomes | |
| Table 5.2 | Answers to the questions of Section 1.5 | |
| Table 5.3 | Prioritised future work | |

---

# APPENDIX G — ITEMS REQUIRED BY THE DEPARTMENT TEMPLATE

The college template lists three further appendices. They cannot be prepared from the project files and are left to the team:

| Appendix | Content | Status |
|---|---|---|
| I | Plagiarism report | To be generated from the final text |
| II | Details of publication (if any) | To be supplied |
| III | Poster | To be prepared |

---

# REFERENCES

Entries marked (v) were checked against the publisher's or agency's page on 2026-09-26; the others should be checked against the source before submission. Numbering follows first citation in Chapter 1; entries [23]–[28] were added when the working list was consolidated.

**Standards, specifications and agency documents**

[1] Modbus Organization, *MODBUS Application Protocol Specification V1.1b3*, 2012; and *MODBUS Messaging on TCP/IP Implementation Guide V1.0b*, 2006.

[12] K. Stouffer, M. Pease, C. Tang, T. Zimmerman, V. Pillitteri, S. Lightman, A. Hahn, S. Saravia, A. Sherule, M. Thompson, *Guide to Operational Technology (OT) Security*, NIST Special Publication 800-82 Rev. 3, Sept. 2023 (v). Also: IEC 62443 series, *Industrial communication networks — IT security for networks and systems*.

[15] R. M. Lee, M. J. Assante, T. Conway, *Analysis of the Cyber Attack on the Ukrainian Power Grid*, E-ISAC and SANS ICS, 18 Mar. 2016 (v).

[17] CISA and FBI, *Alert AA21-131A: DarkSide Ransomware: Best Practices for Preventing Business Disruption from Ransomware Attacks*, 11 May 2021 (v).

[25] CISA, FBI, EPA and MS-ISAC, *Alert AA21-042A: Compromise of U.S. Water Treatment Facility*, Feb. 2021 (v).

[27] IEC 60870-5-104, *Telecontrol equipment and systems — Part 5-104: Transmission protocols — Network access for IEC 60870-5-101 using standard transport profiles*.

[28] IEC 61131-3, *Programmable controllers — Part 3: Programming languages*.

**Industrial-control-system security literature**

[2] A. A. Cárdenas, S. Amin, Z.-S. Lin, Y.-L. Huang, C.-Y. Huang, S. Sastry, "Attacks against process control systems: risk assessment, detection, and response," *Proc. ACM ASIACCS*, 2011.

[3] D. Hadžiosmanović, R. Sommer, E. Zambon, P. H. Hartel, "Through the Eye of the PLC: Semantic Security Monitoring for Industrial Processes," *Proc. ACSAC*, 2014.

[4] D. I. Urbina, J. A. Giraldo, A. A. Cárdenas, N. O. Tippenhauer, J. Valente, M. Faisal, J. Ruths, R. Candell, H. Sandberg, "Limiting the Impact of Stealthy Attacks on Industrial Control Systems," *Proc. ACM CCS*, 2016.

[5] N. Goldenberg, A. Wool, "Accurate modeling of Modbus/TCP for intrusion detection in SCADA systems," *Int. J. Critical Infrastructure Protection*, vol. 6, no. 2, pp. 63–75, 2013 (v).

[6] T. Morris, W. Gao, "Industrial Control System Traffic Data Sets for Intrusion Detection Research," in *Critical Infrastructure Protection VIII*, IFIP AICT vol. 441, Springer, 2014 (v).

[7] J. Goh, S. Adepu, K. N. Junejo, A. Mathur, "A Dataset to Support Research in the Design of Secure Water Treatment Systems," *Proc. CRITIS*, 2016.

[8] N. Falliere, L. O. Murchu, E. Chien, *W32.Stuxnet Dossier*, Symantec, Feb. 2011.

[9] A. P. Mathur, N. O. Tippenhauer, "SWaT: a water treatment testbed for research and training on ICS security," *Proc. CySWater*, 2016.

[10] Y. Liu, P. Ning, M. K. Reiter, "False data injection attacks against state estimation in electric power grids," *ACM Trans. Information and System Security*, vol. 14, no. 1, 2011.

[11] M. Conti, D. Donadel, F. Turrin, "A Survey on Industrial Control System Testbeds and Datasets for Security Research," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 4, pp. 2248–2294, 2021, doi:10.1109/COMST.2021.3094360 (v).

[13] A. Di Pinto, Y. Dragoni, A. Carcano, "TRITON: The First ICS Cyber Attack on Safety Instrument Systems," *Black Hat USA*, 2018.

[14] R. Langner, "Stuxnet: Dissecting a Cyberwarfare Weapon," *IEEE Security & Privacy*, vol. 9, no. 3, 2011.

[16] A. Cherepanov, *WIN32/INDUSTROYER: A new threat for industrial control systems*, ESET, June 2017.

[18] M. Cheminod, L. Durante, A. Valenzano, "Review of security issues in industrial networks," *IEEE Trans. Industrial Informatics*, vol. 9, no. 1, 2013.

[19] R. Mitchell, I.-R. Chen, "A survey of intrusion detection techniques for cyber-physical systems," *ACM Computing Surveys*, vol. 46, no. 4, 2014.

[22] T. R. Alves, T. Morris, "OpenPLC: An IEC 61131-3 compliant open source industrial controller for cyber security research," *Computers & Security*, vol. 78, pp. 364–379, 2018, doi:10.1016/j.cose.2018.07.007 (v).

[23] W. Aoudi, M. Iturbe, M. Almgren, "Truth Will Out: Departure-Based Process-Level Detection of Stealthy Attacks on Control Systems," *Proc. ACM CCS*, 2018.

[24] C. M. Ahmed, V. R. Palleti, A. P. Mathur, "WADI: a water distribution testbed for research in the design of secure cyber physical systems," *Proc. CySWATER*, 2017.

**Machine learning**

[20] L. Breiman, "Random Forests," *Machine Learning*, vol. 45, no. 1, pp. 5–32, 2001.

[21] F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," *J. Machine Learning Research*, vol. 12, pp. 2825–2830, 2011.

[26] P. Geurts, D. Ernst, L. Wehenkel, "Extremely randomized trees," *Machine Learning*, vol. 63, no. 1, pp. 3–42, 2006, doi:10.1007/s10994-006-6226-1 (v).

**Software, hardware and tool documentation** (URLs and access dates to be filled by the team)

[29] OpenPLC Project, *OpenPLC v3 runtime and editor*, openplc.org. [FILL: version, access date]

[30] pymodbus project documentation, version 3.x. [FILL]

[31] Scapy project documentation, version 2.5+; Npcap (Nmap Project). [FILL]

[32] Flask documentation, version 3.x (Pallets Projects). [FILL]

[33] Raspberry Pi Ltd, *Raspberry Pi 3 Model B* product documentation. [FILL]

[34] Arduino, *Arduino Uno Rev3* product documentation (ATmega328P datasheet, Microchip). [FILL]

[35] Allegro MicroSystems, *ACS712 fully integrated, Hall-effect-based linear current sensor IC* datasheet. [FILL]

[36] ZMPT101B voltage transformer module datasheet. [FILL]

[37] Aosong, *DHT11 humidity and temperature sensor* datasheet. [FILL]

[38] Fotek, *SSR-40DA solid-state relay* datasheet; D4184 MOSFET trigger module documentation. [FILL]

[39] Kali Linux documentation (OffSec); Oracle VirtualBox documentation. [FILL]

---
---

# ASSEMBLY NOTES (for the team and the assembler; NOT part of the report)

## What is still needed from the team before submission

1. **Identity fields:** the three USNs (currently `[USN]`), the guide's designation, and the acknowledgement text.
2. **Every `[FILL]` in Part 2:** RCCB and MCB ratings, motor make and nameplate, Raspberry Pi OS and OpenPLC versions, laptop specifications, the D4184's VCC rail, the slot and magnet count on the speed-sensor disc, the confirmed Modbus unit ID.
3. **Figures:** redraw Figure 3.1; draw Figures 1.1–1.3 and 3.2; take the bench photographs and dashboard/HMI screenshots (Appendix F.1).
4. **References:** verify every entry not marked (v); fill the tool and datasheet entries [29]–[39].
5. **Department items:** plagiarism report, publication details and poster (Appendix G).
6. **Archive the dataset:** `data/` is not in git (Appendix D.3).
7. **Read the flagged claims** in Chapters 3–5 that are marked **[Inf]** or "not shown", and decide whether the guide's expectations require the two missing experiments (clean unattended recording; quiet-FDIA attacker) before submission.

## What the assembler must do

1. **Numbering:** tables and figures are chapter-local. Fix the out-of-order and lettered ones (Table 1.1a; Table 1.4 defined after 1.5; Part 1's reference list is superseded by the list above, which renumbers `5b`→[23] and `8b`→[24]).
2. **Cross-references** of the form "Section 3.2.7.4", "Table 4.14" and "F-12" must be checked against the final numbering.
3. **Convert** the Markdown to the college .docx template. The earlier `reports/build_report.py` builds from an unpacked template in a temporary folder that no longer exists, and contains stale claims (induction motor; Stage 7 in shadow mode); it should not be reused as is. The `docx` skill or `python-docx` with the college template's styles is the safer route.
4. **Length:** the six chapters total about 43,000 words plus Part 7, which is far above the 50-page target. If the department caps length, the candidates to move to appendices are Section 3.2.4 detail, Tables 3.7–3.12, Section 4.3, Table 4.32 and Appendix material already here.

## Decisions taken while writing that the team may want to reverse

- The report describes the code as it is, not as CLAUDE.md describes it (IDS dashboard theme; Stage 7 model type; gateway Rule A reading; see the end of Part 3).
- It states openly that there is no measured false-positive rate and that the "only physics catches injection" claim is not demonstrated.
- It reports, rather than fixes, the code defects found (Table 4.32, F-11, F-12, F-13, F-14, F-21).
