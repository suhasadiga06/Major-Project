<!--
REPORT CONTENT - PART 1 of 7: Front matter (Abstract, SDG, Lists, Abbreviations) + Chapter 1 (Introduction)
Title:  Physics-Informed Multi-Stage Intrusion Detection System for SCADA/Modbus Networks
Course: EEEP23605   Guide: Dr. Ruma Sinha   Team: Suhas Adiga, Shreya M R, Yashas Gowda P R
Status: DRAFT for review. Figure/table numbers are chapter-local and will be renumbered globally at assembly.
Corrections vs. the earlier build_report.py text: motor is a 1 HP UNIVERSAL motor (not induction); Stage 7 is LIVE
(shadow mode ended 2026-09-18); the active-defense gateway (Rules A/L/C) is included; PZEM abandoned -> Arduino hub.
-->

# FRONT MATTER

---

## ABSTRACT

Industrial control system (ICS) protocols such as Modbus TCP were designed for closed, trusted networks and provide no authentication, no encryption and no verification of where a command came from. Any host that can reach port 502 of a programmable logic controller (PLC) can read or overwrite the coils and registers that drive physical equipment. On the wire, a malicious coil write is byte-for-byte identical to a legitimate operator command, so conventional signature-based network monitoring cannot tell them apart.

This project designs, builds and evaluates a physics-informed, multi-stage intrusion detection system (IDS) — with an optional active-defense layer — around a real, physically actuated Modbus TCP testbed. The target is a Raspberry Pi 3 Model B running the OpenPLC v3 runtime. It switches a Fotek SSR-40DA solid-state relay, through a D4184 MOSFET driver, that powers a 1 HP universal motor running unloaded. The physical process is instrumented independently of the network under attack: an Arduino Uno sensor hub measures motor-side voltage (ZMPT101B), current (ACS712-20A), temperature (DHT11) and shaft speed (slotted-disc infrared sensor) and reaches the IDS laptop over a private USB-serial link. This gives the IDS a view of the process that a network-side attacker cannot forge.

The IDS runs seven detection stages on a 10 Hz time-aligned feature frame: (1) network-policy enforcement by source-IP allowlist, function code and address range; (2) static threshold checks; (3) rate-of-change plausibility checks; (4) availability monitoring by heartbeat, connection and flood detection; (5) sequence and replay detection; (6) physics validation, which compares commanded state and PLC-reported values against the independent sensors; and (7) a tree-ensemble classifier (Extremely Randomized Trees, a Random Forest variant) trained on the raw features together with the verdicts of Stages 1–6. A dedicated false-data-injection (FDIA) bridge mirrors the real sensor readings onto PLC holding registers so that tampering with PLC-reported values can be detected against the serial ground truth. Finally, a byte-level Modbus proxy (the Security Gateway) turns detection into enforcement, blocking non-allowlisted sources and replayed requests and locking out all writes when an FDIA-class alarm is raised.

The system was calibrated from real recorded normal-operation data and verified in three tiers of increasing rigour: synthetic frames, replay of recorded sessions, and live operation against the running plant. In live tests an injected 250 V false voltage register was flagged by Stage 6 within roughly 60 ms, and the deterministic stages produced no false alarms across the recorded normal-operation sessions. On a per-class chronological held-out split, the Stage 7 classifier reaches 0.94 accuracy and 0.87 macro-F1, and is live in the pipeline. The report also documents the limits of the work: a single-laptop, single-actuator testbed, two attack classes that cannot be learned without a second network host, and a passive sniffer whose visibility depends on the network topology. The results show that combining network policy, statistical checks, sequence analysis and independent physical-process validation gives SCADA intrusion detection a capability that protocol-level monitoring alone cannot.

**Keywords:** SCADA, Industrial Control Systems, Modbus TCP, OpenPLC, Intrusion Detection, Physics-Based Detection, False Data Injection, Replay Attack, Random Forest, Raspberry Pi, Cyber-Physical Systems.

---

## SDG MAPPING

This project maps most directly to **UN Sustainable Development Goal 9 (Industry, Innovation and Infrastructure)**, in particular the target of building resilient infrastructure. Its subject is the cyber-resilience of industrial control systems, which is a precondition for the reliable operation of the electrical, manufacturing and utility infrastructure that SDG 9 addresses. It supports **SDG 7 (Affordable and Clean Energy)** indirectly, because Modbus-based SCADA equipment of the kind studied here is widely used in power distribution and generation auxiliaries, and detecting false data injection and unauthorised actuation reduces the risk of outages. It also supports **SDG 11 (Sustainable Cities and Communities)**, because the same class of controller runs water pumping, building automation and other municipal services whose failure directly affects urban populations. Finally, the testbed is built entirely from low-cost, commodity components (a Raspberry Pi, an Arduino and open-source software) and is fully documented. It can therefore also serve as an inexpensive teaching platform for ICS security in institutions that cannot afford commercial testbeds, which contributes to SDG 4 (Quality Education).

---

## LIST OF FIGURES (Chapter 1, provisional; global list compiled at assembly)

| Figure | Description |
|---|---|
| Figure 1.1 | Position of the testbed in the Purdue-style ICS reference hierarchy |
| Figure 1.2 | Taxonomy of intrusion-detection approaches for ICS and where this project's stages sit |
| Figure 1.3 | The build–calibrate–verify cycle applied to every detection stage |

## LIST OF TABLES (Chapter 1, provisional)

| Table | Title |
|---|---|
| Table 1.1 | Selected real-world ICS incidents and what each implies for detection |
| Table 1.2 | Comparison of intrusion-detection approaches against the threats studied here |
| Table 1.3 | Threat model: attacker capabilities, assets and out-of-scope threats |
| Table 1.4 | Traceability from objectives to report chapters |
| Table 1.5 | Scope decisions taken during the project and their rationale |

## LIST OF ABBREVIATIONS

| Abbreviation | Expansion |
|---|---|
| ACS712 | Allegro Hall-effect current sensor IC (20 A variant used) |
| ADC | Analogue-to-Digital Converter |
| APDU / PDU | (Application) Protocol Data Unit |
| BCM | Broadcom pin numbering scheme (Raspberry Pi GPIO) |
| CPS | Cyber-Physical System |
| CSV | Comma-Separated Values |
| DHCP | Dynamic Host Configuration Protocol |
| DHT11 | Digital temperature and humidity sensor module |
| DoS | Denial of Service |
| EMI | Electromagnetic Interference |
| FC | Modbus Function Code |
| FDIA | False Data Injection Attack |
| GPIO | General-Purpose Input/Output |
| HMI | Human–Machine Interface |
| ICS | Industrial Control System |
| IDS | Intrusion Detection System |
| IEC 104 | IEC 60870-5-104 telecontrol protocol |
| IR | Infrared |
| ISR | Interrupt Service Routine |
| MBAP | Modbus Application Protocol header (transaction ID, protocol ID, length, unit ID) |
| MCB | Miniature Circuit Breaker |
| ML | Machine Learning |
| MOSFET | Metal-Oxide-Semiconductor Field-Effect Transistor |
| MOV | Metal-Oxide Varistor |
| NAT | Network Address Translation |
| OT | Operational Technology |
| PLC | Programmable Logic Controller |
| PWM | Pulse-Width Modulation |
| RCCB | Residual Current Circuit Breaker |
| RF | Random Forest (Stage 7 uses the Extremely Randomized Trees variant) |
| RMS | Root Mean Square |
| RPM | Revolutions Per Minute |
| SCADA | Supervisory Control and Data Acquisition |
| SDG | Sustainable Development Goal |
| SIS | Safety Instrumented System |
| SSR | Solid-State Relay |
| ST | Structured Text (IEC 61131-3 language) |
| SYN | TCP synchronise flag (connection-initiation segment) |
| TCP | Transmission Control Protocol |
| USN | University Seat Number |
| ZMPT101B | Voltage-transformer-based AC voltage sensor module |

---
---

# CHAPTER 1
# INTRODUCTION

## 1.1 Overview

### 1.1.1 The problem in one paragraph

Supervisory control and data acquisition (SCADA) systems and the programmable logic controllers (PLCs) beneath them run the physical world: they open breakers on the power grid, start pumps in water networks, regulate furnaces and drive conveyor lines. The protocols they speak were mostly designed in the 1970s and 1980s for isolated serial links, where the only realistic threat was electrical noise. Security was a matter of physical access, not of cryptography. As these networks have been connected to corporate IP networks, and in some cases to the internet, that assumption has failed. What remains is an industry running safety-critical equipment over protocols in which every message is accepted from every sender.

### 1.1.2 What this project builds

This project builds a small but physically real control loop and a layered intrusion detection system around it. The control loop is a Raspberry Pi 3 Model B running the OpenPLC v3 runtime, exposing Modbus TCP on port 502. A single coil (coil 0, address `%QX0.0`) drives a GPIO output that switches a Fotek SSR-40DA solid-state relay through a D4184 MOSFET driver module. The relay powers a 1 HP universal motor that runs unloaded on the bench. The whole chain, from Modbus write to spinning shaft, is real hardware; nothing is simulated.

Around this loop are three further elements. First, an **independent sensing path**: an Arduino Uno sensor hub that measures motor-side voltage, current, temperature and shaft speed and sends them to the IDS laptop over USB-serial, entirely outside the Modbus network under attack. Second, a **seven-stage detection pipeline** that fuses passive observation of Modbus traffic, active polling of the PLC and the independent sensor stream into one 10 Hz feature frame, and evaluates it with network-policy, threshold, rate, availability, sequence, physics and machine-learning detectors. Third, an **active-defense layer**, the Security Gateway, which sits in front of the PLC as a Modbus proxy and turns detections into blocked requests. A separate attack laptop running Kali Linux supplies a library of attack scripts so that each detector can be tested against realistic hostile behaviour.

### 1.1.3 Why physics matters

The central idea, developed in Section 1.4 and in the design rationale, is that an attacker who controls every channel a monitor can see can always present an internally consistent false picture. A monitor that watches only Modbus traffic, however sophisticated, is watching a channel the attacker can write to. The defensive answer is at least one measurement channel that the attacker cannot reach. In this testbed that channel is the Arduino sensor hub on the IDS laptop's private serial port. Because the motor's real voltage, current, speed and temperature are measured on that channel, a command that says "motor on" while the shaft is stationary, or a PLC register that reports 250 V while the sensors read 226 V, is inconsistent with physics and can be caught regardless of how well it is disguised on the network.

### 1.1.4 Contributions

The project does not claim a new detection algorithm. Its contributions are:

1. **A reproducible, low-cost, fully documented ICS security testbed**: Raspberry Pi, OpenPLC, one relay, one motor and one sensor hub, with labelled attack captures.
2. **A controlled comparison of seven detection stages** against the same attack suite on identical hardware and ground truth. Most published work evaluates a single method.
3. **A demonstration of the stealth gap**: which attacks pass the network-level stages and are caught only when physical evidence is consulted.
4. **An independent-channel result for false data injection**, implemented by mirroring real sensor values onto PLC registers so that the detection is real even though the sensor set is shared.
5. **An active-defense layer** that converts detection into enforcement (source allowlisting, replay rejection, FDIA lockdown), with a switch that lets the "before" and "after" behaviour be demonstrated live.
6. **A documented engineering record** of the pitfalls met on the way, including labelling bugs in dataset construction, data-fabrication errors in feature preparation, timing errors in edge detection, and network-topology limits on passive sniffing. These are recorded as findings because they are directly reusable by anyone building a similar system.

## 1.2 Global Scenario

### 1.2.1 IT/OT convergence and the widening attack surface

Historically, operational technology (OT) networks were "air-gapped": physically separate from the corporate IT network and the internet. Three decades of pressure for remote monitoring, predictive maintenance, enterprise data integration and, more recently, cloud analytics have removed most of that separation. Vendor remote-support links, engineering workstations with dual network interfaces, USB media and shared jump hosts are all bridges by which an attacker who has compromised the IT side can reach the OT side. The reference model commonly used to reason about this, the Purdue hierarchy, places field devices (sensors, actuators) at Level 0, PLCs at Level 1, SCADA/HMI supervision at Level 2, and site operations and the enterprise network above; every arrow between levels is a potential path (Figure 1.1). This testbed compresses Levels 0–2 onto a bench: the motor and sensors are Level 0, the OpenPLC Raspberry Pi is Level 1, and the HMI and IDS laptops are Level 2.

> **[Figure 1.1 — to be drawn]** Purdue-style hierarchy (Level 0 field, Level 1 PLC, Level 2 SCADA/HMI, Level 3 operations, IT/enterprise), with the testbed's motor+sensors, Raspberry Pi/OpenPLC, and IDS/HMI laptops annotated at their levels, and the Kali attack host shown as an intruder on the Level 1–2 network segment.

### 1.2.2 The security position of Modbus

Modbus was published by Modicon (now Schneider Electric) in 1979 for serial communication between a master and PLCs. Modbus TCP encapsulates the same request/response model in TCP/IP, listening conventionally on port 502, with a seven-byte MBAP header (transaction identifier, protocol identifier, length and unit identifier) followed by a function code and data [1]. Its structure explains most of its security weaknesses:

- **No authentication.** The protocol has no notion of a user, a session key or a credential. The unit identifier addresses a device, not a principal.
- **No encryption or integrity protection.** Requests and responses cross the network in clear, and a modified or replayed frame is indistinguishable from an original at the protocol level.
- **Full read/write semantics for any client.** A client that can open a TCP connection may issue read function codes (FC1 read coils, FC3 read holding registers) and write function codes (FC5 write single coil, FC6 write single register, FC15 and FC16 for multiple coils and registers) subject only to what the PLC chooses to expose.
- **Predictable, low-entropy transaction identifiers.** The MBAP transaction identifier is a client-chosen 16-bit counter that many clients simply increment from one, which makes replay and injection easy.
- **No command provenance.** Nothing in a write request says which human, program or process decided to send it.

Internet-wide scanning services have repeatedly found large numbers of Modbus devices reachable from the public internet, which shows that the "closed network" assumption is often not satisfied in practice. The mitigations recommended in standards such as IEC 62443 and NIST SP 800-82 (network segmentation, allowlisting, passive monitoring, safety systems that do not depend on the control network) [12] reduce the exposure but do not remove the need to detect an attack that is already inside the network.

### 1.2.3 Incidents that shaped the field

Real incidents show why network-only detection is insufficient and why the approach taken in this project is not merely academic (Table 1.1).

**Table 1.1 — Selected real-world ICS incidents and what each implies for detection**

| Incident | What happened | Implication for detection |
|---|---|---|
| **Stuxnet** (discovered 2010) | Malware modified the logic of Siemens PLCs controlling uranium-enrichment centrifuges, altering rotor speeds while replaying previously recorded "normal" sensor values to the operators and monitoring systems [8, 14]. | Replay attacks defeat monitoring that trusts one channel. An independent measurement, or a check that the reported values actually behave like a physical process, is needed. |
| **Ukraine power grid** (Dec 2015) | Attackers with remote access to the utility's SCADA environment opened breakers, disconnecting thirty substations (seven 110 kV and twenty-three 35 kV) for about three hours (the number of customers affected is widely reported as about 225,000), and disabled recovery equipment [15]. | Authenticated-looking operator commands can be malicious. Command provenance and source policy matter, and unexpected actuation should be flagged. |
| **Industroyer / CrashOverride** (Dec 2016) | Malware with native implementations of grid protocols, including IEC 60870-5-101 and IEC 60870-5-104, issued breaker commands directly to substation equipment [16]. | Protocol-native attacks need protocol-aware detection. This motivates the IEC 104 extension in Chapter 5. |
| **TRITON / TRISIS** (2017) | Malware targeted a Schneider Triconex safety instrumented system at a petrochemical plant; a fault in the attack caused a plant shutdown [13]. | The monitor and the safety layer are themselves targets. The IDS in this report is explicitly not evaluated against an adversary who attacks the IDS host. |
| **Oldsmar water plant** (2021) | An unidentified actor obtained access to the plant's SCADA system (desktop-sharing software was a possible route) and raised the sodium hydroxide dosing setpoint; plant personnel noticed and corrected it before the system's own alarm fired [25]. | Detection currently often depends on a human noticing. Automated detection of implausible setpoints and unexpected actuation has clear value. |
| **Colonial Pipeline** (2021) | A ransomware intrusion on the corporate IT side led the operator to halt pipeline operations as a precaution [17]. | IT/OT interdependence: an IT compromise can force physical shutdown even without a protocol-level attack on the PLCs. |

The incidents share a theme. The most damaging attacks were *not* the noisiest. Stuxnet hid behind replayed data, the 2015 Ukrainian attackers used legitimate remote-access channels, and Oldsmar's changes were syntactically ordinary. These are the "stealthy" attack classes that a volumetric or signature-based network monitor is worst at detecting, and they set the requirement for the physics-based and provenance-based stages developed in this project.

### 1.2.4 Regional context

In India, critical information infrastructure in power, transport, telecom and other sectors is designated a protected system under the Information Technology Act, and the National Critical Information Infrastructure Protection Centre (NCIIPC) and CERT-In issue guidance and advisories for it. The expansion of smart metering, renewable integration and substation automation increases the number of Modbus and IEC 104 endpoints reachable from wider networks. A low-cost detection approach that can be built and evaluated in a university laboratory is therefore directly relevant to the regional skills and tooling gap.

## 1.3 Societal Relevance

Industrial control systems govern the electricity, water and manufacturing services on which modern life depends. An undetected attack on such a system does not merely corrupt data; it can produce a real, physical and potentially unsafe outcome: a de-energised feeder, an overpressurised line, a motor driven beyond its limits. Three properties make the problem socially significant.

**Consequences are physical and can be irreversible.** Unlike a data breach, the harm from a successful ICS attack can be injury, environmental damage or loss of essential service. The cost of a missed detection is therefore asymmetric compared with the cost of a false alarm, which is why this project reports false-positive behaviour and detection coverage separately rather than blending them into one score.

**Defenders are under-resourced.** Commercial ICS security monitoring products exist, but their cost and integration effort place them out of reach for small utilities, educational institutions and small manufacturers. An open, documented, low-cost reference implementation lowers the barrier both to deployment and to teaching.

**Trust in automation depends on it.** Renewable-energy integration, smart grids and distributed automation rely on increasing numbers of networked controllers. Public confidence in these systems depends on their being demonstrably resistant to manipulation.

### 1.3.1 Sustainable Development Goals

**Table 1.1a — SDG mapping**

| SDG | Relevance to this project |
|---|---|
| **SDG 9 — Industry, Innovation and Infrastructure** (primary) | Improves the cyber-resilience of industrial and infrastructure control systems; demonstrates a physics-informed detection method on a real actuated process. |
| **SDG 7 — Affordable and Clean Energy** | Modbus-controlled equipment is widespread in power distribution and generation auxiliaries; detecting false data injection and unauthorised actuation reduces outage risk. |
| **SDG 11 — Sustainable Cities and Communities** | Water pumping, building automation and other municipal services run on the same class of controller. |
| **SDG 4 — Quality Education** | The low-cost, fully documented testbed and attack library are reusable teaching material for ICS security. |

## 1.4 Literature Review

The literature relevant to this project falls into six threads: protocol security, intrusion-detection taxonomy, process-aware detection, false data injection, machine-learning and datasets, and testbeds. Each is summarised below, followed by the gap the project addresses.

### 1.4.1 ICS and protocol security

Surveys of industrial network security consistently identify the absence of authentication and integrity protection in fieldbus and SCADA protocols as a foundational weakness [18]. The NIST guide to operational technology security, NIST SP 800-82 (Revision 3, 2023), and the IEC 62443 series prescribe defence in depth for ICS: segmentation into zones and conduits, allowlisted communications, passive monitoring, and safety functions that are independent of the control network [12]. These are preventive measures. They reduce, but do not eliminate, the probability that an attacker reaches a controller, and they presuppose a means of noticing when prevention has failed.

### 1.4.2 Taxonomy of intrusion-detection approaches

Intrusion-detection methods for cyber-physical systems are conventionally divided by *what they observe* and *how they decide*, as surveyed by Mitchell and Chen [19].

- **Signature/specification-based** methods match traffic against known-bad patterns or, in the specification-based variant, against a formal description of allowed behaviour (which clients may issue which function codes to which addresses).
- **Statistical/anomaly-based** methods build a model of normal traffic or signal statistics and flag deviations.
- **Process-aware (physics-based)** methods model the physical process under control and flag commands or measurements that are inconsistent with it.
- **Learning-based** methods train a classifier on labelled normal and attack data.

Because Modbus/TCP traffic is generated by a fixed polling master, it is unusually regular. Goldenberg and Wool showed that a deterministic finite automaton over the request sequence models it accurately enough to serve as an intrusion detector [5]. This is the basis for the sequence-analysis stage of this project. Specification-based allowlisting of function codes, addresses and sources is likewise natural for a protocol with such a small, well-defined vocabulary.

**Table 1.2 — Comparison of intrusion-detection approaches against the threats studied here**

| Approach | Strength | Weakness against this threat set |
|---|---|---|
| Source/function/address allowlist (specification) | Cheap, deterministic, no training; catches unauthorised hosts, scans and malformed requests. | Blind to a *valid-looking* command from an allowed host; blind to false data in a permitted write. |
| Static thresholds | Simple; catches crude spoofing. | An attacker who stays inside thresholds is invisible; thresholds are only as good as their calibration. |
| Rate-of-change checks | Catches values that "teleport" between physically impossible states. | Slow drift ("creep") passes if it respects the rate limit. |
| Heartbeat / flood detection | Catches denial of service and runtime hangs. | Says nothing about integrity attacks. |
| Sequence / replay analysis | Exploits protocol regularity to catch replayed and out-of-order requests. | Depends on network visibility; a replay from a new connection can evade a per-connection key. |
| **Physics validation** | Checks the *consequence* of commands and the *consistency* of reported values against an independent measurement; catches replay, FDIA and physical desynchronisation. | Needs independent sensors and a model of the process; sensitive to sensor quality and to calibration. |
| ML classifier | Can combine many weak signals; can generalise to variants not hand-coded. | Needs labelled data; can only be as good as the data; can be misled by labelling errors and small datasets. |

> **[Figure 1.2 — to be drawn]** Layered diagram: the seven pipeline stages arranged by what they observe (packet metadata, sensor values, command-vs-physical state, all-of-the-above) and what they decide with (rules, statistics, model, learned classifier).

### 1.4.3 Process-aware detection

The argument that network monitoring alone is insufficient, and that attacks must be detected by their physical consequences, was made forcefully by Cárdenas et al. [2], who framed the detection of control-system attacks as a problem of comparing observed process behaviour against a model of expected behaviour. Hadžiosmanović et al. developed semantic monitoring of PLC process variables, using the values the PLC exposes to build a model of normal behaviour [3]. Urbina et al. gave the field its precise vocabulary: an attack is *stealthy* if it keeps the detector's residual below threshold given the sensors available, and the impact of stealthy attacks can be bounded by choosing detectors and adding measurements accordingly [4]. Aoudi, Iturbe and Almgren extended the idea to spectral, departure-based detection of stealthy manipulations from sensor time series [23].

The practical implication, and the theoretical core of this project, is the observation formalised in the design rationale: *if every piece of information a monitor receives passes through a channel the attacker controls, the attacker can synthesise an internally consistent false picture.* Adding an independent measurement adds a constraint the attacker must also satisfy, which strictly shrinks the space of undetectable attacks. A single-actuator testbed can be instrumented completely, which is exactly what makes it a suitable place to demonstrate and quantify the principle, although it cannot by itself demonstrate plant-scale performance.

### 1.4.4 False data injection

False data injection was first analysed in the power-systems literature, where Liu, Ning and Reiter showed that an attacker who knows the measurement model can craft modifications to sensor readings that pass bad-data detection in state estimation [10]. The concept generalises across control systems: an attacker who can write the values the PLC reports can mislead the operator and any monitor that trusts those values. Two classes of countermeasure follow: cross-checking reported values against redundant or physically related measurements (for example, that electrical power equals voltage times current), and cross-checking against an independent copy of the measurement. Both are used in this project's Stage 6.

### 1.4.5 Machine learning and datasets

Supervised learning on ICS traffic has been widely explored. The Mississippi State gas-pipeline and related Modbus datasets [6] and the datasets from the Singapore University of Technology and Design water-treatment testbeds (SWaT [7], WADI [24]) are the most-used public resources. A survey of ICS testbeds and datasets by Conti, Donadel and Turrin [11] concludes that the shortage of labelled, well-documented open datasets remains a principal obstacle, and that the small size, class imbalance and same-testbed origin of many datasets limit how much can be inferred from reported accuracy. Random forests [20] are a common baseline in this literature because they handle heterogeneous features, give feature-importance rankings and are robust to modest amounts of noise; the scikit-learn implementation [21] is used here. The lesson recurring through the literature, and in this project's own experience (Chapter 4), is that the labelling procedure and the train/test split influence the reported result at least as much as the choice of model.

### 1.4.6 Testbeds

Purpose-built testbeds are the standard vehicle for ICS security research. SWaT and WADI [7, 24, 9] use real actuators and sensors at laboratory scale; MiniCPS-style toolkits emulate the network side. OpenPLC [22] is an open-source, IEC 61131-3-compliant controller widely used in research because it is a real, standards-compliant PLC runtime, including a Modbus TCP server, that runs on inexpensive hardware such as a Raspberry Pi. The present testbed combines an OpenPLC target with real actuation and an independent sensor hub, in the same spirit but at a much smaller and cheaper scale.

### 1.4.7 Identified gap

The literature establishes that physics-based detection is effective, that network-level detection is necessary but not sufficient, and that data availability limits learning-based approaches. What is less commonly available, and what this project provides, is a **small, cheap, fully reproducible testbed on which a range of detectors, from allowlist to physics to learned model, are compared against the same labelled attacks with the same ground truth**, together with an **enforcement layer** that acts on the detections, and an honest **engineering record of what went wrong** while building it.

## 1.5 Problem Statement

For a small but physically real Modbus TCP control loop, a PLC actuating a motor through a solid-state relay, **can a layered detection system distinguish legitimate control behaviour from representative classes of ICS attack, using only (i) what a passive or active observer on the same network can see and (ii) an independent, attacker-inaccessible measurement of the physical process; and can that detection be used to block the attacks rather than only report them?**

The problem decomposes into five research questions that shape the evaluation:

1. Which attack classes are detected by network-level stages alone, and which are detected only when physical evidence is available (the stealth gap)?
2. How much of the false-data-injection problem is recovered by adding an independent sensor channel?
3. How much does a learned classifier add over the deterministic stages, and what limits it?
4. What are the practical failure modes (of sensors, of labelling, of network visibility, of timing) that arise when such a system is built on real hardware?
5. Can detection be turned into enforcement without endangering legitimate operation?

### 1.5.1 Threat model

Table 1.3 states the assumptions under which the system is designed and evaluated.

**Table 1.3 — Threat model**

| Aspect | Definition |
|---|---|
| **Assets protected** | (a) Correct actuation of the SSR/motor, meaning it changes state only on authorised command; (b) integrity of PLC-reported measurements; (c) availability of the PLC's Modbus service. |
| **Attacker A1 — external host** | A machine on the same LAN, not on the source allowlist (the Kali laptop). Can send arbitrary Modbus requests, scan, flood, replay captured traffic and write PLC registers. |
| **Attacker A2 — insider / allowlisted host** | A machine or process that is on the allowlist and issues a syntactically valid write. Indistinguishable on the wire; detectable only through physics, provenance or rate. Stated as a limit (Chapters 4 and 5). |
| **Attacker A3 — register writer** | An attacker (A1 or A2) that corrupts the PLC's reported measurement registers to mislead the operator and network-side monitors (false data injection). |
| **Attacker cannot** | Access the IDS laptop's USB-serial link to the Arduino sensor hub; physically tamper with sensors, wiring or the relay; compromise the IDS host or the OpenPLC runtime itself. |
| **Out of scope** | Attacks on the IDS host (cf. TRITON); exploitation of vulnerabilities in the OpenPLC runtime or operating system; physical sabotage; encrypted or authenticated transport (the testbed models the unauthenticated case deliberately). |
| **Attack classes implemented** | Unauthorised coil write; reconnaissance / register scanning; denial of service (read flood, connection flood, write flood); replay; false data injection; stealthy slow manipulation ("creep"). Physical desynchronisation (hand-spinning or blocking the shaft) is covered by Stage 6a/6b logic and verified synthetically rather than as a recorded attack class. |

### 1.5.2 Scope statement

The scope is deliberately bounded: one PLC, one actuator, one protocol (Modbus TCP) on the primary path. Conclusions are therefore claims about principle and about relative performance of detectors under controlled conditions. They are not claims about plant-scale performance. IEC 60870-5-104 (Type 45 single command) was scoped as a second protocol but deliberately deferred until the Modbus pipeline worked end to end (Section 1.6.3).

## 1.6 Objectives and Methodology

### 1.6.1 Objectives

1. Build a working Modbus TCP SCADA target (Raspberry Pi 3B with OpenPLC v3) that actuates real hardware (an SSR and a motor), so that a Modbus write must physically move the plant.
2. Instrument the physical process independently of the network under test, so that the IDS has ground truth an attacker on the Modbus network cannot touch.
3. Design and implement a multi-stage detection pipeline covering network-policy, threshold, rate, availability, sequence, physics-based and machine-learning detection.
4. Implement a representative library of ICS attack scripts, including a false-data-injection path onto the PLC's own registers.
5. Calibrate every detection stage from real recorded normal-operation data and verify each against real and live behaviour, not synthetic data alone.
6. Train and evaluate a learning-based classifier over the deterministic stages' outputs, and characterise where it does and does not add value.
7. Provide an operator-facing IDS dashboard and a plant HMI, and an active-defense gateway that can enforce policy.
8. Document the system's real limitations honestly, including what a single-laptop testbed structurally cannot prove.

### 1.6.2 Methodology: build, calibrate, verify

Every detection stage followed the same three-step cycle (Figure 1.3):

1. **Build** the detector from the design specification and the physics or protocol knowledge behind it.
2. **Calibrate** its thresholds and tolerances from real recorded data, not from assumed values. The record of idle and running sessions of the actual motor forms the calibration basis.
3. **Verify** in three tiers of increasing rigour: (i) *synthetic* hand-built frames, which confirm the logic (does the detector fire on the case it was designed for and stay quiet on legitimate transients?); (ii) *replay of recorded sessions*, which confirms consistency with real settled data and provides a false-positive check; (iii) *live operation* against the running plant, with real motor cycles and real injected attacks, observed through the logged per-frame stage verdicts. The third tier repeatedly found defects that the first two missed (Chapter 4), which justifies making it a mandatory step.

> **[Figure 1.3 — to be drawn]** Circular flow: Build → Calibrate (from `data/normal/`) → Verify T1 synthetic → Verify T2 recorded replay → Verify T3 live → (defect found) → back to Build/Calibrate.

The software was developed in a Git repository with a branch-per-feature and pull-request workflow, organised into `plc-config/`, `ids/`, `attack/`, `hmi/`, `docs/`, `reports/` and `data/`. Every frame produced by the pipeline and every stage verdict is written to disk (SQLite for verdicts and attack-run labels, Parquet for frames), which serves as both the machine-learning training set and the evaluation record.

### 1.6.3 Scope decisions taken during the project

The project's scope changed as evidence came in. The decisions, and why they were made, are recorded in Table 1.5. They are reported because they are part of the engineering result, not embarrassments.

**Table 1.5 — Scope decisions and their rationale**

| Decision | Rationale |
|---|---|
| **Speed/proportional control abandoned; SSR is on/off only** | The Fotek SSR-40DA is a zero-crossing on/off relay (3–32 V DC control) and cannot provide proportional control. The goal became reliable on/off actuation via a Modbus coil, which is what the detection problem needs. |
| **PZEM-004T energy meter abandoned; replaced by an Arduino sensor hub** | The PZEM never responded on any baud rate, address or function-code combination despite confirmed 230 V at its terminals. A single Arduino Uno measuring voltage, current, temperature and speed proved reliable. |
| **SSR control must go through an OpenPLC coil** | A direct GPIO script that drives the relay defeats the threat model: the commanded-vs-observed check only means something if a Modbus coil write is what actually actuates the relay. |
| **Modbus TCP first; IEC 104 Type 45 deferred** | The full pipeline (target, IDS, attacks, physics validation) was completed on Modbus before adding a second protocol, which needs a separate outstation because OpenPLC's editor does not serve IEC 104. |
| **Passive sniffing limited to source-IP allowlist and function-code checks** | The sniffer is not a full deep-packet-inspection engine. It applies the policy the Modbus vocabulary makes possible (source, function code, address range, transaction repeat). |
| **Live scripts for reconnaissance and read/connection flood removed** | Cross-host WiFi visibility of those attacks to a passive sniffer proved unreliable on the campus network (Chapter 4). The detector code and historical labelled data were kept; only the live test scripts were retired. |
| **CDAC PUSPAC kit kept as a parallel, pending-RMA path** | The kit's analogue output and input cards were confirmed hardware-faulty and an RMA is pending; the Raspberry Pi/OpenPLC platform became the primary target. |

## 1.7 Organisation of the Report

The remainder of the report is organised as follows.

**Chapter 2 — System Requirements Specification** states the functional requirements of each subsystem, the hardware bill of materials, the software stack and the quantitative specifications (register map, protocol scope, sampling rates and detection latencies).

**Chapter 3 — System Design** presents the architecture (block diagram and the three-node topology), then each component in detail: PLC and register map, GPIO mapping and the relay wiring history, mains protection, the Arduino sensor hub, the network and configuration architecture, the seven-stage pipeline, the active-defense gateway, and the dashboard and HMI. It closes with the experimental setup.

**Chapter 4 — Implementation and Result Analysis** describes how each stage was implemented, calibrated and verified, including the defects found and fixed, the construction and evaluation of the machine-learning classifier, the active-defense demonstrations, and the findings from live attacks launched from the Kali laptop.

**Chapter 5 — Conclusion and Future Scope** summarises what was achieved, states the limitations frankly, and lists the work that would extend the system.

**Appendices** contain the full threshold reference, register and GPIO tables, the attack-script catalogue, a glossary, and the reference list.

**Table 1.4 — Traceability from objectives to chapters**

| Objective | Design | Implementation / verification |
|---|---|---|
| 1. Real Modbus TCP target | §3.2.1–3.2.3 | §4.1 (relay bring-up findings) |
| 2. Independent sensing | §3.2.4 | §4.2 (calibration, sensor faults) |
| 3. Seven-stage pipeline | §3.2.6 | §4.3–4.8 |
| 4. Attack library | §3.2.6, App. C | §4.9, §4.10 |
| 5. Calibrate and verify | §3.3 | §4.2–4.8 |
| 6. ML classifier | §3.2.6 | §4.7 |
| 7. Dashboard, HMI, gateway | §3.2.7–3.2.8 | §4.9 |
| 8. Honest limitations | §3.3 | §4.10, Ch. 5 |

---

# REFERENCES (working list for Part 1 citations — full list assembled in Part 7)

*Verify each entry's details against the original source before final submission.*

[1] Modbus Organization, *MODBUS Application Protocol Specification V1.1b3* and *MODBUS Messaging on TCP/IP Implementation Guide V1.0b*, 2012.
[2] A. A. Cárdenas, S. Amin, Z.-S. Lin, Y.-L. Huang, C.-Y. Huang, S. Sastry, "Attacks against process control systems: risk assessment, detection, and response," *Proc. ACM ASIACCS*, 2011.
[3] D. Hadžiosmanović, R. Sommer, E. Zambon, P. H. Hartel, "Through the Eye of the PLC: Semantic Security Monitoring for Industrial Processes," *Proc. ACSAC*, 2014.
[4] D. I. Urbina, J. A. Giraldo, A. A. Cárdenas, N. O. Tippenhauer, J. Valente, M. Faisal, J. Ruths, R. Candell, H. Sandberg, "Limiting the Impact of Stealthy Attacks on Industrial Control Systems," *Proc. ACM CCS*, 2016.
[5] N. Goldenberg, A. Wool, "Accurate modeling of Modbus/TCP for intrusion detection in SCADA systems," *Int. J. Critical Infrastructure Protection*, vol. 6, 2013.
[23] W. Aoudi, M. Iturbe, M. Almgren, "Truth Will Out: Departure-Based Process-Level Detection of Stealthy Attacks on Control Systems," *Proc. ACM CCS*, 2018.
[6] T. Morris, W. Gao, "Industrial Control System Traffic Data Sets for Intrusion Detection Research," *Critical Infrastructure Protection VIII*, IFIP AICT 441, 2014.
[7] J. Goh, S. Adepu, K. N. Junejo, A. Mathur, "A Dataset to Support Research in the Design of Secure Water Treatment Systems," *Proc. CRITIS*, 2016.
[8] N. Falliere, L. O. Murchu, E. Chien, *W32.Stuxnet Dossier*, Symantec, 2011.
[24] C. M. Ahmed, V. R. Palleti, A. P. Mathur, "WADI: a water distribution testbed for research in the design of secure cyber physical systems," *Proc. CySWATER*, 2017.
[9] A. P. Mathur, N. O. Tippenhauer, "SWaT: a water treatment testbed for research and training on ICS security," *Proc. CySWater*, 2016.
[10] Y. Liu, P. Ning, M. K. Reiter, "False data injection attacks against state estimation in electric power grids," *ACM Trans. Information and System Security*, vol. 14, no. 1, 2011.
[11] M. Conti, D. Donadel, F. Turrin, "A Survey on Industrial Control System Testbeds and Datasets for Security Research," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 4, 2021.
[12] K. Stouffer et al., *NIST SP 800-82 Rev. 3: Guide to Operational Technology (OT) Security*, NIST, 2023; and IEC 62443 series, *Industrial communication networks — IT security for networks and systems*.
[13] A. Di Pinto, Y. Dragoni, A. Carcano, "TRITON: The First ICS Cyber Attack on Safety Instrument Systems," *Black Hat USA*, 2018.
[14] R. Langner, "Stuxnet: Dissecting a Cyberwarfare Weapon," *IEEE Security & Privacy*, vol. 9, no. 3, 2011.
[15] R. M. Lee, M. J. Assante, T. Conway, *Analysis of the Cyber Attack on the Ukrainian Power Grid*, E-ISAC/SANS ICS, 2016.
[16] A. Cherepanov, *WIN32/INDUSTROYER: A new threat for industrial control systems*, ESET, 2017.
[17] CISA, *Alert AA21-131A: DarkSide Ransomware: Best Practices for Preventing Business Disruption from Ransomware Attacks*, 2021.
[18] M. Cheminod, L. Durante, A. Valenzano, "Review of security issues in industrial networks," *IEEE Trans. Industrial Informatics*, vol. 9, no. 1, 2013.
[19] R. Mitchell, I.-R. Chen, "A survey of intrusion detection techniques for cyber-physical systems," *ACM Computing Surveys*, vol. 46, no. 4, 2014.
[20] L. Breiman, "Random Forests," *Machine Learning*, vol. 45, no. 1, 2001.
[21] F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," *J. Machine Learning Research*, vol. 12, 2011.
[22] T. R. Alves, T. Morris, "OpenPLC: An IEC 61131-3 compliant open source industrial controller for cyber security research," *Computers & Security*, vol. 78, 2018.

---
*End of Part 1. Estimated length: ~10–11 pages at 12 pt, 1.5 line spacing, with tables. Next: Part 2 (Chapter 2 + Chapter 3 hardware half).*
