#!/usr/bin/env python3
"""
Generate 6 publication-grade 300-DPI figures for Spor N66A:
1,300 Sub-ms Stars (265.75B Pixels), 422 Southern Sky (dec < 0 deg, < 0.50% EFF),
Final Parkes _time.h5 LHS288_S (109 Parkes), and 1,000+ Dual-Regime Radio-SETI.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if PYDEPS.exists():
    sys.path.insert(0, str(PYDEPS))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
import numpy as np  # noqa: E402

WS66A = ROOT / "analysis_workspace/work_n66a_20261226_1300subms_422south_1000dual_sub0p50pct_radio"
RES = WS66A / "results"
FIG = WS66A / "figures"

WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results"
N63_SUBMS_CSV = WS63 / "N63_SUBMS_1100_CATALOG.csv"
N63_LINEAGE_CSV = WS63 / "N63_CAMPAIGN_LINEAGE_40.csv"
N65_PER_STAR_CSV = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio/results/N65_PER_STAR_SUMMARY.csv"
N65_STAGE3_JSON = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio/results/N65_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

BAND_COLORS = {
    "GBT_L": "#9467bd",
    "GBT_S": "#2ca02c",
    "GBT_C": "#1f77b4",
    "GBT_X": "#d62728",
    "PARKES_S": "#ff7f0e",
}


def ra_to_aitoff(ra_deg: float) -> float:
    return -math.radians(((ra_deg + 180.0) % 360.0) - 180.0)


def beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
        c, d = 1.0, 1.0 - qab * x0 / qap
        d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            dl = d * c
            h *= dl
            if abs(dl - 1.0) < 1e-13:
                break
        return h

    if x < (a + 1.0) / (a + b + 2.0):
        return bt * cf(x, a, b) / a
    return 1.0 - bt * cf(1.0 - x, b, a) / b


def jeffreys_f95(k: int, n_eff: float) -> float:
    lo, hi = 0.0, 1.0
    a, b = k + 0.5, max(n_eff - k + 0.5, 0.5)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if beta_cdf(mid, a, b) < 0.95:
            lo = mid
        else:
            hi = mid
    return 100.0 * 0.5 * (lo + hi)


def make_fig01(prior_1200: list[dict], cad66a: list[dict]) -> None:
    fig = plt.figure(figsize=(13.8, 5.6), dpi=300)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.22)

    ax = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax.set_facecolor("#f7f9fc")
    p_north = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in prior_1200 if float(r["dec_deg"]) >= 0.0]
    p_south = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in prior_1200 if float(r["dec_deg"]) < 0.0]
    ax.scatter([p[0] for p in p_north], [p[1] for p in p_north], s=7, c="#b5c0ce", alpha=0.50, label=f"Prior North dec≥0° ({len(p_north)})", zorder=2)
    ax.scatter([p[0] for p in p_south], [p[1] for p in p_south], s=9, c="#8fa9d1", alpha=0.65, label=f"Prior South dec<0° ({len(p_south)})", zorder=2)

    n66_gbt = [r for r in cad66a if r["telescope"] == "GBT"]
    n66_dual = [r for r in n66_gbt if str(r["is_dual_regime_fine_subms"]).lower() == "true"]
    n66_new = [r for r in n66_gbt if str(r["is_dual_regime_fine_subms"]).lower() != "true"]
    if n66_new:
        ax.scatter([ra_to_aitoff(float(r["ra_deg"])) for r in n66_new], [math.radians(float(r["dec_deg"])) for r in n66_new],
                   s=26, c="#1f77b4", edgecolors="white", linewidths=0.35, label=f"N66A South GBT ({len(n66_new)})", zorder=4)
    if n66_dual:
        ax.scatter([ra_to_aitoff(float(r["ra_deg"])) for r in n66_dual], [math.radians(float(r["dec_deg"])) for r in n66_dual],
                   s=38, c="#8e44ad", marker="D", edgecolors="white", linewidths=0.4, label=f"N66A Dual GBT ({len(n66_dual)})", zorder=5)
    pks = [r for r in cad66a if r["telescope"] == "Parkes"]
    if pks:
        ax.scatter([ra_to_aitoff(float(r["ra_deg"])) for r in pks], [math.radians(float(r["dec_deg"])) for r in pks],
                   s=155, marker="*", c="#f1c40f", edgecolors="black", linewidths=0.7, label=f"LHS288_S Parkes 4.83 pc ({len(pks)})", zorder=7)
    ax.axhline(0.0, color="#c0392b", linestyle="--", linewidth=0.9, alpha=0.7)
    ax.set_title("All-Sky Sub-ms Map: 1,300 Stars (422 South dec<0°, +100 N66A)", pad=14)
    ax.grid(True, alpha=0.35, linestyle="--")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.25), ncol=3, frameon=True, facecolor="white", framealpha=0.92, fontsize=7.4)

    ax2 = fig.add_subplot(gs[0, 1])
    bands = ["GBT_L", "GBT_S", "GBT_C", "GBT_X", "PARKES_S"]
    p_cnt = Counter(r["band_family"] for r in prior_1200)
    n_cnt = Counter(r["band_family"] for r in cad66a)
    x = np.arange(len(bands))
    pv = np.array([p_cnt[b] for b in bands])
    nv = np.array([n_cnt[b] for b in bands])
    ax2.bar(x, pv, color="#b8c4d4", edgecolor="#5c6a7a", linewidth=0.6, label="Prior 1,200 (N23–N65)")
    for i, b in enumerate(bands):
        if nv[i] > 0:
            ax2.bar(i, nv[i], bottom=pv[i], color=BAND_COLORS[b], edgecolor="black", linewidth=0.6)
    handles, labels = ax2.get_legend_handles_labels()
    handles.append(Patch(facecolor="#5c6a7a", edgecolor="black", linewidth=0.6))
    labels.append("N66A (+100 South, band-colored)")
    for i, (p, n) in enumerate(zip(pv, nv)):
        tot = p + n
        lbl = f"{tot}" if n == 0 else f"{tot}\n(+{n})"
        ax2.text(i, tot + 5, lbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(["GBT L", "GBT S", "GBT C", "GBT X*", "Parkes S"], fontsize=8.4)
    ax2.set_ylabel("Number of Unique Stars (N = 1,300)")
    ax2.set_ylim(0, max(pv + nv) * 1.27)
    ax2.set_title("Sub-ms Band Breakdown (*+20 N37 X cad.)")
    ax2.legend(handles, labels, loc="upper right", frameon=True, facecolor="white", fontsize=7.4)

    fig.subplots_adjust(left=0.05, right=0.97, top=0.88, bottom=0.22)
    fig.savefig(FIG / "fig01_n66a_1300subms_south_sky_and_bands.png", dpi=300)
    plt.close(fig)


def make_fig02(an_sum: dict, cad66a: list[dict]) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.7), dpi=300)
    cal = an_sum["calibration"]
    labels = ["P1\nFFT", "P2\nDisp.", "P3\nPacket", "P4\nPPM", "Null\nFPR"]
    keys = [
        "P1_PERIODIC_BEACON_FFT",
        "P2_DISPERSED_ANTIDISPERSED_PULSE",
        "P3_SUBBAND_DIGITAL_PACKET",
        "P4_NONPERIODIC_CODED_PPM_TRAIN",
        "NULL_NOISE_FPR",
    ]
    vals = [float(cal[k]["recall_own_pct"] if k != "NULL_NOISE_FPR" else cal[k]["fpr_pct"]) for k in keys]
    cls_vals = [float(cal[k].get("classical_18s_recall_pct", 0.0)) for k in keys]

    ax = axes[0]
    x = np.arange(len(labels))
    w = 0.38
    ax.bar(x - w / 2, vals, w, color="#16a085", label="64-Subband (P1–P4)")
    ax.bar(x + w / 2, cls_vals, w, color="#aaaaaa", edgecolor="#555555", label="Classical 18s")
    for i, val in enumerate(vals):
        lbl = f"{val:.2f}%"
        ax.text(i - w / 2, val + 2.0, lbl, ha="center", va="bottom", fontsize=6.9, fontweight="bold")
    ax.text(4 - w / 2, vals[4] + 10.5, "(5/400\nGBT L P1)", ha="center", va="bottom", fontsize=6.0, color="#555555")
    ax.set_ylim(0, 130)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Detection / FPR Rate (%)")
    ax.set_title(f"2,000-Trial Benchmark (Mean={an_sum['mean_signal_recall_pct']:.2f}%)")
    ax.legend(loc="upper center", ncol=2, fontsize=7.3, frameon=True, facecolor="white")

    ax2 = axes[1]
    bands_present = [b for b in ("PARKES_S", "GBT_L", "GBT_S", "GBT_C", "GBT_X") if any(r["band_family"] == b for r in cad66a)]
    rfi_data = [[float(r["mean_rfi_pct"]) for r in cad66a if r["band_family"] == b] for b in bands_present]
    bp = ax2.boxplot(rfi_data, tick_labels=[f"{b.replace('_', ' ')}\n({len(rfi_data[i])})" for i, b in enumerate(bands_present)],
                     patch_artist=True, showfliers=True, flierprops=dict(marker="o", markersize=3.5, alpha=0.6))
    for patch, b in zip(bp["boxes"], bands_present):
        patch.set_facecolor(BAND_COLORS[b])
        patch.set_alpha(0.65)
    for median in bp["medians"]:
        median.set_color("black")
        median.set_linewidth(1.5)
    ax2.axhline(80.0, color="#c0392b", linestyle="--", linewidth=1.1, label="80% clean RFI cut")
    ax2.set_ylabel("Mean Masked RFI (%)")
    ax2.set_ylim(-3, 110)
    ax2.set_title("Per-Band Sub-ms RFI Occupancy")
    ax2.legend(loc="upper right", fontsize=7.4, frameon=True, facecolor="white")

    ax3 = axes[2]
    for b in bands_present:
        vals_e = sorted(float(r["e_iso_pulse_tj"]) for r in cad66a if r["band_family"] == b)
        if len(vals_e) == 1:
            ax3.axvline(vals_e[0], color=BAND_COLORS[b], linestyle="--", linewidth=1.8, label=f"{b} ({vals_e[0]:.0f} TJ)")
        else:
            y = np.linspace(0, 1, len(vals_e))
            ax3.step(vals_e, y, where="post", color=BAND_COLORS[b], linewidth=2.0, label=f"{b} (med {np.median(vals_e):.0f} TJ)")
    ax3.set_xscale("log")
    ax3.set_xlabel("8.5σ Isotropic Pulse Energy E_iso (TJ)")
    ax3.set_ylabel("Cumulative Fraction")
    ax3.set_title("N66A Sensitivity Distribution (E_iso)")
    ax3.legend(loc="upper left", fontsize=6.9, frameon=True, facecolor="white", framealpha=0.92)

    fig.subplots_adjust(left=0.055, right=0.98, top=0.86, bottom=0.16, wspace=0.26)
    fig.savefig(FIG / "fig02_n66a_2000trial_benchmark_and_rfi.png", dpi=300)
    plt.close(fig)


def make_fig03(cad66a: list[dict]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.6), dpi=300)
    specs = [
        ("P1 Periodic Beacon FFT (ON 2nd vs OFF)", "p1_on_2nd", "p1_off_max", 7.0, 6.2),
        ("P2 Dispersed/Antidispersed Pulse (ON vs OFF)", "p2_on_max", "p2_off_max", 8.4, 6.5),
        ("P3 Subband Digital Packet (ON vs OFF)", "p3_on_max", "p3_off_max", 8.8, 6.6),
        ("P4 Coded PPM Train (ON 2nd vs OFF)", "p4_on_2nd", "p4_off_max", 6.5, 5.2),
    ]
    bands_present = [b for b in ("PARKES_S", "GBT_L", "GBT_S", "GBT_C", "GBT_X") if any(r["band_family"] == b for r in cad66a)]
    for ax, (title, xk, yk, x_thr, y_thr) in zip(axes.flat, specs):
        for bf in bands_present:
            pts = [(float(r[xk]), float(r[yk])) for r in cad66a if r["band_family"] == bf]
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=30, alpha=0.80, c=BAND_COLORS[bf],
                       edgecolors="white", linewidths=0.35, label=bf.replace("_", " "))
        ax.axvline(x_thr, color="#c0392b", linestyle="--", linewidth=1.2, label=f"ON gate ({x_thr:.1f})")
        ax.axhline(y_thr, color="#2c3e50", linestyle=":", linewidth=1.2, label=f"OFF veto ({y_thr:.1f})")
        all_x = [float(r[xk]) for r in cad66a]
        all_y = [float(r[yk]) for r in cad66a]
        ax.set_xlim(max(0.0, min(all_x) - 0.5), max(x_thr * 1.4, min(max(all_x) * 1.15, float(np.percentile(all_x, 97)) * 1.55)))
        ax.set_ylim(max(0.0, min(all_y) - 0.5), max(y_thr * 2.0, min(max(all_y) * 1.30, float(np.percentile(all_y, 97)) * 1.65)))
        ax.set_title(title, fontsize=10.2)
        ax.set_xlabel("ON Score (σ)")
        ax.set_ylabel("OFF Max Score (σ)")
        ax.legend(loc="upper right", fontsize=7.0, frameon=True, facecolor="white", ncol=2)

    fig.suptitle("Spor N66A: Sub-ms ON vs OFF Diagnostics Across 100 Southern Stars (600 Scans)", fontsize=12.5, fontweight="bold", y=0.975)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.91, bottom=0.08, hspace=0.32, wspace=0.24)
    fig.savefig(FIG / "fig03_n66a_on_off_channel_diagnostics.png", dpi=300)
    plt.close(fig)


def make_fig04(tails: list[dict], vet_rows: list[dict], npz_path: Path) -> None:
    fig = plt.figure(figsize=(13.8, 5.5), dpi=300)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.22, 1.0], wspace=0.34)

    ax = fig.add_subplot(gs[0, 0])
    y = np.arange(len(tails))[::-1]
    snrs = [float(r["on_score"]) for r in tails]
    gates = [float(r["gate_ref"]) for r in tails]
    cols = [BAND_COLORS.get(r["band_family"], "#555555") for r in tails]
    ax.barh(y, snrs, color=cols, alpha=0.84, edgecolor="black", linewidth=0.5, label="ON peak / 2nd score")
    for yi, g in zip(y, gates):
        ax.plot([g, g], [yi - 0.36, yi + 0.36], color="#c0392b", linewidth=1.8, zorder=5)
    for yi, s in zip(y, snrs):
        ax.text(s * 1.12, yi, f"{s:,.0f}σ", va="center", ha="left", fontsize=6.7, color="#222222")
    ax.plot([], [], color="#c0392b", linewidth=1.8, label="Channel gate (8.8σ)")
    ax.set_xscale("log")
    ax.set_yticks(y)
    ax.set_yticklabels([f"#{r['rank']} {r['star']} ({r['channel'][:2]})" for r in tails], fontsize=7.6)
    ax.set_xlabel("ON Score (σ, log scale)")
    n_trig = len(vet_rows)
    n_unres = sum(1 for v in vet_rows if int(v["unresolved_eti"]) > 0)
    ax.set_title(f"Top-16 Sub-ms Tails\n(Stage-2 Triggers: {n_trig}, Unresolved: {n_unres})", fontsize=10.2)
    ax.set_xlim(5.0, max(max(snrs, default=1.0) * 3.8, 1000.0))
    ax.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.92, fontsize=7.5)

    ax2 = fig.add_subplot(gs[0, 1])
    npz = np.load(npz_path)
    syn_key = "SYN_P2_DISP" if "SYN_P2_DISP" in npz.files else (npz.files[0] if npz.files else "")
    if syn_key:
        arr = npz[syn_key].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2, 99.5])
        im = ax2.imshow(arr.T, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=max(vmax, vmin + 0.5),
                        extent=[0, 11.45, 0, 375.0])
        ax2.set_xlabel("Time (s)")
        ax2.set_ylabel("Relative Frequency Offset (MHz)")
        lbl_t = "Synthetic P2 Dispersed Calibration Signal" if syn_key == "SYN_P2_DISP" else syn_key
        ax2.set_title(f"Calibration Dynamic Spectrum\n{lbl_t}", fontsize=9.8)
        cbar = fig.colorbar(im, ax=ax2, fraction=0.046, pad=0.04)
        cbar.set_label("Normalized Subband Power (σ)")

    fig.subplots_adjust(left=0.16, right=0.92, top=0.84, bottom=0.13)
    fig.savefig(FIG / "fig04_n66a_top16_and_forensic_vetting.png", dpi=300)
    plt.close(fig)


def make_fig05(lineage_rows: list[dict], n65_s3: dict, s3: dict) -> None:
    sub_hist = [r for r in lineage_rows if r["regime"] == "SUBMS"]
    camps = [r["campaign"] for r in sub_hist] + ["N65", "N66A"]
    cum_neff = []
    rne = 0.0
    for r in sub_hist:
        rne += int(r["n_unique_stars"]) * (float(r["bench_recall_pct"]) / 100.0)
        cum_neff.append(rne)
    cum_neff.append(float(n65_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1200_EFF"]["n_eff"]))
    cum_neff.append(float(s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1300_EFF"]["n_eff"]))
    k_end = int(s3["unresolved_eti_stars_n66a"])
    f95 = [jeffreys_f95(0, ne) for ne in cum_neff[:-1]] + [jeffreys_f95(k_end, cum_neff[-1])]

    fig, axes = plt.subplots(1, 2, figsize=(13.4, 4.8), dpi=300)
    ax = axes[0]
    x = np.arange(len(camps))
    ax.plot(x, f95, marker="o", markersize=5.6, color="#16a085", linewidth=2.2, label="Cumulative Sub-ms f₉₅ (EFF)")
    ax.axhline(0.20, color="#1f77b4", linestyle="--", linewidth=1.1, label="0.20% milestone (N58: 1,000)")
    ax.axhline(0.155, color="#c0392b", linestyle=":", linewidth=1.1, label="0.155% target (N66A: 1,300)")
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(camps, rotation=45, ha="right", fontsize=7.8)
    ax.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%)")
    ax.set_title("Sub-ms Survey Trajectory (N23 → N66A, 265.75B Pixels)")
    f95_exact = float(s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1300_EFF"]["jeffreys_f95_pct"])
    ax.annotate(f"N66A: 1,300 (k={k_end})\n{f95_exact:.5f}%", xy=(x[-1], f95[-1]),
                xytext=(x[-1] - 4.3, f95[-1] * 2.2),
                arrowprops=dict(arrowstyle="->", color="#16a085", lw=1.2),
                fontsize=7.9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#16a085", alpha=0.92))
    ax.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.7)

    ax2 = axes[1]
    c = s3["cohorts"]
    labels = ["Sub-ms\n1,300", "GBT\n(1,191)", "Clean ≤80%\nRFI", "South dec<0°\n(422)", "GBT C+X\nSub-ms", "Parkes S\n(109)"]
    vals = [
        float(c["COMBINED_ALLSKY_SUBMS_1300_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_GBT_SUBMS_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_SOUTH_SKY_DEC_LT0_422_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_CXBAND_SUBMS_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"]),
    ]
    colors = ["#16a085", "#1abc9c", "#3498db", "#8e44ad", "#d62728", "#e67e22"]
    xx = np.arange(len(labels))
    ax2.bar(xx, vals, color=colors, edgecolor="black", linewidth=0.6, width=0.62)
    for i, v in enumerate(vals):
        y_txt = max(v + 0.035, 0.228) if v < 0.205 else (0.53 if 0.43 < v < 0.50 else v + 0.035)
        ax2.text(i, y_txt, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.9))
    ax2.axhline(1.00, color="#c0392b", linestyle="--", linewidth=1.1, label="1.00%")
    ax2.axhline(0.50, color="#8e44ad", linestyle="-.", linewidth=1.1, label="0.50% (South 422)")
    ax2.axhline(0.20, color="#1f77b4", linestyle=":", linewidth=1.1, label="0.20%")
    ax2.set_xticks(xx)
    ax2.set_xticklabels(labels, fontsize=7.6)
    ax2.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%, EFF)")
    ax2.set_ylim(0, max(vals) * 1.24)
    ax2.set_title("Post-N66A Sub-ms & Southern Cohort Limits")
    ax2.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.6)

    fig.subplots_adjust(left=0.07, right=0.98, top=0.88, bottom=0.18, wspace=0.22)
    fig.savefig(FIG / "fig05_n66a_1300star_subms_and_422south_trajectory.png", dpi=300)
    plt.close(fig)


def make_fig06(s3: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.0), dpi=300)
    c = s3["cohorts"]
    union_n = int(s3["combined_union_unique_stars_total"])
    dual_n_now = int(s3["combined_dual_regime_stars_total"])
    fine_only_now = int(s3["combined_fine_only_stars_total"])
    subms_only_now = int(s3["combined_subms_only_stars_total"])

    ax = axes[0]
    labels = [f"Union\nUnique\n({union_n:,})", "Sub-ms\nAll-Sky\n(1,300)", "Fine\nAll-Sky\n(1,200)", f"Dual\nRegime\n({dual_n_now:,})", "Fine\nExo\n(449)", "South\ndec<0°\n(422)", "Parkes\nFine\n(211)"]
    vals = [
        float(c["UNION_ALLSKY_UNIQUE_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_ALLSKY_SUBMS_1300_EFF"]["jeffreys_f95_pct"]),
        float(c["N64_REFERENCE_FINE_1200_EFF"]["jeffreys_f95_pct"]),
        float(c["DUAL_REGIME_1000PLUS_EFF"]["jeffreys_f95_pct"]),
        float(c["N64_REFERENCE_FINE_EXO_449_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_SOUTH_SKY_DEC_LT0_422_EFF"]["jeffreys_f95_pct"]),
        float(c["N61_REFERENCE_SOUTH_PARKES_FINE_211_EFF"]["jeffreys_f95_pct"]),
    ]
    colors = ["#2c3e50", "#16a085", "#1f77b4", "#8e44ad", "#3498db", "#9b59b6", "#e67e22"]
    xx = np.arange(len(labels))
    ax.bar(xx, vals, color=colors, edgecolor="black", linewidth=0.6, width=0.66)
    for i, v in enumerate(vals):
        y_txt = max(v + 0.025, 0.225) if v < 0.205 else (0.525 if 0.42 < v < 0.50 else v + 0.025)
        ax.text(i, y_txt, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.9))
    ax.axhline(1.00, color="#c0392b", linestyle="--", linewidth=1.1, label="1.00%")
    ax.axhline(0.50, color="#7f8c8d", linestyle=":", linewidth=1.1, label="0.50%")
    ax.axhline(0.20, color="#8e44ad", linestyle="-.", linewidth=1.0, label="0.20%")
    ax.set_xticks(xx)
    ax.set_xticklabels(labels, fontsize=7.6)
    ax.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%, EFF)")
    ax.set_ylim(0, max(vals) * 1.24)
    ax.set_title("Post-N66A 1,300 × 1,200 All-Sky & Dual-Regime Limits")
    ax.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.6)

    ax2 = axes[1]
    milestones = ["N59\n1000×1000", "N63 v2\n1100×1100", "N65\n1200×1200", "N66A\n1300×1200"]
    dual_n = [693, 799, 999, dual_n_now]
    fine_only = [307, 301, 201, fine_only_now]
    subms_only = [307, 301, 201, subms_only_now]
    xm = np.arange(len(milestones))
    ax2.bar(xm, dual_n, color="#8e44ad", edgecolor="black", linewidth=0.6, label="Dual-Regime (both)")
    ax2.bar(xm, fine_only, bottom=dual_n, color="#3498db", edgecolor="black", linewidth=0.6, label="Fine-only")
    ax2.bar(xm, subms_only, bottom=np.array(dual_n) + np.array(fine_only), color="#16a085", edgecolor="black", linewidth=0.6, label="Sub-ms-only")
    ax2.axhline(1327, color="#c0392b", linestyle="--", linewidth=1.3, label="Price+2020 (1,327)")
    for i in range(len(milestones)):
        tot = dual_n[i] + fine_only[i] + subms_only[i]
        y_off = 60 if tot < 1327 else 30
        ax2.text(i, tot + y_off, f"Union {tot:,}", ha="center", va="bottom", fontsize=7.7, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.88))
        ax2.text(i, dual_n[i] * 0.5, f"Dual\n{dual_n[i]:,}", ha="center", va="center", color="white", fontsize=8.0, fontweight="bold")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(milestones, fontsize=8.1)
    ax2.set_ylabel("Unique Physical Stars")
    ax2.set_ylim(0, 1850)
    ax2.set_title(f"Union Partition: {dual_n_now:,} + {fine_only_now} + {subms_only_now} = {union_n:,}")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=True, facecolor="white", fontsize=7.8)

    fig.subplots_adjust(left=0.06, right=0.98, top=0.88, bottom=0.23, wspace=0.22)
    fig.savefig(FIG / "fig06_n66a_1000plus_dual_and_union_synthesis.png", dpi=300)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    prior_1200 = list(csv.DictReader(N63_SUBMS_CSV.open("r", encoding="utf-8"))) + list(csv.DictReader(N65_PER_STAR_CSV.open("r", encoding="utf-8")))
    lineage_rows = list(csv.DictReader(N63_LINEAGE_CSV.open("r", encoding="utf-8")))
    n65_s3 = json.loads(N65_STAGE3_JSON.read_text(encoding="utf-8"))

    cad66a = list(csv.DictReader((RES / "N66A_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8")))
    tails = list(csv.DictReader((RES / "N66A_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8")))
    vet_rows = list(csv.DictReader((RES / "N66A_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8")))
    an_sum = json.loads((RES / "N66A_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N66A_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    make_fig01(prior_1200, cad66a)
    make_fig02(an_sum, cad66a)
    make_fig03(cad66a)
    make_fig04(tails, vet_rows, RES / "N66A_CALIBRATION_AND_SUMMARY.npz")
    make_fig05(lineage_rows, n65_s3, s3)
    make_fig06(s3)
    print("[plot_n66a_figures] Generated 6/6 300-DPI PNGs in", FIG, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
