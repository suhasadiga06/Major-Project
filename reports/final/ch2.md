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
| RCCB and MCB | Earth-leakage and overcurrent protection at mains input | 230 V single phase; trip ratings as marked on the installed devices |
| 1 HP universal motor | The controlled process, permanently unloaded | Full-load 6–8 A, rated about 18,000 RPM |
| Arduino Uno | Sensor hub, USB-serial to the IDS laptop | 10-bit ADC, interrupts on D2/D3 |
| ZMPT101B | Motor-side AC voltage | Transformer-isolated, calibration factor about 657 |
| ACS712-20A | Motor current, in series with the switched Live | Hall effect, 100 mV/A |
| DHT11 | Motor-bay temperature | ±2 °C, 1 °C resolution, at most 0.5 Hz, 0–50 °C |
| IR slotted-disc sensor | Shaft speed | Digital pulse train, interrupt on D3 |
| IDS laptop (Windows) | IDS, dashboard, gateway, bridge, HMI | Ethernet used for sniffing; USB for the Arduino |
| Attack laptop (Kali, VirtualBox VM) | Attack scripts | NAT or bridged networking |

Not fitted: an RC snubber, a varistor and an earth-fault-detection loop (Section 3.2.3). The PZEM-004T, an ADS1115 (spare) and the CDAC PUSPAC V2 kit (abandoned) are not part of the working system.

## 2.3 Software requirements

Table 2.3: Software and tools

| Component | Use |
|---|---|
| OpenPLC v3 runtime | Modbus TCP server; runs an IEC 61131-3 Structured Text program on a 20 ms cyclic task [@alves] |
| Python 3.11+ | All IDS, gateway, HMI and attack code |
| pymodbus (3.6 to 3.x) | Poller, bridge, HMI client and attack scripts |
| scapy with Npcap | Passive Modbus/TCP capture on Windows |
| pyserial, pandas, numpy, pyarrow | Arduino collector; feature preparation; Parquet frame storage |
| scikit-learn | Stage 7 tree-ensemble classifier [@sklearn] |
| Flask, SQLite | IDS dashboard (port 5051) and HMI (port 5050); incidents, verdicts and attack-run labels |
| Arduino C++ sketch | Sensor firmware; Kali Linux for the attack laptop; Git/GitHub for version control |

## 2.4 Specifications

Modbus TCP is the only fully implemented protocol. The PLC scan task runs every 20 ms (50 Hz) and the heartbeat register counts one per scan, wrapping at 30,000 (about 10 min); the IDS assembles one feature frame every 100 ms (10 Hz); the Arduino prints about five lines a second at 115,200 baud; and the FDIA bridge writes its five registers in about two batched requests a second. The plant's measured no-load envelope (no mechanical load can be applied), on which the thresholds are based, is in Table 4.3; the threshold list is in Annexure A.
