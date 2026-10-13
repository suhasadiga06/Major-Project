"""Banner B: the attention-grabbing Open Day banner (36 in x 24 in, landscape). Same facts as banner A, far fewer words.

Run:  python reports/banner/build_banner_catchy.py
Out:  reports/banner/SCADA_IDS_Open_Day_Banner_Catchy.pptx
Reuses the drawing helpers (box/text/P/arrow) from build_banner.py.
"""
from pathlib import Path

HERE = Path(__file__).parent
_src = (HERE / "build_banner.py").read_text(encoding="utf8").split("# ------------------------------------------------------------------ header")[0]
exec(compile(_src, "build_banner_helpers", "exec"))

DARK, PANEL = "061A2E", "0D2C4A"
CYAN, LIME, GOLD, HOT = "3DD6F5", "2ED47A", "FFB020", "FF4D4D"
MONO = "Courier New"
slide.background.fill.fore_color.rgb = rgb(DARK)

# ---- faint Modbus bytes behind the hook (a real "write coil 0 = ON" frame, repeated)
for i in range(5):
    text(-0.5 + (i % 2) * 1.6, 2.7 + i * 1.05, 38, 1.0,
         [P("00 01 00 00 00 06 01 05 00 00 FF 00   " * 4, 46, True, "08203A", MONO)], wrap=False, name=f"Watermark {i + 1}")

# ---- header (template identity kept)
box(0, 0, 36, 2.5, NAVY, shape=MSO_SHAPE.RECTANGLE, name="Header")
box(0.7, 0.2, 4.0, 2.1, "FFFFFF", radius=0.15, name="Logo panel")
slide.shapes.add_picture(str(HERE / "gat_logo.png"), Inches(0.82), Inches(0.28), height=Inches(1.94)).name = "GAT logo"
text(5.3, 0.15, 30.1, 1.4, [P("GLOBAL ACADEMY OF TECHNOLOGY", 70, True, "FFFFFF", HEAD, "c")], anchor="m", name="Institute")
text(5.3, 1.5, 30.1, 0.8, [P("Department of Electrical and Electronics Engineering", 38, True, ICE, HEAD, "c")], anchor="m", name="Department")

# ---- hook
text(0.9, 3.0, 24.4, 3.4, [P("A HACKER’S COMMAND", 98, True, "FFFFFF", HEAD, line=0.98),
                           P("LOOKS JUST LIKE YOURS.", 98, True, GOLD, HEAD, line=0.98)], anchor="m", name="Hook")
text(0.9, 6.55, 24.4, 1.0, [P("So we stopped trusting the network and started trusting physics.", 40, True, CYAN, BODY)],
     anchor="m", name="Subline")

# hex card (right)
box(25.6, 2.95, 9.8, 2.95, PANEL, GOLD, 3, radius=0.2, name="Frame card")
text(25.6, 3.1, 9.8, 0.5, [P("A REAL “MOTOR ON” MODBUS COMMAND", 21, True, GOLD, BODY, "c")], name="Frame label")
text(25.6, 3.65, 9.8, 1.5, [P("00 01 00 00 00 06", 46, True, ICE, MONO, "c", line=0.95),
                            P("01 05 00 00 FF 00", 46, True, ICE, MONO, "c", line=0.95)], anchor="m", name="Frame bytes")
text(25.6, 5.2, 9.8, 0.55, [P("No password. No signature. Anyone can send it.", 22, True, "FFFFFF", BODY, "c")], name="Frame caption")

# blocked stamp
st = box(26.6, 6.05, 7.8, 1.75, "0B3B2A", LIME, 6, radius=0.25, name="Blocked stamp")
st.rotation = -4
tf = st.text_frame
tf.word_wrap = True
tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p1 = tf.paragraphs[0]
p1.alignment = PP_ALIGN.CENTER
r = p1.add_run(); r.text = "BLOCKED"
r.font.size, r.font.bold, r.font.name = Pt(68), True, HEAD
r.font.color.rgb = rgb(LIME)
p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
r = p2.add_run(); r.text = "by our Security Gateway"
r.font.size, r.font.bold, r.font.name = Pt(24), True, BODY
r.font.color.rgb = rgb("FFFFFF")

# ---- title strip
box(0.6, 8.35, 34.8, 1.65, PANEL, CYAN, 2.5, radius=0.22, name="Title card")
text(1.0, 8.35, 34.0, 1.65, [P("PHYSICS-INFORMED MULTI-STAGE INTRUSION DETECTION SYSTEM", 40, True, "FFFFFF", HEAD, "c", line=1.0),
                             P("FOR SCADA / MODBUS NETWORKS", 40, True, CYAN, HEAD, "c", line=1.0)], anchor="m", name="Project title")

# ---- giant numbers
SY, SH = 10.4, 4.85
stats = [("93%", "OF ATTACKS CAUGHT", "68 of 73 labelled test runs", LIME, 0.6, 11.0),
         ("0.2 s", "TO SPOT FALSE DATA", "median time; range 0.12–0.40 s", CYAN, 12.1, 11.0),
         ("39/39", "ATTACKER REQUESTS BLOCKED", "from a separate attack laptop", GOLD, 23.6, 11.8)]
for big, cap, sub, col, x, w in stats:
    box(x, SY, w, SH, PANEL, col, 4, radius=0.3, sh=True, name=f"Stat card {big}")
    text(x, SY + 0.1, w, 2.4, [P(big, 132, True, col, HEAD, "c")], anchor="m", name=f"Stat {big}")
    text(x + 0.3, SY + 2.6, w - 0.6, 1.2, [P(cap, 34, True, "FFFFFF", BODY, "c", line=0.95)], anchor="m", name=f"Stat caption {big}")
    text(x + 0.3, SY + 3.85, w - 0.6, 0.8, [P(sub, 24, False, ICE, BODY, "c")], anchor="t", name=f"Stat sub {big}")

# ---- lower row
LY, LH = 15.65, 5.3
# lie detector
LX, LW = 0.6, 17.2
box(LX, LY, LW, LH, PANEL, GOLD, 3, radius=0.3, sh=True, name="Lie detector card")
text(LX + 0.6, LY + 0.2, LW - 1.2, 0.85, [P("THE LIE DETECTOR", 40, True, GOLD, HEAD)], name="Lie detector heading")
text(LX + 0.6, LY + 1.0, LW - 1.2, 0.5, [P("We compare what the PLC says with what the motor really does.", 24, False, ICE, BODY)],
     name="Lie detector sub")
bw = 7.0
by = LY + 1.65
box(LX + 0.6, by, bw, 2.15, "3A1520", HOT, 4, radius=0.2, name="PLC says box")
text(LX + 0.6, by + 0.12, bw, 0.5, [P("THE PLC SAYS", 24, True, "FF9A9A", BODY, "c")], name="PLC says label")
text(LX + 0.6, by + 0.6, bw, 1.45, [P("250 V", 76, True, "FFFFFF", HEAD, "c")], anchor="m", name="PLC says value")
text(LX + 0.6 + bw, by, 1.9, 2.15, [P("≠", 96, True, GOLD, HEAD, "c")], anchor="m", name="Not equal")
box(LX + 0.6 + bw + 1.9, by, bw, 2.15, "0B3B2A", LIME, 4, radius=0.2, name="Sensor says box")
text(LX + 0.6 + bw + 1.9, by + 0.12, bw, 0.5, [P("THE SENSOR SAYS", 24, True, "9BF0C0", BODY, "c")], name="Sensor says label")
text(LX + 0.6 + bw + 1.9, by + 0.6, bw, 1.45, [P("MOTOR OFF", 54, True, "FFFFFF", HEAD, "c")], anchor="m", name="Sensor says value")
box(LX + 0.6, LY + 3.98, LW - 1.2, 1.0, HOT, radius=0.2, name="Alert band")
text(LX + 0.6, LY + 3.98, LW - 1.2, 1.0, [P("LIE DETECTED  →  ALERT  →  WRITES LOCKED", 32, True, "FFFFFF", HEAD, "c")],
     anchor="m", name="Alert text")

# stopped at the door
RX, RW = 18.3, 17.1
box(RX, LY, RW, LH, PANEL, CYAN, 3, radius=0.3, sh=True, name="Defence card")
text(RX + 0.6, LY + 0.2, RW - 1.2, 0.85, [P("STOPPED AT THE DOOR", 40, True, CYAN, HEAD)], name="Defence heading")
text(RX + 0.6, LY + 1.0, RW - 1.2, 0.5, [P("Seven layers of detection, plus a gateway that says no.", 24, False, ICE, BODY)], name="Defence sub")
nodes = [("ATTACKER", "Kali laptop", "3A1520", HOT), ("GATEWAY", "checks every write", PURPLE_T, PURPLE),
         ("PLC", "OpenPLC", BLUE_T, BLUE), ("MOTOR", "1 HP", BLUE_T, BLUE)]
nw, ng = 3.3, 0.6
ny = LY + 1.65
for i, (t, s_, f, l) in enumerate(nodes):
    x = RX + 0.6 + i * (nw + ng)
    dark_fill = f == "3A1520"
    box(x, ny, nw, 1.5, f, l, 3.5, radius=0.18, name=f"Flow {t}")
    text(x + 0.05, ny, nw - 0.1, 1.5, [P(t, 30, True, "FFFFFF" if dark_fill else NAVY, BODY, "c", line=0.95),
                                       P(s_, 19, False, "FFD0D0" if dark_fill else INK, BODY, "c", line=0.95)],
         anchor="m", name=f"Flow {t} text")
    if i == 0:
        arrow(x + nw + 0.1, ny + 0.5, 0.4, 0.5, HOT)
    elif i == 1:
        m = slide.shapes.add_shape(MSO_SHAPE.MATH_MULTIPLY, Inches(x + nw + 0.02), Inches(ny + 0.38), Inches(0.56), Inches(0.74))
        m.fill.solid(); m.fill.fore_color.rgb = rgb(HOT); m.line.fill.background(); m.name = "Blocked cross"
    elif i == 2:
        arrow(x + nw + 0.1, ny + 0.5, 0.4, 0.5, CYAN)
chips = ["Policy", "Threshold", "Rate", "Uptime", "Replay", "Physics", "ML"]
cw, cg = 2.0, 0.15
cy = LY + 3.4
for i, nm in enumerate(chips):
    x = RX + 0.6 + i * (cw + cg)
    phys, ml = nm == "Physics", nm == "ML"
    fill, line = (AMBER_T, AMBER) if phys else ((PURPLE_T, PURPLE) if ml else ("FFFFFF", BLUE))
    box(x, cy, cw, 1.0, fill, line, 3, radius=0.12, name=f"Layer {i + 1}")
    text(x, cy, cw, 1.0, [P(f"S{i + 1}", 18, True, line if (phys or ml) else BLUE, HEAD, "c", line=0.9),
                          P(nm, 19, True, INK, BODY, "c", line=0.9)], anchor="m", name=f"Layer {i + 1} text")
text(RX + 0.6, LY + 4.6, RW - 1.2, 0.55, [P("Sensors on a private USB link the attacker can’t touch.", 24, True, "FFFFFF", BODY)],
     anchor="m", name="Defence tagline")

# ---- team, guide, SDGs
BY, BH = 21.25, 2.25
box(0.6, BY, 24.3, BH, PANEL, CYAN, 2, radius=0.22, sh=True, name="Team card")
text(1.1, BY, 23.4, BH, [
    dict(runs=[("PROJECT NO. 6   |   TEAM", dict(size=24, bold=True, color=CYAN, font=HEAD))], space_after=1),
    dict(runs=[("Suhas Adiga (1GA23EE054)  •  Shreya M R (1GA23EE049)  •  Yashas Gowda P R (1GA23EE061)",
                dict(size=34, bold=True, color="FFFFFF", font=BODY))], space_after=3),
    dict(runs=[("GUIDE   ", dict(size=22, bold=True, color=CYAN, font=HEAD)),
               ("Dr. Ruma Sinha, Associate Professor", dict(size=34, bold=True, color="FFFFFF", font=BODY))]),
], anchor="m", name="Team and guide")
box(25.4, BY, 10.0, BH, PANEL, GREEN, 2, radius=0.22, sh=True, name="SDG card")
text(25.4, BY + 0.12, 10.0, 0.4, [P("SUSTAINABLE DEVELOPMENT GOALS", 16, True, LIME, HEAD, "c")], name="SDG caption")
for i, (n, lab, col) in enumerate([("9", "Industry,\nInnovation", "F36D25"), ("11", "Sustainable\nCities", "F99D26"),
                                   ("4", "Quality\nEducation", "C5192D")]):
    tx = 25.4 + 0.7 + i * 3.1
    box(tx, BY + 0.6, 2.9, 1.45, col, radius=0.08, name=f"SDG {n}")
    text(tx, BY + 0.62, 2.9, 0.8, [P(n, 34, True, "FFFFFF", HEAD, "c")], anchor="m", name=f"SDG {n} number")
    text(tx, BY + 1.38, 2.9, 0.65, [dict(runs=[(lab, dict(size=15, bold=True, color="FFFFFF", font=BODY))], align="c", line=0.9)],
         name=f"SDG {n} label")

out = HERE / "SCADA_IDS_Open_Day_Banner_Catchy.pptx"
prs.save(out)
print("saved", out)
