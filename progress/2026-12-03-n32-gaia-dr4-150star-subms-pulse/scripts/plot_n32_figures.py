#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N32 (150-Star Sub-1.35% Gaia DR4 Sub-ms SETI)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse"
RES = WS / "results"
FIG = WS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

N23_CAT_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
N23_STAGE3_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_STAGE3_SUMMARY.json"
N27_CAT_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv"
N27_STAGE3_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_STAGE3_SUMMARY.json"
N29_CAT_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv"
N29_STAGE3_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.8,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.4,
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
    n32_vals = [float(bench[c[0]]["recall_own_pct"]) for c in chans] + [float(bench["NULL_NOISE_FPR"]["fpr_pct"])]
    cl_vals = [float(bench[c[0]]["classical_18s_recall_pct"]) for c in chans] + [float(bench["NULL_NOISE_FPR"]["classical_fpr_pct"])]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 6.0), gridspec_kw={"width_ratios": [1.28, 1.0]})

    x = np.arange(len(labels))
    w = 0.36
    cols = [c[2] for c in chans] + ["#4a5568"]
    bars1 = ax1.bar(x - w / 2, n32_vals, w, color=cols, edgecolor="black", linewidth=0.65, label="Spor N32 Sub-ms Pipeline (dt = 349.5 us)")
    bars2 = ax1.bar(x + w / 2, cl_vals, w, color="#cbd5e1", edgecolor="#475569", hatch="//", linewidth=0.65, label="Classical 18.25s Time-Collapsed Baseline")

    for i, b in enumerate(bars1):
        v = b.get_height()
        txt = f"{v:.1f}%" if i < 4 else f"N32:\n{v:.2f}%"
        ax1.text(b.get_x() + b.get_width() / 2, v + 2.0, txt, ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#0f172a")
    for i, b in enumerate(bars2):
        txt = "0.0%" if i < 4 else "Cl:\n0.0%"
        ax1.text(b.get_x() + b.get_width() / 2, 2.0, txt, ha="center", va="bottom", fontsize=7.6, color="#475569")

    ax1.axhline(95.0, color="#0d9488", linestyle="--", linewidth=1.1, alpha=0.8, label="95% Target Recall Floor")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 128)
    ax1.set_ylabel("Recall / False-Positive Rate (%)")
    ax1.set_title("A. Stratified 2,000-Trial Benchmark vs. Classical 18s (All Bands Combined)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.96)

    # Panel B: Per-band recall breakdown from trial CSV
    bands = [("GBT_L", "GBT L-band (HIP43726 OFF)", "#1f77b4"),
             ("GBT_S", "GBT S-band (HIP6917 OFF)", "#d97706"),
             ("PARKES_S", "Parkes S-band (HIP11964 OFF)", "#15803d")]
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
    ax2.set_ylim(85, 105.5)
    ax2.set_ylabel("Own-Channel Injection Recall (%)")
    ax2.set_title(f"B. Per-Telescope Band Sensitivity (Mean Recall = {bench['mean_signal_recall_pct']:.2f}%)")
    ax2.legend(loc="lower right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N32 Gaia DR4 Sub-Millisecond Calibration & Null Benchmark (2,000 Stratified Trials)", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n32_01_dr4_subms_4ch_benchmark.png")


def fig2_on_off(cad_rows: list[dict[str, str]], vet_rows: list[dict[str, str]]) -> None:
    vet_map = {(v["star"], v["channel"]): v["verdict"] for v in vet_rows if v["row_type"] == "STAGE2_TRIGGER"}

    panels = [
        ("P1_PERIODIC_BEACON_FFT", "p1_on_2nd", "p1_off_max", 8.5, "P1 Periodic FFT (2nd ON vs OFF max)"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_on_max", "p2_off_max", 8.5, "P2 Dispersed/Anti-Dispersed Pulse (ON vs OFF max)"),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_on_max", "p3_off_max", 8.5, "P3 Sub-Band Digital Packet (ON vs OFF max)"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_on_2nd", "p4_off_max", 7.0, "P4 Coded PPM Train (2nd ON vs OFF max)"),
    ]

    verdict_styles = {
        "KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ": ("S-band ISM/Wi-Fi (3)", "#dc2626", "D"),
        "KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ": ("S-band ASR Radar (1)", "#ea580c", "s"),
        "KNOWN_LBAND_IRIDIUM_GLOBALSTAR_MSS_1610_1626MHZ": ("L-band Iridium MSS (1)", "#9333ea", "^"),
        "CROSS_STAR_AND_OFF_SATELLITE_TDMA_CLOCK": ("Iridium 11.09Hz TDMA (1)", "#2563eb", "P"),
        "ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK": ("Parkes DM=0 Spark (1)", "#059669", "X"),
        "RFI_BLACKOUT_FLAT_BOWTIE_KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ": ("Wi-Fi Blackout Flat Bowtie (1)", "#b91c1c", "*"),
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
            ("HIP5938", "P3_SUBBAND_DIGITAL_PACKET"): (12, 4),
            ("HIP92200", "P3_SUBBAND_DIGITAL_PACKET"): (12, 8),
            ("HIP28267", "P3_SUBBAND_DIGITAL_PACKET"): (12, -2),
            ("HIP69357", "P3_SUBBAND_DIGITAL_PACKET"): (12, -16),
            ("HIP99701", "P3_SUBBAND_DIGITAL_PACKET"): (10, -4),
            ("HIP114189", "P1_PERIODIC_BEACON_FFT"): (-12, -18),
            ("HIP105090", "P2_DISPERSED_ANTIDISPERSED_PULSE"): (10, 6),
            ("HIP90656", "P2_DISPERSED_ANTIDISPERSED_PULSE"): (10, 8),
        }
        for r in trigs:
            vd = vet_map[(r["star"], ch)]
            vlbl, vcol, vmk = verdict_styles[vd]
            x0, y0 = max(0.0, float(r[off_col])), max(0.0, float(r[on_col]))
            l_use = vlbl if vlbl not in seen_labels else None
            if l_use:
                seen_labels.add(vlbl)
            sz = 160 if vmk == "*" else 92
            ax.scatter([x0], [y0], s=sz, c=vcol, marker=vmk, edgecolor="black", linewidth=0.8, label=l_use, zorder=6)
            dx, dy = offsets.get((r["star"], ch), (8, 4))
            ax.annotate(r["star"], (x0, y0), xytext=(dx, dy), textcoords="offset points", fontsize=8.0, fontweight="bold",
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
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=4, frameon=True, framealpha=0.96)
    fig.suptitle("Spor N32 ON vs. OFF Diagnostic Space Across All 50 Gaia DR4 Stars & 8 Stage 2 Triggers (Zero Unresolved)", fontsize=12.8, fontweight="bold", y=0.995)
    fig.tight_layout()
    _save(fig, "fig_n32_02_on_off_diagnostic_4ch.png")


def fig3_sky_and_tiers(n23: list[dict[str, str]], n27: list[dict[str, str]], n29: list[dict[str, str]], n32: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    fig = plt.figure(figsize=(14.6, 10.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1.0], hspace=0.52, wspace=0.22)
    ax_sky = fig.add_subplot(gs[0, :], projection="aitoff")
    ax_sky.grid(True, alpha=0.35)

    prior_100 = n23 + n27 + n29
    x_p, y_p = to_aitoff(np.array([float(r["ra_deg"]) for r in prior_100]), np.array([float(r["dec_deg"]) for r in prior_100]))
    ax_sky.scatter(x_p, y_p, s=34, c="#94a3b8", marker="o", alpha=0.65, edgecolor="#334155", linewidth=0.45,
                   label="Prior N23+N27+N29 Baseline (100 stars: 72 GBT, 28 Parkes)", zorder=3)

    n32_groups = [
        ([r for r in n32 if r["priority_tier"] == "TIER1_DR4_EXOPLANET"], "N32 TIER1: DR4 Exoplanet Hosts (14 stars)", "#dc2626", "D", 72),
        ([r for r in n32 if r["priority_tier"] == "TIER2_DR4_ETZ_5KYR"], "N32 TIER2: Earth Transit Zone +-5 kyr (9 stars)", "#facc15", "*", 175),
        ([r for r in n32 if r["priority_tier"] == "TIER3_DR4_NEW_NSS"], "N32 TIER3: DR4 New NSS Astrometric (19 stars)", "#7c3aed", "P", 76),
        ([r for r in n32 if r["priority_tier"] == "TIER4_DR4_NEARBY"], "N32 TIER4: South Parkes M-Dwarf Core (8 stars)", "#16a34a", "^", 78),
    ]
    for sub, lbl, col, mk, sz in n32_groups:
        x, y = to_aitoff(np.array([float(r["ra_deg"]) for r in sub]), np.array([float(r["dec_deg"]) for r in sub]))
        ax_sky.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.6, label=lbl, zorder=6 if mk == "*" else 5)

    callouts = {
        "HIP105090": (-58, -15),
        "HIP114189": (10, 10),
        "HIP90656": (10, -11),
        "GJ876": (10, -14),
        "HIP28267": (-10, -16),
        "HIP99701": (10, 6),
    }
    for r in n32:
        if r["star"] in callouts:
            x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
            dx, dy = callouts[r["star"]]
            ax_sky.annotate(r["star"], (x[0], y[0]), xytext=(dx, dy), textcoords="offset points", fontsize=8.0, fontweight="bold",
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#334155", alpha=0.90),
                            arrowprops=dict(arrowstyle="-", color="#475569", lw=0.7), zorder=8)

    ax_sky.set_title("A. 150-Star All-Sky Sub-Millisecond Census Footprint (50 Untouched Gaia DR4 Stars + 100 Prior Stars)", pad=14)
    ax_sky.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2, frameon=True, framealpha=0.96)

    ax_b = fig.add_subplot(gs[1, 0])
    campaigns = ["N23\n(50)", "N27\n(25)", "N29\n(25)", "N32 DR4\n(50)", "Combined\n(150)"]
    gbt_l = [sum(1 for r in n23 if r["telescope"] == "GBT"), 0, sum(1 for r in n29 if r["band"] == "L-band"),
             sum(1 for r in n32 if r["band_family"] == "GBT_L"), 0]
    gbt_s = [0, 0, sum(1 for r in n29 if r["band"] == "S-band"), sum(1 for r in n32 if r["band_family"] == "GBT_S"), 0]
    pks_s = [sum(1 for r in n23 if r["telescope"] == "Parkes"), len(n27), 0, sum(1 for r in n32 if r["band_family"] == "PARKES_S"), 0]
    gbt_l[4], gbt_s[4], pks_s[4] = sum(gbt_l[:4]), sum(gbt_s[:4]), sum(pks_s[:4])

    xc = np.arange(len(campaigns))
    ax_b.bar(xc, gbt_l, 0.55, color="#1f77b4", edgecolor="black", linewidth=0.5, label=f"GBT L-band ({gbt_l[4]})")
    ax_b.bar(xc, gbt_s, 0.55, bottom=gbt_l, color="#f59e0b", edgecolor="black", linewidth=0.5, label=f"GBT S-band ({gbt_s[4]})")
    ax_b.bar(xc, pks_s, 0.55, bottom=np.array(gbt_l) + np.array(gbt_s), color="#16a34a", edgecolor="black", linewidth=0.5, label=f"Parkes S-band ({pks_s[4]})")
    totals = np.array(gbt_l) + np.array(gbt_s) + np.array(pks_s)
    for i, t in enumerate(totals):
        ax_b.text(i, t + 2.5, str(t), ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    ax_b.set_xticks(xc)
    ax_b.set_xticklabels(campaigns)
    ax_b.set_ylim(0, 175)
    ax_b.set_ylabel("Distinct Stars")
    ax_b.set_title("B. Multi-Telescope Band Architecture (GBT 110 + Parkes 40)")
    ax_b.legend(loc="upper left", frameon=True, framealpha=0.95)

    ax_d = fig.add_subplot(gs[1, 1])
    flag_labels = ["New vs. DR3\nNSS Flags", "DR4 Exoplanet\nHosts", "New Exo vs.\nNASA EA", "ETZ +-5 kyr\nTargets", "Parkes South\n< 7.6 pc"]
    flag_vals = [
        sum(1 for r in n32 if str(r["new_vs_dr3_nss"]).lower() == "true"),
        sum(1 for r in n32 if str(r["gaia_exoplanet_cand"]).lower() == "true"),
        sum(1 for r in n32 if str(r["new_exo_vs_nasa"]).lower() == "true"),
        sum(1 for r in n32 if str(r["etz_any_5kyr"]).lower() == "true"),
        sum(1 for r in n32 if r["band_family"] == "PARKES_S"),
    ]
    xf = np.arange(len(flag_labels))
    fcols = ["#7c3aed", "#dc2626", "#ea580c", "#eab308", "#16a34a"]
    bars = ax_d.bar(xf, flag_vals, 0.55, color=fcols, edgecolor="black", linewidth=0.55)
    for b in bars:
        v = int(b.get_height())
        ax_d.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v}/50", ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    ax_d.set_xticks(xf)
    ax_d.set_xticklabels(flag_labels)
    ax_d.set_ylim(0, 34)
    ax_d.set_ylabel("N32 Star Count")
    ax_d.set_title("C. Gaia DR4 Novelty & Scientific Enrichment in Spor N32")

    fig.suptitle("Spor N32 Target Demographics: Untouched Gaia DR4 Multi-Band All-Sky Selection", fontsize=12.8, fontweight="bold", y=0.96)
    _save(fig, "fig_n32_03_dr4_tier_and_band_coverage.png")


def fig4_prevalence(n23_s3: dict, n27_s3: dict, n29_s3: dict, n32_s3: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 6.2), gridspec_kw={"width_ratios": [1.0, 1.38]})

    steps = [
        ("N23\n(50 stars)", float(n23_s3["cohorts"]["N23_ALL_50"]["jeffreys_f95_pct"]), 50.0, float(n23_s3["cohorts"]["N23_ALL_50"]["n_eff"])),
        ("N23+N27\n(75 stars)", float(n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]["jeffreys_f95_pct"]), 75.0, float(n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]["n_eff"])),
        ("N23+N27+N29\n(100 stars)", float(n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["jeffreys_f95_pct"]), 100.0, float(n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["n_eff"])),
        ("N32 Total\n(150 stars)", float(n32_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]["jeffreys_f95_pct"]), 150.0, float(n32_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]["n_eff"])),
    ]
    xs = np.arange(len(steps))
    vals = [s[1] for s in steps]
    bars = ax1.bar(xs, vals, 0.54, color=["#64748b", "#2ca02c", "#1f77b4", "#dc2626"], edgecolor="black", linewidth=0.65)
    ax1.axhline(2.0, color="#1d4ed8", linestyle=":", linewidth=1.2, label="2.0% Milestone (N29)")
    ax1.axhline(1.35, color="#b91c1c", linestyle="--", linewidth=1.35, label="Sub-1.35% Spor N32 Target")
    for b, st in zip(bars, steps):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08,
                 f"{st[1]:.3f}%\n(N_eff={st[3]:.1f})", ha="center", va="bottom", fontsize=8.4, fontweight="bold")
    ax1.set_xticks(xs)
    ax1.set_xticklabels([s[0] for s in steps])
    ax1.set_ylim(0, 4.75)
    ax1.set_ylabel("Jeffreys 95% Prevalence Upper Bound (%)")
    ax1.set_title("A. Sub-Millisecond Census Progression: N23 -> N32 (150 Stars)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.95)

    coh = n32_s3["cohorts"]
    rows_show = [
        ("Combined All-Sky Raw (150)", "COMBINED_ALLSKY_SUBMS_150STAR_RAW", "#0f766e"),
        ("Combined All-Sky Eff (150)", "COMBINED_ALLSKY_SUBMS_150STAR_EFF", "#dc2626"),
        ("Combined North GBT Eff (110)", "COMBINED_NORTH_GBT_110STAR_EFF", "#1f77b4"),
        ("All-Sky Exoplanet Hosts (107)", "COMBINED_ALLSKY_SUBMS_EXO_EFF", "#9333ea"),
        ("N32 Gaia DR4 Total Eff (50)", "N32_ALL_50_EFF", "#ea580c"),
        ("Combined South Parkes (40)", "COMBINED_SOUTH_PARKES_40STAR_EFF", "#16a34a"),
        ("N32 DR4 New NSS Stars (28)", "N32_DR4_NEW_NSS", "#7c3aed"),
        ("N32 DR4 Exoplanets (14)", "N32_DR4_EXOPLANETS", "#db2777"),
        ("N32 ETZ +-5 kyr Stars (9)", "N32_DR4_ETZ_5KYR", "#ca8a04"),
    ][::-1]
    y = np.arange(len(rows_show))
    jf_vals = [float(coh[k]["jeffreys_f95_pct"]) for _, k, _ in rows_show]
    uf_vals = [float(coh[k]["uniform_f95_pct"]) for _, k, _ in rows_show]
    cols = [c for _, _, c in rows_show]

    ax2.barh(y + 0.16, jf_vals, 0.30, color=cols, edgecolor="black", linewidth=0.5, label="Jeffreys 95% Bound")
    ax2.barh(y - 0.16, uf_vals, 0.30, color=cols, alpha=0.35, edgecolor="black", linewidth=0.5, hatch="//", label="Uniform 95% Bound")
    ax2.axvline(1.35, color="#b91c1c", linestyle="--", linewidth=1.1, label="1.35% / 2.00% Thresholds")
    ax2.axvline(2.00, color="#1d4ed8", linestyle=":", linewidth=1.1)

    for yi, jv, uv in zip(y, jf_vals, uf_vals):
        ax2.text(max(jv, uv) + 0.4, yi, f"{jv:.3f}% (Unif {uv:.2f}%)", va="center", ha="left", fontsize=8.0, fontweight="bold")

    ax2.set_yticks(y)
    ax2.set_yticklabels([lbl for lbl, _, _ in rows_show])
    ax2.set_xlim(0, 36.5)
    ax2.set_xlabel("95% Credible Upper Limit f_95 (k = 0 Unresolved ETI) (%)")
    ax2.set_title("B. Cohort Upper Limits Across Telemetry, Hemisphere & Gaia DR4 Tiers")
    ax2.legend(loc="upper right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N32 Statistical Prevalence Constraints (k = 0 Unresolved ETI across 30.20 Billion Raw Pixels)", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n32_04_150star_sub1p35pct_prevalence.png")


def fig5_raw_forensics(raw_for: dict, scan_rows: list[dict[str, str]]) -> None:
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.6, 5.4))

    bt105 = raw_for["HIP105090"]["S3"]["dm_bowtie"]
    dms = sorted(bt105.keys(), key=lambda s: float(s))
    dm_vals = [float(k) for k in dms]
    w1_vals = [float(bt105[k]["max_w1"]) for k in dms]
    w8_vals = [float(bt105[k]["max_w8"]) for k in dms]
    ax1.plot(dm_vals, w1_vals, "-o", color="#dc2626", linewidth=2.0, markersize=6, label="W=1 bin (349.5 us)")
    ax1.plot(dm_vals, w8_vals, "-s", color="#2563eb", linewidth=1.6, markersize=5, label="W=8 bins (2.80 ms)")
    ax1.axvline(46.45, color="#059669", linestyle="--", linewidth=1.2, label="Stage 2 Trigger DM (+46.45)")
    ax1.annotate("DM=0 Peak = 2,249.4 sigma\n(6.38x > DM=+46.45;\n64/64 ch impulse at t=7.186s)",
                 xy=(0.0, 2249.4), xytext=(14, 1740), fontsize=7.6, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.20", fc="#fef2f2", ec="#dc2626"),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.1))
    ax1.set_xlim(-102, 112)
    ax1.set_ylim(0, 2550)
    ax1.set_xlabel("Trial Dispersion Measure DM (pc cm^-3)")
    ax1.set_ylabel("Max Matched-Filter Z-Score")
    ax1.set_title("A. HIP105090 (Parkes S3): DM=0 Spark Bowtie")
    ax1.legend(loc="upper left", fontsize=7.8, frameon=True)

    roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    rkeys = ["A1", "B1", "A2", "C1", "A3", "D1"]
    fft_rats = [float(raw_for["HIP114189"][rk]["peak_64band_fft_ratio_med"]) for rk in rkeys]
    p1_z = [float([s for s in scan_rows if s["star"] == "HIP114189" and s["role"] == rk][0]["p1_best_z"]) for rk in rkeys]
    bcols = ["#1d4ed8" if "ON" in r else "#dc2626" for r in roles]
    xr = np.arange(len(roles))
    bars_r = ax2.bar(xr, fft_rats, 0.55, color=bcols, edgecolor="black", linewidth=0.55)
    for b, pz, rk in zip(bars_r, p1_z, rkeys):
        pkf = float(raw_for["HIP114189"][rk]["peak_64band_freq_mhz"])
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 4.5,
                 f"{b.get_height():.0f}x\np1={pz:.1f}\n{pkf:.0f}MHz", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax2.set_xticks(xr)
    ax2.set_xticklabels(roles, rotation=15)
    ax2.set_ylim(0, 232)
    ax2.set_ylabel("Raw pk64 FFT Peak / Median Ratio at 11.089 Hz")
    ax2.set_title("B. HIP114189 (GBT_L): 11.09 Hz Iridium TDMA Clock\n(Present in 3/3 OFF Scans & 10 Other Stars)")

    bt906 = raw_for["HIP90656"]["A3"]["dm_bowtie"]
    dms906 = sorted(bt906.keys(), key=lambda s: float(s))
    x_idx = np.arange(len(dms906))
    w1_906 = [float(bt906[k]["max_w1"]) for k in dms906]
    w8_906 = [float(bt906[k]["max_w8"]) for k in dms906]
    ax3.plot(x_idx, w1_906, "-o", color="#b91c1c", linewidth=1.8, markersize=5, label="A3 W=1 (89.75% masked, 6/64 bands)")
    ax3.plot(x_idx, w8_906, "-s", color="#d97706", linewidth=1.6, markersize=5, label="A3 W=8 (flat across -524..+524)")
    ax3.set_xticks(x_idx)
    ax3.set_xticklabels([f"{float(k):.0f}" for k in dms906], rotation=40, ha="right", fontsize=7.8)
    ax3.set_ylim(0, 66)
    ax3.set_xlabel("Trial DM Grid Step (pc cm^-3)")
    ax3.set_ylabel("Sub-Band Residual Z-Score")
    ax3.set_title("C. HIP90656 (GBT_S A3): 2.43 GHz Wi-Fi Blackout")
    ax3.text(0.5, 0.22, "Raw pk ON(A3) = 2.48e8 sigma @ 2431.1 MHz\nOFF C1/D1: 0/64 valid bands -> off_max = 0.0\nFlat bowtie: DM=+523.9 (44.7) < DM=0 (46.3)",
             transform=ax3.transAxes, ha="center", va="center", fontsize=7.9,
             bbox=dict(boxstyle="round,pad=0.26", fc="#fffbeb", ec="#d97706"))
    ax3.legend(loc="upper right", fontsize=7.8, frameon=True)

    fig.suptitle("Stage 3 Zero-Forced-Negatives Raw HDF5 Forensics: Resolution of All 3 Deep-Inspection Triggers", fontsize=12.8, fontweight="bold", y=1.02)
    fig.tight_layout()
    _save(fig, "fig_n32_05_stage3_raw_forensics.png")


def fig6_cutouts_and_eiso(cad_rows: list[dict[str, str]], cutouts: np.lib.npyio.NpzFile) -> None:
    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 1.55], hspace=0.42, wspace=0.28)

    show_specs = [
        (0, 0, "HIP24284_a1_256x64", "HIP24284 A1 (GBT_L ON, Exo)"),
        (0, 1, "HIP24284_b1_256x64", "HIP24284 B1 (GBT_L OFF)"),
        (1, 0, "HIP105090_a1_256x64", "HIP105090 S1 (Parkes_S ON, rfi=0%)"),
        (1, 1, "HIP114189_a1_256x64", "HIP114189 A1 (GBT_L ON, Iridium)"),
    ]
    for r_i, c_i, key, ttl in show_specs:
        ax = fig.add_subplot(gs[r_i, c_i])
        arr = cutouts[key].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2.0, 99.0])
        if vmax <= vmin:
            vmax = vmin + 1.0
        ax.imshow(arr.T, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax, extent=[0, 12.0, 0, 375.0])
        ax.set_title(ttl, fontsize=9.4)
        ax.set_xlabel("Time Slice (s)")
        ax.set_ylabel("Sub-Band Offset (MHz)")

    ax_e = fig.add_subplot(gs[:, 2])
    tier_styles = [
        ("TIER1_DR4_EXOPLANET", "DR4 Exoplanet Hosts (14)", "#dc2626", "D"),
        ("TIER2_DR4_ETZ_5KYR", "DR4 ETZ +-5 kyr (9)", "#eab308", "*"),
        ("TIER3_DR4_NEW_NSS", "DR4 New NSS (19)", "#7c3aed", "P"),
        ("TIER4_DR4_NEARBY", "Parkes South Core (8)", "#16a34a", "^"),
    ]
    for tk, tlbl, tcol, tmk in tier_styles:
        sub = [r for r in cad_rows if r["priority_tier"] == tk]
        ds = [float(r["dist_pc"]) for r in sub]
        es = [float(r["e_iso_pulse_j"]) for r in sub]
        sz = 140 if tmk == "*" else 56
        ax_e.scatter(ds, es, s=sz, c=tcol, marker=tmk, edgecolor="black", linewidth=0.55, label=tlbl, zorder=5 if tmk == "*" else 4)

    d_grid = np.logspace(np.log10(2.5), np.log10(60.0), 100)
    # 1 Jy*ms = 1e-29 J m^-2 Hz^-1; E_iso = 4 * pi * d^2 * F_Jy_ms * 1e-29 * BW_Hz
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

    fig.suptitle("Spor N32 Dynamic Spectrum Cutouts & Physical Pulse Energy Limits (50 Gaia DR4 Stars)", fontsize=12.8, fontweight="bold", y=1.01)
    _save(fig, "fig_n32_06_pulse_cutouts_and_eiso.png")


def main() -> int:
    subms = json.loads((RES / "N32_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n32_s3 = json.loads((RES / "N32_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    raw_for = json.loads((RES / "N32_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))

    n23_s3 = json.loads(N23_STAGE3_PATH.read_text(encoding="utf-8"))
    n27_s3 = json.loads(N27_STAGE3_PATH.read_text(encoding="utf-8"))
    n29_s3 = json.loads(N29_STAGE3_PATH.read_text(encoding="utf-8"))

    n23_cat = load_csv(N23_CAT_PATH)
    n27_cat = load_csv(N27_CAT_PATH)
    n29_cat = load_csv(N29_CAT_PATH)
    n32_cat = load_csv(RES / "N32_50STAR_DR4_SUBMS_CATALOG.csv")
    scan_rows = load_csv(RES / "N32_SCAN_DIAGNOSTICS.csv")
    vet_rows = load_csv(RES / "N32_STAGE3_CANDIDATE_VETTING.csv")
    trials = load_csv(RES / "N32_SUBMS_BENCHMARK_TRIALS.csv")
    cutouts = np.load(RES / "n32_cutouts.npz")

    fig1_benchmark(subms, trials)
    fig2_on_off(n32_cat, vet_rows)
    fig3_sky_and_tiers(n23_cat, n27_cat, n29_cat, n32_cat)
    fig4_prevalence(n23_s3, n27_s3, n29_s3, n32_s3)
    fig5_raw_forensics(raw_for, scan_rows)
    fig6_cutouts_and_eiso(n32_cat, cutouts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
