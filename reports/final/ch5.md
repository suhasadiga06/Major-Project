# Chapter 5|CONCLUSION & FUTURE SCOPE

### Conclusion

This project set out to show that a layered intrusion detection system, grounded in an independent measurement of the physical process and backed by an active-defense layer, can detect and block attacks on a real, physically actuated Modbus TCP control loop.

The system has been built and is running: a real unauthenticated SCADA target (a Raspberry Pi running OpenPLC, switching a solid-state relay and a 1 HP motor, protected by an RCCB and MCB); an independent sensing channel on a private USB-serial link; a seven-stage detection pipeline at 10 Hz with every frame and verdict recorded; a false-data-injection bridge; an active-defense gateway; an IDS dashboard, an operator HMI and a library of attack scripts. Every stage has been calibrated from recorded data and verified on synthetic, recorded and live data.

The results obtained so far meet the targets evaluated to date. Injected false values are detected in 0.12–0.40 s, and the physics stage's stealth margin equals its design tolerance, so its sensitivity is a controlled design parameter. Sixty-eight of seventy-three labelled attack runs were credibly detected, with volumetric and structural attacks caught by the network stages and value-corrupting attacks caught by the physical stage independently of the network path. The classifier reaches macro-F1 0.91 on a chronological hold-out, and the gateway blocks every non-allowlisted write and replay in its tests, including the slow, valid-looking command that no detector can prove malicious.

Table 5.1: Objective status

| No. | Objective | Status |
|---|---|---|
| O1 | Real Modbus TCP target actuating real hardware | Achieved |
| O2 | Independent process instrumentation | Achieved; speed-sensor scale check (E8) planned |
| O3 | Seven-stage detection pipeline | Achieved |
| O4 | Detection of the attack library | Achieved on the local network; remote-attacker (E4) and physical desynchronisation (E7) tests planned |
| O5 | What physical evidence adds | Stealth margin confirmed; low-rate injection test (E2) planned |
| O6 | Low false-alarm rate | Refinements identified; baseline measurement (E1) planned |
| O7 | Machine-learning classification | Hold-out target achieved; unseen-session test (E6) planned |
| O8 | Enforcement | Achieved in tests; real-network test (E5) planned |

Table 5.2: Answers to the research questions (current evidence)

| Question | Answer |
|---|---|
| RQ1: network stages or physics? | Scans, floods and replays are caught by the network stages when their traffic is visible; value corruption is caught by the physical stage down to its tolerance. E2 will isolate the physics-only case |
| RQ2: what does the independent channel recover? | Every injection beyond the tolerance, in a median of 0.20 s; the recovered margin is the tolerance itself |
| RQ3: what does the classifier add? | A single, labelled verdict combining all stages (macro-F1 0.91), with the physical inputs giving the injection classes their precision |
| RQ4: engineering challenges? | Reliable recording, timing of derived events, careful labelling and handling of missing data mattered more than the choice of model |
| RQ5: detection to enforcement? | Yes: source and replay policy and a physics-triggered write lockdown, at under 1 ms per request on loopback |

### Completion plan

The remaining work completes the evaluation against the targets. Refinements R1–R5 are small software changes that can be made off the network; the experiments need the testbed.

Table 5.3: Plan for completing the evaluation

| Step | Work | Prerequisite | Result recorded in | Target date |
|---|---|---|---|---|
| 1 | Refinements R1–R5 (Section 4.1.1) | None | Code | ==to be set== |
| 2 | Fit the SSR snubber and a voltage bleeder resistor | Hardware parts | Section 3.2.3 | ==to be set== |
| 3 | E8: speed-sensor scale against a tachometer | Motor run (supervised) | Section 3.2.4 | ==to be set== |
| 4 | E1: 6–12 h unattended false-alarm baseline | Steps 1–3 | Section 4.1.4 | ==to be set== |
| 5 | E2 and E3: low-rate injection and stealth-margin sweep | Step 1 | Section 4.1.6 | ==to be set== |
| 6 | E4 and E5: Kali attacks on a mirrored port; gateway on the real network | Switch with port mirroring | Sections 4.1.8, 4.1.9 | ==to be set== |
| 7 | E6: new recording sessions; leave-one-session-out evaluation | Steps 4–6 | Section 4.1.7 | ==to be set== |
| 8 | E7: physical desynchronisation with the operator present | Supervised motor run | Section 4.1.5 | ==to be set== |

![Figure 9.5: Project schedule: completed phases and the planned completion of the evaluation](fig5_1_schedule.png){15}

### Future Scope

Beyond the completion of this project's evaluation, the work can be extended in several directions:

- **Inline enforcement and authentication.** Place the gateway in the traffic path (or firewall the PLC so it accepts only the gateway) and replace the IP allowlist with authenticated clients, making the gateway a true security boundary.
- **Second protocol.** Add IEC 60870-5-104 Type 45 (single command) through a separate outstation bridged to coil 0, the protocol used by substation equipment.
- **Thermal model.** Complete Stage 6d, which predicts motor temperature from the command history, as a slow corroborating check.
- **Residual-based detection.** Compare the tolerance test with a CUSUM-style detector that accumulates small deviations over time, narrowing the stealth margin further.
- **Larger plants.** Extend the approach to several actuators and interacting processes, and to a second PLC platform such as the CDAC PUSPAC V2 kit.
- **Protecting the monitor.** Harden the IDS host itself and add redundant sensors, so that the independent channel remains independent against a stronger attacker.

### Lessons learned

Building the system produced five lessons that apply to any detection system of this kind:

- **Derive events in one place, on one clock.** When two loops sample the same signal on separate timers, a one-tick event such as a coil edge can be lost between them.
- **"Could not evaluate" is not "OK".** A three-valued verdict (`ok`, `alert`, `skip`) exposed a stage that was silently evaluating nothing.
- **Never replace missing data with zero.** A fabricated zero reading looks exactly like a false-data injection and misleads both the rules and the classifier.
- **A label is a claim that needs evidence.** Labelling burst attacks over their quiet gaps taught the classifier contradictions; data preparation mattered more than the choice of model.
- **Verify live.** Timing effects such as the spin-up settling tail and the mirror lag appeared only on the running plant, never in synthetic or recorded tests.

### Concluding remarks

The project demonstrates that giving the intrusion detection system one measurement channel outside the attacker's reach makes a class of attacks detectable that network inspection alone cannot see, and that the same evidence can drive enforcement at negligible cost. The layers are complementary: network stages for traffic anomalies, physical validation for corrupted values, and gateway source policy for commands that look legitimate. The completion plan will measure the remaining targets on the same testbed.
