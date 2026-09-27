<!--
REPORT CONTENT - PART 4 of 7: Chapter 4A -- Implementation and result analysis, first half
(plant characterisation, collectors, data-pipeline defects, Stages 1-5, the edge-detection fix, and a replay audit of all recorded non-attack data)
Evidence tags used in tables:  [Rec] = reproducible from recorded data by reports/analysis/chapter4_analysis.py (run 2026-09-26);
[Log] = from the project's development record (CLAUDE.md, code comments, commit history), not re-run for this report;
[Inf] = the author's inference, not a measurement.
Figures 4.1-4.3 already exist as PNGs in reports/figures/. Figure/table numbers are chapter-local; renumbered globally at assembly.
-->

# CHAPTER 4
# IMPLEMENTATION AND RESULT ANALYSIS

## 4.1 Approach, conventions and what "verified" means

Chapter 3 described the system as designed. This chapter describes how each part was built, calibrated and tested, what the tests found, and what was changed as a result. It is split across two halves of the work: the plant characterisation, collectors and Stages 1–5 (this part), and Stage 6, the false-data-injection bridge, Stage 7, the active-defense demonstrations and the attack-laptop findings (the remainder).

**The three verification tiers.** Every detection stage was checked in the same order (Section 1.6.2):

| Tier | What it uses | What it can establish | What it cannot |
|---|---|---|---|
| **T1 Synthetic** | Hand-built frames or crafted packets | The *logic* does what it was designed to do (fires on the target case, stays quiet on the legitimate look-alike) | Whether real data ever presents the case |
| **T2 Recorded replay** | Frames recorded from the real plant, re-run through the detector | Consistency with real, already-settled behaviour; a first false-positive check | Behaviour that only appears live (timing, races, interaction between components) |
| **T3 Live** | The running plant, real motor cycles, real injected attacks, read from the logged per-frame verdicts | End-to-end behaviour, including defects the first two tiers hide | Statistical confidence: each live test is a handful of events |

**Evidence tags.** Because this chapter mixes fresh analysis with results recorded during development, each quantitative claim is tagged where it matters: **[Rec]** for figures reproducible from the recorded data with the script `reports/analysis/chapter4_analysis.py` (run for this report), **[Log]** for results taken from the project's own development record, and **[Inf]** for an inference, meaning a plausible explanation that was not tested. The distinction is kept because some conclusions drawn during development (for example the initial "zero false positives") turned out to depend on which data were examined, as Section 4.11 shows.

## 4.2 Development timeline

The repository history shows the order in which the system was built. (Commit dates are the repository's; several days of work were committed together.)

**Table 4.1 — Development timeline** [Log: Git history]

| Date | Milestone |
|---|---|
| 2026-08-15 | Repository created |
| 2026-09-03 | OpenPLC baseline target program and PLC configuration committed; detection-pipeline design and rationale documents written; repository scaffold, configuration, storage and pipeline backbone ("section A") |
| 2026-09-15 | HMI control dashboard; Arduino collector, sniffer and first attack scripts ("section B"); sniffer adapter corrected to Ethernet |
| 2026-09-16 | Stage 4 (availability), Stages 2 and 3, IDS dashboard; project name dropped from code and docs; documentation corrected for the unbuilt snubber |
| 2026-09-17 | Dashboard redesign; sniffer live-capture verified on the real IDS laptop; Stages 2/3/4 calibrated from recordings; Stage 5, Stage 6 (6a/6b), the FDIA bridge and Stage 6c/6e built and live-verified; edge detection moved to the assembler |
| 2026-09-18 | Stage 7 trained and labelled datasets built; Kali attack runs; attack menu; Security Gateway and lockdown; Kali networking finding; Stage 7 taken out of shadow mode |
| 2026-09-19 | Replay detection reworked (per-connection key, then cross-connection restored); Stage 6 fixed for missing sensors; dashboard alert hold; gateway toggle semantics; `ids.netfix` |

The whole implementation phase, from first collector to the final commit, took **five calendar days of intensive work** (2026-09-15 to 2026-09-19) after an earlier design-and-scaffold day on 2026-09-03. This bears on the interpretation of the dataset: it was recorded during that period, in the same sessions in which the software was being written and repaired (Section 4.11).

## 4.3 Characterising the plant

Every threshold in the physical stages is a statement about how this particular motor and sensor set behave, so the first analytical task was to characterise them from recordings.

### 4.3.1 What was recorded

The frame store holds every 10 Hz frame the pipeline produced. Frames recorded in the `normal` folder, less the frames that fall inside any labelled attack run (with a margin of 2 s before and 15 s after each run), are called here the **non-attack recordings**. Their extent, by date:

**Table 4.2 — Coverage of the non-attack recordings** [Rec]

| Date (2026) | Frames | Duration | With Arduino sensors | With PLC-mirror registers | Motor running (with sensors) | Coil edges |
|---|---|---|---|---|---|---|
| 09-15 | 3,234 | 0.09 h | 0.07 h | none (bridge not built) | 0 s | 0 |
| 09-17 | 17,273 | 0.48 h | 0.44 h | 0.09 h | 228 s | 8 |
| 09-18 | 157,066 | 4.36 h | 4.03 h | 4.20 h | 54 s | 94 |
| 09-19 | 122,206 | 3.39 h | 0.15 h | 3.39 h | 44 s | 69 |
| **Total** | **299,779** | **8.33 h** | **4.69 h** | **7.68 h** | **326 s (5.4 min)** | **171** |

Three observations shape everything that follows.

1. **Sensor data cover 4.7 hours, and running-motor data cover 5.4 minutes.** The motor was started only in short, deliberate cycles (with the operator's go-ahead), so almost all the recorded time is the idle plant. The physical envelope of the *running* motor therefore rests on a small number of cycles: 171 recorded coil edges, of which only a few have complete, clean sensor coverage on both sides.
2. **On 09-19 the Arduino was on another laptop for most of the day**, so the physical stages had little to evaluate (0.15 h of sensor data against 3.39 h of frames). This is the situation the "unknown is not zero" convention exists for, and it exposed a defect described in Section 4.5.
3. **Five Parquet files remain unreadable.** They are footerless files left by the early process crashes (Section 4.5). The dataset loader skips them and reports the count. They amount to a small fraction of the data.

### 4.3.2 The operating envelope

**Table 4.3 — Measured behaviour in the two plant states** [Rec] (`idle` = every frame with coil 0 commanded off; `running` = every frame commanded on, *including* start-up transients, so its tails are wider than the settled state. Figure 4.3 restricts "running" to frames more than 8 s after the edge)

| Quantity | Idle: median (1st–99th percentile) | Running: median (1st–99th percentile) | Note |
|---|---|---|---|
| Motor-side voltage | 7.28 V (4.18–7.52) | 229.9 V (3.6–238.8) | The idle value is the floating node of Section 3.2.4.2. The running 1st percentile of 3.6 V is frames where the motor was commanded on but had no mains |
| Current | 0.060 A (0.060–0.070) | 0.770 A (0.06–1.99) | The idle reading sits at the resolution floor of the sensor and ADC |
| RPM (as reported) | 0 (0–7,733) | 16,101 (0–16,827) | The idle upper tail is the latched-RPM fault and coast-down frames |
| Temperature | 29.4 °C (26.9–36.1) | 31.1 °C (15.1–35.0) | The running 1st percentile of 15.1 °C is the DHT11 half-value misread |
| Heartbeat rate | 51.1/s (42.1–58.4) | 51.3/s (42.1–59.0) | Nominal 50/s |
| Poll rate (reads/s) | 18 (0–18) | 18 (0–19) | Poller 10 Hz × 2 reads, plus HMI |
| Packet rate | 50/s (0–51) | 45/s (0–54) | All Modbus/TCP packets, both directions |
| Concurrent TCP connections | 4 (0–4) | 2 (0–4) | Poller, bridge, HMI and the sniffer's own view |
| Write rate (writes/s) | 2 (0–2) | 0 (0–2) | **The bridge's own 2 writes/s** |

The last row matters for Stage 4: the baseline write rate is not zero. It is **two per second**, because the FDIA bridge writes the mirror registers at 2 Hz. When Stage 4's write-flood ceiling was first chosen (5 per second) no bridge existed and the baseline was zero; the margin is now 2.5×, not "infinite".

> **[Figure 4.3]** `reports/figures/fig4_3_envelope.png` — Histograms of current, voltage and temperature for the idle and running states (log scale). The idle current is a spike at 0.06 A; the running current is a spike at 0.77 A; the sparse points between are frames inside a start or stop transient. The idle voltage is concentrated near 7 V and the running voltage near 230 V.

### 4.3.3 Start and stop transients

Stage 6's grace periods depend on how long the motor takes to respond. From the recordings, the start and stop events that had full sensor coverage, a clean baseline before the edge, and no other edge within the window, were isolated: **4 starts and 7 stops**.

> **[Figure 4.1]** `reports/figures/fig4_1_transients.png` — RPM and current for the recorded starts (left) and stops (right), aligned on the recorded coil edge. Dotted red lines are the Stage 6 "on" thresholds (1000 RPM, 0.3 A).

**Table 4.4 — Start and stop transients** [Rec]

| Measure | Value | n |
|---|---|---|
| **Start**: time until current exceeds 0.3 A | 0.11–0.60 s (median 0.12 s) | 4 |
| Start: peak (inrush) current | 1.99–2.15 A (median 2.05 A) | 4 |
| Start: steady current | 0.76–0.78 A | 4 |
| Start: time until RPM exceeds 1000 | 1.31–2.29 s (median 1.64 s) | 4 |
| Start: time until RPM reaches 90 % of its final value | 3.01–3.73 s (median 3.48 s) | 4 |
| Start: final reported RPM | 13,071–16,732 | 4 |
| **Stop**: time until current falls below 0.3 A | 0.49–0.94 s (median 0.71 s) | 7 |
| Stop: time until RPM falls below 1000 | 7.78–8.32 s in five stops from ≈ 16,700 RPM; 2.6–2.9 s in two stops from ≈ 12,300–13,100 | 7 |

Four things are worth drawing out.

**The electrical response is fast and the mechanical one is slow, and asymmetric.** Current is established in about a tenth of a second and gone in under a second, whereas RPM takes 1.3–2.3 s to pass 1000 on a start, and about 8 s to fall below 1000 on a stop from full speed. This asymmetry is the reason Stage 6 uses a separate grace period for each signal and each direction (Section 3.2.6.5), rather than one blanket value.

**The inrush is about 2 A at 10 Hz sampling**, against the ≈ 1.2 A running and ≈ 2.9 A inrush recorded in early bench notes. The steady running current in the recordings is 0.77 A, not 1.2 A. Either the early figures were taken under different conditions or the 10 Hz sampling clips the true peak; the threshold `current_a_max = 5.0` remains a placeholder above the largest value seen (2.29 A).

**The reported RPM is a staircase.** The steps in Figure 4.1 come from the sketch's measurement: pulses counted over one-second windows and median-filtered over the last three windows, updating roughly once per second. The reported speed is therefore a delayed, quantised view of the true speed. This matters for rate-of-change detection (Section 4.7).

**The recorded response begins slightly after the recorded edge.** Current crosses 0.3 A between 0.11 and 0.60 s *after* the pipeline recorded the coil edge, although physically the relay acts before the poller can see the coil change. The difference is the *sensor path latency*: the Arduino's voltage/current RMS window is about 200 ms wide and the line is emitted about five times a second, so a sensor reading is up to a few tenths of a second older than its timestamp suggests [Inf]. The 1.5 s current grace period comfortably covers it.

With so few cycles, these figures characterise the plant; they do not bound it. The two stops from about 12,300–13,100 RPM coasting to rest in under 3 s, against 8 s from 16,700 RPM, is a difference the data cannot explain [Inf: different bearing or load conditions in the runs].

### 4.3.4 The network baseline

> **[Figure 4.2]** `reports/figures/fig4_2_rates.png` — Left: histogram of the heartbeat rate seen by the poller (log scale). The centre is at the nominal 50/s; the tails are jitter. Right: histograms of packet rate and poll rate against the `poll_rate_max` ceiling of 55.

The heartbeat rate seen at the IDS has a median of 51.1/s, 1st–99th percentile 42–58/s, but a long tail (0.1th–99.9th percentile 33.7–73.8; extremes 18 and 169). The PLC itself scans at a fixed 50 Hz; the spread comes from the *poller's* timing: the rate is computed from two successive reads and the interval between reads jitters with WiFi and operating-system scheduling. This is why the heartbeat check is noisy at the level of a single tick (Section 4.11).

## 4.4 The collectors: implementation and verification

**Poller.** Verified against the real PLC: the heartbeat increments at about 50 per second, matching the 20 ms scan [Log], and coil 0 reads correctly. The recorded median (51.1/s) confirms it [Rec]. The fallback to a heartbeat-only read when the mirror block is unreadable was added after recognising that a Pi still running the older program would otherwise silently lose coil and liveness reporting along with the new fields.

**Arduino collector.** Verified live on the real hardware: all four sensor fields parsed correctly; voltage near 7 V floating with the SSR open (matching the documented quirk); current about 0.06 A idle; a stable, drifting temperature; and RPM settling to 0.0 once the sketch's warm-up of about 4–5 s completes (the DHT11 gating plus the three-second RPM median). RPM is briefly `None` after every reconnection because opening the serial port resets the Arduino. In a 16-second full-pipeline run, 46 warm-up frames were followed by 115 stable ones, written to Parquet with correct types [Log].

**Sniffer.** The sniffer's development shows why "verified" needs a tier attached.

- *T1.* The classifier was unit-tested against synthetic packets covering all eight cases: valid read, valid write, unauthorised source, wrong address, bad function code, malformed, discrete-input with no target, and a duplicate. All were classified correctly [Log].
- *A silent-failure defect was found here.* On the development laptop, Npcap did not work (`winpcap is not installed`). scapy's `AsyncSniffer` runs capture on its own thread and swallows the failure into an `.exception` attribute instead of raising it, so the collector would have reported **zero violations forever** while capturing nothing. The collector now checks that attribute every tick and re-raises, so the base class's retry-with-backoff engages and the fault is visible [Log].
- *T3.* On 2026-09-17, on the real IDS laptop (adapter "Ethernet"), `AsyncSniffer` captured real Modbus/TCP traffic to the PLC. A live mixture of a legitimate poll, a legitimate allowlisted write, and two policy-violating requests (an FC 2 `read_discrete_inputs` and an out-of-range holding-register read, both counted as `bad_addr_pkts`) was classified correctly, and confirmed all the way through Stage 1 returning the expected alert [Log].
- *An earlier configuration error* is recorded for completeness: the sniffer was initially pointed at the WiFi adapter while the laptop routed PLC traffic through Ethernet. Fixing it was the origin of the routing check now automated in `ids.netfix` (Section 3.2.5).

## 4.5 Defects in the data pipeline, found and fixed

Building the recording path produced a run of defects whose common feature is that **none was visible without inspecting the recorded output**. They are collected in Table 4.5 because they form the largest single lesson of the implementation phase: a pipeline that runs without error can still be producing wrong or missing data.

**Table 4.5 — Data-pipeline defects** [Log unless noted]

| # | Defect | How it was found | Effect | Fix |
|---|---|---|---|---|
| D1 | `ids/run.py` stopped the pipeline (closing the Parquet writer and writing its footer) only on Ctrl+C | 4 of 9 early recordings were unreadable | Any crash or kill lost the whole buffered session | `finally:` clause stops the pipeline on every exit path |
| D2 | A single long-lived `ParquetWriter` spanned up to an hour | A 5th recording lost to a manual process kill, which no in-process fix could have prevented | Worst-case loss = everything since the writer opened | Every flush now writes a complete, independently closed file; verified by simulating a kill mid-buffer. Worst case is now the last 30 s |
| D3 | `rpm_rate` and `temp_rate` were declared in the frame and checked by Stage 3, but **nothing computed them** | Discovered while calibrating Stage 3: it returned `skip` for every frame | Stage 3 had silently done nothing since it was "built" | The Arduino collector now computes both from consecutive valid readings |
| D4 | Parquet schema inferred from the first batch | Writer crash when a column that had been all-`None` first received a value | Recording aborted | Schema fixed from the `FeatureFrame` dataclass's type hints |
| D5 | Stage 6b alerted "no movement after command" whenever `rpm_rate` was `None` | 15,000+ false incidents recorded on a laptop with no Arduino attached | The incident log was drowned in noise | Stage 6b evaluates only if a rate exists; fixed 2026-09-19 |
| D6 | Sniffer swallowed capture failures (Section 4.4) | Reading the library's behaviour, after the Npcap failure | Silent zero-violation reporting | Exception re-raised and retried |
| D7 | Every Stage 1 alert type was defined without the bridge's FC 6/16 writes in mind | The bridge started and flooded Stage 1 immediately | Storm of `disallowed_function_code` incidents | Policy extended (Part B) |
| D8 | 5 Parquet files remain unreadable in the dataset [Rec] | Loader report | Small data loss | Skipped by the loader; not recoverable |

D3 deserves emphasis because it is a case of *a detector that appeared to work*. Stage 3 ran on every frame, returned a valid verdict on every frame, and the pipeline reported no errors, but the verdict was always `skip`, because the field it read was never populated. The three-valued verdict (`ok`/`alert`/`skip`) is what made it visible: a two-valued design would have reported "OK".

## 4.6 Stage 1: network policy

**Implementation.** The policy (Table 3.8) lives in the sniffer; the detector raises an alert if any violation counter is non-zero in the window.

**Verification.**

- *T1.* Eight synthetic cases (Section 4.4).
- *T3.* The live mixture of legitimate and violating requests on the real laptop, confirmed through to the alert verdict (Section 4.4).
- *T3, later.* Further live tests, driven by the attack scripts, exercised the `unknown_src` and `bad_addr` paths against the real PLC.

**What Stage 1 cannot do.** It cannot see a legitimate-looking write from an allowlisted source, and it cannot see traffic that does not cross the sniffer's adapter. The second limitation is not a defect in the stage; it is the subject of the attack-laptop finding in Part B. It also does not check the Modbus unit ID.

**A structural weakness worth stating.** The sniffer treats each TCP segment as one Modbus frame. A segment carrying two pipelined requests, or a request split across two segments, would fail the length check and be counted `malformed`, and Section 4.11 shows eight `malformed_pdu` episodes in the recordings that no Modbus client library should have produced.

## 4.7 Stages 2 and 3: calibration from data

Stages 2 and 3 were originally written with placeholder bounds. The calibration replaced them with values taken from the recordings, and two of the placeholders turned out to be actively wrong.

**Table 4.6 — Calibration of Stages 2 and 3** [Log for the original calibration; Rec where marked]

| Parameter | Placeholder | Calibrated | Evidence and consequence |
|---|---|---|---|
| `rpm_max` | 3,000 | **20,000** | Real running RPM was 16,000–16,841 in every recording. **The placeholder alerted on every legitimate running frame**, which the calibration record calls the most consequential single fix |
| `rpm_rate_max_per_s` | 4,000 | **30,000** | Observed real transients −7,343 to +23,521 RPM/s; with Stage 3 actually wired up (D3), the placeholder would have flagged every legitimate start |
| `temp_c` range | (15–45) | **15–45** unchanged | Idle 26.9–36.8 °C; running plateau 33.5–35 °C |
| `temp_rate_max_per_s` | 5 | **4** | Real running data: 1st–99th percentile −0.3 to +0.2 °C/s. Left tight on purpose (below) |
| `voltage_v` | (—) | **3.0–260 V** | Idle floor 3.41 V at calibration; running 227–241 V |
| `current_a_max` | 5.0 | **5.0** (unchanged) | Running current 0.76–0.77 A; largest value ever seen 2.29 A. No true inrush was confirmed, so it was not tightened |

**Why the RPM-rate ceiling is so loose.** A ceiling of 30,000 RPM/s is more than 1.8 times the *full running speed per second*. It is that large because of how the rate is computed. The collector takes the difference between two consecutive Arduino lines, which arrive about 0.2 s apart, but the reported RPM changes only about once per second (the staircase of Figure 4.1). A single step of a few thousand RPM therefore appears as a change over 0.2 s, inflating the derived rate roughly five-fold [Inf]. The consequence is that Stage 3 cannot catch a sudden RPM spoof smaller than roughly that ceiling. That is an honest weakness of the stage as built: at this ceiling, its value for RPM is low, and the RPM checks that matter are Stage 6's.

**The DHT11 half-value misread, found by Stage 3.** Running-state data contained a handful of ticks where `temp_c` read *exactly half* the true value (17.0 instead of 34.0) for three to five consecutive ticks before snapping back, producing rates of ±28 °C/s. This is a classic single-bit corruption in the DHT11's one-wire read. It lies inside the sketch's 0–50 °C validity gate, so the gate did not reject it; **only a rate-of-change check can catch a plausible-but-corrupted value.** The `temp_rate` ceiling was therefore left tight deliberately: flagging this *is* correct behaviour. The team confirmed later on 2026-09-17 that the sensor read correctly after a sketch/hardware-side fix. The recordings still contain the earlier episodes, and Section 4.11 shows them.

**A calibration miss found later.** The voltage floor of 3.0 V was set from calibration recordings whose lowest idle reading was 3.41 V. Across all recordings, the idle floating-node reading reaches **2.92 V**, and 185 frames in one 34-second episode on 09-19 fall below the floor and alert [Rec]. The floating node's level is not stable between sessions (idle medians of about 7 V in later sessions against 3.4–6.1 V at calibration), which follows from the bleeder resistor never having been fitted (Section 3.2.4.2). The floor needs lowering to about 1 V or removing; it is a threshold calibrated from too little variety of idle data.

## 4.8 Stage 4: availability

**Calibration.** The original bounds were placeholders; the calibration replaced them:

**Table 4.7 — Calibration of Stage 4** [Log; heartbeat and poll statistics re-derived in Rec]

| Parameter | Placeholder | Calibrated | Evidence |
|---|---|---|---|
| Heartbeat rate band | 30–70 /s | **20–90 /s** | At calibration the real rate ranged 32.9–80.2/s; the old ceiling of 70 was already below an observed value, so Stage 4 would have false-alarmed on ordinary jitter |
| `poll_rate_max_per_s` | (blanket) | **55** | Calibration peak 37/s; full recordings: 18/s typical, maximum 36 [Rec] |
| `tcp_conns_max` | (blanket) | **6** | Calibration peak 4; full recordings: 4 typical, 6–8 occasionally |
| `tcp_syn_rate_max_per_s` | 20 | **10** | Calibration peak 3/s; full recordings: 1/s. The old ceiling was 6–7 times the real peak, so a SYN flood needed to clear a much lower bar after the change |
| `write_rate_max_per_s` | 5 | **5** (placeholder) | Calibration had **zero** writes. The bridge has since made the baseline 2/s (Table 4.3) |
| `heartbeat_frozen_after_s` | — | **1.0** | Frozen = unchanged for 1 s (50 scans) |

**A design point on the write-rate ceiling.** With a baseline of two writes per second and a ceiling of five, an attacker writing at up to three additional writes per second stays under Stage 4's write-rate ceiling. Such a slow stream is caught, if at all, by Stage 5's machine-speed-toggle check (edges closer than 1 s) and by Stage 6. Stage 4 detects *floods*; it is not a general rate limiter.

**Why the write-flood ceiling could not be calibrated.** A ceiling for "too many writes" needs recordings that contain legitimate writes at a range of human-plausible rates. The calibration recordings contained none, because the SSR was never toggled in them, so five per second is a design estimate that the attack script's own cap (five per second) was chosen to meet.

## 4.9 Stage 5: sequence and replay

### 4.9.1 Building it, and how it went wrong three times

Stage 5's replay check took three designs, each corrected by evidence.

**Design 1 (2026-09-17): key on `(source, transaction ID, payload)`.** The rationale was sound: pymodbus increments the transaction ID on every call, so an identical (ID, payload) pair from one source within 60 seconds cannot come from a real client. It was T1- and T3-tested: the author crafted a raw Modbus read request with a fixed transaction ID and sent identical bytes twice over one TCP connection. The result was one legitimate poll plus one `duplicate_pkts`, and Stage 5's `replay_duplicate_pdu` alert [Log].

**The defect (found 2026-09-19).** The design assumed one client per source address. Three separate clients on the IDS laptop (the poller, the FDIA bridge and the HMI) each hold their own long-lived TCP connection and each count transaction IDs from 1. Their requests legitimately repeat `(source, transaction ID, payload)` across connections. The result was **false replay alerts from legitimate traffic**.

**Design 2 (2026-09-19): key on the TCP connection,** `(source, source port, transaction ID)`. This removed the false positives. It also removed the detection of the project's own replay attack, `attack/replay.py`, which resends captured requests over **fresh connections**, so each replay has a new source port and never repeats the key.

**Design 3 (2026-09-19): add a narrow cross-connection rule.** A repeat is also a replay if it is the **first request on a newly-seen connection** (its SYN was observed), its transaction ID is not 1 (legitimate pymodbus clients open with 1), and the previous sighting came from a different port. The same logic was placed in the gateway's Rule C. A retransmit filter (skipping a segment whose TCP sequence number was already counted) was added at the same time, because a TCP retransmission, or a segment captured twice, is not a replay.

**The residual blind spot.** A replay that is *not* the first request on its connection and uses a new port is invisible to Stage 5. This trade-off was accepted and documented.

### 4.9.2 The machine-speed toggle check

The second check flags coil-0 edges closer together than `min_operator_gap_s` (1.0 s). It is verified **synthetically only**: the two early running-state recordings contained single on/off writes, not the rapid double-toggle needed to exercise it for real [Log]. The 1.0 s value is a design estimate; there was no recorded human click-to-click timing to calibrate from.

The check does fire in the later recordings: eight `machine_speed_toggle` episodes (Section 4.11), consistent with rapid manual or scripted toggling during testing. Whether each was a deliberate test cannot be confirmed from the data.

### 4.9.3 What Stage 5 depends on

Both checks depend on inputs produced elsewhere: the replay check on the sniffer (so it inherits the sniffer's topology limits), and the toggle check on `coil0_edge`, whose correctness is the subject of the next section.

## 4.10 The edge-detection architecture fix

**The symptom.** While building Stage 6b, which needs to know exactly when the coil changed, the recorded `coil0_edge` values were compared with the raw `coil0_cmd` sequence in a real recording. **Three of the four genuine coil transitions never appeared as an edge in the frame stream.**

**The cause.** Edge detection had been implemented inside the poller: each poll compared the coil to its previous value and set `coil0_edge` for that one tick. But the poller's loop and the pipeline's frame-assembly loop both run at 10 Hz on **two independent, unsynchronised timers**. The poller published "edge" for one of its ticks; if it published again (with no change, so no edge) before the assembler next sampled, the edge was overwritten and lost.

```
 poller timer :   |-tick-|-tick(edge!)-|-tick-|-tick-|
 assembler    :      |--------sample--------|-------sample-------|
                              edge published here, overwritten by the next poll tick
                              before the assembler ever samples it  -->  edge lost
```

**The fix.** The poller now publishes only the raw `coil0_cmd`. The pipeline's assembler compares consecutive **assembled frames'** `coil0_cmd`. That runs on one deterministic clock with no second loop to race against, so a transition can no longer be dropped. It can only be detected up to one tick (100 ms) after it was first visible.

**Verification (T2 then T3).** Re-deriving edges from the same recording's raw `coil0_cmd` sequence showed that every genuine transition is now caught [Log]. In the full recorded set the assembler produced 171 edges (85 off-to-on, 86 on-to-off) [Rec], a near-balanced count, as a working edge detector must give.

**Why it matters beyond Stage 6.** Stage 5's machine-speed-toggle check reads the same signal, so it too had been quietly missing edges. And because 6a's grace periods are measured from the edge, a missed edge means the stage evaluates the wrong physical state.

This is a general lesson worth stating: when two components that sample the same quantity run on independent timers, the *derived events* (edges, deltas, first-times) must be computed in one place, on one clock.

## 4.11 A replay audit of all recorded non-attack data (Stages 1–5)

### 4.11.1 Purpose and method

Tier 2 asks: *if the final detectors are re-run over recorded data, what do they say?* The original calibration checked the calibrated bounds against the calibration recordings, which is somewhat circular. For this report the audit was widened: **all 299,779 non-attack frames (8.33 h) were replayed through Stages 1–6 with the final configuration**, using the actual detector classes. (The Stage 6 results are analysed in Part B; this section covers Stages 1–5.) An alert *episode* is a run of alerting frames with gaps of less than three seconds. The analysis script is `reports/analysis/chapter4_analysis.py`.

### 4.11.2 Results

**Table 4.8 — Replay of the non-attack recordings, Stages 1–5** [Rec]

| Stage | Frames evaluated (not `skip`) | Alert frames | Episodes | Alert types (frames) |
|---|---|---|---|---|
| 1 Network policy | 299,779 | 52 | 8 | `malformed_pdu` 52 |
| 2 Threshold | 169,290 | 462 | 14 | `rpm_out_of_range` 257; `voltage_out_of_range` 185; `temp_out_of_range` 20 |
| 3 Rate of change | 155,239 | 64 | 9 | `temp_rate_exceeded` 64 |
| 4 Availability | 299,779 | 144 | 30 | `connection_flood` 54; `heartbeat_rate_high` 48; `heartbeat_rate_low` 42 |
| 5 Sequence / replay | 299,779 | 365 | 38 | `replay_duplicate_pdu` 252; `machine_speed_toggle` 113 |

Stages 2 and 3 evaluate fewer frames because they skip when no sensor reading is available (Table 4.2).

### 4.11.3 The audit does *not* measure a false-positive rate

It is tempting to divide these episode counts by 8.3 hours and report false alarms per hour. **That would be wrong**, and the reason is the most important methodological point in this chapter. The recordings labelled `normal` are not clean. They were made while the software was being written and repaired, in the same sessions as ad hoc testing. They contain:

- **Unlabelled test activity.** Manual and scripted tests were run without an attack-run label: crafted packets, hand toggles, deliberate false-value writes, connection bursts. No attack label covers them, and their alerts appear here as "episodes on normal data".
- **Genuine sensor faults.** The latched-RPM fault and the DHT11 misread (Section 3.2.4.4) produce real inconsistencies that the detectors correctly report.
- **Development-time degradation** of the network path and the bridge.

What the audit *can* do is classify what the detectors flagged, using evidence in the frames themselves.

**Table 4.9 — Classification of the Stage 1–5 episodes** [Rec for the counts and the objective criteria; the causes marked Inf are inferences]

| Stage | Episodes | Category and basis |
|---|---|---|
| **1** | 8 | All `malformed_pdu`, all on 09-19 between 13:05 and 13:10, during which the PLC-mirror age reached 43 s (the bridge's writes were not landing), so the network path was degraded. A Modbus client library does not produce malformed frames, so these are crafted test packets, or segmentation/retransmission artefacts of a degraded path [Inf; cause not determined] |
| **2** | 14 | **12 latched-RPM episodes**: RPM 20,100–24,800 while current sits at the idle 0.06 A (objective criterion: RPM above the ceiling and no current), on 09-17 15:56–15:57 and 09-18 14:54–15:09, i.e. the documented sensor fault. **1 DHT11 episode** (temperature outside 15–45 °C, 20 frames). **1 voltage-floor episode** (Section 4.7: a threshold calibration miss) |
| **3** | 9 | All `temp_rate_exceeded`, all around motor starts and stops on 09-17 and 09-18: the DHT11 half-value misread (Section 4.7). None occurs on 09-19 |
| **4** | 30 | **5 `connection_flood` bursts** (8–30 concurrent connections, on 09-17 and 09-19), consistent with connection-flood tests or extra browser tabs against the HMI [Inf]. **25 `heartbeat_rate` episodes**: mostly one to three ticks long (25 of the 28 out-of-band runs are ≤ 3 ticks; 13 are a single tick), consistent with poll-timing jitter; two are 2–3 s long at 13:16 on 09-19, coinciding with the degraded network path |
| **5** | 38 | **30 `replay_duplicate_pdu` episodes**, concentrated on 09-19 at 10:28 and 13:05–13:10, on 09-18 in the afternoon and on 09-17 at 15:40. These are consistent with replay tests and the work on the replay logic, though not labelled as attacks [Inf]. **8 `machine_speed_toggle` episodes** on 09-18 and 09-19, consistent with rapid toggling during tests |

### 4.11.4 What the audit does establish

Four findings follow, each backed by data rather than by recollection.

**F1. Stage 4's heartbeat-rate check is noisy at the single-tick level.** Across 292,738 frames with a heartbeat rate, 90 (0.031 %) fall outside the 20–90/s band, in 28 runs, of which 13 are a single tick and 25 are three ticks or fewer. That is about **3.4 spurious alerts per hour**, mostly transient. The cause is measurement jitter in the poller, not the PLC. Requiring the condition to persist for a few consecutive ticks, or computing the rate over a longer window, would remove almost all of them. The check catches a *frozen* heartbeat, which is unambiguous, without any of this noise.

**F2. The voltage floor of Stage 2 is too tight by about 0.1 V** (Section 4.7).

**F3. The two stages that are physics-based (2 and 3) do what they are for.** The RPM ceiling and the temperature-rate check each fired on a *real* physical anomaly (a latched RPM sensor; a corrupted DHT11 read), and did not fire on the settled running-state data. Detecting a faulty sensor is not the design purpose of the stage, but it is evidence that the calibrated bounds are neither too tight for legitimate operation nor blind to real faults.

**F4. There is no clean baseline yet.** The design document asks for six to twelve hours of *varied, unattended* normal operation, from which false alarms per stage per hour can be measured. The recordings do not contain it: sensor data cover 4.7 h, running-motor data cover 5.4 minutes, and the rest is contaminated by development activity. **A clean unattended recording, made after the software is frozen and with all activity logged, is the single most useful piece of future data collection**, and Chapter 5 lists it first.

### 4.11.5 A note on how the earlier "zero false positives" statements should be read

Elsewhere in the development record, Stages 2–4 are described as verified "against all" the recordings with no false alerts, and Stage 6a/6b as showing zero false positives across three independent motor cycles (1,987 frames). Those statements are true of the specific data they examined: the calibration recordings for Stages 2–4, and three cycles for Stage 6. The audit above takes a wider view. It does not contradict them, but it shows that a threshold verified against its own calibration set says little about data from a later session, and that "no false positive" always needs the qualifier *on which data*.

## 4.12 Summary of this part

**Table 4.10 — What Part A established**

| Question | Finding |
|---|---|
| What does the plant do? | Idle: 0.06 A, ≈ 7 V (floating), 0 RPM. Running: 0.77 A (≈ 2 A inrush), ≈ 230 V, ≈ 16,100 RPM. Current responds in ≈ 0.1 s; RPM reaches 1000 in ≈ 1.6 s and 90 % in ≈ 3.5 s; stopping takes ≈ 8 s from full speed |
| Is the data pipeline trustworthy? | It became so only after eight defects were found by inspecting output (Table 4.5), the worst of which (D3) made a whole stage inert without an error |
| Do Stages 1–5 work? | Each was verified at tier T1 and, where possible, T3. Stage 1 and Stage 5 were live-verified against real traffic; the machine-speed toggle only synthetically |
| How well calibrated are they? | Stages 2–4 were calibrated from real data, replacing placeholders two of which were actively wrong. A wider replay shows one bound too tight (voltage floor), one check noisy (heartbeat rate) and a very loose ceiling (RPM rate) |
| Is there a measured false-positive rate? | **No.** The recordings are not clean, and the report says so |
| What is the design lesson? | Derived events (edges, rates) must be computed in one place on one clock; a three-valued verdict exposes stages that are silently inert; and "verified" must always carry the name of the data it was verified on |

The next part covers Stage 6, the false-data-injection bridge and Stage 7, where the physics-based approach that is the central claim of the project is put to the test.

---
*End of Part 4. Estimated length: about 16–18 pages at 12 pt, 1.5 spacing, including 3 figures and 10 tables. Next: Part 5 (Chapter 4B: Stage 6 physics validation, the FDIA bridge, Stage 7 ML).*
