<!--
REPORT CONTENT - PART 2 of 7: Chapter 2 (System Requirements Specification) + Chapter 3, hardware half
(3.1 architecture, 3.2.1 PLC + register map, 3.2.2 GPIO, 3.2.3 switching + mains, 3.2.4 Arduino sensor hub)
Sources: CLAUDE.md, docs/wiring-connections.md, docs/PROJECT-GUIDE.md, plc-config/*, ids/config.yaml, requirements.txt.
Numbers marked [FILL] are not recorded anywhere in the project and must be supplied by the team before submission.
Figure/table numbers are chapter-local; renumbered globally at assembly.
-->

# CHAPTER 2
# SYSTEM REQUIREMENTS SPECIFICATION

This chapter states what the system must do (functional requirements), what it must be made of (hardware and software requirements), and the quantitative specifications it is built to. Requirements are given identifiers (FR-, NFR-) so that Chapters 3 and 4 can refer back to them, and so that each verification result in Chapter 4 can be traced to the requirement it demonstrates.

## 2.1 Functional Requirements

The system has five subsystems: the **plant** (PLC, relay, motor), the **sensing** subsystem, the **IDS pipeline**, the **active-defense gateway**, and the **operator interfaces**, plus a sixth, external element, the **attack toolkit**. Requirements are grouped accordingly.

### 2.1.1 Plant and PLC

| ID | Requirement |
|---|---|
| FR-P1 | The PLC shall run the OpenPLC v3 runtime on a Raspberry Pi 3 Model B and serve Modbus TCP on port 502. |
| FR-P2 | The SSR, and through it the motor, shall be actuated **only** by a Modbus TCP write to coil 0 (`%QX0.0`, `SSR_Control`). No script, program or ladder rung may drive the relay by any other path. |
| FR-P3 | The PLC program shall not itself arbitrate who may write coil 0. The target is deliberately unauthenticated, as a real Modbus device is. |
| FR-P4 | The PLC shall expose a free-running heartbeat counter (holding register 0) whose motion proves that the runtime is scanning. |
| FR-P5 | The PLC shall expose five holding registers (1–5) able to carry mirrored sensor values (voltage, current, RPM, temperature, apparent power), so that false data injection against PLC-reported measurements is possible and detectable. |
| FR-P6 | The PLC runtime shall start in RUN mode on boot, so that a power cycle restores the target without manual intervention. |

### 2.1.2 Sensing

| ID | Requirement |
|---|---|
| FR-S1 | The system shall measure motor-side RMS voltage, motor current, motor temperature and shaft speed independently of the Modbus network. |
| FR-S2 | The sensing path shall reach the IDS host only over a private wired link (USB-serial) that is not routable from the Modbus network. |
| FR-S3 | Each sensor value shall be validated at source (range gating, plausibility, noise rejection) so that a bad reading is reported as *missing*, never as a plausible-looking wrong number. |
| FR-S4 | The voltage sensor shall sense the SSR's **load side**, so that the reading reflects the relay's actual switched state, not merely the presence of mains. |

### 2.1.3 IDS pipeline

| ID | Requirement |
|---|---|
| FR-D1 | The IDS shall assemble a time-aligned feature frame at 10 Hz from three collectors: an active Modbus poller, a passive packet sniffer, and the serial sensor collector. |
| FR-D2 | **Stage 1 (network policy):** flag any Modbus request from a source not on the allowlist, with a function code outside the permitted set, or addressing a coil or register outside the permitted ranges. |
| FR-D3 | **Stage 2 (threshold):** flag any sensor value outside a calibrated static range. |
| FR-D4 | **Stage 3 (rate):** flag any value whose rate of change is physically implausible. |
| FR-D5 | **Stage 4 (availability):** flag a frozen or mis-paced heartbeat, and abnormal poll rate, write rate, TCP connection count or SYN rate. |
| FR-D6 | **Stage 5 (sequence/replay):** flag an exact repeat of a previously seen request within a configurable window, and coil edges arriving faster than a human operator plausibly could. |
| FR-D7 | **Stage 6 (physics):** flag (a) a commanded state inconsistent with measured current and speed, (b) a command with no physical transient or a transient with no command, (c) PLC-reported power inconsistent with reported voltage and current, and (e) PLC-reported values inconsistent with the independent sensor readings. |
| FR-D8 | **Stage 7 (ML):** classify each frame using a Random Forest-family tree ensemble (Extremely Randomized Trees) over the raw features and the Stage 1–6 verdicts, and contribute its verdict to the incident record. |
| FR-D9 | Every frame and every stage verdict shall be logged to disk in a form that survives a hard process kill, and shall be joinable to attack-run labels for offline training and evaluation. |
| FR-D10 | Where a sensor value is unavailable, the pipeline shall carry "unknown" (`None`/`NaN`), never zero, and every detector shall degrade gracefully by skipping checks that need the missing input. |

### 2.1.4 Active-defense gateway

| ID | Requirement |
|---|---|
| FR-G1 | The gateway shall be a byte-level Modbus TCP proxy in front of the PLC, with a runtime switch (ON/OFF) that does not require a restart. |
| FR-G2 | With the switch **OFF** the gateway shall be a pure passthrough (the "before" demonstration). Nothing else in the gateway, including lockdown, shall apply. |
| FR-G3 | With the switch **ON** the gateway shall reject requests from non-allowlisted sources (Rule A), reject exact request repeats (Rule C), and reject all writes from any source while a lockdown is latched (Rule L). |
| FR-G4 | Lockdown shall latch automatically when Stage 6 raises a false-data-injection-class alert, and shall not latch on sensor-glitch-class alerts. |
| FR-G5 | Rejections shall return a distinctive Modbus exception so that a client, and the attack tooling, can tell a policy block from a network failure. |

### 2.1.5 Operator interfaces

| ID | Requirement |
|---|---|
| FR-H1 | An **IDS dashboard** shall show live status of collectors, direct-sensor versus PLC-reported traces for the four physical quantities, the seven stages by name, and an incident log, on a single screen without page scrolling. |
| FR-H2 | A separate **HMI** shall provide a legitimate operator on/off control of the motor over Modbus TCP and a live flow view of the plant. |
| FR-H3 | The IDS dashboard shall be the single alarm source. The HMI shall show only a passive summary of IDS status. |

### 2.1.6 Attack toolkit

| ID | Requirement |
|---|---|
| FR-A1 | Attack scripts shall read the same address configuration as the IDS, default to a dry run, and require an explicit confirmation flag before any action that physically actuates the motor. |
| FR-A2 | Attack runs shall be recorded with start/stop timestamps and a class label so that captured data are self-labelling. |
| FR-A3 | The toolkit shall cover: unauthorised coil write, write flood, replay, false data injection and slow "creep" manipulation. Historic captures of reconnaissance and read/connection-flood attacks are retained for training. |

### 2.1.7 Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | **Independence.** No path shall exist by which an attacker on the Modbus network can alter the value the IDS reads from the sensors. |
| NFR-2 | **Safety.** Mains-connected parts shall be protected by an RCCB and MCB ahead of the relay. No action that starts the motor shall be taken without explicit operator authorisation. |
| NFR-3 | **Determinism and testability.** Every detector shall be a pure function of one feature frame, so that stages can be tested independently and any subset can be run (for ablation). |
| NFR-4 | **Robustness of data.** Loss of the process at any moment shall not corrupt recorded data. |
| NFR-5 | **Reproducibility.** Per-machine values (IP addresses, adapter names, COM ports) shall not be hand-edited in shared files; a tool shall write them. |
| NFR-6 | **Honest reporting.** Every limitation of the testbed that affects the validity of a result shall be documented next to that result. |
| NFR-7 | **Cost.** The testbed shall be built from commodity components so it can be reproduced in a teaching laboratory. |

## 2.2 Hardware Requirements

**Table 2.1 — Hardware bill of materials**

| # | Item | Role | Key parameters | Status |
|---|---|---|---|---|
| 1 | Raspberry Pi 3 Model B v1.2 | SCADA target: runs OpenPLC v3 | Quad-core ARM Cortex-A53 1.2 GHz, 1 GB RAM, 40-pin GPIO (3.3 V logic), on-board WiFi | Working |
| 2 | Fotek SSR-40DA solid-state relay | Switches motor supply | DC control 3–32 V; AC load up to ~40 A; on/off only | Working |
| 3 | D4184 N-channel MOSFET driver module | Drives SSR control input from a GPIO pin | Low-side MOSFET switch; 3.3 V logic input | Working |
| 4 | RCCB | Earth-leakage protection at mains input | Rating [FILL] | Installed |
| 5 | MCB | Overcurrent / short-circuit protection | Rating [FILL] | Installed |
| 6 | 1 HP universal motor | The controlled process; runs permanently unloaded | Nameplate full-load 6–8 A, rated ~18,000 RPM | Working |
| 7 | Arduino Uno (ATmega328P) | Sensor hub; USB-serial to IDS host | 10-bit ADC, 5 V, 16 MHz, external interrupts on D2/D3 | Working |
| 8 | ZMPT101B voltage module | Motor-side AC voltage | Transformer-isolated; `CAL_FACTOR ≈ 657` | Working |
| 9 | ACS712-20A current module | Motor current, in series with switched Live | Hall effect; 100 mV/A; VCC/2 zero | Working |
| 10 | DHT11 module | Motor-bay temperature | ±2 °C, 1 °C resolution, ≤0.5 Hz, 0–50 °C | Working |
| 11 | IR slotted-disc speed sensor | Shaft speed | Digital pulse output; interrupt on D3 | Working |
| 12 | IDS laptop (Windows 11) | Runs IDS, dashboard, gateway, HMI | Ethernet adapter used for sniffing; USB port for Arduino | Working |
| 13 | Attack laptop (Kali Linux, VirtualBox VM) | Runs attack scripts | Bridged or NAT networking | Working |
| 14 | Network | College WiFi (GAT-Connect) | Peer-to-peer permitted; DHCP addressing | In use |
| 15 | PZEM-004T-100A V4.0 | (Abandoned) Modbus-RTU energy meter | Never responded | Abandoned |
| 16 | ADS1115 16-bit ADC | (Spare) unused | I²C | Spare |
| 17 | CDAC PUSPAC V2 SCADA kit | (Secondary path) | AO/AI cards faulty; RMA pending | Stalled |

Laptop model, CPU and RAM specifications, the RCCB/MCB ratings, the motor make and nameplate details, and the Raspberry Pi OS version are **not recorded in the project files** and are marked [FILL] for the team to complete before submission.

**Not built (documented as an open risk).** An RC snubber, a metal-oxide varistor and an earth-fault-detection loop appeared on the original design sketch but were never installed (Section 3.2.3.4).

## 2.3 Software Requirements

**Table 2.2 — Software and tools**

| Component | Version / detail | Used for |
|---|---|---|
| OpenPLC v3 runtime | Raspberry Pi hardware layer | Modbus TCP server on port 502; executes the IEC 61131-3 Structured Text program on a 20 ms cyclic task |
| Raspberry Pi OS | [FILL] | Host of OpenPLC; SSH access as user `scada` |
| Python | 3.11 or newer | All IDS, gateway, HMI and attack code |
| `pymodbus` | ≥ 3.6, < 4.0 | Active poller, bridge, HMI client and all attack scripts |
| `pyserial` | ≥ 3.5 | Arduino sensor-hub collector |
| `scapy` + Npcap | scapy ≥ 2.5 | Passive Modbus/TCP capture on the IDS laptop (Windows) |
| `pandas`, `numpy`, `pyarrow` | ≥ 2.1, ≥ 1.26, ≥ 15.0 | Feature preparation and Parquet frame storage |
| `scikit-learn` | ≥ 1.4 | Stage 7 tree-ensemble classifier (`ExtraTreesClassifier`) |
| `Flask` | ≥ 3.0 | IDS dashboard (port 5051) and HMI (port 5050) |
| `PyYAML` | ≥ 6.0 | Configuration loading and deep-merge of per-machine overrides |
| `joblib` | (with scikit-learn) | Persistence of the trained model |
| SQLite | (Python standard library) | Incidents, stage verdicts, attack-run labels |
| `pytest` | ≥ 8.0 | Development tests |
| Arduino IDE / C++ sketch | ATmega328P | Sensor-hub firmware |
| Kali Linux | VirtualBox guest | Attack laptop |
| Git / GitHub | branch-per-feature workflow | Version control (`suhasadiga06/Major-Project`) |
| Claude Code | Windows and Kali | AI-assisted development and verification of the implementation |

A `streamlit` dependency is listed in `requirements.txt` from an early plan but the dashboard as built is a Flask application.

## 2.4 Specifications

### 2.4.1 Protocol scope

Modbus TCP is the primary and only fully implemented protocol. IEC 60870-5-104 Type 45 (C_SC_NA_1 single command) was scoped as a second protocol and is **deferred**: OpenPLC's editor does not serve IEC 104, so it would need a separate outstation (for example one built on the lib60870 library) bridged to coil 0. Whether it lies in scope is a guide/department decision, not a technical blocker.

### 2.4.2 Timing and rate specifications

**Table 2.3 — Key rates and latencies**

| Quantity | Value | Source of the value |
|---|---|---|
| PLC scan task | 20 ms (50 Hz) | `scada_target.st` |
| Heartbeat | +1 per scan, wraps 30000 → 0 (about 10 minutes per cycle) | `scada_target.st` |
| Observed heartbeat rate at the IDS | 32.9–80.2 counts/s (nominal 50) | Calibration recordings; jitter comes from the poller's own timing, not the PLC |
| Feature-frame rate | 10 Hz | `frame.rate_hz` |
| Arduino serial line rate | about 5 lines/s at 115200 baud | Sketch |
| Voltage RMS window | 1000 samples, ≈ 200 ms (10 mains cycles at 50 Hz) | Sketch |
| DHT11 update | ≤ 0.5 Hz | Sensor limit |
| RPM measurement | pulse count over 1 s windows, median of last 3 | Sketch |
| FDIA bridge write rate | about 2 batched writes/s | `ids/bridge.py` |
| Replay memory window | 60 s | `network.replay_window_s` |
| Observed FDIA detection latency (live) | ≈ 60 ms from corrupted register to Stage 6 alert | Live test, Chapter 4 |

### 2.4.3 Calibrated physical operating envelope

The detection thresholds are built around the measured **no-load** behaviour of this motor, not nameplate full-load ratings, because no mechanical load can be applied in the rig.

**Table 2.4 — Measured operating envelope (from recorded normal-operation sessions)**

| Quantity | Idle (SSR open) | Running (SSR closed, no load) | Note |
|---|---|---|---|
| Motor-side voltage | 3.4–6.1 V (floating node) | 227–241 V | Floating reading is a known quirk of sensing the open load side |
| Current | ≈ 0.06 A | stable ≈ 0.76–0.77 A | Earlier bench notes recorded ≈ 1.2 A running and ≈ 2.9 A inrush; the calibration recordings at 10 Hz did not capture a true inrush spike |
| Speed (as reported) | 0 | 16,000–16,841 RPM | See sensor caveat in Section 3.2.4.4 |
| Temperature | 26.9–36.8 °C | plateau ≈ 33.5–35.0 °C after about one minute | DHT11 resolution 1 °C |
| Spin-up settling | – | current within < 1 s; RPM clearly "on" within ≈ 2.3 s, settling tail to ≈ 4.3 s | Session-to-session variation motivated a 6.0 s grace |
| Coast-down | – | RPM still ≈ 2,100 at 7.9 s; 15 s grace used | Current falls to idle in < 1 s |

### 2.4.4 Calibrated detection thresholds (summary)

The full table is in Appendix A. The values governing the physical stages are:

**Table 2.5 — Summary of calibrated thresholds**

| Parameter | Value | Basis |
|---|---|---|
| `rpm_max` | 20,000 | Real running RPM 16,000–16,841, plus margin |
| `rpm_rate_max_per_s` | 30,000 | Observed transients −7,343 to +23,521 RPM/s |
| `temp_c` range | 15–45 °C | Observed 26.9–36.8 °C |
| `temp_rate_max_per_s` | 4 | Steady-state 1st–99th percentile −0.3 to +0.2 °C/s |
| `voltage_v` range | 3.0–260 V | Idle floor 3.41 V; running max 240.72 V |
| `current_a_max` | 5.0 A | Documented inrush-derived placeholder |
| `heartbeat_rate` | 20–90 counts/s | Observed 32.9–80.2 |
| `poll_rate_max` | 55/s | Observed peak 37/s |
| `tcp_conns_max` / `tcp_syn_rate_max` | 6 / 10 per s | Observed peaks 4 / 3 per s |
| `state_grace_current_s` | 1.5 s | Current settles in < 1 s |
| `state_grace_rpm_up_s` | 6.0 s | Widened from 4.0 s after a live false positive |
| `state_grace_rpm_down_s` | 15.0 s | Verified live over a full coast-down |
| `current_on_min_a` / `rpm_on_min` | 0.3 A / 1000 RPM | Between idle and running values |
| `transient_rpm_rate_min` | 2,500 RPM/s | Sensor jitter ≤ 1,188 RPM/s; spin-up > 10,000 RPM/s |
| FDIA tolerances | 10 V or 10 %; 0.15 A or 15 %; 300 RPM or 5 %; 2.5 °C; 3 W or 8 % | Design estimates, not yet swept |

Two thresholds remain placeholders because the data needed to calibrate them do not exist: `write_rate_max_per_s` (5) and `min_operator_gap_s` (1.0 s), since the normal recordings contain no legitimate coil writes at attack-like rates.

### 2.4.5 Addressing specification

| Item | Value |
|---|---|
| PLC Modbus unit ID | 1 (default; to be confirmed in OpenPLC settings) |
| PLC port | 502 |
| Gateway listen port | 5502 |
| IDS dashboard | 127.0.0.1:5051 (loopback only) |
| HMI | port 5050 |
| Sniff filter | `tcp port 502` |

---
---

# CHAPTER 3
# SYSTEM DESIGN

## 3.1 Overall Architecture, Block Diagram and Design Principles

### 3.1.1 Three machines, three roles

The testbed consists of three networked machines with distinct roles, plus the physical plant (Figure 3.1).

1. **The Raspberry Pi 3B (SCADA target).** Runs OpenPLC v3 and exposes Modbus TCP on port 502. Its GPIO14 output drives the D4184 MOSFET module, which drives the SSR, which switches the motor. This machine is the attack surface.
2. **The IDS laptop (Windows).** Runs the whole defensive system: the active poller, the passive sniffer, the Arduino collector, the seven detectors, fusion and storage, the IDS dashboard on port 5051, the FDIA bridge, the Security Gateway on port 5502, and the operator HMI on port 5050. The Arduino sensor hub is attached to it by USB.
3. **The attack laptop (Kali Linux, a VirtualBox virtual machine).** Runs the attack scripts against the PLC, either directly or through the gateway.

The **physical plant** consists of the 1 HP universal motor, its SSR switch, and the sensors that observe it: current, motor-side voltage, temperature and shaft speed. The four sensors are connected to the Arduino Uno hub, which is not attached to the Pi at all.

> **[Figure 3.1]** System block diagram: physical process, SCADA/PLC and intrusion detection. *The repository already contains `reports/figure_3_1_block_diagram.png`; redraw it to include the Security Gateway, the FDIA bridge and the four channels named below.*

### 3.1.2 Four channels

It clarifies the design to name the four distinct data paths between the elements. Their separation is the architecture.

| Channel | From → To | Medium | Carries | Reachable by attacker? |
|---|---|---|---|---|
| **Control path** | HMI / attacker → PLC (optionally via the gateway) | Modbus TCP over WiFi | Coil writes, register reads/writes | Yes, by design; this is the attack surface |
| **Observation path (network)** | IDS poller and sniffer ↔ PLC | Modbus TCP over WiFi; passive capture on the IDS laptop's Ethernet adapter | Coil 0 state, heartbeat, mirror registers; every other client's requests | Yes (the attacker can influence the content, not the IDS's capture) |
| **Independent sensing path** | Sensors → Arduino → IDS laptop | Analogue/digital wiring; USB-serial, 115200 baud | Voltage, current, temperature, RPM | **No**, since there is no electrical or network path from the Modbus side |
| **Enforcement path** | Client → Gateway (port 5502) → PLC (port 502) | Modbus TCP | The same requests, filtered by policy | The gateway is itself on the network; only its policy state is local |

The security argument of the project rests on the third row. An attacker who fully controls the first two channels (reads them, writes them, replays them) still cannot change what the IDS measures directly off the motor's terminals.

### 3.1.3 Data flow

Three collector threads publish into a shared, lock-protected snapshot:

- the **poller** reads coil 0, the heartbeat and the five mirror registers from the PLC as one round trip and publishes commanded state, heartbeat and PLC-reported voltage, current, RPM, temperature and power;
- the **sniffer** captures every Modbus/TCP packet to the PLC, including other clients' packets, and derives per-window counts (source, function code, address, transaction ID, duplicates, packet rate, TCP connections, SYN rate);
- the **Arduino collector** parses the serial line and publishes the four direct sensor readings and their rates of change.

A pipeline loop assembles one immutable **feature frame** every 100 ms from the snapshot, computes the coil-0 edge flag by comparing consecutive frames, passes the frame to each detector in stage order, hands Stage 7 the accumulated verdicts of Stages 1–6 for the same tick, fuses all verdicts into incidents, and writes the frame and verdicts to storage. The dashboard and the gateway's lockdown logic read from this record.

### 3.1.4 Design principles

Seven principles run through every design decision in the rest of the chapter and are referred to by number later.

- **P1 — Independence of evidence.** At least one channel must be out of the attacker's reach; physics validation is meaningless otherwise.
- **P2 — No bypass.** The relay is actuated only through a Modbus coil write. A script that drives the pin directly would make every commanded-versus-observed check vacuous.
- **P3 — Unknown is not zero.** A missing measurement is carried as `None`/`NaN`. Filling it with zero fabricates a physically implausible reading (Chapter 4 documents the damage this caused when violated).
- **P4 — Pure-function detectors.** Each detector maps one frame to `OK` or `Alert(type, confidence, evidence)`. This makes stages independently testable and permits ablation.
- **P5 — Calibrate from data, verify live.** No threshold is trusted until it has been derived from recorded real data and checked against the live plant.
- **P6 — Hard-kill-safe storage.** Every flush writes a complete, independently closed Parquet file, so that a killed process cannot corrupt a session.
- **P7 — Configuration without hand edits.** Shared values live in a committed file; per-machine values live in a git-ignored override written by a tool.

## 3.2 Explanation of Each Component

### 3.2.1 The PLC program and Modbus register map

#### 3.2.1.1 The target program

The OpenPLC program `plc-config/scada_target.st` is deliberately minimal. It declares one output coil and six holding registers, and the only logic in its body is the heartbeat counter:

```
SSR_Control        AT %QX0.0 : BOOL := FALSE;   (* coil 0 *)
Heartbeat          AT %QW0   : INT  := 0;       (* holding register 0 *)
Voltage_x10        AT %QW1   : INT  := 0;
Current_x100       AT %QW2   : INT  := 0;
RPM_raw            AT %QW3   : INT  := 0;
Temp_x10           AT %QW4   : INT  := 0;
ApparentPower_x10  AT %QW5   : INT  := 0;

IF Heartbeat >= 30000 THEN Heartbeat := 0; ELSE Heartbeat := Heartbeat + 1; END_IF;
```

It runs as a single cyclic task with a 20 ms interval (a 50 Hz scan).

The most important design decision is what the program does **not** do. `SSR_Control` is never assigned in the program body. Its value comes only from external Modbus writes to coil 0. This is not an omission. It is the point of the target: nothing in the PLC arbitrates who is allowed to set that bit, which is how an unauthenticated Modbus device behaves and which makes an "unauthorised write" attack meaningful to demonstrate. The same pattern applies to the five mirror registers.

#### 3.2.1.2 Register map

**Table 3.1 — Modbus / PLC register map (the contract between `ids/`, `attack/` and `hmi/`)**

| Modbus object | IEC address | Name | Access | Scale | Purpose |
|---|---|---|---|---|---|
| Coil 0 | `%QX0.0` | `SSR_Control` | R/W | boolean | Commands the relay. BCM14 / pin 8 → D4184 → SSR → motor. The attack target. |
| Holding reg 0 | `%QW0` | `Heartbeat` | R | count | Free-running 0 → 30000, +1 per 20 ms scan. Moving means the runtime is scanning; frozen means nothing else the PLC reports can be trusted. |
| Holding reg 1 | `%QW1` | `Voltage_x10` | R/W | volts × 10 | FDIA target; written by the bridge |
| Holding reg 2 | `%QW2` | `Current_x100` | R/W | amps × 100 | FDIA target |
| Holding reg 3 | `%QW3` | `RPM_raw` | R/W | RPM | FDIA target |
| Holding reg 4 | `%QW4` | `Temp_x10` | R/W | °C × 10 | FDIA target |
| Holding reg 5 | `%QW5` | `ApparentPower_x10` | R/W | watts × 10 (V × I; no power factor measured) | FDIA target; internal-consistency check (Stage 6c) |

Fixed-point scaling is used because this OpenPLC version provides no floating-point registers. A reader converts with `value = register / scale`.

#### 3.2.1.3 The FDIA target and the input-register constraint

The real sensors are wired to the IDS laptop, so an attacker on the network has nothing to corrupt: there is no PLC-reported sensor value. To make false data injection a real, testable attack, `ids/bridge.py` mirrors the live Arduino readings into holding registers 1–5 during normal operation. The PLC then "reports" voltage, current, speed, temperature and apparent power over Modbus TCP as any SCADA point would, and an attacker can corrupt that copy by a malicious write. The IDS detects the corruption because its own ground-truth read is taken straight from the serial port before the bridge touches it (Stage 6e), and the registers' internal consistency (`ApparentPower ≈ Voltage × Current`, scaled) is checked separately (Stage 6c).

This is a **declared testbed simplification**: with no second physical sensor set, the real measurement is mirrored into the PLC's process image to stand in for the PLC's own sensor inputs. Both the attack and the detection are real. Declaring it is standard practice.

Two implementation findings belong here.

**Holding registers, not input registers.** The design document describes the mirror as "input registers". True Modbus input registers (function code 4) are read-only to every client, so neither the bridge nor an attacker could write them. The mirror therefore uses ordinary `%QW` holding registers (function codes 3, 6, 16), the same read/write pattern already used for `SSR_Control`. This is a Modbus-semantics constraint that the original design did not account for.

**Registers work without redeploying the program.** During integration it was found that OpenPLC's Modbus server accepts reads and writes to `%QW1`–`%QW5` as generic memory even though the program then deployed on the Pi did not declare them; a value written persisted and read back correctly. Consequently the mirror worked before the extended `.st` file was uploaded. The `.st` changes are still worth deploying (so that the web UI and any future recompile reflect the address map correctly), but they are not a functional dependency. (A comment in `ids/config.yaml` still says the registers are "not yet deployed"; that comment predates the finding.)

#### 3.2.1.4 The `%QW0` PWM caveat

On the OpenPLC Raspberry Pi hardware layer, `%QW0` is both holding register 0 **and** the hardware PWM output on BCM18 (physical pin 12). The heartbeat counter therefore drives a constantly changing duty cycle on that pin. This is harmless only if nothing is wired to pin 12, so **pin 12 must be left unconnected**. If real PWM output is ever required, the heartbeat should be moved to `%QW1`, which has no pin attached. `%QW1`–`%QW5` were confirmed to have no physical binding on this hardware layer.

#### 3.2.1.5 OpenPLC runtime settings

The runtime is configured through its web interface: hardware layer set to *Raspberry Pi* (this activates the GPIO map), the Modbus TCP server enabled on port 502, "Start OpenPLC in RUN mode" enabled so that the target survives a power cycle, and the program compiled **on the Pi** (compiling on another machine is not evidence that it compiles on the Pi) and started. Default web credentials were deliberately left unchanged, since this is an intentionally vulnerable target. The Modbus unit ID is the OpenPLC default of 1.

### 3.2.2 Raspberry Pi GPIO mapping and the relay bring-up history

#### 3.2.2.1 The verified pin map

OpenPLC's Raspberry Pi hardware layer uses wiringPi numbering. The mapping below was verified against the OpenPLC v3 `raspberrypi.cpp` source rather than assumed.

**Table 3.2 — Raspberry Pi GPIO pin mapping**

| OpenPLC address | BCM GPIO | Physical pin | Role in this project |
|---|---|---|---|
| `%QX0.0` | 14 | 8 | **`SSR_Control`. The only output wired.** |
| `%QX0.1` | 15 | 10 | Unused |
| `%QX0.2` | 23 | 16 | Unused |
| `%QX0.3` | 24 | 18 | Unused |
| `%QX0.4` | 25 | 22 | Unused |
| `%QX0.5` | 8 | 24 | Unused |
| `%QX0.6` | 7 | 26 | Unused |
| `%QX0.7` | 12 | 32 | Unused |
| `%QX1.0` | 16 | 36 | Unused |
| `%QX1.1` | 20 | 38 | Unused |
| `%QX1.2` | 21 | 40 | Unused |
| `%IX0.0`–`%IX0.7` | 2, 3, 4, 17, 27, 22, 10, 9 | 3, 5, 7, 11, 13, 15, 19, 21 | Inputs. Unused as inputs. |
| `%QW0` | 18 (PWM) | 12 | Heartbeat register; **leave unconnected** |

*(Physical-pin numbers for the input row are the standard 40-pin header positions of those BCM pins.)*

#### 3.2.2.2 The bring-up history: three attempts

The relay took three attempts to work, and the history is instructive because each failure mode maps to a security-relevant lesson.

**Attempt 1: GPIO22 / physical pin 15.** The relay was originally wired here and never worked. GPIO22 is `%IX0.5`, an **input** in this hardware layer's map, not an output. Compounding this, the ladder-logic coil was bound to the wrong address (`%QX0.2`) at the time. The root cause of the failure was in fact this mis-bound address as much as the pin choice.

**Attempt 2: GPIO27 / physical pin 13, driven by a direct `RPi.GPIO` script.** The relay was briefly moved to GPIO27 and driven by a script that bypassed OpenPLC. It worked electrically and was **reverted** for two reasons. First, GPIO27 is `%IX0.4`, also an input in this map. Second, and more important, a script driving the pin directly defeats the project's whole threat model. The commanded-versus-observed physics check is only meaningful if a Modbus coil write is what actually actuates the relay. If a bypass script can also actuate it, the check proves nothing. Design principle P2 (no bypass) dates from this episode.

**Attempt 3, current: GPIO14 / physical pin 8 (`%QX0.0`).** Confirmed working end to end: OpenPLC → GPIO14 → D4184 → SSR → motor. Coil 0 is bound to the matching address. The relay and motor were also confirmed controllable by a direct Modbus TCP `write_coil` to coil 0, independent of the HMI, and that method became the baseline for the attack scripts and for the labelled commanded-versus-observed test case.

### 3.2.3 The switching path and the mains circuit

#### 3.2.3.1 The Fotek SSR-40DA solid-state relay

A solid-state relay switches an AC load with no moving contacts. A small DC control voltage (3–32 V) across the input terminals lights an internal LED that is optically coupled to a triac/thyristor pair; the triac then conducts load current, and stops conducting at the next zero crossing of the load current after the control signal is removed. Optical coupling isolates the control side galvanically from the AC side.

The SSR-40DA was chosen over a mechanical relay because it has no contacts to wear out or arc, which matters since the attack suite deliberately cycles the relay quickly. The trade-off is that the device is **on/off only**: it offers no phase-angle or proportional control. The team originally intended motor-speed control, established that this relay cannot provide it, abandoned the goal, and pursued a discrete on/off command instead (with the IEC 104 single-command type as the eventual protocol target for that same action).

#### 3.2.3.2 The D4184 MOSFET driver module

A Raspberry Pi GPIO pin sources only a few milliamps at 3.3 V and is not designed to drive a relay input directly. A D4184 N-channel MOSFET module sits between the pin and the SSR control terminals. When GPIO14 is high, the MOSFET conducts and the SSR's DC control input (terminals 3 and 4) is energised.

Two alternatives were considered and rejected. A **PC817 optocoupler** would add galvanic isolation but needs surrounding passive components to bias correctly. A **discrete BC547/2N2222 transistor stage** is cheaper but easy to bias incorrectly on a breadboard. The D4184 is a ready-made module that performs the same function with the fewest opportunities for wiring error. One detail is not recorded anywhere in the project's notes: the exact DC supply rail feeding the module's own VCC (commonly the Pi's 5 V rail for modules of this type). It should be verified and recorded before submission [FILL].

#### 3.2.3.3 The high-voltage circuit

The only part of the rig that carries mains voltage is the switched-Live circuit. The as-built path is:

```
Mains L/N → RCCB → MCB → SSR AC terminal 1
SSR AC terminal 2 → (Live wire cut) → ACS712 IP+ → IP− → Motor Live
Mains Neutral → Motor Neutral (straight through, untouched)
ZMPT101B sense leads → across the SSR's load-side (motor-side) AC terminals
```

**Table 3.3 — High-voltage connections and why each is made as it is**

| Connection | Carries | Rationale |
|---|---|---|
| Mains → **RCCB** | 230 V AC | Trips on earth-leakage (current returning by a path other than the neutral). Standard protection for a bench where students handle mains wiring. |
| RCCB → **MCB** | 230 V AC | Trips on overcurrent or short circuit; protects wiring and SSR from a downstream fault, for example while re-terminating the cut Live wire. Placed after the RCCB so both fault types are covered before power reaches the switching and sensing hardware. |
| MCB → **SSR terminal 1** | 230 V AC | Input side of the switch. |
| SSR terminal 2 → **ACS712 IP+** | 230 V AC, switched | The Live wire is deliberately **cut** here so the current sensor sits **in series**. A current sensor must be in the current path; it cannot be tapped like a voltage sensor. |
| ACS712 IP− → **Motor Live** | 230 V AC, switched | Completes the switched-Live path. |
| Mains Neutral → **Motor Neutral** | 230 V AC | Untouched, and downstream of the RCCB, which needs to see both Live and Neutral to detect an imbalance. Only the Live leg is switched and instrumented. |
| **ZMPT101B** sense leads | 230 V AC (isolated) | Placed across the SSR **load side**, not the mains input. Sensing after the SSR makes the voltage reading reflect the relay's actual switched state, so it works as an independent cross-check on whether the SSR really opened or closed. |

#### 3.2.3.4 Galvanic isolation and grounding

Three separate galvanic barriers stand between the 230 V circuit and every low-voltage board: the SSR's internal optical control path, the ACS712's Hall-effect sensing (no direct electrical connection between its high-current path and its analogue output), and the ZMPT101B's internal step-down transformer. None of the Pi, the Arduino or the IDS laptop shares a ground or a signal line with the mains circuit; only the *output* side of these three isolating components touches the low-voltage electronics.

Only two logic grounds are deliberately tied together: the Arduino's GND and the Pi's GND, because the DHT11 draws its power from the Pi's 3.3 V rail while its data line is read by the Arduino (Section 3.2.4). The IDS laptop's ground is not wired to either board. The Arduino link is USB (its own isolation by design of the interface) and the Pi link is wireless. The IDS host therefore has no direct galvanic connection to the rig. This is part of why the sensor readings can be described as being on a channel the attacker cannot reach: there is no electrical path from the Modbus network into the sensor wiring at all.

#### 3.2.3.5 What was designed but not built: an open risk

The original circuit sketch also showed three protective features. **None was installed**, as confirmed with the team on 2026-09-16. Earlier project notes wrongly described the snubber as installed; that has been corrected, and it is reported here as it is.

| Feature on the sketch | Purpose | Status |
|---|---|---|
| **RC snubber** (0.1 µF / 400 V in series with 47–100 Ω, 1–2 W, across SSR AC terminals) | Absorb the voltage transient generated when an SSR turns off an inductive load such as a motor winding | **Not installed** |
| **MOV** (metal-oxide varistor, same location) | Clamp voltage spikes above a threshold | **Not installed** |
| **Earth-fault-detection loop** (monitoring motor chassis with an "SSR feedback" signal) | Detect chassis leakage and feed it back | **Not installed**; only the RCCB protects against earth leakage |

**Why this matters.** Switching off an inductive load generates a voltage transient because the winding's current cannot change instantly. Snubbers and varistors exist to absorb it. Without one, repeatedly cycling the SSR at high rate, which is exactly what the `write-flood` attack does deliberately, gives the transient no suppression and could over time exceed the SSR's rated voltage. The attack script limits itself to five toggles per second in code to protect the relay, but that is a software mitigation of a hardware gap. The risk is recorded as **unmitigated**. The mitigation, if the rig is revisited, is what was originally sketched: an RC snubber or MOV across SSR terminals 1–2.

This entry is also an example of the report's honesty principle (NFR-6): a protective feature that appeared in the design but was not built is stated as such rather than silently presented as part of the system.

### 3.2.4 The Arduino Uno sensor hub

#### 3.2.4.1 Why one combined hub

The independent sensing channel is one Arduino Uno reading four sensors and streaming them over a single USB-serial cable. The alternative, separate modules each with its own link, was rejected. One hub means exactly one serial link to manage, one age/staleness field in the pipeline, and one place, the sketch, that owns sensor-validity gating (rejecting bad DHT11 reads, rejecting noisy RPM pulses) before anything reaches the detection logic.

The hub replaced an earlier design that used a PZEM-004T-100A energy meter over Modbus-RTU for voltage, current, power and power factor. The PZEM **never responded** on any baud rate, address or function-code combination despite confirmed 230 V at its terminals, and was formally abandoned. (The field name `pzem_age` survives in the code for schema stability only.) An ADS1115 16-bit ADC, provisioned for an earlier abandoned ACS712 I²C chain, is unused and kept as a spare.

The cost of dropping the PZEM is that true power and power factor are not measured; apparent power is estimated as V × I, and this is documented wherever the estimate is used.

#### 3.2.4.2 The four sensors

**Table 3.4 — Sensor hub summary**

| Sensor | Measures | Pin | Conditioning and calibration | Update rate |
|---|---|---|---|---|
| ZMPT101B | AC voltage, motor side | A0 | RMS over 1000 samples (≈ 200 ms, 10 mains cycles); `CAL_FACTOR ≈ 657` | ≈ 5/s |
| ACS712-20A | AC current | A1 | 100 mV/A; zero offset auto-calibrated from 500 no-load samples at start-up | ≈ 5/s |
| DHT11 | Temperature | D7 | Range gate 0–50 °C; NaN/out-of-range rejected, last good value held | ≤ 0.5 Hz |
| IR slotted disc | Shaft speed | D3 (interrupt) | Falling-edge count; 3000 µs ISR debounce; median-of-3 over 1 s windows | ≈ 1/s window |

**ZMPT101B (voltage).** The module contains a precision voltage transformer and an op-amp stage that produce a low-voltage AC waveform centred on mid-supply. The Arduino samples it on A0, computes the RMS about the mid-point and applies the empirical `CAL_FACTOR ≈ 657` to convert to volts. The sampling window was widened to 1000 samples (about 200 ms, ten mains cycles) to smooth reading-to-reading jitter, and with the motor running the reading is stable at about 226–227 V (±0.1 V) in bench checks. Its sense leads are across the SSR load side, so the reading follows the relay's switched state.

*Known unfixed issue.* With the SSR open, the load-side node floats and reads roughly 3–10 V rather than 0 V. A bleeder resistor (about 100 kΩ–1 MΩ, line-voltage rated) across the load-side terminals would pull the node to zero. The fix was deprioritised and not installed. Its consequence for the detection design is that the idle voltage threshold has a floor of 3.0 V, not zero, and "voltage present" cannot be used alone as an on/off indicator.

**ACS712-20A (current).** A Hall-effect sensor whose analogue output is galvanically isolated from its high-current path, so a mains-carrying conductor can be measured by a 5 V microcontroller. Sensitivity for this variant is 100 mV/A around a zero-current output of VCC/2 (about 2.5 V). With a 10-bit ADC at 5 V (about 4.9 mV per count) one count corresponds to roughly 49 mA, which is the resolution floor. That is adequate for a no-load motor running near 0.76 A but coarse at idle (0.06 A). The zero offset is calibrated automatically at every start-up by averaging 500 no-load samples. A previous unit was faulty (baseline stuck near 0.5–0.6 V rather than mid-rail) and was physically replaced; auto-calibration also absorbs unit-to-unit variation without a fixed constant in code.

**DHT11 (temperature).** A coarse digital sensor (±2 °C, 1 °C resolution, at most one reading per two seconds, 0–50 °C). Only temperature is used; humidity is deliberately ignored. Its VCC is taken from the **Pi's 3.3 V rail**, not the Arduino's, and its GND is tied to both the Arduino's and the Pi's ground. This cross-board arrangement is why the two boards' grounds are bridged (the only such bridge in the rig). DATA goes to Arduino pin 7 and needs a 4.7–10 kΩ pull-up if the breakout lacks one. The sketch enforces 0–50 °C and holds the last good value on a bad read.

**IR slotted-disc sensor (speed).** A slotted disc on the shaft interrupts an infrared beam, giving a digital pulse train on Arduino pin 3, one of the Uno's two external-interrupt pins. Pulses are counted on the falling edge in an interrupt service routine rather than polled, because polling in the main loop could miss pulses at high shaft speed. Two noise defences apply: an ISR **debounce** rejecting pulses closer than 3000 µs (protecting against electromagnetic interference from the nearby SSR), and a **median-of-3** filter over the last three one-second pulse counts. RPM is derived as pulses per second × 60 ÷ slots per revolution (`SLOTS_PER_REV`, currently 1). A plausibility ceiling of 1000 pulses/s (60,000 RPM) is deliberately loose because the unloaded motor's true no-load speed is expected to exceed its rated 18,000 RPM.

#### 3.2.4.3 The serial protocol

The sketch prints one human-readable line at about five per second:

```
[t=<millis>ms] Voltage: <V> V | Current: <A> A | Temp: <C or "-- (warming up)"> | RPM: <value or "-- (noise, rejected)">
```

`ids/collectors/arduino.py` parses it with `pyserial` at 115200 baud. A placeholder such as "warming up" or "noise, rejected" parses to `None`, not zero (principle P3). The same USB cable powers the Arduino, so opening the serial port resets it: the collector's brief "warm-up" after every (re)connection is a direct consequence of that shared cable, not a fault. The collector also computes `rpm_rate` and `temp_rate` (rate-of-change signals) for Stage 3.

#### 3.2.4.4 Known sensor issues

The hardware work is complete, but four sensor behaviours are open or partly resolved. They are reported here because each affects how results should be read.

**Table 3.5 — Sensor findings and their status**

| Finding | Evidence | Status | Effect on the report |
|---|---|---|---|
| **Floating voltage when SSR open** | 3–10 V instead of 0 V | Open; bleeder resistor planned, not fitted | Voltage floor set to 3.0 V; "on/off" is inferred from current and RPM, not voltage alone |
| **DHT11 half-value misread** | Temperature reads exactly half the true value (17.0 instead of 34.0) for 3–5 consecutive ticks; lands inside the 0–50 °C gate | Confirmed by the team as fixed on the sketch/hardware side later the same day | Caught by Stage 3's rate check, not by the range gate. Shows that a range gate alone cannot catch a plausible-but-corrupted read |
| **RPM scale uncertainty** | A second magnet was added to the pickup on 2026-09-16 for denser sensing; the sketch's `SLOTS_PER_REV` was never updated from 1. Measured running RPM is 16,000–16,841, while the motor's expected no-load speed is above 18,000 | **Unresolved** | If the second magnet doubles the pulse count, true speed is about half the reported value (≈ 8,100 RPM). Thresholds bound *what the collector reports*, so detection is unaffected, but the absolute RPM figure should not be quoted as a physical measurement |
| **RPM latched high after rapid switching** | After a burst of rapid SSR toggling (write-flood data collection), reported RPM stuck at roughly 19,000–20,600 for 15 s or more while current stayed at idle (≈ 0.06 A), confirming the motor was genuinely off; it survived two restarts of the IDS software | Open; a power-cycle of the Arduino is the first remedy; sketch not modified | Stage 2 and Stage 6 correctly kept flagging the inconsistency. Indicates the debounce does not fully cover heavy EMI |

An observation on the last two findings is offered as an *inference to be tested*, not a result. The 3000 µs debounce admits at most 1 / 0.003 s ≈ 333 pulses per second, which at one pulse per revolution corresponds to about 20,000 RPM. The stuck readings (19,000–20,600) sit at that ceiling, which is what one would expect if noise pulses were arriving faster than the debounce interval and being admitted at the maximum permitted rate. Confirming this needs the sketch inspected directly, or an independent RPM reference such as a tachometer or strobe. Software analysis alone cannot settle either RPM question.

#### 3.2.4.5 Why the sensor channel is trustworthy for the threat model

The independence argument can now be stated concretely. The four sensors terminate at the Arduino; the Arduino terminates at the IDS laptop's USB port; and no component in that chain has a network stack. To alter a reading, an attacker would need physical access to the sensors, the wiring or the laptop, all of which are outside the threat model (Table 1.3). An attacker who fully controls the Modbus network can change what the PLC reports, but not what the IDS measures. This is the property that lets Stage 6e treat a disagreement between the two as evidence of tampering.

---

# DATA THE TEAM MUST SUPPLY BEFORE SUBMISSION (not recorded in the project files)

1. RCCB and MCB ratings (current, trip sensitivity) and manufacturers.
2. Motor make, model and full nameplate (voltage, current, rated speed, power).
3. Raspberry Pi OS version and OpenPLC version string.
4. IDS laptop and Kali laptop specifications (CPU, RAM, OS build).
5. The DC supply rail feeding the D4184 module's VCC.
6. Number of slots and magnets on the speed-sensor disc (needed to resolve the RPM scale).
7. Confirmed Modbus unit ID from the OpenPLC settings page.
8. Photographs of the bench, the wiring, and the enclosure (for Section 3.3 and the figures list).

---
*End of Part 2. Estimated length: about 17–19 pages at 12 pt, 1.5 spacing, including tables. Next: Part 3 (Chapter 3 software half: network and configuration, the seven-stage pipeline, the gateway, dashboard/HMI, and 3.3 experimental setup).*
