# Chapter 3|SYSTEM DESIGN

## 3.1 Block diagram, coding algorithm and implementation

### 3.1.1 Architecture

Figure 3.1 is the block diagram of the system. It has thirteen numbered blocks in four groups: the **power path** (blocks 1–4), the **control path** (blocks 5 and 7), the **independent sensing path** (blocks 6 and 8), and the **network side** (blocks 9–13). Blocks 10, 12 and 13 are software running on one Windows laptop, the IDS laptop; the attacker (block 11) is a separate Kali Linux virtual machine.

![Figure 3.1: System block diagram (numbered blocks are explained in Section 3.2)](fig3_1_architecture.png){14.5}

The diagram is read along four paths:

- **Power path (1 → 2 → 3 → 4).** Single-phase 230 V mains passes through an RCCB and MCB to the solid-state relay, which switches the 1 HP motor.
- **Control path (10 or 11 → 9 → 7 → 5 → 3).** A Modbus TCP write to coil 0 reaches the PLC over the network; the PLC sets GPIO14; the MOSFET driver turns the relay on or off. This is the only way the motor can be switched, and it is the attack surface.
- **Independent sensing path (4 → 6 → 8 → 13).** Sensors on the motor circuit feed the Arduino, which reaches the IDS over a private USB-serial cable. No block on this path is connected to the network, so an attacker cannot alter what it reports.
- **Monitoring and enforcement (9 ↔ 13, 11 → 12 → 9, 13 → 12).** The IDS reads the PLC and watches the network traffic; the security gateway passes only permitted requests; and a physics alarm from the IDS locks the gateway against further writes. The dashed "direct" arrow shows that an attacker who does not go through the gateway still reaches the network: the gateway protects only traffic routed through it.

The security argument rests on the separation of these paths: an attacker who fully controls the control path and the network still cannot alter what the IDS measures directly off the motor, which travels only on the sensing path.

Table 9.40: Blocks of Figure 3.1 and where each is explained

| Block | Name | Function | Section |
|---|---|---|---|
| 1 | 230 V AC mains | Single-phase supply for the motor | 3.2.3 |
| 2 | RCCB + MCB | Earth-leakage and overcurrent protection ahead of the relay | 3.2.3 |
| 3 | Solid-state relay | Switches the motor supply on or off; no proportional control | 3.2.3 |
| 4 | 1 HP motor | The controlled process; runs unloaded | 3.2.3 |
| 5 | MOSFET driver | Turns the 3.3 V GPIO signal into the relay's DC control input | 3.2.3 |
| 6 | Sensors | Voltage (ZMPT101B), current (ACS712), temperature (DHT11), speed (IR disc) | 3.2.4 |
| 7 | PLC | Raspberry Pi 3B running OpenPLC; coil 0 drives GPIO14; publishes heartbeat and mirror registers | 3.2.1, 3.2.2 |
| 8 | Arduino Uno | Reads the four sensors and sends one line five times a second over USB | 3.2.4 |
| 9 | Modbus TCP network | College WiFi carrying all Modbus traffic to port 502 | 3.2.5 |
| 10 | Operator HMI | Legitimate on/off control and plant view | 3.2.7 |
| 11 | Attacker laptop | Kali Linux VM running the attack scripts | 3.2.8 |
| 12 | Security gateway | Modbus proxy that rejects non-allowlisted sources, replays and, under lockdown, writes | 3.2.6 |
| 13 | IDS | Collectors, seven detection stages, FDIA bridge, storage and dashboard | 3.1.2, 3.2.7 |

Seven design principles run through the rest of the design:

- **Independence of evidence:** at least one channel must be out of the attacker's reach, otherwise physics validation is circular.
- **No bypass:** the relay moves only through a Modbus coil write; a script driving the pin directly would defeat every commanded-versus-observed check.
- **Unknown is not zero:** a missing measurement is `None`/`NaN`; filling it with zero fabricates an implausible reading.
- **Pure-function detectors:** each maps one frame to ok, alert or skip, so stages are independently testable and any subset can be run for ablation.
- **Calibrate from data, verify live:** no threshold is trusted until derived from recorded data and checked on the live plant.
- **Hard-kill-safe storage:** every flush writes a complete, closed file.
- **Configuration without hand edits:** shared values are committed; per-machine values are written by a tool.

### 3.1.2 Pipeline algorithm

Three collector threads keep only their latest reading behind a lock: the **poller** reads coil 0, the heartbeat and the five mirror registers in one round trip; the **sniffer** classifies every Modbus/TCP packet in a rolling one-second window; and the **Arduino collector** parses the serial line. A loop on a monotonic 10 Hz clock assembles a feature frame, derives the coil edge, runs the seven detectors in order (Stage 7 receives the verdicts of Stages 1–6 for the same tick), fuses the verdicts into incidents, gives them to the lockdown controller and stores the frame (Figure 3.2). The verdict of every stage is `ok`, `alert` (with type, confidence 0–1 and evidence) or `skip`, meaning it could not evaluate; skip is neither alert nor ok, which keeps a stage with a missing input from reporting a false "OK".

Table 9.2: Feature-frame field groups

| Group | Fields | Source |
|---|---|---|
| Commanded state | `coil0_cmd`, its age, `coil0_edge` (`off_to_on` or `on_to_off`), `time_since_edge` | Poller; edge derived in the assembler |
| Liveness | `heartbeat`, `heartbeat_rate`, `heartbeat_frozen` | Poller |
| Direct sensors (ground truth) | `rpm`, `rpm_rate`, `temp_c`, `temp_rate`, `current_a`, `voltage_v`, and their ages | Arduino collector |
| PLC-reported copy (FDIA target) | `plc_voltage_v`, `plc_current_a`, `plc_rpm`, `plc_temp_c`, `plc_power_w`, `plc_mirror_age` | Poller reading the mirror registers |
| Network window (about 1 s) | `pkt_rate`, `poll_rate`, `write_rate`, `unknown_src_pkts`, `bad_fc_pkts`, `bad_addr_pkts`, `malformed_pkts`, `duplicate_pkts`, `tcp_syn_rate`, `tcp_conns` | Sniffer |
| Labelling | `attack_run_id`, `label` | Store |

![Figure 3.2: Detection pipeline: collectors, feature frame, seven stages, fusion, storage, lockdown and gateway](fig3_2_pipeline.png){15.5}

Table 3.2: The seven stages

| Stage | Inputs | Alerts on | Notes |
|---|---|---|---|
| 1 Network policy | Sniffer counts | Write from a non-allowlisted source; disallowed function code; address outside the map; malformed PDU | Policy lives in the sniffer; reads allowed from any source |
| 2 Threshold | RPM, temperature, current, voltage | A value outside a calibrated interval | Skips signals not yet observed |
| 3 Rate of change | RPM and temperature rates | Slope beyond what the plant's inertia allows | Catches values that "teleport" inside static bounds |
| 4 Availability | Heartbeat; poll, write, connection and SYN rates | Frozen or mis-paced heartbeat; floods | Worst check reported; all values in evidence |
| 5 Sequence / replay | Duplicate-PDU count; coil edges | Exact `(source, transaction ID, payload)` repeat within 60 s; coil edges closer than 1.0 s | Stateful |
| 6 Physics | Command, direct sensors, PLC-reported copy | Commanded state contradicted by current or RPM; command with no transient or transient with no command; PLC-reported power inconsistent with reported V and I; PLC-reported value differing from the sensor | Grace periods after each edge |
| 7 ML | 24 raw features and 12 stage-verdict features | Predicted attack class | Tree ensemble (Extremely Randomized Trees) |

Stage 1's policy is implemented in the sniffer, which classifies every request *to* the PLC (Table 9.3). Reads are allowed from any source; writes are gated by the allowlist.

Table 9.3: Sniffer classification policy

| Test | Category |
|---|---|
| Segment too short for an MBAP header and function code, protocol ID not 0, or length field not matching the payload | `malformed` |
| Function code not in {1, 2, 3, 4, 5, 6, 15, 16} | `bad_fc` |
| Write function code (5, 6, 15, 16) from a source not on the allowlist | `unknown_src` |
| Function code 2, or a coil function addressing anything but coil 0 | `bad_addr` |
| Register write not addressing a mirror register (the heartbeat is PLC-owned) | `bad_addr` |
| Register read whose whole address range falls outside registers 0–5 | `bad_addr` |
| Otherwise-valid request whose exact `(source, transaction ID, payload)` was seen within the replay window | `duplicate` |
| Otherwise-valid read or write | `poll` or `write` |

**Stage 6** compares what the network says with what the plant does. *6a* requires the direct current and RPM to agree with the commanded state, each only after its own settling grace since the last edge (current 1.5 s; RPM 6.0 s after a start and 15.0 s after a stop). *6b* requires real movement after a command and flags movement with no command (a shaft turned by hand). *6c* checks that reported apparent power equals reported voltage times current, which exposes an edit of a single register. *6e* compares each PLC-reported value with the direct sensor reading using the tolerance `|reported − truth| > max(floor, |truth| × pct)`, and is evaluated only while the mirror is fresh (under 5 s old), because a stopped bridge freezes the registers and is a liveness problem, not an injection. The thermal model (6d) is not built.

**Stage 7** is a supervised classifier over 36 features and seven classes. The saved model is scikit-learn's `ExtraTreesClassifier` [@geurts] (200 trees, `min_samples_leaf = 8`, balanced class weights), a Random Forest variant [@breiman] that scored a higher macro-F1 than a Random Forest on the same split. `unauthorized_write` and `dos_write_flood` are excluded from training (Section 4.1.7).

**Fusion** logs every verdict and turns any alerting stage into an incident; two or more alerting stages in one frame raise its confidence by 0.15. **Storage** uses Parquet for frames (a complete, closed file per 30 s flush, so a killed process loses at most the last 30 s) and SQLite for attack-run labels, verdicts and incidents.

## 3.2 Explanation of each component in the block diagram

### 3.2.1 PLC program and register map (block 7)

The OpenPLC program is deliberately minimal: one output coil, six holding registers, and a heartbeat counter on a 20 ms task. `SSR_Control` is never assigned in the program body; its value comes only from external Modbus writes, so nothing in the PLC arbitrates who may set it, which is how a real unauthenticated device behaves.

Table 3.3: Modbus register map

| Object | Address | Name | Access | Scale / purpose |
|---|---|---|---|---|
| Coil 0 | `%QX0.0` | `SSR_Control` | R/W | GPIO14 to D4184 to SSR to motor; the attack target |
| Holding 0 | `%QW0` | `Heartbeat` | R | +1 per scan, 0 to 30,000; frozen means the runtime is not scanning |
| Holding 1–5 | `%QW1`–`%QW5` | Voltage×10, Current×100, RPM, Temp×10, Power×10 | R/W | FDIA target: mirrored sensor readings, fixed-point |

Real sensors are wired to the IDS laptop, so on their own they give a network attacker nothing to corrupt. `ids/bridge.py` therefore mirrors the live Arduino readings into holding registers 1–5 twice a second, in one function-code-16 write, so the PLC "reports" them like any SCADA point; the IDS compares that copy with its own ground truth taken before the bridge. This is a declared testbed simplification: the attack and the detection are both real. Two findings: the mirror must use holding registers because true input registers (FC 4) are read-only to every client; and OpenPLC's Modbus server accepts reads and writes on `%QW1`–`%QW5` as generic memory even before the program declares them. `%QW0` doubles as hardware PWM on physical pin 12, which must therefore stay unconnected.

### 3.2.2 GPIO mapping and the relay bring-up (blocks 7 and 5)

OpenPLC's Raspberry Pi layer (wiringPi numbering, verified against the source) maps `%QX0.0` to BCM 14 (pin 8), `%QX0.1`–`%QX0.7` to BCM 15, 23, 24, 25, 8, 7, 12, and `%QX1.0`–`%QX1.2` to BCM 16, 20, 21. Inputs `%IX0.0`–`%IX0.7` are BCM 2, 3, 4, 17, 27, 22, 10, 9. The relay took three attempts. It was first wired to GPIO22, which is an *input* (`%IX0.5`); the ladder coil was also bound to the wrong address, and it never worked. It was then driven from GPIO27 by a direct `RPi.GPIO` script, which worked electrically but was reverted: GPIO27 is also an input, and a script that drives the pin directly bypasses OpenPLC and makes every commanded-versus-observed check meaningless. The working design is GPIO14 (`%QX0.0`), confirmed end to end, and also controllable by a direct Modbus `write_coil`.

Table 9.4: Raspberry Pi GPIO map (verified against the OpenPLC source)

| OpenPLC address | BCM GPIO (physical pin) | Role in this project |
|---|---|---|
| `%QX0.0` | 14 (8) | **`SSR_Control`: the only output wired** |
| `%QX0.1` to `%QX0.7` | 15, 23, 24, 25, 8, 7, 12 (10, 16, 18, 22, 24, 26, 32) | Unused |
| `%QX1.0` to `%QX1.2` | 16, 20, 21 (36, 38, 40) | Unused |
| `%IX0.0` to `%IX0.7` | 2, 3, 4, 17, 27, 22, 10, 9 | Inputs, unused (GPIO27 is `%IX0.4`, GPIO22 is `%IX0.5`) |
| `%QW0` | 18, hardware PWM (12) | Heartbeat register; **leave pin 12 unconnected** |

### 3.2.3 Power and switching path (blocks 1–5)

The **motor** (block 4) is a 1 HP universal motor fed from single-phase 230 V mains (block 1). It runs permanently unloaded, since the rig has no way to apply a mechanical load, so every threshold in this report is built on its no-load behaviour (about 0.77 A and 16,000 RPM as reported when running) rather than its full-load nameplate rating of 6–8 A. The **RCCB and MCB** (block 2) sit at the mains input ahead of everything else: the RCCB trips on earth leakage and the MCB on overcurrent or short circuit, which matters on a bench where students re-wire 230 V connections.

A GPIO pin cannot drive the SSR input directly, so a D4184 MOSFET module sits between them (chosen over a PC817 optocoupler stage and a discrete transistor stage as the option with fewest wiring errors). The SSR switches the motor's AC supply with no moving contacts, which suits an attack suite that cycles it rapidly. The mains path is: mains, RCCB, MCB, SSR terminal 1; SSR terminal 2 (Live cut here), ACS712 in series, motor Live; Neutral straight through. The ZMPT101B is placed across the SSR **load side**, so its reading follows the relay's actual switched state. Three galvanic barriers separate the 230 V circuit from every low-voltage board: the SSR's optical control path, the ACS712's Hall-effect sensing and the ZMPT101B's transformer. The only two logic grounds tied together are the Arduino's and the Pi's, because the DHT11 draws power from the Pi's 3.3 V rail while its data line is read by the Arduino.

Table 9.5: High-voltage connections

| Connection | Rationale |
|---|---|
| Mains to RCCB | Trips on earth leakage; standard protection where students handle mains wiring |
| RCCB to MCB | Trips on overcurrent or short circuit, for example while re-terminating the cut Live wire |
| MCB to SSR terminal 1 | Input side of the switch |
| SSR terminal 2 to ACS712 to motor Live | The Live wire is cut so the current sensor sits in series: a current sensor must be in the current path |
| Neutral to motor Neutral | Untouched and downstream of the RCCB, which needs both conductors to detect an imbalance |
| ZMPT101B leads across the SSR load side | Sensing after the SSR makes the voltage reading follow the relay's actual state |

**Planned hardware protection.** The design also specifies an RC snubber and a varistor across the SSR and an earth-fault-detection loop; these are still to be fitted. Until then the snubber's role (absorbing the voltage transient when an inductive load is switched off) is covered by a software limit: the write-flood attack caps relay switching at five toggles a second. Fitting the snubber is a prerequisite for any extended write-flood testing (Chapter 5).

### 3.2.4 Sensors and Arduino sensor hub (blocks 6 and 8)

One Arduino Uno reads four sensors and prints one line about five times a second (`Voltage: … | Current: … | Temp: … | RPM: …`), which `arduino.py` parses with placeholders becoming `None`. It replaced a PZEM-004T that never responded. Table 3.4 summarises the sensors and Table 3.5 the findings that affect how results are read.

Table 3.4: Sensor hub

| Sensor | Pin | Conditioning and calibration |
|---|---|---|
| ZMPT101B (voltage) | A0 | RMS over 1,000 samples (200 ms); calibration factor about 657; stable 226–227 V running |
| ACS712-20A (current) | A1 | 100 mV/A; zero offset auto-calibrated from 500 no-load samples at start-up; about 49 mA per ADC count |
| DHT11 (temperature) | D7 | Range gate 0–50 °C; bad reads rejected, last good value held; powered from the Pi's 3.3 V |
| IR slotted disc (speed) | D3 (interrupt) | Falling-edge count; 3000 µs ISR debounce; median of three 1-s counts |

Table 9.31: Sensor wiring

| Sensor | Connections | Notes |
|---|---|---|
| ZMPT101B | VCC to 5 V, GND, OUT to A0; sense leads across the SSR load side | Transformer-isolated; measures the motor side, not the mains side |
| ACS712-20A | VCC to 5 V, GND, OUT to A1; in series with the cut Live wire | Analogue output isolated from the current path |
| DHT11 | VCC to the Pi's 3.3 V, GND tied to both the Arduino and Pi grounds, DATA to D7 | 4.7–10 kΩ pull-up if the breakout lacks one; the only deliberate ground bridge in the rig |
| IR slotted disc | VCC to 5 V, GND, OUT to D3 (interrupt), counted on the falling edge | 3000 µs ISR debounce against SSR switching noise |
| Arduino to IDS laptop | One USB cable (power and 115,200 baud serial) | Opening the port resets the Arduino, so RPM is briefly `None` after every reconnect |

Table 3.5: Sensor findings

| Finding | Status | Effect |
|---|---|---|
| Voltage floats at 3–10 V (not 0) with the SSR open; no bleeder resistor fitted | Bleeder resistor planned | Voltage floor is 3.0 V; on/off is inferred from current and RPM, not voltage |
| DHT11 reads exactly half the true value for 3–5 ticks, inside its 0–50 °C gate | Fixed on the sensor side | Caught only by Stage 3's rate check |
| RPM scale uncertain: a second magnet was added but `SLOTS_PER_REV` stayed at 1; measured 16,000–16,800 against an expected value above 18,000 | Tachometer check planned (E8) | Absolute RPM must not be quoted as a physical measurement; thresholds bound what the collector reports |
| RPM latched at 19,000–20,600 for over 15 s with the motor off (current 0.06 A) after rapid switching | Debounce refinement planned | Stages 2 and 6 correctly flag the inconsistency. The debounce admits at most 333 pulses/s (about 20,000 RPM at one pulse per rev), which suggests noise pulses admitted at the maximum rate [inference] |

### 3.2.5 Network and configuration (block 9)

All machines share the college WiFi (GAT-Connect); peer-to-peer traffic works, but every address is assigned by DHCP and drifts. The IDS laptop reaches the Pi through its Ethernet adapter, so the sniffer must listen on `"Ethernet"`; listening on the wrong adapter captures nothing and raises no error. Hand-editing one shared file caused the same four mistakes repeatedly (stale `ids_host`; allowlist out of step; wrong adapter; stale COM port), so values are now split: `ids/config.yaml` (committed) holds thresholds and the register map, and `ids/config.local.yaml` (git-ignored, deep-merged over the shared file) holds per-machine values. `python -m ids.netfix` detects the laptop's address as the one the OS uses to reach the PLC, the adapter that holds it and the Arduino's COM port, and writes the file; `ids.doctor` checks it; and `ids.run` warns at start-up if the configuration is stale or the sniffer is on the wrong adapter.

Table 9.32: Per-machine values and how each is set

| Value | Set by | Why it drifts |
|---|---|---|
| `plc.ip` | `ids.netfix` (only if the PLC does not answer) | The Pi's DHCP lease |
| `network.ids_host` | `ids.netfix` (detected on the IDS laptop; typed on Kali) | Ethernet or WiFi switch; which laptop hosts the IDS |
| `network.allowlist` | `ids.netfix` (equal to `ids_host`) | Follows `ids_host` |
| `network.sniff_interface` | `ids.netfix` (the adapter holding `ids_host`) | Cable or WiFi switch |
| `serial.arduino.port` | `ids.netfix` (USB vendor ID or description) | Re-plug into another USB port |

### 3.2.6 Security gateway (block 12)

`ids/gateway.py` is a raw byte-level Modbus TCP proxy: it parses only the seven-byte MBAP header and the function code, forwards allowed requests verbatim and returns a well-formed Modbus exception (code 0x0A, distinct from any PLC error) for rejected ones. A JSON state file, re-read on every request, holds `security_enabled` and `lockdown`, so the dashboard switch needs no restart. With the switch OFF the gateway is a pure passthrough; with it ON three rules apply in order.

Table 3.6: Gateway rules (switch ON)

| Order | Rule | Rejects |
|---|---|---|
| 1 | A: source access control | Any request from a source not on the allowlist |
| 2 | L: physics lockdown | Any write from any source while lockdown is latched; reads still pass |
| 3 | C: replay rejection | An exact repeat of `(source, transaction ID, PDU)` within 60 s |

`ids/lockdown.py` latches lockdown when Stage 6 raises an FDIA-class alert (`power_inconsistent`, `fdia_*_mismatch`) with confidence of at least 0.3 and the gateway is ON. Sensor-glitch-class alerts (`state_mismatch_*`, transient alerts) deliberately do not, so a glitch cannot lock the plant. **Limits:** the gateway protects only clients that connect through it (the PLC's own port stays reachable); Rule A is IP-based, not authentication; and a legitimate motor start can raise an FDIA-class alert through the mirror-lag defect of Section 4.1.5.

### 3.2.7 IDS dashboard and operator HMI (blocks 13 and 10)

The IDS software itself (block 13) consists of the collectors, the seven-stage pipeline, the FDIA bridge and storage described in Section 3.1.2 and Figure 3.2; this section covers its user-facing parts.

The **IDS dashboard** (Flask, port 5051, loopback only) is read-only with respect to the plant. It fits one screen: a header with the gateway switch (showing the address it controls) and a lockdown banner; a status column with collector ages and pipeline statistics; four charts overlaying the direct sensor trace with the PLC-reported trace (a divergence of the two lines is an injection); the seven stages by name; and a scrolling incident table. Because a real attack may alert for only one to three 100 ms ticks while the page polls once a second, each stage card holds an alert on screen for 10 s. The **HMI** (port 5050) is the legitimate operator's panel: an animated flow diagram from HMI through PLC and SSR to motor, an on/off switch, trend graphs and passive status pills fed by a short-timeout call to the IDS dashboard. The IDS dashboard remains the single alarm source. The HMI must run with `threaded=True`, because its outbound status call otherwise blocks the page.

### 3.2.8 Attacker laptop (block 11)

The attacker is a Kali Linux virtual machine (VirtualBox) on a second laptop, on the same college WiFi but not on the allowlist, which is the external attacker of the threat model. It runs five attack scripts through one menu (`attack/menu.py`): an unauthorised coil write, a write flood capped at five toggles per second, a replay of a captured request, a false-data injection into a mirror register, and a slow "creep" of a mirror register towards a false value (Annexure B). Every script reads the same configuration file as the IDS, does nothing without `--yes`, and can be routed through the security gateway by setting `ATTACK_VIA_GATEWAY=1`; without it the attack goes directly to the PLC (the dashed arrow in Figure 3.1). Because the attacker's traffic crosses WiFi between two other hosts, the IDS laptop's passive sniffer does not reliably see it (Section 4.1.9); the physical-evidence and poller-based stages are unaffected.

## 3.3 Experimental setup

**Bench.** The Pi with its driver board, the motor with its sensors, the Arduino on the IDS laptop's USB port and the two laptops on the college network; all mains wiring is downstream of the RCCB and MCB, and the motor runs unloaded. **Each session** starts with the protection devices and wiring checked, the Pi powered, `ids.netfix` and `ids.doctor` run on each laptop, then `ids.run`, the HMI and the attack menu. The motor is never started without an explicit decision.

**Data collection.** Normal operation was recorded idle and in short running cycles (about 30 s each). Each deliberate attack is wrapped in a labelled run (attack type, parameters, start and end times); runs from the Kali laptop are labelled afterwards with `attack/label_remote_run.py` using synchronised clocks. Attack scripts default to a dry run and need `--yes`; the write flood is capped at five toggles per second. The repository's database holds **73 labelled attack runs** (10 from Kali) and about 2.2 million logged stage verdicts (of the order of 8 to 9 hours of pipeline time at 10 Hz), far short of the 6 to 12 hours of varied normal operation the design calls for.

**Metrics.** Precision, recall and F1 per class, macro-F1 (which weights each class equally, necessary because normal frames outnumber each attack class by an order of magnitude or more), false-positive behaviour on normal data and detection latency. The train/test split is chronological within each class, because adjacent 100 ms frames of one attack are highly correlated and a random split would inflate every score.

Table 9.6: Which test exercises which stage

| Stage | Exercised by | Expected outcome |
|---|---|---|
| 1 | Requests from a non-allowlisted source; function code 2; out-of-range addresses; read sweeps | Violation counters rise; Stage 1 alert |
| 2 | Values outside calibrated bounds (injected or real) | Threshold alert |
| 3 | Values that jump faster than inertia allows; the DHT11 misread | Rate alert |
| 4 | Frozen or mis-paced heartbeat; write, poll, connection and SYN floods | Availability alert |
| 5 | A captured request replayed; coil edges closer than 1.0 s | `replay_duplicate_pdu`; `machine_speed_toggle` |
| 6 | Commanded state contradicted by the plant; a wrong value (for example 250 V) written to a mirror register | State, transient, `power_inconsistent` or `fdia_*_mismatch` |
| 7 | The full attack library against the trained model | Correct class |
| Gateway | The same attacks with the switch OFF, then ON | Succeed, then `BLOCKED BY SECURITY GATEWAY` |

**Scope of the setup.** One actuator, one protocol and an unloaded motor: results concern the principle and the relative behaviour of the detectors. Experiments E4 (mirrored switch port) and E1 and E6 (more sessions) extend the network view and the dataset.
