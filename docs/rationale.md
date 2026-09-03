# GridShield IDS — Rationale and Validity

Why this design is the right one for this project, and how to defend it in the report and viva.

---

## 1. The question

*If real plants don't deploy independent, physics-based intrusion detection at scale, why
build it — and how is it valid?*

## 2. The premise is only half true

"Real systems don't use this" holds for **commercial full-plant deployment**. It is false for
**research and testbed work**, which is what this project is. Process-aware / physics-based
ICS intrusion detection is a decade-old, mainstream research direction with purpose-built
testbeds and a large literature:

- **SWaT** (Secure Water Treatment) and **WADI** (Water Distribution) — iTrust / SUTD,
  Singapore. Real actuators + sensors + learned / invariant-based detection; dozens of
  follow-on papers and public datasets.
- **Urbina et al., CCS 2016** — the reference work on why network detection alone is
  insufficient and physics-based residual detection (CUSUM-style) is needed; formalises
  "stealthy" attacks.
- **Aoudi, Iturbe, Almgren, CCS 2018 (PASAD)** — spectral, process-level detection of
  stealthy attacks from sensor time series.
- **Hadžiosmanović et al., ACSAC 2014** — modelling PLC process variables for semantic
  monitoring.
- **Cárdenas et al., ASIACCS 2011** — foundational: detect attacks by their physical
  consequences.
- **Goldenberg & Wool, IJCIP 2013** — deterministic-automaton model of Modbus/TCP traffic
  (basis for the sequence / replay stage).
- **Morris & Gao 2014**, **HAI dataset** — labelled Modbus / ICS attack datasets used across
  the field.

The barrier to plant-wide deployment is **scale, retrofit cost, and physics-model
complexity** — not validity, and none of those apply to a single-actuator testbed.

## 3. The core argument (theorem-like, not analogy)

> If every piece of information a monitor receives arrives through a channel the attacker
> controls, the attacker can synthesise an internally-consistent false picture. Detection of
> feedback-spoofing attacks (replay, false-data injection) therefore **requires at least one
> measurement channel outside the attacker's control**.

Urbina et al. define a *stealthy* attack precisely as one that keeps the detection residual
under threshold **given the available sensors**. Adding an independent sensor the attacker
did not model adds a constraint the attacker must now also satisfy — it provably shrinks the
stealthy-attack space. This is a citable formal argument.

A single-actuator testbed can be instrumented **completely** — which is exactly why it is the
right place to demonstrate and *quantify* a principle a full plant can only approximate.

## 4. Why real facilities were (and are) exposed

1. **Scale and the physics model.** A plant has thousands of I/O points and hundreds of
   interacting loops. Comprehensive independent monitoring needs an independent sensor per
   critical variable, on independent infrastructure, plus a plant-wide physics model accurate
   across startup, shutdown, load swings and ageing. False positives cause operators to
   disable the system.
2. **Legacy and cost.** ICS equipment runs 20–40 years. Retrofitting instrumentation into a
   live facility is expensive.
3. **The monitor becomes a target.** Anything on a network is attackable. Stuxnet recorded
   ~21 s of normal readings and replayed them; the 2017 **TRITON** attack went directly for
   the Triconex safety system — the supposedly-independent protective layer.
4. **Stuxnet was built to beat existing monitoring.** Natanz had safety and vibration
   instrumentation. The payload manipulated centrifuge speeds within alarm thresholds and
   fed monitoring systems recorded-normal values; engineers blamed defective parts for
   months.
5. **Organisational silos.** In 2010, IT security and process engineering were separate
   disciplines that did not communicate.

## 5. The field has moved this way — partly because of Stuxnet

Passive network monitoring (Nozomi, Claroty, Dragos), physically separated Safety
Instrumented Systems, and out-of-band monitoring are now recommended practice in
**NIST SP 800-82 Rev 3 (2023)** and **IEC 62443**. Physics-based anomaly detection is an
active research area. This project is a small instance of it.

## 6. What this project claims

- A **reproducible, low-cost ICS security testbed** for a Modbus/OpenPLC motor-load scenario,
  fully documented, with labelled attack captures. The shortage of open ICS datasets is a
  recognised problem (Conti et al., IEEE COMST 2021); an inexpensive replicable testbed has
  teaching and research value.
- A **controlled comparison** of seven detection stages (network-, specification-, physics-,
  and learning-based) against the same attacks on the same hardware and ground truth. Most
  published work evaluates one method.
- A **quantified stealth gap** — demonstrating that replay / FDIA attacks pass the
  network-level stages and are caught only by the physics stage, and measuring the attacker's
  stealth margin.
- A **measured independent-channel benefit** — with sensor values also reported over Modbus
  (the FDIA path), quantifying how much an attacker can hide by spoofing PLC-reported data
  and how much the independent serial channel recovers.

## 7. Stated limitations (pre-empt the examiners)

- **Single actuator** ⇒ limited process complexity ⇒ the ML stage is weakly motivated; run it
  as a comparison point with honest metrics, not a headline.
- **Physics model is simple** (first-order spin-up + coarse DHT11 thermal model) — adequate
  for this load, stated explicitly.
- **DHT11** is ±2 °C / ≤ 0.5 Hz — the thermal sub-check is supplementary, not primary.
- **The IDS is not evaluated against an adversary targeting the IDS itself** (cf. TRITON).
- **Performance** is measured on commodity hardware, not a hardened deployment.

Knowing the limits of the work is itself a viva credit. "Why doesn't everyone already do
this" now has a real, evidenced answer.

---

## References

1. A. Cárdenas et al. "Attacks against process control systems: risk assessment, detection,
   and response." *ASIACCS*, 2011.
2. D. Hadžiosmanović et al. "Through the Eye of the PLC: Semantic Security Monitoring for
   Industrial Processes." *ACSAC*, 2014.
3. A. Urbina et al. "Limiting the Impact of Stealthy Attacks on Industrial Control Systems."
   *ACM CCS*, 2016.
4. W. Aoudi, M. Iturbe, M. Almgren. "Truth Will Out: Departure-Based Process-Level Detection
   of Stealthy Attacks on Control Systems." *ACM CCS*, 2018.
5. N. Goldenberg, A. Wool. "Accurate modeling of Modbus/TCP for intrusion detection."
   *International Journal of Critical Infrastructure Protection*, 2013.
6. T. Morris, W. Gao. "Industrial Control System Traffic Data Sets for Intrusion Detection
   Research." 2014.
7. J. Goh et al. "A Dataset to Support Research in the Design of Secure Water Treatment
   Systems." *CRITIS*, 2016. (SWaT)
8. C. Ahmed, V. Palleti, A. Mathur. "WADI: a water distribution testbed for research in the
   design of secure cyber physical systems." *CySWATER*, 2017.
9. A. Mathur, N. Tippenhauer. "SWaT: a water treatment testbed for research and training on
   ICS security." *CySWater*, 2016.
10. S. Adepu, A. Mathur. "Distributed Detection of Single-Stage Multipoint Cyber Attacks in a
    Water Treatment Plant." *ASIACCS*, 2016.
11. M. Conti, D. Donadel, F. Turrin. "A Survey on Industrial Control System Testbeds and
    Datasets for Security Research." *IEEE Communications Surveys & Tutorials*, 2021.
12. NIST. *SP 800-82 Rev 3 — Guide to Operational Technology (OT) Security.* 2023.
13. A. Di Pinto, Y. Dragoni, A. Carcano. "TRITON: The First ICS Cyber Attack on Safety
    Instrument Systems." *Black Hat USA*, 2018.
