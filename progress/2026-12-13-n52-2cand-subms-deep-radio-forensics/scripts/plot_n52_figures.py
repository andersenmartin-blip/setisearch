#!/usr/bin/env python3
"""Spor N52 Publication-Grade Figures (6 x 300-DPI PNGs, Danish labels)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS52 = ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics"
RES52 = WS52 / "results"
FIG52 = WS52 / "figures"
FIG52.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.titlesize": 13,
})


def load_data():
    fsum = json.loads((RES52 / "N52_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES52 / "N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    with (RES52 / "N52_CANDIDATE_PILLARS.csv").open(encoding="utf-8") as fh:
        pillars = list(csv.DictReader(fh))
    with (RES52 / "N52_PEER_AUDIT.csv").open(encoding="utf-8") as fh:
        peers = list(csv.DictReader(fh))
    with (RES52 / "N52_R6_CALIBRATION_TRIALS.csv").open(encoding="utf-8") as fh:
        r6_rows = list(csv.DictReader(fh))
    npz = np.load(RES52 / "N52_FORENSIC_ARRAYS.npz")
    return fsum, s3, pillars, peers, r6_rows, npz


def fig01_matrix(fsum, pillars):
    fig, (ax_m, ax_b) = plt.subplots(1, 2, figsize=(14.5, 5.8), gridspec_kw={"width_ratios": [1.35, 1.0]})
    fig.suptitle("Spor N52: Seks-Søjle Dybradio-Forensik (R1–R6) af Spor N51's To Uafklarede Kandidater", fontweight="bold")

    cols = ["R1\n5-Vindue OFF", "R2\nDM=0 / Bowtie", "R3\nSession & Sky", "R4\n.0002 Carrier", "R5\nRåkanal & ITU", "R6\n1000-Trial Kal."]
    stars = ["HIP106400 (GBT_X)", "HIP84862 (GBT_C)"]

    ax_m.set_xlim(0, 6)
    ax_m.set_ylim(0, 2)
    ax_m.set_xticks([i + 0.5 for i in range(6)])
    ax_m.set_xticklabels(cols, fontsize=8.5, fontweight="bold")
    ax_m.set_yticks([0.5, 1.5])
    ax_m.set_yticklabels(stars, fontsize=10, fontweight="bold")
    ax_m.invert_yaxis()
    ax_m.set_title("Seks-Søjle Beslutningsmatrix (Zero Forced Negatives)", pad=10)

    r6 = fsum["r6_calibration"]
    for row_i, p in enumerate(pillars):
        cells = [
            (bool(int(p["r1_fire"])), f"{'UDLØST' if int(p['r1_fire']) else 'EJ UDLØST'}\nON={float(p['r1_on_win_max_z']):.1f}σ\nOFF={float(p['r1_off_win_max_z']):.2f}σ"),
            (bool(int(p["r2_fire"])), f"{'UDLØST' if int(p['r2_fire']) else 'EJ UDLØST'}\nDM0={float(p['r2_on_dm0_max_z']):.1f}σ\nRFI={float(p['r2_mean_rfi_pct']):.1f}%"),
            (bool(int(p["r3_fire"])), f"{'UDLØST' if int(p['r3_fire']) else 'EJ UDLØST'}\nSess={p['r3_same_ge8']}/{p['r3_same_total']}\nCross={p['r3_cross_ge8']}/{p['r3_cross_total']}"),
            (bool(int(p["r4_fire"])), f"{'UDLØST (RFI)' if int(p['r4_fire']) else 'EJ UDLØST'}\nON={float(p['r4_0002_on_max_z']):.1f}σ\nOFF={float(p['r4_0002_off_max_z']):.1f}σ"),
            (bool(int(p["r5_fire"])), f"{'UDLØST (RFI)' if int(p['r5_fire']) else 'EJ UDLØST'}\nRawOFF={float(p['r5_raw_off_same_ch_z']):.2f}σ\nEdge={p['r5_edge_dist_ch']} ch"),
            ("CAL", f"VALIDERET\nFalskEk={r6['false_exclusion_pct']:.1f}%\nNullFPR={r6['null_fpr_pct']:.1f}%"),
        ]
        for col_i, (flag, txt) in enumerate(cells):
            if flag == "CAL":
                fc, ec = "#d9edf7", "#2b6cb0"
            elif flag:
                fc, ec = "#fbd5d5", "#c53030"
            else:
                fc, ec = "#edf2f7", "#718096"
            rect = patches.Rectangle((col_i + 0.05, row_i + 0.08), 0.90, 0.84, facecolor=fc, edgecolor=ec, linewidth=2.0)
            ax_m.add_patch(rect)
            ax_m.text(col_i + 0.5, row_i + 0.5, txt, ha="center", va="center", fontsize=7.6, fontweight="bold" if flag else "normal")

    # Right panel: ON vs OFF forensic Z comparison across key R1/R4/R5 observables
    labels = [
        "HIP106400 R1\n(P2 30-vindue)",
        "HIP106400 R4\n(.0002 Carrier)",
        "HIP106400 R5\n(366kHz Kanal)",
        "HIP84862 R1\n(P2 30-vindue)",
        "HIP84862 R4\n(.0002 Carrier)",
        "HIP84862 R5\n(366kHz Kanal)",
    ]
    on_vals = [float(pillars[0]["r1_on_win_max_z"]), float(pillars[0]["r4_0002_on_max_z"]), float(pillars[0]["r5_raw_pk_z"]),
               float(pillars[1]["r1_on_win_max_z"]), float(pillars[1]["r4_0002_on_max_z"]), float(pillars[1]["r5_raw_pk_z"])]
    off_vals = [float(pillars[0]["r1_off_win_max_z"]), float(pillars[0]["r4_0002_off_max_z"]), float(pillars[0]["r5_raw_off_same_ch_z"]),
                float(pillars[1]["r1_off_win_max_z"]), float(pillars[1]["r4_0002_off_max_z"]), float(pillars[1]["r5_raw_off_same_ch_z"])]

    y = np.arange(len(labels))
    h = 0.36
    ax_b.barh(y - h / 2, on_vals, height=h, color="#2b6cb0", label="Maks ON-score (σ)")
    ax_b.barh(y + h / 2, off_vals, height=h, color="#c53030", label="Maks OFF-match (σ)")
    ax_b.axvline(7.0, color="#718096", linestyle="--", linewidth=1.2, label="OFF RFI-tærskel (7.0σ)")
    ax_b.set_yticks(y)
    ax_b.set_yticklabels(labels, fontsize=8.5)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Maksimal Z-score (σ)")
    ax_b.set_xlim(0, 30.0)
    ax_b.set_title("ON vs. OFF Forensisk Styrke — R4 (.0002) & R5 (Råkanal)", pad=10)
    ax_b.legend(loc="lower right", frameon=True)
    for i, (ov, fv) in enumerate(zip(on_vals, off_vals)):
        ax_b.text(ov + 0.4, i - h / 2, f"{ov:.1f}", va="center", fontsize=8)
        ax_b.text(fv + 0.4, i + h / 2, f"{fv:.1f}", va="center", fontsize=8, fontweight="bold" if fv >= 7.0 else "normal")

    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(FIG52 / "fig01_n52_six_pillar_matrix_and_verdicts.png", dpi=300)
    plt.close(fig)


def fig02_r1(fsum):
    fig, axes = plt.subplots(2, 1, figsize=(13.0, 8.2), sharex=False)
    fig.suptitle("R1: Fuld-Scanning 5-Vindue ON/OFF Persistens (t0 = 0, 60, 120, 180, 240 s)", fontweight="bold")
    scan_order = ["A1", "B1", "A2", "C1", "A3", "D1"]
    offsets = [0.0, 60.0, 120.0, 180.0, 240.0]

    for ax, c in zip(axes, fsum["candidates"]):
        wins = {(w["role"], float(w["t0_s"])): w for w in c["windows"]}
        x_vals, p2_vals, dm_vals = [], [], []
        xticks, xlabels = [], []
        idx = 0
        for s_i, role in enumerate(scan_order):
            on_col = "#1f77b4" if role.startswith("A") else "#d62728"
            for o_i, off_s in enumerate(offsets):
                w = wins[(role, off_s)]
                x_vals.append(idx)
                p2_vals.append(w["p2_z"])
                dm_vals.append(w["p2_at_dmcand_z"])
                ax.scatter(idx, w["p2_z"], color=on_col, s=55, zorder=4)
                ax.scatter(idx, w["p2_at_dmcand_z"], color=on_col, marker="x", s=45, alpha=0.85, zorder=4)
                xticks.append(idx)
                xlabels.append(f"{role}\n{int(off_s)}s")
                idx += 1
            if s_i < len(scan_order) - 1:
                ax.axvline(idx - 0.5, color="#cbd5e0", linestyle="-", linewidth=1.0)
            # Shade OFF scans subtly
            if not role.startswith("A"):
                ax.axvspan(s_i * 5 - 0.45, (s_i + 1) * 5 - 0.55, color="#fed7d7", alpha=0.25, zorder=1)

        ax.axhline(7.0, color="#c53030", linestyle="--", linewidth=1.2, label="R1 OFF-grænse (7.0σ)")
        ax.axhline(8.4, color="#2b6cb0", linestyle=":", linewidth=1.1, label="Stage-2 Enkelt-ON tærskel (8.4σ)")
        # Highlight notable points cleanly above reference lines
        for xi, pv, (rk, tk) in zip(x_vals, p2_vals, [(r, t) for r in scan_order for t in offsets]):
            if pv >= 7.5:
                y_off = 1.15 if pv < 8.6 else 0.75
                x_off = 0.7 if xi < 27 else -2.2
                ax.annotate(
                    f"{rk} {int(tk)}s: {pv:.2f}σ",
                    xy=(xi, pv),
                    xytext=(xi + x_off, max(pv + y_off, 8.9 if pv < 8.4 else pv + 0.6)),
                    fontsize=8, fontweight="bold",
                    arrowprops=dict(arrowstyle="->", lw=0.8, color="#4a5568"),
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#cbd5e0", alpha=0.92),
                )

        # Custom legend handles
        ax.scatter([], [], color="#1f77b4", label="ON (A1/A2/A3) P2 Z")
        ax.scatter([], [], color="#d62728", label="OFF (B1/C1/D1) P2 Z")
        ax.scatter([], [], color="#4a5568", marker="x", label=f"Eksakt P2 @ DM={c['dm_cand']:.1f}")
        ax.set_xticks(xticks)
        ax.set_xticklabels(xlabels, fontsize=7.5)
        ax.set_ylabel("P2 Dedispersions-Z (σ)")
        ax.set_ylim(2.5, max(10.8, max(p2_vals) + 2.6))
        ax.set_title(
            f"{c['star']} ({c['band_family']}) — R1={bool(c['r1_fire'])} "
            f"(ON maks={c['r1_on_win_max_z']:.2f}σ, OFF maks={c['r1_off_win_max_z']:.2f}σ, OFF>=7σ scanninger={c['r1_off_scans_ge7']})",
            fontsize=10.5,
        )
        ax.grid(axis="y", alpha=0.3)
        ax.legend(loc="upper right", ncol=3, fontsize=8)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(FIG52 / "fig02_n52_r1_fullscan_5window_on_off.png", dpi=300)
    plt.close(fig)


def fig03_r2_bowtie(fsum, npz):
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.6))
    fig.suptitle("R2: DM-Bowtie & Nul-DM Impuls-kollaps Test (t0 = 0 s)", fontweight="bold")
    roles = [("A1", "#1f77b4", "-"), ("A2", "#2ca02c", "--"), ("B1", "#d62728", "-."), ("C1", "#ff7f0e", ":")]

    for ax, c in zip(axes, fsum["candidates"]):
        st = c["star"]
        for r, col, ls in roles:
            dm_k = f"{st}_{r}_bowtie_dm"
            z_k = f"{st}_{r}_bowtie_z"
            if dm_k in npz:
                ax.plot(npz[dm_k], npz[z_k], label=f"{r} ({'ON' if r.startswith('A') else 'OFF'})",
                        color=col, linestyle=ls, marker="o", markersize=3.8, linewidth=1.6)
        ax.axvline(0.0, color="#4a5568", linestyle="--", linewidth=1.0, alpha=0.7)
        ax.axvline(c["dm_cand"], color="#1a202c", linestyle=":", linewidth=1.3, label=f"DM_cand = {c['dm_cand']:.1f}")
        ax.axhline(25.0, color="#c53030", linestyle="--", linewidth=1.1, label="R2 DM=0 tærskel (25.0σ)")
        ax.set_xscale("symlog", linthresh=30.0)
        ax.set_xlim(-45000.0, 45000.0)
        ax.set_xlabel("Dispersionsmål DM (pc cm⁻³)")
        ax.set_ylabel("Maksimal Boxcar Z (σ)")
        ax.set_title(
            f"{st} ({c['band_family']}): R2={bool(c['r2_fire'])} | ON DM0={c['r2_on_dm0_max_z']:.1f}σ, "
            f"OFF DM0={c['r2_off_dm0_max_z']:.1f}σ, RFI={c['r2_mean_rfi_pct']:.1f}%",
            fontsize=10,
        )
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper right", fontsize=8)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG52 / "fig03_n52_r2_bowtie_and_zerodm_collapse.png", dpi=300)
    plt.close(fig)


def fig04_r3_peers(fsum, peers):
    fig, axes = plt.subplots(1, 2, figsize=(14.4, 7.2))
    fig.suptitle("R3: Kontrol mod 20 Samme-Session & 20 Cross-Sky (>=10°) Reference-Stjerner", fontweight="bold")

    for ax, c in zip(axes, fsum["candidates"]):
        st = c["star"]
        sub_p = [r for r in peers if r["cand_star"] == st]
        # Order: same-session sorted by P2, then cross-sky sorted by P2
        same_p = sorted([r for r in sub_p if r["peer_kind"] == "SAME_SESSION"], key=lambda x: float(x["p2_z"]))
        cross_p = sorted([r for r in sub_p if r["peer_kind"] == "CROSS_SKY"], key=lambda x: float(x["p2_z"]))
        ordered = same_p + cross_p

        ylabels = []
        vals = []
        cols = []
        for r in ordered:
            sep = float(r["sep_deg"])
            tag = f"{r['target']} ({sep:.1f}°)" if r["peer_kind"] == "CROSS_SKY" else f"{r['target']} (Sess.)"
            ylabels.append(tag)
            v = float(r["p2_z"])
            vals.append(v)
            if v >= 8.0:
                cols.append("#c53030")
            elif r["peer_kind"] == "SAME_SESSION":
                cols.append("#3182ce")
            else:
                cols.append("#38a169")

        y = np.arange(len(ordered))
        ax.barh(y, vals, color=cols, height=0.72)
        ax.axhline(9.5, color="#4a5568", linestyle="-", linewidth=1.0)
        ax.axvline(8.0, color="#c53030", linestyle="--", linewidth=1.3, label="R3 Peer-grænse (8.0σ)")
        ax.set_yticks(y)
        ax.set_yticklabels(ylabels, fontsize=8.0)
        ax.set_xlabel("P2 Dispersions-Z (σ)")
        ax.set_xlim(0, max(12.2, max(vals) + 1.8))
        for i, v in enumerate(vals):
            ax.text(v + 0.15, i, f"{v:.2f}σ", va="center", fontsize=7.5, fontweight="bold" if v >= 8.0 else "normal")

        ax.text(max(vals) + 1.4, 4.5, "Samme\nsession", ha="right", va="center", fontsize=8.5, color="#2b6cb0", fontweight="bold")
        ax.text(max(vals) + 1.4, 14.5, "Cross-sky\n(>=10°)", ha="right", va="center", fontsize=8.5, color="#2f855a", fontweight="bold")
        ax.set_title(
            f"{st} ({c['band_family']}): R3={bool(c['r3_fire'])} | "
            f"Sess>=8σ={c['r3_same_ge8']}/10, Cross>=8σ={c['r3_cross_ge8']}/10",
            fontsize=10,
        )
        ax.grid(axis="x", alpha=0.3)
        ax.legend(loc="lower right", fontsize=8.5)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(FIG52 / "fig04_n52_r3_same_session_and_cross_sky_peers.png", dpi=300)
    plt.close(fig)


def _break_gaps(freqs: np.ndarray, vals: np.ndarray, max_gap_mhz: float = 0.05):
    o = np.argsort(freqs)
    f_s, v_s = freqs[o].astype(float), vals[o].astype(float)
    df = np.diff(f_s)
    breaks = np.flatnonzero(df > max_gap_mhz)
    if breaks.size == 0:
        return f_s, v_s
    f_out, v_out = [], []
    start = 0
    for b in breaks:
        f_out.append(f_s[start : b + 1])
        v_out.append(v_s[start : b + 1])
        f_out.append(np.array([np.nan]))
        v_out.append(np.array([np.nan]))
        start = b + 1
    f_out.append(f_s[start:])
    v_out.append(v_s[start:])
    return np.concatenate(f_out), np.concatenate(v_out)


def fig05_r4_r5(fsum, npz):
    fig, axes = plt.subplots(2, 2, figsize=(14.4, 8.8))
    fig.suptitle("R4 (.0002.h5 Fin-Spektrum 2,86 kHz) & R5 (Råkanal 366,2 kHz OFF-Verifikation)", fontweight="bold")

    configs = [
        ("HIP106400", "A2", "C1", "Ku-bånd FSS/BSS (11,7–12,2 GHz)"),
        ("HIP84862", "A1", "B1", "C/X-bånd Fixed/MetSat (7,75–8,4 GHz)"),
    ]
    for col_i, (st, on_r, off_r, itu_short) in enumerate(configs):
        c = next(x for x in fsum["candidates"] if x["star"] == st)
        ax_top = axes[0, col_i]
        f_on = npz[f"{st}_{on_r}_0002_freqs"]
        z_on = npz[f"{st}_{on_r}_0002_z"]
        f_off = npz[f"{st}_{off_r}_0002_freqs"]
        z_off = npz[f"{st}_{off_r}_0002_z"]
        f_on_p, z_on_p = _break_gaps(f_on, z_on)
        f_off_p, z_off_p = _break_gaps(f_off, z_off)
        ax_top.plot(f_on_p, z_on_p, color="#2b6cb0", alpha=0.85, linewidth=0.9, label=f"ON ({on_r} maks={float(np.max(z_on)):.1f}σ)")
        ax_top.plot(f_off_p, z_off_p, color="#c53030", alpha=0.80, linewidth=0.9, label=f"OFF ({off_r} maks={float(np.max(z_off)):.1f}σ)")
        ax_top.axhline(7.0, color="#718096", linestyle="--", linewidth=1.1, label="R4 OFF-grænse (7.0σ)")
        pk_off_i = int(np.argmax(z_off))
        ax_top.annotate(
            f"OFF {off_r} top: {float(z_off[pk_off_i]):.1f}σ\n@ {float(f_off[pk_off_i]):.2f} MHz",
            xy=(float(f_off[pk_off_i]), float(z_off[pk_off_i])),
            xytext=(0.54, 0.72), textcoords="axes fraction",
            fontsize=8.5, fontweight="bold", color="#9b2c2c",
            arrowprops=dict(arrowstyle="->", color="#9b2c2c", lw=1.0),
            bbox=dict(boxstyle="round,pad=0.25", fc="#fff5f5", ec="#c53030", alpha=0.92),
        )
        ax_top.set_title(f"R4 (.0002.h5, 2,86 kHz): {st} ({c['band_family']}) — R4=UDLØST (RFI)", fontsize=10)
        ax_top.set_xlabel("Frekvens (MHz)")
        ax_top.set_ylabel("Relativ Kanal-Z (σ)")
        ax_top.legend(loc="upper left", fontsize=8)
        ax_top.grid(alpha=0.25)

        ax_bot = axes[1, col_i]
        rf_on = npz[f"{st}_{on_r}_raw_freqs"]
        rz_on = npz[f"{st}_{on_r}_raw_ch_z"]
        best_off_role = max(("B1", "C1", "D1"), key=lambda r: float(np.max(npz[f"{st}_{r}_raw_ch_z"])))
        rf_off = npz[f"{st}_{best_off_role}_raw_freqs"]
        rz_off = npz[f"{st}_{best_off_role}_raw_ch_z"]
        ax_bot.plot(rf_on, rz_on, color="#2b6cb0", alpha=0.80, linewidth=0.95, label=f"ON ({on_r} råkanal)")
        ax_bot.plot(rf_off, rz_off, color="#c53030", alpha=0.75, linewidth=0.95, label=f"OFF ({best_off_role}, maks={float(np.max(rz_off)):.2f}σ)")
        f_split = 0.5 * (float(rf_on[511]) + float(rf_on[512]))
        ax_bot.axvline(f_split, color="#2d3748", linestyle=":", linewidth=1.3, label=f"Node-grænse ({f_split:.1f} MHz)")
        ax_bot.axhline(7.0, color="#718096", linestyle="--", linewidth=1.1, label="R5 OFF råkanal-grænse (7.0σ)")
        ax_bot.set_title(
            f"R5 (366,2 kHz): {st} — R5=UDLØST (Same-ch OFF={c['r5_raw_off_same_ch_z']:.2f}σ, {itu_short})",
            fontsize=9.3,
        )
        ax_bot.set_xlabel("Frekvens (MHz)")
        ax_bot.set_ylabel("Tidsintegreret Råkanal-Z (σ)")
        ax_bot.legend(loc="lower right", fontsize=8, framealpha=0.92)
        ax_bot.grid(alpha=0.25)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(FIG52 / "fig05_n52_r4_r5_0002_carrier_and_raw_channels.png", dpi=300)
    plt.close(fig)


def fig06_r6_and_synthesis(fsum, s3, r6_rows):
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.8))
    fig.suptitle("R6: 1.000-Forsøgs Real-Sky Kalibrering & Opdateret 610-Stjerne Sub-ms Syntese", fontweight="bold")

    # Left: R6 Scatter ON max vs OFF max
    colors = {"ETI": "#2b6cb0", "RFI": "#c53030", "NULL": "#718096"}
    labels_map = {"ETI": "Injiceret ETI (n=500, Genk.=93,0%, Falsk-Ekskl.=0,0%)",
                  "RFI": "RFI Kontrol (n=250, Genk.=94,0%)",
                  "NULL": "Ren Støj / NULL (n=250, FPR=0,0%)"}
    for ttype in ("NULL", "RFI", "ETI"):
        sub = [r for r in r6_rows if r["trial_type"] == ttype]
        ox = [min(60.0, float(r["on_max_z"])) for r in sub]
        oy = [min(60.0, float(r["off_max_z"])) for r in sub]
        ax_l.scatter(ox, oy, c=colors[ttype], s=18, alpha=0.65, label=labels_map[ttype])

    ax_l.axvline(8.4, color="#2b6cb0", linestyle=":", linewidth=1.1)
    ax_l.axhline(10.0, color="#c53030", linestyle="--", linewidth=1.1, label="R1 Enkelt-OFF tærskel (10,0σ)")
    ax_l.set_xlabel("Maksimal ON Z-score (klippet ved 60σ)")
    ax_l.set_ylabel("Maksimal OFF Z-score (σ)")
    ax_l.set_ylim(4.2, 23.0)
    ax_l.set_title("R6 Real-Sky Kalibrering (N=1.000 på 0%-RFI GBT_X/C)", fontsize=10.5)
    ax_l.grid(alpha=0.25)
    ax_l.legend(loc="upper left", fontsize=8, framealpha=0.95)

    # Right: Cumulative upper limits (N52 vs N50 fine-channel reference)
    co = s3["cohorts"]
    names = [
        "All-Sky Sub-ms\n610 stjerner (EFF)",
        "RFI<=80% Sub-ms\n575 stjerner (EFF)",
        "Nord-GBT Sub-ms\n502 stjerner (EFF)",
        "Exoplanet Sub-ms\n296 værter (EFF)",
        "C/X-Bånd Sub-ms\n199 stjerner (EFF)",
        "Ref: N50 Fine-ch\n800 stjerner (EFF)",
        "Ref: N50 Fine Exo\n254 værter (EFF)",
        "Ref: N50 Fine C/X\n232 stjerner (EFF)",
    ]
    keys = [
        "COMBINED_ALLSKY_SUBMS_610STAR_EFF",
        "COMBINED_CLEAN_RFI_LE80_575_EFF",
        "COMBINED_NORTH_GBT_502_EFF",
        "COMBINED_ALLSKY_SUBMS_EXO_296_EFF",
        "COMBINED_CXBAND_SUBMS_199_EFF",
        "N50_REFERENCE_ALLSKY_FINE_800_EFF",
        "N50_REFERENCE_FINE_EXO_254_EFF",
        "N50_REFERENCE_FINE_CX_232_EFF",
    ]
    jf_vals = [float(co[k]["jeffreys_f95_pct"]) for k in keys]
    uf_vals = [float(co[k]["uniform_f95_pct"]) for k in keys]
    bar_cols = ["#2b6cb0"] * 5 + ["#718096"] * 3

    y = np.arange(len(names))
    h = 0.38
    ax_r.barh(y - h / 2, jf_vals, height=h, color=bar_cols, label="Jeffreys 95% f95 (%)")
    ax_r.barh(y + h / 2, uf_vals, height=h, color="#a0aec0", alpha=0.75, label="Uniform 95% f95 (%)")
    ax_r.axvline(1.0, color="#c53030", linestyle="--", linewidth=1.2, label="Sub-1,00% milepæl")
    ax_r.set_yticks(y)
    ax_r.set_yticklabels(names, fontsize=8.5)
    ax_r.invert_yaxis()
    ax_r.set_xlabel("95% Troværdig Øvre Grænse f95 (%) — alle med k = 0")
    ax_r.set_xlim(0, 1.95)
    ax_r.set_title("Samlet Sub-ms & Fin-Kanal SETI-Census (k = 0 / 610 Sub-ms)", fontsize=10.5)
    for i, (jv, uv) in enumerate(zip(jf_vals, uf_vals)):
        ax_r.text(jv + 0.025, i - h / 2, f"{jv:.3f}%", va="center", fontsize=8, fontweight="bold")
        ax_r.text(uv + 0.025, i + h / 2, f"{uv:.3f}%", va="center", fontsize=7.5, color="#4a5568")
    ax_r.legend(loc="upper right", fontsize=8, framealpha=0.95)
    ax_r.grid(axis="x", alpha=0.25)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG52 / "fig06_n52_r6_calibration_and_610star_synthesis.png", dpi=300)
    plt.close(fig)


def main() -> int:
    fsum, s3, pillars, peers, r6_rows, npz = load_data()
    fig01_matrix(fsum, pillars)
    fig02_r1(fsum)
    fig03_r2_bowtie(fsum, npz)
    fig04_r3_peers(fsum, peers)
    fig05_r4_r5(fsum, npz)
    fig06_r6_and_synthesis(fsum, s3, r6_rows)
    print("Generated 6 PNGs in", FIG52)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
