# Chapter 2|SYSTEM REQUIREMENTS SPECIFICATION

## 2.1 Functional requirements

The system has a plant (PLC, relay, motor), a sensing subsystem, the IDS pipeline, an active-defense gateway, operator interfaces and an external attack toolkit. Table 2.1 states the requirements that Chapters 3 and 4 refer back to.

Table 2.1: Functional and non-functional requirements

| ID | Requirement |
|---|---|
| FR-1 | The PLC runs OpenPLC v3 on a Raspberry Pi 3B and serves Modbus TCP on port 502; it starts in RUN mode on boot |
| FR-2 | The SSR and motor are actuated only by a Modbus write to coil 0 (`%QX0.0`); no other path may exist. The PLC program does not arbitrate who may write it |
| FR-3 | The PLC exposes a free-running heartbeat (holding register 0) and five holding registers (1–5) that can carry mirrored sensor values, so false data injection is possible and detectable |
| FR-4 | Motor-side voltage, current, temperature and speed are measured independently of the Modbus network and reach the IDS only over a private USB-serial link; the voltage sensor sits on the SSR load side |
| FR-5 | Each sensor value is validated at source; a bad reading is reported as missing, never as a plausible wrong number. Missing means `None`, never zero |
| FR-6 | The IDS assembles a time-aligned feature frame at 10 Hz from an active poller, a passive sniffer and the sensor collector |
| FR-7 | Seven stages: (1) network policy by source, function code and address; (2) static thresholds; (3) rate of change; (4) availability (heartbeat, floods); (5) sequence and replay; (6) physics validation; (7) ML classification |
| FR-8 | Every frame and stage verdict is logged in a form that survives a hard process kill and is joinable to attack-run labels |
| FR-9 | A byte-level Modbus gateway with a live ON/OFF switch: OFF is a pure passthrough; ON rejects non-allowlisted sources (Rule A), exact request repeats (Rule C) and, after an FDIA-class physics alert, all writes (Rule L) |
| FR-10 | An IDS dashboard (one screen, no page scroll, single alarm source) and a separate operator HMI |
| FR-11 | Attack scripts read the same configuration as the IDS, run dry by default, and record labelled runs |
| NFR-1 | Independence: no path lets a Modbus-side attacker alter what the IDS reads from the sensors |
| NFR-2 | Safety: RCCB and MCB ahead of the relay; the motor is never started without an explicit decision |
| NFR-3 | Testability: each detector is a pure function of one frame, so stages can be run singly (ablation) |
| NFR-4 | Reproducibility: per-machine values (IPs, adapter, COM port) are written by a tool, not hand-edited |

## 2.2 Hardware requirements

Table 2.2: Hardware

| Item | Role | Key parameters |
|---|---|---|
| Raspberry Pi 3 Model B v1.2 | SCADA target running OpenPLC v3 | Quad-core 1.2 GHz ARM, 1 GB, 40-pin GPIO (3.3 V) |
| Fotek SSR-40DA solid-state relay | Switches the motor supply | 3–32 V DC control, about 40 A AC load, on/off only |
| D4184 MOSFET module | Drives the SSR input from a GPIO pin | Low-side N-channel switch, 3.3 V logic |
| RCCB and MCB | Earth-leakage and overcurrent protection at mains input | Ratings [to be filled] |
| 1 HP universal motor | The controlled process, permanently unloaded | Full-load 6–8 A, rated about 18,000 RPM |
| Arduino Uno | Sensor hub, USB-serial to the IDS laptop | 10-bit ADC, interrupts on D2/D3 |
| ZMPT101B | Motor-side AC voltage | Transformer-isolated, calibration factor about 657 |
| ACS712-20A | Motor current, in series with the switched Live | Hall effect, 100 mV/A |
| DHT11 | Motor-bay temperature | ±2 °C, 1 °C resolution, at most 0.5 Hz, 0–50 °C |
| IR slotted-disc sensor | Shaft speed | Digital pulse train, interrupt on D3 |
| IDS laptop (Windows) | IDS, dashboard, gateway, bridge, HMI | Ethernet used for sniffing; USB for the Arduino |
| Attack laptop (Kali, VirtualBox VM) | Attack scripts | NAT or bridged networking |

Not fitted: an RC snubber, a varistor and an earth-fault-detection loop appeared on the original design sketch but were never built (Section 3.2.3). The PZEM-004T (abandoned), an ADS1115 (spare) and the CDAC PUSPAC V2 kit (faulty cards, RMA pending) are not part of the working system.

## 2.3 Software requirements

Table 2.3: Software and tools

| Component | Use |
|---|---|
| OpenPLC v3 runtime | Modbus TCP server; runs an IEC 61131-3 Structured Text program on a 20 ms cyclic task [@alves] |
| Python 3.11+ | All IDS, gateway, HMI and attack code |
| pymodbus (3.6 to 3.x) | Poller, bridge, HMI client and attack scripts |
| scapy with Npcap | Passive Modbus/TCP capture on Windows |
| pyserial | Arduino sensor-hub collector |
| pandas, numpy, pyarrow | Feature preparation; Parquet frame storage |
| scikit-learn | Stage 7 tree-ensemble classifier [@sklearn] |
| Flask | IDS dashboard (port 5051) and HMI (port 5050) |
| SQLite | Incidents, stage verdicts, attack-run labels |
| Arduino C++ sketch | Sensor firmware; Kali Linux for the attack laptop; Git/GitHub for version control |

## 2.4 Specifications

Modbus TCP is the only fully implemented protocol. Table 2.4 lists the timing figures and Table 2.5 the plant's measured envelope, on which the calibrated thresholds are based (the complete threshold list is in Annexure A).

Table 2.4: Key rates and latencies

| Quantity | Value |
|---|---|
| PLC scan task | 20 ms (50 Hz); heartbeat +1 per scan, wraps at 30,000 (about 10 min) |
| Feature-frame rate | 10 Hz (100 ms) |
| Arduino serial line rate | About 5 lines/s at 115,200 baud |
| Voltage RMS window | 1,000 samples, about 200 ms (10 mains cycles) |
| RPM measurement | Pulse count over 1 s windows, median of the last three |
| FDIA bridge | About 2 batched register writes per second |
| Replay memory window | 60 s |
| Observed FDIA detection latency | 0.12–0.40 s (median 0.20 s) from the start of an injection |

Table 2.5: Measured operating envelope (recorded data)

| Quantity | Idle (SSR open) | Running (no load) |
|---|---|---|
| Motor-side voltage | 3–8 V (floating node) | 227–241 V |
| Current | 0.06 A | 0.77 A steady; about 2 A inrush at 10 Hz sampling |
| Speed (as reported) | 0 | 16,000–16,800 RPM |
| Temperature | 26.9–36.8 °C | Plateau about 33.5–35 °C |
| Spin-up | Current above 0.3 A in 0.1 s | RPM above 1,000 in 1.3–2.3 s; 90 % of final speed in 3.0–3.7 s |
| Coast-down | Current below 0.3 A in under 1 s | RPM below 1,000 in about 8 s from full speed |

Detection thresholds are built around these no-load values, not nameplate full-load ratings, because no mechanical load can be applied in the rig. The performance targets the system is evaluated against are those of Table 9.50 (Chapter 1).
