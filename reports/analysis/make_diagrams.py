"""Draws Figure 3.1 (architecture) and Figure 3.2 (pipeline) for the report and copies the data figures next to them.

    python reports/analysis/make_diagrams.py
"""
from __future__ import annotations

import pathlib
import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "final"
OUT.mkdir(parents=True, exist_ok=True)

BLUE, RED, PURPLE, GREEN, GREY = "#2f5fdb", "#c22b2b", "#8a5cf6", "#17874d", "#555555"


def box(ax, x, y, w, h, text, fc="#f4f6fb", ec="#334", fs=8.5, bold=False, lw=1.1):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else "normal")


def arrow(ax, p, q, color=GREY, lw=1.4, style="-|>", ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=11, color=color, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}"))


def fig31() -> None:
    fig, ax = plt.subplots(figsize=(8.6, 5.3))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    # plant
    ax.add_patch(FancyBboxPatch((0.2, 0.1), 4.0, 8.6, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#fbfbf7", ec="#999", lw=1, ls="--"))
    ax.text(2.2, 8.45, "Physical plant (bench)", ha="center", fontsize=9, fontweight="bold")
    box(ax, 0.5, 6.7, 3.4, 0.9, "1 HP universal motor\n(unloaded)", fc="#fff1dc")
    box(ax, 0.5, 5.3, 3.4, 0.9, "Fotek SSR-40DA\n(mains: RCCB + MCB)", fc="#fff1dc")
    box(ax, 0.5, 3.9, 3.4, 0.9, "D4184 MOSFET driver", fc="#fff1dc")
    box(ax, 0.5, 2.0, 3.4, 1.2, "ZMPT101B (V)   ACS712 (I)\nDHT11 (T)   IR disc (RPM)", fc="#e6f5ec")
    box(ax, 0.5, 0.35, 3.4, 0.9, "Arduino Uno sensor hub", fc="#e6f5ec", bold=True)
    arrow(ax, (2.2, 4.8 - 0.9 + 0.9), (2.2, 5.3), color=GREY)
    arrow(ax, (2.2, 6.2), (2.2, 6.7), color=GREY)
    arrow(ax, (2.2, 2.0), (2.2, 1.25), color=GREEN)
    ax.text(3.95, 2.62, "sense leads on\nmotor circuit", fontsize=6.5, color=GREEN, ha="left")
    # Pi
    box(ax, 5.3, 3.6, 3.0, 2.7, "Raspberry Pi 3B\nOpenPLC v3\nModbus TCP :502\ncoil 0 = SSR_Control\nHR0 heartbeat\nHR1-5 mirror registers", fc="#eef2ff", bold=False, fs=8.5)
    arrow(ax, (5.3, 4.3), (3.9, 4.35), color=GREY)
    ax.text(4.6, 4.5, "GPIO14", fontsize=7, ha="center")
    # Kali
    box(ax, 5.3, 7.4, 3.0, 1.1, "Kali laptop (VirtualBox)\nattack scripts", fc="#fdeaea", ec=RED, bold=True, fs=8)
    # IDS
    ax.add_patch(FancyBboxPatch((9.6, 0.1), 6.1, 7.2, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#fbfcff", ec="#667", lw=1.2))
    ax.text(12.65, 7.05, "IDS laptop (Windows)", ha="center", fontsize=9.5, fontweight="bold")
    box(ax, 9.9, 5.8, 2.5, 0.8, "Security Gateway\n:5502", fc="#efe9ff", ec=PURPLE, bold=True)
    box(ax, 12.9, 5.8, 2.5, 0.8, "Operator HMI\n:5050")
    box(ax, 9.9, 4.55, 2.5, 0.8, "Poller\n(pymodbus, 10 Hz)", fc="#e8f0ff", ec=BLUE)
    box(ax, 12.9, 4.55, 2.5, 0.8, "Sniffer (scapy/Npcap)\npassive, tcp port 502", fc="#e8f0ff", ec=BLUE)
    box(ax, 9.9, 3.3, 2.5, 0.8, "FDIA bridge\n(2 Hz, one FC16 write)", fs=7.5)
    box(ax, 12.9, 3.3, 2.5, 0.8, "Storage\nParquet + SQLite")
    box(ax, 9.9, 1.75, 5.5, 1.1, "Feature frame (10 Hz)  >  Stages 1-7" + chr(10) + ">  fusion  >  lockdown", fc="#fff", bold=True, fs=8.5)
    box(ax, 9.9, 0.4, 2.5, 0.9, "Arduino collector", fc="#e6f5ec", ec=GREEN, bold=True)
    box(ax, 12.9, 0.4, 2.5, 0.9, "IDS dashboard :5051\n(single alarm source)")
    # channels
    arrow(ax, (3.9, 0.8), (9.9, 0.85), color=GREEN, lw=2.6)
    ax.text(6.9, 1.0, "independent sensing: USB-serial,\nnot reachable from the network", fontsize=7.5, color=GREEN, ha="center", va="bottom", fontweight="bold")
    arrow(ax, (9.9, 6.2), (8.3, 5.7), color=PURPLE, lw=1.8)
    arrow(ax, (9.9, 4.95), (8.3, 4.85), color=BLUE, lw=1.8, style="<|-|>")
    arrow(ax, (9.9, 3.7), (8.3, 4.1), color=GREY, lw=1.4)
    ax.text(9.05, 6.0, "enforcement", fontsize=7, color=PURPLE, ha="center", rotation=12)
    ax.text(9.05, 5.05, "observation", fontsize=7, color=BLUE, ha="center")
    ax.text(9.05, 3.6, "mirror\nwrites", fontsize=7, color=GREY, ha="center")
    arrow(ax, (8.3, 7.95), (10.6, 6.6), color=RED, lw=1.8)
    arrow(ax, (6.8, 7.4), (6.8, 6.3), color=RED, lw=1.5, ls="--")
    ax.text(9.9, 7.5, "attack via gateway (optional)", fontsize=7, color=RED)
    ax.text(6.9, 6.75, "direct to PLC:502", fontsize=7, color=RED, ha="left")
    # legend
    for i, (c, t) in enumerate(((RED, "attacker path"), (BLUE, "network observation"), (PURPLE, "enforcement"), (GREEN, "independent sensing"))):
        ax.plot([5.3, 5.8], [3.1 - i * 0.42, 3.1 - i * 0.42], color=c, lw=2.4)
        ax.text(5.95, 3.1 - i * 0.42, t, fontsize=7.5, va="center")
    fig.tight_layout()
    fig.savefig(OUT / "fig3_1_architecture.png", dpi=170, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def fig32() -> None:
    fig, ax = plt.subplots(figsize=(8.6, 3.9))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 7)
    ax.axis("off")
    box(ax, 0.2, 5.1, 2.6, 1.0, "Poller\ncoil 0, heartbeat,\nmirror registers", fc="#e8f0ff", ec=BLUE, fs=8)
    box(ax, 0.2, 3.4, 2.6, 1.0, "Sniffer\npolicy counts, replay,\nflood rates", fc="#e8f0ff", ec=BLUE, fs=8)
    box(ax, 0.2, 1.7, 2.6, 1.0, "Arduino collector\nV, I, T, RPM (+ rates)", fc="#e6f5ec", ec=GREEN, fs=8)
    box(ax, 3.5, 2.6, 2.2, 2.4, "Feature frame\n10 Hz\n(None = not\nobserved)\n+ coil edge", fc="#fff", bold=True, fs=8.5)
    for y in (5.6, 3.9, 2.2):
        arrow(ax, (2.8, y), (3.5, 3.8), color=GREY, lw=1.2)
    stages = ["1 Network policy", "2 Threshold", "3 Rate of change", "4 Availability", "5 Sequence / replay", "6 Physics validation", "7 ML classifier"]
    for i, s in enumerate(stages):
        y = 6.2 - i * 0.85
        fc = "#fff1dc" if i == 5 else ("#f0ecff" if i == 6 else "#f4f6fb")
        box(ax, 6.4, y - 0.3, 2.9, 0.62, s, fc=fc, fs=8, bold=(i >= 5))
        arrow(ax, (5.7, 3.8), (6.4, y), color="#aaa", lw=0.8)
    arrow(ax, (9.3, 6.2 - 5 * 0.85), (9.3, 6.2 - 6 * 0.85 + 0.3), color=PURPLE, lw=1.2)
    ax.text(9.45, 2.05, "verdicts of\nStages 1-6", fontsize=6.5, color=PURPLE)
    box(ax, 10.0, 2.9, 2.4, 1.8, "Fusion\nok / alert / skip\n> incidents\n(multi-stage +0.15)", fc="#fff", fs=7.5)
    for i in range(7):
        arrow(ax, (9.3, 6.2 - i * 0.85), (10.0, 3.8), color="#bbb", lw=0.8)
    box(ax, 13.0, 5.5, 2.8, 0.9, "Store\nParquet frames, SQLite", fs=8)
    box(ax, 13.0, 4.1, 2.8, 0.9, "IDS dashboard\n(10 s alert hold)", fs=8)
    box(ax, 13.0, 2.7, 2.8, 1.0, "Lockdown controller\nStage 6 FDIA-class alert,\nconfidence >= 0.3", fc="#fff1dc", fs=7.5)
    box(ax, 13.0, 1.0, 2.8, 1.1, "Gateway state file\n{security_enabled, lockdown}\nre-read on every request", fc="#efe9ff", ec=PURPLE, fs=7.5)
    for y in (5.95, 4.55, 3.2):
        arrow(ax, (12.4, 3.8), (13.0, y), color=GREY, lw=1.1)
    arrow(ax, (14.4, 2.7), (14.4, 2.1), color=PURPLE, lw=1.4)
    ax.text(6.4, 0.3, "Rules A / L / C decide per request;" + chr(10) + "rejected: Modbus exception 0x0A", fontsize=8, color=PURPLE)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_2_pipeline.png", dpi=170, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def fig46() -> None:
    import numpy as np

    rows = ["recon_scan", "dos_read_flood", "dos_conn_flood", "replay", "fdia_inject", "stealthy_creep", "unauthorized_write", "dos_write_flood"]
    runs = [11, 5, 5, 19, 17, 4, 6, 6]
    cnt = [[11, 1, 0, 1, 3, 6, 7], [0, 0, 0, 5, 5, 0, 1], [0, 0, 0, 5, 4, 0, 1], [0, 0, 0, 12, 18, 7, 15],
           [0, 0, 0, 15, 1, 16, 6], [0, 0, 0, 4, 0, 4, 0], [0, 0, 0, 0, 3, 6, 4], [0, 0, 1, 1, 6, 6, 6]]
    primary = {(0, 0), (1, 3), (2, 3), (3, 4), (4, 5), (5, 5), (7, 4)}
    coinc = {(0, 5), (3, 5), (6, 5), (7, 5)}
    A = np.array(cnt, float) / np.array(runs)[:, None]
    fig, ax = plt.subplots(figsize=(8.4, 4.3))
    ax.imshow(A, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    cols = ["S1" + chr(10) + "policy", "S2" + chr(10) + "threshold", "S3" + chr(10) + "rate", "S4" + chr(10) + "availability",
            "S5" + chr(10) + "sequence", "S6" + chr(10) + "physics", "S7" + chr(10) + "ML"]
    ax.set_xticks(range(7))
    ax.set_xticklabels(cols, fontsize=8)
    ax.set_yticks(range(8))
    ax.set_yticklabels([f"{r} ({n})" for r, n in zip(rows, runs)], fontsize=8)
    for i in range(8):
        for j in range(7):
            txt = f"{cnt[i][j]}" + (" *" if (i, j) in coinc else "")
            ax.text(j, i, txt, ha="center", va="center", fontsize=8, color="white" if A[i, j] > 0.55 else "black",
                    fontweight="bold" if (i, j) in primary else "normal")
            if (i, j) in primary:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, ec="#c22b2b", lw=1.8))
    ax.set_title("Runs in which each stage alerted (count; shade = fraction of runs). Red frame = design's primary stage; * = coincident alerts", fontsize=8.5)
    ax.grid(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig4_5_detection.png", dpi=170, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


if __name__ == "__main__":
    import block_diagram
    block_diagram.draw()   # Figure 3.1 (simplified block diagram); the older fig31() is kept for reference only
    fig32()
    fig46()
    fdir = ROOT / "reports" / "figures"
    for src, dst in (("fig4_1_transients.png", "fig4_1_transients.png"), ("fig4_2_rates.png", "fig4_2_rates.png"),
                     ("fig4_4_mirror_lag.png", "fig4_3_mirror_lag.png"), ("fig4_5_stage7.png", "fig4_4_stage7.png")):
        shutil.copy(fdir / src, OUT / dst)
    print("ok")
