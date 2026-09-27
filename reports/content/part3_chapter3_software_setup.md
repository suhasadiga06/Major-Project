<!--
REPORT CONTENT - PART 3 of 7: Chapter 3, software half
(3.2.5 network + configuration, 3.2.6 detection pipeline, 3.2.7 active-defense gateway, 3.2.8 dashboard + HMI, 3.3 experimental setup)
Written directly from the source in ids/, hmi/, attack/ (read 2026-09-26), not only from CLAUDE.md. Where the code and CLAUDE.md
disagree, the CODE is described and the disagreement is listed at the end of this file.
Section numbers continue from Part 2 (3.2.4 was the Arduino sensor hub). Figure/table numbers are chapter-local; renumbered globally at assembly.
-->

### 3.2.5 Network architecture and configuration management

#### 3.2.5.1 The network as deployed

All three machines and the Pi share one network: the college WiFi, GAT-Connect. Two properties of that network shaped the design.

**Peer-to-peer traffic works.** SSH between laptops and the Pi, and direct Modbus TCP to port 502, were both confirmed. Some campus WiFi deployments isolate clients from one another, which would have made the project impossible without a separate access point or a mobile hotspot; this one does not.

**Addresses drift.** Every address on the network is assigned by DHCP and changes without warning: the Pi's lease is renewed or lost on reboot, the IDS laptop switches between its Ethernet and Wi-Fi adapters, the Arduino enumerates on a different COM port after a re-plug, and the role of "IDS laptop" itself moves between machines. Because the source-IP allowlist, the sniffer's adapter name and the attack scripts' target all depend on those values, an out-of-date address breaks the system silently.

A related, easily-missed detail is *which adapter carries the traffic*. The Pi is only on WiFi, but the IDS laptop reaches it through its **Ethernet** adapter. Verified with the operating system's route lookup (`Find-NetRoute -RemoteIPAddress <plc.ip>`), traffic to the Pi's subnet leaves through the Ethernet NIC, not the WiFi adapter. The sniffer must therefore listen on `"Ethernet"`. Listening on the wrong adapter does not produce an error: it simply captures nothing, so Stages 1, 4 and 5 would see a permanently quiet network and report "OK".

#### 3.2.5.2 Two-layer configuration

Hand-editing a single shared configuration file for these values caused the same four mistakes repeatedly during development:

1. a stale `ids_host` (the laptop's IP had changed);
2. `ids_host` and the allowlist out of step, so that the gateway rejected the IDS laptop's *own* writes when switched ON;
3. the wrong `sniff_interface` after a cable/WiFi switch;
4. a stale `arduino.port`.

The remedy (implemented 2026-09-19) separates values by who owns them:

| Layer | File | In Git? | Contents |
|---|---|---|---|
| **Shared** | `ids/config.yaml` | Yes | Thresholds, PLC register map, ports, defaults. Per-machine slots hold the literal `REPLACE_ME` |
| **Per-machine** | `ids/config.local.yaml` | **No** (git-ignored) | `network.ids_host`, `network.allowlist`, `network.sniff_interface`, `serial.arduino.port`, and `plc.ip` if the Pi has moved |

`ids/config.py` loads the shared file and **deep-merges** the local file over it: nested dictionaries merge key by key, while scalars and lists are replaced outright, so a local allowlist *is* the allowlist and is never appended to the shared one. The attack scripts use the same loader, so they see the same view. Any value still equal to `REPLACE_ME` after merging produces a warning at load time naming the offending keys.

#### 3.2.5.3 `ids.netfix`, `ids.doctor` and the start-up guard

Three tools, sharing one detection module (`ids/netdetect.py`), remove the need to hand-edit anything.

**`python -m ids.netfix`** writes the local file. It is run at the start of every session on every laptop, and asks first whether the machine is the IDS laptop:

- On the **IDS/HMI laptop** it detects the laptop's own address as *the address the operating system would use to reach the PLC*. It obtains this with a UDP `connect()` to the PLC's IP, which selects a route and returns the local socket address without sending any packet. It then finds the adapter that holds that address (from scapy's interface list), and locates the Arduino's COM port by USB vendor ID (Arduino's `0x2341`) or by a "USB-serial"/"CH340" description, never a Bluetooth virtual port. The operator only presses Enter to accept each value. The allowlist is set to the detected address, so it is in step with `ids_host` *by construction*.
- On the **attack laptop** it cannot detect another machine's address, so the operator types the IDS laptop's current IP (which the dashboard shows beside the gateway switch). It then tests whether the gateway answers on that address and, if not, prints the Windows Firewall rule that must be added on the IDS laptop (inbound TCP 5502).
- In either case it asks for a new PLC address **only if** the configured one does not answer on port 502.

**`python -m ids.doctor`** is the read-only counterpart. It checks that the PLC is reachable, that `ids_host` is one of this machine's real addresses and is on the allowlist, that the configured Arduino port exists, and that the sniff interface both exists and actually holds the laptop's address. Each failure prints the fix.

**`ids.run` start-up guard.** On start-up the pipeline runs the same checks and logs a warning, naming the problem and the command to fix it, if the configuration is unset, stale, or pointing the sniffer at the wrong adapter. The purpose is to convert a class of silent failures (a sniffer that sees nothing; a gateway that blocks its own operator) into loud ones.

What still needs a human: (a) if the Pi's address changes, each laptop needs the new `plc.ip` (`netfix` prompts for it), and the durable fix is a static address or a DHCP reservation for the Pi high in the subnet with a stable hostname (`scada-plc`); (b) the attack laptop cannot discover the IDS laptop's address; (c) the gateway's inbound firewall rule on the IDS laptop.

**Table 3.6 — Per-machine values and how each is set**

| Value | Set by | Why it drifts |
|---|---|---|
| `plc.ip` | `netfix` (only if unreachable) | Pi DHCP lease |
| `network.ids_host` | `netfix` (auto on IDS laptop; typed on Kali) | Ethernet ↔ WiFi, DHCP, which laptop hosts the IDS |
| `network.allowlist` | `netfix` (= `ids_host`) | Follows `ids_host` |
| `network.sniff_interface` | `netfix` (adapter holding `ids_host`) | Cable/WiFi switch |
| `serial.arduino.port` | `netfix` (USB VID/description) | Re-plug, different USB port |

### 3.2.6 The detection pipeline

#### 3.2.6.1 Module map

**Table 3.7 — Structure of the `ids/` package**

| Module | Role |
|---|---|
| `config.py`, `config.yaml`, `config.local.yaml` | Configuration (Section 3.2.5) |
| `frame.py` | `FeatureFrame`, the one record every detector consumes |
| `collectors/base.py` | Collector contract (thread, latest reading, age, retry) |
| `collectors/poller.py` | Active Modbus TCP client (coil 0, heartbeat, mirror registers) |
| `collectors/sniffer.py` | Passive Modbus/TCP capture and per-window classification |
| `collectors/arduino.py` | Serial parser for the sensor hub |
| `detectors/base.py` | `Detector` and `Verdict` types |
| `detectors/s1_network.py` … `s7_ml.py` | The seven stages |
| `fusion.py` | Verdicts → incidents |
| `pipeline.py` | The 10 Hz loop: assemble → detect → fuse → lockdown → store |
| `store.py` | Parquet frame store and SQLite records |
| `bridge.py` | FDIA mirror writer |
| `gateway.py`, `lockdown.py` | Active defense (Section 3.2.7) |
| `dashboard/` | Flask operator view (Section 3.2.8) |
| `ml/dataset.py`, `ml/train.py` | Dataset construction and training for Stage 7 |
| `netdetect.py`, `netfix.py`, `doctor.py` | Network tooling (Section 3.2.5) |
| `run.py` | Entrypoint: `python -m ids.run` |

The whole package is about 3,600 lines of Python plus the front-end.

#### 3.2.6.2 The collector contract

Each of the three input sources is a **collector**: a small class that owns one source, runs a background thread, and keeps only its *latest* reading (with the time it was taken) behind a lock. The frame assembler calls `snapshot()` once per tick to obtain a plain dictionary. The contract in `collectors/base.py` is deliberately strict:

- `snapshot()` **never blocks and never raises.** If the source is dead it returns what it last had, with an `age` that keeps growing. A downstream stage can therefore tell "the value is zero" from "the value is old".
- A collector that cannot open its device logs a warning and **retries every two seconds**. The pipeline keeps running in a degraded state instead of dying. This is what "Arduino not plugged in" looks like operationally.
- Repeated identical errors are logged in full once and then as one-line warnings. This was added after a persistent COM-port failure dumped a stack trace every two seconds and buried every other log line.
- Because each collector has its own thread and lock, a serial hiccup on the Arduino cannot stall the Modbus poller, and vice versa.

**The poller.** This is the IDS's own legitimate Modbus client. Each tick it reads coil 0 and then reads the contiguous block of holding registers 0–5 (heartbeat plus the five mirror registers) in a **single round trip** rather than six. It decodes the registers as signed 16-bit integers, divides by the documented scale factors, and computes a heartbeat rate (counts per second, correcting for the 30000 → 0 wrap) and a `heartbeat_frozen` flag if the counter has not changed for the configured 1.0 s. If the block read fails (for example, because a Pi running an older program rejects the addresses), it **falls back to reading the heartbeat alone**, so that coil state and liveness reporting are not lost along with the mirror fields. The transition between "mirror readable" and "not readable" is logged once, not every tick. The poller has no visibility of anyone else's traffic; that is the sniffer's job.

**The sniffer.** A scapy `AsyncSniffer` on the configured adapter with the filter `tcp port 502`, requiring Npcap on Windows. A callback on the capture thread parses each TCP segment's MBAP header and PDU and appends a categorised event to a rolling one-second window. Every tick the window is reduced to counts and rates. The classification policy is the code form of Stage 1:

**Table 3.8 — Sniffer classification policy (requests *to* the PLC only)**

| Test | Category | Rationale |
|---|---|---|
| Segment shorter than an MBAP header plus function code; protocol ID ≠ 0; length field ≠ payload | `malformed` | A structural failure, distinct from a well-formed but disallowed request |
| Function code not in {1, 2, 3, 4, 5, 6, 15, 16} | `bad_fc` | This target never uses any other |
| Write function code (5, 6, 15, 16) from a source not on the allowlist | `unknown_src` | Reads are allowed from any source; only writes are gated by the allowlist |
| Function code 2 (read discrete inputs) | `bad_addr` | No discrete inputs exist on this map |
| Coil function (1, 5, 15) addressing anything but coil 0 | `bad_addr` | Only coil 0 is real |
| Register write (6, 16) not addressing a mirror register | `bad_addr` | `hr_heartbeat` is PLC-owned; it is never a legitimate write target |
| Register read (3, 4) whose whole `[addr, addr+count)` falls outside registers 0–5 | `bad_addr` | Lets the poller's block read pass, rejects sweeps beyond the map |
| Otherwise valid request whose exact `(source, transaction ID, payload)` was seen before within the replay window | `duplicate` | Stage 5's replay signature |
| Otherwise valid read / write | `poll` / `write` | Legitimate traffic, counted for rates |

Two further pieces of state exist. TCP **SYN** segments (SYN without ACK) and the set of live four-tuples are counted for the SYN-rate and connection-count features. **Retransmit suppression** records the sequence number of every request segment already seen, so that a TCP retransmit, or a segment captured twice, is not mistaken for a replay: a real replay is a *new* segment.

The **replay cache** went through two designs, and both are part of the record. The first keyed on `(source, transaction ID)` alone and produced false alarms, because the poller, the FDIA bridge and the HMI all count transaction IDs from 1 on their own long-lived connections and therefore legitimately repeat the same `(source, txn, payload)`. The fix keys on the **TCP connection** as well: `(source, source port, txn ID)`. That change left one blind spot: an attacker who replays a captured request over a *fresh* connection never repeats the source port. A second, narrower rule restores that case: a `(source, txn, payload)` repeat is also a replay if it is the **first request on a newly-seen connection** (a SYN was observed), it does not have transaction ID 1 (which every legitimate pymodbus client opens with), and the previous sighting was from a different source port. The trade-off, documented rather than hidden, is that a replay which is *not* the first request on its connection and uses a new port is no longer caught by Stage 5.

**The Arduino collector.** Opens the serial port at 115200 baud, reads lines, discards anything without "Voltage:" (start-up banners, torn lines), and extracts the four fields with regular expressions. A missing field or a placeholder such as `-- (warming up)` becomes `None`. From two consecutive valid readings of RPM or temperature it computes `rpm_rate` and `temp_rate` (change per second). The one physical link has one age, which the collector maps onto every frame field it feeds.

#### 3.2.6.3 The feature frame

`FeatureFrame` is a dataclass with one field per signal. Its central convention is stated in its own docstring: **`None` means "not observed", never zero**, and a stage must treat it as "cannot evaluate".

**Table 3.9 — Feature-frame field groups**

| Group | Fields | Source |
|---|---|---|
| Time | `ts` | Assembly time |
| Commanded state | `coil0_cmd`, `coil0_cmd_age`, `coil0_edge` (`off_to_on`/`on_to_off`), `time_since_edge` | Poller; edge derived in the assembler |
| Liveness | `heartbeat`, `heartbeat_rate`, `heartbeat_frozen` | Poller |
| Direct sensors (ground truth) | `rpm`, `rpm_rate`, `rpm_age`; `temp_c`, `temp_rate`, `temp_age`, `humidity`; `current_a`, `voltage_v`, `power_w`, `pf`, `pzem_age` | Arduino collector (`power_w`, `pf` unused) |
| PLC-reported (FDIA target) | `plc_voltage_v`, `plc_current_a`, `plc_rpm`, `plc_temp_c`, `plc_power_w`, `plc_mirror_age` | Poller reading the mirror registers |
| Network window (≈ 1 s) | `pkt_rate`, `poll_rate`, `write_rate`, `unknown_src_pkts`, `bad_fc_pkts`, `bad_addr_pkts`, `malformed_pkts`, `duplicate_pkts`, `tcp_syn_rate`, `tcp_conns` | Sniffer |
| Labelling | `attack_run_id`, `label` | Store, from the active attack run |

The frame carries **two copies** of each physical quantity on purpose: the direct reading (unreachable by a network attacker) and the PLC-reported reading (reachable). Stage 6 is largely a comparison between them. The `pzem_age` field name survives from the abandoned PZEM design for schema stability.

#### 3.2.6.4 Assembly, edge detection and the loop

`Pipeline.run()` executes on a monotonic-clock schedule at `frame.rate_hz` (10 Hz, a 100 ms period; if a tick overruns, the schedule resynchronises rather than accumulating lag). Each tick:

1. **Assemble** the frame from the collectors' snapshots.
2. **Derive the coil edge** by comparing `coil0_cmd` with the previous assembled frame's value, setting `coil0_edge` and updating `time_since_edge`.
3. **Run each detector in stage order**, collecting a verdict per stage. Stage 7 receives the accumulated verdicts of Stages 1–6 *for this same tick*.
4. **Fuse** the verdicts into an incident (Section 3.2.6.6).
5. Give the incident to the **lockdown controller** (Section 3.2.7).
6. **Store** the frame and update the in-memory state read by the dashboard.

Step 2 records a design correction that Chapter 4 describes in full. Edge detection originally lived in the poller, on a timer independent of the assembler's. A single-tick "edge" published by the poller could be overwritten before the assembler sampled it, and in a real recording three of four genuine coil transitions never appeared. Doing the comparison in the assembler, on the one deterministic loop, cannot drop a transition; it can only detect it up to one tick (100 ms) late.

#### 3.2.6.5 The detectors

Every detector subclasses `Detector` and returns one `Verdict` per frame with a state of **`ok`**, **`alert`** (with an alert type, a 0–1 confidence and an evidence dictionary) or **`skip`**. `skip` means the stage could not evaluate because a needed signal is missing: it is neither an alert nor an "OK". This three-valued outcome is what makes graceful degradation honest (requirement FR-D10): a laptop with no Arduino attached does not report "Stage 6: OK", and Chapter 4 records what happened before this was enforced.

**Table 3.10 — The seven stages at a glance**

| Stage | Class | Inputs | Alert types | Confidence |
|---|---|---|---|---|
| 1 Network policy | `NetworkPolicy` | Sniffer window counts | `unauthorised_source`, `disallowed_function_code`, `out_of_range_address`, `malformed_pdu` | `min(1, worst_count / 5)` |
| 2 Threshold | `Threshold` | `rpm`, `temp_c`, `current_a`, `voltage_v` | `rpm_out_of_range`, `temp_out_of_range`, `current_out_of_range`, `voltage_out_of_range` | Relative exceedance of the bound, capped at 1 |
| 3 Rate of change | `RateOfChange` | `rpm_rate`, `temp_rate` | `rpm_rate_exceeded`, `temp_rate_exceeded` | `(|rate| − limit) / limit`, capped at 1 |
| 4 Availability | `Availability` | Heartbeat fields; sniffer rates | `heartbeat_frozen`, `heartbeat_rate_low/high`, `poll_flood`, `write_flood`, `connection_flood`, `syn_flood` | Frozen = 1.0; others relative exceedance |
| 5 Sequence / replay | `SequenceReplay` (stateful) | `duplicate_pkts`, `coil0_edge` | `replay_duplicate_pdu`, `machine_speed_toggle` | `duplicates / 3`; `(min_gap − gap) / min_gap` |
| 6 Physics | `PhysicsValidation` (stateful) | Command, direct sensors, PLC-reported copy | `state_mismatch_current/rpm`, `no_transient_after_command`, `unexpected_transient`, `power_inconsistent`, `fdia_{voltage,current,temp,rpm}_mismatch` | 1.0 for state checks; relative excess over tolerance for FDIA checks |
| 7 ML | `MLClassifier` | Raw features + Stage 1–6 verdicts | The predicted class name | Class probability |

Stages 1–4 share a pattern: compute a severity for each failing check, report the **worst** one as the alert type, and put every raw value into the evidence so that lesser simultaneous failures are not lost.

**Stage 1: network policy.** A pure function of the sniffer counts. It raises an alert if any of the four violation counters is non-zero in the current one-second window. It is deliberately dumb: all the intelligence is in the sniffer's classification policy (Table 3.8), which keeps the policy readable in one place. It does not check the Modbus unit ID (the design document lists this; the frame has no counter for it).

**Stage 2: threshold.** Compares each of four sensor values against a calibrated interval (the lower bound is a literal zero for RPM and current). A signal that is `None` is not evaluated; if none of the four is observable the stage returns `skip`.

**Stage 3: rate of change.** Checks `rpm_rate` and `temp_rate` against maximum plausible slopes. It complements Stage 2: a spoofed value may sit inside the static bounds and still arrive there faster than the plant's inertia allows. Electrical rates are not checked, because the frame does not compute them.

**Stage 4: availability.** Two families. *Liveness*: the heartbeat must not be frozen and its rate must lie inside a band around the PLC's scan rate. *Flood*: poll rate, write rate, concurrent TCP connections and SYN rate must each stay under a calibrated ceiling.

**Stage 5: sequence and replay.** Two checks, both about the *shape and timing* of otherwise well-formed, correctly sourced traffic, which is what Stage 1's per-packet rules cannot see. The replay check trusts the sniffer's `duplicate_pkts`. The **machine-speed toggle** check tracks the time between coil-0 edges in the detector's own instance state, and flags an edge arriving sooner than `min_operator_gap_s` (1.0 s) after the previous one, on the reasoning that a person clicking the HMI toggle cannot do so faster.

**Stage 6: physics validation.** The core of the project. Four of its five design sub-checks are built.

- **6a: state consistency.** With the command known, the *direct* current and RPM must agree with it, each evaluated only after its own **settling grace** since the last edge (current 1.5 s; RPM 6.0 s after a start and 15.0 s after a stop, reflecting the asymmetry between a fast electrical response and a slow mechanical coast-down). "Commanded ON but current below 0.3 A" and "commanded OFF but RPM above 1000" are alerts.
- **6b: transient signature.** After the RPM grace has passed, a command should have been followed by real movement. `no_transient_after_command` fires if no |`rpm_rate`| above the floor (2,500 RPM/s) was seen since the edge, and `unexpected_transient` fires if there is such movement with no recent command (hand-spinning the shaft while commanded off, or blocking it while commanded on). It is skipped when `rpm_rate` is `None`, because "no movement observed" is only a finding if movement *could* have been observed.
- **6c: electrical self-consistency.** The PLC-reported apparent power must equal the PLC-reported voltage times current within tolerance. An attacker who edits one register but not the others breaks the identity, without the IDS needing to know the true values.
- **6e: independent versus reported.** Each PLC-reported quantity is compared with the direct sensor reading. The test is `|reported − truth| > max(floor, |truth| × pct)`, with an absolute floor because a percentage tolerance is too tight near zero. The severity is the excess over the tolerance as a fraction of it. RPM is compared only after its settling grace, since the bridge's 2 Hz cadence can legitimately lag a fast RPM swing.

6c and 6e are evaluated only while the mirror is **fresh** (`plc_mirror_age` ≤ 5 s). A stopped bridge freezes every register at its last value, which is a liveness problem, not FDIA, and 6e would otherwise misread it as a mismatch the moment ground truth moves on.

The thermal model (6d) is not built. It needs a longer recording to fit time constants from, and the DHT11's ±2 °C / 1 °C resolution limits it to a corroborating role in any case.

**Stage 7: the machine-learning classifier.** Unlike the other six, Stage 7 needs *this tick's Stage 1–6 verdicts* as part of its input, because that is what it was trained on (a "classifier over engineered features from stages 1–6"). The `Detector` base class therefore has a flag, `needs_prior_verdicts`, and `Pipeline.run()` builds the verdict list sequentially, passing the accumulated dictionary to any detector that sets it. The model is loaded from `data/models/stage7_rf.joblib` at start-up; if the file is absent, the stage logs once and returns `skip` forever, because Stage 7 is additive and the other six must keep working without it.

The saved model is a **tree-ensemble classifier from the Random Forest family: scikit-learn's `ExtraTreesClassifier` (Extremely Randomized Trees), 200 trees, `min_samples_leaf = 8`, balanced class weights.** The design document specifies "Random Forest"; during tuning, Extremely Randomized Trees (which split at random thresholds rather than the locally optimal one, and are therefore more strongly regularised) scored a higher macro-F1 on the same split (0.91 versus 0.89 for a Random Forest and 0.69 for gradient boosting), and the estimator was switched. Swapping back is a one-line change. The report refers to it as "the Stage 7 tree-ensemble classifier"; Chapter 4 gives the tuning history.

The feature vector has **36 features**: 24 raw signals (the sensor readings and rates, heartbeat rate and frozen flag, the five network rates and counts, the five violation counts, the five PLC-reported values, and a derived `coil_toggle_rate`) plus **12 verdict features** (an alert flag and a confidence for each of Stages 1–6). The model distinguishes **seven classes**: `normal`, `dos_conn_flood`, `dos_read_flood`, `fdia_inject`, `recon_scan`, `replay` and `stealthy_creep`. `unauthorized_write` and `dos_write_flood` are excluded from training (Chapter 4). At run time the stage builds a one-row named `DataFrame`, predicts, and if the class is not `normal` raises an alert whose type is the class name and whose confidence is that class's predicted probability. `n_jobs` is forced to 1 at load, since parallel overhead only hurts single-row inference.

*Known limitation of the live path.* When a feature is `None` at inference time (for example the Arduino is disconnected), the stage substitutes 0.0, which is precisely the fabrication that Chapter 4 shows was harmful during *training* and that the dataset builder avoids by dropping such rows. Training and serving therefore differ in how they treat missing sensor data. The consequence is confined to periods when a sensor is absent; it is recorded as a limitation and a future-work item (Chapter 5).

#### 3.2.6.6 Fusion and incidents

`Fusion` writes **every verdict** (ok, alert or skip) to the `stage_verdicts` table, so that per-stage detection and false-positive rates can be computed offline. It then applies a deliberately simple policy:

- any stage in `alert` produces an **incident**;
- if two or more stages alert in the same frame, the incident is tagged **multi-stage** and its confidence is raised by 0.15 (capped at 1.0);
- each alerting stage writes its own row to the `incidents` table, carrying its evidence and the list of co-alerting stages.

A `shadow_stages` parameter can exclude named stages from incident triggering while still logging them. It was used to hold Stage 7 in **shadow mode** until 2026-09-18; the pipeline now passes an empty set, so all seven stages contribute. Fusion does not decide truth: ground-truth labels come from the attack-run windows.

#### 3.2.6.7 Storage

Two stores are used, each chosen for how its data is consumed.

**Parquet for the frame stream.** Columnar, compressed (zstd), and loaded straight into pandas for training. The schema is derived from the `FeatureFrame` dataclass's own type hints instead of being inferred from the first batch, because inference types an all-`None` column as `null` and the next batch, with real values, would then crash the writer. Frames are buffered and every **30 seconds** written as a **complete, closed file** `data/<run_label>/<date>/frames_<HHMMSS>.parquet`. This is design principle P6. A Parquet writer only writes a valid footer when it is closed; an earlier design that held one writer open for an hour lost everything buffered since it opened whenever the process died. Four of nine early recordings were lost to an uncaught exception, and a fifth to a manual process kill. With a complete file per flush, the worst case is losing the last 30 seconds, never anything already on disk. The entrypoint's `finally:` clause now stops the pipeline on *any* exit path, not only on Ctrl+C.

**SQLite for relational records** (`data/ids.db`). Three tables:

| Table | Columns | Purpose |
|---|---|---|
| `attack_runs` | id, attack_type, params (JSON), start_ts, end_ts, notes | Ground-truth labels: one row per deliberate attack |
| `incidents` | id, ts, stage, alert_type, confidence, evidence (JSON), attack_run_id | Alerts raised |
| `stage_verdicts` | id, ts, stage, ok, alert_type, confidence, attack_run_id | Every verdict, for offline evaluation |

An attack script opens a run and the store labels frames in the window. Chapter 4 explains why the *offline* time-window join in `ml/dataset.py` is what is actually used for training labels: the attack script runs in a different process, often on a different machine, and the pipeline's in-memory active run is never told about it.

### 3.2.7 The active-defense layer: the Security Gateway

#### 3.2.7.1 Purpose and placement

Stages 1–7 only **alert**: by the time they fire, the malicious request has already reached the PLC and acted. The gateway (`ids/gateway.py`) moves from detection to **enforcement**. It is a Modbus TCP proxy: clients connect to the gateway's port (5502) instead of the PLC's (502), and the gateway forwards the traffic it permits. It runs on the IDS laptop, in the same process as the pipeline (in its own thread) or standalone (`python -m ids.gateway`).

It is deliberately a **raw byte-level TCP proxy**, not a second Modbus server. To make an allow/deny decision it needs only the fixed 7-byte MBAP header (transaction ID, protocol ID, length, unit ID) and the first byte of the PDU (the function code). An *allowed* request's bytes are forwarded verbatim to the real PLC and the response is piped back unmodified, so the gateway never reimplements Modbus semantics; the already-correct pymodbus serialisation on both ends is trusted. Each client gets its own thread and its own upstream connection.

> **[Figure 3.2 — to be drawn]** Sequence diagram: client → gateway (5502) → [rules A, L, C evaluated] → allowed: forward to PLC (502) and return response; rejected: return Modbus exception 0x0A and log.

#### 3.2.7.2 The switch and the state file

Whether the gateway *enforces* anything is a runtime switch stored in a small JSON file (`data/gateway_state.json`) with two booleans:

```json
{ "security_enabled": false, "lockdown": false }
```

The file is **re-read on every request**. A few dozen bytes is cheap enough to read per request, and it lets a different process (the dashboard, the lockdown controller) change enforcement with no inter-process machinery beyond the filesystem and no restart. The dashboard's toggle **sets** the state (`{"enabled": true|false}`) instead of blindly flipping it, so a stale page or a second browser tab cannot turn the gateway the wrong way.

#### 3.2.7.3 The rules

With the switch **OFF** the gateway is a **pure passthrough**: every attack succeeds exactly as it would against the bare PLC. This is the "before" half of the before/after demonstration. Nothing below applies with the switch OFF, including lockdown. (An earlier version checked lockdown before the switch, so a latched lockdown kept blocking writes with the switch "OFF", and no toggle could clear it. That was fixed on 2026-09-19.)

With the switch **ON**, each request is evaluated in this order and the first rule that matches rejects it:

| Order | Rule | Rejects | Logged reason |
|---|---|---|---|
| 1 | **A: source access control** | Any request, read or write, from a source IP not on `network.allowlist` | `unauthorized_write_rejected` (write function codes) or `unauthorized_source_rejected` (others) |
| 2 | **L: physics lockdown** | Any **write** (FC 5, 6, 15, 16) from *any* source, including allowlisted, while `lockdown` is set. Reads still pass | `lockdown_rejected` |
| 3 | **C: replay rejection** | An exact repeat of `(source IP, transaction ID, PDU)` within `network.replay_window_s` (60 s) | `replay_rejected` |

A rejected request is answered with a **well-formed Modbus exception response**, function code | 0x80 with exception code **0x0A** ("Gateway Path Unavailable"), so the blocked client's own library returns a clean error immediately instead of hanging until its timeout, and so a client can tell "the gateway's policy said no" from "the PLC returned an error" (an earlier version used 0x01, indistinguishable from a PLC error). The attack scripts recognise 0x0A and print `BLOCKED BY SECURITY GATEWAY`.

**Rule C's guard** mirrors the sniffer's replay logic and has the same trade-off (Section 3.2.6.2): it keys on `(source, source port, txn, PDU)`, and additionally treats a first-on-connection request with a non-1 transaction ID that repeats an earlier request from a different port as a replay.

**How the rules map onto the attacks.** Attacks launched from the Kali laptop (not on the allowlist) are stopped by **Rule A** alone: unauthorised write, write flood, false-data injection and creep are all writes from a non-allowlisted host, and even the replay (a read) is rejected as an unauthorised source. Rules **L** and **C** matter for the harder attacker, the **allowlisted host** (threat model A2), which Rule A cannot touch: a replayed request from an allowed host is caught by Rule C; a *false-value write from an allowed host* is caught by neither A nor C, since it is a legitimate-looking write from a legitimate source. Only the physics stage can prove that value wrong, which is what Rule L exists for.

#### 3.2.7.4 Physics-triggered lockdown

Rules A and C look only at the wire; they have no sensor data. `ids/lockdown.py` is the bridge from the physics stage to the gateway. Each tick it is handed the fused incident. If Stage 6 raised an **FDIA-class** alert (`power_inconsistent`, `fdia_voltage_mismatch`, `fdia_current_mismatch`, `fdia_temp_mismatch`, `fdia_rpm_mismatch`) with confidence ≥ 0.3, and the gateway is ON, and lockdown is not already latched, it sets `lockdown: true` in the same state file the gateway already re-reads. It never touches a coil and never speaks Modbus itself: it only causes further *writes* to be refused.

The trigger list is deliberately narrow. Those alert types can only arise from a value on the mirror registers that disagrees with ground truth or with the other mirrored values, and `ids/bridge.py` is the only legitimate writer of those registers, so a mismatch is an unambiguous network-attack signal. State-consistency and transient alerts (`state_mismatch_*`, `*_transient*`) are **excluded**: they can also come from a real sensor glitch, and one such glitch (RPM latched high after a switching burst) lasted more than fifteen seconds. Locking every PLC write on a sensor glitch would be a bad failure mode, not a safety gain.

Lockdown is latched (it does not clear when the alert clears) and is cleared by the operator through the dashboard's "Clear lockdown" control, or by switching the gateway OFF.

#### 3.2.7.5 Limitations of the gateway

The gateway is included with its limits stated:

- **It protects only clients that connect through it.** It is a "bump in the wire" only if the network forces traffic through it. In this testbed the attack scripts choose the gateway by setting `ATTACK_VIA_GATEWAY=1`, and the PLC itself remains reachable directly on port 502 from any host that knows its address. The demonstration therefore shows what policy enforcement *does* to traffic that reaches it, not that an attacker cannot go around it. Deployment in a real network requires placing the enforcement point in the traffic path (an inline device, or firewall rules on the PLC's segment that accept port 502 only from the gateway).
- **Single point of failure and added latency.** Both were not measured. Clients pointed at a failed gateway lose the PLC entirely.
- **Rule A is IP-based**, and an IP address can be spoofed or reused. It is an access-control demonstration, not authentication.
- **The IDS poller, the FDIA bridge and the HMI connect directly to the PLC**, not through the gateway.

### 3.2.8 The operator interfaces

Two separate web applications exist because they serve two roles: the plant operator and the security analyst. They are both Flask applications, run on the IDS laptop, and deliberately independent.

#### 3.2.8.1 The IDS dashboard (port 5051)

The IDS dashboard is the **analyst's live view**, and the single source of alarms. It is **read-only** with respect to the plant: it never talks to the PLC. The only writes it performs are to the gateway's local state file (the switch and the lockdown clear). It runs in its own thread inside the IDS process so that it can read `Pipeline.snapshot()` directly from memory with no inter-process communication, and is bound to the loopback interface only (an operator view, not exposed to the network).

**Layout: one screen, no page scroll.** Three columns and a footer:

| Region | Content |
|---|---|
| **Header** | Title; **Security Gateway toggle** (with the gateway address it controls, `ids_host:5502`, so the analyst can confirm they are toggling the laptop the attacker is dialling); a **lockdown banner** with a "Clear lockdown" button, shown only while latched; a connection badge; a clock |
| **Left: system status** | A hero ring summarising overall state; a **collector strip** (poller, Arduino, sniffer, each with the age of its latest reading); pipeline statistics (frames processed, sample rate, uptime, SSR commanded state, heartbeat rate, PLC-reported power) |
| **Centre: sensor telemetry** | Four charts, one each for voltage, current, temperature and RPM, each overlaying the **direct sensor** trace (solid) against the **PLC-reported** trace (dashed, a different colour). Each chart's header shows both current values. A divergence between the two lines *is* a false-data-injection attack, visible without reading a number |
| **Right: detection stages** | The seven stages listed **by name** ("Network policy", "Threshold", "Rate of change", "Availability", "Sequence & replay", "Physics validation", "ML classifier"); no "s1…s7" codes are shown to the user |
| **Footer** | The only scrolling region: a table of recent incidents (time, stage(s), alert type(s), confidence) |

The page polls `/api/status` once per second and keeps 40 points per chart (a 40-second window). Three details matter for correctness of the display:

- **Alert hold.** Stage verdicts are computed at 10 Hz but the page samples at 1 Hz, and a real attack may alert for only one to three ticks (0.1–0.3 s). Without a hold, the cards and the hero ring would read "OK" for most of an attack that had, in fact, been logged. Each stage card therefore **holds its alert on screen for 10 seconds**.
- **Stale readings** older than 5 s are drawn dimmed rather than removed.
- **Non-finite ages** (a collector that has not yet reported has an infinite age) are converted to `null` on the server, because Python's `json` module emits the non-standard token `Infinity`, which a browser's `JSON.parse` rejects.

The visual design is a light, neutral theme with a blue accent for sensor data and a purple dashed line for PLC-reported data, rounded panels, and status colours (green, amber, red).

**Table 3.11 — IDS dashboard API**

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | GET | The page |
| `/api/status` | GET | Frame, verdicts, incidents, collectors, uptime |
| `/api/gateway/state` | GET | Switch, lockdown and gateway address |
| `/api/gateway/toggle` | POST | Set the switch (`{"enabled": bool}`); switching OFF also clears lockdown |
| `/api/gateway/clear_lockdown` | POST | Clear a latched lockdown |

#### 3.2.8.2 The HMI (port 5050)

The HMI is the **legitimate operator's control panel**, the "human" of the threat model, distinct from both the PLC's own logic and the IDS. It offers an on/off switch for the motor over Modbus TCP (a write to coil 0 through the same client library as the attacks) and a live view of the plant.

The design is a black interface with sharp corners and bold type, teal for data and amber for power. The main element is an **animated flow diagram**, `SCADA/HMI → Modbus TCP → PLC → Command → SSR → AC power → 1 HP motor`, in which moving dots on each link show which links are currently live (the AC-power link animates only while the motor is commanded on), with a load-bar indicator on the motor and a switch that reads "TURN ON"/"TURN OFF". Beneath it are **trend graphs of the PLC-reported values**. A strip of status pills along the top shows the PLC connection, Modbus traffic, network status, IDS status, and counts of anomalies and alerts.

**The HMI never raises alarms itself.** The IDS dashboard remains the only alarm source; the HMI shows a passive summary. To fill the security pills, its `/api/status` makes a short-timeout (0.5 s) HTTP GET to the IDS dashboard's own `/api/status` and derives: `network_status` = "at risk" if Stage 1 is alerting; `modbus_traffic` = "anomalous" if the heartbeat has stopped moving or Stage 4 is alerting; `ids_status` = active/offline; and the counts of recent incidents and currently alerting stages. If the IDS is not running the pills read "offline"; motor control and PLC-reported readings continue unaffected.

Two engineering details recorded as lessons. First, the HMI must be started with **`threaded=True`**: each status call makes an outbound HTTP request, and Flask's single-threaded development server queues every request behind one slow or stuck call, so a flaky path or two open browser tabs made the whole page appear to freeze. Any Flask route in this project that calls another local service needs the same setting. Second, the HMI has a **mock mode** (`HMI_MOCK=1`) that drives the interface from an in-memory fake PLC for interface development when the bench is not wired; it is never a substitute for testing against the real coil.

Both interfaces read PLC-reported sensor values with the same signed decode and scale factors as the poller, so the HMI's gauges and the IDS's own PLC-mirror reading cannot silently disagree.

---

## 3.3 Experimental Setup

### 3.3.1 The bench

The bench consists of the Raspberry Pi with its relay/driver board and the motor with its sensors, the Arduino hub connected by USB to the IDS laptop, and the two laptops on the college network. All mains-carrying wiring is downstream of an RCCB and MCB. The motor is fixed to the bench and runs unloaded; the IR sensor's disc is on the shaft; the ACS712 is in series with the motor's switched Live; the ZMPT101B leads are across the motor terminals. *[Photographs and a labelled layout diagram to be inserted: see the list at the end of Part 2.]*

### 3.3.2 Per-session start-up procedure

Each session follows the same checklist, which exists because the drift problems of Section 3.2.5 make an unprepared start unreliable.

1. Confirm the RCCB and MCB are on and the motor and wiring are undisturbed. **The motor is never started without an explicit decision to do so.**
2. Power the Pi. Confirm OpenPLC is running (heartbeat incrementing).
3. On the IDS laptop: `python -m ids.netfix` (answer "yes", accept each detected value), then `python -m ids.doctor`.
4. Start the IDS: `python -m ids.run` (starts the pipeline, the FDIA bridge, the gateway and the dashboard). Confirm no start-up warnings.
5. Start the HMI. Confirm that both dashboards show live values and that the heartbeat rate is near 50/s.
6. On the attack laptop: `python -m ids.netfix` (answer "no", type the IDS laptop's IP from the dashboard toggle), confirm the gateway answers.

### 3.3.3 Data-collection protocol

**Normal operation.** Sessions with the motor idle (SSR open) and sessions with the motor running, in which the motor was cycled on and off through the HMI: idle-only recordings for baseline, and short live cycles (about 30 seconds running each) to capture spin-up, steady state and coast-down. The two categories are kept separate because the thresholds for the physical stages depend on the running state.

**Attack runs.** Each deliberate attack is wrapped in a labelled run, which writes a row to `attack_runs` with the attack type, its parameters and start and end timestamps. When the script runs on the IDS laptop this is automatic. The Kali laptop has no shared filesystem with the IDS laptop, so remote runs are labelled *afterwards* with `attack/label_remote_run.py`, given the start and end times noted on Kali, and tagged `source=kali` in the run's parameters. This relies on the two clocks agreeing to within a few seconds, which was checked, since the physical stages work on second-scale windows.

**Safety rules built into the tooling.** Attack scripts read the same configuration as the IDS, default to a **dry run**, and require an explicit `--yes` before any action that touches the real PLC. The write-flood is capped in code at five toggles per second to limit stress on the relay (a software mitigation for the missing snubber). Anything that starts the motor was run only with the operator's explicit go-ahead.

**Scale of the recorded dataset** (as held in the repository's `data/` directory at the time of writing): 73 labelled attack runs across eight labels (10 of them from the Kali laptop), about 1,100 normal-operation Parquet files and 22 attack-session files, and roughly 2.2 million logged stage verdicts (of the order of 300,000 pipeline ticks, or about 8–9 hours of pipeline time at 10 Hz). This is far short of the "6–12 h of varied normal operation" the design document calls for, and Chapter 5 says so.

### 3.3.4 Test methodology per stage

**Table 3.12 — Which test exercises which stage**

| Stage | Exercised by | Expected outcome |
|---|---|---|
| 1 | Requests from a non-allowlisted source; disallowed function code (FC 2); out-of-range address; read sweeps | `unknown_src_pkts`, `bad_fc_pkts`, `bad_addr_pkts` counted; Stage 1 alert |
| 2 | Values outside calibrated bounds (injected or real) | Threshold alert |
| 3 | Values that jump faster than inertia permits; the DHT11 half-value misread | Rate alert |
| 4 | Frozen or mis-paced heartbeat; write/poll/connection/SYN floods | Availability alert |
| 5 | Replay of a captured request; coil edges closer than 1.0 s | `replay_duplicate_pdu`; `machine_speed_toggle` |
| 6a/6b | Commanded state contradicted by current/RPM; command with no transient; movement with no command | State/transient alerts |
| 6c/6e | Direct write of a wrong value to a mirror register (for example 250 V) | `power_inconsistent`, `fdia_*_mismatch` |
| 7 | The full attack library against a trained model | Correct class |
| Gateway | The same attacks with the switch OFF, then ON | Succeed, then `BLOCKED BY SECURITY GATEWAY` |

The attack library (Appendix C) implements five scripts: unauthorised write, write flood, replay, false-data injection and stealthy creep. Reconnaissance scans and read/connection floods were also implemented and recorded, but their live scripts were later retired (Chapter 4 explains why); their historical labelled captures are kept.

### 3.3.5 Metrics

Detection is reported with the standard measures. For each class, **precision** (of frames labelled as this class, the fraction that are), **recall** (of the frames that are this class, the fraction found) and **F1** (their harmonic mean); the **macro-F1** averages F1 over classes without weighting by class size, which matters here because normal frames outnumber each attack class by an order of magnitude or more; and **accuracy** overall. Because the consequences of a miss and of a false alarm differ, results are also given as the **false-positive behaviour on normal data** and as **detection latency** (time from the onset of an attack to the first alert). The train/test split is **chronological within each class**, not random, because adjacent 100 ms frames of one attack are highly correlated and a random split would leak information from train to test and inflate every score.

### 3.3.6 Limits of the setup that affect interpretation

These are stated here because they shape how every result in Chapter 4 should be read.

1. **One actuator, one protocol.** Results demonstrate principle and relative detector behaviour, not plant-scale performance.
2. **Unloaded motor.** All physical thresholds describe a no-load machine.
3. **Same-testbed dataset of a few sessions.** High accuracy on a held-out slice of the same sessions is not evidence of generalisation to other days, other motors or other networks.
4. **Passive sniffing depends on topology.** The sniffer sits on the IDS laptop's own Ethernet segment. Traffic between two *other* WiFi stations is not reliably visible to it, so attacks launched from the Kali laptop over WiFi could not always be seen by the sniffer-derived features (Chapter 4).
5. **The Kali laptop is a VirtualBox VM**, with either NAT or bridged networking, which affects what the network can be made to show.
6. **A single-laptop IDS.** The IDS, gateway, bridge and HMI share one host; the IDS is not evaluated against an adversary who attacks the IDS host itself.

---

# DISCREPANCIES FOUND BETWEEN CLAUDE.md AND THE CODE (for the team; the report follows the code)

1. **IDS dashboard theme.** CLAUDE.md says both UIs were redesigned to "pure black, sharp corners, teal/amber". In the repository the **HMI** is black/teal/amber with 2–3 px radii, but the **IDS dashboard's stylesheet is a light theme** (`--bg: #f5f6f8`, blue accent, 8–10 px radii) and no commit in its history was ever black. The three-column, no-scroll *layout* matches CLAUDE.md. Part 3 describes the light theme. If the black redesign exists on another machine or branch, it was never committed; commit it and Section 3.2.8.1's last paragraph should be updated.
2. **Stage 7 model type.** CLAUDE.md, the design document and the Stage 7 module docstring say "Random Forest". `ids/ml/train.py` trains `ExtraTreesClassifier`, and the saved model is one (200 trees, `min_samples_leaf = 8`). Parts 1–2 said "Random Forest"; they are being amended to say "Random Forest-family tree ensemble".
3. **Gateway Rule A.** The `gateway.py` docstring says Rule A rejects *writes* from non-allowlisted hosts; the code rejects *all* requests, reads included. The report follows the code (and CLAUDE.md).
4. **Stale comments.** `ids/run.py`'s docstring still says Stage 7 is in shadow mode (it isn't), and `ids/config.yaml` still says the FDIA registers are "not yet deployed".
5. **Stage 7 inference vs training on missing data** (Section 3.2.6.5): live inference fills `None` with 0.0, while training drops such rows.

---
*End of Part 3. Estimated length: about 17–19 pages at 12 pt, 1.5 spacing, including tables. Chapter 3 is now complete (Parts 2 + 3, roughly 35 pages together with Chapter 2). Next: Part 4 (Chapter 4A: Stages 1–5, calibration, the coil0_edge fix).*
