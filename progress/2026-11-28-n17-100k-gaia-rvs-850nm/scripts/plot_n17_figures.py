#!/usr/bin/env python3
"""Render 6 publication-quality 300-dpi figures for Spor N17 (100k Gaia RVS / Unified 125k)."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
RES17 = WS17 / "results"
FIG17 = WS17 / "figures"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "grid.alpha": 0.25,
    "savefig.dpi": 300,
})


def fnum(s: str) -> float:
    try:
        return float(s) if s != "" else math.nan
    except ValueError:
        return math.nan


def load_data():
    s17 = json.loads((RES17 / "N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet17 = json.loads((RES17 / "N17_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    with (RES17 / "N17_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars17 = list(csv.DictReader(fh))
    with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars16 = list(csv.DictReader(fh))
    with (RES17 / "N17_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
        tails17 = list(csv.DictReader(fh))
    npz = np.load(RES17 / "n17_cutouts.npz")
    return s17, vet17, stars17, stars16, tails17, npz


def make_fig1(s17, stars17, stars16):
    l17 = np.array([fnum(r["l"]) for r in stars17])
    b17 = np.array([fnum(r["b"]) for r in stars17])
    l16 = np.array([fnum(r["l"]) for r in stars16])
    b16 = np.array([fnum(r["b"]) for r in stars16])
    plx17 = np.array([fnum(r["parallax_mas"]) for r in stars17])
    g17 = np.array([fnum(r["phot_g_mag"]) for r in stars17])
    bprp17 = np.array([fnum(r["bp_rp"]) for r in stars17])
    plx16 = np.array([fnum(r["parallax_mas"]) for r in stars16])
    g16 = np.array([fnum(r["phot_g_mag"]) for r in stars16])
    bprp16 = np.array([fnum(r["bp_rp"]) for r in stars16])

    fig = plt.figure(figsize=(14.0, 5.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.22)

    ax1 = fig.add_subplot(gs[0], projection="mollweide")
    for l_arr, b_arr, col, sz, al, lbl in [
        (l17, b17, "#1f5a8a", 0.9, 0.25, "100,000 new Spor N17 MW stars"),
        (l16, b16, "#2ca02c", 0.9, 0.25, "25,000 prior Spor N16 MW stars"),
    ]:
        m = np.isfinite(l_arr) & np.isfinite(b_arr)
        lon = np.where(l_arr[m] > 180.0, l_arr[m] - 360.0, l_arr[m])
        ax1.scatter(np.radians(-lon), np.radians(b_arr[m]), s=sz, c=col, alpha=al, edgecolors="none", rasterized=True, label=lbl)

    m17 = np.isfinite(l17) & np.isfinite(b17) & (plx17 >= 10.0)
    lon_n = np.where(l17[m17] > 180.0, l17[m17] - 360.0, l17[m17])
    ax1.scatter(np.radians(-lon_n), np.radians(b17[m17]), s=7.0, c="#d95f02", alpha=0.80, edgecolors="none", rasterized=True, label="2,033 new <100 pc (2,603 unified)")

    for g_l, g_b, dx, dy, lbl in [
        (280.47, -32.89, 0.10, 0.09, "LMC excl. (9 deg)"),
        (302.81, -44.33, -0.35, -0.21, "SMC excl. (5 deg)"),
    ]:
        lw = g_l - 360.0 if g_l > 180.0 else g_l
        ax1.scatter(np.radians(-lw), np.radians(g_b), s=130, facecolors="none", edgecolors="#c0392b", linewidths=1.8, linestyle="--")
        ax1.text(np.radians(-lw) + dx, np.radians(g_b) + dy, lbl, color="#922b21", fontsize=8, fontweight="bold")

    ax1.set_title("A. Unified All-Sky Galactic Map (125,000 Stars, 405 Shards)", pad=12)
    ax1.grid(True, alpha=0.35)
    lg = ax1.legend(loc="lower left", frameon=True, fontsize=8.0, markerscale=3.0)
    for h in lg.legend_handles:
        h.set_alpha(0.95)

    ax2 = fig.add_subplot(gs[1])
    bprp_all = np.concatenate([bprp17, bprp16])
    mg_all = np.concatenate([
        g17 + 5.0 * np.log10(np.maximum(plx17, 0.05) / 100.0),
        g16 + 5.0 * np.log10(np.maximum(plx16, 0.05) / 100.0),
    ])
    mc = np.isfinite(bprp_all) & np.isfinite(mg_all) & (bprp_all > -0.6) & (bprp_all < 6.5) & (mg_all > -7.0) & (mg_all < 13.0)
    hb = ax2.hexbin(bprp_all[mc], mg_all[mc], gridsize=75, cmap="inferno", bins="log", mincnt=1)
    cb = fig.colorbar(hb, ax=ax2, pad=0.02)
    cb.set_label(r"$\log_{10}$(Stars per CMD Bin)")
    ax2.invert_yaxis()
    ax2.set_xlim(-0.5, 6.2)
    ax2.set_xlabel(r"Gaia DR3 Color $G_{\mathrm{BP}} - G_{\mathrm{RP}}$ [mag]")
    ax2.set_ylabel(r"Absolute Magnitude $M_G$ [mag] (uncorrected)")
    ax2.set_title("B. Unified 125,000-Star Milky Way CMD", pad=10)
    txt = (
        f"New N17: {s17['stars_analyzed']:,} | Unified: {s17['unified_rvs_mw_stars']:,}\n"
        f"Raw Pixels: {s17['unified_spectral_pixels_raw']/1e6:.2f}M (846-870 nm)\n"
        f"Transits: {s17['unified_rvs_transits_sum']:,} (0 ETI)\n"
        f"<100 pc: {s17['unified_stars_within_100pc']:,} | <50 pc: {s17['unified_stars_within_50pc']:,}"
    )
    ax2.text(0.03, 0.04, txt, transform=ax2.transAxes, fontsize=8.1,
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.92))

    fig.suptitle("Spor N17: Unified 125,000-Star ESA Gaia DR3 RVS All-Sky Milky Way Census (300.13M Spectral Pixels)", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG17 / "figN17_01_125k_allsky_and_hr_census.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig2(s17):
    bench = s17["benchmark"]
    pos = [b for b in bench if b["polarity"] == "positive"]
    neg = [b for b in bench if b["polarity"] == "negative"]

    lbl_map = {
        "G1_NIR_850NM_LASER": "G1: 850 nm Laser\n(400 trials)",
        "G2_NIR_FREQUENCY_COMB": "G2: Sub-Thresh.\nFreq. Comb (400)",
        "G3_SHARP_ABSORPTION": "G3: Sharp\nAbsorption (200)",
        "SINGLE_TRANSIT_COSMIC_RAY": "Single-Transit\nCosmic Ray (200)",
        "CAII_CHROMOSPHERIC_EMISSION": "Ca II Triplet\nEmission (200)",
        "BROAD_PASCHEN_OR_DIB": "Broad Paschen\n/ 862nm DIB (200)",
    }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2), gridspec_kw={"wspace": 0.24})
    for ax, sub, title, ylab in [
        (ax1, pos, "A. Technosignature Detection Completeness (Higher = Better)", "Detection Rate [%]"),
        (ax2, neg, "B. Confounder False-Positive Rate (Lower = Better)", "False-Positive Rate [%]"),
    ]:
        x = np.arange(len(sub))
        w = 0.36
        n17_v = [b["n17_rate"] * 100.0 for b in sub]
        cls_v = [b["classical_rate"] * 100.0 for b in sub]
        b1 = ax.bar(x - w / 2, n17_v, w, color="#1b7837" if sub is pos else "#2166ac", label="Spor N17 (Twin Manifold + Gate + Comb)")
        b2 = ax.bar(x + w / 2, cls_v, w, color="#999999", edgecolor="#555555", hatch="//", label="Classical Single-Line Baseline")
        ax.set_xticks(x)
        ax.set_xticklabels([lbl_map[b["trial_class"]] for b in sub], fontsize=8.7)
        ax.set_ylim(0, 118)
        ax.set_ylabel(ylab)
        ax.set_title(title, pad=10)
        ax.legend(loc="upper right" if sub is pos else "upper left", fontsize=8.2, frameon=True)
        for rect in list(b1) + list(b2):
            h = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2.0, h + 1.8, f"{h:.2f}%" if h in (0.25, 97.25, 99.75) else f"{h:.1f}%",
                    ha="center", va="bottom", fontsize=8.0, fontweight="bold")

    fig.suptitle("Spor N17 Head-to-Head Real-Data Benchmark (1,600 Trials on 40 Diverse Stars Across 4 Megablocks)", fontsize=12, fontweight="bold", y=0.99)
    fig.savefig(FIG17 / "figN17_02_head_to_head_1600trial_benchmark.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig3(s17, npz):
    blocks = s17["megablocks"]
    lam_in = npz["lam_in"]
    lam_s = npz["lam_search"]

    fig = plt.figure(figsize=(14.0, 8.2))
    gs = fig.add_gridspec(3, 2, height_ratios=[0.95, 1.0, 1.0], hspace=0.38, wspace=0.20)

    # Top row spans both columns conceptually -> Panel A (left): Block stability medians, Panel B (right): Block elapsed & trigger count
    ax_tl = fig.add_subplot(gs[0, 0])
    bids = [f"Block {b['block_id']+1}\n(25k stars)" for b in blocks]
    x = np.arange(len(blocks))
    ax_tl.plot(x, [b["med_g1_max_z"] for b in blocks], "o-", color="#1b7837", lw=2, label="Median G1 max Z (~3.07)")
    ax_tl.plot(x, [b["med_g2_comb_z"] for b in blocks], "s-", color="#08519c", lw=2, label="Median G2 comb Z (~3.77)")
    ax_tl.plot(x, [abs(b["med_g3_min_z"]) for b in blocks], "^-", color="#7b3294", lw=2, label="Median |G3 min Z| (~2.99)")
    ax_tl.set_xticks(x)
    ax_tl.set_xticklabels(bids, fontsize=8.4)
    ax_tl.set_ylim(2.4, 4.3)
    ax_tl.set_ylabel(r"Median $Z_{\mathrm{emp}}$")
    ax_tl.set_title("A. 4x25,000 Megablock Null Calibration Stability (Triggers: 0, 0, 0, 0)", fontsize=9.8)
    ax_tl.legend(loc="center right", fontsize=8.0, frameon=True)

    ax_tr = fig.add_subplot(gs[0, 1])
    times = [b["elapsed_sec"] for b in blocks]
    bars = ax_tr.bar(x, times, color="#4e79a7", width=0.52)
    ax_tr.set_xticks(x)
    ax_tr.set_xticklabels(bids, fontsize=8.4)
    ax_tr.set_ylim(0, 860)
    ax_tr.set_ylabel("Wall Time per 25k Block [s]")
    ax_tr.set_title("B. RAM-Streamed Throughput per 25,000-Star Megablock", fontsize=9.8)
    for b_rect, t_val in zip(bars, times):
        ax_tr.text(b_rect.get_x() + b_rect.get_width() / 2.0, t_val + 16, f"{t_val:.1f}s\n(0 trig)", ha="center", va="bottom", fontsize=8.2, fontweight="bold")

    # Bottom 2 rows: G2 sub-threshold frequency comb + CR error gate showcase
    for r_i, (prefix, title, col, note) in enumerate([
        ("bench_g2", "C. G2 Sub-Threshold Optical Frequency Comb (0.25% Classical vs 99.75% N17)", "#08519c", "Sub-threshold teeth (<8.5 sigma each) stacked by G2"),
        ("bench_cr", "D. Single-Transit Cosmic Ray Rejection (93.0% Classical FPR vs 0.0% N17)", "#b2182b", "N17 masks fe > 2.5*med(fe) -> Z = 0"),
    ], start=1):
        fl = npz[f"{prefix}_fl"]
        twin = npz[f"{prefix}_twin"]
        zemp = npz[f"{prefix}_zemp"]
        ax_l = fig.add_subplot(gs[r_i, 0])
        ax_r = fig.add_subplot(gs[r_i, 1])

        ax_l.plot(lam_in, fl, color="#222222", lw=0.8, label="Injected RVS Spectrum")
        ax_l.plot(lam_in, twin, color="#e66101", lw=0.9, alpha=0.85, label="k=25 Twin Median")
        if f"{prefix}_fe" in npz:
            fe = npz[f"{prefix}_fe"]
            ax_l.fill_between(lam_in, fl - fe, fl + fe, color="#d73027", alpha=0.28, label=r"$\pm 1\sigma_{\mathrm{flux}}$ error")
        ax_l.set_ylim(0.25, max(1.45, float(np.nanpercentile(fl, 99.7)) + 0.15))
        ax_l.set_ylabel("Norm. Flux")
        ax_l.set_title(title.split("(")[0].strip(), loc="left", fontsize=9.6)
        ax_l.legend(loc="lower left", fontsize=7.8, ncol=2, frameon=True)

        ax_r.plot(lam_s, zemp, color=col, lw=0.85, label=r"N17 Matched $Z_{\mathrm{emp}}$")
        ax_r.axhline(8.5, color="#1b7837", ls="--", lw=1.0, label="G1 Threshold (+8.5)")
        ax_r.set_ylabel(r"Matched $Z_{\mathrm{emp}}$")
        ax_r.set_title(note, loc="left", fontsize=9.6)
        ax_r.legend(loc="upper right", fontsize=7.8, frameon=True)
        if r_i == 2:
            ax_l.set_xlabel("Vacuum Wavelength [nm]")
            ax_r.set_xlabel("Vacuum Wavelength [nm]")

    fig.suptitle("Spor N17 4x25,000 Megablock Homogeneity & Blind-Spot Signal Recovery Showcase", fontsize=12, fontweight="bold", y=0.985)
    fig.savefig(FIG17 / "figN17_03_megablock_consistency_and_showcase.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig4(stars17, npz, vet17):
    g1 = np.array([float(r["g1_max_z"]) for r in stars17])
    g2 = np.array([float(r["g2_comb_z"]) for r in stars17])

    fig = plt.figure(figsize=(14.6, 8.4))
    gs = fig.add_gridspec(2, 2, hspace=0.36, wspace=0.46)

    ax1 = fig.add_subplot(gs[0, 0])
    ax1.hist(g1, bins=65, range=(1.5, 13.0), color="#1b7837", alpha=0.55, label=f"G1 max Z (0 pass gates; max={g1.max():.2f})")
    ax1.hist(g2, bins=65, range=(1.5, 13.0), color="#08519c", alpha=0.55, label=f"G2 comb Z (0 >= 7.5; max={g2.max():.2f})")
    ax1.axvline(8.5, color="#1b7837", ls="--", lw=1.3, label="G1 / G2 Gates (8.5 / 7.5)")
    ax1.axvline(7.5, color="#08519c", ls=":", lw=1.3)
    ax1.set_yscale("log")
    ax1.set_xlabel(r"Per-Star Maximum Statistic $Z_{\mathrm{emp}}$")
    ax1.set_ylabel("Stars (log scale)")
    ax1.set_title("A. Emission & Comb Extremes (100,000 Stars)", pad=8)
    ax1.legend(loc="upper right", fontsize=7.8, frameon=True)

    ax2 = fig.add_subplot(gs[0, 1])
    dmap = vet17["disposition_counts"]
    labels = [
        "Photospheric N I / Fe I\n868.3 nm (B9/A)",
        "Gaussian Comb Noise Tail\n(Look-Elsewhere <7.5)",
        "Mira / LPV TiO-CN Band\n(V642 Per / HD 175305)",
        "Metal-Poor/Giant Phot.\nWing (852/865nm, fl<1)",
        "N I 868nm Wing Shoulder\n(HD 45105 A0V)",
    ]
    vals = [
        dmap["PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM"],
        dmap["GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD"],
        dmap["COOL_MIRA_LPV_OR_MOLECULAR_TIO_CN"],
        dmap["STELLAR_PHOTOSPHERIC_OR_VAR_WING_RESIDUAL"],
        dmap["PHOTOSPHERIC_NI_WING_SHOULDER_868NM"],
    ]
    y = np.arange(len(vals))
    ax2.barh(y, vals, color=["#7b3294", "#08519c", "#d95f02", "#1b7837", "#636363"], height=0.62)
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=8.2)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 6.2)
    ax2.set_xlabel("Audited Top-15 Sub-Gate Extreme Tails (Count)")
    ax2.set_title("B. Stage 3 Live Dispositions (100,000 Stars -> 0 ETI)", pad=8)
    for yi, v in zip(y, vals):
        ax2.text(v + 0.12, yi, f"{v}/15", va="center", fontweight="bold", fontsize=8.8)

    lam_full = np.linspace(846.0, 870.0, 2401)
    for gspec, sid, title, w_mark, w_lbl, col in [
        (gs[1, 0], "219057458247921536", "C. Top G1 Tail: Gaia 219057458247921536 (18.5 pc, SNR~333)", 865.09, "865.09 nm phot. Fe I trough (flux=0.976<1)", "#1b7837"),
        (gs[1, 1], "970353341187851008", "D. Top G3 Tail: HD 40626 (B9.5IV, Z=-22.11)", 868.27, "868.27 nm N I (868.03/868.34 nm)", "#7b3294"),
    ]:
        ax = fig.add_subplot(gspec)
        fl = npz[f"tail_{sid}_fl"]
        ax.plot(lam_full, fl, color="#222222", lw=0.75, label="Real Gaia DR3 RVS Spectrum")
        ax.axvline(w_mark, color=col, ls="--", lw=1.3, label=w_lbl)
        for c0 in (850.036, 854.444, 866.452):
            ax.axvline(c0, color="#aaaaaa", ls=":", lw=0.8)
        ax.set_xlim(847.0, 869.5)
        ax.set_xlabel("Vacuum Wavelength [nm]")
        ax.set_ylabel("Norm. Flux")
        ax.set_title(title, pad=8)
        ax.legend(loc="lower left", fontsize=7.9, frameon=True)

    fig.suptitle("Spor N17 Stage 3 Forensic Vetting: 0 Stage-2 Triggers Across 100,000 Stars & 15/15 Extreme Tails Resolved", fontsize=11.8, fontweight="bold", y=0.98)
    fig.savefig(FIG17 / "figN17_04_stage3_forensic_gallery_100k.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig5(s17, vet17, stars17):
    dist = np.array([fnum(r["dist_pc"]) for r in stars17])
    ptx = np.array([fnum(r["p_tx_10m_kw"]) for r in stars17])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.5), gridspec_kw={"wspace": 0.24})

    m = np.isfinite(dist) & np.isfinite(ptx) & (ptx > 0)
    ax1.hexbin(dist[m], ptx[m], xscale="log", yscale="log", gridsize=65, cmap="viridis", bins="log", mincnt=1)
    ax1.axhline(1e3, color="#d95f02", ls="--", lw=1.1, label="1 MW (10 m aperture)")
    ax1.axhline(1e6, color="#e7298a", ls=":", lw=1.1, label="1 GW (10 m aperture)")
    ax1.axvline(100.0, color="#222222", ls="-.", lw=0.95, label="100 pc (2,603 unified stars)")
    ax1.set_xlabel("Distance [pc] (Gaia DR3 Parallax)")
    ax1.set_ylabel(r"10 m Beamed 850 nm Threshold $P_{\mathrm{tx}}$ [kW]")
    ax1.set_title("A. Physical 850 nm Laser Sensitivity (100,000 New Stars)", pad=9)
    ax1.legend(loc="lower right", fontsize=8.0, frameon=True)
    ax1.text(0.03, 0.90, f"Median P_tx = {s17['median_p_tx_10m_kw']/1e6:.2f} GW\n1st pct = {s17['p_tx_10m_kw_quantiles'][0]:,.0f} kW",
             transform=ax1.transAxes, fontsize=8.2, bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.92))

    u_raw = vet17["bayesian_f95_bounds"]["unified_125k_raw"]["jeffreys_f95_pct"]
    u_eff = vet17["bayesian_f95_bounds"]["unified_125k_eff_mean"]["jeffreys_f95_pct"]
    campaigns = [
        ("Spor N11B\nHARPS (8)", 8, 20.75, 22.28, (18.0, 32.0)),
        ("Spor N12\nHARPS (32)", 32, 5.78, 6.06, (68.0, 11.8)),
        ("Spor N14\nHARPS (300)", 300, 0.6377, 0.6854, (450.0, 1.50)),
        ("Spor N7+N15\nTESS (2,058)", 2058, 0.0933, 0.1811, (650.0, 0.38)),
        ("Spor N8\nPulsars (2,501)", 2501, 0.0768, 0.0797, (7600.0, 0.092)),
        ("Spor N16\nGaia RVS (25k)", 25000, 0.00768, 0.00770, (10500.0, 0.024)),
        ("Spor N16+N17\nGaia RVS (125k)", 125000, u_raw, u_eff, (105000.0, 0.0066)),
    ]
    n_arr = np.geomspace(6, 200000, 250)
    f95_curve = (1.92073 / (n_arr + 0.5)) * 100.0
    ax2.plot(n_arr, f95_curve, color="#bbbbbb", ls="--", lw=1.2, label=r"Jeffreys Asymptotic $f_{95} \approx 1.92 / N$")
    ax2.scatter([c[1] for c in campaigns], [c[2] for c in campaigns], s=60, color="#1f78b4", zorder=4, label="Raw Milky Way Jeffreys f_95 [%]")
    ax2.scatter([c[1] for c in campaigns], [c[3] for c in campaigns], s=60, marker="D", color="#e31a1c", zorder=5, label="Completeness-Corrected Jeffreys f_95 [%]")
    ax2.axhline(0.01, color="#1b7837", ls="-.", lw=1.1, label="0.01% Milestone")
    ax2.axhline(0.002, color="#8e44ad", ls=":", lw=1.2, label="0.002% Threshold (1 in 50,000)")
    for lbl, n, r, e, xy_t in campaigns:
        vtxt = f"{e:.5f}%" if n == 125000 else f"{e:.4f}%" if n == 25000 else f"{e:.2f}%"
        ax2.annotate(
            f"{lbl}\n{vtxt}",
            xy=(n, e), xytext=xy_t, ha="center", va="center", fontsize=7.4,
            fontweight="bold" if n >= 25000 else "normal",
            arrowprops=dict(arrowstyle="-", color="#888888", lw=0.7),
        )
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlim(5, 280000)
    ax2.set_ylim(0.0009, 75.0)
    ax2.set_xlabel("Analyzed Milky Way Systems (N)")
    ax2.set_ylabel("95% Bayesian Upper Limit f_95 [%]")
    ax2.set_title("B. Bayesian Prevalence Scaling: Breaking 0.002% at 125,000 Stars", pad=9)
    ax2.legend(loc="lower left", fontsize=7.6, frameon=True)

    fig.suptitle("Spor N17 Physical Beamed Power Sensitivity & Sub-0.002% Milky Way Prevalence Constraint", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG17 / "figN17_05_125k_power_and_sub0002pct_f95.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig6(s17, vet17):
    pillars = [
        ("Spor N7+N15: TESS 20s + 2m\n(147.86M cadences, 0 ETI)", 2058, 0.1811),
        ("Spor N8: GC & ATNF Pulsars\n(2,501 MW + 222 Fermi, 0 ETI)", 2501, 0.0797),
        ("Spor N9: Gaia Dark Comp.\n(529 25-yr HGCA/PMa, 0 ETI)", 996, 0.2197),
        ("Spor N10: GBT ABACAD\n(36 raw .0002.h5, 0 ETI)", 6, 26.42),
        ("Spor N11A+N13: GBT Waterhole\n(198 cutouts / 2.74 TiB, 0 ETI)", 33, 6.549),
        ("Spor N11B+12+14: HARPS\n(2,784 spectra / 508 pl., 0 ETI)", 300, 0.6854),
        ("Spor R1+R2+N3: Rubin DDF\n(2,100 DDF LONO, 0 ETI)", 2100, 0.115),
        ("Spor N16+N17 (THIS WORK): Gaia RVS\n(300.13M px @ 846-870 nm, 0 ETI)", 125000, vet17["bayesian_f95_bounds"]["unified_125k_eff_mean"]["jeffreys_f95_pct"]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 6.0), sharey=True, gridspec_kw={"wspace": 0.10})
    y = np.arange(len(pillars))
    names = [p[0] for p in pillars]
    counts = [p[1] for p in pillars]
    f95s = [p[2] for p in pillars]
    cols = ["#4e79a7"] * 7 + ["#d62728"]

    ax1.barh(y, counts, color=cols, height=0.62)
    ax1.set_xscale("log")
    ax1.set_yticks(y)
    ax1.set_yticklabels(names, fontsize=8.4)
    ax1.invert_yaxis()
    ax1.set_xlim(3, 850000)
    ax1.set_xlabel("Milky Way Systems Analyzed (log scale)")
    ax1.set_title("A. Milky Way Blind-Spot Census: Star Sample Scale", pad=10)
    for yi, c in zip(y, counts):
        ax1.text(c * 1.22, yi, f"{c:,}", va="center", fontsize=8.5, fontweight="bold" if c == 125000 else "normal")

    ax2.barh(y, f95s, color=cols, height=0.62)
    ax2.set_xscale("log")
    ax2.set_xlim(0.0008, 150.0)
    ax2.axvline(0.002, color="#1b7837", ls="--", lw=1.2, label="0.002% Milestone (1 in 50,000)")
    ax2.set_xlabel("Completeness-Corrected Jeffreys 95% Limit [%] (Lower = Stronger)")
    ax2.set_title("B. 95% Prevalence Constraints Across All 8 Blind Spots", pad=10)
    ax2.legend(loc="lower right", fontsize=8.2, frameon=True)
    for yi, f in zip(y, f95s):
        ax2.text(f * 1.22, yi, f"{f:.5f}%" if f < 0.01 else f"{f:.2f}%", va="center", fontsize=8.4, fontweight="bold" if yi == 7 else "normal")

    fig.suptitle("Spor N17 Scales Milky Way Blind-Spot Census to 125,000 Gaia DR3 RVS Stars: 0 ETI Across >133,000 Systems", fontsize=11.8, fontweight="bold", y=0.98)
    fig.savefig(FIG17 / "figN17_06_milky_way_blindspot_synthesis_125k.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def main() -> int:
    FIG17.mkdir(parents=True, exist_ok=True)
    s17, vet17, stars17, stars16, tails17, npz = load_data()
    make_fig1(s17, stars17, stars16)
    make_fig2(s17)
    make_fig3(s17, npz)
    make_fig4(stars17, npz, vet17)
    make_fig5(s17, vet17, stars17)
    make_fig6(s17, vet17)
    print("Generated 6 PNGs in", FIG17)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
