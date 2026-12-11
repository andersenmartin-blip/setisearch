#!/usr/bin/env python3
"""Generate 6 publication-grade 300-DPI figures for Spor N46."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS46 = ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics"
RES46 = WS46 / "results"
FIG46 = WS46 / "figures"
FIG46.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fig01_q1(q1_rows: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.4), sharey=False)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.82, bottom=0.14, wspace=0.22)
    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
    win_t = [0, 60, 120, 180, 240]

    for ax, (star, f0, status_txt) in zip(
        axes,
        [
            ("HIP60559", "11.176 Hz", "Q1 TRIGGERED: 3/3 OFF Scans >= 7.0σ"),
            ("HIP59406", "7.247 Hz", "B1 OFF Hits 50.96σ Mid-Scan (1/3 OFF >= 7.0σ)"),
        ],
    ):
        mat = np.zeros((len(roles), len(win_t)), dtype=float)
        for r in q1_rows:
            if r["star"] == star:
                ri = roles.index(r["role"])
                wi = int(r["window_idx"])
                mat[ri, wi] = float(r["z_max"])

        for wi, t_s in enumerate(win_t):
            xs = np.arange(len(roles)) + (wi - 2) * 0.14
            cols = ["#1f77b4" if r.startswith("A") else "#d95f02" for r in roles]
            ax.scatter(xs, mat[:, wi], s=36, c=cols, alpha=0.85, edgecolor="#222222", lw=0.4, zorder=4)

        on_max = [float(np.max(mat[i])) for i in (0, 2, 4)]
        off_max = [float(np.max(mat[i])) for i in (1, 3, 5)]
        ax.bar([0, 2, 4], on_max, width=0.58, color="#9ecae1", edgecolor="#1f77b4", alpha=0.55, label="ON Scans Max (5 Windows)")
        ax.bar([1, 3, 5], off_max, width=0.58, color="#fdae6b", edgecolor="#d95f02", alpha=0.55, label="OFF Scans Max (5 Windows)")
        for i in range(len(roles)):
            v = float(np.max(mat[i]))
            ax.text(i, v + 1.0, f"{v:.1f}σ", ha="center", va="bottom", fontsize=8.3, fontweight="bold",
                    color="#08306b" if i in (0, 2, 4) else "#8c2d04")

        ax.axhline(7.0, color="#2ca02c", ls="--", lw=1.3, label="Q1 OFF Gate (7.0σ)")
        ax.set_xticks(range(len(roles)))
        ax.set_xticklabels(["A1\n(ON)", "B1\n(OFF)", "A2\n(ON)", "C1\n(OFF)", "A3\n(ON)", "D1\n(OFF)"])
        ax.set_ylim(0, max(float(np.max(mat)) * 1.24, 24.0))
        ax.set_ylabel("Targeted Harmonic FFT Z-Score (σ)")
        ax.set_title(f"{star} (f0 = {f0}) — {status_txt}", fontsize=9.8)
        ax.legend(loc="upper right", frameon=True, fontsize=7.8)

    fig.suptitle("Spor N46 Pillar Q1: 5-Window Full-Scan (293.5s) Targeted ON vs. OFF Persistence", fontsize=12, fontweight="bold", y=0.95)
    fig.savefig(FIG46 / "fig_n46_01_q1_targeted_on_off_5window_persistence.png")
    plt.close(fig)


def fig02_q2(arrays: dict[str, np.ndarray], fsum: dict) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(13.0, 7.6), sharex=True)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.89, bottom=0.09, hspace=0.25)

    allocs = [
        (1164.0, 1300.0, "GNSS/ARNS\nRadar", "#d9d9d9"),
        (1300.0, 1400.0, "ARSR-4\nRadar", "#fcae91"),
        (1525.0, 1559.0, "Inmarsat/\nLigado", "#fee0b6"),
        (1559.0, 1610.0, "GPS/\nGLONASS", "#fdb863"),
        (1610.0, 1626.5, "Iridium\n90ms TDMA", "#fc9272"),
        (1670.0, 1710.0, "GOES/Met", "#decbe4"),
    ]

    for idx_ax, (ax, star, f0) in enumerate(zip(axes, ["HIP60559", "HIP59406"], ["11.176 Hz", "7.247 Hz"])):
        freqs = arrays[f"{star}_q2_freqs"]
        on_z = arrays[f"{star}_q2_on_max"]
        off_z = arrays[f"{star}_q2_off_max"]
        order = np.argsort(freqs)
        fx, ony, offy = freqs[order], on_z[order], off_z[order]

        for flo, fhi, lbl, col in allocs:
            ax.axvspan(flo, fhi, color=col, alpha=0.35, label=lbl if idx_ax == 0 else None)

        ax.plot(fx, ony, "-", color="#1f77b4", lw=1.4, label="Max ON Scan Z (5.86 MHz sub-bands)")
        ax.plot(fx, offy, "-", color="#d95f02", lw=1.2, alpha=0.88, label="Max OFF Scan Z (5.86 MHz sub-bands)")

        pk_i = int(np.argmax(ony))
        ax.scatter([fx[pk_i]], [ony[pk_i]], s=80, color="#d62728", zorder=5)
        ts = fsum["targets"][star]
        ax.annotate(
            f"Peak: {fx[pk_i]:.1f} MHz\nON={ony[pk_i]:.1f}σ, OFF={offy[pk_i]:.1f}σ\n({ts['q2_peak_alloc']})",
            (fx[pk_i], ony[pk_i]),
            xytext=(18, -14) if star == "HIP60559" else (-215, -12),
            textcoords="offset points",
            fontsize=8.0,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#d62728", alpha=0.94),
            arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9),
        )
        ax.set_ylabel("Sub-band Z-Score (σ)")
        ax.set_ylim(0, float(np.max(ony)) * 1.24)
        ax.set_title(f"{star} (f0 = {f0}) Across Full 1024–1926 MHz L-band (154 × 5.86 MHz Sub-bands)", fontsize=9.8)
        if idx_ax == 0:
            ax.legend(loc="upper left", ncol=4, fontsize=7.5, frameon=True, framealpha=0.92)
        else:
            ax.legend(loc="upper left", ncol=2, fontsize=8.0, frameon=True, framealpha=0.92)

    axes[1].set_xlabel("Frequency (MHz)")
    axes[1].set_xlim(1020, 1930)
    fig.suptitle("Spor N46 Pillar Q2: Full L-Band Channel-Resolved Localization (Iridium Spike vs. Broadband DM=0 Comb)", fontsize=11.8, fontweight="bold", y=0.96)
    fig.savefig(FIG46 / "fig_n46_02_q2_lband_spectral_localization_rfi_bands.png")
    plt.close(fig)


def fig03_q3(q3_rows: list[dict[str, str]], fsum: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.4))
    fig.subplots_adjust(left=0.06, right=0.98, top=0.80, bottom=0.14, wspace=0.22)

    for ax, (star, f0, tag) in zip(
        axes,
        [
            ("HIP60559", "11.176 Hz", "Moderate DM=0 Peak (14.8σ vs 7.5σ) — Q3 Not Triggered"),
            ("HIP59406", "7.247 Hz", "Q3 TRIGGERED: 8.7× Zero-DM Collapse (51.2σ vs 5.9σ)"),
        ],
    ):
        sub = sorted([r for r in q3_rows if r["star"] == star], key=lambda r: float(r["dm_pc_cm3"]))
        dms = [float(r["dm_pc_cm3"]) for r in sub]
        z_all = [float(r["z_all_unmasked"]) for r in sub]
        z_cln = [float(r["z_clean_astro_only"]) for r in sub]

        ax.plot(dms, z_all, "o-", color="#1f77b4", lw=2.0, ms=5.5, label="All Unmasked L-band Channels")
        ax.plot(dms, z_cln, "s--", color="#2ca02c", lw=1.7, ms=5.0, label="Known ITU/FCC RFI Bands Excised")
        ax.axvline(0.0, color="#d62728", ls=":", lw=1.3, label="DM = 0.0 pc cm^-3 (Terrestrial Origin)")

        ts = fsum["targets"][star]
        ax.text(
            0.03, 0.94,
            f"DM=0 Peak: {ts['q3_dm0_z']:.2f}σ\nMax |DM|>=5: {ts['q3_max_hi_dm_z']:.2f}σ\n±46.45 Bowtie Sym: {ts['q3_sym_46']:.3f}",
            transform=ax.transAxes, va="top", fontsize=8.2,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#fff4e6" if ts["q3_triggered"] else "#eef6fb",
                      edgecolor="#d94801" if ts["q3_triggered"] else "#1f77b4"),
        )
        ax.set_xlabel("Dispersion Measure DM (pc cm^-3)")
        ax.set_ylabel("Targeted Harmonic FFT Z-Score (σ)")
        ax.set_ylim(0, max(max(z_all), 20.0) * 1.24)
        ax.set_title(f"{star} (f0 = {f0})\n{tag}", fontsize=9.6)
        ax.legend(loc="upper right", frameon=True, fontsize=7.8)

    fig.suptitle("Spor N46 Pillar Q3: 13-Point Dispersion-Measure Bowtie & Known-RFI-Band Excision", fontsize=12, fontweight="bold", y=0.95)
    fig.savefig(FIG46 / "fig_n46_03_q3_dm_bowtie_and_band_excision.png")
    plt.close(fig)


def fig04_q4(q4_rows: list[dict[str, str]]) -> None:
    indep = sorted([r for r in q4_rows if r["peer_type"] == "INDEP_NIGHT_CROSS_SKY"], key=lambda r: float(r["mjd"]))
    sess = [r for r in q4_rows if r["peer_type"] == "SAME_SESSION_AGBT16A_999_238"]
    mjds = [float(r["mjd"]) - 57000.0 for r in indep]
    z605 = [float(r["hip60559_zmax"]) for r in indep]
    z594 = [float(r["hip59406_zmax"]) for r in indep]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.4), gridspec_kw={"width_ratios": [1.35, 0.9]})
    fig.subplots_adjust(left=0.06, right=0.98, top=0.83, bottom=0.15, wspace=0.22)

    ax1.scatter(mjds, z605, s=46, marker="o", color="#1f77b4", edgecolor="#08306b", label=f"11.176 Hz (HIP60559): {sum(z>=7 for z in z605)}/36 nights >= 7σ")
    ax1.scatter(mjds, z594, s=52, marker="^", color="#d95f02", edgecolor="#4d1e00", label=f"7.247 Hz (HIP59406): {sum(z>=7 for z in z594)}/36 nights >= 7σ")
    ax1.axhline(7.0, color="#2ca02c", ls="--", lw=1.3, label="Q4 Peer Gate (7.0σ, req >= 3 nights)")

    top594 = max(range(len(z594)), key=lambda i: z594[i])
    ax1.annotate(
        f"{indep[top594]['star']} OFF ({z594[top594]:.1f}σ)\n{indep[top594]['sep_deg']}° away",
        (mjds[top594], z594[top594]), xytext=(-90, -18), textcoords="offset points",
        fontsize=8.1, fontweight="bold", color="#7f2704",
        arrowprops=dict(arrowstyle="->", color="#7f2704", lw=0.8),
    )
    ax1.set_yscale("log")
    ax1.set_ylim(1.2, 110.0)
    ax1.set_xlabel("Observation Epoch (MJD - 57000) Across 36 Independent Nights")
    ax1.set_ylabel("Independent OFF-Scan Targeted Z-Score (σ)")
    ax1.set_title("Q4: 36-Night Cross-Sky Verification (> 21° From Targets)")
    ax1.legend(loc="upper left", frameon=True, fontsize=7.8)

    # Panel B: Same-session HIP60866 (6 scans immediately after HIP60559)
    roles = [r["role"] for r in sess]
    s605 = [float(r["hip60559_zmax"]) for r in sess]
    s594 = [float(r["hip59406_zmax"]) for r in sess]
    x = np.arange(len(roles))
    ax2.bar(x - 0.18, s605, width=0.34, color="#3182bd", edgecolor="#08306b", label=f"11.176 Hz ({sum(v>=7 for v in s605)}/6 >= 7σ)")
    ax2.bar(x + 0.18, s594, width=0.34, color="#e6550d", edgecolor="#7f2704", label=f"7.247 Hz ({sum(v>=7 for v in s594)}/6 >= 7σ)")
    ax2.axhline(7.0, color="#2ca02c", ls="--", lw=1.2)
    for i, (v1, v2) in enumerate(zip(s605, s594)):
        ax2.text(i - 0.18, v1 + 0.25, f"{v1:.1f}", ha="center", va="bottom", fontsize=7.3, fontweight="bold")
        ax2.text(i + 0.18, v2 + 0.25, f"{v2:.1f}", ha="center", va="bottom", fontsize=7.3)
    ax2.set_xticks(x)
    ax2.set_xticklabels(roles)
    ax2.set_ylim(0, max(s605 + s594) * 1.28)
    ax2.set_xlabel("HIP60866 Same-Session Scans (AGBT16A_999_238)")
    ax2.set_ylabel("Targeted Z-Score (σ)")
    ax2.set_title("Same-Night Peer Control: HIP60866 (Immediately Following)")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N46 Pillar Q4: Both Signals Independently Re-Detected Across 7–12 Unrelated Nights & >21° Separation", fontsize=11.8, fontweight="bold", y=0.95)
    fig.savefig(FIG46 / "fig_n46_04_q4_36night_cross_sky_peer_repetition.png")
    plt.close(fig)


def fig05_q5_q6(q5_rows: list[dict[str, str]], s3: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.3), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.subplots_adjust(left=0.06, right=0.98, top=0.83, bottom=0.15, wspace=0.25)

    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
    x = np.arange(len(roles))
    z605 = [float(r["med0002_peak_z"]) for r in q5_rows if r["star"] == "HIP60559"]
    z594 = [float(r["med0002_peak_z"]) for r in q5_rows if r["star"] == "HIP59406"]

    ax1.bar(x - 0.18, z605, width=0.34, color="#d95f02", edgecolor="#4d1e00", label="HIP60559 @ 1624.7 MHz (.0002.h5, burst=0.96–1.0)")
    ax1.bar(x + 0.18, z594, width=0.34, color="#1f77b4", edgecolor="#08306b", label="HIP59406 @ 1595.4 MHz (.0002.h5)")
    for i, v in enumerate(z605):
        ax1.text(i - 0.18, v * 1.08, f"{v:.0f}σ", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="#7f2704")
    for i, v in enumerate(z594):
        ax1.text(i + 0.18, v * 1.12, f"{v:.1f}", ha="center", va="bottom", fontsize=7.4, color="#08306b")
    ax1.set_yscale("log")
    ax1.set_ylim(2, 5500)
    ax1.set_xticks(x)
    ax1.set_xticklabels(["A1\nON", "B1\nOFF", "A2\nON", "C1\nOFF", "A3\nON", "D1\nOFF"])
    ax1.set_ylabel("1.0s Medium-Time (.0002.h5) Peak Z (σ)")
    ax1.set_title("Q5: All 6 HIP60559 Scans Saturate Iridium 1624.7 MHz (ON + OFF)")
    ax1.legend(loc="upper left", frameon=True, fontsize=7.6)

    q6 = s3["q6_calibration"]
    cats = ["ON-Only Beacon\nRecall (n=500)", "False Exclusion\nRate (n=500)", "Pure Null Noise\nFPR (n=500)"]
    vals = [float(q6["signal_recall_pct"]), float(q6["false_exclusion_pct"]), float(q6["null_fpr_pct"])]
    cols = ["#2ca02c", "#1f77b4", "#6baed6"]
    rects = ax2.bar(np.arange(3), vals, width=0.50, color=cols, edgecolor="#111111", lw=0.7)
    for rect, v, lbl in zip(rects, vals, ["100.0%\n(500/500)", "0.0%\n(0/500)", "0.0%\n(0/500)"]):
        ax2.text(rect.get_x() + rect.get_width() / 2, v + 2.5, lbl, ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax2.axhline(90.0, color="#2ca02c", ls="--", lw=1.1, label="Min Recall Gate (90%)")
    ax2.axhline(1.0, color="#d62728", ls=":", lw=1.2, label="Max False-Exclusion Gate (1.0%)")
    ax2.set_xticks(np.arange(3))
    ax2.set_xticklabels(cats)
    ax2.set_ylim(0, 122)
    ax2.set_ylabel("Calibration Percentage (%)")
    ax2.set_title(f"Q6: 1,000-Trial Real GBT_L Calibration ({q6['template_star']} Template)")
    ax2.legend(loc="center right", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N46 Pillars Q5 & Q6: Multi-Product Iridium Saturation & 100%/0%/0% Calibration", fontsize=11.8, fontweight="bold", y=0.95)
    fig.savefig(FIG46 / "fig_n46_05_q5_multiproduct_and_q6_1000trial_calibration.png")
    plt.close(fig)


def fig06_closure(s3: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4), gridspec_kw={"width_ratios": [1.22, 1.0]})
    fig.subplots_adjust(left=0.06, right=0.98, top=0.83, bottom=0.18, wspace=0.44)

    n_stars = [50, 75, 100, 150, 200, 250, 276, 400]
    labels = ["N23\n(50)", "N27\n(75)", "N29\n(100)", "N32\n(150)", "N33\n(200)", "N35\n(250)", "N37\n(276)", "N46 Closure\n(400, k=0)"]
    f95_k0 = [3.85116, 2.58860, 1.95318, 1.30197, 0.97969, 0.78420, 0.71039, s3["cohorts"]["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"]]
    f95_pks = [6.74623, 6.74623, 4.76939, 3.84328, 2.58124, 2.58123, s3["cohorts"]["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"]]

    ax1.plot(n_stars, f95_k0, "o-", color="#1f77b4", lw=2.2, ms=6.5, label="All-Sky Sub-ms EFF f95 (k=0 after N46)")
    ax1.scatter([400], [1.41453], s=75, marker="x", color="#d62728", lw=2.0, zorder=5, label="N45 Interim Blind-Locked (k=2: 1.415%)")
    ax1.plot([276, 400], [0.71039, 1.41453], ":", color="#d62728", lw=1.2)
    ax1.plot(n_stars[1:], f95_pks, "s--", color="#ff7f0e", lw=1.8, ms=5.5, label="Parkes South EFF f95 (100 stars, k=0)")
    ax1.axhline(0.50, color="#2ca02c", ls="-.", lw=1.4, label="Sub-0.50% All-Sky Milestone (0.50%)")
    ax1.axhline(2.00, color="#ff7f0e", ls=":", lw=1.2, label="Sub-2.00% Parkes Milestone (2.00%)")

    ax1.annotate(f"N46 k=0:\n{f95_k0[-1]:.5f}%\n(SUB-0.50%!)", (400, f95_k0[-1]), xytext=(-108, -16), textcoords="offset points",
                 fontsize=8.2, fontweight="bold", color="#08306b", arrowprops=dict(arrowstyle="->", color="#08306b", lw=0.9))
    ax1.annotate(f"100 Parkes (k=0):\n{f95_pks[-1]:.3f}%", (400, f95_pks[-1]), xytext=(-108, 16), textcoords="offset points",
                 fontsize=8.0, fontweight="bold", color="#8c2d04", arrowprops=dict(arrowstyle="->", color="#8c2d04", lw=0.9))

    ax1.set_yscale("log")
    ax1.set_xlim(35, 435)
    ax1.set_ylim(0.35, 9.5)
    ax1.set_xticks(n_stars)
    ax1.set_xticklabels(labels, rotation=20, ha="right", fontsize=7.8)
    ax1.set_ylabel("Jeffreys 95% Upper Limit f95 (%)")
    ax1.set_title("400-Star Sub-ms Census Progression (N23 → N46 Closure)")
    ax1.legend(loc="upper right", fontsize=7.3, frameon=True, framealpha=0.93)

    co = s3["cohorts"]
    bars = [
        ("All-Sky 400 RAW (k=0)", co["COMBINED_ALLSKY_SUBMS_400STAR_RAW"]["jeffreys_f95_pct"], "#08519c"),
        ("All-Sky 400 EFF (k=0)", co["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"], "#1f77b4"),
        ("Clean RFI<=80 385 (k=0)", co["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"], "#3182bd"),
        ("GBT North 300 EFF (k=0)", co["COMBINED_NORTH_GBT_300STAR_EFF"]["jeffreys_f95_pct"], "#6baed6"),
        ("Exoplanet 161 EFF (k=0)", co["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#2ca02c"),
        ("N45 Cohort 124 EFF (k=0)", co["N45_ALL_124_EFF"]["jeffreys_f95_pct"], "#9e9ac8"),
        ("Parkes South 100 EFF (k=0)", co["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"], "#ff7f0e"),
    ]
    yb = np.arange(len(bars))
    vals = [b[1] for b in bars]
    cols = [b[2] for b in bars]
    ax2.barh(yb, vals, color=cols, edgecolor="#222222", lw=0.6, height=0.62)
    for i, v in enumerate(vals):
        ax2.text(v + 0.04, i, f"{v:.5f}%", va="center", ha="left", fontsize=8.1, fontweight="bold")
    ax2.axvline(0.50, color="#2ca02c", ls="--", lw=1.2, label="0.50% All-Sky Target")
    ax2.axvline(2.00, color="#ff7f0e", ls=":", lw=1.2, label="2.00% Parkes Target")
    ax2.set_yticks(yb)
    ax2.set_yticklabels([b[0] for b in bars], fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 2.55)
    ax2.set_xlabel("Jeffreys 95% Upper Limit f95 (%)")
    ax2.set_title("Final k=0 400-Star Sub-ms Cohorts (84.56B Raw Pixels)")
    ax2.legend(loc="center right", bbox_to_anchor=(0.99, 0.50), frameon=True, fontsize=7.8, framealpha=0.94)

    fig.suptitle("Spor N46 Closure: Both Candidates PROVEN_RFI (k=0) → 400-Star Sub-ms Breaks Sub-0.50% (0.49186%)", fontsize=11.6, fontweight="bold", y=0.95)
    fig.savefig(FIG46 / "fig_n46_06_400star_sub0p5pct_closure_progression.png")
    plt.close(fig)


def main() -> int:
    fsum = json.loads((RES46 / "N46_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES46 / "N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    q1_rows = load_csv(RES46 / "N46_Q1_TARGETED_ON_OFF_PERSISTENCE.csv")
    q3_rows = load_csv(RES46 / "N46_Q3_DM_BOWTIE_AND_EXCISION.csv")
    q4_rows = load_csv(RES46 / "N46_Q4_CROSS_SKY_36NIGHT_PEERS.csv")
    q5_rows = load_csv(RES46 / "N46_Q5_MULTIPRODUCT_FINE_MED.csv")
    arrays = dict(np.load(RES46 / "n46_forensic_arrays.npz"))

    fig01_q1(q1_rows)
    fig02_q2(arrays, fsum)
    fig03_q3(q3_rows, fsum)
    fig04_q4(q4_rows)
    fig05_q5_q6(q5_rows, s3)
    fig06_closure(s3)

    for p in sorted(FIG46.glob("fig_n46_*.png")):
        print(f"Wrote {p.name} ({p.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
