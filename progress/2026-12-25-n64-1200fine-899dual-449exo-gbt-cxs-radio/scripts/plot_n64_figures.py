#!/usr/bin/env python3
"""
Generate 6 publication-grade 300-DPI figures for Spor N64:
1,200-Star Fine-Channel, 899-Star Dual-Regime, 449 Fine / 436 Dual Exoplanet Hosts
(GBT C/X/S, .0000.h5 siblings, 2.794 Hz).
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

WS64 = ROOT / "analysis_workspace/work_n64_20261225_1200fine_899dual_449exo_gbt_cxs_radio"
RES = WS64 / "results"
FIG = WS64 / "figures"

WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results"
N63_FINE_CSV = WS63 / "N63_FINE_1100_CATALOG.csv"
N63_LINEAGE_CSV = WS63 / "N63_CAMPAIGN_LINEAGE_40.csv"
N63_SYNTH_JSON = WS63 / "N63_SYNTHESIS_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

BAND_COLORS = {
    "GBT_C": "#1f77b4",
    "GBT_X": "#d62728",
    "GBT_S": "#2ca02c",
    "GBT_L": "#9467bd",
    "PARKES_S": "#ff7f0e",
    "PARKES_UWL": "#8c564b",
}


def ra_to_aitoff(ra_deg: float) -> float:
    lon = math.radians(((ra_deg + 180.0) % 360.0) - 180.0)
    return -lon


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


def make_fig01(prior_fine: list[dict], cad64: list[dict], s3: dict) -> None:
    fig = plt.figure(figsize=(13.5, 5.4), dpi=300)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.22)

    ax = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax.set_facecolor("#f7f9fc")
    gbt_p = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in prior_fine if r["telescope"] == "GBT"]
    pks_p = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in prior_fine if r["telescope"] == "Parkes"]
    ax.scatter([p[0] for p in gbt_p], [p[1] for p in gbt_p], s=8, c="#a8b4c4", alpha=0.55, label=f"Prior GBT Fine (889)", zorder=2)
    ax.scatter([p[0] for p in pks_p], [p[1] for p in pks_p], s=9, c="#e6a972", alpha=0.60, label=f"Prior Parkes South (211)", zorder=2)

    for bf, lbl in [("GBT_C", "N64 GBT C (exo, dual)"), ("GBT_X", "N64 GBT X (exo, dual)"), ("GBT_S", "N64 GBT S (exo, dual)")]:
        pts = [(ra_to_aitoff(float(r["ra_deg"])), math.radians(float(r["dec_deg"]))) for r in cad64 if r["band_family"] == bf]
        if pts:
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=32, c=BAND_COLORS[bf], edgecolors="white", linewidths=0.4,
                       label=f"{lbl} ({len(pts)})", zorder=4)
    ax.set_title("All-Sky Fine-Channel Map: 1,200 Stars (N64 +100 Dual-Regime Exo)", pad=14)
    ax.grid(True, alpha=0.35, linestyle="--")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.24), ncol=3, frameon=True, facecolor="white", framealpha=0.92)

    ax2 = fig.add_subplot(gs[0, 1])
    bands = ["GBT_L", "GBT_S", "GBT_C", "GBT_X", "PARKES_S", "PARKES_UWL"]
    p_cnt = Counter(r["band_family"] for r in prior_fine)
    n_cnt = Counter(r["band_family"] for r in cad64)
    x = np.arange(len(bands))
    pv = np.array([p_cnt[b] for b in bands])
    nv = np.array([n_cnt[b] for b in bands])
    ax2.bar(x, pv, color="#b8c4d4", edgecolor="#5c6a7a", linewidth=0.6, label="Prior 1,100 (N11A–N60)")
    for i, b in enumerate(bands):
        if nv[i] > 0:
            ax2.bar(i, nv[i], bottom=pv[i], color=BAND_COLORS[b], edgecolor="black", linewidth=0.6)
    ax2.bar([], [], color="#555555", edgecolor="black", linewidth=0.6, label="N64 (+100 C/X/S Exo, colored)")
    for i, (p, n) in enumerate(zip(pv, nv)):
        tot = p + n
        lbl = f"{tot}" if n == 0 else f"{tot}\n(+{n})"
        ax2.text(i, tot + 5, lbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(["GBT L", "GBT S", "GBT C", "GBT X*", "Parkes S", "Parkes\nUWL"], fontsize=8.3)
    ax2.set_ylabel("Number of Unique Stars (N = 1,200)")
    ax2.set_ylim(0, max(pv + nv) * 1.27)
    ax2.set_title("Fine-Channel Band Breakdown (*+20 N36 → 254 X cad.)")
    ax2.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.6)

    fig.subplots_adjust(left=0.05, right=0.97, top=0.88, bottom=0.22)
    fig.savefig(FIG / "fig01_n64_1200fine_allsky_and_exo_bands.png", dpi=300)
    plt.close(fig)


def make_fig02(s2: dict, cad64: list[dict]) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.6), dpi=300)
    cal = s2["calibration"]
    pm = cal["per_morphology"]
    labels = ["G1\nGajjar", "G2\nCurved", "G3\nComb v2", "G4\nOOK Pkt", "Null\nFPR"]
    keys = ["GAJJAR_PLASMA_10_350HZ", "FINE_CURVED_ORBITAL", "FINE_HARMONIC_COMB", "TEMPORAL_OOK_PACKET_BURST", "NULL_NOISE_FPR"]
    v3_vals = [float(pm[k]["n64_recall_pct"]) for k in keys]
    cls_vals = [float(pm[k]["classical_1bin_pct"]) for k in keys]

    ax = axes[0]
    x = np.arange(len(labels))
    w = 0.38
    b1 = ax.bar(x - w / 2, v3_vals, w, color="#1f77b4", label="Blind-Spot v3 (4-ch)")
    ax.bar(x + w / 2, cls_vals, w, color="#aaaaaa", edgecolor="#555555", label="Classical 1-bin (10σ)")
    for i, val in enumerate(v3_vals):
        ax.text(i - w / 2, val + 2.0, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax.set_ylim(0, 128)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Detection / FPR Rate (%)")
    ax.set_title(f"2,000-Trial Benchmark (Mean={cal['mean_4ch_recall_pct']:.2f}%)")
    ax.legend(loc="upper center", ncol=2, fontsize=7.3, frameon=True, facecolor="white", framealpha=0.95)

    ax2 = axes[1]
    bands = ["GBT_C", "GBT_X", "GBT_S"]
    rfi_data = [[float(r["mean_rfi_5sig_pct"]) for r in cad64 if r["band_family"] == b] for b in bands]
    bp = ax2.boxplot(rfi_data, tick_labels=["GBT C\n(30)", "GBT X\n(40)", "GBT S\n(30)"], patch_artist=True, showfliers=True,
                     flierprops=dict(marker="o", markersize=3.5, alpha=0.6))
    for patch, b in zip(bp["boxes"], bands):
        patch.set_facecolor(BAND_COLORS[b])
        patch.set_alpha(0.65)
    for median in bp["medians"]:
        median.set_color("black")
        median.set_linewidth(1.5)
    ax2.set_ylabel("Mean |z| > 5σ RFI Occupancy (%)")
    ax2.set_title("Per-Band Fine-Channel RFI Fraction")

    ax3 = axes[2]
    for b in bands:
        vals = sorted(float(r["eirp_w1_gw"]) for r in cad64 if r["band_family"] == b)
        if vals:
            y = np.linspace(0, 1, len(vals))
            ax3.step(vals, y, where="post", color=BAND_COLORS[b], linewidth=2.0, label=f"{b} (med {np.median(vals):.0f} GW)")
    ax3.set_xscale("log")
    ax3.set_xlabel("Narrowband 10σ EIRP (GW)")
    ax3.set_ylabel("Cumulative Fraction")
    ax3.set_title("N64 Sensitivity Distribution (W=1)")
    ax3.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="white")

    fig.subplots_adjust(left=0.055, right=0.98, top=0.86, bottom=0.16, wspace=0.28)
    fig.savefig(FIG / "fig02_n64_2000trial_benchmark_and_rfi.png", dpi=300)
    plt.close(fig)


def make_fig03(diags: list[dict]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.6), dpi=300)
    specs = [
        ("G1 Gajjar Plasma (max ON 2nd vs OFF)", "g1_on2", "g1_off", 14.0, 5.0),
        ("G2 Parabolic Dechirp (ON 2nd vs OFF)", "g2_on2", "g2_off", 14.0, 5.5),
        ("G3 Fine Comb v2 (ON 2nd vs OFF)", "comb_on2", "comb_off_max", 14.0, 10.0),
        ("G4 OOK Packet Burst (Gated ON 2nd vs OFF)", "g4_on2", "g4_off", 6.8, 6.0),
    ]
    sub_diags = diags[:: max(1, len(diags) // 3500)] if len(diags) > 3500 else diags
    for ax, (title, xk, yk, x_thr, y_thr) in zip(axes.flat, specs):
        for bf in ("GBT_C", "GBT_X", "GBT_S"):
            pts = [(float(d[xk]), float(d[yk])) for d in sub_diags if d["band_family"] == bf]
            if pts:
                xs = np.array([p[0] for p in pts])
                ys = np.array([p[1] for p in pts])
                ax.scatter(xs, ys, s=8, alpha=0.38, c=BAND_COLORS[bf], label=bf.replace("_", " "), rasterized=True)
        ax.axvline(x_thr, color="#c0392b", linestyle="--", linewidth=1.2, label=f"ON gate ({x_thr:.1f})")
        ax.axhline(y_thr, color="#2c3e50", linestyle=":", linewidth=1.2, label=f"OFF veto ({y_thr:.1f})")
        # Highlight upper-left/lower-right trigger quadrant cleanly
        ax.set_title(title, fontsize=10.2)
        ax.set_xlabel("ON 2nd-Highest Score / SNR")
        ax.set_ylabel("OFF Max Score / SNR")
        # Gentle axis clipping for clear view
        all_x = [float(d[xk]) for d in sub_diags]
        all_y = [float(d[yk]) for d in sub_diags]
        xmax = max(x_thr * 1.45, float(np.percentile(all_x, 99.5)) * 1.15)
        ymax = max(y_thr * 2.0, float(np.percentile(all_y, 99.0)) * 1.15)
        ax.set_xlim(max(-1.0, float(np.percentile(all_x, 0.5)) - 0.5), min(xmax, max(all_x) + 2.0))
        ax.set_ylim(-0.3, min(ymax, max(all_y) + 2.0))
        ax.legend(loc="upper right", fontsize=7.4, frameon=True, facecolor="white", framealpha=0.9, ncol=2)

    fig.suptitle(f"Spor N64: ON vs OFF Diagnostics Across {len(diags):,} Fine-Channel Blocks (100 Stars)", fontsize=12.5, fontweight="bold", y=0.975)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.91, bottom=0.08, hspace=0.32, wspace=0.24)
    fig.savefig(FIG / "fig03_n64_on_off_channel_diagnostics.png", dpi=300)
    plt.close(fig)


def make_fig04(tails: list[dict], vet_rows: list[dict], npz_path: Path) -> None:
    fig = plt.figure(figsize=(13.8, 5.5), dpi=300)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.20, 1.0], wspace=0.32)

    ax = fig.add_subplot(gs[0, 0])
    y = np.arange(len(tails))[::-1]
    snrs = [float(r["snr_on_2nd"]) for r in tails]
    gates = [float(r["gate_2of3"]) for r in tails]
    cols = [BAND_COLORS.get(r["band_family"], "#555555") for r in tails]
    ax.barh(y, snrs, color=cols, alpha=0.82, edgecolor="black", linewidth=0.5, label="ON 2nd-highest")
    for yi, g in zip(y, gates):
        ax.plot([g, g], [yi - 0.36, yi + 0.36], color="#c0392b", linewidth=1.8)
    ax.plot([], [], color="#c0392b", linewidth=1.8, label="Channel 2/3 gate (14.0 / 6.8)")
    ylabels = [f"#{r['rank']} {r['star']} ({r['channel']})" for r in tails]
    ax.set_yticks(y)
    ax.set_yticklabels(ylabels, fontsize=7.5)
    ax.set_xlabel("ON 2nd-Highest Score / SNR")
    n_trig = len(vet_rows)
    n_unres = sum(1 for v in vet_rows if int(v["unresolved_eti"]) > 0)
    ax.set_title(f"Top-16 Sub-Threshold Tails\n(Stage-2 Triggers: {n_trig}, Unresolved: {n_unres})", fontsize=10.2)
    ax.set_xlim(0, max(max(gates), max(snrs, default=1.0)) * 1.18)
    ax.legend(loc="lower right", frameon=True, facecolor="white")

    # Right: stacked ABACAD dynamic waterfall cutout of top tail or first trigger
    ax2 = fig.add_subplot(gs[0, 1])
    npz = np.load(npz_path)
    cut_keys = [k for k in npz.files if k.startswith("TRIG_")] or [k for k in npz.files if k.startswith("TAIL_")]
    if cut_keys:
        ck = sorted(cut_keys)[0]
        arr = npz[ck]  # (6, n_t, 256)
        stacked = np.concatenate([arr[i] for i in range(arr.shape[0])], axis=0)
        vmin, vmax = np.percentile(stacked, [5, 99])
        im = ax2.imshow(stacked, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=max(vmax, vmin + 1.0),
                        extent=[-128 * 2.794, 128 * 2.794, 0, stacked.shape[0]])
        n_t = arr.shape[1]
        for s_i in range(1, 6):
            ax2.axhline(s_i * n_t, color="white", linestyle="--", linewidth=0.9, alpha=0.8)
        for s_i, lbl in enumerate(["A1", "B1", "A2", "C1", "A3", "D1"]):
            ax2.text(-122 * 2.794, (s_i + 0.5) * n_t, lbl, color="white", fontsize=8, fontweight="bold", va="center")
        ax2.set_xlabel("Frequency Offset from Peak (Hz)")
        ax2.set_ylabel("Cadence Integration Row (A1→D1)")
        short_ck = "TIC147950620 GBT_S G4\n2202.7447 MHz" if "TIC147950620" in ck else ck[:34]
        ax2.set_title(f"Representative Trigger Cutout\n{short_ck}", fontsize=9.8)
        cbar = fig.colorbar(im, ax=ax2, fraction=0.046, pad=0.04)
        cbar.set_label("Normalized Power (σ)")
    else:
        ax2.text(0.5, 0.5, "No cutout keys found", ha="center", va="center")

    fig.subplots_adjust(left=0.17, right=0.92, top=0.84, bottom=0.13)
    fig.savefig(FIG / "fig04_n64_top16_and_forensic_vetting.png", dpi=300)
    plt.close(fig)


def make_fig05(lineage_rows: list[dict], s3: dict) -> None:
    fine_hist = [r for r in lineage_rows if r["regime"] == "FINE_CHANNEL"]
    camps = [r["campaign"] for r in fine_hist] + ["N64"]
    cum_n = []
    cum_neff = []
    running_n = 0
    running_neff = 0.0
    for r in fine_hist:
        n_i = int(r["n_unique_stars"])
        rec_i = float(r["bench_recall_pct"]) / 100.0
        running_n += n_i
        running_neff += n_i * rec_i
        cum_n.append(running_n)
        cum_neff.append(running_neff)
    cum_n.append(int(s3["combined_fine_stars_total"]))
    cum_neff.append(float(s3["cohorts"]["COMBINED_FINE_ALLSKY_1200_EFF"]["n_eff"]))
    f95_k0 = [jeffreys_f95(0, ne) for ne in cum_neff]

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.8), dpi=300)
    ax = axes[0]
    x = np.arange(len(camps))
    ax.plot(x, f95_k0, marker="o", markersize=5.5, color="#1f77b4", linewidth=2.2, label="Cumulative Fine-Channel f₉₅ (k=0, EFF)")
    ax.axhline(0.20, color="#2ca02c", linestyle="--", linewidth=1.1, label="0.20% milestone (N54: 1,000 stars)")
    ax.axhline(0.17, color="#d62728", linestyle=":", linewidth=1.1, label="0.17% milestone (N64: 1,200 stars)")
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(camps, rotation=45, ha="right", fontsize=7.6)
    ax.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%)")
    ax.set_title("Fine-Channel Survey Trajectory (N11A → N64, 1,200 Stars)")
    ax.annotate(f"N64: {cum_n[-1]:,}\n{f95_k0[-1]:.4f}%", xy=(x[-1], f95_k0[-1]),
                xytext=(x[-1] - 3.6, f95_k0[-1] * 2.1),
                arrowprops=dict(arrowstyle="->", color="#1f77b4", lw=1.2),
                fontsize=8.0, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#1f77b4", alpha=0.9))
    ax.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.8)

    ax2 = axes[1]
    c = s3["cohorts"]
    labels = ["Exo Fin\nN54 (340)", "Exo Fin\nN61 (349)", "Exo Fin\nN64 (449)", "C+X Fin\nN54 (432)", "C+X Fin\nN64 (502)", "GBT S\nN64 (281)"]
    vals = [
        0.58008,
        0.56515,
        float(c["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"]),
        0.45602,
        float(c["COMBINED_GBT_CXBAND_FINE_EFF"]["jeffreys_f95_pct"]),
        float(c["COMBINED_GBT_SBAND_FINE_EFF"]["jeffreys_f95_pct"]),
    ]
    colors = ["#9ecae1", "#6baed6", "#1f77b4", "#fcae91", "#d62728", "#2ca02c"]
    xx = np.arange(len(labels))
    ax2.bar(xx, vals, color=colors, edgecolor="black", linewidth=0.6, width=0.62)
    for i, v in enumerate(vals):
        ax2.text(i, v + 0.015, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))
    ax2.axhline(0.50, color="#555555", linestyle="--", linewidth=1.1, label="0.50% benchmark")
    ax2.axhline(0.40, color="#8b0000", linestyle=":", linewidth=1.1, label="0.40% benchmark")
    ax2.set_xticks(xx)
    ax2.set_xticklabels(labels, fontsize=7.8)
    ax2.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%, EFF)")
    ax2.set_ylim(0, max(vals) * 1.25)
    ax2.set_title("Key Fine-Channel Exoplanet & Band Milestones")
    ax2.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.8)

    fig.subplots_adjust(left=0.07, right=0.98, top=0.88, bottom=0.18, wspace=0.22)
    fig.savefig(FIG / "fig05_n64_1200star_fine_and_exo_trajectory.png", dpi=300)
    plt.close(fig)


def make_fig06(n63_syn: dict, s3: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.9), dpi=300)
    c63 = n63_syn["cohorts"]
    c64 = s3["cohorts"]

    ax = axes[0]
    labels = ["Union\nUnique\n(1,401)", "Sub-ms\nAll-Sky\n(1,100)", "Fine\nAll-Sky\n(1,200)", "Dual\nRegime\n(899)", "Dual\nExo\n(436)", "Fine\nExo\n(449)", "Parkes\nFine\n(211)"]
    vals = [
        float(c64["UNION_ALLSKY_UNIQUE_1401_EFF"]["jeffreys_f95_pct"]),
        float(c64["SUBMS_ALLSKY_1100_REF_EFF"]["jeffreys_f95_pct"]),
        float(c64["COMBINED_FINE_ALLSKY_1200_EFF"]["jeffreys_f95_pct"]),
        float(c64["DUAL_REGIME_899_EFF"]["jeffreys_f95_pct"]),
        float(c64["DUAL_REGIME_EXO_436_EFF"]["jeffreys_f95_pct"]),
        float(c64["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"]),
        float(c64["COMBINED_SOUTH_PARKES_FINE_211_EFF"]["jeffreys_f95_pct"]),
    ]
    colors = ["#2c3e50", "#16a085", "#1f77b4", "#8e44ad", "#9b59b6", "#3498db", "#e67e22"]
    xx = np.arange(len(labels))
    ax.bar(xx, vals, color=colors, edgecolor="black", linewidth=0.6, width=0.66)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.018, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.88))
    ax.axhline(1.00, color="#c0392b", linestyle="--", linewidth=1.1, label="1.00%")
    ax.axhline(0.50, color="#7f8c8d", linestyle=":", linewidth=1.1, label="0.50%")
    ax.axhline(0.25, color="#8e44ad", linestyle="-.", linewidth=1.0, label="0.25%")
    ax.set_xticks(xx)
    ax.set_xticklabels(labels, fontsize=7.8)
    ax.set_ylabel("Jeffreys 95% Upper Limit f₉₅ (%, EFF)")
    ax.set_ylim(0, max(vals) * 1.24)
    ax.set_title("Post-N64 All-Sky & Dual-Regime Constraints")
    ax.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.8)

    ax2 = axes[1]
    milestones = ["N59\n(1000×1000)", "N63 v2\n(1100×1100)", "N64\n(1200×1100)"]
    dual_n = [693, 799, int(s3["combined_dual_regime_stars_total"])]
    fine_only = [307, 301, int(s3["combined_fine_only_stars_total"])]
    subms_only = [307, 301, int(s3["combined_subms_only_stars_total"])]
    dual_exo = [331, 336, int(s3["combined_dual_exo_hosts_total"])]
    xm = np.arange(len(milestones))
    ax2.bar(xm, dual_n, color="#8e44ad", edgecolor="black", linewidth=0.6, label="Dual-Regime (both)")
    ax2.bar(xm, fine_only, bottom=dual_n, color="#3498db", edgecolor="black", linewidth=0.6, label="Fine-only")
    ax2.bar(xm, subms_only, bottom=np.array(dual_n) + np.array(fine_only), color="#16a085", edgecolor="black", linewidth=0.6, label="Sub-ms-only")
    ax2.axhline(1327, color="#c0392b", linestyle="--", linewidth=1.3, label="Price+2020 (1,327)")
    for i in range(len(milestones)):
        tot = dual_n[i] + fine_only[i] + subms_only[i]
        y_off = 55 if tot < 1327 else 30
        ax2.text(i, tot + y_off, f"Union {tot:,}", ha="center", va="bottom", fontsize=8.0, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.88))
        ax2.text(i, dual_n[i] * 0.5, f"Dual: {dual_n[i]}\n(Exo: {dual_exo[i]})", ha="center", va="center",
                 color="white", fontsize=8.0, fontweight="bold")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(milestones, fontsize=8.5)
    ax2.set_ylabel("Unique Physical Stars")
    ax2.set_ylim(0, 1750)
    ax2.set_title("Dual-Regime Overlap Growth Toward 1,000 Stars")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=True, facecolor="white", fontsize=7.8)

    fig.subplots_adjust(left=0.06, right=0.98, top=0.88, bottom=0.22, wspace=0.22)
    fig.savefig(FIG / "fig06_n64_dual_regime_899star_exo436_synthesis.png", dpi=300)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    prior_fine = list(csv.DictReader(N63_FINE_CSV.open("r", encoding="utf-8")))
    lineage_rows = list(csv.DictReader(N63_LINEAGE_CSV.open("r", encoding="utf-8")))
    n63_syn = json.loads(N63_SYNTH_JSON.read_text(encoding="utf-8"))

    cad64 = list(csv.DictReader((RES / "N64_CADENCE_SUMMARY.csv").open("r", encoding="utf-8")))
    diags = list(csv.DictReader((RES / "N64_BLOCK_DIAGNOSTICS.csv").open("r", encoding="utf-8")))
    tails = list(csv.DictReader((RES / "N64_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8")))
    vet_rows = list(csv.DictReader((RES / "N64_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8")))
    s2 = json.loads((RES / "N64_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N64_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    make_fig01(prior_fine, cad64, s3)
    make_fig02(s2, cad64)
    make_fig03(diags)
    make_fig04(tails, vet_rows, RES / "N64_CANDIDATE_WATERFALLS.npz")
    make_fig05(lineage_rows, s3)
    make_fig06(n63_syn, s3)
    print("[plot_n64_figures] Generated 6/6 300-DPI PNGs in", FIG, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
