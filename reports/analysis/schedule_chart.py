"""Project schedule chart (Chapter 5): completed phases, work done in modified form, and work not performed.

    python reports/analysis/schedule_chart.py
"""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mp
import matplotlib.pyplot as plt

OUT = pathlib.Path(__file__).resolve().parents[2] / "reports" / "final" / "fig5_1_schedule.png"
NOW = 9.0

ROWS = [
    ("Design and architecture", 0, 2, "done"),
    ("PLC target and relay bring-up", 1, 3, "done"),
    ("Sensor hub and calibration", 2, 4, "done"),
    ("Detection Stages 1-6", 3, 5, "done"),
    ("ML classifier and datasets", 4, 5.5, "done"),
    ("Security gateway and dashboards", 4.5, 5.8, "done"),
    ("Refinements R1-R5", 6.0, 6.6, "done"),
    ("Evaluation on recorded data (E1, E2, E3, E6)", 6.6, 7.8, "modified"),
    ("Final live session, separate attack host (6 Oct)", 7.8, 8.3, "done"),
    ("Final report and documentation", 5, 9.0, "done"),
    ("Hardware protection; speed check (E8)", 6.6, 7.2, "dropped"),
    ("6-12 h unattended baseline (E1, as designed)", 7.0, 7.8, "dropped"),
    ("Remote attacker, mirrored port (E4)", 7.4, 8.1, "dropped"),
    ("Physical desynchronisation (E7)", 8.0, 8.5, "dropped"),
]
COL = {"done": "#2f5fdb", "modified": "#f4b942", "dropped": "#bdbdbd"}
HATCH = {"done": None, "modified": "//", "dropped": "xx"}

fig, ax = plt.subplots(figsize=(9.4, 4.6))
for i, (name, start, end, kind) in enumerate(ROWS):
    y = len(ROWS) - 1 - i
    ax.barh(y, end - start, left=start, height=0.6, color=COL[kind], edgecolor="#222", lw=0.6, hatch=HATCH[kind])
    ax.text(-0.1, y, name, ha="right", va="center", fontsize=8)
ax.set_yticks([])
ax.set_xlim(0, 9.3)
ax.set_xticks(range(10))
ax.set_xticklabels(["Start"] + [f"Phase {i}" for i in range(1, 10)], fontsize=7.5)
ax.axvline(NOW, color="#c22b2b", ls="--", lw=1)
ax.text(NOW - 0.05, len(ROWS) - 0.3, "closed 6 Oct", color="#c22b2b", fontsize=8, ha="right")
ax.legend(handles=[mp.Patch(fc=COL["done"], ec="#222", label="completed"),
                   mp.Patch(fc=COL["modified"], ec="#222", hatch="//", label="completed on recorded data (modified)"),
                   mp.Patch(fc=COL["dropped"], ec="#222", hatch="xx", label="not performed")], loc="lower left", fontsize=8)
ax.grid(axis="x", alpha=0.3)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(OUT, dpi=170, bbox_inches="tight", pad_inches=0.05)
print("saved", OUT)
