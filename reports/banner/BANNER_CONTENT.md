# Open Day banner content (36 in x 24 in, landscape)

Template sections, in order. All numbers come from reports/final/ch4.md and ch5.md.

**Header:** Global Academy of Technology / Department of Electrical and Electronics Engineering (logo from the template)
**Title:** Physics-Informed Multi-Stage Intrusion Detection System for SCADA / Modbus Networks
**SDGs:** 9 (primary), 11, 4
**Team:** Project no. 6 - Suhas Adiga (1GA23EE054), Shreya M R (1GA23EE049), Yashas Gowda P R (1GA23EE061). **Guide:** Dr. Ruma Sinha, Associate Professor

**Abstract (about 85 words):** Modbus TCP, the protocol behind many SCADA systems, has no authentication, so a malicious command looks identical to an operator's. We built a real control loop, a Raspberry Pi running OpenPLC that switches a 1 HP motor, and a seven-stage intrusion detection system around it. An Arduino sensor hub measures voltage, current, temperature and speed over a private USB link the attacker cannot reach, so the IDS checks what the PLC reports against what the motor is really doing. A Security Gateway then turns detection into blocking.

**Problem statement:** no authentication/encryption; malicious write identical to legitimate command; false data injection (Stuxnet-style) spoofs operator values; detection alone is not enough, attacks must be blocked.

**Objectives:** real Modbus target on real hardware; independent sensing (V, I, T, RPM); seven-stage pipeline live at 10 Hz; detect the attack library incl. false data injection; show what physical evidence adds; ML classification + active-defense gateway.

**Methodology:** Kali laptop -> Security Gateway -> Raspberry Pi/OpenPLC -> D4184 + SSR -> 1 HP motor; Arduino hub -> IDS laptop (10 Hz frame) -> fusion -> dashboard + lockdown; stages S1 network policy, S2 threshold, S3 rate of change, S4 availability, S5 sequence/replay, S6 physics validation, S7 ML; physics alarm -> gateway locks all writes.

**Results:** 0.12-0.40 s to detect injected false values; 93% of labelled attack runs detected (68 of 73); 39 of 39 requests from a separate attacker host blocked; 0.6 ms gateway delay (loopback). Chart: runs caught by the intended stage - port scan 11/11, read flood 5/5, conn. flood 5/5, replay 18/19, false data 16/17, slow creep 4/4, write flood 6/6, unauthorized write 3/6 (all blocked by the gateway).

**Conclusion:** real physically actuated Modbus loop with a seven-stage IDS; independent sensors expose false data; gateway blocked every non-allowlisted write and replay in testing; a physics alarm locks every write; low-cost, open-source, documented.
**Applications:** power and water utilities, substations and pumping stations, factory and building automation, ICS security labs.

## Banner B (catchy): SCADA_IDS_Open_Day_Banner_Catchy
Hook "A hacker's command looks just like yours." / "So we stopped trusting the network and started trusting physics." Real Modbus "motor ON" frame (00 01 00 00 00 06 01 05 00 00 FF 00) with BLOCKED stamp; giant numbers 93% of attacks caught (68 of 73), 0.2 s to spot false data (median; 0.12-0.40 s), 39/39 attacker requests blocked; Lie Detector (PLC says 250 V vs sensor says motor OFF -> lie detected -> alert -> writes locked); Stopped at the door (attacker -> gateway -> PLC -> motor, seven layers S1-S7); team, guide, SDGs 9/11/4.

Rebuild: `python reports/banner/build_banner.py` and `python reports/banner/build_banner_catchy.py` (python-pptx). Print: use the PDF (36 x 24 in) or the 10800x7200 PNG (300 dpi).
