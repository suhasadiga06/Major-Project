# Chapter 5|CONCLUSION & FUTURE SCOPE

### Conclusion

The project set out to answer whether, on a small physically real Modbus TCP control loop, a layered detection system can distinguish legitimate control from realistic ICS attacks using what a network observer sees plus an independent measurement of the process, and whether that detection can become enforcement.

It built a real unauthenticated SCADA target (a Raspberry Pi running OpenPLC, switching a solid-state relay and a 1 HP motor, protected by an RCCB and MCB); an independent sensing channel on a private USB-serial link; a seven-stage pipeline at 10 Hz with every frame and verdict recorded; a false-data-injection bridge; an active-defense gateway; an IDS dashboard, an HMI and an attack library; and a body of recorded data, analysis and documentation, including a candid record of what went wrong.

Table 5.1: Objectives and outcomes

| Objective | Outcome | Caveat |
|---|---|---|
| Real Modbus TCP target actuating real hardware | Achieved; relay moves only through a coil write | Snubber, varistor and earth-fault protection not built |
| Independent process instrumentation | Achieved; four sensors on a private link | RPM scale and floating-voltage anomalies open; no true power |
| Seven-stage pipeline | Achieved; Stages 1–7 live | Stage 6d and a unit-ID check not built |
| Attack library including FDIA | Five live scripts; three earlier attacks kept as data | Three live scripts retired; physical desynchronisation only synthetic |
| Calibrate and verify from real data | Achieved for Stages 2–6 | Recordings not clean; no measured false-positive rate; two calibration defects open |
| ML classifier over the stages' outputs | Macro-F1 0.91 on a chronological hold-out | Small same-testbed dataset; two classes excluded; adds classification, not coverage |
| Dashboard, HMI, gateway | Achieved | Gateway bypassable and IP-based; no formal load test |
| Honest limitations | Achieved (Sections 4.1.4, 4.1.5, 4.1.9, Annexure C) | |

Table 5.2: Answers to the research questions

| Question | Answer and strength of evidence |
|---|---|
| RQ1: network stages alone or physics? | Scans, floods and replays are caught by the network stages when visible; value corruption by the physical stage down to its tolerance. **That only physics catches injection is not demonstrated**, because the scripts wrote fast enough for Stage 4 to notice |
| RQ2: how much of FDIA does an independent channel recover? | All injections above tolerance (16 of 17; the miss was inside it), median 0.20 s; the recovered margin equals the tolerance (10 V, 0.15 A, 300 RPM, 2.5 °C) |
| RQ3: what does the classifier add? | Alert classification (macro-F1 0.91), no added coverage; it relies mainly on network-stage evidence |
| RQ4: practical failure modes? | Thirty recorded findings; labelling and missing-data handling changed accuracy far more than model choice |
| RQ5: detection to enforcement? | Yes for source and replay policy, and for a physics-triggered write freeze; the freeze is not yet safe while the mirror-lag defect stands, and the gateway is not a security boundary while the PLC port is reachable |

**Limitations.** (1) One actuator and one protocol. (2) No measured false-positive rate: sensor data cover 4.7 h and running data 5.4 minutes. (3) Seventy-three short runs from a few sessions; hold-out scores do not measure generalisation. (4) `unauthorized_write` and `dos_write_flood` have no separable signature; only the gateway's source policy stops the first. (5) The stealth gap is not demonstrated, and no tolerance sweep was run. (6) Open calibration defects: the mirror lag at edges, the 6b latch, the voltage floor, the noisy heartbeat-rate check and the loose RPM-rate ceiling. (7) The passive sniffer is blind to remote WiFi attackers. (8) The gateway is bypassable and its overhead was measured only on loopback. (9) The IDS itself is not defended. (10) The RPM scale is unresolved, the motor runs unloaded, and there is no snubber, varistor or earth-fault detection. (11) No comparison with any commercial or published IDS was made, so no superiority over them is claimed.

### Future Scope

The first group corrects known defects; the second closes the largest gaps in evidence; the third extends the system.

Table 5.3: Prioritised future work

| Priority | Item | Why |
|---|---|---|
| A1 | Add a post-edge grace (about 1 s) to the 6e voltage, current and temperature comparisons | Removes the false alarm burst at every edge and the lockdown hazard |
| A2 | Apply 6b's no-transient rule to an OFF edge only if the motor was running | Removes the 331 s latch |
| A3 | Lower the voltage floor to about 1 V; fit a bleeder resistor | Idle readings reach 2.92 V |
| A4 | Require the heartbeat-rate condition to persist for a few ticks | About 3.4 spurious alerts per hour |
| A5 | Make live Stage 7 skip when a core reading is missing | False alerts rise from 0.04 % to 0.28 % without sensors |
| B1 | Record 6–12 h of varied, unattended, logged normal operation | The only way to measure false alarms per stage per hour |
| B2 | Run the quiet FDIA attacker (writes below Stage 4's ceiling, several magnitudes) | Demonstrates the stealth gap and sweeps the margin |
| B3 | Repeat attacks from Kali with a mirrored port or tap | Measures Stages 1, 4 and 5 on remote attackers |
| B4 | More days and conditions; leave-one-session-out evaluation | Real generalisation; honest comparison of Stage 7 with the rules |
| B5 | Repeat the gateway before/after from Kali and load-test it on the real path | Physical-network evidence and real overhead |
| C1 | Build Stage 6d (thermal model) and the Stage 1 unit-ID check | Completes the design |
| C2 | Resolve the RPM scale with a tachometer; harden the ISR debounce | Absolute RPM and latching fault |
| C3 | Test physical desynchronisation with the operator present | Only synthetic today |
| D1 | Place the gateway inline and replace the IP list with authentication | Makes it a security boundary |
| D2 | IEC 60870-5-104 Type 45 with a separate outstation bridged to coil 0 | The originally scoped second protocol |
| D3 | Static IP or DHCP reservation for the Pi | Removes the main source of address drift |
| D4 | Fit an RC snubber or varistor across the SSR; add earth-fault detection | Open hardware risk |
| D5 | Protect the IDS host; add redundant sensors; try a multi-actuator process | Scale and adversary against the monitor |

### Concluding remarks

The strongest results are structural. Placing one measurement channel out of the attacker's reach makes a class of attack detectable that network inspection cannot see, and the evidence supports this where it could be tested: injected values were caught within 0.4 s and the margin was predictable from the tolerances. Turning detection into enforcement is practical at sub-millisecond cost, and the one attack no detector can prove, the authorised-looking command, is stopped by a source policy at the gateway. The weakest results are those that need a better experiment rather than a better model: no clean false-positive baseline, no demonstration that the network stages miss a quiet injection, and no test from a remote attacker with visible traffic.

The most reliable lessons are procedural: derived events must be computed in one place on one clock; a stage that returns `skip` is not a stage that returns `ok`; missing data must never be replaced by zero; a label is a claim that needs evidence; and "verified" always needs the name of the data it was verified on.
