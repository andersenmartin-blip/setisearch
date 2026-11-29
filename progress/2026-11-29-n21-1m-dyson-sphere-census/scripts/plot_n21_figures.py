#!/usr/bin/env python3
"""
Generate 6 publication-quality 300-dpi PNG figures for Spor N21
(SPOR_N21_1M_MILKY_WAY_DYSON_SPHERE_AND_RADIO_CENSUS).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS21 = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census"
RES21 = WS21 / "results"
FIG21 = WS21 / "figures"

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "legend.fontsize": 8.5,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "savefig.dpi": 300,
})


def ffloat(v: Any) -> float:
    if v is None or v == "":
        return math.nan
    try:
        x = float(v)
        return x if math.isfinite(x) else math.nan
    except ValueError:
        return math.nan


def bnu_jy(wave_um: np.ndarray, t_k: float) -> np.ndarray:
    h, c, k = 6.62607015e-34, 2.99792458e8, 1.380649e-23
    nu = c / (wave_um * 1e-6)
    x = np.clip((h * nu) / (k * t_k), 1e-6, 700.0)
    return ((2.0 * h * (nu ** 3) / (c ** 2)) / np.expm1(x)) * 1e26


def aitoff_xy(l_deg: np.ndarray, b_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    l_rad = np.radians(((l_deg + 180.0) % 360.0) - 180.0)
    b_rad = np.radians(b_deg)
    alpha = np.arccos(np.clip(np.cos(b_rad) * np.cos(l_rad / 2.0), -1.0, 1.0))
    sinc = np.where(np.abs(alpha) > 1e-6, np.sin(alpha) / alpha, 1.0)
    x = -2.0 * np.cos(b_rad) * np.sin(l_rad / 2.0) / sinc
    y = np.sin(b_rad) / sinc
    return np.degrees(x), np.degrees(y)


def fig1_allsky_and_cmd(sample_rows, trig_vet, exo_rows) -> None:
    fig = plt.figure(figsize=(14.5, 6.0))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.22)

    # Panel A: All-sky Galactic Aitoff projection
    ax1 = fig.add_subplot(gs[0, 0])
    ls = np.array([ffloat(r["l"]) for r in sample_rows])
    bs = np.array([ffloat(r["b"]) for r in sample_rows])
    ms_mask = np.array([str(r["primary_ms_clean"]).lower() == "true" for r in sample_rows])
    x_all, y_all = aitoff_xy(ls, bs)
    ax1.scatter(x_all[~ms_mask], y_all[~ms_mask], s=1.5, c="#b0bec5", alpha=0.35, label="Hygiene-clean Giants/Disk (20k sample)", rasterized=True)
    ax1.scatter(x_all[ms_mask], y_all[ms_mask], s=2.2, c="#1e88e5", alpha=0.45, label="Primary Clean MS (202,219)", rasterized=True)

    # Plot 522 Exoplanet hosts
    ex_l = np.array([ffloat(r["l"]) for r in exo_rows])
    ex_b = np.array([ffloat(r["b"]) for r in exo_rows])
    ex_x, ex_y = aitoff_xy(ex_l, ex_b)
    ax1.scatter(ex_x, ex_y, s=16, facecolors="none", edgecolors="#43a047", linewidths=0.9, label="522 Exoplanet Hosts", zorder=4)

    # Plot 14 Stage 2 triggers colored by disposition
    disp_style = {
        "KNOWN_YSO_EMISSION_OR_YOUNG_STAR": ("#fb8c00", "o", "Stage 2: Known YSO/Orion (9)"),
        "KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST": ("#8e24aa", "P", "Stage 2: PDS 70 Protoplanet (1)"),
        "EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF": ("#e53935", "s", "Stage 2: DR10 Galaxies (2)"),
        "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA": ("#00acc1", "*", "Unresolved Isolated JWST/ALMA (2)"),
    }
    trigs = [r for r in trig_vet if str(r.get("is_stage2_trigger", "")).lower() == "true"]
    for disp, (col, mk, lbl) in disp_style.items():
        sub = [r for r in trigs if r["final_disposition"] == disp]
        if sub:
            tx, ty = aitoff_xy(np.array([ffloat(r["l"]) for r in sub]), np.array([ffloat(r["b"]) for r in sub]))
            sz = 180 if mk == "*" else 70
            ax1.scatter(tx, ty, s=sz, c=col, marker=mk, edgecolors="black", linewidths=0.8, label=lbl, zorder=6)

    # Aitoff outline & |b|=5 band
    lon_g = np.linspace(-180, 180, 300)
    for b_line, ls_st, alp in ((0.0, "--", 0.5), (5.0, ":", 0.45), (-5.0, ":", 0.45)):
        gx, gy = aitoff_xy(lon_g, np.full_like(lon_g, b_line))
        ax1.plot(gx, gy, color="#455a64", linestyle=ls_st, linewidth=0.9, alpha=alp)
    bd_x1, bd_y1 = aitoff_xy(np.full(100, 180.0), np.linspace(-90, 90, 100))
    bd_x2, bd_y2 = aitoff_xy(np.full(100, -180.0), np.linspace(-90, 90, 100))
    ax1.plot(bd_x1, bd_y1, color="#90a4ae", linewidth=0.9)
    ax1.plot(bd_x2, bd_y2, color="#90a4ae", linewidth=0.9)
    ax1.set_title("All-Sky Galactic Distribution (948,750 Gaia+AllWISE Stars)", fontweight="bold")
    ax1.set_xlabel("Galactic Longitude l [Aitoff deg]")
    ax1.set_ylabel("Galactic Latitude b [Aitoff deg]")
    ax1.set_xlim(-175, 175)
    ax1.set_ylim(-95, 95)
    ax1.legend(loc="lower left", fontsize=7.6, framealpha=0.92, ncol=2)
    ax1.grid(alpha=0.25)

    # Panel B: Dereddened CMD (BP-RP)_0 vs M_G
    ax2 = fig.add_subplot(gs[0, 1])
    bprp = np.array([ffloat(r["bp_rp_0"]) for r in sample_rows])
    mg = np.array([ffloat(r["abs_mg"]) for r in sample_rows])
    ok = np.isfinite(bprp) & np.isfinite(mg)
    ax2.scatter(bprp[ok & (~ms_mask)], mg[ok & (~ms_mask)], s=2.0, c="#cfd8dc", alpha=0.5, label="Clean Giants (223,498)", rasterized=True)
    ax2.scatter(bprp[ok & ms_mask], mg[ok & ms_mask], s=2.2, c="#1e88e5", alpha=0.45, label="Primary Clean MS (202,219)", rasterized=True)
    # MS split boundary
    xr1 = np.linspace(-0.3, 0.8, 40)
    ax2.plot(xr1, np.full_like(xr1, 1.0), "k--", lw=1.2)
    xr2 = np.linspace(0.8, 3.0, 60)
    ax2.plot(xr2, 2.5 * xr2 + 1.0, "k--", lw=1.2, label="MS / Giant Split")
    for disp, (col, mk, _) in disp_style.items():
        sub = [r for r in trigs if r["final_disposition"] == disp]
        if sub:
            sx = [ffloat(r["bp_rp_0"]) for r in sub]
            sy = [ffloat(r["abs_mg"]) for r in sub]
            sz = 180 if mk == "*" else 70
            ax2.scatter(sx, sy, s=sz, c=col, marker=mk, edgecolors="black", linewidths=0.8, zorder=6)
    ax2.invert_yaxis()
    ax2.set_xlim(-0.35, 3.0)
    ax2.set_ylim(10.8, -3.2)
    ax2.set_xlabel(r"Dereddened Gaia Color $(BP - RP)_0$ [mag]")
    ax2.set_ylabel(r"Absolute Magnitude $M_G$ [mag]")
    ax2.set_title("Gaia DR3 Color-Magnitude Separation & 14 Triggers", fontweight="bold")
    ax2.legend(loc="lower left", fontsize=8.2, framealpha=0.92)
    ax2.grid(alpha=0.25)

    fig.savefig(FIG21 / "fig1_n21_1m_dyson_allsky_and_cmd.png", bbox_inches="tight")
    plt.close(fig)


def fig2_color_excess_and_seds(sample_rows, trig_vet, exo_rows, heph_rows) -> None:
    fig = plt.figure(figsize=(14.5, 6.0))
    gs = fig.add_gridspec(1, 2, wspace=0.24)

    # Panel A: (BP-RP)_0 vs W1-W3_0
    ax1 = fig.add_subplot(gs[0, 0])
    ms_rows = [r for r in sample_rows if str(r["primary_ms_clean"]).lower() == "true"]
    bx = np.array([ffloat(r["bp_rp_0"]) for r in ms_rows])
    wy = np.array([ffloat(r["w1_w3_0"]) for r in ms_rows])
    ax1.scatter(bx, wy, s=2.5, c="#90caf9", alpha=0.45, label="Primary Clean MS (202,219)", rasterized=True)

    ex_x = np.array([ffloat(r["bp_rp_0"]) for r in exo_rows])
    ex_y = np.array([ffloat(r["w1_w3_0"]) for r in exo_rows])
    ax1.scatter(ex_x, ex_y, s=18, facecolors="none", edgecolors="#2e7d32", lw=0.9, label="522 Exoplanet Hosts", zorder=3)

    hx = [ffloat(r["bp_rp_0"]) for r in heph_rows]
    hy = [ffloat(r["w1_w3_0"]) for r in heph_rows]
    ax1.scatter(hx, hy, s=75, c="#7b1fa2", marker="^", edgecolors="black", lw=0.7, label="Hephaistos II Controls (A–G)", zorder=5)

    trigs = [r for r in trig_vet if str(r.get("is_stage2_trigger", "")).lower() == "true"]
    unres = [r for r in trigs if r["final_disposition"] == "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA"]
    other_t = [r for r in trigs if r["final_disposition"] != "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA"]
    ax1.scatter([ffloat(r["bp_rp_0"]) for r in other_t], [ffloat(r["w1_w3_0"]) for r in other_t], s=65, c="#fb8c00", marker="o", edgecolors="black", lw=0.7, label="Vetted YSO/PDS70/Galaxy Triggers (12)", zorder=6)
    ax1.scatter([ffloat(r["bp_rp_0"]) for r in unres], [ffloat(r["w1_w3_0"]) for r in unres], s=210, c="#00acc1", marker="*", edgecolors="black", lw=0.9, label="Unresolved JWST/ALMA F-Stars (2)", zorder=7)
    ax1.axhline(1.0, color="#c62828", linestyle="--", lw=1.1, label="Primary Gate E(W1-W3) >= 1.0 mag")
    ax1.set_xlim(-0.2, 3.1)
    ax1.set_ylim(-0.6, 4.5)
    ax1.set_xlabel(r"Dereddened Gaia $(BP - RP)_0$ [mag]")
    ax1.set_ylabel(r"Mid-IR Color $(W1 - W3)_0$ [mag]")
    ax1.set_title("Mid-IR Color Excess vs Empirical MS Locus", fontweight="bold")
    ax1.legend(loc="upper left", fontsize=7.9, framealpha=0.92)
    ax1.grid(alpha=0.25)

    # Panel B: Illustrative Two-BB SED Models (Hephaistos A, PDS 70, & 2 Unresolved F-stars)
    ax2 = fig.add_subplot(gs[0, 1])
    waves = np.geomspace(0.4, 30.0, 200)
    showcase = [
        ("Hephaistos A (144 pc, Tds=154K, g=0.105)", 2990.3, 153.6, 0.10459, 1.0, "#7b1fa2", "-"),
        ("PDS 70 Exoplanet Host (112 pc, Tds=207K, g=0.065)", 3545.1, 207.0, 0.06483, 0.35, "#fb8c00", "--"),
        ("Gaia DR3 5403198948634826752 (772 pc, Tds=108K, g=0.080)", 6503.8, 107.5, 0.08029, 0.10, "#00acc1", "-."),
        ("Gaia DR3 2865304731933162624 (784 pc, 8 Gyr, Tds=105K, g=0.081)", 6038.8, 105.3, 0.08138, 0.03, "#1565c0", ":"),
    ]
    w_bands = np.array([0.5036, 0.6218, 0.7769, 1.235, 1.662, 2.159, 3.3526, 4.6028, 11.5608, 22.0883])
    for lbl, ts, tds, gam, scale, col, lst in showcase:
        # Normalized to 1.235 um = scale for visual comparison
        om_s = 1.0 / float(bnu_jy(np.array([1.235]), ts)[0])
        om_d = (gam / (1.0 - gam)) * om_s * ((ts / tds) ** 4)
        f_tot = scale * (om_s * bnu_jy(waves, ts) + om_d * bnu_jy(waves, tds))
        f_star_only = scale * om_s * bnu_jy(waves, ts)
        ax2.loglog(waves, waves * f_tot, color=col, linestyle=lst, lw=2.0, label=lbl)
        ax2.loglog(waves, waves * f_star_only, color=col, linestyle=":", lw=0.9, alpha=0.45)
        pts = scale * (om_s * bnu_jy(w_bands, ts) + om_d * bnu_jy(w_bands, tds))
        ax2.scatter(w_bands, w_bands * pts, s=22, color=col, zorder=5)

    for bname, bw in [("W1", 3.35), ("W3", 11.56), ("W4", 22.09)]:
        ax2.axvline(bw, color="#b0bec5", linestyle="--", lw=0.8)
        ax2.text(bw, 4.2, bname, ha="center", fontsize=8.5, fontweight="bold", color="#37474f")
    ax2.set_xlim(0.4, 28.0)
    ax2.set_ylim(1e-4, 7.5)
    ax2.set_xlabel(r"Wavelength $\lambda$ [$\mu$m]")
    ax2.set_ylabel(r"Normalized $\lambda F_\lambda$ [rel. units, staggered]")
    ax2.set_title("10-Band Two-Blackbody Dyson SED Fits (vs Photosphere)", fontweight="bold")
    ax2.legend(loc="lower left", fontsize=7.6, framealpha=0.93)
    ax2.grid(alpha=0.25, which="both")

    fig.savefig(FIG21 / "fig2_n21_color_excess_and_hephaistos.png", bbox_inches="tight")
    plt.close(fig)


def fig3_benchmark(bench_rows) -> None:
    fig, ax = plt.subplots(figsize=(11.5, 5.4))
    labels = [
        "Dyson\nγ=0.01\n(450)",
        "Dyson\nγ=0.05\n(600)",
        "Dyson\nγ=0.15\n(600)",
        "Dyson\nγ=0.30\n(600)",
        "Null\nPhotosphere\n(250)",
        "W3 Spike\nArtifact\n(250)",
        "Reddened\nNo Shell\n(250)",
    ]
    n21_rates = [float(r["n21_rate"]) * 100.0 for r in bench_rows]
    col_rates = [100.0 * float(r["color_only_detections"]) / max(1, int(r["trials"])) for r in bench_rows]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax.bar(x - w / 2, n21_rates, width=w, color=["#1e88e5"] * 4 + ["#43a047"] * 3, edgecolor="black", lw=0.7, label="Full Spor N21 10-Band + Δχ² ≥ 25 Gate")
    b2 = ax.bar(x + w / 2, col_rates, width=w, color="#90caf9", edgecolor="black", lw=0.7, hatch="//", label="W1−W3 Color-Excess Gate Only")

    for rect, val in zip(b1, n21_rates):
        ax.text(rect.get_x() + rect.get_width() / 2, val + 1.8, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    for rect, val in zip(b2, col_rates):
        if val > 0.0:
            ax.text(rect.get_x() + rect.get_width() / 2, val + 1.8, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.0, color="#1565c0")

    ax.axvline(3.5, color="#455a64", linestyle="--", lw=1.2)
    ax.text(1.5, 111, "Positive Dyson Injections (2,250 trials, 150–500 K)", ha="center", fontsize=10, fontweight="bold", color="#0d47a1")
    ax.text(5.0, 111, "Negative Controls (750 trials -> 0.00% FPR)", ha="center", fontsize=10, fontweight="bold", color="#1b5e20")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 118)
    ax.set_ylabel("Trigger / Detection Rate [%]")
    ax.set_title("Spor N21 3,000-Trial Real-Data Benchmark Across Main-Sequence Stars", fontweight="bold")
    ax.legend(loc="center right", fontsize=8.8, framealpha=0.93)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG21 / "fig3_n21_benchmark_3000_trials.png", bbox_inches="tight")
    plt.close(fig)


def fig4_forensic_gallery(trig_vet, cutouts_npz) -> None:
    # Showcase 6 key vetted cases: 2 Unresolved F-stars, 2 DR10 Extended Galaxies, 1 Orion YSO, 1 Radio-Loud Sub-gate Star
    by_sid = {int(r["source_id"]): r for r in trig_vet}
    chosen_sids = [
        (5403198948634826752, "Unresolved Isolated F #1\n(772 pc, NEOWISE flat)"),
        (2865304731933162624, "Unresolved Isolated F #2\n(784 pc, 8 Gyr flat)"),
        (3213010956206021248, "DR10 Extended Galaxy\nBlend @ 6.94\""),
        (995221442350407168, "DR10 Extended Galaxy\nBlend @ 1.75\""),
        (3215095114856015232, "SIMBAD YSO / T-Tauri\n(IRAS 05117-0142)"),
        (3565232874734100352, "Sub-Gate Radio Source\n(VLASS 19.7σ, RACS 4.6 mJy)"),
    ]
    fig, axes = plt.subplots(len(chosen_sids), 3, figsize=(12.2, 16.5))
    for row_idx, (sid, title_prefix) in enumerate(chosen_sids):
        rec = by_sid[sid]
        for col_idx, (prefix, lbl, cmap) in enumerate([
            ("ls", "Legacy DR10 Optical (33.5\")", "viridis"),
            ("uw", "unWISE mid-IR W1/W2 (88\")", "inferno"),
            ("vl", "VLASS 1.2 3 GHz Radio (64\")", "magma"),
        ]):
            ax = axes[row_idx, col_idx]
            key = f"{prefix}_{sid}"
            if key in cutouts_npz:
                img = cutouts_npz[key].astype(float)
                img = np.nan_to_num(img, nan=float(np.nanmedian(img)) if np.any(np.isfinite(img)) else 0.0)
                lo, hi = np.percentile(img, [5.0, 99.3])
                if hi <= lo:
                    hi = lo + 1e-6
                ax.imshow(np.clip(img, lo, hi), origin="lower", cmap=cmap)
                h, w = img.shape
                ax.plot(w / 2.0, h / 2.0, "+", color="#00e5ff", markersize=11, markeredgewidth=1.4)
            else:
                ax.text(0.5, 0.5, "Outside Footprint", ha="center", va="center", color="gray", transform=ax.transAxes)
            ax.set_xticks([])
            ax.set_yticks([])
            if row_idx == 0:
                ax.set_title(lbl, fontweight="bold", fontsize=10.5)
            if col_idx == 0:
                ax.set_ylabel(f"{title_prefix}\nGaia {sid}", fontsize=8.3, fontweight="bold", labelpad=8)
            if col_idx == 2:
                info = f"VLASS: {rec['vlass_peak_snr']}σ | RACS: {rec['racs_flux_mjy'] or '0'} mJy\nDR10 ext: {rec['dr10_extended_10arcsec']} | Z={rec['z_w1_w3']}"
                ax.text(0.04, 0.06, info, transform=ax.transAxes, fontsize=7.6, color="white", bbox=dict(boxstyle="round,pad=0.25", fc="black", alpha=0.65))

    fig.suptitle("Spor N21 Stage 3 Cutout Gallery: Legacy DR10 Optical + unWISE IR + VLASS 3 GHz Radio", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.985])
    fig.savefig(FIG21 / "fig4_n21_stage3_forensic_gallery.png", bbox_inches="tight")
    plt.close(fig)


def fig5_stratified_and_exoplanets(vet_json, exo_rows) -> None:
    fig = plt.figure(figsize=(14.5, 5.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.28)

    # Panel A: Stratified Jeffreys f95 across key Milky Way subsets
    ax1 = fig.add_subplot(gs[0, 0])
    bb = vet_json["bayesian_bounds"]
    keys = [
        ("ALL_MATCHED_ALLWISE", "All Matched AllWISE (948,750, k=2)"),
        ("GIANTS_CLEAN", "Clean Giants (223,498, k=0)"),
        ("MS_EXT_500PC", "MS Clean d <= 500 pc (138,521, k=0)"),
        ("MS_G_SOLAR", "MS Solar G-Stars (86,793, k=0)"),
        ("PRIMARY_MS_CLEAN", "Primary MS Clean (202,219, k=2)"),
        ("MS_EXT_250PC", "MS Clean d <= 250 pc (51,416, k=0)"),
        ("MS_F", "MS F-Stars (78,552, k=2)"),
        ("MS_K", "MS K-Stars (20,529, k=0)"),
        ("MS_SPHERE_100PC", "MS Clean d <= 100 pc (7,714, k=0)"),
        ("MS_M_DWARF", "MS M-Dwarfs (5,091, k=0)"),
        ("MS_LOCAL_50PC", "MS Clean d <= 50 pc (1,892, k=0)"),
        ("EXOPLANET_HOSTS_MATCHED", "Confirmed Exoplanet Hosts (522, k=0*)"),
    ]
    vals = [bb[k]["jeffreys_f95_eff_pct"] for k, _ in keys]
    lbls = [lbl for _, lbl in keys]
    ks = [bb[k]["k_unresolved"] for k, _ in keys]
    colors = ["#00838f" if k_u > 0 else "#1e88e5" for k_u in ks]
    y = np.arange(len(keys))
    ax1.barh(y, vals, color=colors, edgecolor="black", lw=0.7)
    ax1.set_xscale("log")
    ax1.set_xlim(2e-4, 2.5)
    for idx, v in enumerate(vals):
        ax1.text(v * 1.15, idx, f"{v:.5f}%" if v < 0.01 else f"{v:.4f}%", va="center", fontsize=8.3, fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels(lbls, fontsize=8.6)
    ax1.invert_yaxis()
    ax1.set_xlabel(r"Effective Bayesian Jeffreys 95% Upper Limit $f_{95}$ [%] ($\gamma \geq 0.05$)")
    ax1.set_title("Stratified Milky Way Dyson-Sphere Upper Limits (*PDS 70 = YSO)", fontweight="bold")
    ax1.grid(axis="x", alpha=0.25, which="both")

    # Panel B: 522 Exoplanet Hosts Mid-IR Excess vs Distance + Radio Detections
    ax2 = fig.add_subplot(gs[0, 1])
    dists = np.array([ffloat(r["dist_pc"]) for r in exo_rows])
    ew = np.array([ffloat(r["e_w1_w3"]) for r in exo_rows])
    ok = np.isfinite(dists) & np.isfinite(ew)
    ax2.scatter(dists[ok], ew[ok], s=22, c="#43a047", alpha=0.65, edgecolors="#1b5e20", lw=0.4, label="Radio-Quiet Exoplanet Hosts")
    for r in exo_rows:
        if r.get("racs_flux_mjy") or (r.get("vlass_peak_snr") and float(r["vlass_peak_snr"]) >= 4.0):
            d_v, e_v = ffloat(r["dist_pc"]), ffloat(r["e_w1_w3"])
            if math.isfinite(d_v) and math.isfinite(e_v):
                ax2.scatter([d_v], [e_v], s=85, c="#e53935", marker="D", edgecolors="black", zorder=6)
                if r["hostname"] == "GJ 896 A":
                    ax2.annotate("GJ 896 A\n(VLASS 6.2σ)", (d_v, e_v), xytext=(-10, -28), textcoords="offset points", fontsize=8.0, color="#b71c1c", fontweight="bold")
                elif r["hostname"] == "Kepler-1513":
                    ax2.annotate("Kepler-1513", (d_v, e_v), xytext=(-36, 12), textcoords="offset points", fontsize=8.0, color="#b71c1c", fontweight="bold")
        if r["hostname"] == "PDS 70":
            ax2.scatter([ffloat(r["dist_pc"])], [ffloat(r["e_w1_w3"])], s=140, c="#8e24aa", marker="P", edgecolors="black", zorder=7, label="PDS 70 (Protoplanet Disk)")
            ax2.annotate("PDS 70", (ffloat(r["dist_pc"]), ffloat(r["e_w1_w3"])), xytext=(10, -2), textcoords="offset points", fontsize=8.8, color="#4a148c", fontweight="bold")
    ax2.axhline(1.0, color="#c62828", linestyle="--", lw=1.0, label="Dyson Excess Threshold (+1.0 mag)")
    ax2.set_xscale("log")
    ax2.set_xlim(2.5, 3500)
    ax2.set_ylim(-0.7, 2.95)
    ax2.set_xlabel("Distance [pc]")
    ax2.set_ylabel(r"Mid-IR Color Excess $E(W1 - W3)$ [mag]")
    ax2.set_title("522 NASA Exoplanet Hosts: IR Excess & RACS/VLASS Radio", fontweight="bold")
    ax2.scatter([], [], s=75, c="#e53935", marker="D", edgecolors="black", label="RACS/VLASS Radio Counterpart (7)")
    ax2.legend(loc="upper left", fontsize=8.0, framealpha=0.93)
    ax2.grid(alpha=0.25, which="both")

    fig.savefig(FIG21 / "fig5_n21_stratified_f95_and_exoplanets.png", bbox_inches="tight")
    plt.close(fig)


def fig6_progression(vet_json) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    stages = [
        "N1B DDF\n(2026-11-26)",
        "N5 Secular\n(2026-11-27)",
        "N21 MS Clean\n(2026-11-29)",
        "N21 AllWISE\n(2026-11-29)",
    ]
    n_stars = [260, 1083, 202219, 948750]
    f95_eff = [
        0.7427,
        0.1772,
        vet_json["bayesian_bounds"]["PRIMARY_MS_CLEAN"]["jeffreys_f95_eff_pct"],
        vet_json["bayesian_bounds"]["ALL_MATCHED_ALLWISE"]["jeffreys_f95_eff_pct"],
    ]
    cols = ["#78909c", "#546e7a", "#1e88e5", "#0d47a1"]
    x = np.arange(len(stages))
    ax1.bar(x, n_stars, color=cols, edgecolor="black", lw=0.8)
    ax1.set_yscale("log")
    ax1.set_ylim(100, 3.5e6)
    for i, v in enumerate(n_stars):
        lbl = f"{v/1000:.1f}k" if v >= 10000 else f"{v:,}"
        ax1.text(i, v * 1.22, lbl, ha="center", fontweight="bold", fontsize=9.5)
    ax1.set_xticks(x)
    ax1.set_xticklabels(stages)
    ax1.set_ylabel("Screened Stars [log scale]")
    ax1.set_title("SETIsearch Dyson/Mid-IR Sample Scaling (3,649x)", fontweight="bold")
    ax1.grid(axis="y", alpha=0.25, which="both")

    ax2.plot(x, f95_eff, "o-", color="#c62828", lw=2.3, markersize=8)
    ax2.set_yscale("log")
    ax2.set_ylim(2e-4, 2.5)
    for i, v in enumerate(f95_eff):
        off = 1.35 if i < 3 else 1.45
        ax2.text(i, v * off, f"{v:.5f}%" if v < 0.01 else f"{v:.4f}%", ha="center", fontweight="bold", fontsize=9.2, color="#b71c1c")
    ax2.set_xticks(x)
    ax2.set_xticklabels(stages)
    ax2.set_ylabel("Jeffreys 95% Upper Limit $f_{95}$ [%]")
    ax2.set_title("Cumulative Prevalence Constraint Tightening", fontweight="bold")
    ax2.grid(alpha=0.25, which="both")

    fig.tight_layout()
    fig.savefig(FIG21 / "fig6_n21_historic_dyson_progression.png", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    FIG21.mkdir(parents=True, exist_ok=True)
    sample_rows = list(csv.DictReader((RES21 / "N21_COLOR_COLOR_SAMPLE.csv").open(encoding="utf-8")))
    trig_vet = list(csv.DictReader((RES21 / "N21_STAGE2_TRIGGERS_VETTED.csv").open(encoding="utf-8")))
    exo_rows = list(csv.DictReader((RES21 / "N21_EXOPLANET_HOSTS_RADIO_DYSON.csv").open(encoding="utf-8")))
    heph_rows = list(csv.DictReader((RES21 / "N21_HEPHAISTOS7_BENCHMARK.csv").open(encoding="utf-8")))
    bench_rows = list(csv.DictReader((RES21 / "N21_INJECTION_BENCHMARK.csv").open(encoding="utf-8")))
    vet_json = json.loads((RES21 / "N21_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    cutouts_npz = np.load(RES21 / "n21_cutouts.npz")

    fig1_allsky_and_cmd(sample_rows, trig_vet, exo_rows)
    fig2_color_excess_and_seds(sample_rows, trig_vet, exo_rows, heph_rows)
    fig3_benchmark(bench_rows)
    fig4_forensic_gallery(trig_vet, cutouts_npz)
    fig5_stratified_and_exoplanets(vet_json, exo_rows)
    fig6_progression(vet_json)
    print("RENDERED 6 N21 FIGURES SUCCESSFULLY", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
