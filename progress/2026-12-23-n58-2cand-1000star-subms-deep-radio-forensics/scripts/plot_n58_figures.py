#!/usr/bin/env python3
"""Spor N58 Publication-Grade Figures (6 x 300-DPI PNGs, Danish labels)."""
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
WS58 = ROOT / "analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics"
RES58 = WS58 / "results"
FIG58 = WS58 / "figures"
FIG58.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.2,
    "figure.titlesize": 13,
})


def load_data():
    fsum = json.loads((RES58 / "N58_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES58 / "N58_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    with (RES58 / "N58_CANDIDATE_PILLARS.csv").open(encoding="utf-8") as fh:
        pillars = list(csv.DictReader(fh))
    with (RES58 / "N58_PEER_AUDIT.csv").open(encoding="utf-8") as fh:
        peers = list(csv.DictReader(fh))
    with (RES58 / "N58_R6_CALIBRATION_TRIALS.csv").open(encoding="utf-8") as fh:
        r6_rows = list(csv.DictReader(fh))
    npz = np.load(RES58 / "N58_FORENSIC_ARRAYS.npz")
    return fsum, s3, pillars, peers, r6_rows, npz


def fig01_matrix(fsum, pillars):
    fig, (ax_m, ax_b) = plt.subplots(1, 2, figsize=(14.8, 5.9), gridspec_kw={"width_ratios": [1.38, 1.0]})
    fig.suptitle("Spor N58: Seks-Søjle Dybradio-Forensik (R1–R6) af Spor N57's To Uafklarede GBT_L Kandidater", fontweight="bold")

    cols = ["R1\n5-Vindue OFF", "R2\nDM=0 / Tab", "R3\nSession & Sky", "R4\n.0002 Carrier", "R5\nRåkanal & ITU", "R6\n1000-Trial Kal."]
    stars = ["TIC199444169\n(TOI-1410, L)", "TIC441738827\n(TOI-2084, L)"]

    ax_m.set_xlim(0, 6)
    ax_m.set_ylim(0, 2)
    ax_m.set_xticks([i + 0.5 for i in range(6)])
    ax_m.set_xticklabels(cols, fontsize=8.5, fontweight="bold")
    ax_m.set_yticks([0.5, 1.5])
    ax_m.set_yticklabels(stars, fontsize=9.5, fontweight="bold")
    ax_m.invert_yaxis()
    ax_m.set_title("Seks-Søjle Beslutningsmatrix (Zero Forced Negatives)", pad=10)

    r6 = fsum["r6_calibration"]
    for row_i, p in enumerate(pillars):
        cells = [
            (bool(int(p["r1_fire"])), f"{'UDLØST' if int(p['r1_fire']) else 'EJ UDLØST'}\nON={float(p['r1_on_win_max_z']):.1f}σ\nOFF={float(p['r1_off_win_max_z']):.2f}σ"),
            (bool(int(p["r2_fire"])), f"{'UDLØST (RFI)' if int(p['r2_fire']) else 'EJ UDLØST'}\nDM0={float(p['r2_on_dm0_max_z']):.1f}/{float(p['r2_off_dm0_max_z']):.1f}σ\nRFI={float(p['r2_mean_rfi_pct']):.1f}%"),
            (bool(int(p["r3_fire"])), f"{'UDLØST' if int(p['r3_fire']) else 'EJ UDLØST'}\nSess={p['r3_same_ge8']}/{p['r3_same_total']}\nCross={p['r3_cross_ge8']}/{p['r3_cross_total']}"),
            (bool(int(p["r4_fire"])), f"{'UDLØST (RFI)' if int(p['r4_fire']) else 'EJ UDLØST'}\nON={float(p['r4_0002_on_max_z']):.1f}σ\nOFF={float(p['r4_0002_off_max_z']):.1f}σ"),
            (bool(int(p["r5_fire"])), f"{'UDLØST (RFI)' if int(p['r5_fire']) else 'EJ UDLØST'}\nRawOFF={float(p['r5_raw_off_same_ch_z']):.2f}σ\nPCS 1850–1995"),
            ("CAL", f"VALIDERET\nETI={r6['eti_recovery_pct']:.1f}%\nFalskEk={r6['false_exclusion_pct']:.1f}%\nNullFPR={r6['null_fpr_pct']:.1f}%"),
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
            ax_m.text(col_i + 0.5, row_i + 0.5, txt, ha="center", va="center", fontsize=7.4, fontweight="bold" if flag else "normal")

    # Right panel: Log-scale ON vs OFF forensic Z comparison across key R1/R2/R4/R5 observables
    labels = [
        "TOI-1410 R1\n(P2 30-vindue)",
        "TOI-1410 R2\n(DM=0 impuls)",
        "TOI-1410 R4\n(.0002 Carrier)",
        "TOI-1410 R5\n(366kHz Kanal)",
        "TOI-2084 R1\n(P2 30-vindue)",
        "TOI-2084 R2\n(DM=0 impuls)",
        "TOI-2084 R4\n(.0002 Carrier)",
        "TOI-2084 R5\n(366kHz Kanal)",
    ]
    on_vals = [
        float(pillars[0]["r1_on_win_max_z"]), float(pillars[0]["r2_on_dm0_max_z"]),
        float(pillars[0]["r4_0002_on_max_z"]), float(pillars[0]["r5_raw_pk_z"]),
        float(pillars[1]["r1_on_win_max_z"]), float(pillars[1]["r2_on_dm0_max_z"]),
        float(pillars[1]["r4_0002_on_max_z"]), float(pillars[1]["r5_raw_pk_z"]),
    ]
    off_vals = [
        float(pillars[0]["r1_off_win_max_z"]), float(pillars[0]["r2_off_dm0_max_z"]),
        float(pillars[0]["r4_0002_off_max_z"]), float(pillars[0]["r5_raw_off_same_ch_z"]),
        float(pillars[1]["r1_off_win_max_z"]), float(pillars[1]["r2_off_dm0_max_z"]),
        float(pillars[1]["r4_0002_off_max_z"]), float(pillars[1]["r5_raw_off_same_ch_z"]),
    ]

    y = np.arange(len(labels))
    h = 0.36
    ax_b.barh(y - h / 2, on_vals, height=h, color="#2b6cb0", label="Maks ON-score (σ)")
    ax_b.barh(y + h / 2, off_vals, height=h, color="#c53030", label="Maks OFF-match (σ)")
    ax_b.axvline(7.0, color="#718096", linestyle="--", linewidth=1.1, label="OFF RFI-grænse (7,0σ)")
    ax_b.axvline(12.0, color="#d69e2e", linestyle=":", linewidth=1.2, label="R2b OFF DM0-grænse (12,0σ)")
    ax_b.set_xscale("log")
    ax_b.set_xlim(2.0, 1.2e6)
    ax_b.set_yticks(y)
    ax_b.set_yticklabels(labels, fontsize=8.3)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Maksimal Z-score (σ, log-skala)")
    ax_b.set_title("ON vs. OFF Forensisk Styrke — R1, R2, R4 & R5", pad=10)
    ax_b.legend(loc="upper right", frameon=True, fontsize=7.8)
    for i, (ov, fv) in enumerate(zip(on_vals, off_vals)):
        ax_b.text(ov * 1.12, i - h / 2, f"{ov:,.0f}" if ov >= 100 else f"{ov:.1f}", va="center", fontsize=7.6)
        ax_b.text(fv * 1.12, i + h / 2, f"{fv:.1f}", va="center", fontsize=7.6, fontweight="bold" if fv >= 7.0 else "normal")

    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(FIG58 / "fig01_n58_six_pillar_matrix_and_verdicts.png", dpi=300)
    plt.close(fig)


def fig02_r1(fsum):
    fig, axes = plt.subplots(2, 1, figsize=(13.2, 8.2), sharex=False)
    fig.suptitle("R1: Fuld-Scanning 5-Vindue ON/OFF Persistens (t0 = 0, 60, 120, 180, 240 s)", fontweight="bold")
    scan_order = ["A1", "B1", "A2", "C1", "A3", "D1"]
    offsets = [0.0, 60.0, 120.0, 180.0, 240.0]
    names_map = {"TIC199444169": "TOI-1410", "TIC441738827": "TOI-2084"}

    for ax, c in zip(axes, fsum["candidates"]):
        wins = {(w["role"], float(w["t0_s"])): w for w in c["windows"]}
        x_vals, p2_vals = [], []
        xticks, xlabels = [], []
        idx = 0
        for s_i, role in enumerate(scan_order):
            on_col = "#1f77b4" if role.startswith("A") else "#d62728"
            for off_s in offsets:
                w = wins[(role, off_s)]
                x_vals.append(idx)
                p2_vals.append(w["p2_z"])
                ax.scatter(idx, w["p2_z"], color=on_col, s=55, zorder=4)
                ax.scatter(idx, w["p2_at_dmcand_z"], color=on_col, marker="x", s=45, alpha=0.85, zorder=4)
                xticks.append(idx)
                xlabels.append(f"{role}\n{int(off_s)}s")
                idx += 1
            if s_i < len(scan_order) - 1:
                ax.axvline(idx - 0.5, color="#cbd5e0", linestyle="-", linewidth=1.0)
            if not role.startswith("A"):
                ax.axvspan(s_i * 5 - 0.45, (s_i + 1) * 5 - 0.55, color="#fed7d7", alpha=0.25, zorder=1)

        ax.axhline(7.0, color="#c53030", linestyle="--", linewidth=1.2, label="R1 OFF-grænse (7,0σ)")
        ax.axhline(8.4, color="#2b6cb0", linestyle=":", linewidth=1.1, label="Stage-2 Enkelt-ON tærskel (8,4σ)")
        for xi, pv, (rk, tk) in zip(x_vals, p2_vals, [(r, t) for r in scan_order for t in offsets]):
            if pv >= 8.4:
                dx = 1.2 if xi < 20 else -3.5
                ax.annotate(
                    f"{rk} {int(tk)}s: {pv:.2f}σ",
                    xy=(xi, pv),
                    xytext=(xi + dx, pv + 1.4),
                    fontsize=8, fontweight="bold",
                    arrowprops=dict(arrowstyle="->", lw=0.8, color="#4a5568"),
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#cbd5e0", alpha=0.92),
                )

        ax.scatter([], [], color="#1f77b4", label="ON (A1/A2/A3) P2 Z")
        ax.scatter([], [], color="#d62728", label="OFF (B1/C1/D1) P2 Z")
        ax.scatter([], [], color="#4a5568", marker="x", label=f"Eksakt P2 @ DM={c['dm_cand']:.1f}")
        ax.set_xticks(xticks)
        ax.set_xticklabels(xlabels, fontsize=7.5)
        ax.set_ylabel("P2 Dedispersions-Z (σ)")
        ax.set_ylim(2.0, max(18.0, max(p2_vals) + 4.2))
        ax.set_title(
            f"{c['star']} / {names_map[c['star']]} ({c['band_family']}) — R1={bool(c['r1_fire'])} "
            f"(ON maks={c['r1_on_win_max_z']:.2f}σ, OFF maks={c['r1_off_win_max_z']:.2f}σ, OFF≥7σ scanninger={c['r1_off_scans_ge7']})",
            fontsize=10.5,
        )
        ax.grid(axis="y", alpha=0.3)
        ax.legend(loc="upper right", ncol=3, fontsize=8)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(FIG58 / "fig02_n58_r1_fullscan_5window_on_off.png", dpi=300)
    plt.close(fig)


def fig03_r2_bowtie(fsum, npz):
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.7))
    fig.suptitle("R2: L-Bånd 19-DM Bowtie & Nul-DM Impuls-/Båndtabs-Test (89,7–89,9 % RFI)", fontweight="bold")
    roles = [("A1", "#1f77b4", "-"), ("A2", "#2ca02c", "--"), ("B1", "#d62728", "-."), ("C1", "#ff7f0e", ":")]
    names_map = {"TIC199444169": "TOI-1410", "TIC441738827": "TOI-2084"}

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
        ax.axhline(25.0, color="#c53030", linestyle="--", linewidth=1.1, label="R2a DM=0 tærskel (25,0σ)")
        ax.axhline(50.0, color="#9b2c2c", linestyle="-.", linewidth=1.0, label="R2b Båndtab ON DM0 (50,0σ)")
        ax.set_xscale("symlog", linthresh=25.0)
        ax.set_xlim(-700.0, 700.0)
        ax.set_xlabel("Dispersionsmål DM (pc cm⁻³)")
        ax.set_ylabel("Maksimal Boxcar Z (σ)")
        r2_str = "UDLØST (RFI)" if c["r2_fire"] else "EJ UDLØST"
        ax.set_title(
            f"{st} / {names_map[st]}: R2={r2_str}\nON DM0={c['r2_on_dm0_max_z']:.1f}σ, "
            f"OFF DM0={c['r2_off_dm0_max_z']:.1f}σ (tærskel 12σ), RFI={c['r2_mean_rfi_pct']:.1f}%",
            fontsize=9.8,
        )
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper right", fontsize=7.6, framealpha=0.92)

    fig.tight_layout(rect=[0, 0.02, 1, 0.91])
    fig.savefig(FIG58 / "fig03_n58_r2_bowtie_and_zerodm_collapse.png", dpi=300)
    plt.close(fig)


def fig04_r3_peers(fsum, peers):
    fig, axes = plt.subplots(1, 2, figsize=(14.6, 7.4))
    fig.suptitle("R3: Kontrol mod 20 Samme-Session & 20 Cross-Sky (≥10°) GBT_L Reference-Stjerner", fontweight="bold")
    names_map = {"TIC199444169": "TOI-1410", "TIC441738827": "TOI-2084"}

    for ax, c in zip(axes, fsum["candidates"]):
        st = c["star"]
        sub_p = [r for r in peers if r["cand_star"] == st]
        same_p = sorted([r for r in sub_p if r["peer_kind"] == "SAME_SESSION"], key=lambda x: float(x["p2_z"]))
        cross_p = sorted([r for r in sub_p if r["peer_kind"] == "CROSS_SKY"], key=lambda x: float(x["p2_z"]))
        ordered = same_p + cross_p

        ylabels, vals, cols = [], [], []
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
        ax.axvline(8.0, color="#c53030", linestyle="--", linewidth=1.3, label="R3 Peer-grænse (8,0σ)")
        ax.set_yticks(y)
        ax.set_yticklabels(ylabels, fontsize=8.0)
        ax.set_xlabel("P2 Dispersions-Z (σ)")
        xmax = max(10.8, max(vals) + 2.6)
        ax.set_xlim(0, xmax)
        for i, v in enumerate(vals):
            ax.text(v + 0.12, i, f"{v:.2f}σ", va="center", fontsize=7.5, fontweight="bold" if v >= 8.0 else "normal")

        ax.text(xmax - 0.25, 4.5, "Samme\nsession", ha="right", va="center", fontsize=8.5, color="#2b6cb0", fontweight="bold")
        ax.text(xmax - 0.25, 14.5, "Cross-sky\n(≥10°)", ha="right", va="center", fontsize=8.5, color="#2f855a", fontweight="bold")
        ax.set_title(
            f"{st} / {names_map[st]}: R3=EJ UDLØST | Sess≥8σ={c['r3_same_ge8']}/10, Cross≥8σ={c['r3_cross_ge8']}/10\n"
            f"(P1_pk={c['r3_pk_p1_z']:.2f}σ @ {c['r3_pk_p1_f0_hz']:.3f} Hz: sameP1={c['r3_same_p1_ge8']}, crossP1={c['r3_cross_p1_ge8']})",
            fontsize=9.6,
        )
        ax.grid(axis="x", alpha=0.3)
        ax.legend(loc="lower right", fontsize=8.2)

    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(FIG58 / "fig04_n58_r3_same_session_and_cross_sky_peers.png", dpi=300)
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
    fig, axes = plt.subplots(2, 2, figsize=(14.6, 8.9))
    fig.suptitle("R4 (.0002.h5 Fin-Spektrum 2,86 kHz) & R5 (Råkanal 366,2 kHz OFF-Verifikation i ITU PCS-Bånd)", fontweight="bold")

    configs = [
        ("TIC199444169", "TOI-1410", "R4=UDLØST (RFI)"),
        ("TIC441738827", "TOI-2084", "R4=EJ UDLØST"),
    ]
    for col_i, (st, cname, r4_lbl) in enumerate(configs):
        c = next(x for x in fsum["candidates"] if x["star"] == st)
        ax_top = axes[0, col_i]
        on_r = max(("A1", "A2", "A3"), key=lambda r: float(np.max(npz[f"{st}_{r}_0002_z"])))
        f_on = npz[f"{st}_{on_r}_0002_freqs"]
        z_on = npz[f"{st}_{on_r}_0002_z"]
        off_r = max(("B1", "C1", "D1"), key=lambda r: float(np.max(npz[f"{st}_{r}_0002_z"])))
        f_off = npz[f"{st}_{off_r}_0002_freqs"]
        z_off = npz[f"{st}_{off_r}_0002_z"]
        f_on_p, z_on_p = _break_gaps(f_on, z_on)
        f_off_p, z_off_p = _break_gaps(f_off, z_off)
        ax_top.plot(f_on_p, z_on_p, color="#2b6cb0", alpha=0.82, linewidth=0.9, label=f"ON ({on_r} maks={float(np.max(z_on)):.1f}σ)")
        ax_top.plot(f_off_p, z_off_p, color="#c53030", alpha=0.82, linewidth=0.9, label=f"OFF ({off_r} maks={float(np.max(z_off)):.1f}σ)")
        ax_top.axhline(7.0, color="#718096", linestyle="--", linewidth=1.1, label="R4 OFF-grænse (7,0σ)")
        pk_off_i = int(np.argmax(z_off))
        ax_top.annotate(
            f"OFF {off_r} top: {float(z_off[pk_off_i]):.1f}σ\n@ {float(f_off[pk_off_i]):.2f} MHz",
            xy=(float(f_off[pk_off_i]), float(z_off[pk_off_i])),
            xytext=(0.54, 0.72), textcoords="axes fraction",
            fontsize=8.2, fontweight="bold", color="#9b2c2c",
            arrowprops=dict(arrowstyle="->", color="#9b2c2c", lw=1.0),
            bbox=dict(boxstyle="round,pad=0.25", fc="#fff5f5", ec="#c53030", alpha=0.92),
        )
        ax_top.set_title(f"R4 (.0002.h5, 2,86 kHz): {st} / {cname} — {r4_lbl}", fontsize=10)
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
        ax_bot.axvspan(1850.0, 1995.0, color="#fefcbf", alpha=0.45, label="ITU US PCS (1850–1995 MHz)")
        ax_bot.plot(rf_on, rz_on, color="#2b6cb0", alpha=0.80, linewidth=0.95, label=f"ON ({on_r} råkanal)")
        ax_bot.plot(rf_off, rz_off, color="#c53030", alpha=0.78, linewidth=0.95, label=f"OFF ({best_off_role} råkanal)")
        f_split = 0.5 * (float(rf_on[511]) + float(rf_on[512]))
        ax_bot.axvline(f_split, color="#2d3748", linestyle=":", linewidth=1.2, label=f"Node-grænse ({f_split:.1f} MHz)")
        ax_bot.axhline(7.0, color="#718096", linestyle="--", linewidth=1.1, label="R5 OFF-grænse (7,0σ)")
        ax_bot.set_ylim(-15, 125)
        ax_bot.set_title(
            f"R5 (366,2 kHz): {st} / {cname} — UDLØST (Same-ch OFF={c['r5_raw_off_same_ch_z']:.2f}σ)",
            fontsize=9.6,
        )
        ax_bot.set_xlabel("Frekvens (MHz)")
        ax_bot.set_ylabel("Tidsintegreret Råkanal-Z (σ, klippet ±15/125)")
        ax_bot.legend(loc="upper left", fontsize=7.6, framealpha=0.92)
        ax_bot.grid(alpha=0.25)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(FIG58 / "fig05_n58_r4_r5_0002_carrier_and_raw_channels.png", dpi=300)
    plt.close(fig)


def fig06_r6_and_synthesis(fsum, s3, r6_rows):
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.8, 6.2))
    fig.suptitle("R6: 1.000-Forsøgs Real-Sky Kalibrering & Symmetrisk 1.000 + 1.000 Radio-SETI Milepæl (k = 0)", fontweight="bold")

    colors = {"ETI": "#2b6cb0", "RFI": "#c53030", "NULL": "#718096"}
    r6 = fsum["r6_calibration"]
    labels_map = {
        "ETI": f"Injiceret ETI (n=500, Genk.={r6['eti_recovery_pct']:.1f}%, Falsk-Ekskl.={r6['false_exclusion_pct']:.1f}%)",
        "RFI": f"RFI Kontrol (n=250, Genk.={r6['rfi_recall_pct']:.1f}%)",
        "NULL": f"Ren Støj / NULL (n=250, FPR={r6['null_fpr_pct']:.1f}%)",
    }
    for ttype in ("NULL", "RFI", "ETI"):
        sub = [r for r in r6_rows if r["trial_type"] == ttype]
        ox = [min(60.0, float(r["on_max_z"])) for r in sub]
        oy = [min(45.0, float(r["off_max_z"])) for r in sub]
        ax_l.scatter(ox, oy, c=colors[ttype], s=18, alpha=0.65, label=labels_map[ttype])

    ax_l.axvline(8.4, color="#2b6cb0", linestyle=":", linewidth=1.1)
    ax_l.axhline(10.0, color="#c53030", linestyle="--", linewidth=1.1, label="R1 Enkelt-OFF tærskel (10,0σ)")
    ax_l.set_xlabel("Maksimal ON Z-score (σ)")
    ax_l.set_ylabel("Maksimal OFF Z-score (σ)")
    ax_l.set_ylim(3.8, 25.5)
    ax_l.set_title("R6 Real-Sky Kalibrering (N=1.000: GBT_L + GBT_S + GBT_C)", fontsize=10.2)
    ax_l.grid(alpha=0.25)
    ax_l.legend(loc="upper left", fontsize=7.8, framealpha=0.95)

    co = s3["cohorts"]
    names = [
        "All-Sky Sub-ms\n1.000 stj. (EFF, k=0)",
        "Ref: N54 Fine-ch\n1.000 stj. (EFF, k=0)",
        "Exoplanet Sub-ms\n576 værter (EFF, k=0)",
        "Ref: N54 Fine Exo\n340 værter (EFF, k=0)",
        "C+X Sub-ms\n454 stj. (EFF, k=0)",
        "Ref: N54 Fine C+X\n432 stj. (EFF, k=0)",
        "GBT_L Sub-ms (231)",
        "GBT_S Sub-ms (207)",
        "GBT_C Sub-ms (215)",
        "GBT_X Sub-ms (259)",
    ]
    keys = [
        "COMBINED_ALLSKY_SUBMS_1000STAR_EFF",
        "N54_REFERENCE_ALLSKY_FINE_1000_EFF",
        "COMBINED_ALLSKY_SUBMS_EXO_EFF",
        "N54_REFERENCE_FINE_EXO_340_EFF",
        "COMBINED_CXBAND_SUBMS_EFF",
        "N54_REFERENCE_FINE_CX_432_EFF",
        "COMBINED_LBAND_SUBMS_EFF",
        "COMBINED_SBAND_SUBMS_EFF",
        "COMBINED_CBAND_SUBMS_EFF",
        "COMBINED_XBAND_SUBMS_EFF",
    ]
    jf_vals = [float(co[k]["jeffreys_f95_pct"]) for k in keys]
    uf_vals = [float(co[k]["uniform_f95_pct"]) for k in keys]
    bar_cols = ["#2b6cb0", "#718096", "#2b6cb0", "#718096", "#2b6cb0", "#718096", "#2f855a", "#2f855a", "#2f855a", "#2f855a"]

    y = np.arange(len(names))
    h = 0.38
    ax_r.barh(y - h / 2, jf_vals, height=h, color=bar_cols, label="Jeffreys 95% f95 (%)")
    ax_r.barh(y + h / 2, uf_vals, height=h, color="#a0aec0", alpha=0.75, label="Uniform 95% f95 (%)")
    ax_r.axvline(0.20, color="#1a365d", linestyle=":", linewidth=1.2, label="0,20% All-Sky milepæl")
    ax_r.axvline(1.0, color="#c53030", linestyle="--", linewidth=1.2, label="1,00% Enkeltbånd-grænse")
    ax_r.set_yticks(y)
    ax_r.set_yticklabels(names, fontsize=8.0)
    ax_r.invert_yaxis()
    ax_r.set_xlabel("95% Troværdig Øvre Grænse f95 (%) — ALLE med k = 0")
    ax_r.set_xlim(0, 1.82)
    ax_r.set_title("Symmetrisk 1.000 Sub-ms vs. 1.000 Fine-ch + Alle 4 GBT-bånd <1%", fontsize=10.0)
    for i, (jv, uv) in enumerate(zip(jf_vals, uf_vals)):
        ax_r.text(jv + 0.022, i - h / 2, f"{jv:.3f}%", va="center", fontsize=7.6, fontweight="bold")
        ax_r.text(uv + 0.022, i + h / 2, f"{uv:.3f}%", va="center", fontsize=7.2, color="#4a5568")
    ax_r.legend(loc="upper right", fontsize=7.6, framealpha=0.95)
    ax_r.grid(axis="x", alpha=0.25)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG58 / "fig06_n58_r6_calibration_and_1000star_symmetric_synthesis.png", dpi=300)
    plt.close(fig)


def main() -> int:
    fsum, s3, pillars, peers, r6_rows, npz = load_data()
    fig01_matrix(fsum, pillars)
    fig02_r1(fsum)
    fig03_r2_bowtie(fsum, npz)
    fig04_r3_peers(fsum, peers)
    fig05_r4_r5(fsum, npz)
    fig06_r6_and_synthesis(fsum, s3, r6_rows)
    print("Generated 6 PNGs in", FIG58)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
