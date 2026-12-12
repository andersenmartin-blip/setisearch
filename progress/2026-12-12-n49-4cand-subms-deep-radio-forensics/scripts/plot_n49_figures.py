#!/usr/bin/env python3
"""Generate 6 publication-quality 300-DPI figures for Spor N49 (Six-Pillar Deep Radio Forensics)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS49 = ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics"
RES49 = WS49 / "results"
FIG49 = WS49 / "figures"
FIG49.mkdir(parents=True, exist_ok=True)

CANDS = ["HIP7339", "TIC239332587", "LHS1140", "TIC21832928"]
CAND_LABELS = {
    "HIP7339": "HIP 7339 (GBT_X, 11.975 MHz)",
    "TIC239332587": "TIC 239332587 / GJ 806 (GBT_X)",
    "LHS1140": "LHS 1140 (GBT_L, 1.877 MHz)",
    "TIC21832928": "TIC 21832928 / TOI-2128 (GBT_S)",
}

plt.rcParams.update({
    "font.size": 10.0,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.0,
    "xtick.labelsize": 9.0,
    "ytick.labelsize": 9.0,
    "legend.fontsize": 8.5,
    "figure.titlesize": 13.0,
    "figure.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 300,
})


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def main() -> None:
    fsum = json.loads((RES49 / "N49_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES49 / "N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n48_s3 = json.loads((ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio/results/N48_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n46_s3 = json.loads((ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n37_s3 = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    peers = load_csv(RES49 / "N49_PEER_AUDIT.csv")
    pillars = {r["star"]: r for r in load_csv(RES49 / "N49_CANDIDATE_PILLARS.csv")}
    r6_rows = load_csv(RES49 / "N49_R6_CALIBRATION_TRIALS.csv")
    npz = np.load(RES49 / "N49_FORENSIC_ARRAYS.npz")

    cand_by_star = {c["star"]: c for c in fsum["candidates"]}

    # ------------------------------------------------------------------
    # Fig 1: R1 Full-Scan 5-Window (0..240s) ON vs OFF Time Series (2x2)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.2), constrained_layout=True)
    roles_order = ["A1", "B1", "A2", "C1", "A3", "D1"]
    offsets = [0.0, 60.0, 120.0, 180.0, 240.0]

    for ax, star in zip(axes.flat, CANDS):
        cd = cand_by_star[star]
        wins = cd["windows"]
        xs_on, ys_on, xs_off, ys_off = [], [], [], []
        idx = 0
        for r_i, role in enumerate(roles_order):
            rw = sorted([w for w in wins if w["role"] == role], key=lambda x: x["t0_s"])
            for w in rw:
                if star in ("HIP7339", "TIC239332587"):
                    scv = max(w["p3_at_fcand_z"], w["p2_z"], w["p4_z"] if star == "TIC239332587" else 0.0)
                elif star == "LHS1140":
                    scv = w["p4_z"]
                else:
                    scv = w["p3_at_fcand_z"]
                if w["on_off"] == "ON":
                    xs_on.append(idx)
                    ys_on.append(max(scv, 0.8))
                else:
                    xs_off.append(idx)
                    ys_off.append(max(scv, 0.8))
                idx += 1
            if r_i < len(roles_order) - 1:
                ax.axvline(idx - 0.5, color="#cccccc", lw=0.9, ls=":")
        ax.bar(xs_on, ys_on, width=0.72, color="#1f78b4", alpha=0.85, label="ON (A1/A2/A3, 5 vinduer)")
        ax.bar(xs_off, ys_off, width=0.72, color="#d95f02", alpha=0.88, label="OFF (B1/C1/D1, 5 vinduer)")
        ax.axhline(7.0, color="#a50f15", ls="--", lw=1.2, label="R1 OFF-veto (7,0σ)")
        ax.set_yscale("log")
        ax.set_ylim(0.8, max(max(ys_on), max(ys_off)) * 2.4)
        ax.set_xticks([2.0, 7.0, 12.0, 17.0, 22.0, 27.0])
        ax.set_xticklabels(roles_order)
        ax.set_ylabel("Målrettet detektor-score (log σ)")
        pr = pillars[star]
        ax.set_title(f"{CAND_LABELS[star]}\nR1={bool(int(pr['r1_fire']))} | OFF max={pr['r1_off_win_max_z']}σ ({pr['r1_off_wins_ge7']}/15 >=7σ)")
        ax.grid(axis="y", linestyle=":", alpha=0.4)
        if star == "HIP7339":
            ax.legend(loc="upper left", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N49 Søjle R1: 5-Vinduers (0–240 s) Fuldscannings ON/OFF Persistens")
    fig.savefig(FIG49 / "fig_n49_01_r1_fullscan_5win_on_off_persistence.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 2: R2 Zero-DM Bowtie Collapse & LHS1140 Band-Loss Diagnostics
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.6), constrained_layout=True)

    # Left: 15-DM Bowtie normalized to DM=0 for the 4 candidates + ON peak comparison
    colors_c = {"HIP7339": "#1f78b4", "TIC239332587": "#d95f02", "LHS1140": "#7570b3", "TIC21832928": "#e7298a"}
    role_pick = {"HIP7339": "A3", "TIC239332587": "A3", "LHS1140": "A2", "TIC21832928": "A2"}
    x_dms = np.arange(-7, 8)
    for star in CANDS:
        dm_arr = npz[f"{star}_{role_pick[star]}_bowtie_dm"]
        z_arr = npz[f"{star}_{role_pick[star]}_bowtie_z"]
        # Use main BASE symmetric 15 points around 0
        order_idx = np.argsort(dm_arr)
        dm_s, z_s = dm_arr[order_idx], z_arr[order_idx]
        ax1.plot(dm_s, z_s, marker="o", ms=4.5, lw=1.6, color=colors_c[star], label=f"{star} ({role_pick[star]} DM=0: {float(np.max(z_s[dm_s==0])):.1f}σ)")

    ax1.axvline(0.0, color="#333333", ls="--", lw=1.0)
    ax1.set_xscale("symlog", linthresh=30.0)
    ax1.set_yscale("log")
    ax1.set_xlabel(r"Dispersion Measure DM ($\mathrm{pc\,cm^{-3}}$, symlog)")
    ax1.set_ylabel("Bowtie peak-score (log σ)")
    ax1.set_title("Søjle R2: 15-DM Bowtie & Zero-DM Kollaps")
    ax1.legend(loc="lower center", frameon=True, fontsize=8.3)
    ax1.grid(True, which="both", linestyle=":", alpha=0.4)

    # Right: ON DM=0 vs OFF DM=0 & Masked RFI (%) per star
    x2 = np.arange(len(CANDS))
    w = 0.28
    on_dm0 = [float(pillars[s]["r2_on_dm0_max_z"]) for s in CANDS]
    off_dm0 = [float(pillars[s]["r2_off_dm0_max_z"]) for s in CANDS]
    rfi_pct = [float(pillars[s]["r2_mean_rfi_pct"]) for s in CANDS]

    b_on = ax2.bar(x2 - w / 2, on_dm0, width=w, color="#1f78b4", label="ON max DM=0 (σ)")
    b_off = ax2.bar(x2 + w / 2, off_dm0, width=w, color="#d95f02", label="OFF max DM=0 (σ)")
    ax2.axhline(25.0, color="#555555", ls="--", lw=1.0, label="R2 ON DM=0 (25σ)")
    ax2.set_yscale("log")
    ax2.set_ylim(2, 6500)
    for rect, v in list(zip(b_on, on_dm0)) + list(zip(b_off, off_dm0)):
        ax2.text(rect.get_x() + rect.get_width() / 2.0, v * 1.15, f"{v:.0f}σ", ha="center", va="bottom", fontsize=7.8)
    for i, rf_v in enumerate(rfi_pct):
        ax2.text(i, 3.0, f"RFI={rf_v:.1f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.2", fc="#fff7bc", ec="#d95f02"))
    ax2.set_xticks(x2)
    ax2.set_xticklabels(["HIP 7339\n(GBT_X)", "TIC 239332587\n(GBT_X)", "LHS 1140\n(GBT_L, R2!)", "TIC 21832928\n(GBT_S)"])
    ax2.set_ylabel("Maks. Zero-DM impuls (log σ)")
    ax2.set_title("ON/OFF Zero-DM Impulser & LHS 1140 89,5% Båndtab")
    ax2.legend(loc="upper left", frameon=True, fontsize=8.2)
    ax2.grid(axis="y", linestyle=":", alpha=0.4)

    fig.suptitle("Spor N49 Søjle R2: Zero-DM Bowtie & L-bånds Impulstryk")
    fig.savefig(FIG49 / "fig_n49_02_r2_zerodm_bowtie_and_lhs1140_bandloss.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 3: R3 Same-Session & Cross-Sky Peer Coincidence Audit (2x2)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.6), constrained_layout=True)
    for ax, star in zip(axes.flat, CANDS):
        sub = [p for p in peers if p["candidate_star"] == star]
        y = np.arange(len(sub))
        lbls = []
        vals = []
        cols = []
        for p in sub:
            short_kind = "SESS" if p["peer_kind"] == "SAME_SESSION" else f"{float(p['sep_deg']):.0f}°"
            lbls.append(f"{p['peer_target']} ({short_kind})")
            if star in ("HIP7339", "TIC239332587"):
                zv = max(float(p["p3_at_fcand_z"]), float(p["p2_z"]) if star == "HIP7339" else float(p["p4_z"]))
            elif star == "LHS1140":
                zv = float(p["p4_z"])
            else:
                zv = float(p["p3_at_fcand_z"])
            vals.append(zv)
            cols.append("#d95f02" if zv >= 8.0 else "#6baed6")
        ax.barh(y, vals, color=cols, height=0.68, edgecolor="black", lw=0.45)
        ax.axvline(8.0, color="#a50f15", ls="--", lw=1.2, label="R3 Peer-grænse (8,0σ)")
        ax.set_yticks(y)
        ax.set_yticklabels(lbls, fontsize=7.6)
        ax.invert_yaxis()
        xmax = max(vals) if vals else 10.0
        ax.set_xlim(0, max(12.0, xmax * 1.18))
        for i, v in enumerate(vals):
            if v >= 8.0:
                ax.text(v + xmax * 0.02, i, f"{v:.1f}σ", va="center", fontsize=7.4, fontweight="bold", color="#a50f15")
        ax.set_xlabel("Målrettet signal-score i uafhængig peer-scanning (σ)")
        pr = pillars[star]
        ax.set_title(f"{star} ({pr['band_family']}): R3={bool(int(pr['r3_fire']))} (same={pr['r3_same_ge8']}/{pr['r3_same_total']}, cross={pr['r3_cross_ge8']}/{pr['r3_cross_total']})")
        ax.grid(axis="x", linestyle=":", alpha=0.4)
        if star == "HIP7339":
            handles = [
                Patch(facecolor="#d95f02", edgecolor="black", label="Peer >= 8,0σ"),
                Patch(facecolor="#6baed6", edgecolor="black", label="Peer < 8,0σ"),
                plt.Line2D([0], [0], color="#a50f15", lw=1.2, ls="--", label="8,0σ tærskel"),
            ]
            ax.legend(handles=handles, loc="upper right", frameon=True, fontsize=7.8)

    fig.suptitle("Spor N49 Søjle R3: 28 Samme-Sessions-Peers & 29 Himmel-Peers (>=10° væk)")
    fig.savefig(FIG49 / "fig_n49_03_r3_same_session_and_cross_sky_peers.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 4: R4 (.0002.h5 2.86 kHz Spectra) & R5 Raw OFF/Bandedge Evidence
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), constrained_layout=True)

    # Left panel: TIC21832928 .0002.h5 fine spectrum A2 ON vs B1 OFF around 3094 MHz
    f_on = npz["TIC21832928_A2_0002_freqs"]
    z_on = npz["TIC21832928_A2_0002_z"]
    f_off = npz["TIC21832928_B1_0002_freqs"]
    z_off = npz["TIC21832928_B1_0002_z"]
    # Downsample slightly for plotting clarity while preserving local maxima in 16-bin blocks
    step = 8
    n8 = (len(f_on) // step) * step
    f_p = f_on[:n8].reshape(-1, step).mean(axis=1)
    zon_p = z_on[:n8].reshape(-1, step).max(axis=1)
    zoff_p = z_off[:n8].reshape(-1, step).max(axis=1)
    ax1.plot(f_p, zon_p, color="#1f78b4", lw=1.0, alpha=0.85, label="TIC21832928 A2 ON (.0002.h5)")
    ax1.plot(f_p, zoff_p, color="#d95f02", lw=0.95, alpha=0.82, label="HIP83337 B1 OFF (.0002.h5)")
    ax1.axhline(7.0, color="#a50f15", ls="--", lw=1.1, label="7,0σ R4 OFF-tærskel")
    ax1.annotate("Præcis bærertone-match:\n3.094,00 MHz\nON=460,3σ / OFF=547,7σ", xy=(3094.004, 547.7), xytext=(3103, 280),
                 fontsize=8.3, fontweight="bold", color="#a50f15",
                 bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#a50f15"),
                 arrowprops=dict(arrowstyle="->", color="#a50f15", lw=1.1))
    ax1.set_yscale("log")
    ax1.set_ylim(1.0, 1200)
    ax1.set_xlabel("Frekvens (MHz, 2,86 kHz finkanalopløsning)")
    ax1.set_ylabel("Finkanal-score (log σ)")
    ax1.set_title("Søjle R4: TIC 21832928 (.0002.h5) 547,7σ Carrier i OFF")
    ax1.legend(loc="upper right", frameon=True, fontsize=8.2)
    ax1.grid(True, linestyle=":", alpha=0.4)

    # Right panel: R4 exact OFF match vs R5 raw 366.2 kHz OFF excess across all 4 candidates
    x4 = np.arange(len(CANDS))
    w4 = 0.34
    r4_ex = [float(pillars[s]["r4_0002_exact_off_z"]) for s in CANDS]
    r5_off = [float(pillars[s]["r5_raw_off_same_ch_z"]) for s in CANDS]
    b_r4 = ax2.bar(x4 - w4 / 2, r4_ex, width=w4, color="#2b8cbe", label="R4: .0002.h5 eksakt OFF-bin (σ)")
    b_r5 = ax2.bar(x4 + w4 / 2, r5_off, width=w4, color="#e34a33", label="R5: Rå 366 kHz OFF-kanal (σ)")
    ax2.axhline(7.0, color="#222222", ls="--", lw=1.1, label="7,0σ objektiv OFF-tærskel")
    ax2.set_yscale("log")
    ax2.set_ylim(1.0, 1800)
    for rect, v in list(zip(b_r4, r4_ex)) + list(zip(b_r5, r5_off)):
        ax2.text(rect.get_x() + rect.get_width() / 2.0, v * 1.15, f"{v:.1f}σ", ha="center", va="bottom", fontsize=7.8)
    ax2.set_xticks(x4)
    ax2.set_xticklabels(["HIP 7339\n(Ku-band)", "TIC 239332587\n(Ku-band)", "LHS 1140\n(AWS/PCS L)", "TIC 21832928\n(S-band Radar)"])
    ax2.set_ylabel("OFF-bekræftet kanalstyrke (log σ)")
    ax2.set_title("Søjle R4 & R5: Alle 4 Kandidater >= 8,0σ i Rå OFF")
    ax2.legend(loc="upper left", frameon=True, fontsize=8.2)
    ax2.grid(axis="y", linestyle=":", alpha=0.4)

    fig.suptitle("Spor N49 Søjle R4 & R5: .0002.h5 Højopløsning & ITU-Korrigeret Rå Kanal-OFF")
    fig.savefig(FIG49 / "fig_n49_04_r4_r5_0002_highres_spectra_and_bandedge.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 5: R6 1,000-Trial Real-Sky Calibration (False Excl=0%, Null FPR=0%)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.5), constrained_layout=True)
    r6 = fsum["r6_calibration"]
    cats = ["ETI Signal\nGenkaldelse\n(500 forsøg)", "Falsk\nUdelukkelse\n(mål = 0,0%)", "Syntetisk RFI\nGenfinding\n(250 forsøg)", "Ren Nullstøj\nFalsk Positiv\n(250 forsøg)"]
    vals_r6 = [r6["eti_recovery_pct"], r6["false_exclusion_pct"], r6["rfi_recall_pct"], r6["null_fpr_pct"]]
    cols_r6 = ["#1f78b4", "#33a02c", "#d95f02", "#7570b3"]
    bars = ax1.bar(np.arange(len(cats)), vals_r6, width=0.56, color=cols_r6, edgecolor="black", lw=0.6)
    for b, v in zip(bars, vals_r6):
        ax1.text(b.get_x() + b.get_width() / 2.0, v + 2.0, f"{v:.2f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    ax1.set_xticks(np.arange(len(cats)))
    ax1.set_xticklabels(cats)
    ax1.set_ylim(0, 114)
    ax1.set_ylabel("Andel (%)")
    ax1.set_title("R6 (1.000 Real-Sky Forsøg): 0,00% Falsk Udelukkelse")
    ax1.grid(axis="y", linestyle=":", alpha=0.4)

    # Panel B: Score distributions (ON max Z vs OFF max Z) for ETI, RFI, NULL
    eti_on = [float(r["on_max_z"]) for r in r6_rows if r["trial_type"] == "ETI"]
    eti_off = [float(r["off_max_z"]) for r in r6_rows if r["trial_type"] == "ETI"]
    rfi_on = [float(r["on_max_z"]) for r in r6_rows if r["trial_type"] == "RFI"]
    rfi_off = [float(r["off_max_z"]) for r in r6_rows if r["trial_type"] == "RFI"]
    nul_on = [float(r["on_max_z"]) for r in r6_rows if r["trial_type"] == "NULL"]

    ax2.scatter(eti_off, eti_on, s=16, alpha=0.55, color="#1f78b4", label=f"ETI-injektion (n={len(eti_on)}, 0% udelukket)")
    ax2.scatter(rfi_off, rfi_on, s=22, alpha=0.65, color="#d95f02", marker="^", label=f"Syntetisk RFI (n={len(rfi_on)}, {r6['rfi_recall_pct']:.1f}% fanget)")
    ax2.scatter([float(r["off_max_z"]) for r in r6_rows if r["trial_type"] == "NULL"], nul_on, s=16, alpha=0.55, color="#7f7f7f", label=f"Nullstøj (n={len(nul_on)}, 0% FPR)")
    ax2.axvline(10.0, color="#a50f15", ls="--", lw=1.1, label="R1 OFF-veto (10σ)")
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlim(3.5, 40)
    ax2.set_ylim(4.0, 40)
    ax2.set_xlabel("OFF max Z-score (log σ)")
    ax2.set_ylabel("ON max Z-score (log σ)")
    ax2.set_title("ON vs. OFF Fordeling i 1.000 Real-Sky Kontrolforsøg")
    ax2.legend(loc="lower right", frameon=True, fontsize=8.0)
    ax2.grid(True, which="both", linestyle=":", alpha=0.4)

    fig.suptitle("Spor N49 Søjle R6: Validering mod Ægte Båndstøj (GBT_X + PARKES_S + GBT_S)")
    fig.savefig(FIG49 / "fig_n49_05_r6_1000trial_realsky_calibration.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 6: Before N49 (k=4) vs After N49 (k=0) + Dual-Regime Exo Sub-1%
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), constrained_layout=True)

    c49 = s3["cohorts"]
    c48 = n48_s3["cohorts"]
    items_a = [
        ("N48 Før Forensik (500 stj., k=4)", c48["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"], "#bab0ac"),
        ("Tidligere 400-stj. N46 (k=0)", n46_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"], "#6baed6"),
        ("N49 Samlet 500 Sub-ms (k=0)", c49["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"], "#1b9e77"),
        ("N49 Nord GBT 392 Sub-ms (k=0)", c49["COMBINED_NORTH_GBT_392_EFF"]["jeffreys_f95_pct"], "#2b8cbe"),
        ("N49 Syd Parkes 108 Sub-ms (k=0)", c49["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"], "#31a354"),
    ]
    ya = np.arange(len(items_a))
    va = [v for _, v, _ in items_a]
    ca = [col for _, _, col in items_a]
    ax1.barh(ya, va, color=ca, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(va):
        ax1.text(val + 0.03, i, f"{val:.4f}%", va="center", fontsize=8.8, fontweight="bold")
    ax1.axvline(0.40, color="#a50f15", ls="--", lw=1.2, label="Sub-0,40% milepæl")
    ax1.set_xlim(0, 2.25)
    ax1.set_yticks(ya)
    ax1.set_yticklabels([lbl for lbl, _, _ in items_a], fontsize=8.8)
    ax1.invert_yaxis()
    ax1.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("500-Stjerne Sub-ms Lukning: 1,730% -> 0,3938% (k=0)")
    ax1.legend(loc="lower right", frameon=True)
    ax1.grid(axis="x", linestyle=":", alpha=0.4)

    items_b = [
        ("N47 Finkanal Exoplaneter (208, k=0)", c49["N47_REFERENCE_FINE_EXO_208_EFF"]["jeffreys_f95_pct"], "#31a354"),
        ("N49 Sub-ms Exoplaneter (241, k=0)", c49["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]["jeffreys_f95_pct"], "#1f78b4"),
        ("N48 Før Forensik Exo (241, k=3)", c48["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#bab0ac"),
        ("N37 Sub-ms GBT C/X (26, k=0)", n37_s3["cohorts"]["N37_ALL_CX_26STAR_EFF"]["jeffreys_f95_pct"], "#9e9ac8"),
        ("N49 Sub-ms GBT C/X (89, k=0)", c49["COMBINED_CXBAND_SUBMS_89_EFF"]["jeffreys_f95_pct"], "#d95f02"),
    ]
    yb = np.arange(len(items_b))
    vb = [v for _, v, _ in items_b]
    cb = [col for _, _, col in items_b]
    ax2.barh(yb, vb, color=cb, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(vb):
        ax2.text(val + 0.12, i, f"{val:.4f}%", va="center", fontsize=8.8, fontweight="bold")
    ax2.axvline(1.00, color="#1b9e77", ls="--", lw=1.2, label="Dual-Regime Sub-1,00% Exo-grænse")
    ax2.set_xlim(0, 8.7)
    ax2.set_yticks(yb)
    ax2.set_yticklabels([lbl for lbl, _, _ in items_b], fontsize=8.8)
    ax2.invert_yaxis()
    ax2.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax2.set_title("Dual-Regime Sub-1% Exoplanet-lukning & C/X (2,185%)")
    ax2.legend(loc="lower right", frameon=True)
    ax2.grid(axis="x", linestyle=":", alpha=0.4)

    fig.suptitle("Spor N49 Endelig Syntese: 104,69 Mia. Pixels Lukket med 0 Eksterne Kontakter (k=0)")
    fig.savefig(FIG49 / "fig_n49_06_500star_subms_and_dual_exo_synthesis.png", bbox_inches="tight")
    plt.close(fig)
    print("WROTE 6 N49 FIGURES TO:", FIG49)


if __name__ == "__main__":
    main()
