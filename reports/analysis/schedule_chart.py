"""Project schedule chart (Chapter 5): completed phases and the planned completion of the evaluation.

    python reports/analysis/schedule_chart.py
"""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mp
import matplotlib.pyplot as plt

OUT = pathlib.Path(__file__).resolve().parents[2] / "reports" / "final" / "fig5_1_schedule.png"
NOW = 6.5

ROWS = [
    ("Design and architecture", 0, 2, "done"),
    ("PLC target and relay bring-up", 1, 3, "done"),
    ("Sensor hub and calibration", 2, 4, "done"),
    ("Detection Stages 1-6", 3, 5, "done"),
    ("ML classifier and datasets", 4, 5.5, "done"),
    ("Security gateway and dashboards", 4.5, 5.8, "done"),
    ("Report and documentation", 5, 6.5, "done"),
    ("Refinements R1-R5", 6.5, 6.9, "plan"),
    ("Hardware protection; speed check (E8)", 6.6, 7.1, "plan"),
    ("False-alarm baseline (E1)", 7.0, 7.7, "plan"),
    ("Low-rate injection, margin sweep (E2, E3)", 7.1, 7.9, "plan"),
    ("Remote attacker, gateway on network (E4, E5)", 7.6, 8.4, "plan"),
    ("New sessions; generalisation (E6); E7", 8.1, 8.8, "plan"),
    ("Final results into the report", 8.7, 9.1, "plan"),
]

fig, ax = plt.subplots(figsize=(9.4, 4.6))
for i, (name, start, end, kind) in enumerate(ROWS):
    y = len(ROWS) - 1 - i
    ax.barh(y, end - start, left=start, height=0.6, color="#2f5fdb" if kind == "done" else "#f4b942",
            edgecolor="#222", lw=0.6, hatch=None if kind == "done" else "//")
    ax.text(-0.1, y, name, ha="right", va="center", fontsize=8)
ax.set_yticks([])
ax.set_xlim(0, 9.3)
ax.set_xticks(range(10))
ax.set_xticklabels(["Start"] + [f"Phase {i}" for i in range(1, 10)], fontsize=7.5)
ax.axvline(NOW, color="#c22b2b", ls="--", lw=1)
ax.text(NOW + 0.05, len(ROWS) - 0.3, "now", color="#c22b2b", fontsize=8)
ax.legend(handles=[mp.Patch(fc="#2f5fdb", ec="#222", label="completed"),
                   mp.Patch(fc="#f4b942", ec="#222", hatch="//", label="planned")], loc="upper right", fontsize=8)
ax.grid(axis="x", alpha=0.3)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
fig.tight_layout()
fig.savefig(OUT, dpi=170, bbox_inches="tight", pad_inches=0.05)
print("saved", OUT)
