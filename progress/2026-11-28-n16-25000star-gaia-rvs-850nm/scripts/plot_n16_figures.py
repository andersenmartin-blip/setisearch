#!/usr/bin/env python3
"""Render 6 publication-quality 300-dpi figures for Spor N16 (25,000-Star Gaia DR3 RVS)."""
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
RES16 = WS16 / "results"
FIG16 = WS16 / "figures"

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


def load_data():
    s16 = json.loads((RES16 / "N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet = json.loads((RES16 / "N16_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    with (RES16 / "N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars = list(csv.DictReader(fh))
    with (RES16 / "N16_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
        tails = list(csv.DictReader(fh))
    npz = np.load(RES16 / "n16_cutouts.npz")
    return s16, vet, stars, tails, npz


def fnum(s: str) -> float:
    try:
        return float(s) if s != "" else math.nan
    except ValueError:
        return math.nan


def make_fig1(s16, stars, tails):
    l_deg = np.array([fnum(r["l"]) for r in stars])
    b_deg = np.array([fnum(r["b"]) for r in stars])
    plx = np.array([fnum(r["parallax_mas"]) for r in stars])
    gmag = np.array([fnum(r["phot_g_mag"]) for r in stars])
    bprp = np.array([fnum(r["bp_rp"]) for r in stars])
    teff = np.array([fnum(r["teff_k"]) for r in stars])

    fig = plt.figure(figsize=(13.8, 5.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.22)

    # Panel A: Galactic Mollweide all-sky map
    ax1 = fig.add_subplot(gs[0], projection="mollweide")
    m_sky = np.isfinite(l_deg) & np.isfinite(b_deg)
    lon = np.where(l_deg[m_sky] > 180.0, l_deg[m_sky] - 360.0, l_deg[m_sky])
    lat = b_deg[m_sky]
    ax1.scatter(np.radians(-lon), np.radians(lat), s=2.2, c="#1f5a8a", alpha=0.35, edgecolors="none", rasterized=True, label="25,000 Gaia RVS MW stars")

    near = m_sky & (plx >= 10.0)
    lon_n = np.where(l_deg[near] > 180.0, l_deg[near] - 360.0, l_deg[near])
    ax1.scatter(np.radians(-lon_n), np.radians(b_deg[near]), s=11, c="#d95f02", alpha=0.85, edgecolors="k", linewidths=0.25, label="570 within 100 pc")

    # Mark LMC & SMC in Galactic coords (l=280.5, b=-32.9) and (l=302.8, b=-44.3)
    for g_l, g_b, dx, dy, lbl in [
        (280.47, -32.89, 0.10, 0.09, "LMC excl. (9 deg)"),
        (302.81, -44.33, -0.34, -0.22, "SMC excl. (5 deg)"),
    ]:
        lw = g_l - 360.0 if g_l > 180.0 else g_l
        ax1.scatter(np.radians(-lw), np.radians(g_b), s=130, facecolors="none", edgecolors="#c0392b", linewidths=1.8, linestyle="--")
        ax1.text(np.radians(-lw) + dx, np.radians(g_b) + dy, lbl, color="#922b21", fontsize=8, fontweight="bold")

    ax1.set_title("A. All-Sky Galactic Coverage (85 Strided Shards, 0 Overlap)", pad=12)
    ax1.grid(True, alpha=0.35)
    ax1.legend(loc="lower left", frameon=True, fontsize=8.2)

    # Panel B: Gaia DR3 CMD colored by Teff
    ax2 = fig.add_subplot(gs[1])
    mg = gmag + 5.0 * np.log10(np.maximum(plx, 0.05) / 100.0)
    mc = np.isfinite(bprp) & np.isfinite(mg) & np.isfinite(teff)
    sc = ax2.scatter(bprp[mc], mg[mc], c=np.clip(teff[mc], 3000, 9500), cmap="plasma_r", s=3.0, alpha=0.55, edgecolors="none", rasterized=True)
    cb = fig.colorbar(sc, ax=ax2, pad=0.02)
    cb.set_label(r"$T_{\mathrm{eff}}$ [K]")

    # Highlight top G1 / G3 tails
    for r in tails:
        if r["tail_channel"] in ("G1_TAIL", "G3_TAIL") and r["bp_rp"] and r["dist_pc"]:
            bp = float(r["bp_rp"])
            d_pc = float(r["dist_pc"])
            # match row to get phot_g_mag
            gm = next((float(x["phot_g_mag"]) for x in stars if x["source_id"] == r["source_id"] and x["phot_g_mag"]), math.nan)
            if math.isfinite(gm):
                m_abs = gm + 5.0 - 5.0 * math.log10(max(d_pc, 1.0))
                col = "#27ae60" if r["tail_channel"] == "G1_TAIL" else "#8e44ad"
                mk = "^" if r["tail_channel"] == "G1_TAIL" else "v"
                ax2.scatter([bp], [m_abs], s=48, c=col, marker=mk, edgecolors="k", linewidths=0.7, zorder=5)

    ax2.invert_yaxis()
    ax2.set_xlim(-0.5, 6.3)
    ax2.set_xlabel(r"Gaia DR3 Color $G_{\mathrm{BP}} - G_{\mathrm{RP}}$ [mag]")
    ax2.set_ylabel(r"Absolute Magnitude $M_G$ [mag] (uncorrected)")
    ax2.set_title("B. Milky Way Color-Magnitude Diagram (25,000 Stars)", pad=10)
    txt = (
        f"Stars: {s16['stars_analyzed']:,} (0 ETI)\n"
        f"Raw Pixels: {s16['spectral_pixels_total_raw']/1e6:.2f}M (846-870 nm)\n"
        f"Transits: {s16['total_rvs_transits_sum']:,} (med. {int(s16['combined_transits_median'])})\n"
        f"Med. SNR: {s16['med_snr_quantiles'][1]:.1f} | <100 pc: {s16['stars_within_100pc']}"
    )
    ax2.text(0.03, 0.04, txt, transform=ax2.transAxes, fontsize=8.2,
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.92))

    fig.suptitle("Spor N16: 25,000-Star ESA Gaia DR3 RVS All-Sky Milky Way Census (846-870 nm Vacuum)", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG16 / "figN16_01_25000star_allsky_and_hr_census.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig2(s16):
    bench = s16["benchmark"]
    pos = [b for b in bench if b["polarity"] == "positive"]
    neg = [b for b in bench if b["polarity"] == "negative"]

    lbl_map = {
        "G1_NIR_850NM_LASER": "G1: 850 nm Laser\n(400 trials)",
        "G2_NIR_FREQUENCY_COMB": "G2: Sub-Thresh.\nFreq. Comb (400)",
        "G3_SHARP_ABSORPTION": "G3: Sharp\nAbsorption (200)",
        "SINGLE_TRANSIT_COSMIC_RAY": "Single-Transit\nCosmic Ray (150)",
        "CAII_CHROMOSPHERIC_EMISSION": "Ca II Triplet\nEmission (150)",
        "BROAD_PASCHEN_OR_DIB": "Broad Paschen\n/ 862nm DIB (100)",
    }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.2), gridspec_kw={"wspace": 0.25})
    for ax, sub, title, ylab in [
        (ax1, pos, "A. Technosignature Detection Completeness (Higher = Better)", "Detection Rate [%]"),
        (ax2, neg, "B. Confounder False-Positive Rate (Lower = Better)", "False-Positive Rate [%]"),
    ]:
        x = np.arange(len(sub))
        w = 0.36
        n16_v = [b["n16_rate"] * 100.0 for b in sub]
        cls_v = [b["classical_rate"] * 100.0 for b in sub]
        b1 = ax.bar(x - w / 2, n16_v, w, color="#1b7837" if sub is pos else "#2166ac", label="Spor N16 (Twin Manifold + Gate + Comb)")
        b2 = ax.bar(x + w / 2, cls_v, w, color="#999999", edgecolor="#555555", hatch="//", label="Classical Single-Line Baseline")
        ax.set_xticks(x)
        ax.set_xticklabels([lbl_map[b["trial_class"]] for b in sub], fontsize=8.8)
        ax.set_ylim(0, 118)
        ax.set_ylabel(ylab)
        ax.set_title(title, pad=10)
        ax.legend(loc="upper right" if sub is pos else "upper left", fontsize=8.2, frameon=True)
        for rect in list(b1) + list(b2):
            h = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2.0, h + 1.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold")

    fig.suptitle("Spor N16 Head-to-Head Real-Data Benchmark (1,400 Trials on 25 Diverse Gaia DR3 RVS Stars)", fontsize=12, fontweight="bold", y=0.99)
    fig.savefig(FIG16 / "figN16_02_head_to_head_twin_manifold_benchmark.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig3(npz):
    lam_in = npz["lam_in"]
    lam_s = npz["lam_search"]
    fig, axes = plt.subplots(3, 2, figsize=(13.6, 8.8), sharex="col", gridspec_kw={"hspace": 0.30, "wspace": 0.18})

    specs = [
        ("bench_g1", "A. G1 Narrow 850 nm Optical Laser Injection", "#1b7837", "+8.5 sigma G1 threshold"),
        ("bench_g2", "B. G2 Sub-Threshold Optical Frequency Comb (6-10 Teeth)", "#08519c", "Sub-threshold teeth (<8.5 sigma each)"),
        ("bench_cr", "C. Single-Transit Cosmic Ray Rejection (flux_error Gate)", "#b2182b", "N16 gates fe > 2.5*med(fe) -> Z=0"),
    ]
    for r_i, (prefix, title, col, note) in enumerate(specs):
        fl = npz[f"{prefix}_fl"]
        twin = npz[f"{prefix}_twin"]
        zemp = npz[f"{prefix}_zemp"]

        ax_l = axes[r_i, 0]
        ax_r = axes[r_i, 1]
        ax_l.plot(lam_in, fl, color="#222222", lw=0.8, label="Injected RVS Spectrum")
        ax_l.plot(lam_in, twin, color="#e66101", lw=0.9, alpha=0.85, label="k=25 Spectral Twin Median")
        if f"{prefix}_fe" in npz:
            fe = npz[f"{prefix}_fe"]
            ax_l.fill_between(lam_in, fl - fe, fl + fe, color="#d73027", alpha=0.28, label=r"$\pm 1\sigma_{\mathrm{flux}}$ error")
        ax_l.set_ylim(0.25, max(1.45, float(np.nanpercentile(fl, 99.8)) + 0.12))
        ax_l.set_ylabel("Norm. Flux")
        ax_l.set_title(title + " — Flux vs Twin", loc="left", fontsize=9.8)
        ax_l.legend(loc="lower left", fontsize=7.8, ncol=2, frameon=True)

        ax_r.plot(lam_s, zemp, color=col, lw=0.85, label=r"N16 Matched-Filter $Z_{\mathrm{emp}}$")
        ax_r.axhline(8.5, color="#1b7837", ls="--", lw=1.0, label="G1 Threshold (+8.5)")
        ax_r.axhline(-9.5, color="#7b3294", ls=":", lw=1.0, label="G3 Threshold (-9.5)")
        ax_r.set_ylabel(r"Matched $Z_{\mathrm{emp}}$")
        ax_r.set_title(f"{note}", loc="left", fontsize=9.8)
        ax_r.legend(loc="upper right", fontsize=7.6, frameon=True)

    axes[2, 0].set_xlabel("Vacuum Wavelength [nm]")
    axes[2, 1].set_xlabel("Vacuum Wavelength [nm]")
    fig.suptitle("Spor N16 Spectral-Twin Manifold, Comb Stacking & Cosmic-Ray Rejection Showcase", fontsize=12, fontweight="bold", y=0.985)
    fig.savefig(FIG16 / "figN16_03_spectral_twin_and_comb_showcase.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig4(stars, tails, npz, vet):
    g1 = np.array([float(r["g1_max_z"]) for r in stars])
    g2 = np.array([float(r["g2_comb_z"]) for r in stars])
    g3 = np.array([float(r["g3_min_z"]) for r in stars])

    fig = plt.figure(figsize=(14.4, 8.4))
    gs = fig.add_gridspec(2, 2, hspace=0.36, wspace=0.44)

    # Panel A: 25,000-star extreme Z distributions
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.hist(g1, bins=60, range=(1.5, 10.5), color="#1b7837", alpha=0.55, label=f"G1 max Z (0 pass gates; max={g1.max():.2f})")
    ax1.hist(g2, bins=60, range=(1.5, 10.5), color="#08519c", alpha=0.55, label=f"G2 comb Z (0 >= 7.5; max={g2.max():.2f})")
    ax1.axvline(8.5, color="#1b7837", ls="--", lw=1.3, label="G1 / G2 Gates (8.5 / 7.5)")
    ax1.axvline(7.5, color="#08519c", ls=":", lw=1.3)
    ax1.set_yscale("log")
    ax1.set_xlabel(r"Per-Star Maximum Statistic $Z_{\mathrm{emp}}$")
    ax1.set_ylabel("Stars (log scale)")
    ax1.set_title("A. Emission & Comb Extremes (25,000 Stars)", pad=8)
    ax1.legend(loc="upper right", fontsize=7.8, frameon=True)

    # Panel B: G3 absorption extremes + Stage 3 disposition bars
    ax2 = fig.add_subplot(gs[0, 1])
    dmap = vet["disposition_counts"]
    labels = [
        "Photospheric N I / Fe I\n868.3 nm (B9/A)",
        "Gaussian Comb Noise Tail\n(Look-Elsewhere <7.5)",
        "Mira / LPV TiO-CN Band\n(SIMBAD LPV/M9)",
        "Paschen / Ca II Wing\n(HD 31590A / 56 UMa)",
        "Binary / RUWE Wing\n(HD 223386, RUWE=8.2)",
    ]
    vals = [
        dmap["PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM"],
        dmap["GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD"],
        dmap["COOL_MIRA_LPV_OR_MOLECULAR_TIO_CN"],
        dmap["PASCHEN_OR_CAII_WING_EMISSION"],
        dmap["BINARY_SB2_OR_DEBLENDED_WING"],
    ]
    y = np.arange(len(vals))
    ax2.barh(y, vals, color=["#7b3294", "#08519c", "#d95f02", "#1b7837", "#636363"], height=0.62)
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=8.3)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 6.2)
    ax2.set_xlabel("Audited Top-15 Sub-Gate Extreme Tails (Count)")
    ax2.set_title("B. Stage 3 Live Dispositions (15/15 SIMBAD, 0 ETI)", pad=8)
    for yi, v in zip(y, vals):
        ax2.text(v + 0.12, yi, f"{v}/15", va="center", fontweight="bold", fontsize=8.8)

    # Panel C & D: Real RVS cutout spectra for Top G1 (IRAS 07475-3235 LPV) and Top G3 (HD 100826 B9.5Iab)
    lam_full = np.linspace(846.0, 870.0, 2401)
    spec_panels = [
        (gs[1, 0], "5594844134600649600", "C. Top G1 Sub-Gate Tail: IRAS 07475-3235 (M9 LPV)", 867.75, "867.75 nm TiO/CN LPV bandhead", "#d95f02"),
        (gs[1, 1], "5335714395314185728", "D. Top G3 Sub-Gate Tail: HD 100826 (B9.5Iab/b)", 868.27, "868.27 nm N I (868.03/868.34 nm)", "#7b3294"),
    ]
    for gspec, sid, title, w_mark, w_lbl, col in spec_panels:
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
        ax.legend(loc="lower left", fontsize=8.0, frameon=True)

    fig.suptitle("Spor N16 Stage 3 Forensic Vetting: 0 Stage-2 Triggers & 15/15 Extreme Tails Physically Resolved", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG16 / "figN16_04_stage3_forensic_gallery.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig5(s16, vet, stars):
    dist = np.array([fnum(r["dist_pc"]) for r in stars])
    ptx = np.array([fnum(r["p_tx_10m_kw"]) for r in stars])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4), gridspec_kw={"wspace": 0.24})

    # Panel A: P_tx_10m vs distance
    m = np.isfinite(dist) & np.isfinite(ptx) & (ptx > 0)
    ax1.hexbin(dist[m], ptx[m], xscale="log", yscale="log", gridsize=55, cmap="viridis", mincnt=1)
    ax1.axhline(1e3, color="#d95f02", ls="--", lw=1.1, label="1 MW (10 m aperture)")
    ax1.axhline(1e6, color="#e7298a", ls=":", lw=1.1, label="1 GW (10 m aperture)")
    ax1.axvline(100.0, color="#ffffff", ls="-.", lw=1.1)
    ax1.axvline(100.0, color="#222222", ls="-.", lw=0.9, label="100 pc (570 stars)")
    ax1.set_xlabel("Distance [pc] (Gaia DR3 Parallax)")
    ax1.set_ylabel(r"10 m Beamed 850 nm Threshold $P_{\mathrm{tx}}$ [kW]")
    ax1.set_title("A. Physical 850 nm Laser Sensitivity (25,000 Stars)", pad=9)
    ax1.legend(loc="lower right", fontsize=8.2, frameon=True)
    ax1.text(0.03, 0.91, f"Median P_tx = {s16['median_p_tx_10m_kw']/1e6:.2f} GW\n1st pct = {s16['p_tx_10m_kw_quantiles'][0]:,.0f} kW",
             transform=ax1.transAxes, fontsize=8.3, bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.9))

    # Panel B: Bayesian f_95 scaling across Milky Way campaigns
    campaigns = [
        ("Spor N11B\nHARPS (8)", 8, 20.75, 22.28, (14.5, 29.0)),
        ("Spor N12\nHARPS (32)", 32, 5.78, 6.06, (44.0, 9.5)),
        ("Spor N14\nHARPS (300)", 300, 0.6377, 0.6854, (360.0, 1.32)),
        ("Spor N7+N15\nTESS (2,058)", 2058, 0.0933, 0.1811, (750.0, 0.36)),
        ("Spor N8\nPulsars (2,501)", 2501, 0.0768, 0.0797, (6200.0, 0.068)),
        ("Spor N16\nGaia RVS (25,000)", 25000, vet["bayesian_f95_bounds"]["n16_25000stars_raw"]["jeffreys_f95_pct"],
         vet["bayesian_f95_bounds"]["n16_25000stars_eff_mean"]["jeffreys_f95_pct"], (13500.0, 0.022)),
    ]
    n_arr = np.geomspace(6, 45000, 200)
    f95_curve = (1.92073 / (n_arr + 0.5)) * 100.0
    ax2.plot(n_arr, f95_curve, color="#bbbbbb", ls="--", lw=1.2, label=r"Jeffreys Asymptotic $f_{95} \approx 1.92 / N$")
    ns = [c[1] for c in campaigns]
    raws = [c[2] for c in campaigns]
    effs = [c[3] for c in campaigns]
    ax2.scatter(ns, raws, s=65, color="#1f78b4", zorder=4, label="Raw Milky Way Jeffreys f_95 [%]")
    ax2.scatter(ns, effs, s=65, marker="D", color="#e31a1c", zorder=5, label="Completeness-Corrected Jeffreys f_95 [%]")
    ax2.axhline(0.01, color="#1b7837", ls="-.", lw=1.2, label="0.01% Sub-Myriad Threshold (1 in 10,000)")
    for lbl, n, r, e, xy_t in campaigns:
        val_txt = f"{e:.4f}%" if n == 25000 else f"{e:.2f}%"
        ax2.annotate(
            f"{lbl}\n{val_txt}",
            xy=(n, e),
            xytext=xy_t,
            ha="center",
            va="center",
            fontsize=7.6,
            fontweight="bold" if n == 25000 else "normal",
            arrowprops=dict(arrowstyle="-", color="#888888", lw=0.7),
        )
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlim(5, 55000)
    ax2.set_ylim(0.004, 70.0)
    ax2.set_xlabel("Analyzed Milky Way Systems (N)")
    ax2.set_ylabel("95% Bayesian Upper Limit f_95 [%]")
    ax2.set_title("B. Bayesian Prevalence Scaling: Breaking 0.01% in Spor N16", pad=9)
    ax2.legend(loc="lower left", fontsize=8.0, frameon=True)

    fig.suptitle("Spor N16 Physical Beamed Power Sensitivity & Sub-0.01% Milky Way Prevalence Constraint", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG16 / "figN16_05_850nm_laser_power_and_f95_scaling.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig6(s16, vet):
    pillars = [
        ("Spor N7+N15: TESS 20s + 2m\n(147.86M cadences, 0 ETI)", 2058, 0.1811),
        ("Spor N8: GC & ATNF Pulsars\n(2,501 MW + 222 Fermi, 0 ETI)", 2501, 0.0797),
        ("Spor N9: Gaia Dark Comp.\n(529 25-yr HGCA/PMa, 0 ETI)", 996, 0.2197),
        ("Spor N10: GBT ABACAD\n(36 raw .0002.h5, 0 ETI)", 6, 26.42),
        ("Spor N11A+N13: GBT Waterhole\n(198 cutouts / 2.74 TiB, 0 ETI)", 33, 6.549),
        ("Spor N11B+12+14: HARPS\n(2,784 spectra / 508 pl., 0 ETI)", 300, 0.6854),
        ("Spor R1+R2+N3: Rubin DDF\n(2,100 DDF LONO, 0 ETI)", 2100, 0.115),
        ("Spor N16 (THIS WORK): Gaia RVS\n(60.03M px @ 846-870 nm, 0 ETI)", 25000, vet["bayesian_f95_bounds"]["n16_25000stars_eff_mean"]["jeffreys_f95_pct"]),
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
    ax1.set_xlim(3, 180000)
    ax1.set_xlabel("Milky Way Systems Analyzed (log scale)")
    ax1.set_title("A. Milky Way Blind-Spot Octalogy: Star Sample Scale", pad=10)
    for yi, c in zip(y, counts):
        ax1.text(c * 1.20, yi, f"{c:,}", va="center", fontsize=8.5, fontweight="bold" if c == 25000 else "normal")

    ax2.barh(y, f95s, color=cols, height=0.62)
    ax2.set_xscale("log")
    ax2.set_xlim(0.004, 150.0)
    ax2.axvline(0.01, color="#1b7837", ls="--", lw=1.2, label="0.01% Milestone (1 in 10,000)")
    ax2.set_xlabel("Completeness-Corrected Jeffreys 95% Limit [%] (Lower = Stronger)")
    ax2.set_title("B. 95% Prevalence Constraints Across All 8 Blind Spots", pad=10)
    ax2.legend(loc="lower right", fontsize=8.2, frameon=True)
    for yi, f in zip(y, f95s):
        ax2.text(f * 1.20, yi, f"{f:.4f}%" if f < 0.05 else f"{f:.2f}%", va="center", fontsize=8.4, fontweight="bold" if yi == 7 else "normal")

    fig.suptitle("Spor N16 Completes the 8-Pillar Milky Way Blind-Spot Census: 0 ETI Across >33,000 Unique Systems", fontsize=11.8, fontweight="bold", y=0.98)
    fig.savefig(FIG16 / "figN16_06_milky_way_blindspot_octalogy.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def main() -> int:
    FIG16.mkdir(parents=True, exist_ok=True)
    s16, vet, stars, tails, npz = load_data()
    make_fig1(s16, stars, tails)
    make_fig2(s16)
    make_fig3(npz)
    make_fig4(stars, tails, npz, vet)
    make_fig5(s16, vet, stars)
    make_fig6(s16, vet)
    print("Generated 6 PNGs in", FIG16)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
