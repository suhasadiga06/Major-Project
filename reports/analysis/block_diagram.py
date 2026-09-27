"""Figure 3.1: the system block diagram (numbered blocks, straight connections).

    python reports/analysis/block_diagram.py
"""
from __future__ import annotations

import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Rectangle

OUT = pathlib.Path(__file__).resolve().parents[2] / "reports" / "final" / "fig3_1_architecture.png"

W, H = 3.3, 1.15
C = {1: 2.1, 2: 6.0, 3: 9.9, 4: 13.8}          # column centres
R = {1: 9.3, 2: 7.45, 3: 5.6, 5: 1.85}         # row centres
BUS_Y, BUS_H = 3.75, 0.62
BUS_X0, BUS_X1 = 0.45, 11.55

FILL = {
    "power": "#fde9d2",
    "control": "#dde7fb",
    "sense": "#dff2e4",
    "ids": "#ece4fb",
    "attack": "#f9dcdc",
    "net": "#eeeeee",
}
POWER, SIGNAL, DATA, ATTACK = "#222222", "#2f5fdb", "#17874d", "#c22b2b"


def block(ax, num, cx, cy, title, sub="", kind="control", w=W, h=H):
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, fc=FILL[kind], ec="#222", lw=1.3))
    if sub:
        ax.text(cx, cy + 0.17, title, ha="center", va="center", fontsize=9.2, fontweight="bold")
        ax.text(cx, cy - 0.25, sub, ha="center", va="center", fontsize=7.6)
    else:
        ax.text(cx, cy, title, ha="center", va="center", fontsize=9.2, fontweight="bold")
    ax.text(cx - w / 2 + 0.2, cy + h / 2 - 0.2, str(num), ha="center", va="center", fontsize=7.5,
            fontweight="bold", color="white", bbox=dict(boxstyle="circle,pad=0.18", fc="#333", ec="none"))


def link(ax, pts, color, lw=1.6, ls="-", both=False, label=None, lpos=None, lrot=0, lcolor=None, fs=7.6):
    xs, ys = zip(*pts)
    if len(pts) > 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, solid_capstyle="butt")
    style = "<|-|>" if both else "-|>"
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle=style, mutation_scale=12, color=color, lw=lw,
                                 ls=ls, shrinkA=0, shrinkB=0))
    if both and len(pts) > 2:
        ax.add_patch(FancyArrowPatch(pts[1], pts[0], arrowstyle="-|>", mutation_scale=12, color=color, lw=lw,
                                     shrinkA=0, shrinkB=0))
    if label:
        ax.text(*lpos, label, fontsize=fs, color=lcolor or color, rotation=lrot, ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=0.6))


def draw() -> None:
    fig, ax = plt.subplots(figsize=(10.2, 6.6))
    ax.set_xlim(0, 15.9)
    ax.set_ylim(0.3, 10.2)
    ax.axis("off")
    top, bot = H / 2, -H / 2

    # power path
    block(ax, 1, C[1], R[1], "230 V AC mains", "single phase", "power")
    block(ax, 2, C[2], R[1], "RCCB + MCB", "earth-leakage / overcurrent", "power")
    block(ax, 3, C[3], R[1], "Solid-state relay", "Fotek SSR-40DA", "power")
    block(ax, 4, C[4], R[1], "1 HP motor", "universal, unloaded", "power")
    for a, b in ((1, 2), (2, 3), (3, 4)):
        link(ax, [(C[a] + W / 2, R[1]), (C[b] - W / 2, R[1])], POWER, lw=2.4)

    # control path
    block(ax, 5, C[3], R[2], "MOSFET driver", "D4184 module", "control")
    block(ax, 7, C[3], R[3], "PLC", "Raspberry Pi 3B + OpenPLC v3", "control")
    link(ax, [(C[3], R[3] + top), (C[3], R[2] + bot)], SIGNAL, label="GPIO14 (coil 0)", lpos=(C[3] - 1.05, (R[3] + R[2]) / 2))
    link(ax, [(C[3], R[2] + top), (C[3], R[1] + bot)], SIGNAL, label="3-32 V DC control", lpos=(C[3] - 1.1, (R[2] + R[1]) / 2))

    # independent sensing path
    block(ax, 6, C[4], R[2], "Sensors", "voltage, current, temp., speed", "sense")
    block(ax, 8, C[4], R[3], "Arduino Uno", "sensor hub", "sense")
    link(ax, [(C[4], R[1] + bot), (C[4], R[2] + top)], DATA, label="measure", lpos=(C[4] + 0.75, (R[1] + R[2]) / 2))
    link(ax, [(C[4], R[2] + bot), (C[4], R[3] + top)], DATA, label="analogue / pulses", lpos=(C[4] + 1.0, (R[2] + R[3]) / 2))

    # network bus
    ax.add_patch(Rectangle((BUS_X0, BUS_Y - BUS_H / 2), BUS_X1 - BUS_X0, BUS_H, fc=FILL["net"], ec="#222", lw=1.3))
    ax.text((BUS_X0 + BUS_X1) / 2 - 1.2, BUS_Y, "Modbus TCP network (college WiFi)", ha="center", va="center",
            fontsize=9.2, fontweight="bold")
    ax.text(BUS_X0 + 0.2, BUS_Y + BUS_H / 2 - 0.19, "9", ha="center", va="center", fontsize=7.5, fontweight="bold",
            color="white", bbox=dict(boxstyle="circle,pad=0.18", fc="#333", ec="none"))
    link(ax, [(C[3], BUS_Y + BUS_H / 2), (C[3], R[3] + bot)], SIGNAL, both=True, label="port 502",
         lpos=(C[3] + 0.6, (BUS_Y + R[3]) / 2 - 0.05))

    # operator HMI
    block(ax, 10, C[2], R[3], "Operator HMI", "legitimate on/off control", "ids")
    link(ax, [(C[2], R[3] + bot), (C[2], BUS_Y + BUS_H / 2)], SIGNAL, label="commands", lpos=(C[2] + 0.7, (BUS_Y + R[3]) / 2 - 0.05))

    # IDS laptop
    block(ax, 13, C[4], BUS_Y, "IDS", "7-stage detection + dashboard", "ids", h=1.3)
    link(ax, [(C[4], R[3] + bot), (C[4], BUS_Y + 0.65)], DATA, lw=2.4, label="USB serial (private)",
         lpos=(C[4] + 1.1, (R[3] + BUS_Y) / 2 + 0.05))
    link(ax, [(BUS_X1, BUS_Y), (C[4] - W / 2, BUS_Y)], SIGNAL, both=True)
    ax.text((BUS_X1 + C[4] - W / 2) / 2, BUS_Y - 0.5, "monitor", fontsize=7.6, color=SIGNAL, ha="center")

    # attacker and gateway
    block(ax, 11, C[1], R[5], "Attacker laptop", "Kali Linux (VM)", "attack")
    block(ax, 12, C[2], R[5], "Security gateway", "Modbus proxy, port 5502", "ids")
    link(ax, [(C[1] + W / 2, R[5]), (C[2] - W / 2, R[5])], ATTACK, label="attacks", lpos=((C[1] + C[2]) / 2, R[5] - 0.3))
    link(ax, [(C[2], R[5] + top), (C[2], BUS_Y - BUS_H / 2)], ATTACK, label="allowed only", lpos=(C[2] + 0.85, (R[5] + BUS_Y) / 2 - 0.1))
    link(ax, [(C[1], R[5] + top), (C[1], BUS_Y - BUS_H / 2)], ATTACK, ls=(0, (4, 3)), label="direct", lpos=(C[1] + 0.5, (R[5] + BUS_Y) / 2 - 0.1))
    # lockdown command from the IDS to the gateway
    y_l = R[5] - H / 2 - 0.45
    link(ax, [(C[4], BUS_Y - 0.65), (C[4], y_l), (C[2], y_l), (C[2], R[5] + bot)], "#8a5cf6",
         label="lockdown (blocks writes)", lpos=((C[2] + C[4]) / 2, y_l))

    # legend
    handles = [
        Line2D([], [], color=POWER, lw=2.4, label="230 V power"),
        Line2D([], [], color=SIGNAL, lw=1.6, label="control / Modbus"),
        Line2D([], [], color=DATA, lw=1.6, label="independent sensing"),
        Line2D([], [], color=ATTACK, lw=1.6, label="attack traffic"),
        Line2D([], [], color="#8a5cf6", lw=1.6, label="lockdown command"),
        Rectangle((0, 0), 1, 1, fc=FILL["ids"], ec="#222", label="runs on the IDS laptop"),
    ]
    ax.legend(handles=handles, loc="center", bbox_to_anchor=(0.14, 0.545), fontsize=7.8, frameon=True, ncol=1)

    fig.tight_layout()
    fig.savefig(OUT, dpi=180, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print("saved", OUT)


if __name__ == "__main__":
    draw()
