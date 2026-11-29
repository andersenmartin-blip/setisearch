#!/usr/bin/env python3
"""
Spor N18 Figure Generator: Produces 6 publication-grade 300-dpi PNG figures
for the 25,000-star DESI DR1 full-optical (365-975 nm) SETI search.
"""

import csv
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

WS18 = "/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
RES18 = os.path.join(WS18, "results")
FIG18 = os.path.join(WS18, "figures")
os.makedirs(FIG18, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "legend.fontsize": 8.5,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_stars():
    rows = list(csv.DictReader(open(os.path.join(RES18, "N18_STAR_SUMMARY.csv"), encoding="utf-8")))
    ra = np.array([float(r["ra"]) for r in rows])
    dec = np.array([float(r["dec"]) for r in rows])
    dist = np.array([float(r["dist_pc"]) for r in rows])
    gmag = np.array([float(r["g_mag"]) if r["g_mag"] != "" else np.nan for r in rows])
    bprp = np.array([float(r["bp_rp"]) if r["bp_rp"] != "" else np.nan for r in rows])
    nexp = np.array([int(r["coadd_numexp"]) for r in rows])
    snr_b = np.array([float(r["med_snr_b"]) for r in rows])
    snr_r = np.array([float(r["med_snr_r"]) for r in rows])
    snr_z = np.array([float(r["med_snr_z"]) for r in rows])
    snr_all = np.array([float(r["med_snr_all"]) for r in rows])
    nvalid = np.array([int(r["n_valid_px"]) for r in rows])
    ptx = np.array([float(r["p_tx_min_kw"]) for r in rows])
    d1z = np.array([float(r["d1_z"]) for r in rows])
    d2z = np.array([float(r["d2_comb_z"]) for r in rows])
    d3z = np.array([float(r["d3_z"]) for r in rows])
    sub = np.array([r["subtype"] for r in rows])
    return locals()


def fig01_footprint_demographics(st, summary):
    fig = plt.figure(figsize=(15.5, 9.8))
    fig.suptitle("Spor N18: All-Sky Footprint & Stellar Demographics (25,000 DESI DR1 Milky Way Stars)", fontsize=14, fontweight="bold", y=0.98)

    # 1. Mollweide sky footprint
    ax1 = fig.add_subplot(221, projection="mollweide")
    ra_wrap = np.deg2rad(((180.0 - st["ra"]) + 180.0) % 360.0 - 180.0)
    dec_rad = np.deg2rad(st["dec"])
    sc = ax1.scatter(ra_wrap, dec_rad, c=np.log10(np.clip(st["dist"], 10.0, 20000.0)), s=1.8, cmap="viridis", alpha=0.65, rasterized=True)
    # Galactic equator b=0 curve in ICRS approx
    l_deg = np.linspace(0, 360, 720)
    ra_np, dec_np = math.radians(192.85948), math.radians(27.12825)
    l_ncp = math.radians(122.93192)
    ra_g, dec_g = [], []
    for ld in l_deg:
        lr = math.radians(ld)
        sd = math.cos(dec_np) * math.sin(lr - l_ncp)
        d = math.asin(max(-1, min(1, sd)))
        y = math.cos(lr - l_ncp)
        x = math.sin(dec_np) * math.sin(lr - l_ncp)
        a = (ra_np + math.atan2(y, x)) % (2 * math.pi)
        ra_g.append(((180.0 - math.degrees(a)) + 180.0) % 360.0 - 180.0)
        dec_g.append(math.degrees(d))
    ax1.scatter(np.deg2rad(ra_g), np.deg2rad(dec_g), s=2.2, color="crimson", alpha=0.5, label="Galactic Plane (b=0°)")
    ax1.set_title("ICRS All-Sky Footprint (122 DESI HEALPix Pixels)", pad=12)
    ax1.grid(True, alpha=0.35)
    cb = plt.colorbar(sc, ax=ax1, orientation="horizontal", pad=0.08, fraction=0.05)
    cb.set_label(r"$\log_{10}(\mathrm{Distance\ [pc]})$")
    ax1.legend(loc="lower right", markerscale=3, framealpha=0.9)

    # 2. Distance distribution
    ax2 = fig.add_subplot(222)
    d_clip = np.clip(st["dist"], 10.0, 12000.0)
    ax2.hist(d_clip, bins=60, color="#2b6cb0", alpha=0.82, edgecolor="white", linewidth=0.4)
    dem = summary["sample_demographics"]
    ax2.axvline(100.0, color="#c53030", linestyle="--", lw=1.4, label=f"< 100 pc: {dem['stars_lt_100pc']} stars")
    ax2.axvline(200.0, color="#dd6b20", linestyle="-.", lw=1.4, label=f"< 200 pc: {dem['stars_lt_200pc']} stars")
    ax2.axvline(dem["dist_pc_quantiles"][1], color="#1a202c", linestyle="-", lw=1.6, label=f"Median: {dem['dist_pc_quantiles'][1]:.0f} pc")
    ax2.set_xlabel("Gaia DR3 Parallax Distance (1000 / parallax) [pc]")
    ax2.set_ylabel("Number of Stars")
    ax2.set_title("Heliocentric Distance Distribution (Capped at 12 kpc)")
    ax2.legend(framealpha=0.92)

    # 3. Color-Magnitude Diagram
    ax3 = fig.add_subplot(223)
    m_cmd = np.isfinite(st["bprp"]) & np.isfinite(st["gmag"])
    hb = ax3.hexbin(st["bprp"][m_cmd], st["gmag"][m_cmd], gridsize=55, cmap="magma", mincnt=1, bins="log")
    ax3.invert_yaxis()
    ax3.set_xlabel(r"Gaia $G_{\mathrm{BP}} - G_{\mathrm{RP}}$ [mag]")
    ax3.set_ylabel(r"Gaia $G$ [mag]")
    ax3.set_title("Gaia Color-Magnitude Distribution of Selected MW Targets")
    cb3 = plt.colorbar(hb, ax=ax3)
    cb3.set_label(r"$\log_{10}(\mathrm{Counts})$")
    ax3.text(0.03, 0.06, f"Median G = {np.nanmedian(st['gmag']):.2f} mag\nMedian BP-RP = {np.nanmedian(st['bprp']):.2f}", transform=ax3.transAxes,
             fontsize=9, bbox=dict(boxstyle="round,pad=0.35", facecolor="white", alpha=0.88))

    # 4. SNR across B, R, Z
    ax4 = fig.add_subplot(224)
    bins = np.linspace(0, 220, 56)
    ax4.hist(np.clip(st["snr_b"], 0, 220), bins=bins, histtype="step", lw=2.0, color="#2b6cb0", label=f"B arm (365-575 nm), med={np.median(st['snr_b']):.1f}")
    ax4.hist(np.clip(st["snr_r"], 0, 220), bins=bins, histtype="step", lw=2.0, color="#2f855a", label=f"R arm (580-751 nm), med={np.median(st['snr_r']):.1f}")
    ax4.hist(np.clip(st["snr_z"], 0, 220), bins=bins, histtype="step", lw=2.0, color="#c53030", label=f"Z arm (771-975 nm), med={np.median(st['snr_z']):.1f}")
    ax4.axvline(dem["med_snr_quantiles"][1], color="black", linestyle=":", lw=1.5, label=f"Combined median SNR = {dem['med_snr_quantiles'][1]:.1f}")
    ax4.set_xlabel("Median Signal-to-Noise Ratio per Arm (Capped at 220)")
    ax4.set_ylabel("Number of Stars")
    ax4.set_title("DESI DR1 Spectral SNR Across Full B + R + Z Optical Range")
    ax4.legend(framealpha=0.92)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = os.path.join(FIG18, "figN18_01_allsky_footprint_and_demographics.png")
    fig.savefig(out, dpi=300)
    plt.close(fig)


def fig02_range_telemetry_sky_veto(st, summary):
    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.2))
    fig.suptitle("Spor N18: HTTP-Range Streaming Telemetry, Multi-Exposure Depth & Observer-Frame Sky Veto", fontsize=13.5, fontweight="bold", y=0.99)

    # 1. Range savings
    rt = summary["range_telemetry"]
    dl_gb = rt["coadd_bytes_downloaded"] / 1e9
    full_gb = rt["coadd_bytes_full_equivalent"] / 1e9
    sav = rt["coadd_range_savings_factor"]
    bars = axes[0].bar(["4-Call HTTP Range\n(Downloaded)", "Full DESI Coadds\n(Equivalent)"], [dl_gb, full_gb], color=["#2b6cb0", "#a0aec0"], width=0.52, edgecolor="#1a202c")
    for b, val in zip(bars, [dl_gb, full_gb]):
        axes[0].text(b.get_x() + b.get_width() / 2, val + 0.45, f"{val:.3f} GB", ha="center", va="bottom", fontweight="bold")
    axes[0].set_ylim(0, full_gb * 1.18)
    axes[0].set_ylabel("Data Volume [GB]")
    axes[0].set_title(f"4-Call Range FITS Reader ({sav:.2f}x Bandwidth Reduction)")
    axes[0].text(0.05, 0.78, f"Skipped 100% of unused\nB/R/Z_RESOLUTION HDUs\n({rt['total_http_calls']} HTTP calls total;\n0 bulk FITS saved to disk)",
                 transform=axes[0].transAxes, fontsize=8.8, bbox=dict(boxstyle="round,pad=0.35", facecolor="white", alpha=0.9))

    # 2. COADD_NUMEXP >= 3 distribution
    u_exp, c_exp = np.unique(st["nexp"], return_counts=True)
    # group >=8 into 8+
    labels, counts = [], []
    plus8 = 0
    for u, c in zip(u_exp, c_exp):
        if u <= 7:
            labels.append(str(u))
            counts.append(int(c))
        else:
            plus8 += int(c)
    if plus8 > 0:
        labels.append("8+")
        counts.append(plus8)
    b2 = axes[1].bar(labels, counts, color="#2f855a", alpha=0.86, edgecolor="#1a202c")
    for b, val in zip(b2, counts):
        axes[1].text(b.get_x() + b.get_width() / 2, val + 180, f"{val}", ha="center", va="bottom", fontsize=8.5)
    axes[1].set_ylim(0, max(counts) * 1.15)
    axes[1].set_xlabel("DESI COADD_NUMEXP (Enforced >= 3 Exposures)")
    axes[1].set_ylabel("Number of Stars")
    axes[1].set_title("Multi-Exposure Hygiene Across 25,000 Stars")

    # 3. Valid pixel coverage & sky coincidence
    cov_pct = st["nvalid"] / 7626.0 * 100.0
    axes[2].hist(cov_pct, bins=35, color="#805ad5", alpha=0.84, edgecolor="white")
    axes[2].axvline(np.median(cov_pct), color="black", linestyle="--", lw=1.6, label=f"Median active coverage: {np.median(cov_pct):.1f}%")
    axes[2].axvline(72.12, color="#c53030", linestyle=":", lw=1.5, label="Hygiene floor (5,500 px = 72.1%)")
    axes[2].set_xlabel("Valid Rest-Frame Pixels per Star [%] (out of 7,626)")
    axes[2].set_ylabel("Number of Stars")
    axes[2].set_title(f"Active Optical Band (Sky Coinc Veto = {rt['sky_coincidence_mean_masked_frac']*100:.2f}%)")
    axes[2].legend(loc="upper left", framealpha=0.92)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(FIG18, "figN18_02_range_telemetry_and_sky_veto.png")
    fig.savefig(out, dpi=300)
    plt.close(fig)


def fig03_channels_and_cr_veto(st, vetting):
    fig, axes = plt.subplots(2, 2, figsize=(15.2, 9.8))
    fig.suptitle("Spor N18: Detection Channel Distributions (25,000 Stars) & Stage 3 cframe CR Veto", fontsize=13.5, fontweight="bold", y=0.98)

    # 1. D1
    axes[0, 0].hist(np.clip(st["d1z"], 0, 45), bins=60, log=True, color="#2b6cb0", alpha=0.84, edgecolor="white", linewidth=0.3)
    axes[0, 0].axvline(14.0, color="#c53030", linestyle="--", lw=1.8, label="D1 Gate (Z >= 14.0): 602 events")
    axes[0, 0].set_xlabel("D1 Peak Laser Emission Score Z")
    axes[0, 0].set_ylabel("Stars (log scale)")
    axes[0, 0].set_title("Channel D1: Unresolved Optical/NIR Laser Emission")
    axes[0, 0].legend(framealpha=0.92)

    # 2. D2
    axes[0, 1].hist(np.clip(st["d2z"], -4, 12), bins=60, log=True, color="#2f855a", alpha=0.84, edgecolor="white", linewidth=0.3)
    axes[0, 1].axvline(7.5, color="#c53030", linestyle="--", lw=1.8, label="D2 Gate (comb_z >= 7.5): 6 events")
    axes[0, 1].set_xlabel("D2 Multi-Arm Optical Comb Z-Score")
    axes[0, 1].set_ylabel("Stars (log scale)")
    axes[0, 1].set_title("Channel D2: Wideband Multi-Arm Fabry-Perot Comb")
    axes[0, 1].legend(framealpha=0.92)

    # 3. D3
    axes[1, 0].hist(np.clip(st["d3z"], -45, 0), bins=60, log=True, color="#b7791f", alpha=0.84, edgecolor="white", linewidth=0.3)
    axes[1, 0].axvline(-11.0, color="#c53030", linestyle="--", lw=1.8, label="D3 Gate (Z <= -11.0): 3,575 events")
    axes[1, 0].set_xlabel("D3 Peak Absorption Z-Score (Capped at -45)")
    axes[1, 0].set_ylabel("Stars (log scale)")
    axes[1, 0].set_title("Channel D3: Sharp Optical/NIR Absorption (3,525 NIST Lines)")
    axes[1, 0].legend(loc="upper left", framealpha=0.92)

    # 4. Stage 3 cframe scatter max_exp_z vs second_exp_z
    cfr = vetting["cframe_vetted_summary"]
    pers_map = {(p["targetid"], p["channel"]): p["final_class"] for p in vetting["persistent_details"]}

    cr_x, cr_y = [], []
    gal_x, gal_y = [], []
    ast_x, ast_y = [], []
    for c in cfr:
        mx = float(c["max_exp_z"])
        sc = float(c["second_exp_z"])
        if "SINGLE_EXPOSURE" in c["verdict"] or "NON_PERSISTENT" in c["verdict"]:
            cr_x.append(mx)
            cr_y.append(sc)
        else:
            fc = pers_map.get((c["targetid"], c["channel"]), "")
            if "BLENDED_BG_GALAXY" in fc:
                gal_x.append(mx)
                gal_y.append(sc)
            else:
                ast_x.append(mx)
                ast_y.append(sc)

    axes[1, 1].axhspan(-10, 3.5, color="#edf2f7", alpha=0.9, label="Single-exposure CR veto zone (2nd exp < 3.5)")
    axes[1, 1].axhline(3.5, color="#c53030", linestyle="--", lw=1.5)
    axes[1, 1].scatter(cr_x, cr_y, s=16, alpha=0.65, color="#718096", label=f"Vetoed CRs / Non-persistent ({len(cr_x)+len(cr_x)*0})")
    axes[1, 1].scatter(ast_x, ast_y, s=36, color="#3182ce", marker="^", edgecolor="black", linewidth=0.5, label=f"Persistent sky/mask/stellar ({len(ast_x)})")
    axes[1, 1].scatter(gal_x, gal_y, s=75, color="#e53e3e", marker="*", edgecolor="black", linewidth=0.6, zorder=5, label=f"Blended 1.5\" Fiber BG Galaxies ({len(gal_x)})")
    axes[1, 1].set_xlim(-2, 46)
    axes[1, 1].set_ylim(-6, 36)
    axes[1, 1].set_xlabel(r"Strongest Single-Exposure $Z_{\max}$")
    axes[1, 1].set_ylabel(r"Second-Strongest Exposure $Z_{2\mathrm{nd}}$")
    axes[1, 1].set_title(f"Stage 3 Multi-Exposure Persistence ({len(cfr)} Forwarded Triggers)")
    axes[1, 1].legend(loc="upper left", fontsize=8.0, framealpha=0.92)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = os.path.join(FIG18, "figN18_03_channel_distributions_and_cr_veto.png")
    fig.savefig(out, dpi=300)
    plt.close(fig)


def fig04_completeness_and_laser_power(st, summary):
    fig, axes = plt.subplots(1, 2, figsize=(14.6, 5.6))
    fig.suptitle("Spor N18: 1,500-Trial Real-Data Completeness & 10m Transmitter Laser Power Sensitivity", fontsize=13.5, fontweight="bold", y=0.98)

    # 1. Benchmark curves with 1-sigma binomial errors
    for curve, lbl, col, mk in [
        (summary["benchmark"]["d1_curve"], "D1 Optical Laser (750 trials)", "#2b6cb0", "o"),
        (summary["benchmark"]["d2_curve"], "D2 Multi-Arm Comb (750 trials)", "#2f855a", "s"),
    ]:
        snrs = np.array([c["med_inj_snr"] for c in curve])
        comp = np.array([c["completeness"] * 100.0 for c in curve])
        n_tr = np.array([c["n_trials"] for c in curve])
        p = comp / 100.0
        err = np.sqrt(np.maximum(p * (1 - p), 1e-4) / n_tr) * 100.0
        axes[0].errorbar(snrs, comp, yerr=err, marker=mk, lw=2.0, capsize=4, color=col, label=lbl)

    axes[0].axhline(50.0, color="gray", linestyle=":", lw=1.2)
    axes[0].axhline(80.0, color="gray", linestyle="--", lw=1.2)
    axes[0].set_xlabel("Median Injected Peak SNR")
    axes[0].set_ylabel("Recovery Completeness [%]")
    axes[0].set_ylim(-5, 102)
    axes[0].set_title("End-to-End Injection Recovery inside 5 x 5,000 Manifolds")
    axes[0].legend(framealpha=0.92)

    # 2. P_tx_min vs distance
    d_clip = np.clip(st["dist"], 15.0, 25000.0)
    p_mw = st["ptx"] / 1e3  # MW
    hb = axes[1].hexbin(d_clip, p_mw, xscale="log", yscale="log", gridsize=55, cmap="viridis", mincnt=1, bins="log")
    dem = summary["sample_demographics"]
    q_kw = dem["p_tx_min_kw_quantiles"]
    axes[1].axhline(0.1, color="#e53e3e", linestyle="--", lw=1.3, label="100 kW (0.1 MW)")
    axes[1].axhline(1.0, color="#dd6b20", linestyle="-.", lw=1.3, label="1 MW")
    axes[1].axhline(10.0, color="#1a202c", linestyle=":", lw=1.3, label="10 MW")
    axes[1].set_xlabel("Gaia DR3 Distance [pc]")
    axes[1].set_ylabel(r"Min Detectable 10 m Beamed 650 nm Laser $P_{\mathrm{tx}}$ [MW]")
    axes[1].set_title(f"Beamed Laser Thresholds (Med = {q_kw[1]/1e3:.2f} MW; 5% = {q_kw[0]:.0f} kW)")
    cb = plt.colorbar(hb, ax=axes[1])
    cb.set_label(r"$\log_{10}(\mathrm{Stars})$")
    axes[1].legend(loc="lower right", framealpha=0.92)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(FIG18, "figN18_04_injection_completeness_and_laser_power.png")
    fig.savefig(out, dpi=300)
    plt.close(fig)


def fig05_spectral_atlas(examples):
    fig, axes = plt.subplots(2, 3, figsize=(16.5, 9.5))
    fig.suptitle("Spor N18 Forensic Spectral Atlas: Stage 3 Single-Exposure CR Vetoes & Verified Astrophysical Identifications", fontsize=13.5, fontweight="bold", y=0.98)

    # Top row: 3 dramatic single-exposure CR vetoes from n18_exposure_veto_examples.json
    picks = [examples[0], examples[2], examples[5]] if len(examples) >= 6 else examples[:3]
    colors = ["#e53e3e", "#2b6cb0", "#2f855a", "#805ad5"]
    for idx, (ax, ex) in enumerate(zip(axes[0], picks)):
        w = np.array(ex["wave_obs"])
        for k, (fl, eid, ng, ez) in enumerate(zip(ex["fluxes"], ex["expids"], ex["nights"], ex["exp_z_scores"])):
            lw = 2.0 if ez == max(ex["exp_z_scores"]) else 1.2
            ax.plot(w, fl, color=colors[k % 4], lw=lw, alpha=0.9, label=f"exp {eid} ({ng}): Z={ez:.1f}")
        ax.axvline(ex["lam_obs_a"], color="black", linestyle=":", lw=1.0)
        ax.set_xlabel(r"Observed Vacuum Wavelength [$\mathrm{\AA}$]")
        ax.set_ylabel(r"Flux [$10^{-17}\ \mathrm{erg\,s^{-1}\,cm^{-2}\,\AA^{-1}}$]")
        ax.set_title(f"CR Veto ({ex['arm']} arm): TID ...{str(ex['targetid'])[-7:]}\nCoadd Z={ex['coadd_z']:.1f} -> Single-Exposure Glitch")
        ax.legend(fontsize=7.6, loc="upper right", framealpha=0.9)

    # Bottom row: 3 cutout targets from n18_cutouts.npz
    zdata = np.load(os.path.join(RES18, "n18_cutouts.npz"))
    lam = zdata["lam_grid"]
    tids = zdata["targetids"].tolist()
    y_norm = zdata["y_norm"]
    tw_med = zdata["twin_med"]
    tw_mad = zdata["twin_mad"]

    atlas_specs = [
        (2305843041660867760, 4227.9, 35.0, "High-SNR K Dwarf (SNR=161.3, TID ...60867760)\nCa I 4227.9 A Resonance Twin Residual (-81.4σ)"),
        (2305843013261259830, 6124.0, 35.0, "High-SNR K Dwarf (SNR=145.7, TID ...1259830)\nCa I 6124.0 A Metallicity Residual (-74.8σ)"),
        (2305843036313099239, 4326.5, 35.0, "High-SNR K Dwarf (SNR=162.4, TID ...3099239)\nCH G-Band / Fe I 4326.5 A Residual (-71.1σ)"),
    ]
    for ax, (tid, center_a, hw, ttl) in zip(axes[1], atlas_specs):
        if tid in tids:
            idx = tids.index(tid)
            m = np.abs(lam - center_a) <= hw
            ax.fill_between(lam[m], tw_med[idx, m] - 2 * tw_mad[idx, m], tw_med[idx, m] + 2 * tw_mad[idx, m], color="#cbd5e0", alpha=0.7, label="25-Twin ±2 MAD Envelope")
            ax.plot(lam[m], tw_med[idx, m], color="#2b6cb0", lw=1.4, label="25-Twin Median")
            ax.plot(lam[m], y_norm[idx, m], color="#1a202c", lw=1.6, label="Star Residual")
            ax.axvline(center_a, color="#c53030", linestyle="--", lw=1.3, label=f"Ref Line {center_a:.1f} Å")
            ax.set_xlabel(r"Rest Vacuum Wavelength [$\mathrm{\AA}$]")
            ax.set_ylabel("Continuum-Normalized Residual")
            ax.set_title(ttl)
            ax.legend(fontsize=7.6, framealpha=0.9)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out = os.path.join(FIG18, "figN18_05_extreme_spectral_atlas.png")
    fig.savefig(out, dpi=300)
    plt.close(fig)


def fig06_unified_mw_frontier(vetting):
    fig, axes = plt.subplots(1, 2, figsize=(15.4, 5.8))
    fig.suptitle("Spor N18 in Milky Way Optical SETI Context: Jeffreys f95 Bounds & Bandwidth Horizon", fontsize=13.5, fontweight="bold", y=0.98)

    f95p = vetting["f95_jeffreys_limits_percent"]
    n17_f95 = vetting["n17_comparison"]["n16_n17_f95_raw_pct"]
    labels = [
        "Spor N15\nTESS (2,058)\n20s Cadence",
        "Spor N18\nDESI (N_eff=12,398)\n365-975 nm",
        "Spor N18\nDESI (25,000 raw)\n365-975 nm",
        "Spor N16+N17\nGaia RVS (125,000)\n846-870 nm",
        "Unified Opt. Spec\nGaia+DESI (150,000)\n0 Verified ETI",
    ]
    vals = [0.0931, f95p["n18_25k_eff_mean"], f95p["n18_25k_raw"], n17_f95, f95p["unified_mw_optical_spec_150k_raw"]]
    cols = ["#718096", "#6b46c1", "#805ad5", "#2b6cb0", "#1a365d"]
    b = axes[0].bar(labels, vals, color=cols, alpha=0.9, width=0.58, edgecolor="#1a202c")
    axes[0].set_yscale("log")
    axes[0].set_ylim(5e-4, 0.25)
    for bar, val in zip(b, vals):
        axes[0].text(bar.get_x() + bar.get_width() / 2, val * 1.18, f"{val:.5f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    axes[0].set_ylabel(r"Bayesian Jeffreys 95% Upper Limit $f_{95}$ [%]")
    axes[0].set_title(r"MW Null-Detection $f_{95}$ Scaling (Log Scale)")
    axes[0].tick_params(axis="x", labelsize=8.2)

    # Right: Bandwidth vs Stars landscape
    pts = [
        ("Spor N14 (HARPS)", 300, 310.0, "#a0aec0", "o", 90),
        ("Spor N15 (TESS)", 2058, 400.0, "#718096", "s", 110),
        ("Spor N16 (Gaia RVS)", 25000, 24.0, "#63b3ed", "^", 120),
        ("Spor N17 (Gaia RVS Unified)", 125000, 24.0, "#2b6cb0", "^", 170),
        ("Spor N18 (DESI DR1 Full-Optical)", 25000, 610.0, "#805ad5", "*", 320),
    ]
    for name, ns, bw, c, mk, sz in pts:
        axes[1].scatter(ns, bw, s=sz, color=c, marker=mk, edgecolor="black", linewidth=0.8, label=f"{name}: {ns:,} stars, {bw:.0f} nm", zorder=4)
    axes[1].set_xscale("log")
    axes[1].set_yscale("log")
    axes[1].set_xlim(150, 300000)
    axes[1].set_ylim(10, 1500)
    axes[1].annotate("25x Wider Optical Band\nthan Gaia RVS (24 nm -> 610 nm)", xy=(25000, 610), xytext=(1200, 900),
                     arrowprops=dict(arrowstyle="->", color="#553c9a", lw=1.6), fontsize=9.2, fontweight="bold", color="#44337a")
    axes[1].set_xlabel("Milky Way Stars Analyzed [N]")
    axes[1].set_ylabel(r"Continuous Optical Coverage $\Delta\lambda$ [nm]")
    axes[1].set_title("Optical SETI Discovery Space: Sample Size vs Wavelength Lever Arm")
    axes[1].legend(loc="lower left", fontsize=8.0, framealpha=0.92)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(FIG18, "figN18_06_unified_mw_f95_frontier.png")
    fig.savefig(out, dpi=300)
    plt.close(fig)


def main():
    summary = json.load(open(os.path.join(RES18, "N18_ANALYZER_SUMMARY.json"), encoding="utf-8"))
    vetting = json.load(open(os.path.join(RES18, "N18_STAGE3_VETTING.json"), encoding="utf-8"))
    examples = json.load(open(os.path.join(RES18, "n18_exposure_veto_examples.json"), encoding="utf-8"))
    st = load_stars()

    fig01_footprint_demographics(st, summary)
    fig02_range_telemetry_sky_veto(st, summary)
    fig03_channels_and_cr_veto(st, vetting)
    fig04_completeness_and_laser_power(st, summary)
    fig05_spectral_atlas(examples)
    fig06_unified_mw_frontier(vetting)
    print("Generated all 6 Spor N18 figures at 300 dpi in", FIG18)


if __name__ == "__main__":
    main()
