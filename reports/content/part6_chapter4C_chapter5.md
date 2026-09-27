<!--
REPORT CONTENT - PART 6 of 7: Chapter 4C (active-defense results, attack-laptop findings, consolidated results, advantages, findings register) + Chapter 5 (conclusion, future scope)
Continues Chapter 4 (Part 5 ended at 4.16 / Table 4.22). Sections here: 4.17-4.21; Chapter 5 follows.
Evidence tags as before: [Rec] reproducible with reports/analysis/*.py (run 2026-09-26); [Log] project record; [Inf] inference.
New script: reports/analysis/chapter4c_gateway_tests.py (hardware-free: fake upstream on loopback; touches no data/ file and the real gateway_state.json).
Uses: data/ids.db (attack_runs, stage_verdicts), parquet frames, and the earlier Active_Defense_Layer_Report.docx for the recorded 2026-09-18 before/after tests.
-->

## 4.17 The active-defense layer: results

### 4.17.1 What evidence exists

Three sources of evidence support the gateway, of different strength:

1. **Recorded before/after tests (2026-09-18)** from the earlier Active Defense report: each of the five live attack scripts was run twice against the real PLC, once with the gateway's switch OFF and once ON. These used a non-allowlisted source (the loopback address, 127.0.0.1) as the stand-in for the Kali laptop [Log].
2. **Hardware-free tests written for this report** (`chapter4c_gateway_tests.py`): the gateway's decision function over every combination of switch, source, function code, lockdown and replay; the lockdown controller over the alert types that should and should not trigger it; and real Modbus clients through a live gateway instance pointed at a fake upstream. These are repeatable by anyone, with no PLC [Rec].
3. **Changes made after using it (2026-09-19)**, which record what use revealed.

### 4.17.2 Before and after

**Table 4.23 — Before/after behaviour of the five live attacks** [Log: 2026-09-18 tests, non-allowlisted source]

| Attack | Switch OFF (before) | Switch ON (after) |
|---|---|---|
| `unauthorized_write` | Succeeds: the motor physically switches | Rejected at the gateway; a Modbus exception is returned; the real coil never changes |
| `dos_write_flood` | Succeeds: rapid coil cycling reaches the PLC | Every write rejected; motor state never moves |
| `replay` | All five resends succeed | The first (genuine) request is allowed; every exact repeat is rejected (`replay_rejected` in the gateway log for the second and third resends) |
| `fdia_inject` | Succeeds: the PLC-reported value jumps to the injected fake | Rejected: the voltage mirror register held its true value (≈ 6.0 V) throughout, verified against the dashboard's independently polled reading, i.e. *never changed*, not merely restored by the bridge's next cycle |
| `stealthy_creep` | Succeeds: the value drifts toward the attacker's target | Every write step rejected; the register never moves |

Two of these were verified against independent evidence rather than the script's own report, because a script can claim success when its request was silently rejected: the register value seen by the dashboard, and a same-source write-then-read pair in which the **write was rejected while an immediately following read from the same source succeeded**. (A note on that second observation: the earlier report describes Rule A as restricting writes only, and the test shows a read passing. The code as it now stands rejects reads from a non-allowlisted source as well; the report's statement reflects the version then tested, and Table 4.24 reflects the current code.)

### 4.17.3 The rule matrix (current code)

Every relevant combination was run through the gateway's decision function [Rec]:

**Table 4.24 — Rule-matrix results, `Gateway._evaluate`** (24 cases, 24 as designed)

| Group | Cases | Outcome |
|---|---|---|
| Switch OFF: any source, any of FC 1, 3, 5, 6, 15, 16, and a latched lockdown | 7 | All allowed. **OFF is a pure passthrough, including with lockdown latched** |
| Switch ON, non-allowlisted source, reads (FC 1, 3) | 2 | Rejected `unauthorized_source_rejected` |
| Switch ON, non-allowlisted source, writes (FC 5, 6, 15, 16) | 4 | Rejected `unauthorized_write_rejected` |
| Switch ON, allowlisted source, FC 1, 3, 5, 6 | 4 | Allowed |
| Switch ON + lockdown, allowlisted write | 1 | Rejected `lockdown_rejected` |
| Switch ON + lockdown, allowlisted read | 1 | Allowed (the operator keeps visibility) |
| Switch ON + lockdown, non-allowlisted read | 1 | Rejected by Rule A (Rule A precedes Rule L) |
| Replay: same connection repeats `(src, port, txn, PDU)` | 1 | `replay_rejected` |
| Replay: different transaction ID on the same connection | 1 | Allowed |
| Replay: first request on a fresh connection, txn ≠ 1, previously seen from another port | 1 | `replay_rejected` (the cross-connection rule) |
| Replay: first request on a fresh connection, txn = 1 | 1 | Allowed (legitimate pymodbus clients open with 1) |

**The lockdown controller** [Rec]: 10 cases, 10 as designed.

**Table 4.25 — Lockdown trigger tests, `LockdownController.consider`**

| Incident | Latches lockdown? |
|---|---|
| Stage 6 `fdia_voltage_mismatch`, confidence 1.0, gateway ON | Yes |
| Stage 6 `power_inconsistent`, confidence 1.0, gateway ON | Yes |
| Stage 6 `fdia_rpm_mismatch`, confidence 0.5, gateway ON | Yes |
| Stage 6 FDIA alert, gateway **OFF** | No (nothing latches while OFF) |
| Stage 6 FDIA alert, confidence 0.2 (< 0.3) | No |
| Stage 6 `state_mismatch_rpm` / `unexpected_transient` (sensor-glitch class) | No |
| Stage 4 `write_flood` only; Stage 5 replay only; Stage 7 `fdia_inject` only | No |

**End to end** [Rec: real `pymodbus` clients, live gateway, fake upstream on loopback, source deliberately not on the allowlist]:

- Switch OFF: `write_coil` from the untrusted source succeeded and **reached the upstream** (1 write seen).
- Switch ON: the same write returned a Modbus exception with code **10 (0x0A)**, equal to the gateway's reject code, and the upstream saw **0** new writes. A read from the same source was also rejected with code 10.
- Switch ON, allowlisted source: the write and a six-register read succeeded and returned the upstream's data.
- Switch ON with lockdown, allowlisted source: the write was rejected with code 10, and the read succeeded.

### 4.17.4 What the gateway costs: latency

**Table 4.26 — Added round-trip latency** [Rec: loopback, 3,000 sequential single-coil reads per row; a *lower bound*, since it excludes the WiFi hop and a real PLC's response time]

| Path | Median | 95th percentile | 99th percentile |
|---|---|---|---|
| Direct to the upstream | 0.146 ms | 0.248 ms | 0.333 ms |
| Through the gateway, switch OFF | 0.664 ms | 1.060 ms | 1.447 ms |
| Through the gateway, switch ON | 0.924 ms | 1.646 ms | 2.150 ms |

The gateway adds about **0.5 ms** (OFF) to **0.8 ms** (ON) per request at the median on loopback. The extra 0.26 ms with the switch ON is one state-file read plus the rule checks per request. Set against a WiFi round trip of typically several to tens of milliseconds and a poll interval of 100 ms, this is small, but it is a *loopback* figure with a Python proxy and one thread per client. A deployed proxy would need to be measured on its real path, under the write-flood's peak rate, which was not done.

### 4.17.5 What use revealed

The 2026-09-19 commits record four problems that appeared only in use and were fixed [Log]:

| Problem | Fix |
|---|---|
| A latched lockdown blocked writes even with the switch OFF, so no toggle could clear it | Lockdown is now checked *after* the switch; OFF is a passthrough, and switching OFF clears a latched lockdown |
| The dashboard button *flipped* the stored state, so a stale page, a second tab or another person's click turned the gateway the wrong way | The button now sets the state it displays |
| A rejection was indistinguishable from a PLC error (exception 0x01) | Distinct code 0x0A, recognised by the attack scripts, which print `BLOCKED BY SECURITY GATEWAY` |
| Toggling the dashboard on the wrong laptop silently affected nothing, and attackers dialled a different address | The dashboard shows the address of the gateway it controls (`ids_host:5502`), which the attack scripts also print |

The last item is a practical demonstration hazard rather than a software defect, and it is the origin of `ids.netfix`.

### 4.17.6 Limits, restated

The gateway's limits (Section 3.2.7.5) are the ones to remember when reading these results. It protects only traffic that reaches it, so the PLC's direct port remains reachable; Rule A is an IP allowlist, not authentication; the recorded before/after tests used a loopback source, and a fully networked repeat from the Kali laptop was recommended but is not in the record; and, as shown in Section 4.13.6, a **legitimate** motor start or stop can raise an FDIA-class alert at confidence 1.0 through the mirror-lag defect, which would latch the lockdown and block gateway-routed writes until cleared.

## 4.18 Attacks from the Kali laptop: what the network lets an IDS see

Most attack runs in the dataset were launched from the IDS laptop itself, a convenience that hides a serious limitation. The project's real threat model has the attacker on a *different* machine, and running the full suite from the actual Kali laptop, a VirtualBox virtual machine, exposed a deployment limit that is not a code defect.

### 4.18.1 What happened

[Log] The suite was run live from the Kali VM in two network configurations.

- **Under VirtualBox NAT** (the VM on a private 10.0.2.x network, translated to the VM host's real address), `recon_scan`, `replay` and the read/connection floods all appeared correctly in the sniffer's counts (`bad_addr_pkts`, `duplicate_pkts`, packet rate, TCP connections all rose as expected) and triggered the expected Stage 1, 4 and 5 alerts.
- **After switching the VM to bridged networking** (to allow SSH from the IDS laptop), the *same attacks with the same flags* produced **no signal at all** in any sniffer-derived feature. Attacks that do not depend on the sniffer, `fdia_inject`, `stealthy_creep`, `unauthorized_write` and `dos_write_flood` (which reach the detectors through the *poller* reading the PLC's state), kept working throughout.
- **Switching back to NAT did not reliably restore visibility**, with an identical configuration and inconsistent results on retry.

### 4.18.2 The explanation

The Kali VM's traffic to the PLC crosses GAT-Connect as ordinary WiFi client traffic, whether NAT'd through its host or bridged. **On WiFi, unicast frames exchanged between two stations are not delivered to a third station** listening on a different medium (the IDS laptop is on Ethernet) unless the access point mirrors the traffic to it, which neither the VM's network mode nor this software controls [Log]. A passive sniffer therefore sees only traffic that crosses its own adapter: the IDS laptop's own connections, and whatever the network happens to forward.

A controlled test isolated the cause: the identical `replay` attack, run **from the IDS laptop itself** mid-session, fired `replay_duplicate_pdu` immediately [Log]. The detection code is correct; only cross-host visibility is unreliable.

### 4.18.3 The recorded data confirm it

The recorded attack runs contain exactly this contrast between hosts. The two write attacks were run from both: two runs from the IDS laptop, ten from Kali.

**Table 4.27 — Write attacks: same-laptop versus Kali, sniffer-derived and state-derived signals** [Rec: frames and verdicts in the run windows]

| Run | Source | Real coil edges seen by the poller | Peak `write_rate` (writes/s, sniffer) | Peak `unknown_src_pkts` (sniffer) | Stage 4 `write_flood` | Stages that alerted |
|---|---|---|---|---|---|---|
| `dos_write_flood` (33) | IDS laptop | 14 | **7** | 0 | **Yes** | 4, 5, 6, 7 |
| `unauthorized_write` (32) | IDS laptop | 4 | 3 | 0 | No | 6, 7 |
| `dos_write_flood` ×5 (48, 50, 52, 54, 58) | **Kali** | 16–118 per run | **2** (the bridge's own baseline) | **0** | **No** | 5, 6, 7 (3, 5, 6, 7 in the long run) |
| `unauthorized_write` ×5 (46, 47, 49, 51, 53) | **Kali** | 2–10 per run | **2** | **0** | No | 6 (two runs); 5, 6, 7 (three runs) |

In every Kali run the plant was being cycled (tens to over a hundred real coil edges), yet **the sniffer counted no unauthorised source and no write rate above the baseline**, and Stage 4's write-flood check never fired. Stage 1, whose entire purpose is to flag a write from a non-allowlisted source, produced **zero alerts across all ten Kali runs**. What detected the attacks were stages fed by the *poller* (the coil edge, hence Stage 5's machine-speed-toggle and Stage 6) and the classifier that consumes them.

### 4.18.4 Consequences

- **Removal of three live attack scripts.** `recon_scan` and the read-flood and connection-flood modes of `dos_flood` depend entirely on the sniffer seeing an external host's traffic, cannot be live-tested from Kali on this network, and their repeated re-testing had consumed a great deal of session time for a result the network would not consistently give. They were removed on 2026-09-18. `dos_flood.py` implements only `write-flood`. **The Stage 1 and Stage 4 detector code and all historical labelled data for those three attacks were kept**, since they remain correct.
- **The distinction that matters for design.** Detection that depends on the *sniffer* is topology-dependent; detection that depends on the *poller and the physical sensors* is not.

**Table 4.28 — Which channel each stage's evidence depends on**

| Stage | Depends on | Visible for a remote WiFi attacker? |
|---|---|---|
| 1 Network policy | Sniffer | **No** (only if the traffic crosses the sniffer's adapter) |
| 2 Threshold, 3 Rate | Arduino sensors | Yes |
| 4 Availability | Poller (heartbeat) and sniffer (rates, connections) | Heartbeat: yes. Floods: **no** |
| 5 Sequence / replay | Sniffer (replay) and poller (edges) | Replay: **no**. Toggle speed: yes |
| 6 Physics | Poller and Arduino sensors and the mirror registers | **Yes** |
| 7 ML | All of the above | Partly |
| Gateway | Traffic addressed to it | Yes, *for traffic that goes through it* |

- **A limitation to write up, not a bug to hide.** A passive-sniffer IDS on a switched or wireless network without a mirrored (SPAN) port or a network tap cannot see traffic between two other hosts. This is well known in practice and is a real, evidenced finding here. It is also the strongest argument for the two components that do not share the limit: the physical-evidence stage and the inline gateway.

### 4.18.5 The SSH side-quest

[Log] An attempt to give the IDS laptop shell access to the Kali VM (so that an assistant could run attacks and verify them in one loop) worked once, using a dedicated key pair and bridged networking, and then began to fail: connections that had succeeded were refused at the TCP level, and the refusals persisted even to a raw socket that bypassed the SSH client. The pattern suggests adaptive network security on the college network reacting to repeated connections to a host running attack tooling. That is plausible and is not something to circumvent. The workflow fell back to the reliable path: the operator runs `attack/menu.py` on Kali and the results are verified against `data/ids.db` afterwards. The episode is mentioned for one reason: **an attack laptop on a shared campus network is itself observable to that network's defences**, and the testbed should be run with the institution's knowledge.

## 4.19 Consolidated results: every attack against every stage

### 4.19.1 Method

For each of the 73 labelled runs, the stage verdicts logged **live** in the run's window (from 0.5 s before the recorded start to 3 s after the end) were scanned for alerts. A run counts as *detected by a stage* if that stage raised any alert in the window. Two cautions govern the interpretation, and the second is important.

1. The verdicts are those the pipeline produced *at the time*, not a re-computation with today's code, so the table also reflects the pipeline versions in use on each day.
2. **A stage alerting in a window is not the same as detecting the attack.** Some alerts in an attack window are coincidences: the Stage 6 `state_mismatch_rpm` alerts in six `recon_scan` windows come from the latched-RPM sensor fault, not from the scan; the Stage 6 FDIA alerts in the `unauthorized_write` and `dos_write_flood` windows come from the mirror lag at the motor edges the writes caused (Section 4.13.6), not from any recognition of the writes as unauthorised. Table 4.29 therefore reports raw counts, and Table 4.30 separates the *credible* detections.

### 4.19.2 The raw table

**Table 4.29 — Runs in which each stage raised at least one alert** [Rec]

| Attack | Runs | S1 | S2 | S3 | S4 | S5 | S6 | S7 (any class) | Any of S1–S6 |
|---|---|---|---|---|---|---|---|---|---|
| `recon_scan` | 11 | **11** | 1 | 0 | 1 | 3 | 6* | 7 | 11 |
| `dos_read_flood` | 5 | 0 | 0 | 0 | **5** | 5 | 0 | 1 | 5 |
| `dos_conn_flood` | 5 | 0 | 0 | 0 | **5** | 4 | 0 | 1 | 5 |
| `replay` | 19 | 0 | 0 | 0 | 12 | **18** | 7* | 15 | 19 |
| `fdia_inject` | 17 | 0 | 0 | 0 | 15 | 1 | **16** | 6 | 17 |
| `stealthy_creep` | 4 | 0 | 0 | 0 | 4 | 0 | **4** | 0 | 4 |
| `unauthorized_write` | 6 | 0 | 0 | 0 | 0 | 3 | 6† | 4 | 6 |
| `dos_write_flood` | 6 | 0 | 0 | 1 | 1 | **6** | 6† | 6 | 6 |
| **All** | **73** | 11 | 1 | 1 | 43 | 40 | 45 | 40 | 73 |

\* coincident sensor-fault alerts (latched RPM); † mirror-lag artefacts at motor edges (Section 4.13.6). Bold marks the stage the design names as primary for that attack.

### 4.19.3 The credible detections

**Table 4.30 — Credible detection of each attack by its primary evidence** [Rec, with the reading given above]

| Attack | Primary stage (design) | Credible detection | Typical first alert (from run start) | Comment |
|---|---|---|---|---|
| `recon_scan` | 1 | **11 / 11** (all same-laptop) | within 1 s | Every run also raised out-of-range-address alerts. Invisible from Kali (Section 4.18) |
| `dos_read_flood` | 4 | **5 / 5** (same-laptop) | within 1 s | Also raises connection/poll flood |
| `dos_conn_flood` | 4 | **5 / 5** (same-laptop) | within 1 s | |
| `replay` | 5 | **18 / 19** (same-laptop) | median 0.11 s | The one miss is consistent with the documented blind spot (a replay not first on its connection); blind from Kali |
| `fdia_inject` | 6 | **16 / 17** | median 0.20 s (0.12–0.40) | The miss is inside the tolerance floor. Stage 4's write-flood also fired in 15 of these (Section 4.14.4) |
| `stealthy_creep` | 6 | **4 / 4** | 1.1–4.4 s | Latency set by the tolerance (Table 4.14). Stage 4 also fired on the write rate |
| `dos_write_flood` | 4 | **1 / 6** by Stage 4; **6 / 6** by Stage 5 (machine-speed toggle) | 0.8 s | Stage 4 only sees the same-laptop run; the Kali runs (5) are caught by the poller-based Stage 5 |
| `unauthorized_write` | 1 | **0 / 6** by Stage 1; **3 / 6** by Stage 5 | ≈ 1.7 s | Slow toggles (interval 3 s) exceed the 1.0 s operator gap and so evade Stage 5. **No physical stage can prove a write unauthorised**, because the plant does exactly what was commanded. The raw Stage 6 count is the lag artefact |

The picture is coherent and honest:

- **Volumetric and structural attacks** (scans, floods, replay) are detected reliably by the network stages, *when the sniffer can see them*, and quickly.
- **Value-corrupting attacks** (FDIA, creep) are detected by the physical stage, quickly, independent of the network path and the write rate, down to the tolerance.
- **The hard case is the authorised-looking command.** An `unauthorized_write` from a host the IDS cannot see, at a human pace, is not caught by Stage 1 (blind), Stage 4 (below the rate), Stage 5 (slower than 1 s) or Stage 6 (nothing physically inconsistent). Only the source-IP policy can catch it, and only where it can be applied: the **gateway's Rule A** is the sole component in the system that stops this attack, which is the case for the active-defense layer in one sentence.

### 4.19.4 The Stage 6 ablation: what the physics stage adds

The design document names "detection rate with Stage 6 disabled versus enabled" as the headline result. It can be reported, with the limits above:

**Table 4.31 — Effect of Stage 6 on run-level detection** [Rec]

| Attack | Runs detected by S1–S5 | Runs detected by S1–S6 | Change |
|---|---|---|---|
| `fdia_inject` | 15 | 17 | **+2** |
| `stealthy_creep` | 4 | 4 | 0 |
| `unauthorized_write` | 3 | 6 | +3 (mirror-lag artefact; not a genuine gain) |
| `recon_scan`, `replay`, floods | (unchanged) | (unchanged) | 0 apart from coincident alerts |

The headline is therefore **modest and qualified**. Stage 6 adds two genuine detections out of 73 runs (two `fdia_inject` runs in which Stage 4's write-flood check did not fire; the reason is not established); the rest of its raw contribution is artefactual. On these attack scripts, the network stages already saturate the labelled attack set. This is not evidence that the physics stage is unnecessary. It is evidence that **the attack scripts do not exercise the case the physics stage exists for**: an injection that is *quiet on the network*. The stage's fast, tolerance-limited detection of injected values (Table 4.13) shows it would catch that attacker, and its inability to be evaded except within its tolerance is a stronger and more precise statement than the raw counts. The quiet-attacker experiment that would turn this into a demonstrated headline (a slow write below Stage 4's ceiling, at several deviation magnitudes) is the highest-value experiment that remains.

### 4.19.5 Detection latency

Where the first alert can be attributed to the attack, detection is fast: 0.11 s for replays, 0.12–0.40 s for injections, 0.8 s for the write flood, 1.1–4.4 s for the creeps (tolerance-limited) and about 1.7 s for slow unauthorised writes when caught at all. The pipeline's own quantisation is one tick, 100 ms, and the sniffer's window is one second. (For the flood and scan runs the recorded first-alert times precede the recorded run start by up to about 0.45 s; the run row is probably stamped when the attack script enters its labelled block, after it has opened its first connections, so those alerts are early by construction, not clairvoyant [Inf].) The 1.7 s figure for slow unauthorised writes is the first alert of *any* stage in the window, which for these runs is a Stage 5 or Stage 6 alert following the toggles, not a recognition of the write as unauthorised.

## 4.20 Advantages of the system

Each of the following is supported by evidence in this chapter, and each is qualified where the evidence is weaker.

1. **Physical grounding.** The independent sensor channel gives a check the network cannot fake: the plant does not respond to a lie. It caught injected values in 0.12–0.40 s, a real "commanded on, no mains" event that no one staged, and the corruption of a single register through the electrical identity alone, with zero spurious `power_inconsistent` alerts in 8.3 hours (Sections 4.13.4, 4.14.3).
2. **Independence from network visibility.** Because Stage 6 reads the poller and the sensors, it works where the passive sniffer cannot (Section 4.18): the Kali runs were caught by state-derived stages although the sniffer saw nothing.
3. **Detection and enforcement together.** The same evidence that alerts can block: Rule A stops the attack no detector can (the authorised-looking command from a host on no list), Rule C stops replays, and Rule L turns a physics finding into a write freeze. The gateway adds about 0.5–0.8 ms on loopback.
4. **A three-valued verdict and per-stage logging.** Recording `ok`/`alert`/`skip` for every stage and tick exposed a stage that had been silently inert (Section 4.5, D3) and makes every table in this chapter reproducible after the fact.
5. **Honest, reproducible engineering.** Calibration thresholds cite their data; each defect found is recorded with its evidence; the analysis behind Chapters 4A–4C is a script that anyone can re-run.
6. **Low cost and replicability.** The whole testbed is a Raspberry Pi, an Arduino, a relay and a motor, with open-source software; it can be rebuilt in a teaching laboratory.
7. **A directly comparable before/after demonstration.** One switch shows the identical attack succeeding and failing.

Advantages that are *not* claimed: superiority to any commercial or published IDS (none was compared), performance at plant scale, or resistance to an attacker who attacks the IDS host.

## 4.21 Register of findings

The chapter's findings, collected so that none is lost. *Fixed* means corrected in the code; *Open* means reported but not changed.

**Table 4.32 — Findings register**

| ID | Finding | Evidence | Status |
|---|---|---|---|
| F-01 | Pipeline stopped only on Ctrl+C; crashes lost whole recordings | 4 of 9 early files unreadable | Fixed |
| F-02 | Long-lived Parquet writer lost everything on a hard kill | 5th file lost | Fixed (a complete file per 30 s) |
| F-03 | Stage 3 was silently inert (rates never computed) | Every frame `skip` | Fixed |
| F-04 | Sniffer swallowed capture failures | Npcap absent | Fixed |
| F-05 | Placeholder thresholds actively wrong (`rpm_max` 3000, `rpm_rate` 4000, heartbeat 30–70) | Alerted on every running frame / on jitter | Fixed (calibrated) |
| F-06 | Edge detection raced between two timers; 3 of 4 transitions lost | Recording compared with raw coil state | Fixed (edge in assembler) |
| F-07 | Replay key produced false alerts from poller/bridge/HMI; then missed cross-connection replays | Live observation | Fixed (per-connection + narrow cross-connection rule); residual blind spot documented |
| F-08 | Bridge wrote 10/s and tripped Stage 4; Stage 1 rejected FC 6/16 | Live | Fixed (one FC 16 write; policy extended) |
| F-09 | Spin-up grace 4.0 s too short (2 live false positives) | Live at 10 Hz | Fixed (6.0 s) |
| F-10 | Stage 6b alerted with no rate signal (15,000 false incidents) | Laptop with no Arduino | Fixed |
| F-11 | Stage 6b latches after an OFF command to a stopped motor | 331 s, 49 % of Stage 6 alert frames | **Open** |
| F-12 | PLC-reported copy lags 0.11–0.60 s at each edge; false FDIA alerts; would latch lockdown | 8 of 8 clean edges | **Open** |
| F-13 | Voltage floor 3.0 V above the lowest idle reading (2.92 V) | 185-frame episode | **Open** |
| F-14 | Heartbeat-rate check noisy at single-tick level (≈ 3.4 spurious alerts/h) | 28 out-of-band runs, 13 single ticks | **Open** |
| F-15 | Stage 3 RPM-rate ceiling very loose (derivative of a quantised staircase) | 30,000 RPM/s | **Open** (documented) |
| F-16 | Stage 4 write ceiling has only 2.5× margin over the bridge's baseline | Baseline 2/s vs 5/s | **Open** (documented) |
| F-17 | Stored frame labels always `normal`; datasets labelled by offline time join | Code reading | Fixed (in dataset builder) |
| F-18 | Zero-filling missing readings fabricated FDIA-like rows (accuracy 0.25) | Training regression | Fixed (rows dropped) |
| F-19 | Burst attacks labelled over quiet gaps | Normal recall fixed at 0.42 | Fixed (evidence gating) |
| F-20 | `unauthorized_write`/`dos_write_flood` have no separable signature; training on them hurt everything | Precision fell as volume rose | Mitigated (excluded) |
| F-21 | Live Stage 7 zero-fills missing features; `skip` stored as `ok=0` | False alerts 0.04 % → 0.28 % without sensors | **Open** (fix queued) |
| F-22 | `normal` recordings are not clean; no measured false-positive rate | Section 4.11 | **Open** |
| F-23 | Sniffer blind to cross-host WiFi traffic; Stage 1/4 never fire for Kali attacks | 10 Kali runs | Documented; scripts retired |
| F-24 | Gateway "OFF" still blocked with lockdown; toggle flipped instead of set | Use | Fixed |
| F-25 | Gateway is bypassable (direct PLC port), IP-based | Design | **Open** (documented) |
| F-26 | RPM scale uncertain (`SLOTS_PER_REV` vs two magnets); RPM latches after rapid switching | Measured 16,000–16,841 vs expected > 18,000 | **Open** |
| F-27 | No RC snubber, MOV or earth-fault detection built | Team confirmation 2026-09-16 | **Open** (hardware) |
| F-28 | Floating voltage node (2.9–10 V) when SSR open; no bleeder resistor | Recordings | **Open** (hardware) |
| F-29 | DHT11 half-value misreads (caught by Stage 3) | Rates of ±28 °C/s | Fixed by team (sensor side) |
| F-30 | Live Stage 7 false-alert rate 81 % on the earliest model | 09-17 | Fixed (retrained; shadow mode then live) |

## 4.22 Summary of Chapter 4

This chapter has taken the design of Chapter 3 through implementation, calibration, verification and evaluation. Its conclusions are in two groups.

**What works.** The independent-evidence architecture works: the physical stage detected every injection above its tolerance within 0.4 s (median 0.2 s), independent of the network path. The network stages detect volumetric and structural attacks quickly where they can see them. The gateway stops, by policy, the attacks that no detector can, at a sub-millisecond loopback cost, and its rule behaviour is fully reproducible without hardware. The classifier separates classes on a chronological hold-out, mainly by combining the other stages' evidence.

**What does not yet, and what is not shown.** There is no measured false-positive rate, because there is no clean recording. Two calibration defects, the edge-lag and the 6b latch, are open and one of them interacts with the lockdown. The claim that physical validation catches attacks the network stages miss is supported by the design and by the tolerance analysis but not by an experiment: the attack scripts were noisy enough for Stage 4 to catch them. Stage 7 adds classification, not coverage. And the passive sniffer is blind to remote WiFi attackers, which is the strongest reason for the two components that are not.

---
---

# CHAPTER 5
# CONCLUSION AND FUTURE SCOPE

## 5.1 Summary of the work

This project set out to answer a practical question: on a small, physically real Modbus TCP control loop, can a layered detection system distinguish legitimate control behaviour from realistic ICS attacks, using what a network observer can see together with an independent measurement of the physical process, and can that detection be turned into enforcement?

To answer it, the project built:

- a **real, unauthenticated SCADA target**: a Raspberry Pi 3B running OpenPLC v3, whose Modbus coil 0 switches a solid-state relay through a MOSFET driver to a 1 HP universal motor, with mains protection by RCCB and MCB, and the deliberate rule that nothing but a Modbus coil write may actuate the relay;
- an **independent sensing channel**: an Arduino Uno hub measuring motor-side voltage, current, temperature and speed, reaching the IDS laptop over a private USB-serial link that no network attacker can touch;
- a **seven-stage detection pipeline** at 10 Hz (network policy, thresholds, rate of change, availability, sequence and replay, physics validation, and a machine-learning classifier), fed by an active poller, a passive sniffer and the sensor collector, with every frame and verdict recorded;
- a **false-data-injection target**, a bridge mirroring the real readings onto PLC registers so that tampering with PLC-reported values is possible and detectable;
- an **active-defense gateway**, a Modbus proxy that blocks non-allowlisted sources, replayed requests and, after a physics alarm, all writes;
- **operator interfaces**, an IDS dashboard and an HMI, and a **library of attack scripts**;
- and a body of **recorded data, analysis and documentation**, including a candid record of what went wrong.

## 5.2 The objectives revisited

**Table 5.1 — Objectives and outcomes**

| Objective (Section 1.6.1) | Outcome | Caveat |
|---|---|---|
| 1. A real Modbus TCP target actuating real hardware | **Achieved**, confirmed end to end; relay only via a coil write | Snubber/MOV/earth-fault protection designed but not built (open risk) |
| 2. Independent process instrumentation | **Achieved**: four sensors on a private serial link | Two sensor anomalies open (RPM scale, floating voltage); PZEM abandoned, so no true power |
| 3. Multi-stage pipeline | **Achieved**: Stages 1–7 live | Stage 6d (thermal model) not built; Stage 1 lacks a unit-ID check |
| 4. Attack library incl. FDIA path | **Achieved**: five live scripts; three earlier attacks retained as data | Three live scripts retired after the network finding; physical desynchronisation only synthetic |
| 5. Calibrate and verify from real data | **Achieved for Stages 2–6** on the recordings and live | The recordings are not clean; no measured false-positive rate; two calibration defects open |
| 6. ML classifier over the stages' outputs | **Achieved**: macro-F1 0.91 on a chronological hold-out | Small same-testbed dataset; two classes excluded; adds classification, not coverage |
| 7. Dashboard, HMI, gateway | **Achieved** | Gateway is bypassable and IP-based; no formal load test |
| 8. Honest limitations | **Achieved**: Sections 4.11, 4.13.6, 4.18, 4.21 | – |

## 5.3 The research questions answered

**Table 5.2 — Answers to the questions of Section 1.5**

| Question | Answer, with the strength of the evidence |
|---|---|
| **RQ1.** Which attacks are caught by network stages alone, and which only with physical evidence? | Scans, floods and replays are caught by the network stages when visible. Value corruption is caught by the physical stage down to its tolerance. **The specific claim that only physics catches injection is not demonstrated**: the scripts wrote fast enough for Stage 4 to notice. The experiment that would show it was not run |
| **RQ2.** How much of FDIA does an independent channel recover? | All injections above the tolerance (16 of 17; the miss was inside it), in a median 0.20 s; the recovered margin equals the tolerance (10 V, 0.15 A, 300 RPM, 2.5 °C) |
| **RQ3.** How much does a learned classifier add? | Classification of the alert type, with macro-F1 0.91; **no additional coverage**. It depends mainly on the network stages' evidence; the physical inputs add FDIA precision |
| **RQ4.** What practical failure modes arise? | A long list (Table 4.32): silent inert stages, labelling and missing-data errors, timing races, mirror lag, sensor faults and network visibility. Labelling and missing-data handling changed accuracy far more than model choice |
| **RQ5.** Can detection become enforcement safely? | Yes for policy (source, replay) and with a physics-triggered write freeze. **Not yet safely** for the freeze in the presence of the mirror-lag defect, and not as a security boundary while the PLC's port is directly reachable |

## 5.4 Contributions

1. A reproducible, low-cost ICS security testbed with labelled captures and a documented wiring and register contract.
2. A controlled comparison of seven detection stages on identical hardware, with per-attack, per-stage results, and an analysis of what each result does and does not show.
3. A demonstration that the tolerance *is* the stealth margin of the physical check, with predicted and observed detection times in agreement.
4. An active-defense layer with a live before/after switch, hardware-free reproducible tests, and a measured overhead.
5. An empirical finding, from real attacks, that a passive sniffer on a wireless or switched network cannot see cross-host attacks, and that state-derived detection is unaffected.
6. A findings register (Table 4.32) recording thirty defects and limitations with evidence, which is itself a reusable checklist for anyone building a similar system.

## 5.5 Limitations

The limitations are collected here so a reader need not search for them.

1. **Scale.** One actuator, one protocol, one PLC. Results establish principle and relative detector behaviour, not plant-scale performance.
2. **No measured false-positive rate.** The recordings labelled normal are contaminated by test activity and sensor faults; the design's six to twelve hours of varied unattended operation do not exist. Sensor data cover 4.7 hours and running-motor data 5.4 minutes.
3. **Small same-testbed dataset.** Seventy-three short attack runs, a few sessions, one testbed. Hold-out scores do not measure generalisation to other days, motors or networks. The deployed model, on later data, showed lower attack-class scores on very few frames.
4. **Two attack classes cannot be learned or seen.** `unauthorized_write` and `dos_write_flood` have no separable signature in the recorded features; only the gateway's source policy stops the first.
5. **The stealth gap is not demonstrated.** The FDIA scripts write at 5–10 Hz and trip Stage 4. The slow-write attacker was not run, and the tolerance sweep of the design was not done.
6. **Two calibration defects are open** (the mirror lag at edges and the 6b latch), with a third (the voltage floor) and two noisy or loose checks (heartbeat rate, RPM rate).
7. **Passive sniffing depends on topology.** Stage 1 and the flood and replay evidence are invisible for a remote WiFi attacker.
8. **The gateway is not a security boundary.** The PLC's port stays reachable; Rule A is IP-based; its overhead was measured only on loopback; the recorded before/after tests used a loopback stand-in.
9. **The IDS is not defended.** No attacker against the IDS host was considered (cf. TRITON).
10. **Physical unknowns.** The RPM scale (`SLOTS_PER_REV` against two magnets) is unresolved; the unloaded motor only; no snubber, MOV or earth-fault detection; a floating voltage node.
11. **Stage 6d, the unit-ID check, IEC 104 and the physical-desynchronisation attack are not implemented or not tested live.**

## 5.6 Future scope

Items are ordered by value for effort. The first group corrects what is known to be wrong, and the second closes the largest gaps in evidence.

**Table 5.3 — Prioritised future work**

| Priority | Item | Why |
|---|---|---|
| **A. Corrections (small changes)** | | |
| A1 | Add a post-edge settling grace (≈ 1 s) to the 6e voltage, current and temperature comparisons, or compare against a lag-tolerant window | Removes the false alarm burst at every motor edge and the lockdown-latch hazard (F-12) |
| A2 | Apply 6b's `no_transient_after_command` to an OFF edge only if the motor was running | Removes the 331 s latch (F-11) |
| A3 | Lower the voltage floor to about 1 V or drop it; add a bleeder resistor | F-13, F-28 |
| A4 | Require the heartbeat-rate condition to persist for a few ticks, or use a longer window | F-14 |
| A5 | Make live Stage 7 skip when a core reading is missing; make `skip` a distinct stored state | F-21 |
| A6 | Correct the stale comments (Stage 7 "shadow", "registers not deployed") and deploy `scada_target.st` to the Pi | Documentation correctness |
| **B. Evidence** | | |
| B1 | Record **6–12 hours of varied, unattended, logged normal operation** with the software frozen, including many start/stop cycles at human intervals | The only way to measure false alarms per stage per hour (F-22); the most valuable single dataset |
| B2 | Run the **quiet FDIA attacker**: writes below Stage 4's ceiling at several deviation magnitudes; report detection versus magnitude for each stage | The design's stealth-margin sweep and the demonstrated stealth gap |
| B3 | Repeat the attacks **from the Kali laptop with a mirrored (SPAN) port** or a network tap on the IDS laptop's segment | Restores sniffer visibility; measures Stage 1/4/5 on remote attackers |
| B4 | Record more days, sessions and motor conditions; evaluate by **leave-one-session-out** rather than a within-session chronological split | Real generalisation; an honest comparison of Stage 7 with the rules |
| B5 | Repeat the gateway before/after from the Kali laptop; load-test it at the write-flood's peak rate on the real path | Physical-network evidence and real overhead |
| B6 | Sweep the FDIA tolerances against several corruption magnitudes and re-tune | The tolerances are design estimates |
| **C. Detection** | | |
| C1 | Build Stage 6d, the thermal model, from a longer recording | Completes the design |
| C2 | Add the Modbus unit-ID check to Stage 1 | Completes the design |
| C3 | Test the physical-desynchronisation attack (hand-spun shaft while off; blocked shaft while on) with the operator present | Only synthetic today |
| C4 | Resolve the RPM scale with a tachometer or strobe and set `SLOTS_PER_REV`; harden the ISR debounce against switching EMI | F-26 |
| C5 | Add a CUSUM-style residual detector as a comparison for the tolerance test | Urbina et al. |
| C6 | Persistence and fusion tuning: require corroboration before lockdown | Reduces the cost of a false FDIA alert |
| **D. Deployment** | | |
| D1 | Place the gateway **inline** (or firewall the PLC's port to the gateway only); add per-connection authentication instead of an IP list | Makes it a security boundary (F-25) |
| D2 | Extend the protocol scope: IEC 60870-5-104 Type 45 (C_SC_NA_1) with a separate outstation (for example lib60870) bridged to coil 0 | The originally scoped second protocol |
| D3 | Give the Pi a static address or DHCP reservation and hostname `scada-plc` | Removes the main source of address drift |
| D4 | Add hardware protection: RC snubber or MOV across the SSR; earth-fault detection | F-27 |
| D5 | Protect the IDS itself; add redundant sensors | Adversary against the monitor |
| D6 | Repeat on a multi-actuator process or a second controller | Scale |
| D7 | Bring the CDAC PUSPAC V2 kit back as a parallel platform once its cards are replaced | Secondary path |

## 5.7 Concluding remarks

The project's strongest results are structural. Placing at least one measurement channel out of the attacker's reach makes a class of attack detectable that network inspection cannot see, and the evidence supports this where it could be tested: injected values were caught within 0.4 s (median 0.2 s), and the detection margin was predictable from the tolerances. Turning detection into enforcement is practical at sub-millisecond cost, and the one attack no detector can prove, the authorised-looking command, is stopped by a source policy at the gateway.

Its weakest results are the ones that most need a better experiment, not a better model: no clean false-positive baseline, no demonstration that the network stages miss a quiet injection, and no test from a remote attacker with visible traffic. The work also leaves a long list of specific, checked defects, some fixed and some open; recording them faithfully has been as much a part of the result as the detectors themselves. The most reliable lessons of the project are procedural: that derived events must be computed in one place on one clock, that a stage that returns `skip` is not a stage that returns `ok`, that missing data must never be replaced by zero, that a label is a claim that needs evidence, and that "verified" always needs the name of the data it was verified on.

---
*End of Part 6. Estimated length: about 19–21 pages at 12 pt, 1.5 spacing, including 17 tables. Cumulative estimate for Parts 1–6: about 105–115 pages before the appendix and references (Part 7), i.e. well over the 50-page target; see the note in the reply about trimming.*
