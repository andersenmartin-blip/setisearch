#!/usr/bin/env python3
"""
Generate 6 publication-grade 300-DPI figures for Spor N65:
Exact 1,200 x 1,200 Symmetry (14,640 scans, 245.62B pixels), 999 Dual-Regime
(< 0.200% EFF), and 100% Northern <= 10 pc Dual-Regime Sub-ms Radio-SETI.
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
import numpy as np  # noqa: E402

WS65 = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio"
RES = WS65 / "results"
FIG = WS65 / "figures"

WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results"
N63_SUBMS_CSV = WS63 / "N63_SUBMS_1100_CATALOG.csv"
N63_LINEAGE_CSV = WS63 / "N63_CAMPAIGN_LINEAGE_40.csv"
N64_STAGE3_JSON = ROOT / "analysis_workspace/work_n64_20261225_1200fine_899dual_449exo_gbt_cxs_radio/results/N64_STAGE3_SUMMARY.json"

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


def make_fig01(prior_subms: list[dict], cad65: list[dict]) -> None:
    fig = plt.figure(figsize=(13.6, 5.5), dpi=300)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.22)

    ax = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax.set_facecolor("#f7f9fc")
    gbt_p = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in prior_subms if r["telescope"] == "GBT"]
    pks_p = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in prior_subms if r["telescope"] == "Parkes"]
    ax.scatter([p[0] for p in gbt_p], [p[1] for p in gbt_p], s=8, c="#a8b4c4", alpha=0.55, label="Prior GBT Sub-ms (992)", zorder=2)
    ax.scatter([p[0] for p in pks_p], [p[1] for p in pks_p], s=9, c="#e6a972", alpha=0.62, label="Prior Parkes South (108)", zorder=2)

    for bf, lbl in [("GBT_S", "N65 GBT S (dual)"), ("GBT_L", "N65 GBT L HI (dual)")]:
        pts = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in cad65 if r["band_family"] == bf and float(r["dist_pc"]) > 10.0]
        if pts:
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=28, c=BAND_COLORS[bf], edgecolors="white", linewidths=0.4,
                       label=f"{lbl} ({len(pts)})", zorder=4)
    le10 = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in cad65 if float(r["dist_pc"]) <= 10.0]
    if le10:
        ax.scatter([p[0] for p in le10], [p[1] for p in le10], s=110, marker="*", c="#f1c40f", edgecolors="black", linewidths=0.6,
                   label=f"N65 North ≤10 pc ({len(le10)}/11)", zorder=6)
    ax.set_title("All-Sky Sub-ms Map: 1,200 Stars (N65 +100 Dual-Regime, 11 ≤10 pc)", pad=14)
    ax.grid(True, alpha=0.35, linestyle="--")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.25), ncol=3, frameon=True, facecolor="white", framealpha=0.92, fontsize=7.6)

    ax2 = fig.add_subplot(gs[0, 1])
    bands = ["GBT_L", "GBT_S", "GBT_C", "GBT_X", "PARKES_S"]
    p_cnt = Counter(r["band_family"] for r in prior_subms)
    n_cnt = Counter(r["band_family"] for r in cad65)
    x = np.arange(len(bands))
    pv = np.array([p_cnt[b] for b in bands])
    nv = np.array([n_cnt[b] for b in bands])
    ax2.bar(x, pv, color="#b8c4d4", edgecolor="#5c6a7a", linewidth=0.6, label="Prior 1,100 (N23–N62)")
    for i, b in enumerate(bands):
        if nv[i] > 0:
            ax2.bar(i, nv[i], bottom=pv[i], color=BAND_COLORS[b], edgecolor="black", linewidth=0.6)
    from matplotlib.patches import Patch
    handles, labels = ax2.get_legend_handles_labels()
    handles.append(Patch(facecolor="#2ca02c", edgecolor="black", linewidth=0.6))
    labels.append("N65 GBT S (+63) / L (+37)")
    for i, (p, n) in enumerate(zip(pv, nv)):
        tot = p + n
        lbl = f"{tot}" if n == 0 else f"{tot}\n(+{n})"
        ax2.text(i, tot + 5, lbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(["GBT L", "GBT S", "GBT C", "GBT X*", "Parkes S"], fontsize=8.4)
    ax2.set_ylabel("Number of Unique Stars (N = 1,200)")
    ax2.set_ylim(0, max(pv + nv) * 1.25)
    ax2.set_title("Sub-ms Band Breakdown (*+20 N37 → 295 X cad.)")
    ax2.legend(handles, labels, loc="upper right", frameon=True, facecolor="white", fontsize=7.5)

    fig.subplots_adjust(left=0.05, right=0.97, top=0.88, bottom=0.22)
    fig.savefig(FIG / "fig01_n65_1200subms_allsky_and_10pc_bands.png", dpi=300)
    plt.close(fig)


def make_fig02(an_sum: dict, cad65: list[dict]) -> None:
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
        ax.text(i - w / 2, val + 2.0, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax.set_ylim(0, 128)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Detection / FPR Rate (%)")
    ax.set_title(f"2,000-Trial Benchmark (Mean={an_sum['mean_signal_recall_pct']:.2f}%)")
    ax.legend(loc="upper center", ncol=2, fontsize=7.3, frameon=True, facecolor="white")

    ax2 = axes[1]
    bands_present = [b for b in ("GBT_L", "GBT_S", "GBT_C", "GBT_X") if any(r["band_family"] == b for r in cad65)]
    rfi_data = [[float(r["mean_rfi_pct"]) for r in cad65 if r["band_family"] == b] for b in bands_present]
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
    ax2.set_ylim(-3, 108)
    ax2.set_title("Per-Band Sub-ms RFI Occupancy")
    ax2.legend(loc="upper right", fontsize=7.5, frameon=True, facecolor="white")

    ax3 = axes[2]
    for b in bands_present:
        vals_e = sorted(float(r["e_iso_pulse_tj"]) for r in cad65 if r["band_family"] == b)
        y = np.linspace(0, 1, len(vals_e))
        ax3.step(vals_e, y, where="post", color=BAND_COLORS[b], linewidth=2.0, label=f"{b} (med {np.median(vals_e):.0f} TJ)")
    ax3.set_xscale("log")
    ax3.set_xlabel("8.5σ Isotropic Pulse Energy E_iso (TJ)")
    ax3.set_ylabel("Cumulative Fraction")
    ax3.set_title("N65 Sensitivity Distribution (E_iso)")
    ax3.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="white")

    fig.subplots_adjust(left=0.055, right=0.98, top=0.86, bottom=0.16, wspace=0.26)
    fig.savefig(FIG / "fig02_n65_2000trial_benchmark_and_rfi.png", dpi=300)
    plt.close(fig)


def make_fig03(cad65: list[dict]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.6), dpi=300)
    specs = [
        ("P1 Periodic Beacon FFT (ON 2nd vs OFF)", "p1_on_2nd", "p1_off_max", 7.0, 6.2),
        ("P2 Dispersed/Antidispersed Pulse (ON vs OFF)", "p2_on_max", "p2_off_max", 8.4, 6.5),
        ("P3 Subband Digital Packet (ON vs OFF)", "p3_on_max", "p3_off_max", 8.8, 6.6),
        ("P4 Coded PPM Train (ON 2nd vs OFF)", "p4_on_2nd", "p4_off_max", 6.5, 5.2),
    ]
    bands_present = [b for b in ("GBT_L", "GBT_S", "GBT_C", "GBT_X") if any(r["band_family"] == b for r in cad65)]
    for ax, (title, xk, yk, x_thr, y_thr) in zip(axes.flat, specs):
        for bf in bands_present:
            pts = [(float(r[xk]), float(r[yk])) for r in cad65 if r["band_family"] == bf]
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=30, alpha=0.78, c=BAND_COLORS[bf],
                       edgecolors="white", linewidths=0.35, label=bf.replace("_", " "))
        ax.axvline(x_thr, color="#c0392b", linestyle="--", linewidth=1.2, label=f"ON gate ({x_thr:.1f})")
        ax.axhline(y_thr, color="#2c3e50", linestyle=":", linewidth=1.2, label=f"OFF veto ({y_thr:.1f})")
        all_x = [float(r[xk]) for r in cad65]
        all_y = [float(r[yk]) for r in cad65]
        ax.set_xlim(max(0.0, min(all_x) - 0.5), max(x_thr * 1.4, min(max(all_x) * 1.12, float(np.percentile(all_x, 97)) * 1.5)))
        y_top = max(y_thr * 1.8, min(max(all_y) * 1.25, float(np.percentile(all_y, 97)) * 1.5))
        ax.set_ylim(max(0.0, min(all_y) - 0.5), y_top)
        ax.set_title(title, fontsize=10.2)
        ax.set_xlabel("ON Score (σ)")
        ax.set_ylabel("OFF Max Score (σ)")
        ax.legend(loc="upper right", fontsize=7.5, frameon=True, facecolor="white", ncol=2)

    fig.suptitle("Spor N65: Sub-ms ON vs OFF Diagnostics Across 100 Dual-Regime Stars (600 Scans)", fontsize=12.5, fontweight="bold", y=0.975)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.91, bottom=0.08, hspace=0.32, wspace=0.24)
    fig.savefig(FIG / "fig03_n65_on_off_channel_diagnostics.png", dpi=300)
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
        ax.plot([g, g], [yi - 0.36, yi + 0.36], color="#c0392b", linewidth=1.8)
    ax.plot([], [], color="#c0392b", linewidth=1.8, label="Channel gate")
    ax.set_yticks(y)
    ax.set_yticklabels([f"#{r['rank']} {r['star']} ({r['channel'][:2]})" for r in tails], fontsize=7.6)
    ax.set_xlabel("ON Score (σ)")
    n_trig = len(vet_rows)
    n_unres = sum(1 for v in vet_rows if int(v["unresolved_eti"]) > 0)
    ax.set_title(f"Top-16 Sub-ms Tails\n(Stage-2 Triggers: {n_trig}, Unresolved: {n_unres})", fontsize=10.2)
    ax.set_xlim(0, max(max(gates), max(snrs, default=1.0)) * 1.18)
    ax.legend(loc="lower right", frameon=True, facecolor="white", fontsize=7.6)

    ax2 = fig.add_subplot(gs[0, 1])
    npz = np.load(npz_path)
    syn_key = "SYN_P2_DISP" if "SYN_P2_DISP" in npz.files else (npz.files[0] if npz.files else "")
    if syn_key:
        arr = npz[syn_key].astype(np.float32)  # (256, 64)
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
    fig.savefig(FIG / "fig04_n65_top16_and_forensic_vetting.png", dpi=300)
    plt.close(fig)


def make_fig05(lineage_rows: list[dict], s3: dict) -> None:
    sub_hist = [r for r in lineage_rows if r["regime"] == "SUBMS"]
    camps = [r["campaign"] for r in sub_hist] + ["N65"]
    cum_n = []
    cum_neff = []
    rn, rne = 0, 0.0
    for r in sub_hist:
        ni = int(r["n_unique_stars"])
        ri = float(r["bench_recall_pct"]) / 100.0
        rn += ni
        rne += ni * ri
        cum_n.append(rn)
        cum_neff.append(rne)
    cum_n.append(int(s3["combined_1200star_subms_stars_total"]))
    cum_neff.append(float(s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1200_EFF"]["n_eff"]))
    f95 = [jeffreys_f95(0, ne) for ne in cum_neff]

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.8), dpi=300)
    ax = axes[0]
    x = np.arange(len(camps))
    ax.plot(x, f95, marker="o", markersize=5.8, color="#16a085", linewidth=2.2, label="Cumulative Sub-ms f₉₅ (k=0, EFF)")
    ax.axhline(0.20, color="#1f77b4", linestyle="--", linewidth=1.1, label="0.20% milestone (N58: 1,000 stars)")
    ax.axhline(0.165, color="#c0392b", linestyle=":", linewidth=1.1, label="0.165% milestone (N65: 1,200 stars)")
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(camps, rotation=45, ha="right", fontsize=8.0)
    ax.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%)")
    ax.set_title("Sub-ms Survey Trajectory (N23 → N65, 245.62B Pixels)")
    f95_n65_exact = float(s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1200_EFF"]["jeffreys_f95_pct"])
    ax.annotate(f"N65: {cum_n[-1]:,}\n{f95_n65_exact:.5f}%", xy=(x[-1], f95[-1]),
                xytext=(x[-1] - 3.6, f95[-1] * 2.15),
                arrowprops=dict(arrowstyle="->", color="#16a085", lw=1.2),
                fontsize=8.0, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#16a085", alpha=0.92))
    ax.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.8)

    ax2 = axes[1]
    c = s3["cohorts"]
    labels = ["Sub-ms\n1,200", "North GBT\n(1,092)", "Clean ≤80%\nRFI", "GBT S\nSub-ms", "GBT L\nSub-ms", "Parkes S\n(108)"]
    vals = [
        float(c["COMBINED_ALLSKY_SUBMS_1200_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_NORTH_GBT_1092_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_SBAND_SUBMS_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_LBAND_SUBMS_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"]),
    ]
    colors = ["#16a085", "#1abc9c", "#3498db", "#2ca02c", "#9467bd", "#e67e22"]
    xx = np.arange(len(labels))
    ax2.bar(xx, vals, color=colors, edgecolor="black", linewidth=0.6, width=0.62)
    for i, v in enumerate(vals):
        ax2.text(i, v + 0.035, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.88))
    ax2.axhline(1.00, color="#c0392b", linestyle="--", linewidth=1.1, label="1.00%")
    ax2.axhline(0.20, color="#1f77b4", linestyle=":", linewidth=1.1, label="0.20%")
    ax2.set_xticks(xx)
    ax2.set_xticklabels(labels, fontsize=7.8)
    ax2.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%, EFF)")
    ax2.set_ylim(0, max(vals) * 1.24)
    ax2.set_title("Post-N65 Sub-ms Cohort Limits")
    ax2.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.8)

    fig.subplots_adjust(left=0.07, right=0.98, top=0.88, bottom=0.18, wspace=0.22)
    fig.savefig(FIG / "fig05_n65_1200star_subms_and_245b_trajectory.png", dpi=300)
    plt.close(fig)


def make_fig06(n64_s3: dict, s3: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=300)
    c65 = s3["cohorts"]

    ax = axes[0]
    labels = ["Union\nUnique\n(1,401)", "Sub-ms\nAll-Sky\n(1,200)", "Fine\nAll-Sky\n(1,200)", "Dual\nRegime\n(999)", "Fine\nExo\n(449)", "Dual\nExo\n(436)", "Parkes\nFine\n(211)"]
    vals = [
        float(c65["UNION_ALLSKY_UNIQUE_1401_EFF"]["jeffreys_f95_pct"]),
        float(c65["COMBINED_ALLSKY_SUBMS_1200_EFF"]["jeffreys_f95_pct"]),
        float(c65["N64_REFERENCE_FINE_1200_EFF"]["jeffreys_f95_pct"]),
        float(c65["DUAL_REGIME_999_EFF"]["jeffreys_f95_pct"]),
        float(c65["N64_REFERENCE_FINE_EXO_449_EFF"]["jeffreys_f95_pct"]),
        float(c65["DUAL_REGIME_EXO_EFF"]["jeffreys_f95_pct"]),
        float(c65["N61_REFERENCE_SOUTH_PARKES_FINE_211_EFF"]["jeffreys_f95_pct"]),
    ]
    colors = ["#2c3e50", "#16a085", "#1f77b4", "#8e44ad", "#3498db", "#9b59b6", "#e67e22"]
    xx = np.arange(len(labels))
    ax.bar(xx, vals, color=colors, edgecolor="black", linewidth=0.6, width=0.66)
    for i, v in enumerate(vals):
        y_txt = max(v + 0.025, 0.222) if v < 0.205 else (0.525 if 0.43 < v < 0.50 else v + 0.025)
        ax.text(i, y_txt, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.9))
    ax.axhline(1.00, color="#c0392b", linestyle="--", linewidth=1.1, label="1.00%")
    ax.axhline(0.50, color="#7f8c8d", linestyle=":", linewidth=1.1, label="0.50%")
    ax.axhline(0.20, color="#8e44ad", linestyle="-.", linewidth=1.0, label="0.20% (Dual <0.20%!)")
    ax.set_xticks(xx)
    ax.set_xticklabels(labels, fontsize=7.8)
    ax.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%, EFF)")
    ax.set_ylim(0, max(vals) * 1.24)
    ax.set_title("Exact 1,200 × 1,200 All-Sky & Dual-Regime Limits")
    ax.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.6)

    ax2 = axes[1]
    milestones = ["N59\n1000×1000", "N63 v2\n1100×1100", "N64\n1200×1100", "N65\n1200×1200"]
    dual_n = [693, 799, 899, int(s3["combined_dual_regime_stars_total"])]
    fine_only = [307, 301, 301, int(s3["combined_fine_only_stars_total"])]
    subms_only = [307, 301, 201, int(s3["combined_subms_only_stars_total"])]
    xm = np.arange(len(milestones))
    ax2.bar(xm, dual_n, color="#8e44ad", edgecolor="black", linewidth=0.6, label="Dual-Regime (both)")
    ax2.bar(xm, fine_only, bottom=dual_n, color="#3498db", edgecolor="black", linewidth=0.6, label="Fine-only")
    ax2.bar(xm, subms_only, bottom=np.array(dual_n) + np.array(fine_only), color="#16a085", edgecolor="black", linewidth=0.6, label="Sub-ms-only")
    ax2.axhline(1327, color="#c0392b", linestyle="--", linewidth=1.3, label="Price+2020 (1,327)")
    for i in range(len(milestones)):
        tot = dual_n[i] + fine_only[i] + subms_only[i]
        y_off = 58 if tot < 1327 else 30
        ax2.text(i, tot + y_off, f"Union {tot:,}", ha="center", va="bottom", fontsize=7.8, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.88))
        ax2.text(i, dual_n[i] * 0.5, f"Dual\n{dual_n[i]}", ha="center", va="center", color="white", fontsize=8.0, fontweight="bold")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(milestones, fontsize=8.2)
    ax2.set_ylabel("Unique Physical Stars")
    ax2.set_ylim(0, 1760)
    ax2.set_title("Exact Symmetric Partition: 999 + 201 + 201 = 1,401")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=True, facecolor="white", fontsize=7.8)

    fig.subplots_adjust(left=0.06, right=0.98, top=0.88, bottom=0.23, wspace=0.22)
    fig.savefig(FIG / "fig06_n65_exact_1200x1200_999dual_synthesis.png", dpi=300)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    prior_subms = list(csv.DictReader(N63_SUBMS_CSV.open("r", encoding="utf-8")))
    lineage_rows = list(csv.DictReader(N63_LINEAGE_CSV.open("r", encoding="utf-8")))
    n64_s3 = json.loads(N64_STAGE3_JSON.read_text(encoding="utf-8"))

    cad65 = list(csv.DictReader((RES / "N65_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8")))
    tails = list(csv.DictReader((RES / "N65_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8")))
    vet_rows = list(csv.DictReader((RES / "N65_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8")))
    an_sum = json.loads((RES / "N65_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N65_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    make_fig01(prior_subms, cad65)
    make_fig02(an_sum, cad65)
    make_fig03(cad65)
    make_fig04(tails, vet_rows, RES / "N65_CALIBRATION_AND_SUMMARY.npz")
    make_fig05(lineage_rows, s3)
    make_fig06(n64_s3, s3)
    print("[plot_n65_figures] Generated 6/6 300-DPI PNGs in", FIG, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
