#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N35 (250-Star Sub-0.80% Gaia DR4 Sub-ms SETI)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse"
RES = WS / "results"
FIG = WS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

N23_CAT_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
N23_STAGE3_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_STAGE3_SUMMARY.json"
N27_CAT_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv"
N27_STAGE3_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_STAGE3_SUMMARY.json"
N29_CAT_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv"
N29_STAGE3_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_STAGE3_SUMMARY.json"
N32_CAT_PATH = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv"
N32_STAGE3_PATH = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_STAGE3_SUMMARY.json"
N33_CAT_PATH = ROOT / "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_50STAR_DR4_SUBMS_CATALOG.csv"
N33_STAGE3_PATH = ROOT / "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_STAGE3_SUMMARY.json"
N34_STAGE3_PATH = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.8,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.3,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _save(fig: plt.Figure, name: str) -> None:
    out = FIG / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)


def fig1_benchmark(subms: dict, trials: list[dict[str, str]]) -> None:
    bench = subms["benchmark"]
    chans = [
        ("P1_PERIODIC_BEACON_FFT", "P1 Periodic\nFFT Beacon", "#1f77b4"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2 Dispersed/\nAnti-Dispersed", "#2ca02c"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3 Sub-Band\nDigital Packet", "#9467bd"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4 Non-Periodic\nCoded PPM", "#d62728"),
    ]
    labels = [c[1] for c in chans] + ["NULL_NOISE\n(400 trials)"]
    n35_vals = [float(bench[c[0]]["recall_own_pct"]) for c in chans] + [float(bench["NULL_NOISE_FPR"]["fpr_pct"])]
    cl_vals = [float(bench[c[0]]["classical_18s_recall_pct"]) for c in chans] + [float(bench["NULL_NOISE_FPR"]["classical_fpr_pct"])]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 6.0), gridspec_kw={"width_ratios": [1.28, 1.0]})

    x = np.arange(len(labels))
    w = 0.36
    cols = [c[2] for c in chans] + ["#4a5568"]
    bars1 = ax1.bar(x - w / 2, n35_vals, w, color=cols, edgecolor="black", linewidth=0.65, label="Spor N35 Sub-ms Pipeline (dt = 349.5 us)")
    bars2 = ax1.bar(x + w / 2, cl_vals, w, color="#cbd5e1", edgecolor="#475569", hatch="//", linewidth=0.65, label="Classical 18.25s Time-Collapsed Baseline")

    for i, b in enumerate(bars1):
        v = b.get_height()
        txt = f"{v:.2f}%" if i < 4 else f"N35:\n{v:.2f}%"
        ax1.text(b.get_x() + b.get_width() / 2, v + 2.0, txt, ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#0f172a")
    for i, b in enumerate(bars2):
        txt = "0.0%" if i < 4 else "Cl:\n0.0%"
        ax1.text(b.get_x() + b.get_width() / 2, 2.0, txt, ha="center", va="bottom", fontsize=7.6, color="#475569")

    ax1.axhline(94.0, color="#0d9488", linestyle="--", linewidth=1.1, alpha=0.8, label="94% Benchmark Target")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 130)
    ax1.set_ylabel("Recall / False-Positive Rate (%)")
    ax1.set_title("A. Stratified 2,000-Trial Benchmark vs. Classical 18s (All Bands)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.96)

    bands = [("GBT_L", "GBT L-band (HIP37766 OFF)", "#1f77b4"),
             ("GBT_S", "GBT S-band (HIP95575 OFF)", "#d97706"),
             ("PARKES_S", "Parkes S-band (HIP113576 OFF)", "#15803d")]
    ch_short = ["P1", "P2", "P3", "P4"]
    xb = np.arange(4)
    wb = 0.26
    for bi, (bk, blbl, bcol) in enumerate(bands):
        rec_b = []
        for ck, _, _ in chans:
            sub_t = [t for t in trials if t["suite"] == ck and t["band_family"] == bk]
            hit = sum(1 for t in sub_t if str(t["detected_own"]) in ("1", "true", "True"))
            rec_b.append(100.0 * hit / max(1, len(sub_t)))
        bs = ax2.bar(xb + (bi - 1) * wb, rec_b, wb, color=bcol, edgecolor="black", linewidth=0.55, label=blbl)
        for b in bs:
            v = b.get_height()
            ax2.text(b.get_x() + b.get_width() / 2, v + 0.55, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

    ax2.set_xticks(xb)
    ax2.set_xticklabels(ch_short)
    ax2.set_ylim(85, 106)
    ax2.set_ylabel("Own-Channel Injection Recall (%)")
    ax2.set_title(f"B. Per-Telescope Band Sensitivity (Mean Recall = {bench['mean_signal_recall_pct']:.2f}%)")
    ax2.legend(loc="lower right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N35 Gaia DR4 Sub-Millisecond Calibration & Null Benchmark (2,000 Stratified Trials)", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n35_01_dr4_subms_4ch_benchmark.png")


def fig2_on_off(cad_rows: list[dict[str, str]], vet_rows: list[dict[str, str]]) -> None:
    vet_map = {(v["star"], v["channel"]): v["verdict"] for v in vet_rows if v["row_type"] == "STAGE2_TRIGGER"}

    panels = [
        ("P1_PERIODIC_BEACON_FFT", "p1_on_2nd", "p1_off_max", 8.5, "P1 Periodic FFT (2nd ON vs OFF max)"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_on_max", "p2_off_max", 8.5, "P2 Dispersed/Anti-Dispersed Pulse (ON vs OFF max)"),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_on_max", "p3_off_max", 8.5, "P3 Sub-Band Digital Packet (ON vs OFF max)"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_on_2nd", "p4_off_max", 7.0, "P4 Coded PPM Train (2nd ON vs OFF max)"),
    ]

    verdict_styles = {
        "KNOWN_SBAND_GLOBALSTAR_MSS_2483_2500MHZ": ("Globalstar/ISM 2483.7 MHz (HIP12158)", "#9333ea", "D"),
        "KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ": ("S-band Wi-Fi/ISM 2448.5 MHz (HIP36121)", "#ea580c", "s"),
        "ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK": ("Zero-DM Spark/Sweep Leak (HIP72659)", "#dc2626", "*"),
    }

    fig, axes = plt.subplots(2, 2, figsize=(14.4, 10.2))
    axes_flat = axes.ravel()
    seen_labels = set()

    for ax, (ch, on_col, off_col, gate, title) in zip(axes_flat, panels):
        ax.set_xscale("symlog", linthresh=10.0)
        ax.set_yscale("symlog", linthresh=10.0)

        g_vals = np.array([0.0, 1.0, 5.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 2200.0])
        ax.plot(g_vals, g_vals, linestyle="--", color="#64748b", linewidth=1.0, alpha=0.75, label="ON = OFF" if "ON=OFF" not in seen_labels else None)
        ax.plot(g_vals, 1.25 * g_vals, linestyle=":", color="#0f766e", linewidth=1.0, alpha=0.75, label="ON = 1.25x OFF Gate" if "1.25x" not in seen_labels else None)
        ax.axhline(gate, color="#dc2626", linestyle="-.", linewidth=1.0, alpha=0.7, label="Stage 2 Threshold (8.5 / 7.0)" if "gate" not in seen_labels else None)
        seen_labels.update(["ON=OFF", "1.25x", "gate"])

        non_trig = [r for r in cad_rows if (r["star"], ch) not in vet_map]
        trigs = [r for r in cad_rows if (r["star"], ch) in vet_map]

        for band, col, mk, lbl in [
            ("GBT_L", "#1f77b4", "o", "Sub-gate GBT L-band"),
            ("GBT_S", "#f59e0b", "o", "Sub-gate GBT S-band"),
            ("PARKES_S", "#16a34a", "^", "Sub-gate Parkes S-band"),
        ]:
            sub = [r for r in non_trig if r["band_family"] == band]
            if not sub:
                continue
            xs = [max(0.0, float(r[off_col])) for r in sub]
            ys = [max(0.0, float(r[on_col])) for r in sub]
            l_use = lbl if lbl not in seen_labels else None
            if l_use:
                seen_labels.add(lbl)
            ax.scatter(xs, ys, s=36, c=col, marker=mk, alpha=0.76, edgecolor="white", linewidth=0.4, label=l_use, zorder=3)

        offsets = {
            ("HIP12158", "P3_SUBBAND_DIGITAL_PACKET"): (14, -10),
            ("HIP36121", "P3_SUBBAND_DIGITAL_PACKET"): (14, 12),
            ("HIP72659", "P2_DISPERSED_ANTIDISPERSED_PULSE"): (12, 10),
        }
        for r in trigs:
            vd = vet_map[(r["star"], ch)]
            vlbl, vcol, vmk = verdict_styles[vd]
            x0, y0 = max(0.0, float(r[off_col])), max(0.0, float(r[on_col]))
            l_use = vlbl if vlbl not in seen_labels else None
            if l_use:
                seen_labels.add(vlbl)
            sz = 175 if vmk == "*" else 98
            ax.scatter([x0], [y0], s=sz, c=vcol, marker=vmk, edgecolor="black", linewidth=0.8, label=l_use, zorder=6)
            dx, dy = offsets.get((r["star"], ch), (8, 4))
            ax.annotate(r["star"], (x0, y0), xytext=(dx, dy), textcoords="offset points", fontsize=8.2, fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.16", fc="white", ec=vcol, alpha=0.92),
                        arrowprops=dict(arrowstyle="-", color=vcol, lw=0.7), zorder=7)

        ax.set_xlim(-0.5, 2200)
        ax.set_ylim(-0.5, 1100)
        ax.set_xlabel("OFF-Scan Max Score (symlog, linthresh=10)")
        ax.set_ylabel("ON-Scan Gate Score (symlog, linthresh=10)")
        ax.set_title(title)

    handles, labels = [], []
    for ax in axes_flat:
        h, l = ax.get_legend_handles_labels()
        for hi, li in zip(h, l):
            if li not in labels:
                handles.append(hi)
                labels.append(li)
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=3, frameon=True, framealpha=0.96)
    fig.suptitle("Spor N35 ON vs. OFF Diagnostic Space Across 50 Gaia DR4 Stars & 3 Stage 2 Triggers (Zero Unresolved)", fontsize=12.8, fontweight="bold", y=0.995)
    fig.tight_layout()
    _save(fig, "fig_n35_02_on_off_diagnostic_4ch.png")


def fig3_sky_and_tiers(
    n23: list[dict[str, str]], n27: list[dict[str, str]], n29: list[dict[str, str]],
    n32: list[dict[str, str]], n33: list[dict[str, str]], n35: list[dict[str, str]],
) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    fig = plt.figure(figsize=(14.6, 10.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1.0], hspace=0.52, wspace=0.22)
    ax_sky = fig.add_subplot(gs[0, :], projection="aitoff")
    ax_sky.grid(True, alpha=0.35)

    prior_200 = n23 + n27 + n29 + n32 + n33
    x_p, y_p = to_aitoff(np.array([float(r["ra_deg"]) for r in prior_200]), np.array([float(r["dec_deg"]) for r in prior_200]))
    ax_sky.scatter(x_p, y_p, s=30, c="#94a3b8", marker="o", alpha=0.58, edgecolor="#334155", linewidth=0.40,
                   label="Prior N23+N27+N29+N32+N33 Sub-ms Baseline (200 stars: 150 GBT, 50 Parkes)", zorder=3)

    n35_groups = [
        ([r for r in n35 if r["priority_tier"] == "TIER3_DR4_NEW_NSS"], "N35 TIER3: GBT DR4 NSS & Astrometric (12 stars)", "#7c3aed", "P", 78),
        ([r for r in n35 if r["priority_tier"] == "TIER4_HIGH_RUWE_NEARBY" and r["telescope"] == "GBT"], "N35 TIER4: GBT High-RUWE / Nearby (13 stars)", "#1f77b4", "o", 74),
        ([r for r in n35 if r["priority_tier"] == "TIER4_HIGH_RUWE_NEARBY" and r["telescope"] == "Parkes"], "N35 TIER4: South Parkes Quota (25 stars)", "#16a34a", "^", 80),
    ]
    for sub, lbl, col, mk, sz in n35_groups:
        if not sub:
            continue
        x, y = to_aitoff(np.array([float(r["ra_deg"]) for r in sub]), np.array([float(r["dec_deg"]) for r in sub]))
        ax_sky.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.6, label=lbl, zorder=5)

    callouts = {
        "HIP12158": (16, 14),
        "HIP36121": (-65, 10),
        "HIP72659": (-18, 16),
        "HIP113576": (12, 8),
        "HIP67155": (-74, -18),
    }
    for r in n35:
        if r["star"] in callouts:
            x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
            dx, dy = callouts[r["star"]]
            ax_sky.annotate(r["star"], (x[0], y[0]), xytext=(dx, dy), textcoords="offset points", fontsize=8.0, fontweight="bold",
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#334155", alpha=0.90),
                            arrowprops=dict(arrowstyle="-", color="#475569", lw=0.7), zorder=8)

    ax_sky.set_title("A. Complete 250-Star All-Sky Sub-Millisecond Census Footprint (175 GBT North + 75 Parkes South)", pad=14)
    ax_sky.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2, frameon=True, framealpha=0.96)

    ax_b = fig.add_subplot(gs[1, 0])
    campaigns = ["N23\n(50)", "N27\n(25)", "N29\n(25)", "N32\n(50)", "N33\n(50)", "N35\n(50)", "Total\n(250)"]
    gbt_l = [sum(1 for r in n23 if r["telescope"] == "GBT"), 0, sum(1 for r in n29 if r["band"] == "L-band"),
             sum(1 for r in n32 if r["band_family"] == "GBT_L"), sum(1 for r in n33 if r["band_family"] == "GBT_L"),
             sum(1 for r in n35 if r["band_family"] == "GBT_L"), 0]
    gbt_s = [0, 0, sum(1 for r in n29 if r["band"] == "S-band"),
             sum(1 for r in n32 if r["band_family"] == "GBT_S"), sum(1 for r in n33 if r["band_family"] == "GBT_S"),
             sum(1 for r in n35 if r["band_family"] == "GBT_S"), 0]
    pks_s = [sum(1 for r in n23 if r["telescope"] == "Parkes"), len(n27), 0,
             sum(1 for r in n32 if r["band_family"] == "PARKES_S"), sum(1 for r in n33 if r["band_family"] == "PARKES_S"),
             sum(1 for r in n35 if r["band_family"] == "PARKES_S"), 0]
    gbt_l[6], gbt_s[6], pks_s[6] = sum(gbt_l[:6]), sum(gbt_s[:6]), sum(pks_s[:6])

    xc = np.arange(len(campaigns))
    ax_b.bar(xc, gbt_l, 0.56, color="#1f77b4", edgecolor="black", linewidth=0.5, label=f"GBT L-band ({gbt_l[6]})")
    ax_b.bar(xc, gbt_s, 0.56, bottom=gbt_l, color="#f59e0b", edgecolor="black", linewidth=0.5, label=f"GBT S-band ({gbt_s[6]})")
    ax_b.bar(xc, pks_s, 0.56, bottom=np.array(gbt_l) + np.array(gbt_s), color="#16a34a", edgecolor="black", linewidth=0.5, label=f"Parkes S-band ({pks_s[6]})")
    totals = np.array(gbt_l) + np.array(gbt_s) + np.array(pks_s)
    for i, t in enumerate(totals):
        ax_b.text(i, t + 3.5, str(t), ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax_b.set_xticks(xc)
    ax_b.set_xticklabels(campaigns)
    ax_b.set_ylim(0, 285)
    ax_b.set_ylabel("Distinct Stars")
    ax_b.set_title("B. 250-Star Band Architecture (175 GBT + 75 Parkes)")
    ax_b.legend(loc="upper left", frameon=True, framealpha=0.95)

    ax_d = fig.add_subplot(gs[1, 1])
    flag_labels = ["New Exo\nHosts", "DR4 NSS\nTargets", "Parkes South\n< 12.9 pc", "Clean RFI\n<= 80%", "RUWE\n>= 1.4"]
    flag_vals = [
        sum(1 for r in n35 if str(r["exoplanet_host"]).lower() == "true"),
        sum(1 for r in n35 if str(r["nss_any"]).lower() == "true"),
        sum(1 for r in n35 if r["band_family"] == "PARKES_S"),
        sum(1 for r in n35 if float(r["mean_rfi_pct"]) <= 80.0),
        sum(1 for r in n35 if float(r["ruwe"]) >= 1.4),
    ]
    xf = np.arange(len(flag_labels))
    fcols = ["#94a3b8", "#7c3aed", "#16a34a", "#0284c7", "#d97706"]
    bars = ax_d.bar(xf, flag_vals, 0.55, color=fcols, edgecolor="black", linewidth=0.55)
    for b in bars:
        v = int(b.get_height())
        ax_d.text(b.get_x() + b.get_width() / 2, v + 0.8, f"{v}/50", ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    ax_d.set_xticks(xf)
    ax_d.set_xticklabels(flag_labels)
    ax_d.set_ylim(0, 58)
    ax_d.set_ylabel("N35 Star Count")
    ax_d.set_title("C. Scientific Composition & Cleanliness in Spor N35")

    fig.suptitle("Spor N35 Target Demographics: Completing the 250-Star All-Sky Sub-Millisecond Sample", fontsize=12.8, fontweight="bold", y=0.96)
    _save(fig, "fig_n35_03_250star_allsky_and_tiers.png")


def fig4_prevalence(
    n23_s3: dict, n27_s3: dict, n29_s3: dict, n32_s3: dict,
    n33_s3: dict, n35_s3: dict, n34_s3: dict,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 6.4), gridspec_kw={"width_ratios": [1.10, 1.35]})

    steps = [
        ("N23\n(50)", float(n23_s3["cohorts"]["N23_ALL_50"]["jeffreys_f95_pct"]), float(n23_s3["cohorts"]["N23_ALL_50"]["n_eff"])),
        ("N27\n(75)", float(n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]["jeffreys_f95_pct"]), float(n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]["n_eff"])),
        ("N29\n(100)", float(n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["jeffreys_f95_pct"]), float(n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["n_eff"])),
        ("N32\n(150)", float(n32_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]["jeffreys_f95_pct"]), float(n32_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]["n_eff"])),
        ("N33\n(200)", float(n33_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_200STAR_EFF"]["jeffreys_f95_pct"]), float(n33_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_200STAR_EFF"]["n_eff"])),
        ("N35\n(250)", float(n35_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["jeffreys_f95_pct"]), float(n35_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["n_eff"])),
    ]
    xs = np.arange(len(steps))
    vals = [s[1] for s in steps]
    bars = ax1.bar(xs, vals, 0.56, color=["#64748b", "#2ca02c", "#1f77b4", "#ea580c", "#9333ea", "#dc2626"], edgecolor="black", linewidth=0.65)
    fine_405 = float(n34_s3["cohorts"]["COMBINED_ALLSKY_LS_405STAR_EFF"]["jeffreys_f95_pct"])
    ax1.axhline(0.80, color="#b91c1c", linestyle="--", linewidth=1.4, label="SUB-0.80% Milestone (Achieved: 0.784%)")
    ax1.axhline(fine_405, color="#0d9488", linestyle="-.", linewidth=1.2, label=f"Fine-Channel 405-Star N34 ({fine_405:.3f}%)")
    for b, st in zip(bars, steps):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08,
                 f"{st[1]:.3f}%\n(N_eff={st[2]:.0f})", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax1.set_xticks(xs)
    ax1.set_xticklabels([s[0] for s in steps])
    ax1.set_ylim(0, 4.75)
    ax1.set_ylabel("Jeffreys 95% Prevalence Upper Bound (%)")
    ax1.set_title("A. Dual-Regime Sub-0.80% Trajectory: N23 -> N35 (250 Stars)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.95)

    coh = n35_s3["cohorts"]
    rows_show = [
        ("Combined All-Sky Raw (250)", "COMBINED_ALLSKY_SUBMS_250STAR_RAW", "#0f766e"),
        ("Combined All-Sky Eff (250)", "COMBINED_ALLSKY_SUBMS_250STAR_EFF", "#dc2626"),
        ("Clean <=80% RFI Eff (240)", "COMBINED_CLEAN_RFI_LE80_EFF", "#0284c7"),
        ("Combined North GBT Eff (175)", "COMBINED_NORTH_GBT_175STAR_EFF", "#1f77b4"),
        ("All-Sky Exoplanet Hosts (134)", "COMBINED_ALLSKY_SUBMS_EXO_EFF", "#9333ea"),
        ("Combined South Parkes (75)", "COMBINED_SOUTH_PARKES_75STAR_EFF", "#16a34a"),
        ("N35 P3 Sub-Band Eff (50)", "P3_SUBBAND_DIGITAL_PACKET", "#d97706"),
        ("N35 Gaia DR4 Total Eff (50)", "N35_ALL_50_EFF", "#ea580c"),
        ("N35 Parkes South Cohort (25)", "N35_PARKES", "#15803d"),
    ][::-1]
    y = np.arange(len(rows_show))
    jf_vals = [float(coh[k]["jeffreys_f95_pct"]) for _, k, _ in rows_show]
    uf_vals = [float(coh[k]["uniform_f95_pct"]) for _, k, _ in rows_show]
    cols = [c for _, _, c in rows_show]

    ax2.barh(y + 0.16, jf_vals, 0.30, color=cols, edgecolor="black", linewidth=0.5, label="Jeffreys 95% Bound")
    ax2.barh(y - 0.16, uf_vals, 0.30, color=cols, alpha=0.35, edgecolor="black", linewidth=0.5, hatch="//", label="Uniform 95% Bound")
    ax2.axvline(0.80, color="#b91c1c", linestyle="--", linewidth=1.2, label="0.80% / 1.00% Benchmarks")
    ax2.axvline(1.00, color="#1d4ed8", linestyle=":", linewidth=1.1)

    for yi, jv, uv in zip(y, jf_vals, uf_vals):
        ax2.text(max(jv, uv) + 0.25, yi, f"{jv:.3f}% (Unif {uv:.2f}%)", va="center", ha="left", fontsize=7.9, fontweight="bold")

    ax2.set_yticks(y)
    ax2.set_yticklabels([lbl for lbl, _, _ in rows_show])
    ax2.set_xlim(0, 16.5)
    ax2.set_xlabel("95% Credible Upper Limit f_95 (k = 0 Unresolved ETI) (%)")
    ax2.set_title("B. Cohort Upper Limits Across Telemetry, Hemisphere & Exoplanet Cohorts")
    ax2.legend(loc="upper right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N35 Dual-Regime Sub-0.80% Statistical Closure (k = 0 Unresolved ETI across 50.33 Billion Raw Pixels)", fontsize=12.6, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n35_04_250star_sub0p8pct_prevalence.png")


def fig5_raw_forensics(raw_for: dict) -> None:
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.6, 5.5))

    # Panel A: HIP72659 A2 DM-bowtie (W=1 spike at DM=0 = 63.7 sigma vs symmetric wings at +/-13.25)
    bt = raw_for["HIP72659"]["A2"]["dm_bowtie"]
    dms = sorted(bt.keys(), key=lambda s: float(s))
    x_idx = np.arange(len(dms))
    w1_vals = [float(bt[k]["max_w1"]) for k in dms]
    w8_vals = [float(bt[k]["max_w8"]) for k in dms]
    ax1.plot(x_idx, w1_vals, "-o", color="#dc2626", linewidth=2.0, markersize=6, label="Raw W=1 DM-Bowtie Max Z")
    ax1.plot(x_idx, w8_vals, "--s", color="#2563eb", linewidth=1.6, markersize=5, label="Raw W=8 DM-Bowtie Max Z")
    dm0_pos = dms.index("0.0")
    ax1.axvline(dm0_pos, color="#991b1b", linestyle=":", linewidth=1.2)
    ax1.annotate("Strict Peak at DM=0 (63.70 sigma)\nvs -13.25 (11.31 sig) & +13.25 (12.65 sig)\n5.63x DM=0 | sym=0.894 | n_ch>8=259",
                 xy=(dm0_pos, w1_vals[dm0_pos]), xytext=(dm0_pos - 4.8, 49.0), fontsize=7.4, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.20", fc="#fef2f2", ec="#dc2626"),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.1))
    ax1.set_xticks(x_idx)
    ax1.set_xticklabels([f"{float(k):+.0f}" if abs(float(k)) >= 10 or float(k) == 0 else f"{float(k):+.2g}" for k in dms], rotation=38, ha="right", fontsize=7.6)
    ax1.set_ylim(0, 73)
    ax1.set_xlabel("Trial DM Grid Step (pc cm^-3)")
    ax1.set_ylabel("Matched-Filter Z-Score")
    ax1.set_title("A. HIP72659 A2: DM=0 Terrestrial Spark Bowtie")
    ax1.legend(loc="upper right", fontsize=7.6, frameon=True)

    # Panel B: HIP72659 A1..D1 DM=0 raw W=1 across all 6 scans + raw ch>8 counts
    roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    rkeys = ["A1", "B1", "A2", "C1", "A3", "D1"]
    xr = np.arange(len(roles))
    dm0_scans = [float(raw_for["HIP72659"][rk]["dm_bowtie"]["0.0"]["max_w1"]) for rk in rkeys]
    ch_counts = [int(raw_for["HIP72659"][rk]["n_raw_ch_gt8_at_peak_t"]) for rk in rkeys]
    duties = [100.0 * float(raw_for["HIP72659"][rk]["frac_time_gt8_at_peak_ch"]) for rk in rkeys]
    bcols = ["#dc2626" if "(ON)" in r else "#475569" for r in roles]

    bars_b = ax2.bar(xr, dm0_scans, 0.56, color=bcols, edgecolor="black", linewidth=0.55)
    ax2.axhline(12.0, color="#0f766e", linestyle="--", linewidth=1.1, label="Stage 3 OFF Veto Reference (12 sigma)")
    for i, b in enumerate(bars_b):
        v = b.get_height()
        y_lbl = max(v, 13.0) + 2.0 if v < 12.0 else v + 1.6
        ax2.text(b.get_x() + b.get_width() / 2, y_lbl, f"{v:.1f} sig\nch={ch_counts[i]}\n{duties[i]:.0f}%",
                 ha="center", va="bottom", fontsize=7.0, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.82))
    ax2.set_xticks(xr)
    ax2.set_xticklabels(roles, rotation=16)
    ax2.set_ylim(0, 84)
    ax2.set_ylabel("Raw DM=0 W=1 Max Z (sigma)")
    ax2.set_title("B. HIP72659 A1-D1: Broadband Multi-Scan DM=0 RFI")
    ax2.legend(loc="upper right", fontsize=7.6, frameon=True)

    # Panel C: GBT S-band P3 triggers HIP12158 (Globalstar/ISM 2483.7 MHz) & HIP36121 (ISM/Wi-Fi 2448.5 MHz)
    s_info = [
        ("HIP12158 A3\n(2483.7 MHz\nGlobalstar/ISM)", 200.891, float(raw_for["HIP12158"]["A3"]["band_dm0_w1_max_z"]),
         float(raw_for["HIP12158"]["D1"]["band_dm0_w1_max_z"]), "59.98 Hz (116x)\nraw=2.34e8 sig", 320.0),
        ("HIP36121 A1\n(2448.5 MHz\nISM Wi-Fi)", 502.592, float(raw_for["HIP36121"]["A1"]["band_dm0_w1_max_z"]),
         float(raw_for["HIP36121"]["C1"]["band_dm0_w1_max_z"]), "1.83 Hz (17.3x)\nraw=2.41e8 sig", 230.0),
    ]
    xp = np.arange(2)
    wp = 0.23
    ax3.bar(xp - wp, [p[1] for p in s_info], wp, color="#9333ea", edgecolor="black", linewidth=0.55, label="ON P3 Score (1/3 ON)")
    ax3.bar(xp, [p[2] for p in s_info], wp, color="#ea580c", edgecolor="black", linewidth=0.55, label="ON DM=0 Raw Z")
    ax3.bar(xp + wp, [p[3] for p in s_info], wp, color="#475569", edgecolor="black", linewidth=0.55, label="OFF DM=0 Raw Z")
    for i, p in enumerate(s_info):
        ax3.text(i - wp, p[1] + 10, f"{p[1]:.0f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
        ax3.text(i, p[2] + 10, f"{p[2]:.1f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
        ax3.text(i + wp, p[3] + 10, f"{p[3]:.1f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
        x_badge = i if i == 0 else i + 0.14
        ax3.text(x_badge, p[5], p[4], ha="center", va="center", fontsize=7.5, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.22", fc="#fff7ed", ec="#ea580c"))
    ax3.set_xticks(xp)
    ax3.set_xticklabels([p[0] for p in s_info])
    ax3.set_ylim(0, 620)
    ax3.set_ylabel("Raw HDF5 / Sub-band Score (sigma)")
    ax3.set_title("C. GBT S-Band ISM / Globalstar Satellite Detections")
    ax3.legend(loc="upper left", fontsize=7.6, frameon=True)

    fig.suptitle("Spor N35 Stage 3 Zero-Forced-Negatives Raw HDF5 Forensics: All 3 Triggers Deterministically Vetted", fontsize=12.6, fontweight="bold", y=1.02)
    fig.tight_layout()
    _save(fig, "fig_n35_05_stage3_raw_forensics.png")


def fig6_cutouts_and_eiso(cad_rows: list[dict[str, str]], cutouts: np.lib.npyio.NpzFile) -> None:
    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 1.55], hspace=0.44, wspace=0.28)

    show_specs = [
        (0, 0, "HIP117828_a1_256x64", "HIP117828 S1 (Parkes_S ON, rfi=0%)"),
        (0, 1, "HIP117828_b1_256x64", "HIP117828 R1 (Parkes_S OFF)"),
        (1, 0, "HIP12158_a1_256x64", "HIP12158 A1 (GBT_S ON, ISM 2.4GHz)"),
        (1, 1, "HIP72659_a1_256x64", "HIP72659 A1 (GBT_L ON, DM=0 RFI)"),
    ]
    for r_i, c_i, key, ttl in show_specs:
        ax = fig.add_subplot(gs[r_i, c_i])
        arr = cutouts[key].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2.0, 99.0])
        if vmax <= vmin:
            vmax = vmin + 1.0
        ax.imshow(arr.T, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax, extent=[0, 12.0, 0, 375.0])
        ax.set_title(ttl, fontsize=9.2)
        ax.set_xlabel("Time Slice (s)")
        ax.set_ylabel("Sub-Band Offset (MHz)")

    ax_e = fig.add_subplot(gs[:, 2])
    tier_styles = [
        ("TIER3_DR4_NEW_NSS", "GBT DR4 NSS (12)", "#7c3aed", "P"),
        ("TIER4_HIGH_RUWE_NEARBY", "High-RUWE / Nearby (38)", "#16a34a", "^"),
    ]
    for tk, tlbl, tcol, tmk in tier_styles:
        sub = [r for r in cad_rows if r["priority_tier"] == tk]
        ds = [float(r["dist_pc"]) for r in sub]
        es = [float(r["e_iso_pulse_j"]) for r in sub]
        ax_e.scatter(ds, es, s=62, c=tcol, marker=tmk, edgecolor="black", linewidth=0.55, label=tlbl, zorder=4)

    d_grid = np.logspace(np.log10(4.5), np.log10(60.0), 120)
    m_per_pc = 3.085677581491367e16
    bw_hz = 375.0e6
    e_gbt = 4.0 * np.pi * (d_grid * m_per_pc) ** 2 * (0.05803 * 1e-29) * bw_hz
    e_pks = 4.0 * np.pi * (d_grid * m_per_pc) ** 2 * (0.23211 * 1e-29) * bw_hz
    ax_e.plot(d_grid, e_gbt, "--", color="#1f77b4", linewidth=1.4, label="GBT 8.5-sigma Floor (0.058 Jy ms, SEFD=10 Jy)")
    ax_e.plot(d_grid, e_pks, ":", color="#15803d", linewidth=1.4, label="Parkes 8.5-sigma Floor (0.232 Jy ms, SEFD=40 Jy)")
    ax_e.set_xscale("log")
    ax_e.set_yscale("log")
    ax_e.set_xlabel("Gaia DR4 / Catalog Distance (pc)")
    ax_e.set_ylabel("Isotropic Sub-ms Pulse Energy E_iso (J)")
    ax_e.set_title("Sub-ms Fluence & Pulse Energy Reach vs. Distance")
    ax_e.legend(loc="upper left", fontsize=7.6, frameon=True, framealpha=0.95)

    fig.suptitle("Spor N35 Dynamic Spectrum Cutouts & Physical Pulse Energy Limits (50 Gaia DR4 Stars)", fontsize=12.8, fontweight="bold", y=1.01)
    _save(fig, "fig_n35_06_pulse_cutouts_and_eiso.png")


def main() -> int:
    subms = json.loads((RES / "N35_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n35_s3 = json.loads((RES / "N35_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    raw_for = json.loads((RES / "N35_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))

    n23_s3 = json.loads(N23_STAGE3_PATH.read_text(encoding="utf-8"))
    n27_s3 = json.loads(N27_STAGE3_PATH.read_text(encoding="utf-8"))
    n29_s3 = json.loads(N29_STAGE3_PATH.read_text(encoding="utf-8"))
    n32_s3 = json.loads(N32_STAGE3_PATH.read_text(encoding="utf-8"))
    n33_s3 = json.loads(N33_STAGE3_PATH.read_text(encoding="utf-8"))
    n34_s3 = json.loads(N34_STAGE3_PATH.read_text(encoding="utf-8"))

    n23_cat = load_csv(N23_CAT_PATH)
    n27_cat = load_csv(N27_CAT_PATH)
    n29_cat = load_csv(N29_CAT_PATH)
    n32_cat = load_csv(N32_CAT_PATH)
    n33_cat = load_csv(N33_CAT_PATH)
    n35_cat = load_csv(RES / "N35_50STAR_DR4_SUBMS_CATALOG.csv")
    vet_rows = load_csv(RES / "N35_STAGE3_CANDIDATE_VETTING.csv")
    trials = load_csv(RES / "N35_SUBMS_BENCHMARK_TRIALS.csv")
    cutouts = np.load(RES / "n35_cutouts.npz")

    fig1_benchmark(subms, trials)
    fig2_on_off(n35_cat, vet_rows)
    fig3_sky_and_tiers(n23_cat, n27_cat, n29_cat, n32_cat, n33_cat, n35_cat)
    fig4_prevalence(n23_s3, n27_s3, n29_s3, n32_s3, n33_s3, n35_s3, n34_s3)
    fig5_raw_forensics(raw_for)
    fig6_cutouts_and_eiso(n35_cat, cutouts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
