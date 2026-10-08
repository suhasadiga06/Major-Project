# Chapter 1|INTRODUCTION

## 1.1 Overview

Supervisory control and data acquisition (SCADA) systems and the programmable logic controllers (PLCs) beneath them switch breakers, start pumps and run production lines. The protocols they speak were designed in the 1970s and 1980s for isolated serial links, where the only realistic threat was electrical noise. Modbus, published by Modicon in 1979 and later carried over TCP/IP on port 502, has no authentication, no encryption and no notion of who sent a command [@modbus]. As these networks were bridged onto IP infrastructure, that trust model failed: any host that can reach a PLC can read or overwrite the coils and registers that drive physical equipment, and a malicious coil write is byte-for-byte identical to a legitimate operator command.

This project builds a small but physically real control loop and a layered intrusion detection system (IDS) around it. A Raspberry Pi 3B running the OpenPLC v3 runtime exposes Modbus TCP; coil 0 switches a solid-state relay (SSR) that powers a 1 HP universal motor. An Arduino sensor hub measures motor-side voltage, current, temperature and speed and reaches the IDS laptop over a private USB-serial link that a network attacker cannot touch. A seven-stage pipeline (network policy, thresholds, rate of change, availability, sequence and replay, physics validation and a machine-learning classifier) runs on a 10 Hz feature frame, and a Modbus proxy, the Security Gateway, turns detection into enforcement. A second (Kali) laptop supplies attack scripts.

The project aims to deliver: (i) a reproducible, low-cost, documented ICS security testbed with labelled attack captures; (ii) a controlled comparison of seven detection stages on identical hardware; (iii) a physics-based detector whose stealth margin is known and set by design; (iv) an active-defense layer with a live before/after switch; (v) an evaluation of how network visibility affects each stage; and (vi) a documented engineering record that others can reuse.

## 1.2 Global Scenario

Operational technology (OT) networks were once air-gapped. Remote monitoring, predictive maintenance and enterprise data integration have removed most of that separation, so an intruder on the corporate side can often reach the control side. Real incidents show why network-only detection is not enough (Table 1.1).

Table 1.1: Selected ICS incidents and what each implies for detection

| Incident | What happened | Implication |
|---|---|---|
| Stuxnet (2010) | Malware altered the logic of PLCs controlling centrifuges while replaying recorded "normal" sensor values [@stuxnet; @langner] | A single trusted channel can be spoofed; an independent measurement is needed |
| Ukraine power grid (2015) | Attackers with remote access opened breakers, disconnecting thirty substations for about three hours [@lee] | Operator-looking commands can be malicious; source and provenance matter |
| Industroyer (2016) | Malware with native IEC 101/104 implementations issued breaker commands [@eset] | Protocol-native attacks need protocol-aware detection |
| TRITON (2017) | Malware targeted a safety instrumented system; a fault in the attack shut the plant down [@triton] | The monitor and safety layer are themselves targets |
| Oldsmar water plant (2021) | An intruder raised a chemical dosing setpoint through the SCADA system; staff noticed and corrected it before the system alarmed [@cisa042] | Detection often depends on a human noticing implausible setpoints |

The most damaging attacks were not the noisiest: Stuxnet hid behind replayed data and the Ukrainian attackers used legitimate remote-access channels. Such stealthy attacks are exactly those that volumetric or signature-based network monitoring detects worst, and they set the requirement for the physics-based and provenance-based stages developed here. Recommended practice (NIST SP 800-82 and IEC 62443) prescribes segmentation, allowlisting and passive monitoring [@nist], which reduces but does not remove the need to detect an intrusion that is already inside.

## 1.3 Societal Relevance

Industrial control systems govern electricity, water and manufacturing services, and an undetected attack can cause a physical and potentially unsafe outcome, not merely corrupt data. Commercial ICS monitoring products are out of reach for small utilities and teaching laboratories; an open, low-cost, documented reference implementation lowers that barrier.

The project maps most directly to UN Sustainable Development Goal 9 (Industry, Innovation and Infrastructure), and supports SDG 7 (Affordable and Clean Energy) and SDG 11 (Sustainable Cities and Communities), because the same class of Modbus controller runs power distribution auxiliaries, water pumping and building automation. The low-cost, fully documented testbed is also reusable teaching material (SDG 4).

Table 9.30: Sustainable Development Goal mapping

| SDG | Relevance to this project |
|---|---|
| SDG 9: Industry, Innovation and Infrastructure (primary) | Improves the cyber-resilience of industrial control systems; demonstrates a physics-informed detection method on a real actuated process |
| SDG 7: Affordable and Clean Energy | Modbus controllers run power distribution and generation auxiliaries; detecting false data and unauthorised actuation reduces outage risk |
| SDG 11: Sustainable Cities and Communities | Water pumping, building automation and other municipal services run on the same class of controller |
| SDG 4: Quality Education | The low-cost, documented testbed and attack library are reusable teaching material |

## 1.4 Literature Review

Surveys consistently identify the missing authentication and integrity protection of fieldbus and SCADA protocols as the foundational weakness [@cheminod]. Detection methods are usually classified by what they observe and how they decide [@mitchell]:

- **Specification and signature-based** methods match traffic against known-bad patterns or a description of allowed behaviour (which client may issue which function code to which address). Modbus/TCP traffic is very regular, so a deterministic automaton over the request sequence models it well [@goldenberg].
- **Statistical** methods model normal traffic or signal statistics and flag deviations; they catch floods but not a single valid write from a trusted host.
- **Process-aware (physics-based)** methods detect attacks by their physical consequences [@cardenas; @hadz]. Urbina et al. define an attack as stealthy if it keeps the detector residual under threshold given the sensors available, and show that adding measurements shrinks the stealthy space [@urbina; @aoudi].
- **Learning-based** methods classify labelled data; public Modbus and water-treatment datasets [@morris; @goh] exist, but a survey concludes that small, class-imbalanced, same-testbed datasets limit what accuracy figures mean [@conti].

Table 9.1: Detection approaches compared against the threats studied here

| Approach | Strength | Weakness against these threats |
|---|---|---|
| Source, function-code and address allowlist | Cheap, deterministic, no training; catches unauthorised hosts, scans and malformed requests | Blind to a valid-looking command from an allowed host and to false data inside a permitted write |
| Static thresholds | Simple; catches crude spoofing | An attacker who stays inside the thresholds is invisible |
| Rate-of-change checks | Catches values that "teleport" between impossible states | Slow drift within the rate limit passes |
| Heartbeat and flood detection | Catches denial of service and runtime hangs | Says nothing about integrity attacks |
| Sequence and replay analysis | Exploits the regularity of Modbus/TCP to catch repeats and out-of-order requests | Depends on network visibility |
| Physics validation | Checks the consequence of commands and the consistency of reported values against an independent measurement | Needs independent sensors and careful calibration |
| ML classifier | Combines many weak signals | Needs labelled data; only as good as the labels |

False data injection (FDIA) was first analysed for power-system state estimation, where an attacker who knows the measurement model can craft modifications that pass bad-data detection [@liu]. The core argument used here is that if every piece of information a monitor receives passes through a channel the attacker controls, the attacker can synthesise a consistent false picture; detection of replay and false-data attacks therefore requires at least one measurement channel outside the attacker's control. Purpose-built testbeds such as SWaT [@mathur] and WADI [@ahmed] use real actuators; OpenPLC is a standards-compliant open-source PLC runtime widely used for such research [@alves].

The gap addressed here is a small, cheap, reproducible testbed on which detectors from allowlist to physics to learned model are compared against the same labelled attacks, together with an enforcement layer that acts on the detections and a documented, reproducible evaluation.

## 1.5 Problem Statement

For a small but physically real Modbus TCP control loop, can a layered detection system distinguish legitimate control behaviour from representative ICS attacks, using only what an observer on the same network can see plus an independent, attacker-inaccessible measurement of the physical process, and can that detection be turned into enforcement?

Five questions shape the evaluation: (RQ1) which attacks are caught by network stages alone and which only with physical evidence; (RQ2) how much of false-data injection an independent channel recovers; (RQ3) what a learned classifier adds; (RQ4) what engineering challenges must be solved to make such a system reliable; and (RQ5) whether detection can become enforcement safely.

Table 1.2: Threat model

| Aspect | Definition |
|---|---|
| Assets | Correct actuation of the SSR/motor; integrity of PLC-reported measurements; availability of the PLC |
| Attacker A1 | A host on the LAN that is not on the allowlist (the Kali laptop): can scan, flood, replay and write coils and registers |
| Attacker A2 | An allowlisted host issuing a syntactically valid write: identical on the wire, detectable only by physics, provenance or rate |
| Attacker A3 | Any attacker who corrupts the PLC's reported measurement registers (false data injection) |
| Attacker cannot | Touch the IDS laptop's USB-serial link, tamper with sensors or wiring, or compromise the IDS host or OpenPLC runtime |
| Attack classes | Unauthorised coil write, reconnaissance, denial of service (read, connection and write floods), replay, false data injection, stealthy slow manipulation |

The scope is deliberately bounded: one PLC, one actuator, one protocol. Conclusions concern principle and relative detector behaviour, not plant-scale performance. IEC 60870-5-104 (Type 45 single command) was scoped as a second protocol and deferred, because OpenPLC does not serve IEC 104 and a separate outstation would be needed [@iec104].

## 1.6 Objectives & Methodology

The project has eight objectives, each with a measurable target (Table 9.50). Chapter 4 reports the final result against every target and Chapter 5 summarises the status. The targets are reported as set: where a target was not met or not demonstrated, the report says so.

Table 9.50: Objectives and measurable targets

| No. | Objective | Measurable target |
|---|---|---|
| O1 | Build a real Modbus TCP target that actuates real hardware | The motor is switched end to end by a Modbus coil write, and by no other path |
| O2 | Instrument the process independently of the network | Voltage, current, temperature and speed reach the IDS at 5 Hz or more over a link with no network connection |
| O3 | Implement a seven-stage detection pipeline | All seven stages run live on a 10 Hz frame with every verdict logged |
| O4 | Detect the attack library, including false data injection | Every attack class detected by its intended stage; detection latency under 1 s; injected values beyond the tolerance detected in at least 95 % of runs |
| O5 | Show what physical evidence adds | A low-rate injection that Stages 1–5 do not flag is flagged by Stage 6; the stealth margin equals the design tolerance |
| O6 | Keep false alarms low on normal operation | At most 1 false incident per hour per stage over a 6–12 h unattended baseline |
| O7 | Classify attacks with machine learning | Macro-F1 of at least 0.85 on a chronological hold-out and at least 0.80 on data from unseen sessions |
| O8 | Turn detection into enforcement | The gateway blocks all non-allowlisted writes and replays, locks writes on a physics alarm, and adds under 5 ms per request on the real network |

Every detection stage followed a build, calibrate, verify cycle. Thresholds were calibrated from recorded data, and verification proceeded in three tiers of increasing rigour: **T1 synthetic** frames (does the logic fire on the target case and stay quiet on the look-alike?); **T2 recorded replay** (is it consistent with real settled data?); and **T3 live** operation on the running plant with real motor cycles and injected attacks. Tier 3 is essential: it found issues that the first two tiers could not. A final evaluation phase of eight experiments (Section 4.1.1) then measured the system against the targets above; four were completed in a form the recorded data allow, one in part, and three were not performed once the hardware was frozen. Scope decisions taken during the project are recorded in Table 1.3.

Table 1.3: Scope decisions and their rationale

| Decision | Rationale |
|---|---|
| Speed control abandoned; SSR is on/off only | The Fotek SSR-40DA cannot give proportional control; the detection problem needs reliable on/off actuation |
| PZEM-004T energy meter replaced by an Arduino hub | The PZEM never responded on any baud rate or address despite 230 V at its terminals |
| The relay must be actuated only through an OpenPLC coil | A direct GPIO script would make every commanded-versus-observed check vacuous |
| Modbus TCP first; IEC 104 deferred | Complete the full pipeline on one protocol before adding a second |
| Live scripts for scans and read/connection floods retired | Cross-host WiFi visibility of such attacks was unreliable (Section 4.1.9); detector code and data were kept |
| CDAC PUSPAC V2 kit abandoned | Its analogue cards are faulty; the Pi/OpenPLC platform is the only SCADA target |
| Hardware frozen on 6 October 2026 | The rig as built is final: the speed-sensor scale, the stuck-speed behaviour and the missing snubber, varistor and earth-fault detection are reported as limitations, not fixed |
| 6–12 h unattended baseline set aside | The false-alarm rates are reported as upper bounds from the recorded data (Section 4.1.4) |
| Stage 6d (thermal model) not built | The DHT11 (±2 °C, 1 °C steps) is too coarse to add evidence beyond Stages 6a to 6e; recorded as future scope |

## 1.7 Organization of Report

Chapter 2 specifies the requirements. Chapter 3 presents the design: architecture, components and experimental setup. Chapter 4 covers implementation and result analysis: the evaluation plan, calibration, each stage's results, the classifier, the active-defense results and the consolidated detection results, measured against the targets of Table 9.50. Chapter 5 concludes, states the limitations of the work, and lists future scope. Annexures hold the threshold table, the attack catalogue and the engineering log.
