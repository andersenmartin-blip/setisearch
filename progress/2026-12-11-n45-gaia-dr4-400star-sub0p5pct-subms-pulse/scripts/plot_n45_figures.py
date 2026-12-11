#!/usr/bin/env python3
"""Generate 6 publication-grade 300-DPI figures for Spor N45."""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS45 = ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse"
INP45 = ROOT / "inputs_n45_20261211"
RES = WS45 / "results"
FIG = WS45 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

PRIOR_MANIFESTS = [
    ROOT / "inputs_n23_20261130/n23_subms_manifest.json",
    ROOT / "inputs_n27_20261130/n27_parkes_subms_manifest.json",
    ROOT / "inputs_n29_20261201/n29_gbt_subms_manifest.json",
    ROOT / "inputs_n32_20261203/n32_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n33_20261203/n33_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n35_20261203/n35_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n37_20261204/n37_gbt_cxband_46cadence_subms_manifest.json",
]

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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fig01_benchmark(s2: dict, bench_rows: list[dict]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.subplots_adjust(left=0.06, right=0.98, top=0.84, bottom=0.17, wspace=0.26)

    arms = [
        ("P1_PERIODIC_BEACON_FFT", "P1\nPeriodic FFT"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2\nDispersed/Anti"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3\nSub-band Pkt"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4\nCoded PPM"),
    ]
    x = np.arange(len(arms))
    own_vals = [float(s2["benchmark"][k]["recall_own_pct"]) for k, _ in arms]
    cls_vals = [float(s2["benchmark"][k]["classical_18s_recall_pct"]) for k, _ in arms]

    b1 = ax1.bar(x - 0.18, own_vals, width=0.34, color="#1f77b4", edgecolor="#0f3d66", label="4-Channel Sub-ms Recall (Own Gate)")
    b2 = ax1.bar(x + 0.18, cls_vals, width=0.34, color="#d62728", edgecolor="#7f1515", label="Classical 18s Narrowband Baseline")

    ax1.axhline(90.0, color="#2ca02c", ls="--", lw=1.4, label="Locked 90% Recall Gate")
    for rect, val in zip(b1, own_vals):
        ax1.text(rect.get_x() + rect.get_width() / 2, val + 1.4, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#0f3d66")
    for rect, val in zip(b2, cls_vals):
        ax1.text(rect.get_x() + rect.get_width() / 2, val + 1.4, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.2, color="#7f1515")

    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in arms])
    ax1.set_ylim(0, 128)
    ax1.set_ylabel("Detection Rate (%)")
    ax1.set_title("Signal Injection Recall vs. Classical 18s Blindspot (n = 400 / arm)")
    ax1.legend(loc="center right", frameon=True, framealpha=0.92)
    ax1.text(
        0.02, 0.96,
        f"Mean Signal Recall: {s2['benchmark']['mean_signal_recall_pct']:.2f}% (1550/1600)  |  NULL Noise FPR: {s2['benchmark']['NULL_NOISE_FPR']['fpr_pct']:.2f}% (0/400)",
        transform=ax1.transAxes,
        va="top",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#eef6fb", edgecolor="#1f77b4", alpha=0.96),
        fontsize=8.1,
    )

    bands = ["GBT_L", "GBT_S", "PARKES_S"]
    b_labels = ["GBT L-band\n(1.5 GHz)", "GBT S-band\n(2.3 GHz)", "Parkes S-band\n(3.0 GHz)"]
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c"]
    bar_w = 0.22
    xb = np.arange(len(arms))
    for i, (bf, blbl, col) in enumerate(zip(bands, b_labels, colors)):
        recs = []
        for k, _ in arms:
            sub = [r for r in bench_rows if r["suite"] == k and r["band_family"] == bf]
            rec = 100.0 * sum(1 for r in sub if r["detected_own"] == "1") / max(len(sub), 1)
            recs.append(rec)
        rects = ax2.bar(xb + (i - 1) * bar_w, recs, width=bar_w, color=col, alpha=0.9, edgecolor="#222222", lw=0.6, label=blbl)
        for rect, v in zip(rects, recs):
            ax2.text(rect.get_x() + rect.get_width() / 2, v + 1.2, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.2)

    ax2.axhline(90.0, color="#2ca02c", ls="--", lw=1.2)
    ax2.set_xticks(xb)
    ax2.set_xticklabels([lbl for _, lbl in arms])
    ax2.set_ylim(0, 113)
    ax2.set_ylabel("Per-Band Own-Channel Recall (%)")
    ax2.set_title("Stratified Recall Across GBT L/S & Parkes S Noise Templates")
    ax2.legend(loc="lower right", ncol=1, frameon=True, framealpha=0.92)

    fig.suptitle("Spor N45: 2,000-Trial Stratified Sub-Millisecond Benchmark (RAM-Only Real-Sky Templates)", fontsize=12, fontweight="bold", y=0.96)
    fig.savefig(FIG / "fig_n45_01_4ch_2000trial_benchmark.png")
    plt.close(fig)


def fig02_on_off(cad_rows: list[dict[str, str]], vet_rows: list[dict[str, str]]) -> None:
    vet_lookup = {(r["star"], r["channel"]): r for r in vet_rows if r["row_type"] == "STAGE2_TRIGGER"}
    fig, axes = plt.subplots(2, 2, figsize=(12.6, 9.4))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.90, bottom=0.08, wspace=0.22, hspace=0.30)

    specs = [
        ("P1_PERIODIC_BEACON_FFT", "P1: Periodic Beacon FFT (2nd-best ON vs max OFF)", "p1_on_2nd", "p1_off_max", 7.0, 1.40),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2: Dispersed / Anti-dispersed Pulse (max ON vs max OFF)", "p2_on_max", "p2_off_max", 6.8, 1.30),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3: Sub-band Digital Packet (max ON vs max OFF)", "p3_on_max", "p3_off_max", 7.2, 1.30),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4: Non-periodic Coded PPM Train (2nd-best ON vs max OFF)", "p4_on_2nd", "p4_off_max", 6.5, 1.30),
    ]

    for ax, (ch_key, title, on_col, off_col, gate_z, ratio_req) in zip(axes.flat, specs):
        xs_bg, ys_bg = [], []
        xs_rfi, ys_rfi, lbl_rfi = [], [], []
        xs_unr, ys_unr, lbl_unr = [], [], []
        for r in cad_rows:
            x = max(float(r[off_col]), 0.3)
            y = max(float(r[on_col]), 0.3)
            v = vet_lookup.get((r["star"], ch_key))
            if v is not None:
                if int(v["unresolved_eti"]) == 1:
                    xs_unr.append(x)
                    ys_unr.append(y)
                    lbl_unr.append(r["star"])
                else:
                    xs_rfi.append(x)
                    ys_rfi.append(y)
                    lbl_rfi.append(r["star"])
            else:
                xs_bg.append(x)
                ys_bg.append(y)

        ax.scatter(xs_bg, ys_bg, s=26, color="#6c7a89", alpha=0.68, edgecolors="none", label=f"No Stage 2 trigger (n={len(xs_bg)})")
        if xs_rfi:
            ax.scatter(xs_rfi, ys_rfi, s=85, marker="D", color="#ff7f0e", edgecolor="#7c3600", zorder=5, label=f"Vetted Radar/ISM RFI (n={len(xs_rfi)})")
            rfi_offsets = [(8, 8), (8, -14), (8, 0)]
            for idx, (x, y, st) in enumerate(zip(xs_rfi, ys_rfi, lbl_rfi)):
                ox, oy = rfi_offsets[idx % len(rfi_offsets)]
                ax.annotate(st, (x, y), xytext=(ox, oy), textcoords="offset points", fontsize=8.0, fontweight="bold", color="#7c3600",
                            bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.75))
        if xs_unr:
            ax.scatter(xs_unr, ys_unr, s=110, marker="*", color="#d62728", edgecolor="#5a0000", zorder=6, label=f"Honest Unresolved Follow-up (n={len(xs_unr)})")
            offsets = [(-76, 14), (10, -16)]
            for idx, (x, y, st) in enumerate(zip(xs_unr, ys_unr, lbl_unr)):
                ox, oy = offsets[idx % len(offsets)]
                ax.annotate(f"{st} (N46)", (x, y), xytext=(ox, oy), textcoords="offset points", fontsize=8.0, fontweight="bold", color="#a30000",
                            bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.75),
                            arrowprops=dict(arrowstyle="-", color="#a30000", lw=0.7))

        all_vals = xs_bg + ys_bg + xs_rfi + ys_rfi + xs_unr + ys_unr
        lo = max(0.25, min(all_vals) * 0.75)
        hi = max(all_vals) * 1.65
        gx = np.logspace(math.log10(lo), math.log10(hi), 120)
        ax.plot(gx, gx, color="#888888", ls=":", lw=1.0, label="1:1 (ON = OFF)")
        ax.plot(gx, ratio_req * gx, color="#1f77b4", ls="--", lw=1.1, label=f"ON/OFF = {ratio_req:.2f}x")
        ax.axhline(gate_z, color="#2ca02c", ls="-.", lw=1.0, label=f"Min Gate ({gate_z:.1f}σ)")

        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel("OFF Scan Max Score")
        ax.set_ylabel("ON Scan Score")
        ax.set_title(title)
        ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.5)

    fig.suptitle("Spor N45: 4-Channel ON vs. OFF Diagnostic Space Across 124 Gaia DR4 Stars", fontsize=12.5, fontweight="bold", y=0.965)
    fig.savefig(FIG / "fig_n45_02_on_off_diagnostic_4ch.png")
    plt.close(fig)


def fig03_sky_and_bands(n45_man: dict) -> None:
    import re
    prior_by_star: dict[str, dict] = {}
    for mp in PRIOR_MANIFESTS:
        d = json.loads(mp.read_text(encoding="utf-8"))
        for c in d.get("cadences", d.get("targets", [])):
            sn = re.sub(r"[^A-Z0-9.+]", "", str(c["star"]).upper())
            tel = str(c.get("telescope", "Parkes" if "parkes" in mp.name else "GBT"))
            bf = str(c.get("band_family", f"{tel.upper()}_S"))
            if sn not in prior_by_star:
                prior_by_star[sn] = {
                    "star": c["star"],
                    "ra": float(c["ra_deg"]),
                    "dec": float(c["dec_deg"]),
                    "tel": "Parkes" if "PARKES" in tel.upper() or "PARKES" in bf.upper() else "GBT",
                    "bf": bf,
                }
    prior_stars = list(prior_by_star.values())
    n45_stars = [{
        "star": c["star"],
        "ra": float(c["ra_deg"]),
        "dec": float(c["dec_deg"]),
        "tel": c["telescope"],
        "bf": c["band_family"],
    } for c in n45_man["cadences"]]

    fig = plt.figure(figsize=(13.5, 5.4))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.45, 0.9], left=0.05, right=0.97, top=0.84, bottom=0.14, wspace=0.18)
    ax1 = fig.add_subplot(gs[0, 0], projection="mollweide")
    ax2 = fig.add_subplot(gs[0, 1])

    def to_moll_rad(ra_deg: float, dec_deg: float) -> tuple[float, float]:
        lon = math.radians(((ra_deg + 180.0) % 360.0) - 180.0)
        lat = math.radians(dec_deg)
        return -lon, lat

    p_gbt = [to_moll_rad(s["ra"], s["dec"]) for s in prior_stars if s["tel"] == "GBT"]
    p_pks = [to_moll_rad(s["ra"], s["dec"]) for s in prior_stars if s["tel"] == "Parkes"]
    n_gbt_l = [to_moll_rad(s["ra"], s["dec"]) for s in n45_stars if s["bf"] == "GBT_L"]
    n_gbt_s = [to_moll_rad(s["ra"], s["dec"]) for s in n45_stars if s["bf"] == "GBT_S"]
    n_pks = [to_moll_rad(s["ra"], s["dec"]) for s in n45_stars if s["bf"] == "PARKES_S"]

    ax1.scatter([p[0] for p in p_gbt], [p[1] for p in p_gbt], s=14, c="#8fbcd4", alpha=0.75, label=f"Prior N23–N37 GBT ({len(p_gbt)})")
    ax1.scatter([p[0] for p in p_pks], [p[1] for p in p_pks], s=18, marker="^", c="#a7d79d", alpha=0.80, label=f"Prior N23–N35 Parkes ({len(p_pks)})")
    ax1.scatter([p[0] for p in n_gbt_l], [p[1] for p in n_gbt_l], s=30, c="#1f77b4", edgecolor="#0a2e4d", lw=0.4, label=f"N45 GBT L-band ({len(n_gbt_l)})")
    ax1.scatter([p[0] for p in n_gbt_s], [p[1] for p in n_gbt_s], s=30, c="#ff7f0e", edgecolor="#592800", lw=0.4, label=f"N45 GBT S-band ({len(n_gbt_s)})")
    ax1.scatter([p[0] for p in n_pks], [p[1] for p in n_pks], s=42, marker="^", c="#2ca02c", edgecolor="#0d420d", lw=0.5, label=f"N45 Parkes S-band ({len(n_pks)})")

    ax1.grid(True, alpha=0.35)
    ax1.set_xticklabels(["150°", "120°", "90°", "60°", "30°", "0°", "330°", "300°", "270°", "240°", "210°"], fontsize=7.5)
    ax1.set_title("All-Sky ICRS Distribution: 400 Sub-ms Stars (276 Prior + 124 N45)")
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=True, fontsize=7.8)

    cats = ["GBT North\n(100m, SEFD=10 Jy)", "Parkes South\n(64m, SEFD=40 Jy)", "All-Sky Combined\n(2,520 Scans)"]
    prior_cnt = [len(p_gbt), len(p_pks), len(prior_stars)]
    n45_cnt = [len(n_gbt_l) + len(n_gbt_s), len(n_pks), len(n45_stars)]
    xc = np.arange(len(cats))
    b1 = ax2.bar(xc, prior_cnt, width=0.52, color="#9ecae1", edgecolor="#2b5c8f", label="Prior Sub-ms (N23–N37: 276)")
    b2 = ax2.bar(xc, n45_cnt, width=0.52, bottom=prior_cnt, color="#2171b5", edgecolor="#08306b", label="Spor N45 Addition (124)")
    for i, (pv, nv) in enumerate(zip(prior_cnt, n45_cnt)):
        ax2.text(i, pv / 2, str(pv), ha="center", va="center", fontsize=8.5, fontweight="bold", color="#08306b")
        ax2.text(i, pv + nv / 2, f"+{nv}", ha="center", va="center", fontsize=8.5, fontweight="bold", color="white")
        ax2.text(i, pv + nv + 8, f"{pv + nv}", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#111111")

    ax2.set_xticks(xc)
    ax2.set_xticklabels(cats)
    ax2.set_ylim(0, 455)
    ax2.set_ylabel("Unique Beam-Independent Stars (>= 300\")")
    ax2.set_title("Hemisphere & Telescope Parity (300 GBT + 100 Parkes)")
    ax2.legend(loc="upper left", frameon=True)

    fig.suptitle("Spor N45: 400-Star All-Sky Sub-Millisecond Census Geometry (84.56 Billion Raw Pixels)", fontsize=12, fontweight="bold", y=0.95)
    fig.savefig(FIG / "fig_n45_03_400star_allsky_subms_sky_and_bands.png")
    plt.close(fig)


def fig04_prevalence(s3: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.5), gridspec_kw={"width_ratios": [1.15, 1.05]})
    fig.subplots_adjust(left=0.06, right=0.98, top=0.84, bottom=0.18, wspace=0.48)

    stages = ["N23\n(50)", "N27\n(75)", "N29\n(100)", "N32\n(150)", "N33\n(200)", "N35\n(250)", "N37\n(276)", "N45 Blind\n(400, k=2)"]
    n_stars = [50, 75, 100, 150, 200, 250, 276, 400]
    f95_all = [3.85116, 2.58860, 1.95318, 1.30197, 0.97969, 0.78420, 0.71039, s3["cohorts"]["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"]]

    pks_n = [50, 75, 100, 150, 200, 250, 276, 400]
    pks_f95 = [45.22004, 6.74623, 6.74623, 4.76939, 3.84328, 2.58124, 2.58123, s3["cohorts"]["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"]]

    ax1.plot(n_stars[:-1], f95_all[:-1], "o-", color="#1f77b4", lw=2.0, ms=6, label="Prior Combined All-Sky EFF f95 (k=0)")
    ax1.plot([276, 400], [0.71039, f95_all[-1]], "o--", color="#d62728", lw=2.0, ms=7, label="N45 Honest Blind-Locked All-Sky (400 stars, k=2)")
    ax1.scatter([400], [0.49186], s=95, marker="*", color="#2ca02c", zorder=6, label="Conditional k=0 Post-N46 Target (0.492% < 0.50%)")
    ax1.plot([276, 400], [0.71039, 0.49186], ":", color="#2ca02c", lw=1.6)
    ax1.plot(pks_n[1:], pks_f95[1:], "s--", color="#ff7f0e", lw=1.7, ms=5.5, label="South Parkes Combined EFF f95 (100 stars, k=0)")

    ax1.axhline(0.50, color="#2ca02c", ls="-.", lw=1.2, alpha=0.8, label="0.50% Target Threshold")
    ax1.axhline(2.00, color="#ff7f0e", ls=":", lw=1.2, alpha=0.8, label="2.00% Parkes South Target")

    ax1.annotate(f"N45 k=2:\n{f95_all[-1]:.3f}%", (400, f95_all[-1]), xytext=(-72, 10), textcoords="offset points", fontsize=8.2, fontweight="bold", color="#a30000", arrowprops=dict(arrowstyle="->", color="#a30000", lw=0.8))
    ax1.annotate("Post-N46 (k=0):\n0.492%", (400, 0.49186), xytext=(-92, -16), textcoords="offset points", fontsize=8.0, fontweight="bold", color="#186a18", arrowprops=dict(arrowstyle="->", color="#186a18", lw=0.8))
    ax1.annotate(f"100 Parkes (k=0):\n{pks_f95[-1]:.3f}%", (400, pks_f95[-1]), xytext=(-102, 16), textcoords="offset points", fontsize=8.2, fontweight="bold", color="#b35900", arrowprops=dict(arrowstyle="->", color="#b35900", lw=0.8))

    ax1.set_yscale("log")
    ax1.set_xlim(35, 435)
    ax1.set_ylim(0.35, 12.0)
    ax1.set_xticks(n_stars)
    ax1.set_xticklabels(stages, rotation=20, ha="right", fontsize=7.8)
    ax1.set_ylabel("95% Jeffreys Upper Limit Prevalence f95 (%)")
    ax1.set_title("All-Sky Sub-ms Census Progression (N23 → N45)")
    ax1.legend(loc="upper right", fontsize=7.4, frameon=True, framealpha=0.92)

    co = s3["cohorts"]
    bar_specs = [
        ("Combined All-Sky 400 (k=2)", co["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"], "#d62728"),
        ("Combined GBT North 300 (k=2)", co["COMBINED_NORTH_GBT_300STAR_EFF"]["jeffreys_f95_pct"], "#e6550d"),
        ("Combined Parkes South 100 (k=0)", co["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"], "#2ca02c"),
        ("Combined Exoplanet 161 (k=0)", co["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#1f77b4"),
        ("N45 Ch. P2 Dispersed 124 (k=0)", co["P2_DISPERSED_ANTIDISPERSED_PULSE"]["jeffreys_f95_pct"], "#6baed6"),
        ("N45 Ch. P3 Digital Pkt 124 (k=0)", co["P3_SUBBAND_DIGITAL_PACKET"]["jeffreys_f95_pct"], "#6baed6"),
        ("N45 Ch. P4 Coded PPM 124 (k=0)", co["P4_NONPERIODIC_CODED_PPM_TRAIN"]["jeffreys_f95_pct"], "#6baed6"),
    ]
    yb = np.arange(len(bar_specs))
    vals = [b[1] for b in bar_specs]
    cols = [b[2] for b in bar_specs]
    ax2.barh(yb, vals, color=cols, edgecolor="#222222", lw=0.6, height=0.62)
    for idx, v in enumerate(vals):
        ax2.text(v + 0.04, idx, f"{v:.3f}%", va="center", ha="left", fontsize=8.3, fontweight="bold")
    ax2.axvline(0.50, color="#2ca02c", ls="--", lw=1.1, label="0.50% Reference")
    ax2.axvline(2.00, color="#ff7f0e", ls=":", lw=1.1, label="2.00% Parkes Goal")
    ax2.set_yticks(yb)
    ax2.set_yticklabels([b[0] for b in bar_specs], fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 2.55)
    ax2.set_xlabel("Jeffreys 95% Prevalence Upper Limit f95 (%)")
    ax2.set_title("Spor N45 Cohort Bounds (Blind-Locked Zero Forced Negatives)")
    ax2.legend(loc="center right", bbox_to_anchor=(0.99, 0.56), frameon=True, fontsize=7.8, framealpha=0.95)

    fig.suptitle("Spor N45: 100-Star Parkes (<2.0%) Achieved & Transparent 400-Star f95 = 1.415% (k=2 Pending N46)", fontsize=11.8, fontweight="bold", y=0.95)
    fig.savefig(FIG / "fig_n45_04_400star_sub0p5pct_prevalence_bounds.png")
    plt.close(fig)


def fig05_forensics(raw_forensics: dict, scan_rows: list[dict[str, str]], vet_rows: list[dict[str, str]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.4), gridspec_kw={"width_ratios": [1.05, 1.15]})
    fig.subplots_adjust(left=0.06, right=0.97, top=0.84, bottom=0.16, wspace=0.25)

    # Panel A: Vetted P3 triggers frequency vs known RFI allocations + raw Z vs duty cycle
    rfi_trigs = [r for r in vet_rows if r["row_type"] == "STAGE2_TRIGGER" and int(r["unresolved_eti"]) == 0]
    bands = [(2400.0, 2483.5, "ISM/WiFi/BT\n(2400–2483.5 MHz)", "#fdae6b"), (2700.0, 2900.0, "Aero/Met Radar\n(2700–2900 MHz)", "#fc9272")]
    for flo, fhi, blbl, bcol in bands:
        ax1.axvspan(flo, fhi, color=bcol, alpha=0.28, label=blbl)
    for idx, r in enumerate(rfi_trigs):
        st = r["star"]
        pk_role = "S3" if "in S3" in r["evidence"] else "A1"
        info = raw_forensics[st][pk_role]
        f_mhz = float(info["peak_64band_freq_mhz"])
        on_sc = float(r["on_score"])
        ax1.scatter([f_mhz], [on_sc], s=115, marker="D", color="#d95f02", edgecolor="#4d1e00", zorder=5)
        if idx == 1:
            xytext, va = (-8, -16), "top"
        else:
            xytext, va = (-8, 12), "bottom"
        ax1.annotate(f"{st}\n({f_mhz:.1f} MHz, {on_sc:.1f}σ)", (f_mhz, on_sc), xytext=xytext, textcoords="offset points",
                     fontsize=8.0, fontweight="bold", color="#4d1e00", ha="center", va=va,
                     arrowprops=dict(arrowstyle="-", color="#4d1e00", lw=0.7))

    ax1.set_xlim(2320, 2980)
    ax1.set_yscale("log")
    ax1.set_ylim(5, 350)
    ax1.set_xlabel("Peak Sub-band Frequency (MHz)")
    ax1.set_ylabel("Stage 2 P3 Detection Score (σ)")
    ax1.set_title("3 Vetted P3 Triggers Inside Known Terrestrial/Radar Allocations")
    ax1.legend(loc="upper center", fontsize=8.0, frameon=True)

    # Panel B: Cross-star P1 repetition diagnostic for HIP60559 (11.176 Hz) & HIP59406 (7.247 Hz)
    stars_11, z_11, off_11 = [], [], []
    stars_7, z_7, off_7 = [], [], []
    for r in scan_rows:
        z = float(r["p1_best_z"])
        f0 = float(r["p1_best_f0_hz"])
        if z >= 7.0:
            if any(abs(f0 - k * 11.176) <= 0.4 for k in (1, 2, 4)):
                z_11.append(z)
                off_11.append(r["on_off"] == "OFF")
                stars_11.append(r["star"])
            if any(abs(f0 - k * 7.247) <= 0.4 for k in (1, 2, 4)):
                z_7.append(z)
                off_7.append(r["on_off"] == "OFF")
                stars_7.append(r["star"])

    cats = ["11.176 Hz Family\n(HIP60559, 90ms Iridium)", "7.247 Hz Family\n(HIP59406)"]
    n_on_scans = [sum(1 for o in off_11 if not o), sum(1 for o in off_7 if not o)]
    n_off_scans = [sum(1 for o in off_11 if o), sum(1 for o in off_7 if o)]
    n_uniq_stars = [len(set(stars_11)), len(set(stars_7))]
    x = np.arange(2)
    b_on = ax2.bar(x - 0.16, n_on_scans, width=0.30, color="#3182bd", edgecolor="#08306b", label="ON-target scans (Z ≥ 7)")
    b_off = ax2.bar(x + 0.16, n_off_scans, width=0.30, color="#e6550d", edgecolor="#7f2704", label="OFF-target scans (Z ≥ 7)")

    for i in range(2):
        ax2.text(x[i] - 0.16, n_on_scans[i] + 0.8, f"{n_on_scans[i]} ON", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#08306b")
        ax2.text(x[i] + 0.16, n_off_scans[i] + 0.8, f"{n_off_scans[i]} OFF", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#7f2704")
        ax2.text(
            x[i], max(n_on_scans[i], n_off_scans[i]) + 6.5,
            f"{n_uniq_stars[i]} independent stars\n(Held UNRESOLVED for N46)",
            ha="center", va="bottom", fontsize=7.8,
            bbox=dict(boxstyle="round,pad=0.25", facecolor="#fff4e6", edgecolor="#d94801"),
        )

    ax2.set_xticks(x)
    ax2.set_xticklabels(cats)
    ax2.set_xlim(-0.55, 1.55)
    ax2.set_ylim(0, max(n_on_scans + n_off_scans) + 20)
    ax2.set_ylabel("N45 Scans Matching f0 or 2x/4x Harmonic (Z ≥ 7)")
    ax2.set_title("Cross-Star & OFF-Scan Signatures of the 2 Honest P1 Follow-up Candidates")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N45 Stage 3 Forensics: Known-Band RFI Vetoes & Honest P1 Candidates Queued for Spor N46", fontsize=11.8, fontweight="bold", y=0.95)
    fig.savefig(FIG / "fig_n45_05_stage3_forensics_and_rfi_profiles.png")
    plt.close(fig)


def fig06_cutouts_and_eiso(cad_rows: list[dict[str, str]], cutouts: dict[str, np.ndarray]) -> None:
    fig = plt.figure(figsize=(13.6, 8.6))
    gs = fig.add_gridspec(2, 3, left=0.06, right=0.97, top=0.90, bottom=0.08, wspace=0.25, hspace=0.34)

    panel_specs = [
        (0, 0, "SYN_P2_DISP", "Synthetic P2 Dispersed Benchmark Injection\n(Recovered 95.75% vs Classical 0.0%)"),
        (0, 1, "HIP60559_a1_256x64", "HIP60559 A1 Dynamic Spectrum (GBT_L)\nHonest P1 Candidate (f0=11.176 Hz, N46)"),
        (0, 2, "HIP59406_a1_256x64", "HIP59406 A1 Dynamic Spectrum (GBT_L)\nHonest P1 Candidate (f0=7.247 Hz, N46)"),
        (1, 0, "SYN_P4_PPM", "Synthetic P4 Coded PPM Benchmark Injection\n(Recovered 96.75% vs Classical 0.0%)"),
        (1, 1, "HIP23512_a1_256x64", "HIP23512 A1 Dynamic Spectrum (GBT_S)\nVetted WiFi/ISM RFI (2413.4 MHz, 150σ)"),
    ]

    for r, c, key, title in panel_specs:
        ax = fig.add_subplot(gs[r, c])
        arr = cutouts[key].astype(np.float32)
        vmin, vmax = np.percentile(arr, [5, 98.5])
        if vmax <= vmin:
            vmax = vmin + 1.0
        ax.imshow(arr.T, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax, extent=[0, 11.45, 0, 64])
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Sub-band Index")
        ax.set_title(title, fontsize=9.2)

    ax_lim = fig.add_subplot(gs[1, 2])
    styles = {
        "GBT_L": ("#1f77b4", "o", "GBT L-band (10 Jy)"),
        "GBT_S": ("#ff7f0e", "s", "GBT S-band (10 Jy)"),
        "PARKES_S": ("#2ca02c", "^", "Parkes S-band (40 Jy)"),
    }
    for bf, (col, mk, lbl) in styles.items():
        sub = [r for r in cad_rows if r["band_family"] == bf and float(r["dist_pc"]) < 500 and float(r["e_iso_pulse_j"]) > 0]
        ds = [float(r["dist_pc"]) for r in sub]
        es = [float(r["e_iso_pulse_j"]) for r in sub]
        ax_lim.scatter(ds, es, s=28, c=col, marker=mk, alpha=0.85, edgecolor="#111111", lw=0.4, label=f"{lbl} (n={len(sub)})")
    ax_lim.set_yscale("log")
    ax_lim.set_xlabel("Gaia Distance (pc)")
    ax_lim.set_ylabel("8.5σ Sub-ms Pulse E_iso Limit (J)")
    ax_lim.set_title("Per-Star Sub-ms Isotropic Pulse Energy Limits", fontsize=9.2)
    ax_lim.legend(loc="lower right", frameon=True, fontsize=7.6)

    fig.suptitle("Spor N45: Dynamic Spectrum Cutouts & Calibrated 8.5σ E_iso Sensitivity Limits (124 Stars)", fontsize=12.2, fontweight="bold", y=0.965)
    fig.savefig(FIG / "fig_n45_06_pulse_cutouts_and_eiso_limits.png")
    plt.close(fig)


def main() -> int:
    s2 = json.loads((RES / "N45_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N45_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n45_man = json.loads((INP45 / "n45_dr4_124star_subms_manifest.json").read_text(encoding="utf-8"))
    raw_forensics = json.loads((RES / "N45_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))
    bench_rows = read_csv(RES / "N45_SUBMS_BENCHMARK_TRIALS.csv")
    cad_rows = read_csv(RES / "N45_CADENCE_SUMMARY.csv")
    scan_rows = read_csv(RES / "N45_SCAN_DIAGNOSTICS.csv")
    vet_rows = read_csv(RES / "N45_STAGE3_CANDIDATE_VETTING.csv")
    cutouts = dict(np.load(RES / "n45_pulse_cutouts.npz"))

    fig01_benchmark(s2, bench_rows)
    fig02_on_off(cad_rows, vet_rows)
    fig03_sky_and_bands(n45_man)
    fig04_prevalence(s3)
    fig05_forensics(raw_forensics, scan_rows, vet_rows)
    fig06_cutouts_and_eiso(cad_rows, cutouts)

    for p in sorted(FIG.glob("fig_n45_*.png")):
        print(f"Wrote {p.name} ({p.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
