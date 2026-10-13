"""A4 (portrait) project poster for Appendix III of the final report.

Run:  python reports/poster/build_poster.py      -> reports/poster/SCADA_IDS_Poster_A4.pptx
Then: powershell reports/poster/export_poster.ps1 -> .png (300 dpi) and .pdf

Reuses the drawing helpers from reports/banner/build_banner.py. Numbers are from reports/final/ch4.md and ch5.md.
"""
from pathlib import Path

HERE = Path(__file__).parent
BANNER = HERE.parent / "banner"
_src = (BANNER / "build_banner.py").read_text(encoding="utf8").split("# ------------------------------------------------------------------ header")[0]
exec(compile(_src, "build_banner_helpers", "exec"))

DARK = "061A2E"
CYAN, LIME, GOLD, HOT = "3DD6F5", "2ED47A", "FFB020", "FF4D4D"
MONO = "Courier New"
W, H = 8.27, 11.69
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
LM = 0.2                      # page margin
CW = W - 2 * LM               # content width (7.87)


def pcard(x, y, w, h, title, stripe=BLUE):
    box(x, y, w, h, "FFFFFF", EDGE, 0.75, radius=0.1, sh=True, name=f"Card {title}")
    box(x, y + 0.01, 0.055, h - 0.02, stripe, shape=MSO_SHAPE.RECTANGLE, name=f"Stripe {title}")
    text(x + 0.17, y + 0.07, w - 0.3, 0.26, [P(title, 10, True, NAVY, HEAD)], name=f"Heading {title}")


# ------------------------------------------------------------------ header
box(0, 0, W, 1.0, NAVY, shape=MSO_SHAPE.RECTANGLE, name="Header")
box(0.2, 0.1, 1.3, 0.8, "FFFFFF", radius=0.06, name="Logo panel")
slide.shapes.add_picture(str(BANNER / "gat_logo.png"), Inches(0.26), Inches(0.14), height=Inches(0.72)).name = "GAT logo"
text(1.65, 0.1, 6.4, 0.55, [P("GLOBAL ACADEMY OF TECHNOLOGY", 19, True, "FFFFFF", HEAD, "c")], anchor="m", name="Institute")
text(1.65, 0.62, 6.4, 0.3, [P("Department of Electrical and Electronics Engineering", 10.5, True, ICE, HEAD, "c")], anchor="m", name="Department")

# ------------------------------------------------------------------ title + SDGs
box(LM, 1.1, CW, 1.05, "FFFFFF", EDGE, 0.75, radius=0.1, sh=True, name="Title card")
text(0.4, 1.1, 5.4, 1.05, [P("PHYSICS-INFORMED MULTI-STAGE", 14, True, NAVY, HEAD, line=1.0),
                           P("INTRUSION DETECTION SYSTEM", 14, True, NAVY, HEAD, line=1.0),
                           P("FOR SCADA / MODBUS NETWORKS", 14, True, BLUE, HEAD, line=1.0)], anchor="m", name="Project title")
text(5.95, 1.16, 2.0, 0.18, [P("SUSTAINABLE DEVELOPMENT GOALS", 5.5, True, GREEN, HEAD, "c")], name="SDG caption")
for i, (n, lab, col) in enumerate([("9", "Industry,\nInnovation", "F36D25"), ("11", "Sustainable\nCities", "F99D26"),
                                   ("4", "Quality\nEducation", "C5192D")]):
    tx = 5.95 + i * 0.68
    box(tx, 1.38, 0.62, 0.65, col, radius=0.04, name=f"SDG {n}")
    text(tx, 1.4, 0.62, 0.32, [P(n, 14, True, "FFFFFF", HEAD, "c")], anchor="m", name=f"SDG {n} number")
    text(tx, 1.72, 0.62, 0.3, [dict(runs=[(lab, dict(size=5.5, bold=True, color="FFFFFF", font=BODY))], align="c", line=0.9)],
         name=f"SDG {n} label")

# ------------------------------------------------------------------ team
box(LM, 2.25, CW, 0.55, BAR, EDGE, 0.75, radius=0.08, name="Team bar")
text(0.4, 2.25, 5.2, 0.55, [
    dict(runs=[("PROJECT NO. 6   |   TEAM", dict(size=7, bold=True, color=BLUE, font=HEAD))]),
    dict(runs=[("Suhas Adiga (1GA23EE054) • Shreya M R (1GA23EE049) • Yashas Gowda P R (1GA23EE061)",
                dict(size=8.5, bold=True, color=NAVY, font=BODY))])], anchor="m", name="Team")
text(5.3, 2.25, 2.75, 0.55, [
    dict(runs=[("GUIDE", dict(size=7, bold=True, color=BLUE, font=HEAD))], align="r"),
    dict(runs=[("Dr. Ruma Sinha, Associate Professor", dict(size=8.5, bold=True, color=NAVY, font=BODY))], align="r")],
     anchor="m", name="Guide")

# ------------------------------------------------------------------ hook band
box(LM, 2.9, CW, 0.92, DARK, shape=MSO_SHAPE.RECTANGLE, name="Hook band")
text(0.4, 2.93, 4.6, 0.62, [P("A HACKER’S COMMAND", 17, True, "FFFFFF", HEAD, line=0.95),
                            P("LOOKS JUST LIKE YOURS.", 17, True, GOLD, HEAD, line=0.95)], anchor="m", name="Hook")
text(0.4, 3.55, 4.8, 0.22, [P("So we stopped trusting the network and started trusting physics.", 9, True, CYAN, BODY)],
     anchor="m", name="Subline")
box(5.35, 2.98, 2.62, 0.76, "0D2C4A", GOLD, 1.25, radius=0.06, name="Frame card")
text(5.35, 3.0, 2.62, 0.16, [P("A REAL “MOTOR ON” MODBUS COMMAND", 5.5, True, GOLD, BODY, "c")], name="Frame label")
text(5.35, 3.16, 2.62, 0.4, [P("00 01 00 00 00 06", 11, True, ICE, MONO, "c", line=0.9),
                             P("01 05 00 00 FF 00", 11, True, ICE, MONO, "c", line=0.9)], anchor="m", name="Frame bytes")
text(5.35, 3.55, 2.62, 0.16, [P("No password. No signature. Anyone can send it.", 6, True, "FFFFFF", BODY, "c")], name="Frame caption")

# ------------------------------------------------------------------ problem + idea
RA, RAH = 3.92, 1.4
pcard(LM, RA, 3.9, RAH, "PROBLEM")
text(0.37, RA + 0.36, 3.65, RAH - 0.4, [
    P("Modbus TCP has no login or encryption: anyone who reaches the PLC can switch its outputs.", 8.5, bullet=True, indent=0.14, space_after=2, line=1.0),
    P("A malicious write is byte-for-byte identical to an operator’s, so network monitoring alone cannot tell them apart.", 8.5, bullet=True, indent=0.14, space_after=2, line=1.0),
    P("False data injection (as in Stuxnet) fakes what operators see.", 8.5, bullet=True, indent=0.14, space_after=2, line=1.0),
    P("Detecting is not enough: attacks must be blocked.", 8.5, bullet=True, indent=0.14, line=1.0)], name="Problem text")
pcard(4.17, RA, 3.9, RAH, "OUR IDEA")
text(4.34, RA + 0.36, 3.65, RAH - 0.4, [
    P("Build a real Modbus loop: a Raspberry Pi running OpenPLC switches a 1 HP motor through a solid-state relay.", 8.5, bullet=True, indent=0.14, space_after=2, line=1.0),
    P("Measure voltage, current, temperature and speed with an Arduino on a private USB link attackers cannot reach.", 8.5, bullet=True, indent=0.14, space_after=2, line=1.0),
    P("Check what the PLC reports against what the motor really does.", 8.5, bullet=True, indent=0.14, space_after=2, line=1.0),
    P("Seven detection stages, plus a gateway that blocks.", 8.5, bullet=True, indent=0.14, line=1.0)], name="Idea text")

# ------------------------------------------------------------------ how it works
AY, AH = 5.42, 2.78
pcard(LM, AY, CW, AH, "HOW IT WORKS")
LX, LW = 0.4, 7.47


def pnode(x, y, w, h, title, sub, fill, line, tcol=NAVY):
    box(x, y, w, h, fill, line, 1.5, radius=0.07, name=f"Node {title}")
    text(x + 0.03, y, w - 0.06, h, [P(title, 8, True, tcol, BODY, "c", line=0.9), P(sub, 6.5, False, INK, BODY, "c", line=0.9)],
         anchor="m", name=f"Label {title}")


ay = AY + 0.36
text(LX, ay, LW, 0.15, [P("ATTACK PATH AND PLANT", 6.5, True, BLUE, HEAD)], name="Lane A label")
nw = 1.2
gap = (LW - 5 * nw) / 4
for i, (t, s_, f, l) in enumerate([("Kali laptop", "attack scripts", RED_T, RED), ("Security Gateway", "Modbus proxy", PURPLE_T, PURPLE),
                                    ("Raspberry Pi", "OpenPLC, coil 0", BLUE_T, BLUE), ("D4184 + SSR", "relay driver", BLUE_T, BLUE),
                                    ("1 HP motor", "runs unloaded", BLUE_T, BLUE)]):
    x = LX + i * (nw + gap)
    pnode(x, ay + 0.17, nw, 0.5, t, s_, f, l)
    if i < 4:
        arrow(x + nw + (gap - 0.17) / 2, ay + 0.17 + 0.17, 0.17, 0.16, PURPLE if i == 0 else NAVY)

by = ay + 0.76
text(LX, by, LW, 0.15, [P("INDEPENDENT SENSING AND DETECTION", 6.5, True, BLUE, HEAD)], name="Lane B label")
bw = [1.7, 1.7, 1.3, 1.3]
bg = (LW - sum(bw)) / 3
bx = LX
for i, (t, s_, f, l) in enumerate([("Arduino sensor hub", "V · I · Temp · RPM", GREEN_T, GREEN), ("IDS laptop", "10 Hz feature frame", GREEN_T, GREEN),
                                    ("Fusion", "ok / alert / skip", GREEN_T, GREEN), ("Dashboard", "+ lockdown", AMBER_T, AMBER)]):
    pnode(bx, by + 0.17, bw[i], 0.45, t, s_, f, l)
    if i < 3:
        arrow(bx + bw[i] + (bg - 0.17) / 2, by + 0.17 + 0.145, 0.17, 0.16, GREEN)
    bx += bw[i] + bg

sy = by + 0.7
text(LX, sy, LW, 0.15, [P("SEVEN DETECTION STAGES", 6.5, True, BLUE, HEAD)], name="Stage label")
cw = 0.95
cg = (LW - 7 * cw) / 6
for i, nm in enumerate(["Network\npolicy", "Threshold", "Rate of\nchange", "Availability", "Sequence\n/ replay", "Physics\nvalidation", "ML\nclassifier"]):
    x = LX + i * (cw + cg)
    phys, ml = i == 5, i == 6
    fill, line = (AMBER_T, AMBER) if phys else ((PURPLE_T, PURPLE) if ml else ("FFFFFF", BLUE))
    box(x, sy + 0.17, cw, 0.45, fill, line, 1.5, radius=0.06, name=f"Stage {i + 1}")
    text(x, sy + 0.17, cw, 0.45, [P(f"S{i + 1}", 7, True, line if (phys or ml) else BLUE, HEAD, "c", line=0.9),
                                  P(nm, 6.5, True, INK, BODY, "c", line=0.85)], anchor="m", name=f"Stage {i + 1} text")
ly = sy + 0.7
box(LX, ly, LW, 0.24, PURPLE_T, PURPLE, 1, radius=0.05, name="Lockdown strip")
text(LX + 0.1, ly, LW - 0.2, 0.24, [dict(runs=[("Physics alarm → lockdown:", dict(size=7.5, bold=True, color=PURPLE, font=BODY)),
                                               ("  the gateway rejects every write until an operator clears it", dict(size=7.5, color=INK, font=BODY))],
                                         align="c")], anchor="m", name="Lockdown text")

# ------------------------------------------------------------------ lie detector + gateway
BY, BH = 8.3, 1.45
pcard(LM, BY, 3.9, BH, "THE LIE DETECTOR", GOLD)
box(0.37, BY + 0.4, 1.45, 0.58, "3A1520", HOT, 1.5, radius=0.06, name="PLC says box")
text(0.37, BY + 0.42, 1.45, 0.14, [P("THE PLC SAYS", 6, True, "FF9A9A", BODY, "c")], name="PLC says label")
text(0.37, BY + 0.55, 1.45, 0.4, [P("250 V", 17, True, "FFFFFF", HEAD, "c")], anchor="m", name="PLC says value")
text(1.82, BY + 0.4, 0.5, 0.58, [P("≠", 22, True, GOLD, HEAD, "c")], anchor="m", name="Not equal")
box(2.32, BY + 0.4, 1.68, 0.58, "0B3B2A", LIME, 1.5, radius=0.06, name="Sensor says box")
text(2.32, BY + 0.42, 1.68, 0.14, [P("THE SENSOR SAYS", 6, True, "9BF0C0", BODY, "c")], name="Sensor says label")
text(2.32, BY + 0.55, 1.68, 0.4, [P("MOTOR OFF", 13, True, "FFFFFF", HEAD, "c")], anchor="m", name="Sensor says value")
box(0.37, BY + 1.06, 3.63, 0.3, HOT, radius=0.05, name="Alert band")
text(0.37, BY + 1.06, 3.63, 0.3, [P("LIE DETECTED  →  ALERT  →  WRITES LOCKED", 8.5, True, "FFFFFF", HEAD, "c")], anchor="m", name="Alert text")

pcard(4.17, BY, 3.9, BH, "BEFORE AND AFTER THE GATEWAY", PURPLE)
box(4.34, BY + 0.4, 1.75, 0.95, "FDECEA", HOT, 1.25, radius=0.06, name="Gateway OFF box")
text(4.4, BY + 0.43, 1.63, 0.9, [P("GATEWAY OFF", 8, True, RED, HEAD, "c", space_after=2),
                                 P("The attack succeeds: a stranger switches the motor.", 8, False, INK, BODY, "c", line=0.95)], anchor="m", name="Gateway OFF text")
box(6.19, BY + 0.4, 1.78, 0.95, "E4F5EC", GREEN, 1.25, radius=0.06, name="Gateway ON box")
text(6.25, BY + 0.43, 1.66, 0.9, [P("GATEWAY ON", 8, True, GREEN, HEAD, "c", space_after=2),
                                  P("BLOCKED: 39 of 39 requests from a separate attack laptop rejected.", 8, False, INK, BODY, "c", line=0.95)],
     anchor="m", name="Gateway ON text")

# ------------------------------------------------------------------ results
RY, RH = 9.85, 1.4
pcard(LM, RY, CW, RH, "RESULTS", GREEN)
tiles = [("93%", "attack runs detected (68 of 73)", LIME), ("0.2 s", "median time to spot false data", CYAN),
         ("39/39", "attacker requests blocked", GOLD), ("0.6 ms", "gateway delay per request (loopback)", "B07CFF")]
tw = (CW - 0.34 - 3 * 0.12) / 4
for i, (big, small, col) in enumerate(tiles):
    x = 0.37 + i * (tw + 0.12)
    box(x, RY + 0.36, tw, 0.66, DARK, col, 1.5, radius=0.07, name=f"Stat {i + 1}")
    text(x, RY + 0.37, tw, 0.36, [P(big, 18, True, col, HEAD, "c")], anchor="m", name=f"Stat {i + 1} value")
    text(x + 0.05, RY + 0.74, tw - 0.1, 0.27, [P(small, 7, False, "FFFFFF", BODY, "c", line=0.9)], anchor="t", name=f"Stat {i + 1} label")
text(0.37, RY + 1.06, CW - 0.34, 0.3, [dict(runs=[
    ("Runs caught by the intended stage:  ", dict(size=7.5, bold=True, color=NAVY, font=BODY)),
    ("scans 11/11  •  read and connection floods 10/10  •  write floods 6/6  •  replay 18/19  •  false data 16/17  •  slow drift 4/4",
     dict(size=7.5, color=INK, font=BODY))], line=1.0)], anchor="m", name="Caught by stage")

# ------------------------------------------------------------------ applications strip
box(0, 11.32, W, 0.37, NAVY, shape=MSO_SHAPE.RECTANGLE, name="Applications bar")
text(0.2, 11.32, W - 0.4, 0.37, [dict(runs=[
    ("APPLICATIONS   ", dict(size=7.5, bold=True, color=ICE, font=HEAD)),
    ("Power and water utilities  •  Substations and pumping stations  •  Factory and building automation  •  ICS security labs",
     dict(size=8, bold=True, color="FFFFFF", font=BODY))], align="c")], anchor="m", name="Applications")

out = HERE / "SCADA_IDS_Poster_A4.pptx"
prs.save(out)
print("saved", out)
