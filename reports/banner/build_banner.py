"""Build the Open Day banner (36 in x 24 in, landscape) following the GAT Open Day poster template.

Run:  python reports/banner/build_banner.py
Out:  reports/banner/SCADA_IDS_Open_Day_Banner.pptx
Numbers come from reports/final/ch4.md / ch5.md (Tables 4.10, 4.11 and the detection matrix).
"""
import copy
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

HERE = Path(__file__).parent

# template palette
NAVY, BLUE, ICE, GREEN = "092B49", "1266B1", "BEE6F8", "23975B"
BG, BAR, EDGE, INK = "F4F8FC", "E8F2FA", "CDDCE9", "23313D"
# accents (match the pipeline figure in the report)
AMBER, AMBER_T = "D98E04", "FFF1D6"
PURPLE, PURPLE_T = "6D4AC8", "EEE9FF"
RED, RED_T = "C0392B", "FDECEA"
GREEN_T, BLUE_T = "E4F5EC", "E8F2FA"
HEAD, BODY = "Verdana", "Calibri"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(36), Inches(24)
slide = prs.slides.add_slide(prs.slide_layouts[6])
slide.background.fill.solid()
slide.background.fill.fore_color.rgb = RGBColor.from_string(BG)


def rgb(h):
    return RGBColor.from_string(h)


def shadow(shape, blur=10, dist=4, alpha=18):
    spPr = shape._element.spPr
    for e in spPr.findall(qn("a:effectLst")):
        spPr.remove(e)
    eff = etree.SubElement(spPr, qn("a:effectLst"))
    sh = etree.SubElement(eff, qn("a:outerShdw"), blurRad=str(blur * 12700), dist=str(dist * 12700),
                          dir="5400000", algn="t", rotWithShape="0")
    c = etree.SubElement(sh, qn("a:srgbClr"), val="092B49")
    etree.SubElement(c, qn("a:alpha"), val=str(alpha * 1000))


def box(x, y, w, h, fill, line=None, lw=1.5, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12, sh=False, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = min(0.5, radius / min(w, h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(lw)
    else:
        s.line.fill.background()
    if sh:
        shadow(s)
    if name:
        s.name = name
    s.text_frame.text = ""
    return s


def text(x, y, w, h, paras, anchor="t", name=None, wrap=True):
    """paras: list of dicts {runs:[(text, {size,bold,color,font,italic})], align, space_after, bullet, line}."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[p.get("align", "l")]
        if "space_after" in p:
            para.space_after = Pt(p["space_after"])
        if "line" in p:
            para.line_spacing = p["line"]
        if p.get("bullet"):
            pPr = para._p.get_or_add_pPr()
            ind = int(p.get("indent", 0.42) * 914400)
            pPr.set("marL", str(ind))
            pPr.set("indent", str(-ind))
            bc = etree.SubElement(pPr, qn("a:buClr"))
            etree.SubElement(bc, qn("a:srgbClr"), val=p.get("bullet_color", BLUE))
            etree.SubElement(pPr, qn("a:buFont"), typeface="Arial")
            etree.SubElement(pPr, qn("a:buChar"), char="•")
        for t, f in p["runs"]:
            r = para.add_run()
            r.text = t
            r.font.size = Pt(f.get("size", 28))
            r.font.bold = f.get("bold", False)
            r.font.italic = f.get("italic", False)
            r.font.name = f.get("font", BODY)
            r.font.color.rgb = rgb(f.get("color", INK))
    return tb


def P(t, size=28, bold=False, color=INK, font=BODY, align="l", **kw):
    return dict(runs=[(t, dict(size=size, bold=bold, color=color, font=font))], align=align, **kw)


def card(x, y, w, h, title, tint=None):
    """Template card: white rounded panel, blue left stripe, Verdana caps heading."""
    box(x, y, w, h, "FFFFFF", EDGE, 1.2, radius=0.28, sh=True, name=f"Card {title}")
    box(x, y + 0.02, 0.2, h - 0.04, BLUE, shape=MSO_SHAPE.RECTANGLE, name=f"Stripe {title}")
    text(x + 0.6, y + 0.3, w - 0.9, 0.8, [P(title, 40, True, NAVY, HEAD)], name=f"Heading {title}")


def arrow(x, y, w=0.46, h=0.42, color=NAVY, shape=MSO_SHAPE.RIGHT_ARROW, rot=0):
    a = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    a.fill.solid()
    a.fill.fore_color.rgb = rgb(color)
    a.line.fill.background()
    a.rotation = rot
    return a


# ------------------------------------------------------------------ header
box(0, 0, 36, 3.0, NAVY, shape=MSO_SHAPE.RECTANGLE, name="Header")
box(0.7, 0.2, 4.45, 2.6, "FFFFFF", radius=0.15, name="Logo panel")
slide.shapes.add_picture(str(HERE / "gat_logo.png"), Inches(0.85), Inches(0.3), height=Inches(2.4)).name = "GAT logo"
text(5.8, 0.34, 29.6, 1.5, [P("GLOBAL ACADEMY OF TECHNOLOGY", 84, True, "FFFFFF", HEAD, "c")], anchor="m", name="Institute")
text(5.8, 1.85, 29.6, 0.85, [P("Department of Electrical and Electronics Engineering", 46, True, ICE, HEAD, "c")],
     anchor="m", name="Department")

# ------------------------------------------------------------------ title card + SDG tiles
box(0.6, 3.3, 34.8, 2.4, "FFFFFF", EDGE, 1.2, radius=0.3, sh=True, name="Title card")
text(1.2, 3.3, 26.2, 2.4, [
    P("PHYSICS-INFORMED MULTI-STAGE INTRUSION", 58, True, NAVY, HEAD, line=1.0),
    P("DETECTION SYSTEM FOR SCADA / MODBUS NETWORKS", 58, True, NAVY, HEAD, line=1.0),
], anchor="m", name="Project title")

text(26.9, 3.42, 8.3, 0.4, [P("SUSTAINABLE DEVELOPMENT GOALS", 17, True, GREEN, HEAD, "r")], name="SDG caption")
sdgs = [("9", "Industry,\nInnovation", "F36D25"), ("11", "Sustainable\nCities", "F99D26"), ("4", "Quality\nEducation", "C5192D")]
for i, (n, lab, col) in enumerate(sdgs):
    tx = 29.95 + i * 1.75
    b = box(tx, 3.9, 1.6, 1.6, col, radius=0.08, name=f"SDG {n}")
    dark = col == "FCC30B"
    text(tx, 3.93, 1.6, 0.75, [P(n, 36, True, "1A1A1A" if dark else "FFFFFF", HEAD, "c")], anchor="m", name=f"SDG {n} number")
    text(tx, 4.62, 1.6, 0.8, [dict(runs=[(lab, dict(size=14, bold=True, color="1A1A1A" if dark else "FFFFFF", font=BODY))],
                                  align="c", line=0.9)], anchor="t", name=f"SDG {n} label")

# ------------------------------------------------------------------ team bar
box(0.6, 5.95, 34.8, 1.5, BAR, EDGE, 1.2, radius=0.2, sh=True, name="Team bar")
text(1.2, 5.95, 24.5, 1.5, [
    dict(runs=[("PROJECT NO. 6   |   TEAM", dict(size=26, bold=True, color=BLUE, font=HEAD))], space_after=2),
    dict(runs=[("Suhas Adiga (1GA23EE054)   •   Shreya M R (1GA23EE049)   •   Yashas Gowda P R (1GA23EE061)",
                dict(size=32, bold=True, color=NAVY, font=BODY))]),
], anchor="m", name="Team")
text(25.9, 5.95, 9.0, 1.5, [
    dict(runs=[("GUIDE", dict(size=26, bold=True, color=BLUE, font=HEAD))], align="r", space_after=2),
    dict(runs=[("Dr. Ruma Sinha, Associate Professor", dict(size=32, bold=True, color=NAVY, font=BODY))], align="r"),
], anchor="m", name="Guide")

# ------------------------------------------------------------------ row 1: abstract / problem / objectives
R1Y, R1H = 7.8, 6.1
card(0.6, R1Y, 11.0, R1H, "ABSTRACT")
text(1.2, R1Y + 1.2, 10.1, R1H - 1.4, [
    P("Modbus TCP, the protocol behind many SCADA systems, has no authentication, so a malicious command looks "
      "identical to an operator’s. We built a real control loop, a Raspberry Pi running OpenPLC that switches a "
      "1 HP motor, and a seven-stage intrusion detection system around it. An Arduino sensor hub measures voltage, "
      "current, temperature and speed over a private USB link the attacker cannot reach, so the IDS checks what the "
      "PLC reports against what the motor is really doing. A Security Gateway then turns detection into blocking. Tested against eight attack types.",
      28, line=1.02),
], name="Abstract text")

card(12.1, R1Y, 11.0, R1H, "PROBLEM STATEMENT")
text(12.7, R1Y + 1.2, 10.1, R1H - 1.4, [
    P("Modbus has no authentication or encryption: any host that reaches the PLC can write its coils and registers.",
      28, bullet=True, space_after=9, line=1.0),
    P("A malicious write is byte-for-byte identical to a legitimate command, so network-only monitoring cannot tell them apart.",
      28, bullet=True, space_after=9, line=1.0),
    P("False data injection, as in Stuxnet, hides an attack by spoofing the values operators see.",
      28, bullet=True, space_after=9, line=1.0),
    P("Detection alone is not enough: attacks must be blocked, not only logged.", 28, bullet=True, line=1.0),
], name="Problem text")

card(23.6, R1Y, 11.8, R1H, "OBJECTIVES")
text(24.2, R1Y + 1.2, 10.9, R1H - 1.4, [
    P("Build a real Modbus TCP target that switches real hardware", 28, bullet=True, space_after=8, line=1.0),
    P("Sense the process independently of the network (V, I, temperature, RPM)", 28, bullet=True, space_after=8, line=1.0),
    P("Run a seven-stage detection pipeline live at 10 Hz", 28, bullet=True, space_after=8, line=1.0),
    P("Detect the attack library, including false data injection", 28, bullet=True, space_after=8, line=1.0),
    P("Show what physical evidence adds to network-only detection", 28, bullet=True, space_after=8, line=1.0),
    P("Classify attacks with ML and enforce with an active-defense gateway", 28, bullet=True, line=1.0),
], name="Objectives text")

# ------------------------------------------------------------------ row 2
R2Y, R2H = 14.25, 7.6
MX, MW = 0.6, 15.4
card(MX, R2Y, MW, R2H, "METHODOLOGY / WORKFLOW")

LX, LW = MX + 0.6, MW - 1.0          # lane x / width (14.4)


def node(x, y, w, h, title, sub, fill, line, tcol=NAVY, tsize=22, ssize=18):
    box(x, y, w, h, fill, line, 2.5, radius=0.14, name=f"Node {title}")
    text(x + 0.08, y, w - 0.16, h, [P(title, tsize, True, tcol, BODY, "c", line=0.95),
                                   P(sub, ssize, False, INK, BODY, "c", line=0.95)], anchor="m", name=f"Label {title}")


# lane A: attack path and plant
ay = R2Y + 1.1
text(LX, ay, LW, 0.35, [P("ATTACK PATH AND PLANT", 17, True, BLUE, HEAD)], name="Lane A label")
nw, gap = 2.5, (LW - 5 * 2.5) / 4
laneA = [("Kali laptop", "attack scripts", RED_T, RED), ("Security Gateway", "Modbus proxy", PURPLE_T, PURPLE),
         ("Raspberry Pi", "OpenPLC, coil 0", BLUE_T, BLUE), ("D4184 + SSR", "relay driver", BLUE_T, BLUE),
         ("1 HP motor", "runs unloaded", BLUE_T, BLUE)]
for i, (t, s, f, l) in enumerate(laneA):
    x = LX + i * (nw + gap)
    node(x, ay + 0.42, nw, 1.35, t, s, f, l)
    if i < 4:
        arrow(x + nw + (gap - 0.4) / 2, ay + 0.42 + 0.47, 0.4, 0.4, PURPLE if i == 0 else NAVY)

# lane B: sensing and IDS
by = ay + 1.95
text(LX, by, LW, 0.35, [P("INDEPENDENT SENSING AND DETECTION", 17, True, BLUE, HEAD)], name="Lane B label")
bw = [3.5, 3.5, 2.8, 2.8]
bgap = (LW - sum(bw)) / 3
laneB = [("Arduino sensor hub", "V · I · Temp · RPM", GREEN_T, GREEN), ("IDS laptop", "10 Hz feature frame", GREEN_T, GREEN),
         ("Fusion", "ok / alert / skip", GREEN_T, GREEN), ("Dashboard", "+ lockdown trigger", AMBER_T, AMBER)]
bx = LX
for i, (t, s, f, l) in enumerate(laneB):
    node(bx, by + 0.42, bw[i], 1.2, t, s, f, l)
    if i < 3:
        label = "USB-serial" if i == 0 else None
        arrow(bx + bw[i] + (bgap - 0.4) / 2, by + 0.42 + 0.4, 0.4, 0.4, GREEN)
    bx += bw[i] + bgap

# the seven stages
sy = by + 1.8
text(LX, sy, LW, 0.35, [P("SEVEN DETECTION STAGES", 17, True, BLUE, HEAD)], name="Stage label")
stages = [("1", "Network\npolicy"), ("2", "Threshold"), ("3", "Rate of\nchange"), ("4", "Avail-\nability"),
          ("5", "Sequence\n/ replay"), ("6", "Physics\nvalidation"), ("7", "ML\nclassifier")]
cw = 1.95
cg = (LW - 7 * cw) / 6
for i, (n, lab) in enumerate(stages):
    x = LX + i * (cw + cg)
    phys, ml = n == "6", n == "7"
    fill, line = (AMBER_T, AMBER) if phys else ((PURPLE_T, PURPLE) if ml else ("FFFFFF", BLUE))
    box(x, sy + 0.4, cw, 1.3, fill, line, 2.5 if (phys or ml) else 1.8, radius=0.12, name=f"Stage {n}")
    text(x, sy + 0.4, cw, 1.3, [P("S" + n, 22, True, line if (phys or ml) else BLUE, HEAD, "c", line=0.9),
                                dict(runs=[(lab.replace("\n", " ") if False else lab, dict(size=17, bold=True, color=INK, font=BODY))],
                                     align="c", line=0.85)], anchor="m", name=f"Stage {n} text")

# lockdown strip
ly = sy + 1.82
box(LX, ly, LW, 0.62, PURPLE_T, PURPLE, 1.8, radius=0.1, name="Lockdown strip")
text(LX + 0.2, ly, LW - 0.4, 0.62, [dict(runs=[
    ("Physics alarm  →  lockdown:", dict(size=20, bold=True, color=PURPLE, font=BODY)),
    ("  the gateway rejects every write until an operator clears it", dict(size=20, bold=False, color=INK, font=BODY))],
    align="c")], anchor="m", name="Lockdown text")

# ---- results
RX, RW = MX + MW + 0.5, 10.4
card(RX, R2Y, RW, R2H, "EXPERIMENTAL RESULTS")
tiles = [("0.12–0.40 s", "to detect injected false values"), ("93%", "of labelled attack runs detected (68 of 73)"),
         ("39 of 39", "requests from a separate attacker host blocked"), ("0.6 ms", "gateway delay per request (loopback)")]
tw, th = 4.55, 1.35
for i, (big, small) in enumerate(tiles):
    x = RX + 0.6 + (i % 2) * (tw + 0.2)
    y = R2Y + 1.2 + (i // 2) * (th + 0.15)
    box(x, y, tw, th, BLUE_T, EDGE, 1.2, radius=0.14, name=f"Stat {i + 1}")
    text(x + 0.12, y + 0.06, tw - 0.24, 0.68, [P(big, 36, True, BLUE, HEAD, "c")], anchor="m", name=f"Stat {i + 1} value")
    text(x + 0.18, y + 0.76, tw - 0.36, 0.55, [P(small, 17, False, INK, BODY, "c", line=0.9)], anchor="t", name=f"Stat {i + 1} label")

cy = R2Y + 1.2 + 2 * th + 0.15 + 0.3
text(RX + 0.6, cy, RW - 1.0, 0.4, [P("Runs caught by the intended stage", 20, True, NAVY, BODY)], name="Chart title")
rows = [("Port scan", 11, 11, "S1"), ("Read flood", 5, 5, "S4"), ("Conn. flood", 5, 5, "S4"), ("Replay", 18, 19, "S5"),
        ("False data", 16, 17, "S6"), ("Slow creep", 4, 4, "S6"), ("Write flood", 6, 6, "S5"), ("Unauth. write", 3, 6, "S5")]
rh = 0.34
lab_w, bar_x = 2.35, RX + 0.6 + 2.5
bar_w = RW - 1.0 - 2.5 - 1.5
for i, (nm, k, n, st) in enumerate(rows):
    y = cy + 0.45 + i * rh
    text(RX + 0.6, y, lab_w, rh, [P(nm, 16, False, INK, BODY, "r")], anchor="m", name=f"Bar label {nm}")
    box(bar_x, y + 0.06, bar_w, rh - 0.12, "E6EDF4", shape=MSO_SHAPE.RECTANGLE, name=f"Bar track {nm}")
    full = k == n
    box(bar_x, y + 0.06, bar_w * k / n, rh - 0.12, GREEN if full else AMBER, shape=MSO_SHAPE.RECTANGLE, name=f"Bar {nm}")
    text(bar_x + bar_w + 0.15, y, 1.3, rh, [P(f"{k}/{n}  {st}", 16, True, GREEN if full else AMBER, BODY)], anchor="m",
         name=f"Bar value {nm}")

# ---- conclusion card
CX, CW = RX + RW + 0.5, 35.4 - (RX + RW + 0.5)
card(CX, R2Y, CW, R2H, "CONCLUSION")
text(CX + 0.6, R2Y + 1.2, CW - 0.9, R2H - 1.3, [
    P("A real, physically actuated Modbus loop with a seven-stage IDS running live.", 28, bullet=True, space_after=10, line=1.0),
    P("Independent sensors expose false data that network-only checks miss, down to the design tolerance.", 28,
      bullet=True, space_after=10, line=1.0),
    P("The gateway blocked every non-allowlisted write and replay in testing.", 28, bullet=True, space_after=10, line=1.0),
    P("A physics alarm locks every write until an operator clears it.", 28, bullet=True,
      space_after=10, line=1.0),
    P("Low-cost, open-source and documented for reuse.", 28, bullet=True, line=1.0),
], name="Conclusion text")

# ------------------------------------------------------------------ bottom strip
SY, SH = 22.2, 1.3
box(0.6, SY, 15.4, SH, "FFFFFF", EDGE, 1.2, radius=0.2, sh=True, name="Applications box")
text(1.0, SY, 14.7, SH, [dict(runs=[
    ("APPLICATIONS  ", dict(size=22, bold=True, color=BLUE, font=HEAD)),
    ("Power and water utilities  •  Substations and pumping stations  •  Factory and building automation  •  ICS security labs",
     dict(size=24, color=NAVY, bold=True, font=BODY))], line=1.0)], anchor="m", name="Applications")
box(16.5, SY, 18.9, SH, "FFFFFF", EDGE, 1.2, radius=0.2, sh=True, name="Conclusion strip")
text(16.9, SY, 18.1, SH, [dict(runs=[
    ("CONCLUSION  ", dict(size=22, bold=True, color=BLUE, font=HEAD)),
    ("Physical evidence plus an active gateway detects and blocks Modbus attacks, including stealthy false data, "
     "that network-only monitoring misses.", dict(size=24, color=NAVY, bold=True, font=BODY))], line=1.0)],
     anchor="m", name="Conclusion line")

box(0, 23.7, 36, 0.3, NAVY, shape=MSO_SHAPE.RECTANGLE, name="Footer bar")

out = HERE / "SCADA_IDS_Open_Day_Banner.pptx"
prs.save(out)
print("saved", out)
