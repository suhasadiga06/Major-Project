# -*- coding: utf-8 -*-
"""Builds the condensed final report (.docx) on top of the college template's cover, certificate and declaration.

    python reports/final/build_docx.py            -> reports/SCADA_IDS_Final_Report_60pp.docx
Then run reports/final/finalize_docx.ps1 to update the TOC / list fields with Word and export a PDF.
"""
from __future__ import annotations

import copy
import pathlib
import re
import sys

import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = ROOT / "reports" / "SCADA_IDS_Final_Report.docx"
OUT = ROOT / "reports" / "SCADA_IDS_Final_Report_60pp.docx"

FONT = "Times New Roman"
BODY_LINE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5
BODY_AFTER = 8

REFS = {
    "modbus": "Modbus Organization, MODBUS Application Protocol Specification V1.1b3, 2012; and MODBUS Messaging on TCP/IP Implementation Guide V1.0b, 2006.",
    "stuxnet": "N. Falliere, L. O. Murchu, E. Chien, W32.Stuxnet Dossier, Symantec, Feb. 2011.",
    "langner": "R. Langner, “Stuxnet: Dissecting a Cyberwarfare Weapon,” IEEE Security & Privacy, vol. 9, no. 3, 2011.",
    "lee": "R. M. Lee, M. J. Assante, T. Conway, Analysis of the Cyber Attack on the Ukrainian Power Grid, E-ISAC and SANS ICS, Mar. 2016.",
    "eset": "A. Cherepanov, WIN32/INDUSTROYER: A new threat for industrial control systems, ESET, June 2017.",
    "triton": "A. Di Pinto, Y. Dragoni, A. Carcano, “TRITON: The First ICS Cyber Attack on Safety Instrument Systems,” Black Hat USA, 2018.",
    "cisa042": "CISA, FBI, EPA and MS-ISAC, Alert AA21-042A: Compromise of U.S. Water Treatment Facility, Feb. 2021.",
    "nist": "K. Stouffer et al., Guide to Operational Technology (OT) Security, NIST Special Publication 800-82 Rev. 3, Sept. 2023; and IEC 62443 series, Industrial communication networks – IT security for networks and systems.",
    "cheminod": "M. Cheminod, L. Durante, A. Valenzano, “Review of security issues in industrial networks,” IEEE Trans. Industrial Informatics, vol. 9, no. 1, 2013.",
    "mitchell": "R. Mitchell, I.-R. Chen, “A survey of intrusion detection techniques for cyber-physical systems,” ACM Computing Surveys, vol. 46, no. 4, 2014.",
    "goldenberg": "N. Goldenberg, A. Wool, “Accurate modeling of Modbus/TCP for intrusion detection in SCADA systems,” Int. J. Critical Infrastructure Protection, vol. 6, no. 2, pp. 63–75, 2013.",
    "cardenas": "A. A. Cárdenas et al., “Attacks against process control systems: risk assessment, detection, and response,” Proc. ACM ASIACCS, 2011.",
    "hadz": "D. Hadžiosmanović, R. Sommer, E. Zambon, P. H. Hartel, “Through the Eye of the PLC: Semantic Security Monitoring for Industrial Processes,” Proc. ACSAC, 2014.",
    "urbina": "D. I. Urbina et al., “Limiting the Impact of Stealthy Attacks on Industrial Control Systems,” Proc. ACM CCS, 2016.",
    "aoudi": "W. Aoudi, M. Iturbe, M. Almgren, “Truth Will Out: Departure-Based Process-Level Detection of Stealthy Attacks on Control Systems,” Proc. ACM CCS, 2018.",
    "morris": "T. Morris, W. Gao, “Industrial Control System Traffic Data Sets for Intrusion Detection Research,” in Critical Infrastructure Protection VIII, IFIP AICT vol. 441, Springer, 2014.",
    "goh": "J. Goh, S. Adepu, K. N. Junejo, A. Mathur, “A Dataset to Support Research in the Design of Secure Water Treatment Systems,” Proc. CRITIS, 2016.",
    "conti": "M. Conti, D. Donadel, F. Turrin, “A Survey on Industrial Control System Testbeds and Datasets for Security Research,” IEEE Commun. Surveys & Tutorials, vol. 23, no. 4, pp. 2248–2294, 2021.",
    "liu": "Y. Liu, P. Ning, M. K. Reiter, “False data injection attacks against state estimation in electric power grids,” ACM Trans. Information and System Security, vol. 14, no. 1, 2011.",
    "mathur": "A. P. Mathur, N. O. Tippenhauer, “SWaT: a water treatment testbed for research and training on ICS security,” Proc. CySWater, 2016.",
    "ahmed": "C. M. Ahmed, V. R. Palleti, A. P. Mathur, “WADI: a water distribution testbed for research in the design of secure cyber physical systems,” Proc. CySWATER, 2017.",
    "alves": "T. R. Alves, T. Morris, “OpenPLC: An IEC 61131-3 compliant open source industrial controller for cyber security research,” Computers & Security, vol. 78, pp. 364–379, 2018.",
    "iec104": "IEC 60870-5-104, Telecontrol equipment and systems – Part 5-104: Network access for IEC 60870-5-101 using standard transport profiles.",
    "sklearn": "F. Pedregosa et al., “Scikit-learn: Machine Learning in Python,” J. Machine Learning Research, vol. 12, pp. 2825–2830, 2011.",
    "geurts": "P. Geurts, D. Ernst, L. Wehenkel, “Extremely randomized trees,” Machine Learning, vol. 63, no. 1, pp. 3–42, 2006.",
    "breiman": "L. Breiman, “Random Forests,” Machine Learning, vol. 45, no. 1, pp. 5–32, 2001.",
}

ABSTRACT = [
    "Industrial control system (ICS) protocols such as Modbus TCP were designed for closed, trusted networks and provide no authentication, no encryption and no verification of where a command came from, so a malicious coil write is byte-for-byte identical to a legitimate operator command. This project aims to show that a layered intrusion detection system (IDS), grounded in an independent measurement of the physical process and backed by an active-defense layer, can detect and block such attacks on a real, physically actuated Modbus TCP control loop. The testbed is a Raspberry Pi 3B running OpenPLC v3 that switches a solid-state relay powering a 1 HP universal motor; an Arduino sensor hub measures motor-side voltage, current, temperature and speed and reaches the IDS laptop over a private USB-serial link that a network attacker cannot forge.",
    "The IDS runs seven stages on a 10 Hz feature frame: network policy, thresholds, rate of change, availability, sequence and replay, physics validation, and a tree-ensemble classifier trained on the other stages’ outputs. A false-data-injection bridge mirrors the real readings onto PLC registers so that tampering with PLC-reported values is detected against the serial ground truth, and a Modbus proxy, the Security Gateway, blocks non-allowlisted sources, replays and, after a physics alarm, all writes. The project defines measurable targets for eight objectives and evaluates them in eight experiments, of which four were completed on the recorded data, one in part and three not performed.",
    "The system is built and running, and every stage was calibrated from recorded data and verified on synthetic, recorded and live data. The final results are mixed, and the report states which targets were met. Met: injected false values were detected in 0.12–0.40 s, and the physics stage’s stealth margin equals its design tolerance (confirmed by four live ramps and an offline sweep of 38 windows); 68 of 73 labelled attack runs were credibly detected; and the gateway rejected every non-allowlisted write and replay in its tests, including 39 of 39 requests from a separate attack host in a final live session, while adding 0.6 ms on loopback. Not met or not demonstrated: the false-alarm target of one incident per hour per stage was not demonstrated (replay of 8.33 h of recordings gives upper bounds of 0.96 to 5.88 per hour per stage, inflated by unlabelled test activity), and the classifier meets neither target (macro-F1 0.69 on a chronological hold-out against 0.85, and 0.31, 0.56 and 0.33 on unseen recording days against 0.80). The speed-sensor scale, the mirrored-port test and the physical-desynchronisation test were not performed, and the hardware was frozen without a snubber, varistor or earth-fault detection; these are reported as limitations.",
]
SDG = ("SDG mapping: the project maps most directly to UN Sustainable Development Goal 9 (Industry, Innovation and Infrastructure), "
       "with supporting relevance to SDG 11 (Sustainable Cities and Communities), because Modbus "
       "controllers run water, building and other municipal services; and to SDG 4 (Quality Education) as reusable low-cost teaching material.")

ABBREV = [
    ("ADC", "Analogue-to-Digital Converter"), ("CPS", "Cyber-Physical System"), ("DHCP", "Dynamic Host Configuration Protocol"),
    ("DoS", "Denial of Service"), ("EMI", "Electromagnetic Interference"), ("FC", "Modbus Function Code"),
    ("FDIA", "False Data Injection Attack"), ("GPIO", "General-Purpose Input/Output"), ("HMI", "Human–Machine Interface"),
    ("ICS", "Industrial Control System"), ("IDS", "Intrusion Detection System"), ("IEC 104", "IEC 60870-5-104 telecontrol protocol"),
    ("MBAP", "Modbus Application Protocol header"), ("MCB", "Miniature Circuit Breaker"), ("ML", "Machine Learning"),
    ("MOSFET", "Metal-Oxide-Semiconductor Field-Effect Transistor"), ("OT", "Operational Technology"),
    ("PLC", "Programmable Logic Controller"), ("RCCB", "Residual Current Circuit Breaker"), ("RMS", "Root Mean Square"),
    ("RPM", "Revolutions Per Minute"), ("SCADA", "Supervisory Control and Data Acquisition"), ("SDG", "Sustainable Development Goal"),
    ("SSR", "Solid-State Relay"), ("SYN", "TCP synchronise segment"), ("TCP", "Transmission Control Protocol"),
]

# ------------------------------------------------------------------ helpers
cite_order: list[str] = []


def cite_sub(text: str) -> str:
    def rep(m):
        keys = [k.strip().lstrip("@") for k in m.group(1).split(";")]
        nums = []
        for k in keys:
            if k not in REFS:
                raise KeyError(k)
            if k not in cite_order:
                cite_order.append(k)
            nums.append(cite_order.index(k) + 1)
        return "[" + ", ".join(str(n) for n in sorted(nums)) + "]"

    return re.sub(r"\[(@[^\]]+)\]", rep, text)


def set_fonts(run, size=None, bold=None, italic=None, name=FONT, color=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), name)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)


TOK = re.compile(r"(==.+?==|\*\*.+?\*\*|\*[^*\s][^*]*?\*|`[^`]+`)")


def add_inline(par: Paragraph, text: str, size=12, bold=False, italic=False):
    text = cite_sub(text).replace("\\*", "\u0001").replace("\\|", "|")
    for part in TOK.split(text):
        if not part:
            continue
        if part.startswith("==") and part.endswith("==") and len(part) > 4:
            r = par.add_run(part[2:-2].replace("", "*"))
            set_fonts(r, size, bold, italic)
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            r = par.add_run(part[2:-2].replace("\u0001", "*"))
            set_fonts(r, size, True, italic)
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1].replace("\u0001", "*"))
            set_fonts(r, max(size - 1.5, 8), bold, italic, name="Consolas")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = par.add_run(part[1:-1].replace("\u0001", "*"))
            set_fonts(r, size, bold, True)
        else:
            r = par.add_run(part.replace("\u0001", "*"))
            set_fonts(r, size, bold, italic)


def fmt(par: Paragraph, align=None, before=0, after=BODY_AFTER, line=None, keep_next=False, left=None, hanging=None, keep_lines=False, page_break_before=False):
    pf = par.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line:
        pf.line_spacing = line
    if align is not None:
        par.alignment = align
    pf.keep_with_next = keep_next
    pf.keep_together = keep_lines
    pf.page_break_before = page_break_before
    if left is not None:
        pf.left_indent = Cm(left)
    if hanging is not None:
        pf.first_line_indent = Cm(-hanging)


def add_field(par: Paragraph, instr: str, size=11):
    def fc(t):
        r = par.add_run()
        e = OxmlElement("w:fldChar")
        e.set(qn("w:fldCharType"), t)
        r._element.append(e)
        return r

    fc("begin")
    r = par.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._element.append(it)
    fc("separate")
    r = par.add_run("Right-click and choose Update Field")
    set_fonts(r, size)
    fc("end")


def shade(cell, fill):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def cell_margins(table, top=30, bottom=30, left=70, right=70):
    tblPr = table._element.tblPr
    m = OxmlElement("w:tblCellMar")
    for side, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    tblPr.append(m)


class Builder:
    def __init__(self, doc: docx.Document):
        self.doc = doc
        self.text_width_cm = 21.0 - 2.5 - 2.0

    # ------------- block types
    def h1(self, text: str, page_break=True):
        p = self.doc.add_paragraph(style="Report Heading 1")
        if "|" in text:
            a, b = text.split("|", 1)
            r = p.add_run(a)
            set_fonts(r, 16, True, color=(0, 0, 0))
            r.add_break()
            r2 = p.add_run(b)
            set_fonts(r2, 16, True, color=(0, 0, 0))
        else:
            r = p.add_run(text)
            set_fonts(r, 16, True, color=(0, 0, 0))
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, before=0 if page_break else 16, after=14, keep_next=True, page_break_before=page_break)
        return p

    def h2(self, text: str):
        p = self.doc.add_paragraph(style="Report Heading 2")
        r = p.add_run(text)
        set_fonts(r, 13, True, color=(0, 0, 0))
        fmt(p, WD_ALIGN_PARAGRAPH.LEFT, before=10, after=5, keep_next=True)

    def h3(self, text: str):
        p = self.doc.add_paragraph(style="Report Heading 3")
        r = p.add_run(text)
        set_fonts(r, 12, True, color=(0, 0, 0))
        fmt(p, WD_ALIGN_PARAGRAPH.LEFT, before=8, after=4, keep_next=True)

    def para(self, text: str):
        p = self.doc.add_paragraph()
        add_inline(p, text)
        fmt(p, WD_ALIGN_PARAGRAPH.JUSTIFY, after=BODY_AFTER, line=BODY_LINE)

    def bullet(self, text: str):
        p = self.doc.add_paragraph()
        r = p.add_run("•\t")
        set_fonts(r, 12)
        add_inline(p, text)
        fmt(p, WD_ALIGN_PARAGRAPH.JUSTIFY, after=3, line=BODY_LINE, left=0.9, hanging=0.5)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(0.9))

    def caption(self, text: str, style: str):
        p = self.doc.add_paragraph(style=style)
        add_inline(p, text, size=10.5, bold=True)
        return p

    def table(self, rows: list[list[str]], caption: str | None, header=True, size=None, widths=None):
        if caption:
            cp = self.caption(caption, "Table Caption")
            fmt(cp, WD_ALIGN_PARAGRAPH.CENTER, before=8, after=4, keep_next=True)
        ncol = len(rows[0])
        t = self.doc.add_table(rows=len(rows), cols=ncol)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        tblPr = t._element.tblPr
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        tblPr.append(lay)
        cell_margins(t)
        fs = size or (8.5 if ncol >= 7 else 9.5)
        if widths is None:
            wts = []
            for c in range(ncol):
                longest = max(len(re.sub(r"[*`]", "", r[c])) for r in rows)
                avg = sum(len(re.sub(r"[*`]", "", r[c])) for r in rows) / len(rows)
                wts.append(max(6.0, min(60.0, 0.5 * longest + 0.5 * avg)) ** 0.85)
            tot = sum(wts)
            widths = [self.text_width_cm * w / tot for w in wts]
            mins = []
            for c in range(ncol):
                words = [w for r in rows for w in re.sub(r"[*`]", "", r[c]).split()]
                lw = max((len(w) for w in words), default=4)
                mins.append(min(lw * 0.19 * fs / 9.5 + 0.3, 5.0))
            if sum(mins) > self.text_width_cm:
                k = self.text_width_cm / sum(mins)
                mins = [m * k for m in mins]
            for _ in range(6):
                over = [i for i in range(ncol) if widths[i] < mins[i] - 1e-6]
                if not over:
                    break
                for i in over:
                    widths[i] = mins[i]
                room = [i for i in range(ncol) if i not in over and widths[i] > mins[i]]
                excess = sum(widths) - self.text_width_cm
                slack = sum(widths[i] - mins[i] for i in room)
                if excess > 0 and slack > 0:
                    for i in room:
                        widths[i] -= excess * (widths[i] - mins[i]) / slack
        for ri, row in enumerate(rows):
            tr = t.rows[ri]
            trPr = tr._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit")
            trPr.append(cs)
            if header and ri == 0:
                th = OxmlElement("w:tblHeader")
                trPr.append(th)
            for ci, val in enumerate(row):
                cell = tr.cells[ci]
                cell.width = Cm(widths[ci])
                cp = cell.paragraphs[0]
                is_h = header and ri == 0
                add_inline(cp, val, size=fs, bold=is_h)
                fmt(cp, WD_ALIGN_PARAGRAPH.CENTER if is_h else WD_ALIGN_PARAGRAPH.LEFT, after=0, line=1.0, keep_next=(ri < len(rows) - 1 and len(rows) <= 7))
                if is_h:
                    shade(cell, "E7E6E6")
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = Pt(6)
        return t

    def figure(self, caption: str, path: pathlib.Path, width_cm: float):
        p = self.doc.add_paragraph()
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, before=4, after=2, keep_next=True, line=1.0)
        cp = self.caption(caption, "Figure Caption")
        fmt(cp, WD_ALIGN_PARAGRAPH.CENTER, before=0, after=8)

    # ------------- markdown
    def render_md(self, text: str, first_h1_break=True, annex_first_break=False):
        lines = text.splitlines()
        i = 0
        buf: list[str] = []
        pending_caption: str | None = None
        seen_annex = False

        def flush():
            nonlocal buf
            if buf:
                self.para(" ".join(s.strip() for s in buf))
                buf = []

        while i < len(lines):
            ln = lines[i]
            s = ln.strip()
            if not s:
                flush()
                i += 1
                continue
            if s.startswith("# "):
                flush()
                title = s[2:]
                if title.startswith("ANNEXURE"):
                    self.h1(title, page_break=not seen_annex)
                    seen_annex = True
                else:
                    self.h1(title, page_break=True)
            elif s.startswith("### "):
                flush()
                self.h3(s[4:])
            elif s.startswith("## "):
                flush()
                self.h2(s[3:])
            elif s.startswith("!["):
                flush()
                m = re.match(r"!\[(.+?)\]\((.+?)\)\{([\d.]+)\}", s)
                self.figure(m.group(1), HERE / m.group(2), float(m.group(3)))
            elif re.match(r"^Table [A-Z0-9.]+: ", s) and next((l.strip() for l in lines[i + 1:] if l.strip()), "").startswith("|"):
                flush()
                pending_caption = s
            elif s.startswith("|"):
                flush()
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    row = lines[i].strip()
                    if re.match(r"^\|[\s\-:|]+\|$", row):
                        i += 1
                        continue
                    cells = re.split(r"(?<!\\)\|", row)[1:-1]
                    rows.append([c.strip() for c in cells])
                    i += 1
                self.table(rows, pending_caption)
                pending_caption = None
                continue
            elif s.startswith("- "):
                flush()
                self.bullet(s[2:])
            else:
                buf.append(ln)
            i += 1
        flush()


def renumber(texts: dict) -> dict:
    """Re-number tables and figures per chapter in order of appearance and rewrite in-text references."""
    mapping = {}
    for name in ("ch1", "ch2", "ch3", "ch4", "ch5"):
        chap = int(name[2:])
        nt = nf = 0
        for ln in texts[name].splitlines():
            m = re.match(r"^Table (\d+\.\d+): ", ln.strip())
            if m:
                nt += 1
                mapping["Table " + m.group(1)] = f"Table {chap}.{nt}"
            m = re.match(r"^!\[Figure (\d+\.\d+): ", ln.strip())
            if m:
                nf += 1
                mapping["Figure " + m.group(1)] = f"Figure {chap}.{nf}"
    pat = re.compile(r"(Table|Figure) (\d+\.\d+)")
    def sub(m):
        return mapping.get(m.group(0), m.group(0))
    return {k: pat.sub(sub, v) for k, v in texts.items()}


def strip_highlights(el):
    for r in el.iter(qn("w:r")):
        txt = "".join(t.text or "" for t in r.iter(qn("w:t")))
        if "USN" in txt or "Designation" in txt:
            continue
        rpr = r.find(qn("w:rPr"))
        if rpr is not None:
            for h in rpr.findall(qn("w:highlight")):
                rpr.remove(h)


def set_text_keep_format(par: Paragraph, text: str, size=12):
    runs = par.runs
    for r in runs[1:]:
        r._element.getparent().remove(r._element)
    if runs:
        runs[0].text = text
        runs[0].font.size = Pt(size)
        runs[0].font.highlight_color = None
    else:
        par.add_run(text)


def add_footer_pagenum(section):
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0] if section.footer.paragraphs else section.footer.add_paragraph()
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(p, "PAGE", size=11)
    for r in p.runs:
        set_fonts(r, 11)


def set_pgnum(section, fmt_name: str | None, start: int):
    sp = section._sectPr
    for e in sp.findall(qn("w:pgNumType")):
        sp.remove(e)
    e = OxmlElement("w:pgNumType")
    if fmt_name:
        e.set(qn("w:fmt"), fmt_name)
    e.set(qn("w:start"), str(start))
    sp.append(e)


USNS = ["1GA23EE054", "1GA23EE049", "1GA23EE061"]   # Suhas Adiga, Shreya M R, Yashas Gowda P R (always listed in this order)
GUIDE_DESIGNATION = "Associate Professor"


def fill_identity(body) -> int:
    """Replace the template's [USN] and Designation placeholders (cover, certificate, declaration, acknowledgement)
    and remove their highlight. Every [USN] group in the template lists the three students in the same order."""
    n = 0
    after_guide = False
    for r in body.iter(qn("w:r")):
        changed = False
        for t in r.iter(qn("w:t")):
            if not t.text:
                continue
            new = t.text
            while "[USN]" in new:
                new = new.replace("[USN]", USNS[n % 3], 1)
                n += 1
            new = new.replace("Name, Designation", "Dr. Ruma Sinha, " + GUIDE_DESIGNATION)
            new = new.replace("Designation of the Guide", GUIDE_DESIGNATION).replace("Designation", GUIDE_DESIGNATION)
            if after_guide and new == ". ":    # the declaration's sentence continues as ". " + "Department of ..."
                new = ", "
            after_guide = "Designation of the Guide" in t.text
            if new != t.text:
                t.text = new
                changed = True
        if changed:
            rpr = r.find(qn("w:rPr"))
            if rpr is not None:
                for h in rpr.findall(qn("w:highlight")):
                    rpr.remove(h)
    return n


def main() -> None:
    doc = docx.Document(str(TEMPLATE))
    body = doc.element.body
    kids = list(body)
    banner = copy.deepcopy(kids[120])           # GAT logo banner paragraph
    title_para = copy.deepcopy(kids[122])       # 'ACKNOWLEDGEMENT' title paragraph
    ack_kids = [copy.deepcopy(k) for k in kids[121:140]]  # ack body (blank/spacing + text)
    abs_title = kids[77]
    abs_p1, abs_p2 = kids[81], kids[82]

    # keep 0..82, ack block later; drop the rest except the final sectPr
    final_sect = kids[-1]
    for k in kids[83:-1]:
        body.remove(k)
    for k in kids[:83]:
        strip_highlights(k)

    # abstract text (3 paragraphs + SDG), 12 pt
    p1 = Paragraph(abs_p1, doc._body)
    p2 = Paragraph(abs_p2, doc._body)
    set_text_keep_format(p1, ABSTRACT[0], 12)
    extra = []
    for t in ABSTRACT[1:]:
        c = copy.deepcopy(abs_p1)
        abs_p1.addnext(c) if not extra else extra[-1].addnext(c)
        extra.append(c)
        set_text_keep_format(Paragraph(c, doc._body), t, 12)
    set_text_keep_format(p2, SDG, 12)
    for el in [abs_p1, *extra, abs_p2]:
        pp = Paragraph(el, doc._body)
        pp.paragraph_format.line_spacing = 1.2
        pp.paragraph_format.space_after = Pt(6)
        pp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for tt in body.iter(qn('w:t')):
        if tt.text and 'Name, Designation' in tt.text:
            tt.text = tt.text.replace('Name, Designation', 'Dr. Ruma Sinha, Designation')
    b = Builder(doc)

    # acknowledgement page: banner (page break before) + copied paragraphs
    def add_banner(page_break=True):
        el = copy.deepcopy(banner)
        body.insert(list(body).index(final_sect), el)
        if page_break:
            Paragraph(el, doc._body).paragraph_format.page_break_before = True
        return el

    add_banner()
    for k in ack_kids[1:]:
        body.insert(list(body).index(final_sect), k)
        strip_highlights(k)

    # custom caption styles
    for name in ("Table Caption", "Figure Caption"):
        st = doc.styles.add_style(name, 1)
        st.base_style = doc.styles["Normal"]
        st.font.name = FONT
        st.font.size = Pt(10)
        st.font.bold = True
        st.paragraph_format.keep_with_next = name == "Table Caption"
    for lvl, size, ol in (("Report Heading 1", 16, 0), ("Report Heading 2", 13, 1), ("Report Heading 3", 12, 2)):
        st = doc.styles.add_style(lvl, 1)
        st.base_style = doc.styles["Normal"]
        st.font.name = FONT
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        st.paragraph_format.keep_with_next = True
        ppr = st.element.get_or_add_pPr()
        o = OxmlElement("w:outlineLvl")
        o.set(qn("w:val"), str(ol))
        ppr.append(o)

    def front_title(text):
        add_banner()
        p = doc.add_paragraph()
        r = p.add_run(text)
        set_fonts(r, 16, True)
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, before=2, after=4)
        return p

    for sid, ind, bold in (("TOC1", 0.0, True), ("TOC2", 0.6, False)):
        st = next((x for x in doc.styles if x.style_id == sid), None)
        if st is None:
            continue
        st.font.name = FONT
        st.font.size = Pt(10)
        st.font.bold = bold
        st.paragraph_format.space_after = Pt(0)
        st.paragraph_format.space_before = Pt(0)
        st.paragraph_format.line_spacing = 1.0
        st.paragraph_format.left_indent = Cm(ind)
    front_title("TABLE OF CONTENTS")
    p = doc.add_paragraph()
    add_field(p, 'TOC \\h \\z \\t "Report Heading 1,1,Report Heading 2,2"', size=12)
    front_title("LIST OF FIGURES")
    p = doc.add_paragraph()
    add_field(p, 'TOC \\h \\z \\t "Figure Caption,1"', size=12)
    front_title("LIST OF TABLES")
    p = doc.add_paragraph()
    add_field(p, 'TOC \\h \\z \\t "Table Caption,1"', size=12)
    front_title("ABBREVIATIONS USED")
    b.table([[a, d] for a, d in ABBREV], None, header=False, size=11, widths=[3.2, 12.8])

    # ---- section break: front matter ends, body starts
    doc.add_section(WD_SECTION.NEW_PAGE)
    front_sec = doc.sections[-2]
    set_pgnum(front_sec, "lowerRoman", 1)
    add_footer_pagenum(front_sec)
    main_sec = doc.sections[-1]
    main_sec.left_margin, main_sec.right_margin = Cm(2.5), Cm(2.0)
    main_sec.top_margin, main_sec.bottom_margin = Cm(2.3), Cm(2.2)
    main_sec.footer_distance = Cm(1.0)
    set_pgnum(main_sec, "decimal", 1)
    main_sec.footer.is_linked_to_previous = True

    # ---- chapters
    texts = {n: (HERE / f"{n}.md").read_text(encoding="utf-8") for n in ("ch1", "ch2", "ch3", "ch4", "ch5", "annex")}
    texts = renumber(texts)
    for name in ("ch1", "ch2", "ch3", "ch4", "ch5"):
        b.render_md(texts[name])

    # references
    annex_text = texts["annex"]
    # render annex first into a temporary list so citation order (none in annex) is stable
    b.h1("REFERENCES", page_break=True)
    ref_pars = []
    for n, k in enumerate(cite_order, 1):
        p = doc.add_paragraph()
        r = p.add_run(f"[{n}]\t")
        set_fonts(r, 11)
        add_inline(p, REFS[k], size=11)
        fmt(p, WD_ALIGN_PARAGRAPH.JUSTIFY, after=4, line=1.1, left=1.0, hanging=1.0)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(1.0))
        ref_pars.append(p)

    b.render_md(annex_text)

    # appendices required by the template
    for t, note in (("APPENDIX – I: PLAGIARISM REPORT", "The plagiarism report generated from the final text is to be inserted here."),
                    ("APPENDIX – II: DETAILS OF PUBLICATION", "Details of any publication arising from this work (title, venue, status) are to be inserted here.")):
        b.h1(t, page_break=True)
        p = doc.add_paragraph()
        r = p.add_run(note)
        set_fonts(r, 12, italic=True)
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, before=60)

    # Appendix III: the A4 poster, on a page of its own with narrow margins so that it stays legible
    poster_sec = doc.add_section(WD_SECTION.NEW_PAGE)
    poster_sec.top_margin, poster_sec.bottom_margin = Cm(1.2), Cm(1.5)
    poster_sec.left_margin, poster_sec.right_margin = Cm(1.0), Cm(1.0)
    poster_sec.footer_distance = Cm(0.7)
    for e in poster_sec._sectPr.findall(qn("w:pgNumType")):     # keep numbering continuous
        e.attrib.pop(qn("w:start"), None)
    poster_sec.footer.is_linked_to_previous = True
    hp = b.h1("APPENDIX – III: POSTER", page_break=False)
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(6)
    pp = doc.add_paragraph()
    fmt(pp, WD_ALIGN_PARAGRAPH.CENTER, before=0, after=0, line=1.0)
    pp.add_run().add_picture(str(ROOT / "reports" / "poster" / "SCADA_IDS_Poster_A4.png"), height=Cm(25.0))

    for sec in doc.sections:                    # the template's body sections are US Letter; the report is A4 throughout
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    doc.core_properties.title = "Physics-Informed Multi-Stage Intrusion Detection System for SCADA/Modbus Networks"
    doc.core_properties.author = "Suhas Adiga, Shreya M R, Yashas Gowda P R"
    filled = fill_identity(doc.element.body)
    assert filled == 15, f"expected 15 [USN] placeholders, filled {filled}"
    doc.save(str(OUT))
    print("saved", OUT, "refs:", len(cite_order))


if __name__ == "__main__":
    main()
