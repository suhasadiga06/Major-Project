# Chapter 5|CONCLUSION & FUTURE SCOPE

### Conclusion

This project set out to show that a layered intrusion detection system, grounded in an independent measurement of the physical process and backed by an active-defense layer, can detect and block attacks on a real, physically actuated Modbus TCP control loop.

The system has been built and is running: a real unauthenticated SCADA target (a Raspberry Pi running OpenPLC, switching a solid-state relay and a 1 HP motor, protected by an RCCB and MCB); an independent sensing channel on a private USB-serial link; a seven-stage detection pipeline at 10 Hz with every frame and verdict recorded; a false-data-injection bridge; an active-defense gateway; an IDS dashboard, an operator HMI and a library of attack scripts. Every stage has been calibrated from recorded data and verified on synthetic, recorded and live data.

The results are mixed, and the report keeps to the targets as they were set. Four objectives are achieved on the local testbed. Injected false values are detected in 0.12–0.40 s, and the physics stage's stealth margin equals its design tolerance, so its sensitivity is a controlled design parameter, confirmed by four live ramps and an offline sweep over 38 windows. Sixty-eight of seventy-three labelled attack runs were credibly detected, with volumetric and structural attacks caught by the network stages and value-corrupting attacks caught by the physical stage independently of the network path. The gateway blocks every non-allowlisted write and replay in its tests, including the slow, valid-looking command that no detector can prove malicious, and in the final live session it rejected all 39 requests from a separate attack host.

Two targets are not met. The false-alarm target (at most one incident per hour per stage) is not demonstrated: no clean unattended baseline was recorded, and a replay of the 8.33 h of recordings gives upper bounds of 0.96 to 5.88 per hour per stage, inflated by unlabelled test activity and by two sensor faults that the detectors correctly flagged. And the classifier meets neither of its targets: its macro-F1 is 0.69 on a chronological hold-out (target 0.85) and 0.31, 0.56 and 0.33 on three unseen recording days (target 0.80), because each held-out day contains attack parameters, above all injections on other registers, that the remaining days do not. Stage 7 is therefore the least trustworthy stage and is best read as corroboration of the others.

The status of each objective is given in Table 4.26: O1, O3 and O8 achieved; O2, O4 and O5 achieved with the stated limits; O6 not demonstrated and O7 not met on either of its targets.

Table 5.1: Answers to the research questions

| Question | Answer |
|---|---|
| RQ1: network stages or physics? | Scans, floods and replays are caught by the network stages when their traffic is visible; value corruption by the physical stage down to its tolerance (four live ramps; offline sweep in which Stages 1–5 see nothing) |
| RQ2: what does the independent channel recover? | Every injection beyond the tolerance, in a median of 0.20 s; the margin is the tolerance, narrowed for voltage and current by the power identity when the motor runs |
| RQ3: what does the classifier add? | One labelled verdict combining all stages, with a clean separation of the scan, replay and flood classes, but not of injections on registers it has not seen (hold-out macro-F1 0.69); generalisation to a new day was not shown (0.31, 0.56, 0.33) |
| RQ4: engineering challenges? | Reliable recording, timing of derived events, careful labelling and handling of missing data mattered more than the choice of model |
| RQ5: detection to enforcement? | Yes: source and replay policy and a physics-triggered write lockdown (three ticks), at 0.6 ms per request on loopback |

### Limitations

The project was closed on 6 October 2026 with the hardware frozen and the evaluation as reported. Table 5.2 lists what that leaves open and how each item affects the results, so that the claims of this report are read at their true strength.

Table 5.2: Limitations of the work

| Limitation | Effect on the results |
|---|---|
| No clean unattended false-alarm baseline (6–12 h set aside) | Table 4.7 gives upper bounds only; O6 is not demonstrated |
| Classifier trained on three attack days on one testbed; `unauthorized_write` and `dos_write_flood` not trainable from the labelled set | Macro-F1 0.69 on the hold-out and 0.31, 0.56 and 0.33 on unseen days; Stage 7 is live although it misses both O7 targets, so live false alerts remain possible (about 15 per hour on held-out normal frames) |
| The 6 October session with a separate attack host has no attack-run labels | Not used for scoring or training; the deployed classifier was trained on the 15–19 September data and the labelled 8 October session |
| Sniffer sees a remote attacker's traffic only on a mirrored port (not available) | Remote replays, scans and floods detected only when visible; E4 not performed |
| Speed-sensor scale unverified (second magnet, `SLOTS_PER_REV` unchanged; 16,000–16,800 RPM reported against an expected value above 18,000); reading latches at 19,000–20,600 RPM after rapid switching | Absolute RPM is not a physical measurement; thresholds bound what the collector reports; Stages 2 and 6 flag the latch |
| No RC snubber, varistor, earth-fault detection or bleeder resistor | An uncapped write flood with the gateway OFF could cycle the relay with no transient suppression (unmitigated); relay state is inferred from current and RPM, not voltage |
| Physical desynchronisation verified on synthetic frames only | Logic of Stages 6a and 6b tested, not against a live physical attack |
| Stage 6d, a unit-ID check in Stage 1 and IEC 104 not implemented | The DHT11 (±2 °C, 1 °C steps, at most 0.5 Hz) is too coarse for 6d to add evidence; the others are scope decisions |
| Gateway is IP-based and the PLC port stays reachable; latency measured on loopback only | Demonstrates enforcement, not a security boundary; real-path latency unknown |
| One PLC, one actuator, one protocol, an unloaded motor | Results concern principle and relative detector behaviour, not plant-scale performance |

![Figure 9.5: Project schedule: completed work, work done on recorded data in modified form, and work not performed](fig5_1_schedule.png){15}

### Future Scope

Beyond the completion of this project's evaluation, the work can be extended in several directions:

- **Visibility.** Place the IDS laptop on a mirrored switch port or network tap, and repeat the remote-attacker experiment.
- **Inline enforcement and authentication.** Place the gateway in the traffic path (or firewall the PLC so it accepts only the gateway) and replace the IP allowlist with authenticated clients, making the gateway a true security boundary.
- **Second protocol.** Add IEC 60870-5-104 Type 45 (single command) through a separate outstation bridged to coil 0, the protocol used by substation equipment.
- **A clean evaluation.** Record the 6–12 h unattended baseline with logged operator actions, so that the false-alarm rate can be measured instead of bounded, and record labelled attack sessions on several days from a separate host so that the classifier can be trained and tested across sessions.
- **Hardware completion.** Fit the snubber, varistor and bleeder resistor, add earth-fault detection, and check the speed-sensor scale against a tachometer; then repeat the unattended baseline and the physical-desynchronisation tests.
- **Thermal model.** Stage 6d, which predicts motor temperature from the command history, only becomes useful with a finer temperature sensor than the DHT11; it was left out for that reason.
- **Residual-based detection.** Compare the tolerance test with a CUSUM-style detector that accumulates small deviations, narrowing the stealth margin.
- **Protecting the monitor.** Harden the IDS host itself and add redundant sensors, so that the independent channel remains independent against a stronger attacker.

### Lessons learned

Building the system produced six lessons that apply to any detection system of this kind:

- **Derive events in one place, on one clock.** Two loops sampling one signal on separate timers can lose a one-tick event such as a coil edge.
- **"Could not evaluate" is not "OK".** A three-valued verdict (`ok`, `alert`, `skip`) exposed a stage that was silently evaluating nothing.
- **Never replace missing data with zero.** A fabricated zero reading looks exactly like a false-data injection and misleads both the rules and the classifier.
- **A label is a claim that needs evidence.** Labelling burst attacks over their quiet gaps taught the classifier contradictions.
- **Verify live.** Timing effects such as the spin-up settling tail and the mirror lag appeared only on the running plant, never in synthetic or recorded tests; the 6.00 A sensor glitch of the last session showed the same for the lockdown.
- **A score is only as strong as its split.** The classifier scored 0.91 on a hold-out of the 15–19 September sessions, 0.69 once one more session with different injections was added, and 0.31 to 0.56 on a day it had not seen; a result is evidence of generalisation only if it is tested on data the model could not have been shaped by.

### Concluding remarks

The project demonstrates that giving the intrusion detection system one measurement channel outside the attacker's reach makes a class of attacks detectable that network inspection alone cannot see, and that the same evidence can drive enforcement at negligible cost. The layers are complementary: network stages for traffic anomalies, physical validation for corrupted values, and gateway source policy for commands that look legitimate. The limitations of Table 5.2 mark what the testbed has not yet shown: a clean false-alarm baseline and a classifier that generalises across days and injection types.
