# -*- coding: utf-8 -*-
import re, shutil, os

SRC = r'C:\Users\suhas\AppData\Local\Temp\template_unpack\word\document.xml'
with open(SRC, 'r', encoding='utf-8') as f:
    xml = f.read()

def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))

# ---------------------------------------------------------------------------
# Identity / front-matter facts
# ---------------------------------------------------------------------------
TITLE = "Physics-Informed Multi-Stage Intrusion Detection System for SCADA/Modbus Networks"
NAMES = [
    ("Suhas Adiga", "[USN]"),
    ("Shreya M R", "[USN]"),
    ("Yashas Gowda P R", "[USN]"),
]
GUIDE = "Dr. Ruma Sinha"
COURSE_OLD = "EEEP23706"
COURSE_NEW = "EEEP23605"

# ---------------------------------------------------------------------------
# 1. Simple substring replacements (front matter identity)
# ---------------------------------------------------------------------------
simple_subs = [
    ("Development of a Dual Renewable source Electric Mobility System", TITLE),
    ("Amaresh Jalihal", NAMES[0][0]),
    ("G Rakshith", NAMES[1][0]),
    ("Vrashabh Ravasab Ainapure", NAMES[2][0]),
    ("1GA24EE400", NAMES[0][1]),
    ("1GA24EE401", NAMES[1][1]),
    ("1GA24EE403", NAMES[2][1]),
    ("Dr /Prof. Srinivasan S  R", GUIDE),   # double-space variant first
    ("Dr /Prof. Srinivasan S R", GUIDE),    # single-space variant
    ("Guide Name, Designation of the Guide", f"{GUIDE}, Designation of the Guide"),
    ("(EEEP23706)", f"({COURSE_NEW})"),
]
for old, new in simple_subs:
    xml = xml.replace(old, new)

# Acknowledgement originally reads "...our guide Name, Designation, Department..."
xml = xml.replace("Name, Designation, Department of EEE", f"{GUIDE}, Designation, Department of EEE")

# Acknowledgement closing name list "Name-1/(USN1)" etc.
xml = xml.replace("Name-1", NAMES[0][0])
xml = xml.replace("(USN1)", f"({NAMES[0][1]})")
xml = xml.replace("Name-2", NAMES[1][0])
xml = xml.replace("(USN2)", f"({NAMES[1][1]})")
xml = xml.replace("Name-3", NAMES[2][0])
xml = xml.replace("(USN3)", f"({NAMES[2][1]})")

print("Front-matter substitutions applied. Length now:", len(xml))

# ---------------------------------------------------------------------------
# Reusable OOXML builders
# ---------------------------------------------------------------------------
def run(text, bold=False, italic=False, size=24, underline=False, color=None):
    rpr = "<w:rPr>"
    if bold: rpr += "<w:b/>"
    if italic: rpr += "<w:i/>"
    if underline: rpr += '<w:u w:val="single"/>'
    if color: rpr += f'<w:color w:val="{color}"/>'
    rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr>'
    return f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'

def p(text="", bold=False, italic=False, size=24, align=None, spacing_line=360,
      before=0, after=0, indent_left=None, keep_next=False):
    ppr = "<w:pPr>"
    if keep_next: ppr += "<w:keepNext/>"
    ppr += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{spacing_line}" w:lineRule="auto"/>'
    if align: ppr += f'<w:jc w:val="{align}"/>'
    if indent_left is not None: ppr += f'<w:ind w:left="{indent_left}"/>'
    ppr += "</w:pPr>"
    body = run(text, bold=bold, italic=italic, size=size) if text else ""
    return f"<w:p>{ppr}{body}</w:p>"

def chapter_heading(num_text, title_text):
    """Reproduces the template's own 'Chapter N' + TITLE pair style (bold, 16pt, centered)."""
    a = (f'<w:p><w:pPr><w:spacing w:before="240" w:after="0"/><w:ind w:left="460"/>'
         f'<w:jc w:val="center"/></w:pPr>{run(num_text, bold=True, size=32)}</w:p>')
    b = (f'<w:p><w:pPr><w:spacing w:before="0" w:after="240"/><w:jc w:val="center"/>'
         f'</w:pPr>{run(title_text, bold=True, size=32)}</w:p>')
    return a + b

def subheading(text):
    return p(text, bold=True, size=24, align="left", spacing_line=276, before=200, after=80)

def body_paras(paragraphs, justify=True):
    align = "both" if justify else None
    return "".join(p(t, size=24, align=align, spacing_line=360, before=0, after=120) for t in paragraphs)

def bullets(items):
    out = []
    for it in items:
        out.append(f'<w:p><w:pPr><w:spacing w:before="0" w:after="80" w:line="312" w:lineRule="auto"/>'
                    f'<w:ind w:left="460" w:hanging="200"/></w:pPr>'
                    f'{run(chr(0x2022) + chr(9), size=24)}{run(it, size=24)}</w:p>')
    return "".join(out)

def caption(text):
    return p(text, bold=True, size=20, align="center", spacing_line=240, before=80, after=200)

def table(col_widths, rows, header_rows=1, cell_size=22):
    total = sum(col_widths)
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths)
    tbl = (f'<w:tbl><w:tblPr><w:tblW w:w="{total}" w:type="dxa"/>'
           f'<w:tblBorders><w:top w:val="single" w:color="auto" w:sz="4" w:space="0"/>'
           f'<w:left w:val="single" w:color="auto" w:sz="4" w:space="0"/>'
           f'<w:bottom w:val="single" w:color="auto" w:sz="4" w:space="0"/>'
           f'<w:right w:val="single" w:color="auto" w:sz="4" w:space="0"/>'
           f'<w:insideH w:val="single" w:color="auto" w:sz="4" w:space="0"/>'
           f'<w:insideV w:val="single" w:color="auto" w:sz="4" w:space="0"/></w:tblBorders>'
           f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
    for ri, row in enumerate(rows):
        is_header = ri < header_rows
        tbl += "<w:tr>"
        for ci, cell in enumerate(row):
            w = col_widths[ci]
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="EEECE1" w:themeFill="background2"/>' if is_header else ""
            tbl += (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd}<w:vAlign w:val="center"/></w:tcPr>'
                    f'<w:p><w:pPr><w:spacing w:before="40" w:after="40" w:line="264" w:lineRule="auto"/>'
                    f'<w:jc w:val="{"center" if is_header else "left"}"/></w:pPr>'
                    f'{run(cell, bold=is_header, size=cell_size)}</w:p></w:tc>')
        tbl += "</w:tr>"
    tbl += "</w:tbl>"
    # Word requires a paragraph immediately after a table
    tbl += '<w:p><w:pPr><w:spacing w:before="0" w:after="160"/></w:pPr></w:p>'
    return tbl

with open(r'C:\Users\suhas\Major-Project\reports\_stage1.xml', 'w', encoding='utf-8') as f:
    f.write(xml)

# ---------------------------------------------------------------------------
# 2. Table of Contents  (replace the whole old <w:tbl> for it)
# ---------------------------------------------------------------------------
toc_rows = [
    ("Chapter No.", "Chapter Name", "Page No."),
    ("", "ABSTRACT", "i"),
    ("", "ACKNOWLEDGEMENT", "ii"),
    ("", "TABLE OF CONTENTS", "iii"),
    ("", "LIST OF FIGURES", "iv"),
    ("", "LIST OF TABLES", "v"),
    ("", "LIST OF ABBREVIATIONS", "vi"),
    ("1", "INTRODUCTION", "1"),
    ("1.1", "Overview", "1"),
    ("1.2", "Global Scenario", "2"),
    ("1.3", "Societal Relevance", "3"),
    ("1.4", "Literature Review", "3"),
    ("1.5", "Problem Statement", "4"),
    ("1.6", "Objectives & Methodology", "4"),
    ("1.7", "Organization of Report", "5"),
    ("2", "SYSTEM REQUIREMENTS SPECIFICATION", "6"),
    ("2.1", "Functional requirements", "6"),
    ("2.2", "Hardware requirements", "6"),
    ("2.3", "Software requirements", "7"),
    ("2.4", "Specifications", "8"),
    ("3", "SYSTEM DESIGN", "9"),
    ("3.1", "Block diagram, coding Algorithm and implementation", "9"),
    ("3.2", "Explanation of Each Component in Block Diagram", "11"),
    ("3.3", "Experimental Setup", "13"),
    ("4", "IMPLEMENTATION & RESULT ANALYSIS", "14"),
    ("4.1", "Result Analysis", "14"),
    ("4.2", "Advantages of the Proposed System", "17"),
    ("5", "CONCLUSION & FUTURE SCOPE", "18"),
    ("", "REFERENCES", "20"),
    ("", "APPENDIX \u2013 I   Plagiarism Report", "21"),
    ("", "APPENDIX \u2013 II  Details of Publication", "22"),
    ("", "APPENDIX \u2013 III Poster", "23"),
]
toc_table_rows = []
for cno, name, pg in toc_rows:
    toc_table_rows.append((cno, "", name, pg))
toc_xml = table([1200, 900, 6800, 1200], toc_table_rows, header_rows=1)

i0 = xml.find('<w:tblGrid>')
tbl_start = xml.rfind('<w:tbl>', 0, xml.find('Chapter No.'))
tbl_end = xml.find('</w:tbl>', xml.find('Chapter No.')) + len('</w:tbl>')
assert tbl_start != -1 and tbl_end > tbl_start
xml = xml[:tbl_start] + toc_xml + xml[tbl_end:]
print("TOC table replaced.")

# ---------------------------------------------------------------------------
# 3. List of Figures
# ---------------------------------------------------------------------------
lof_rows = [
    ("Figure No.", "Figure Description", "Page No."),
    ("Figure 3.1", "System block diagram: physical process, SCADA/PLC and intrusion detection", "10"),
]
lof_xml = table([1600, 6900, 1600], lof_rows, header_rows=1)
tbl_start = xml.rfind('<w:tbl>', 0, xml.find('Figure No.'))
tbl_end = xml.find('</w:tbl>', xml.find('Figure No.')) + len('</w:tbl>')
xml = xml[:tbl_start] + lof_xml + xml[tbl_end:]
print("LOF table replaced.")

# ---------------------------------------------------------------------------
# 4. List of Tables
# ---------------------------------------------------------------------------
lot_rows = [
    ("Table No.", "Title of Table", "Page No."),
    ("Table 2.1", "Hardware components", "6"),
    ("Table 2.2", "Software and tools", "7"),
    ("Table 2.3", "Key system specifications", "8"),
    ("Table 3.1", "Modbus / PLC register map", "11"),
    ("Table 3.2", "Raspberry Pi GPIO pin mapping", "12"),
    ("Table 4.1", "Detection coverage by stage", "15"),
    ("Table 4.2", "Machine learning classification results", "16"),
]
lot_xml = table([1600, 6900, 1600], lot_rows, header_rows=1)
tbl_start = xml.rfind('<w:tbl>', 0, xml.find('Table No.'))
tbl_end = xml.find('</w:tbl>', xml.find('Table No.')) + len('</w:tbl>')
xml = xml[:tbl_start] + lot_xml + xml[tbl_end:]
print("LOT table replaced.")

# ---------------------------------------------------------------------------
# 5. Abbreviations
# ---------------------------------------------------------------------------
abbrev_rows = [
    ("SCADA", "Supervisory Control and Data Acquisition"),
    ("ICS", "Industrial Control System"),
    ("PLC", "Programmable Logic Controller"),
    ("IDS", "Intrusion Detection System"),
    ("FDIA", "False Data Injection Attack"),
    ("GPIO", "General Purpose Input/Output"),
    ("TCP", "Transmission Control Protocol"),
    ("RPM", "Revolutions Per Minute"),
    ("SSR", "Solid State Relay"),
    ("HMI", "Human Machine Interface"),
    ("DoS", "Denial of Service"),
    ("ML", "Machine Learning"),
    ("RCCB", "Residual Current Circuit Breaker"),
    ("MCB", "Miniature Circuit Breaker"),
]
abbrev_xml = table([2500, 7600], abbrev_rows, header_rows=0)
idx_plc = xml.find('>PLC<')
tbl_start = xml.rfind('<w:tbl>', 0, idx_plc)
tbl_end = xml.find('</w:tbl>', idx_plc) + len('</w:tbl>')
xml = xml[:tbl_start] + abbrev_xml + xml[tbl_end:]
print("Abbreviations table replaced.")

with open(r'C:\Users\suhas\Major-Project\reports\_stage2.xml', 'w', encoding='utf-8') as f:
    f.write(xml)
print("Stage 2 complete. Length:", len(xml))

# ---------------------------------------------------------------------------
# 6. Abstract
# ---------------------------------------------------------------------------
ABSTRACT_TEXT = (
    "Industrial control system (ICS) protocols such as Modbus TCP were designed for "
    "isolated, trusted networks and provide no authentication, encryption, or command-"
    "origin verification. This project designs, builds, and evaluates a physics-informed, "
    "multi-stage Intrusion Detection System (IDS) for a real Modbus TCP testbed consisting "
    "of a Raspberry Pi 3B running OpenPLC v3, which actuates a solid-state relay (SSR) "
    "driving a 1 HP induction motor. The physical process is instrumented independently of "
    "the network under attack using a four-sensor Arduino hub (voltage, current, temperature "
    "and speed) that reaches the IDS over a private USB-serial link, giving the detection "
    "system a ground-truth view of the process that a network-side attacker cannot forge. "
    "The IDS combines seven detection layers \u2013 network-policy allowlisting, static "
    "thresholds, rate-of-change checks, availability/heartbeat monitoring, sequence/replay "
    "detection, physics-based commanded-vs-observed validation, and a Random Forest "
    "classifier trained over the other six stages\u2019 own outputs \u2013 with a dedicated "
    "false-data-injection (FDIA) bridge that mirrors sensor readings onto PLC holding "
    "registers so that network-side tampering can be detected independently of the serial "
    "ground truth. Seven representative ICS attack classes \u2013 flooding/denial-of-service, "
    "replay, reconnaissance, direct register injection, slow register drift, and unauthorized "
    "actuation \u2013 were implemented against the same testbed and used to build a labelled "
    "dataset. The deterministic detection stages are live-verified against real PLC traffic "
    "and physical motor cycles with no observed false positives in steady state, and the "
    "machine-learning classifier reaches 0.94 accuracy and 0.87 macro-F1 on a held-out split, "
    "currently deployed in shadow mode alongside the deterministic stages. The work "
    "demonstrates that combining network policy, statistics, sequence analysis and physical-"
    "process validation gives a SCADA IDS detection capability that protocol-level monitoring "
    "alone cannot provide."
)
SDG_TEXT = (
    "This project maps most directly to UN Sustainable Development Goal 9 (Industry, "
    "Innovation and Infrastructure), since it strengthens the resilience and security of "
    "industrial and critical-infrastructure control systems against cyber-attack \u2013 a "
    "precondition for the reliable, safe operation of the electrical and manufacturing "
    "infrastructure SDG 9 targets. It also supports SDG 7 (Affordable and Clean Energy) and "
    "SDG 11 (Sustainable Cities and Communities) indirectly, since Modbus-based SCADA "
    "systems of the kind studied here are widely used to control power distribution, water "
    "and building-automation equipment, and a validated detection approach for false data "
    "injection and unauthorized actuation on such systems reduces the risk of safety "
    "incidents and service disruption in exactly those sectors."
)

def p14(text):
    return (f'<w:p><w:pPr><w:spacing w:before="0" w:after="200" w:line="360" w:lineRule="auto"/>'
            f'<w:jc w:val="both"/></w:pPr>{run(text, size=28)}</w:p>')

abstract_xml = p14(ABSTRACT_TEXT) + p14(SDG_TEXT)

start_marker = 'Abstract should be a one-page synopsis'
end_marker = 'A paragraph on mapped SDG goals with justification should be included'
i_start = xml.find(start_marker)
p_start = xml.rfind('<w:p ', 0, i_start)
i_end = xml.find(end_marker)
p_end = xml.find('</w:p>', i_end) + len('</w:p>')
xml = xml[:p_start] + abstract_xml + xml[p_end:]
print("Abstract replaced.")

with open(r'C:\Users\suhas\Major-Project\reports\_stage3.xml', 'w', encoding='utf-8') as f:
    f.write(xml)
print("Stage 3 complete. Length:", len(xml))

# ---------------------------------------------------------------------------
# 7. Chapter body (1.1 through 5) -- replaces the placeholder instructional block
# ---------------------------------------------------------------------------
chapters = []

# ---- 1.1 - 1.7 (Chapter 1 heading pair already exists in the template) ----
chapters.append(subheading("1.1  Overview"))
chapters.append(body_paras([
    "Supervisory control and data acquisition (SCADA) and industrial control system (ICS) "
    "protocols were designed decades ago for isolated serial networks, where the only "
    "realistic threat was accidental noise on the line. As these networks have been bridged "
    "onto IP infrastructure, the protocols\u2019 complete lack of authentication has become one "
    "of the most consequential vulnerabilities in critical infrastructure.",
    "This project builds a small but physically real Modbus TCP control loop \u2013 a Raspberry "
    "Pi running OpenPLC actuating a motor through a solid-state relay \u2013 and a layered "
    "Intrusion Detection System (IDS) around it that combines network policy, statistical, "
    "sequence, physics-based and machine-learning detection to distinguish legitimate control "
    "traffic from a representative set of ICS attacks.",
]))
chapters.append(subheading("1.2  Global Scenario"))
chapters.append(body_paras([
    "Modbus TCP, the protocol this project targets, carries no session integrity or "
    "encryption: any client that can reach a PLC\u2019s port 502 can read or write any coil or "
    "register it exposes. A network-layer firewall or a conventional signature-based "
    "intrusion detection system is a poor fit for this problem, since a malicious coil write "
    "is, on the wire, indistinguishable from a legitimate operator command.",
    "Detecting it requires either knowing who is allowed to issue which command from where "
    "(policy), knowing what the physical process is actually doing and catching commands "
    "that do not match (physics), or a learned model that picks up patterns neither "
    "hand-written rule anticipated. Real-world ICS incidents over the last decade \u2013 ranging "
    "from targeted malware against programmable logic controllers to opportunistic "
    "exploitation of internet-exposed SCADA equipment \u2013 have repeatedly shown that this "
    "trust gap is not theoretical.",
]))
chapters.append(subheading("1.3  Societal Relevance"))
chapters.append(body_paras([
    "Industrial control systems govern the electricity, water, and manufacturing "
    "infrastructure that modern life depends on; an undetected attack on such a system does "
    "not just corrupt data, it can cause a real, physical, and potentially unsafe outcome. "
    "Building a detection approach that is grounded in the physical process, not just network "
    "traffic, is directly relevant to keeping that infrastructure safe as it becomes more "
    "networked and more exposed.",
    "This project maps most directly to UN Sustainable Development Goal 9 (Industry, "
    "Innovation and Infrastructure), with supporting relevance to SDG 7 (Affordable and Clean "
    "Energy) and SDG 11 (Sustainable Cities and Communities), as detailed in the Abstract.",
]))
chapters.append(subheading("1.4  Literature Review"))
chapters.append(body_paras([
    "Existing approaches to ICS/SCADA intrusion detection broadly fall into three categories. "
    "Signature-based network intrusion detection systems inspect protocol traffic for "
    "known-bad patterns, but cannot distinguish a syntactically valid but unauthorized "
    "command from a legitimate one. Anomaly-based approaches model normal network traffic "
    "statistically and flag deviations, which catches volumetric attacks such as flooding but "
    "struggles with attacks that are statistically unremarkable on the wire, such as a single "
    "unauthorized coil write from an otherwise-trusted host.",
    "Process-aware or physics-based approaches instead model the physical process being "
    "controlled and flag commands or reported states that are physically implausible; this is "
    "the approach most directly extended in this project\u2019s Stage 6 physics-validation layer. "
    "The Modbus Application Protocol itself and IEC 60870-5-104 remain the two most widely "
    "deployed SCADA protocols this class of attack targets, and the OpenPLC open-source "
    "runtime used as this project\u2019s target is a widely used platform for ICS security "
    "research precisely because it is a real, standards-compliant Modbus TCP PLC rather than "
    "a simulator.",
]))
chapters.append(subheading("1.5  Problem Statement"))
chapters.append(body_paras([
    "For a small but physically real Modbus TCP control loop \u2013 a PLC actuating a motor "
    "through a solid-state relay \u2013 can a layered detection system distinguish legitimate "
    "control traffic from seven realistic classes of ICS attack (flooding/denial-of-service, "
    "replay, reconnaissance, false data injection, stealthy manipulation, and "
    "unauthorized-but-syntactically-valid actuation), using only information available to a "
    "passive/active observer on the same network plus an independent, attacker-inaccessible "
    "view of the physical process?",
]))
chapters.append(subheading("1.6  Objectives & Methodology"))
chapters.append(bullets([
    "Build a working Modbus TCP SCADA target (Raspberry Pi 3B + OpenPLC v3) actuating real "
    "physical hardware (SSR + motor), not a simulation.",
    "Instrument the physical process independently of the network under test, so the IDS has "
    "ground truth an attacker on the Modbus network cannot touch.",
    "Design and implement a multi-stage detection pipeline spanning network policy, "
    "statistical, sequence, physics-based, and machine-learning detection layers.",
    "Implement a representative set of ICS attack classes against the same testbed, "
    "including a deliberate false-data-injection path onto the PLC\u2019s own registers.",
    "Calibrate and verify every detection stage against real recorded and live traffic and "
    "process data, not synthetic data alone.",
    "Train and evaluate a machine-learning classifier over the deterministic stages\u2019 own "
    "outputs, and characterize where it does and does not add value.",
    "Document the system\u2019s real limitations honestly, including what a single-laptop "
    "testbed structurally cannot prove.",
]))
chapters.append(body_paras([
    "Methodologically, the project follows a build-calibrate-verify cycle for every detection "
    "stage: implement the stage, calibrate its thresholds from real recorded data, then verify "
    "it synthetically, against replayed recordings, and finally against the live running "
    "system, in that order of increasing rigour (Chapter 4)."
]))
chapters.append(subheading("1.7  Organization of Report"))
chapters.append(body_paras([
    "Chapter 2 specifies the system\u2019s functional, hardware, and software requirements. "
    "Chapter 3 presents the system design \u2013 the block diagram, each component, and the "
    "experimental setup. Chapter 4 covers implementation and result analysis, including the "
    "verification methodology and the machine-learning results. Chapter 5 concludes and lays "
    "out the future scope of the work."
]))

# ---- Chapter 2 ----
chapters.append(chapter_heading("Chapter 2", "SYSTEM REQUIREMENTS SPECIFICATION"))
chapters.append(subheading("2.1  Functional requirements"))
chapters.append(bullets([
    "Actuate the SSR / motor only via a Modbus TCP coil write reaching the PLC \u2013 no bypass "
    "path may exist, so that commanded state is always well-defined.",
    "Poll PLC coil, heartbeat and register state at 10 Hz and passively capture all Modbus TCP "
    "traffic on the network for policy and sequence analysis.",
    "Read physical-process sensor data (voltage, current, temperature, speed) independently of "
    "the Modbus network under test.",
    "Detect network-policy violations, threshold breaches, abnormal rates of change, "
    "availability/flooding attacks, replay and sequence anomalies, physics inconsistencies, "
    "and classify traffic using a trained model.",
    "Log every frame and every stage verdict for offline analysis and dataset construction.",
    "Present live detection state to an operator through a dashboard, separate from the "
    "PLC\u2019s own on/off control interface.",
]))
chapters.append(subheading("2.2  Hardware requirements"))
chapters.append(table(
    [3200, 6100],
    [
        ("Component", "Role"),
        ("Raspberry Pi 3 Model B v1.2", "SCADA/PLC target, runs OpenPLC v3"),
        ("Fotek SSR-40DA", "Solid-state relay, on/off actuation of the motor"),
        ("D4184 N-channel MOSFET module", "SSR control-side driver, GPIO14-triggered"),
        ("RCCB + MCB", "Mains protection ahead of the SSR"),
        ("1 HP universal motor", "Actuated load, run permanently unloaded"),
        ("Arduino Uno", "Sensor hub: voltage, current, temperature, speed"),
        ("ZMPT101B / ACS712 (20A) / DHT11 / IR slotted-disc sensor", "Voltage / current / temperature / speed sensing"),
        ("IDS laptop (Windows)", "Runs the detection pipeline, dashboard, and FDIA bridge"),
        ("Attacker laptop (Kali Linux)", "Runs the attack-simulation scripts"),
    ],
    header_rows=1,
))
chapters.append(subheading("2.3  Software requirements"))
chapters.append(table(
    [3200, 6100],
    [
        ("Software / library", "Purpose"),
        ("OpenPLC v3", "PLC runtime and Modbus TCP server on the Raspberry Pi"),
        ("Python 3, pymodbus", "Modbus TCP polling client and FDIA bridge"),
        ("scapy, Npcap", "Passive Modbus TCP packet capture"),
        ("scikit-learn", "Random Forest classifier (Stage 7)"),
        ("Flask", "IDS operator dashboard and HMI web interfaces"),
        ("pyserial", "Arduino sensor-hub serial data collection"),
        ("SQLite, Apache Parquet", "Incident/verdict storage and full frame-history storage"),
        ("Kali Linux", "Attack-simulation host operating system"),
    ],
    header_rows=1,
))
chapters.append(subheading("2.4  Specifications"))
chapters.append(table(
    [3600, 5700],
    [
        ("Parameter", "Value"),
        ("Modbus TCP port", "502"),
        ("PLC poll rate", "10 Hz"),
        ("FDIA mirror-register write rate", "~2 Hz"),
        ("Frame assembly rate", "10 Hz"),
        ("Replay-detection window", "60 s"),
        ("Number of detection stages", "7"),
        ("Number of implemented attack classes", "7"),
    ],
    header_rows=1,
))
chapters.append(body_paras([
    "The full set of calibrated detection thresholds is summarised in Table 4.1 and derived "
    "from real recorded operation, as described in Chapter 4."
]))

with open(r'C:\Users\suhas\Major-Project\reports\_chapters_12.txt', 'w', encoding='utf-8') as f:
    f.write("".join(chapters))
print("Chapters 1-2 built. Blocks:", len(chapters))

# ---------------------------------------------------------------------------
# Figure 3.1 drawing helper
# ---------------------------------------------------------------------------
def figure_paragraph(rid, cx_emu, cy_emu, doc_pr_id=9001, name="Figure3_1"):
    return (
        '<w:p><w:pPr><w:spacing w:before="120" w:after="0"/><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:rPr><w:noProof/></w:rPr>'
        f'<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx_emu}" cy="{cy_emu}"/>'
        f'<wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:docPr id="{doc_pr_id}" name="{name}"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{doc_pr_id}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx_emu}" cy="{cy_emu}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
    )

# Figure crop is 1360x845 px @ 96dpi -> EMU (1 px @96dpi = 9525 EMU)
FIG_W_PX, FIG_H_PX = 1360, 845
FIG_CX = 5486400  # 6 inches wide, fits within the narrowest body margin variant
FIG_CY = int(FIG_CX * FIG_H_PX / FIG_W_PX)
FIGURE_RID = "rIdFig31"

# ---- Chapter 3 ----
chapters.append(chapter_heading("Chapter 3", "SYSTEM DESIGN"))
chapters.append(subheading("3.1  Block diagram, coding algorithm and implementation"))
chapters.append(body_paras([
    "The system decomposes into three blocks joined by two structurally different data "
    "paths: the physical process (motor, SSR, and the Arduino sensor hub), the SCADA/PLC "
    "(the Raspberry Pi running OpenPLC v3), and the intrusion detection system (the IDS "
    "laptop). Figure 3.1 shows the complete block diagram, including the operator HMI and "
    "the attacker host, both of which are ordinary Modbus TCP clients from the network\u2019s "
    "point of view.",
]))
chapters.append(figure_paragraph(FIGURE_RID, FIG_CX, FIG_CY))
chapters.append(caption("Figure 3.1: System block diagram \u2013 physical process, SCADA/PLC and intrusion detection"))
chapters.append(body_paras([
    "The detection algorithm processes each 10 Hz frame through seven sequential stages:",
]))
chapters.append(bullets([
    "Stage 1 \u2013 Network Policy: reject coil/register writes from hosts outside the source-IP "
    "allowlist, or using a disallowed function code.",
    "Stage 2 \u2013 Threshold: flag sensor readings (voltage, temperature, RPM) outside "
    "calibrated bounds.",
    "Stage 3 \u2013 Rate-of-Change: flag physically implausible rates of change in RPM or "
    "temperature.",
    "Stage 4 \u2013 Availability: flag heartbeat freeze, and polling/write/connection flood "
    "conditions.",
    "Stage 5 \u2013 Sequence/Replay: flag duplicate Modbus PDUs within a 60 s window, and "
    "coil-toggle pairs closer together than a human operator could issue.",
    "Stage 6 \u2013 Physics Validation: cross-check commanded state against observed current and "
    "RPM, transient signatures, and the FDIA mirror registers against serial ground truth.",
    "Stage 7 \u2013 Machine Learning: classify the frame using a Random Forest trained on the "
    "other six stages\u2019 own verdicts plus raw signal features.",
]))
chapters.append(body_paras([
    "Stage verdicts are combined by a fusion step into an incident decision (Stage 7 runs in "
    "shadow mode, logged but not incident-triggering) and written to a SQLite database and "
    "Parquet frame-history store, with live status shown on the operator dashboard.",
]))
chapters.append(subheading("3.2  Explanation of each component in block diagram"))
chapters.append(body_paras([
    "Physical process. The SSR\u2019s control side is driven from Raspberry Pi GPIO14 through a "
    "D4184 MOSFET driver module; the SSR\u2019s load side switches mains AC, protected upstream "
    "by an RCCB and MCB, to the 1 HP motor. The Arduino hub reads motor-side voltage "
    "(ZMPT101B), current (ACS712, in series with the Live conductor), temperature (DHT11) "
    "and speed (an interrupt-driven IR slotted-disc sensor), and reaches the IDS laptop over "
    "USB serial \u2013 a link that is physically separate from the Modbus TCP network an attacker "
    "can reach.",
    "SCADA/PLC. The Raspberry Pi runs OpenPLC v3 as a Modbus TCP server on port 502. Coil 0 "
    "(%QX0.0) is the SSR control bit, never written by the ladder program itself \u2013 only by "
    "an external Modbus write \u2013 so that \u201ccommanded state\u201d has one unambiguous source. "
    "Holding register 0 is a free-running heartbeat; holding registers 1\u20135 mirror live sensor "
    "readings for false-data-injection testing (Section 3.2.1). The full register map is "
    "given in Table 3.1 and the GPIO mapping in Table 3.2.",
    "Intrusion detection. The IDS laptop runs four collectors (an active Modbus poller, a "
    "passive packet sniffer, an Arduino serial reader, and the FDIA bridge writer), which "
    "feed a 10 Hz frame assembler, the seven detection stages, a fusion/incident engine, and "
    "an operator dashboard, as described in Section 3.1.",
]))
chapters.append(subheading("3.2.1  Modbus / PLC register map"))
chapters.append(table(
    [1600, 1400, 2300, 900, 3100],
    [
        ("Object", "IEC address", "Name", "Access", "Notes"),
        ("Coil 0", "%QX0.0", "SSR_Control", "R/W", "GPIO14 \u2192 D4184 \u2192 SSR \u2192 motor. Never written by the ladder program."),
        ("Holding reg 0", "%QW0", "Heartbeat", "R", "Free-running counter, 0\u219230000, +1 per 20 ms scan."),
        ("Holding reg 1", "%QW1", "Voltage_x10", "R/W", "FDIA mirror \u2013 volts \u00d7 10."),
        ("Holding reg 2", "%QW2", "Current_x100", "R/W", "FDIA mirror \u2013 amps \u00d7 100."),
        ("Holding reg 3", "%QW3", "RPM_raw", "R/W", "FDIA mirror \u2013 RPM, unscaled."),
        ("Holding reg 4", "%QW4", "Temp_x10", "R/W", "FDIA mirror \u2013 \u00b0C \u00d7 10."),
        ("Holding reg 5", "%QW5", "ApparentPower_x10", "R/W", "FDIA mirror \u2013 watts \u00d7 10."),
    ],
    header_rows=1, cell_size=18,
))
chapters.append(subheading("3.2.2  Raspberry Pi GPIO pin mapping"))
chapters.append(table(
    [3200, 6100],
    [
        ("OpenPLC address", "BCM pin / physical pin"),
        ("%QX0.0 \u2013 %QX0.7", "14, 15, 23, 24, 25, 8, 7, 12  /  pins 8, 10, 16, 18, 22, 24, 26, 32"),
        ("%QX1.0 \u2013 %QX1.2", "16, 20, 21  /  pins 36, 38, 40"),
        ("%IX0.0 \u2013 %IX0.7", "2, 3, 4, 17, 27, 22, 10, 9 (inputs)"),
        ("%QW0 (PWM)", "BCM18 / physical pin 12 \u2013 must be left unconnected"),
    ],
    header_rows=1,
))
chapters.append(body_paras([
    "SSR_Control (%QX0.0) is BCM14 / physical pin 8. GPIO22 and GPIO27 are inputs on this "
    "map, not outputs \u2013 an early wiring attempt on GPIO22 failed for exactly this reason "
    "before being corrected to GPIO14.",
]))
chapters.append(subheading("3.3  Experimental setup"))
chapters.append(body_paras([
    "The testbed is a single-bench setup: the Raspberry Pi, SSR, driver, mains-protection "
    "components, motor, and Arduino sensor hub are wired together on one table, connected to "
    "the campus WiFi network (GAT-Connect) rather than an isolated hotspot. The IDS laptop "
    "and the Arduino hub are connected by a short USB cable, keeping the sensor path within "
    "reach of the bench. The IDS laptop and the attacker (Kali) laptop both connect over the "
    "same WiFi network as ordinary Modbus TCP clients. Because the PLC\u2019s IP address can "
    "change on DHCP lease renewal, a single configuration file is read by both the IDS and "
    "every attack script so that an address change is a one-line edit rather than a "
    "multi-file update.",
]))

with open(r'C:\Users\suhas\Major-Project\reports\_chapters_3.txt', 'w', encoding='utf-8') as f:
    f.write("".join(chapters))
print("Chapter 3 built. Blocks:", len(chapters))

# ---- Chapter 4 ----
chapters.append(chapter_heading("Chapter 4", "IMPLEMENTATION & RESULT ANALYSIS"))
chapters.append(subheading("4.1  Result Analysis"))
chapters.append(body_paras([
    "Every detection stage was verified against real data through an escalating process: "
    "synthetic hand-built test cases first, then replay against recorded normal-operation "
    "data, and finally live verification against the running pipeline at full 10 Hz. This "
    "order matters \u2013 several real bugs (an unsafe shutdown path that corrupted recorded "
    "sessions, a race condition in edge detection that silently missed 3 of 4 real coil "
    "transitions in one recording, and a rate-check feature that was declared but never "
    "actually computed) were invisible under synthetic testing alone and surfaced only once "
    "the system was tested live.",
    "Stage 1 (network policy) was confirmed against real Modbus/TCP capture, including "
    "correct classification of a policy-violating request through to an alert verdict. "
    "Stages 2\u20134 (threshold, rate-of-change, availability) were calibrated from roughly "
    "16,000 recorded frames of real idle and running operation. Stage 5 (replay) was verified "
    "by crafting a raw Modbus request with a fixed transaction ID and replaying it over the "
    "same connection, which was correctly flagged as a duplicate PDU. Stage 6 (physics "
    "validation) was verified in three stages of increasing rigour, culminating in a live "
    "false-data-injection test: a wildly incorrect voltage value was written directly to a "
    "PLC mirror register while the pipeline was running, and the system correctly flagged "
    "the resulting power-consistency violation within about 60 milliseconds, clearing again "
    "the moment the legitimate bridge process overwrote the attacker\u2019s value.",
]))
chapters.append(table(
    [3200, 3500, 2300],
    [
        ("Stage", "Verification depth", "Status"),
        ("S1 Network Policy", "Live capture, real policy-violating request", "Live-verified"),
        ("S2 Threshold", "Calibrated from ~16,300 real frames", "Calibrated + verified"),
        ("S3 Rate-of-Change", "Calibrated; caught a real sensor fault", "Calibrated + verified"),
        ("S4 Availability", "Calibrated from real idle traffic", "Calibrated + verified"),
        ("S5 Sequence/Replay", "Replay check live-verified", "Partially live-verified"),
        ("S6 Physics Validation", "Synthetic \u2192 replay \u2192 live + FDIA test", "Live-verified"),
        ("S7 Machine Learning", "0.94 accuracy / 0.87 macro-F1, shadow mode", "Shadow mode"),
    ],
    header_rows=1,
))
chapters.append(body_paras([
    "For the machine-learning stage, a Random Forest classifier was trained over 35 "
    "engineered features per frame (23 raw signal features plus 12 features drawn from the "
    "other six stages\u2019 own verdicts), following the design intent that Stage 7 should learn "
    "combinations of the deterministic stages\u2019 signals rather than duplicate their work. "
    "Two real labelling bugs were found and fixed during this work: a global chronological "
    "train/test split that put zero attack examples in training (fixed by splitting each "
    "attack class\u2019s own timeline rather than the dataset\u2019s as a whole), and a "
    "missing-value-fill bug that fabricated physically implausible \u201czero\u201d readings and "
    "manufactured false FDIA-looking mismatches (fixed by dropping incomplete rows instead "
    "of filling them). After both fixes and hyperparameter tuning, the final model reached:",
]))
chapters.append(table(
    [4200, 2600],
    [
        ("Metric", "Value"),
        ("Overall accuracy", "0.94"),
        ("Macro F1", "0.87"),
        ("Normal-class precision / recall", "0.97 / 0.95"),
        ("Reconnaissance-scan recall / precision", "1.00 / 0.44"),
        ("Replay recall / precision", "1.00 / 0.76"),
        ("Every class F1", "\u2265 0.61"),
    ],
    header_rows=1,
))
chapters.append(body_paras([
    "Two attack classes \u2013 unauthorized coil writes and a rate-capped write flood \u2013 were "
    "excluded from training because, run from the only host on this single-laptop testbed\u2019s "
    "allowlist, they are feature-identical to legitimate traffic; detecting them requires a "
    "genuinely separate, non-allowlisted attacker host, which is the project\u2019s single most "
    "important remaining piece of future work (Chapter 5). The classifier is deployed live in "
    "shadow mode: it is computed and logged on every frame and shown on the dashboard, but "
    "does not yet trigger incidents on its own.",
]))
chapters.append(subheading("4.2  Advantages of the Proposed System"))
chapters.append(bullets([
    "Physics-based validation catches attacks \u2013 such as a forged but syntactically valid "
    "command \u2013 that a purely network-level signature or anomaly detector cannot, because it "
    "compares the network\u2019s claim against an independent, attacker-inaccessible ground "
    "truth.",
    "The layered design means a single detection failure does not silently pass an attack "
    "through: seven independent stages each contribute an orthogonal check.",
    "Every stage is calibrated and verified against real hardware and real recorded traffic, "
    "not a simulation, so the reported behaviour reflects what the system actually does on a "
    "live PLC.",
    "The false-data-injection bridge design demonstrates a general, low-cost pattern \u2013 "
    "mirroring an independently-sensed ground truth onto the protocol under test \u2013 that "
    "could be reused wherever a real second sensor set is impractical.",
    "The machine-learning stage adds a data-driven layer on top of the deterministic stages "
    "without replacing them, so it can be safely evaluated in shadow mode before being "
    "trusted for live alerting.",
]))

# ---- Chapter 5 ----
chapters.append(chapter_heading("Chapter 5", "CONCLUSION & FUTURE SCOPE"))
chapters.append(body_paras([
    "This project set out to determine whether a layered, physics-informed intrusion "
    "detection system could distinguish legitimate control traffic from a representative set "
    "of ICS attacks on a real Modbus TCP testbed. A working SCADA target actuating real "
    "hardware was built and confirmed end-to-end; the physical process was instrumented on a "
    "data path structurally independent of the network under attack; a seven-stage detection "
    "pipeline was implemented and calibrated against real data; seven representative attack "
    "classes were implemented against the same testbed; and a machine-learning classifier "
    "trained over the deterministic stages\u2019 own outputs reached 0.94 accuracy and 0.87 "
    "macro-F1.",
    "The central finding is architectural rather than statistical: separating the sensor "
    "ground-truth path from the network under attack is what makes physics-based detection "
    "meaningful rather than circular, and it is also precisely what creates this testbed\u2019s "
    "one unresolved structural gap \u2013 a single-laptop network has no way to exercise the "
    "source-IP-only attack class the project\u2019s own design defines. Closing that gap, not "
    "further calibration or additional data volume, is what would most change what this "
    "system can prove.",
]))
chapters.append(subheading("Future Scope"))
chapters.append(bullets([
    "Add a genuinely separate, non-allowlisted attacker host, so that source-IP-only attacks "
    "(unauthorized actuation, write-flood) can be trained and evaluated meaningfully.",
    "Run a full evaluation suite \u2013 per-class precision/recall/F1, an overall false-positive "
    "rate under sustained normal operation, and a Stage-6 ablation quantifying the specific "
    "contribution of physics validation.",
    "Build the thermal model (Stage 6d), which needs a longer continuous recording than "
    "currently available to fit real thermal time constants.",
    "Tighten the false-data-injection tolerance calibration across a sweep of attack "
    "magnitudes, rather than the single extreme test performed so far.",
    "Resolve an open hardware ambiguity in the speed sensor\u2019s pulse-to-RPM calibration, "
    "either by direct inspection of the sensor firmware or an independent RPM reference.",
    "Deploy the finalised PLC program (with the FDIA mirror registers formally declared) to "
    "the Raspberry Pi for documentation completeness.",
    "Extend the protocol scope to IEC 60870-5-104 once the Modbus TCP pipeline is considered "
    "fully complete, modelling a control-centre-to-substation link.",
    "Reassess the machine-learning stage\u2019s shadow-mode status once the evaluation above and "
    "additional attack data are available.",
]))

with open(r'C:\Users\suhas\Major-Project\reports\_chapters_45.txt', 'w', encoding='utf-8') as f:
    f.write("".join(chapters))
print("Chapters 4-5 built. Blocks:", len(chapters))

CHAPTER_BODY_XML = "".join(chapters)

# ---------------------------------------------------------------------------
# 8. Splice chapter body into the document (between the Chapter-1 heading
#    pair, which stays as-is, and the existing REFERENCES heading).
# ---------------------------------------------------------------------------
start_marker = 'This is the Format for writing all chapters'
i_start = xml.find(start_marker)
p_start = xml.rfind('<w:p ', 0, i_start)

end_marker = '<w:pStyle w:val="Heading2"/><w:spacing w:before="71"/><w:ind w:left="779"/><w:jc w:val="center"/></w:pPr><w:r><w:t>REFERENCES</w:t></w:r>'
i_end = xml.find(end_marker)
assert i_end != -1, "REFERENCES heading marker not found"
p_end = xml.rfind('<w:p ', 0, i_end)

assert p_start != -1 and p_end != -1 and p_end > p_start
xml = xml[:p_start] + CHAPTER_BODY_XML + xml[p_end:]
print("Chapter body spliced in. Length:", len(xml))

with open(r'C:\Users\suhas\Major-Project\reports\_stage4.xml', 'w', encoding='utf-8') as f:
    f.write(xml)

# ---------------------------------------------------------------------------
# 9. References list
# ---------------------------------------------------------------------------
REFERENCES = [
    "Modbus Organization (2012) \u2018Modbus Application Protocol Specification V1.1b3\u2019, "
    "Modbus.org.",
    "Modbus Organization (2006) \u2018Modbus Messaging on TCP/IP Implementation Guide V1.0b\u2019, "
    "Modbus.org.",
    "International Electrotechnical Commission (2006) \u2018IEC 60870-5-104: Telecontrol "
    "Equipment and Systems \u2013 Part 5-104: Transmission Protocols\u2019, IEC Standard.",
    "OpenPLC Project \u2018OpenPLC v3 Runtime and Web-based IDE\u2019, openplc.org.",
    "Pedregosa, F. et al. (2011) \u2018Scikit-learn: Machine Learning in Python\u2019, Journal of "
    "Machine Learning Research, Vol.12, pp.2825\u20132830.",
    "Fotek Controls Co. Ltd, \u2018SSR-40DA Solid State Relay Datasheet\u2019.",
    "Allegro MicroSystems, \u2018ACS712: Fully Integrated, Hall-Effect-Based Linear Current "
    "Sensor IC Datasheet\u2019.",
    "Aosong Electronics, \u2018DHT11 Digital Temperature and Humidity Sensor Datasheet\u2019.",
]

def ref_para(idx, text):
    return (f'<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="460"/></w:tabs>'
            f'<w:spacing w:before="0" w:after="160" w:line="312" w:lineRule="auto"/>'
            f'<w:ind w:left="460" w:hanging="360"/><w:jc w:val="both"/></w:pPr>'
            f'{run(f"{idx}.", size=24)}<w:r><w:rPr><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>'
            f'<w:tab/></w:r>{run(text, size=24)}</w:p>')

refs_xml = "".join(ref_para(i + 1, t) for i, t in enumerate(REFERENCES))

start_marker = 'FORMAT FOR WRITING REFERENCES'
i_start = xml.find(start_marker)
p_after_heading = xml.find('</w:p>', i_start) + len('</w:p>')
end_marker = 'APPENDIX - I'
i_end = xml.find(end_marker)
p_end = xml.rfind('<w:p ', 0, i_end)
xml = xml[:p_after_heading] + refs_xml + xml[p_end:]
print("References list replaced. Length:", len(xml))

# ---------------------------------------------------------------------------
# 10. Appendix placeholder notes (text-only edits, drawings/anchors untouched)
# ---------------------------------------------------------------------------
xml = xml.replace(
    "<w:t>Plagiarism Report</w:t>",
    "<w:t>Plagiarism Report \u2013 to be attached separately once generated by the "
    "institution\u2019s plagiarism-check tool.</w:t>"
)
xml = xml.replace(
    "<w:t>Details of Publication</w:t>",
    "<w:t>Details of Publication (if any) \u2013 to be attached separately if a paper from this "
    "work is accepted for a conference or journal.</w:t>"
)

with open(r'C:\Users\suhas\Major-Project\reports\_stage5.xml', 'w', encoding='utf-8') as f:
    f.write(xml)
print("Stage 5 complete. Length:", len(xml))

# ---------------------------------------------------------------------------
# 11. Write final document.xml back into the unpacked template
# ---------------------------------------------------------------------------
OUT_DOC = r'C:\Users\suhas\AppData\Local\Temp\template_unpack\word\document.xml'
with open(OUT_DOC, 'w', encoding='utf-8') as f:
    f.write(xml)
print("document.xml written back to unpacked template.")

# ---------------------------------------------------------------------------
# 12. Register the Figure 3.1 image + relationship
# ---------------------------------------------------------------------------
media_dst = r'C:\Users\suhas\AppData\Local\Temp\template_unpack\word\media\image6.png'
shutil.copy(r'C:\Users\suhas\Major-Project\reports\figure_3_1_block_diagram.png', media_dst)

rels_path = r'C:\Users\suhas\AppData\Local\Temp\template_unpack\word\_rels\document.xml.rels'
with open(rels_path, 'r', encoding='utf-8') as f:
    rels = f.read()
new_rel = (f'<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/'
           f'relationships/image" Target="media/image6.png" Id="{FIGURE_RID}"/>')
rels = rels.replace('</Relationships>', new_rel + '</Relationships>')
with open(rels_path, 'w', encoding='utf-8') as f:
    f.write(rels)
print("Image relationship added:", FIGURE_RID)
