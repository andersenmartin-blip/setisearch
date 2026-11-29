#!/usr/bin/env python3
"""Render 6 publication-quality 300-dpi figures for Spor N19 (375k Gaia RVS / 500k Unified / 525k Combined)."""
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
WS18 = ROOT / "analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
WS19 = ROOT / "analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified"
RES19 = WS19 / "results"
FIG19 = WS19 / "figures"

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
    s19 = json.loads((RES19 / "N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet19 = json.loads((RES19 / "N19_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    s18 = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet18 = json.loads((WS18 / "results/N18_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    with (RES19 / "N19_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
        vetted = list(csv.DictReader(fh))
    with (RES19 / "N19_UNIFIED_500K_EXOPLANET_HOSTS.csv").open("r", encoding="utf-8") as fh:
        exohosts = list(csv.DictReader(fh))
    npz = np.load(RES19 / "n19_cutouts.npz")

    stars19 = []
    for p_name in s19["star_summary_parts"]:
        with (RES19 / p_name).open("r", encoding="utf-8") as fh:
            stars19.extend(csv.DictReader(fh))
    with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars16 = list(csv.DictReader(fh))
    with (WS17 / "results/N17_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars17 = list(csv.DictReader(fh))

    return s19, vet19, s18, vet18, stars19, stars16, stars17, vetted, exohosts, npz


def make_fig1(s19, vet19, stars19, stars16, stars17, exohosts):
    all_rows = stars16 + stars17 + stars19
    l_all = np.array([fnum(r["l"]) for r in all_rows])
    b_all = np.array([fnum(r["b"]) for r in all_rows])
    plx_all = np.array([fnum(r["parallax_mas"]) for r in all_rows])
    g_all = np.array([fnum(r["phot_g_mag"]) for r in all_rows])
    bprp_all = np.array([fnum(r["bp_rp"]) for r in all_rows])

    l19 = np.array([fnum(r["l"]) for r in stars19])
    b19 = np.array([fnum(r["b"]) for r in stars19])
    l1617 = np.array([fnum(r["l"]) for r in (stars16 + stars17)])
    b1617 = np.array([fnum(r["b"]) for r in (stars16 + stars17)])

    exo_sids = {int(e["source_id"]) for e in exohosts}
    exo_l, exo_b = [], []
    for r in all_rows:
        if int(r["source_id"]) in exo_sids:
            exo_l.append(fnum(r["l"]))
            exo_b.append(fnum(r["b"]))
    exo_l_a = np.array(exo_l)
    exo_b_a = np.array(exo_b)

    fig = plt.figure(figsize=(14.2, 5.9))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.28, 1.0], wspace=0.22)

    ax1 = fig.add_subplot(gs[0], projection="mollweide")
    for la, ba, col, sz, al, lbl in [
        (l19, b19, "#1f5a8a", 0.35, 0.16, f"375,000 new Spor N19 MW stars"),
        (l1617, b1617, "#2ca02c", 0.50, 0.18, "125,000 prior N16+N17 MW stars"),
    ]:
        m = np.isfinite(la) & np.isfinite(ba)
        lon = np.where(la[m] > 180.0, la[m] - 360.0, la[m])
        ax1.scatter(np.radians(-lon), np.radians(ba[m]), s=sz, c=col, alpha=al, edgecolors="none", rasterized=True, label=lbl)

    m100 = np.isfinite(l_all) & np.isfinite(b_all) & (plx_all >= 10.0)
    lon_n = np.where(l_all[m100] > 180.0, l_all[m100] - 360.0, l_all[m100])
    ax1.scatter(np.radians(-lon_n), np.radians(b_all[m100]), s=3.2, c="#d95f02", alpha=0.55, edgecolors="none", rasterized=True,
                label=f"{int(np.sum(m100)):,} stars <=100 pc")

    me = np.isfinite(exo_l_a) & np.isfinite(exo_b_a)
    if np.any(me):
        lon_e = np.where(exo_l_a[me] > 180.0, exo_l_a[me] - 360.0, exo_l_a[me])
        ax1.scatter(np.radians(-lon_e), np.radians(exo_b_a[me]), s=18.0, marker="*", c="#e7298a", edgecolors="#222222", linewidths=0.3,
                    zorder=5, label=f"{len(exo_sids)} NASA Exoplanet Hosts")

    for g_l, g_b, dx, dy, lbl in [
        (280.47, -32.89, 0.10, 0.09, "LMC excl. (9 deg)"),
        (302.81, -44.33, -0.35, -0.21, "SMC excl. (5 deg)"),
    ]:
        lw = g_l - 360.0 if g_l > 180.0 else g_l
        ax1.scatter(np.radians(-lw), np.radians(g_b), s=130, facecolors="none", edgecolors="#c0392b", linewidths=1.8, linestyle="--")
        ax1.text(np.radians(-lw) + dx, np.radians(g_b) + dy, lbl, color="#922b21", fontsize=8, fontweight="bold")

    ax1.set_title(f"A. Unified All-Sky Galactic Map (500,000 Stars, {s19['unified_shards_streamed']:,} Shards)", pad=12)
    ax1.grid(True, alpha=0.35)
    lg = ax1.legend(loc="lower left", frameon=True, fontsize=7.6, markerscale=2.2)
    for h in lg.legend_handles:
        h.set_alpha(0.95)

    ax2 = fig.add_subplot(gs[1])
    mg_all = g_all + 5.0 * np.log10(np.maximum(plx_all, 0.05) / 100.0)
    mc = np.isfinite(bprp_all) & np.isfinite(mg_all) & (bprp_all > -0.6) & (bprp_all < 6.5) & (mg_all > -7.0) & (mg_all < 13.0)
    hb = ax2.hexbin(bprp_all[mc], mg_all[mc], gridsize=85, cmap="inferno", bins="log", mincnt=1)
    cb = fig.colorbar(hb, ax=ax2, pad=0.02)
    cb.set_label(r"$\log_{10}$(Stars per CMD Bin)")
    ax2.invert_yaxis()
    ax2.set_xlim(-0.5, 6.2)
    ax2.set_xlabel(r"Gaia DR3 Color $G_{\mathrm{BP}} - G_{\mathrm{RP}}$ [mag]")
    ax2.set_ylabel(r"Absolute Magnitude $M_G$ [mag] (uncorrected)")
    ax2.set_title("B. Unified 500,000-Star Milky Way CMD", pad=10)
    ex_info = vet19["unified_500k_stratification"]["exoplanet_hosts"]
    txt = (
        f"New N19: {s19['stars_analyzed']:,} | Unified: {s19['unified_rvs_mw_stars']:,}\n"
        f"Combined Gaia+DESI: {s19['combined_gaia_desi_mw_stars']:,} stars\n"
        f"Raw Pixels: {s19['unified_spectral_pixels_raw']/1e9:.4f}B | Transits: {s19['unified_rvs_transits_sum']/1e6:.2f}M\n"
        f"<100 pc: {s19['unified_stars_within_100pc']:,} | Exoplanet Hosts: {ex_info['confirmed_hosts']} ({ex_info['confirmed_planets']} pl.)"
    )
    ax2.text(0.03, 0.04, txt, transform=ax2.transAxes, fontsize=7.9,
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.92))

    fig.suptitle("Spor N19: Half-a-Million (500,000) Unified ESA Gaia DR3 RVS Milky Way Stars (1.2005 Billion Pixels)", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG19 / "fig1_n19_unified_500k_sky_and_hr.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig2(s19, stars19):
    blocks = s19["megablocks"]
    g1 = np.array([float(r["g1_max_z"]) for r in stars19])
    g2 = np.array([float(r["g2_comb_z"]) for r in stars19])
    g3 = np.array([float(r["g3_min_z"]) for r in stars19])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 5.4), gridspec_kw={"wspace": 0.22})

    x = np.arange(len(blocks)) + 1
    ax1.plot(x, [b["med_g1_max_z"] for b in blocks], "o-", color="#1b7837", lw=1.9, label="Median G1 max Z")
    ax1.plot(x, [b["med_g2_comb_z"] for b in blocks], "s-", color="#08519c", lw=1.9, label="Median G2 comb Z")
    ax1.plot(x, [abs(b["med_g3_min_z"]) for b in blocks], "^-", color="#7b3294", lw=1.9, label="Median |G3 min Z|")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"B{i}" for i in x], fontsize=8.3)
    ax1.set_ylim(2.4, 4.35)
    ax1.set_xlabel("25,000-Star All-Sky Megablock (B1..B15 = 375,000 New Stars)")
    ax1.set_ylabel(r"Per-Block Median Statistic $Z_{\mathrm{emp}}$")
    ax1.set_title(f"A. 15-Megablock Null Calibration Stability (Total Triggers: {s19['stage2_triggers_total']})", pad=10)
    ax1.legend(loc="center right", fontsize=8.2, frameon=True)

    ax2.hist(g1, bins=70, range=(1.5, 13.0), color="#1b7837", alpha=0.50, label=f"G1 max Z (max={g1.max():.2f})")
    ax2.hist(g2, bins=70, range=(1.5, 13.0), color="#08519c", alpha=0.50, label=f"G2 comb Z (max={g2.max():.2f})")
    ax2.hist(np.abs(g3), bins=70, range=(1.5, 13.0), color="#7b3294", alpha=0.35, label=f"|G3 min Z| (max={np.abs(g3).max():.2f})")
    ax2.axvline(8.5, color="#1b7837", ls="--", lw=1.3, label="G1 Gate (+8.5)")
    ax2.axvline(7.5, color="#08519c", ls=":", lw=1.3, label="G2 Gate (+7.5)")
    ax2.axvline(9.5, color="#7b3294", ls="-.", lw=1.3, label="|G3| Gate (9.5)")
    ax2.set_yscale("log")
    ax2.set_xlabel(r"Per-Star Extreme Statistic $|Z_{\mathrm{emp}}|$")
    ax2.set_ylabel("Stars per Bin (log scale)")
    ax2.set_title("B. 375,000-Star Empirical Tail Distributions vs Stage 2 Gates", pad=10)
    ax2.legend(loc="upper right", fontsize=7.6, frameon=True)

    fig.suptitle("Spor N19 Homogeneity Across All 15x25,000 Megablocks & Extreme Tail Diagnostics (375,000 Stars)", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG19 / "fig2_n19_megablock_stability_and_tails.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig3(s19, npz):
    bench = s19["benchmark"]
    pos = [b for b in bench if b["polarity"] == "positive"]
    neg = [b for b in bench if b["polarity"] == "negative"]
    lam_in = npz["lam_in"]
    lam_s = npz["lam_search"]

    lbl_map = {
        "G1_NIR_850NM_LASER": "G1: 850 nm\nLaser (600)",
        "G2_NIR_FREQUENCY_COMB": "G2: Sub-Thresh.\nComb (600)",
        "G3_SHARP_ABSORPTION": "G3: Sharp\nAbsorp. (300)",
        "SINGLE_TRANSIT_COSMIC_RAY": "Single-Transit\nCR (300)",
        "CAII_CHROMOSPHERIC_EMISSION": "Ca II Triplet\nEmission (300)",
        "BROAD_PASCHEN_OR_DIB": "Broad Paschen\n/ DIB (300)",
    }

    fig = plt.figure(figsize=(14.2, 8.2))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.05, 0.95, 0.95], hspace=0.40, wspace=0.22)

    for col_i, (sub, title, ylab) in enumerate([
        (pos, "A. Completeness on True Signals (2,400 Trials Total)", "Detection Rate [%]"),
        (neg, "B. False-Positive Rate on Confounders", "False-Positive Rate [%]"),
    ]):
        ax = fig.add_subplot(gs[0, col_i])
        x = np.arange(len(sub))
        w = 0.36
        n19_v = [b["n19_rate"] * 100.0 for b in sub]
        cls_v = [b["classical_rate"] * 100.0 for b in sub]
        b1 = ax.bar(x - w / 2, n19_v, w, color="#1b7837" if col_i == 0 else "#2166ac", label="Spor N19 (Twin Manifold + Gate + Comb)")
        b2 = ax.bar(x + w / 2, cls_v, w, color="#999999", edgecolor="#555555", hatch="//", label="Classical Baseline")
        ax.set_xticks(x)
        ax.set_xticklabels([lbl_map[b["trial_class"]] for b in sub], fontsize=8.3)
        ax.set_ylim(0, 140)
        ax.set_ylabel(ylab)
        ax.set_title(title, fontsize=9.8)
        ax.legend(loc="upper center", fontsize=7.6, frameon=True)
        for rect in list(b1) + list(b2):
            h = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2.0, h + 1.8, f"{h:.2f}%" if h % 1 != 0 else f"{h:.1f}%",
                    ha="center", va="bottom", fontsize=7.8, fontweight="bold")

    for r_i, (prefix, title, col, note) in enumerate([
        ("bench_g2", "C. Injected G2 Optical Frequency Comb (Blind Spot for Single-Line Search)", "#08519c", "Sub-threshold comb teeth stacked coherently -> Z_comb >> 7.5"),
        ("bench_cr", "D. Single-Transit Cosmic Ray Rejection via Error Envelope Gate", "#b2182b", "N19 masks fe > 2.5*med(fe) -> Z_emp = 0.0"),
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
        ax_l.set_title(title.split("(")[0].strip(), loc="left", fontsize=9.4)
        ax_l.legend(loc="lower left", fontsize=7.6, ncol=2, frameon=True)

        ax_r.plot(lam_s, zemp, color=col, lw=0.85, label=r"N19 Matched $Z_{\mathrm{emp}}$")
        ax_r.axhline(8.5, color="#1b7837", ls="--", lw=1.0, label="G1 Threshold (+8.5)")
        ax_r.set_ylabel(r"Matched $Z_{\mathrm{emp}}$")
        ax_r.set_title(note, loc="left", fontsize=9.4)
        ax_r.legend(loc="upper right", fontsize=7.6, frameon=True)
        if r_i == 2:
            ax_l.set_xlabel("Vacuum Wavelength [nm]")
            ax_r.set_xlabel("Vacuum Wavelength [nm]")

    fig.suptitle("Spor N19 2,400-Trial Head-to-Head Real-Data Benchmark Across 60 Stratified Megablock Stars", fontsize=12, fontweight="bold", y=0.985)
    fig.savefig(FIG19 / "fig3_n19_benchmark_2400_trials.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig4(vet19, vetted, npz):
    fig = plt.figure(figsize=(14.4, 8.2))
    gs = fig.add_gridspec(2, 2, hspace=0.38, wspace=0.45)

    # Panel A: Stage 3 dispositions
    ax1 = fig.add_subplot(gs[0, 0])
    dmap = vet19["disposition_counts"]
    pretty_disp = {
        "GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD": "G2 Gaussian Comb\nLook-Elsewhere (<7.5)",
        "PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM": "Photospheric N I/Fe I\n868.3 nm (B8-A0)",
        "PHOTOSPHERIC_NI_WING_SHOULDER_868NM": "N I 868 nm Wing\nShoulder (B8-B9)",
        "STELLAR_PHOTOSPHERIC_OR_VAR_WING_RESIDUAL": "Photospheric / Be*\nWing Residual",
        "BE_STAR_MISSHIFTED_PASCHEN_SERIES": "Be* RV-Template Shift\n(4/4 Paschen -103 km/s)",
        "PASCHEN_OR_CAII_WING_EMISSION": "Paschen P16 Core\n850.49 nm (HD 88877)",
    }
    items = sorted(dmap.items(), key=lambda kv: -kv[1])
    y = np.arange(len(items))
    cols = ["#1b7837", "#08519c", "#7b3294", "#d95f02", "#636363", "#e7298a"][:len(items)]
    ax1.barh(y, [v for _, v in items], color=cols, height=0.60)
    ax1.set_yticks(y)
    ax1.set_yticklabels([pretty_disp.get(k, k.replace("_", " ").title()) for k, _ in items], fontsize=8.0)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(v for _, v in items) + 2.2)
    ax1.set_xlabel("Vetted Candidates / Extreme Tails (Count)")
    ax1.set_title(f"A. Stage 3 Live Forensics (Triggers={vet19['stage2_triggers_total']}, Tails={vet19['subgate_extreme_tails_audited']})", pad=8)
    tot_v = len(vetted)
    for yi, (_, v) in enumerate(items):
        ax1.text(v + 0.15, yi, f"{v}/{tot_v}", va="center", fontweight="bold", fontsize=8.5)

    # Panel B: Top extreme audited spectra gallery (pick top G1 tail, top G2 tail, top G3 tail from vetted)
    lam_full = np.linspace(846.0, 870.0, 2401)
    picks = []
    for ch_pref in ("STAGE2_", "G1_TAIL", "G2_TAIL", "G3_TAIL"):
        cand = next((r for r in vetted if r["tail_channel"].startswith(ch_pref)), None)
        if cand is not None:
            sid = cand["source_id"]
            if f"trigraw_{sid}_fl" in npz or f"tail_{sid}_fl" in npz:
                picks.append(cand)
    picks = picks[:3]

    panels = [gs[0, 1], gs[1, 0], gs[1, 1]]
    p_cols = ["#1b7837", "#08519c", "#7b3294"]
    letters = ["B", "C", "D"]
    for idx_p, cand in enumerate(picks):
        ax = fig.add_subplot(panels[idx_p])
        sid = cand["source_id"]
        fl = npz[f"trigraw_{sid}_fl"] if f"trigraw_{sid}_fl" in npz else npz[f"tail_{sid}_fl"]
        ax.plot(lam_full, fl, color="#222222", lw=0.75, label="Raw ESA Gaia DR3 RVS Flux")
        pk = cand["peak_lam_nm"]
        if pk:
            ax.axvline(float(pk), color=p_cols[idx_p], ls="--", lw=1.3, label=f"Peak {float(pk):.2f} nm (Z={cand['z_statistic']})")
        for c0 in (850.036, 854.444, 866.452):
            ax.axvline(c0, color="#aaaaaa", ls=":", lw=0.8)
        sim_lbl = cand["simbad_main_id"] or f"Gaia DR3 {sid}"
        sp_lbl = cand["simbad_sp_type"] or cand["simbad_otype"] or "Milky Way Star"
        ax.set_xlim(847.0, 869.5)
        ax.set_xlabel("Vacuum Wavelength [nm]")
        ax.set_ylabel("Norm. Flux")
        ax.set_title(f"{letters[idx_p]}. {cand['tail_channel']}: {sim_lbl} ({sp_lbl})", fontsize=9.4, pad=8)
        ax.legend(loc="lower left", fontsize=7.6, frameon=True)

    fig.suptitle(f"Spor N19 Stage 3 Live Forensic Vetting: {vet19['verified_eti_candidates']} Verified ETI Across 375,000 New Stars", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG19 / "fig4_n19_stage3_forensic_cutouts.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig5(s19, vet19, exohosts):
    st = vet19["unified_500k_stratification"]
    rows = [
        ("<= 50 pc", st["distance_shells"]["d_le_50pc"]["count"], st["distance_shells"]["d_le_50pc"]["jeffreys_f95_pct"], st["distance_shells"]["d_le_50pc"]["median_p_tx_10m_kw"], "#d95f02"),
        ("<= 100 pc", st["distance_shells"]["d_le_100pc"]["count"], st["distance_shells"]["d_le_100pc"]["jeffreys_f95_pct"], st["distance_shells"]["d_le_100pc"]["median_p_tx_10m_kw"], "#e66101"),
        ("Exoplanet Hosts", st["exoplanet_hosts"]["confirmed_hosts"], st["exoplanet_hosts"]["jeffreys_f95_pct"], st["exoplanet_hosts"]["median_p_tx_10m_kw"], "#e7298a"),
        ("G-Type (Solar)", st["spectral_classes"]["G_5200_6000K"]["count"], st["spectral_classes"]["G_5200_6000K"]["jeffreys_f95_pct"], st["spectral_classes"]["G_5200_6000K"]["median_p_tx_10m_kw"], "#1b7837"),
        ("K-Type Dwarfs/G", st["spectral_classes"]["K_3900_5200K"]["count"], st["spectral_classes"]["K_3900_5200K"]["jeffreys_f95_pct"], st["spectral_classes"]["K_3900_5200K"]["median_p_tx_10m_kw"], "#4e79a7"),
        ("F-Type Stars", st["spectral_classes"]["F_6000_7500K"]["count"], st["spectral_classes"]["F_6000_7500K"]["jeffreys_f95_pct"], st["spectral_classes"]["F_6000_7500K"]["median_p_tx_10m_kw"], "#7b3294"),
        ("M-Type Stars", st["spectral_classes"]["M_lt_3900K"]["count"], st["spectral_classes"]["M_lt_3900K"]["jeffreys_f95_pct"], st["spectral_classes"]["M_lt_3900K"]["median_p_tx_10m_kw"], "#b2182b"),
        ("O/B/A Hot Stars", st["spectral_classes"]["OBA_ge_7500K"]["count"], st["spectral_classes"]["OBA_ge_7500K"]["jeffreys_f95_pct"], st["spectral_classes"]["OBA_ge_7500K"]["median_p_tx_10m_kw"], "#2b8cbe"),
        ("Galactic Halo |b|>=30", st["galactic_zones"]["Halo_ThickDisk_ge_30"]["count"], st["galactic_zones"]["Halo_ThickDisk_ge_30"]["jeffreys_f95_pct"], st["galactic_zones"]["Halo_ThickDisk_ge_30"]["median_p_tx_10m_kw"], "#636363"),
        ("All 500k Unified", 500000, vet19["bayesian_f95_bounds"]["unified_500k_raw"]["jeffreys_f95_pct"], s19["median_p_tx_10m_kw"], "#111111"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), gridspec_kw={"wspace": 0.28})
    y = np.arange(len(rows))
    ax1.barh(y, [r[1] for r in rows], color=[r[4] for r in rows], height=0.62)
    ax1.set_xscale("log")
    ax1.set_yticks(y)
    ax1.set_yticklabels([r[0] for r in rows], fontsize=8.4)
    ax1.invert_yaxis()
    ax1.set_xlim(max(50, rows[2][1] * 0.4), 2.5e6)
    ax1.set_xlabel("Milky Way Stars Surveyed (log scale)")
    ax1.set_title("A. 500,000-Star Sub-Population Census & Jeffreys f_95", pad=10)
    for yi, (_, cnt, f95, _, _) in enumerate(rows):
        ftxt = f"{f95:.5f}%" if f95 < 0.01 else f"{f95:.3f}%"
        ax1.text(cnt * 1.18, yi, f"{cnt:,} ({ftxt})", va="center", fontsize=7.9, fontweight="bold")

    # Panel B: Confirmed exoplanet hosts sensitivity vs distance
    ex_d = np.array([fnum(e["dist_pc"]) for e in exohosts])
    ex_p = np.array([fnum(e["p_tx_10m_kw"]) for e in exohosts])
    m = np.isfinite(ex_d) & np.isfinite(ex_p) & (ex_p > 0)
    ax2.scatter(ex_d[m], ex_p[m], s=32, c="#e7298a", alpha=0.82, edgecolors="#222222", linewidths=0.4,
                label=f"{len(exohosts)} Matched Exoplanet Hosts ({st['exoplanet_hosts']['confirmed_planets']} Confirmed Planets)")
    ax2.axhline(1e3, color="#d95f02", ls="--", lw=1.2, label="1 MW (10 m Optical/NIR Laser)")
    ax2.axhline(1e5, color="#1b7837", ls=":", lw=1.2, label="100 MW Beamed Beacon")
    near = st["exoplanet_hosts"].get("nearest_host") or {}
    if near:
        nd = fnum(near["dist_pc"])
        npw = fnum(near["p_tx_10m_kw"])
        ax2.annotate(f"Nearest Host:\n{near['hostname']} ({nd:.2f} pc, {npw:,.0f} kW)",
                     xy=(nd, npw), xytext=(nd * 2.3, npw * 0.42),
                     fontsize=8.0, fontweight="bold",
                     arrowprops=dict(arrowstyle="->", color="#222222", lw=0.9))
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlabel("Distance [pc] (Gaia DR3 Parallax)")
    ax2.set_ylabel(r"10 m Beamed 850 nm Detection Threshold $P_{\mathrm{tx}}$ [kW]")
    ax2.set_title("B. NASA Exoplanet Archive Hosts Inside the 500k Census", pad=10)
    ax2.legend(loc="upper left", fontsize=7.8, frameon=True)

    fig.suptitle("Spor N19 Astrophysical Harvest: Stellar Populations, Galactic Tomography & NASA Exoplanet Hosts", fontsize=12, fontweight="bold", y=0.98)
    fig.savefig(FIG19 / "fig5_n19_stratified_f95_and_exoplanets.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_fig6(s19, vet19, s18, vet18):
    u_raw = vet19["bayesian_f95_bounds"]["unified_500k_raw"]["jeffreys_f95_pct"]
    u_eff = vet19["bayesian_f95_bounds"]["unified_500k_eff_mean"]["jeffreys_f95_pct"]
    c_raw = vet19["bayesian_f95_bounds"]["combined_525k_gaia_desi_raw"]["jeffreys_f95_pct"]
    c_eff = vet19["bayesian_f95_bounds"]["combined_525k_gaia_desi_eff"]["jeffreys_f95_pct"]

    milestones = [
        ("Spor N11B HARPS (8)", 8, 22.28, (22, 34)),
        ("Spor N14 HARPS (300)", 300, 0.6854, (450, 2.0)),
        ("Spor N7+N15 TESS (2,058)", 2058, 0.1811, (550, 0.48)),
        ("Spor N8 Pulsars (2,501)", 2501, 0.0797, (11000, 0.13)),
        ("Spor N16 Gaia RVS (25,000)", 25000, 0.00770, (6500, 0.024)),
        ("Spor N17 Gaia RVS (125,000)", 125000, 0.00156, (17000, 0.0032)),
        ("Spor N18 DESI DR1 (25k / 150k)", 150000, vet18["f95_jeffreys_limits_percent"]["unified_mw_optical_spec_150k_raw"], (330000, 0.0068)),
        ("Spor N19 Gaia RVS (500,000)", 500000, u_eff, (45000, 0.00058)),
        ("Combined MW Spec. (525,000)", 525000, c_eff, (380000, 0.00017)),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), gridspec_kw={"wspace": 0.24})

    n_arr = np.geomspace(5, 800000, 300)
    f95_curve = (1.92073 / (n_arr + 0.5)) * 100.0
    ax1.plot(n_arr, f95_curve, color="#aaaaaa", ls="--", lw=1.2, label=r"Jeffreys Asymptotic $f_{95} \approx 1.92 / N$")
    ax1.scatter([m[1] for m in milestones[:-2]], [m[2] for m in milestones[:-2]], s=55, color="#1f78b4", zorder=4, label="Prior Campaigns (N11B..N18)")
    ax1.scatter([500000, 525000], [u_eff, c_eff], s=95, marker="D", color="#d62728", zorder=6, label="Spor N19 (500k Unified / 525k Combined)")
    ax1.axhline(0.001, color="#1b7837", ls="-.", lw=1.1, label="0.001% (1 in 100,000)")
    ax1.axhline(0.0004, color="#8e44ad", ls=":", lw=1.2, label="0.0004% (1 in 250,000)")
    for lbl, n, e, xy_t in milestones:
        vtxt = f"{e:.5f}%" if e < 0.01 else f"{e:.2f}%"
        ax1.annotate(f"{lbl}\n{vtxt}", xy=(n, e), xytext=xy_t, ha="center", va="center", fontsize=7.2,
                     fontweight="bold" if n >= 500000 else "normal",
                     arrowprops=dict(arrowstyle="-", color="#777777", lw=0.7))
    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xlim(5, 1.1e6)
    ax1.set_ylim(0.00010, 80.0)
    ax1.set_xlabel("Analyzed Milky Way Stars (N, log scale)")
    ax1.set_ylabel("Completeness-Corrected Jeffreys f_95 [%]")
    ax1.set_title("A. SETIsearch Prevalence Progression to 525,000 Stars", pad=10)
    ax1.legend(loc="lower left", fontsize=7.5, frameon=True)

    # Panel B: Raw vs Effective Star Growth across N16->N17->N18->N19
    bars_lbl = ["N16\nGaia RVS", "N17\nUnified RVS", "N18\n+DESI DR1", "N19\nUnified 500k", "N19+N18\nCombined"]
    raw_k = [25.0, 125.0, 150.0, 500.0, 525.0]
    px_m = [60.03, 300.13, 499.08, 1200.50, 1399.45]
    x = np.arange(len(bars_lbl))
    w = 0.36
    b_stars = ax2.bar(x - w / 2, raw_k, w, color="#2166ac", label="Strictly Milky Way Stars [thousands]")
    b_px = ax2.bar(x + w / 2, px_m, w, color="#e66101", label="Raw Spectral Pixels [millions]")
    ax2.set_xticks(x)
    ax2.set_xticklabels(bars_lbl, fontsize=8.4)
    ax2.set_ylabel("Survey Scale (k stars / M pixels)")
    ax2.set_ylim(0, max(px_m) * 1.18)
    ax2.set_title("B. Optical/NIR Spectroscopic Survey Volume (1.40 Billion Pixels)", pad=10)
    ax2.legend(loc="upper left", fontsize=8.0, frameon=True)
    for rect in b_stars:
        h = rect.get_height()
        ax2.text(rect.get_x() + rect.get_width() / 2.0, h + 15, f"{h:,.0f}k", ha="center", va="bottom", fontsize=7.7, fontweight="bold")
    for rect in b_px:
        h = rect.get_height()
        lbl_p = f"{h/1000:.2f}B" if h >= 1000 else f"{h:.0f}M"
        ax2.text(rect.get_x() + rect.get_width() / 2.0, h + 15, lbl_p, ha="center", va="bottom", fontsize=7.7, fontweight="bold")

    fig.suptitle(f"Spor N19 Milestone: 500,000 Space-Based Gaia RVS & 525,000 Combined Milky Way Stars (f_95 = {u_eff:.5f}% / {c_eff:.5f}%)", fontsize=11.6, fontweight="bold", y=0.98)
    fig.savefig(FIG19 / "fig6_n19_historic_525k_progression.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def main() -> int:
    FIG19.mkdir(parents=True, exist_ok=True)
    s19, vet19, s18, vet18, stars19, stars16, stars17, vetted, exohosts, npz = load_data()
    make_fig1(s19, vet19, stars19, stars16, stars17, exohosts)
    make_fig2(s19, stars19)
    make_fig3(s19, npz)
    make_fig4(vet19, vetted, npz)
    make_fig5(s19, vet19, exohosts)
    make_fig6(s19, vet19, s18, vet18)
    print("Generated 6 PNGs in", FIG19)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
