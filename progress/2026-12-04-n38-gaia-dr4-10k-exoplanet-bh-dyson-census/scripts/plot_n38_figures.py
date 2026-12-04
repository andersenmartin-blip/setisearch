#!/usr/bin/env python3
"""
Generate 6 publication-quality 300-DPI PNG figures for Spor N38
(SPOR_N38_GAIA_DR4_10K_EXOPLANET_BH_DYSON_CENSUS).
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
WS38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census"
RES38 = WS38 / "results"
FIG38 = WS38 / "figures"
N21_RES = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census/results"

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.2,
    "axes.labelsize": 10.2,
    "xtick.labelsize": 9.2,
    "ytick.labelsize": 9.2,
    "legend.fontsize": 8.3,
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


def fig1_allsky_and_cmd(sample_rows, vet_rows, heph_rows) -> None:
    fig = plt.figure(figsize=(15.0, 6.2))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.28, 1.0], wspace=0.22)

    ls = np.array([ffloat(r["l"]) for r in sample_rows])
    bs = np.array([ffloat(r["b"]) for r in sample_rows])
    is_exo = np.array([str(r["is_dr4_exo"]).lower() == "true" for r in sample_rows])
    is_tr = np.array([str(r["is_dr4_transit"]).lower() == "true" for r in sample_rows])
    is_bh = np.array([str(r["is_dr4_bh"]).lower() == "true" for r in sample_rows])
    is_clean = np.array([str(r["primary_dr4_clean"]).lower() == "true" for r in sample_rows])

    ax1 = fig.add_subplot(gs[0, 0])
    x_all, y_all = aitoff_xy(ls, bs)
    ax1.scatter(x_all[is_exo & (~is_clean)], y_all[is_exo & (~is_clean)], s=4.0, c="#b0bec5", alpha=0.45, label="DR4 Exoplanets (non-W3-clean, 5,981)", rasterized=True)
    ax1.scatter(x_all[is_exo & is_clean & (~is_tr)], y_all[is_exo & is_clean & (~is_tr)], s=7.0, c="#1e88e5", alpha=0.58, label="Clean DR4 Exoplanets (3,126)", rasterized=True)
    ax1.scatter(x_all[is_tr], y_all[is_tr], s=14.0, c="#43a047", alpha=0.75, label="DR4 Planetary Transits (996)", zorder=4)
    ax1.scatter(x_all[is_bh], y_all[is_bh], s=42.0, c="#e53935", marker="D", edgecolors="black", linewidths=0.55, label="Gaia DR4 Black Holes (120 matched)", zorder=5)

    yso_exo = [r for r in vet_rows if r["final_disposition"] == "KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST"]
    if yso_exo:
        yx, yy = aitoff_xy(np.array([ffloat(r["l"]) for r in yso_exo]), np.array([ffloat(r["b"]) for r in yso_exo]))
        ax1.scatter(yx, yy, s=110, c="#8e24aa", marker="*", edgecolors="black", lw=0.7, label=f"Protoplanetary Disk Exo Hosts ({len(yso_exo)})", zorder=6)

    lon_g = np.linspace(-180, 180, 300)
    for b_line, ls_st, alp in ((0.0, "--", 0.5), (5.0, ":", 0.45), (-5.0, ":", 0.45)):
        gx, gy = aitoff_xy(lon_g, np.full_like(lon_g, b_line))
        ax1.plot(gx, gy, color="#455a64", linestyle=ls_st, lw=0.9, alpha=alp)
    for b_edge in (-180.0, 180.0):
        bx, by = aitoff_xy(np.full(100, b_edge), np.linspace(-90, 90, 100))
        ax1.plot(bx, by, color="#90a4ae", lw=0.9)

    ax1.set_title("Gaia DR4 + AllWISE Sky Coverage (9,595 Matched Stars)", fontweight="bold")
    ax1.set_xlabel("Galactic Longitude l [Aitoff deg]")
    ax1.set_ylabel("Galactic Latitude b [Aitoff deg]")
    ax1.set_xlim(-178, 178)
    ax1.set_ylim(-102, 95)
    ax1.legend(loc="lower left", fontsize=7.5, framealpha=0.93, ncol=2)
    ax1.grid(alpha=0.25)

    # Panel B: Dereddened CMD
    ax2 = fig.add_subplot(gs[0, 1])
    bprp = np.array([ffloat(r["bp_rp_0"]) for r in sample_rows])
    mg = np.array([ffloat(r["abs_mg"]) for r in sample_rows])
    ok = np.isfinite(bprp) & np.isfinite(mg)
    ax2.scatter(bprp[ok & is_exo & (~is_clean)], mg[ok & is_exo & (~is_clean)], s=4.0, c="#cfd8dc", alpha=0.5, label="Exoplanets (all matched)", rasterized=True)
    ax2.scatter(bprp[ok & is_exo & is_clean], mg[ok & is_exo & is_clean], s=7.0, c="#1e88e5", alpha=0.55, label="Clean DR4 Exoplanets (3,494)", rasterized=True)
    ax2.scatter(bprp[ok & is_tr], mg[ok & is_tr], s=14.0, c="#43a047", alpha=0.72, label="Planetary Transits (996)", zorder=4)
    ax2.scatter(bprp[ok & is_bh], mg[ok & is_bh], s=42.0, c="#e53935", marker="D", edgecolors="black", lw=0.55, label="Gaia DR4 Black Holes (120)", zorder=5)

    xr1 = np.linspace(-0.4, 0.8, 40)
    xr2 = np.linspace(0.8, 3.8, 60)
    ax2.plot(xr1, np.full_like(xr1, 1.0), "k--", lw=1.1)
    ax2.plot(xr2, 2.5 * xr2 + 1.0, "k--", lw=1.1, label="MS / Giant Split")
    ax2.set_xlim(-0.5, 4.2)
    ax2.set_ylim(14.5, -8.5)
    ax2.set_xlabel(r"Dereddened Gaia Color $(BP - RP)_0$ [mag]")
    ax2.set_ylabel(r"Absolute Magnitude $M_G$ [mag]")
    ax2.set_title("Gaia DR4 Color-Magnitude Diagram (Exoplanets vs Black Holes)", fontweight="bold")
    ax2.legend(loc="lower left", fontsize=8.0, framealpha=0.93)
    ax2.grid(alpha=0.25)

    fig.savefig(FIG38 / "fig_n38_01_dr4_allsky_exo_bh_map.png", bbox_inches="tight")
    plt.close(fig)


def fig2_color_excess_and_locus(sample_rows, vet_rows, heph_rows) -> None:
    fig = plt.figure(figsize=(15.0, 6.0))
    gs = fig.add_gridspec(1, 2, wspace=0.23)

    ax1 = fig.add_subplot(gs[0, 0])
    clean_exo = [r for r in sample_rows if str(r["primary_dr4_clean"]).lower() == "true" and str(r["is_dr4_exo"]).lower() == "true"]
    all_bh = [r for r in sample_rows if str(r["is_dr4_bh"]).lower() == "true"]
    pre_exos = [r for r in vet_rows if str(r["is_dr4_exo"]).lower() == "true" and r["final_disposition"] == "KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST"]

    ax1.scatter([ffloat(r["bp_rp_0"]) for r in clean_exo], [ffloat(r["w1_w3_0"]) for r in clean_exo], s=7.0, c="#64b5f6", alpha=0.5, label="Clean DR4 Exoplanets (3,494)", rasterized=True)
    ax1.scatter([ffloat(r["bp_rp_0"]) for r in all_bh], [ffloat(r["w1_w3_0"]) for r in all_bh], s=36, c="#ef5350", marker="D", edgecolors="black", lw=0.5, label="Gaia DR4 Black Holes (120)", zorder=4)
    ax1.scatter([ffloat(r["bp_rp_0"]) for r in heph_rows], [ffloat(r["w1_w3_0"]) for r in heph_rows], s=85, c="#7b1fa2", marker="^", edgecolors="black", lw=0.7, label="Hephaistos II Positive Controls (A–G)", zorder=5)
    if pre_exos:
        ax1.scatter([ffloat(r["bp_rp_0"]) for r in pre_exos], [ffloat(r["w1_w3_0"]) for r in pre_exos], s=140, c="#ff9800", marker="*", edgecolors="black", lw=0.8, label="Vetted Protoplanetary Disk Exo Hosts (3)", zorder=6)

    ax1.axhline(1.0, color="#b71c1c", linestyle="--", lw=1.2, label="Stage 2 Excess Gate (+1.0 mag)")
    ax1.set_xlim(-0.5, 4.2)
    ax1.set_ylim(-1.0, 5.8)
    ax1.set_xlabel(r"Dereddened Gaia Color $(BP - RP)_0$ [mag]")
    ax1.set_ylabel(r"Mid-IR Color $(W1 - W3)_0$ [mag]")
    ax1.set_title("Mid-IR Color vs Photospheric Locus (A–G Controls & Exo/BH)", fontweight="bold")
    ax1.legend(loc="upper left", fontsize=7.9, framealpha=0.93)
    ax1.grid(alpha=0.25)

    # Panel B: E(W1-W3) vs Z_W1-W3 significance plane
    ax2 = fig.add_subplot(gs[0, 1])
    ew_ex = [ffloat(r["e_w1_w3"]) for r in clean_exo]
    zw_ex = [ffloat(r["z_w1_w3"]) for r in clean_exo]
    ax2.scatter(ew_ex, zw_ex, s=8.0, c="#1e88e5", alpha=0.5, label="Clean DR4 Exoplanets (3,494)", rasterized=True)

    vet_by_disp = {}
    for r in vet_rows:
        vet_by_disp.setdefault(r["final_disposition"], []).append(r)
    styles = {
        "BH_ACCRETION_OR_BINARY_DUST_EXCESS": ("#e53935", "D", "BH Emission/LPV/Be Disks (15)"),
        "KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST": ("#8e24aa", "*", "Exo Protoplanet Disks (3)"),
        "EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF": ("#fb8c00", "s", "DR4/Cutout Galaxy Blends (1)"),
        "NEARBY_OPTICAL_BLEND_IN_WISE_PSF": ("#00897b", "P", "Optical PSF Blends (4)"),
        "RADIO_AGN_OR_ACTIVE_STAR_CONTAMINANT": ("#6d4c41", "X", "Radio Active HD 90177 (1)"),
        "SUB_GATE_DEBRIS_OR_PHOTOSPHERIC_TAIL": ("#546e7a", "o", "Sub-Gate Tails / U-Limits (19)"),
    }
    for d, (col, mk, lbl) in styles.items():
        sub = vet_by_disp.get(d, [])
        if sub:
            sz = 150 if mk == "*" else 52
            ax2.scatter([ffloat(r["e_w1_w3"]) for r in sub], [ffloat(r["z_w1_w3"]) for r in sub], s=sz, c=col, marker=mk, edgecolors="black", lw=0.65, label=lbl, zorder=6)

    ax2.scatter([ffloat(r["e_w1_w3"]) for r in heph_rows], [ffloat(r["z_w1_w3"]) for r in heph_rows], s=80, c="#ab47bc", marker="^", edgecolors="black", lw=0.7, label="Hephaistos II (A–G)", zorder=7)
    ax2.axvline(1.0, color="#b71c1c", linestyle="--", lw=1.1)
    ax2.axhline(8.0, color="#b71c1c", linestyle=":", lw=1.1)
    ax2.fill_between([1.0, 6.0], 8.0, 56.0, color="#ffebee", alpha=0.45, zorder=0, label="Stage 2 Trigger Region (Clean Only)")
    ax2.set_xlim(-0.8, 5.6)
    ax2.set_ylim(-5.0, 55.0)
    ax2.set_xlabel(r"Locus-Subtracted Excess $E(W1 - W3)$ [mag]")
    ax2.set_ylabel(r"Significance $z_{W1-W3}$ [$\sigma$]")
    ax2.set_title("Stage 2 Gate & 43 Vetted Forensic Targets (0 Unresolved Clean ETI)", fontweight="bold")
    ax2.legend(loc="upper left", fontsize=7.5, framealpha=0.93)
    ax2.grid(alpha=0.25)

    fig.savefig(FIG38 / "fig_n38_02_color_excess_and_locus.png", bbox_inches="tight")
    plt.close(fig)


def fig3_benchmark_and_hephaistos(bench_rows, heph_rows) -> None:
    fig = plt.figure(figsize=(15.0, 5.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.35, 1.0], wspace=0.25)

    ax1 = fig.add_subplot(gs[0, 0])
    labels = [
        "Dyson\nγ=0.01\n(450)",
        "Dyson\nγ=0.05\n(600)",
        "Dyson\nγ=0.15\n(600)",
        "Dyson\nγ=0.30\n(600)",
        "Null\nPhoto.\n(250)",
        "W3 Spike\nArtif.\n(250)",
        "Reddened\nNo Shell\n(250)",
    ]
    rates = [float(r["n38_rate"]) * 100.0 for r in bench_rows]
    col_rates = [100.0 * float(r["color_only_detections"]) / max(1, int(r["trials"])) for r in bench_rows]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax1.bar(x - w / 2, rates, width=w, color=["#1e88e5"] * 4 + ["#43a047"] * 3, edgecolor="black", lw=0.7, label="Full 10-Band + Δχ² ≥ 25 Gate")
    b2 = ax1.bar(x + w / 2, col_rates, width=w, color="#90caf9", edgecolor="black", lw=0.7, hatch="//", label="W1−W3 Color-Excess Gate Only")

    for rect, val in zip(b1, rates):
        ax1.text(rect.get_x() + rect.get_width() * 0.42, val + 1.6, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    for rect, val, r_main in zip(b2, col_rates, rates):
        if val > 0.0:
            y_off = 7.2 if abs(val - r_main) < 1.0 else 1.6
            ax1.text(rect.get_x() + rect.get_width() * 0.62, val + y_off, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.4, color="#1565c0")

    ax1.axvline(3.5, color="#455a64", linestyle="--", lw=1.2)
    ax1.text(1.5, 111.5, "Positive Injections (2,250 trials, 150–500 K)", ha="center", fontsize=9.2, fontweight="bold", color="#0d47a1")
    ax1.text(5.0, 111.5, "Negative Controls (0.00% FPR)", ha="center", fontsize=9.2, fontweight="bold", color="#1b5e20")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 120)
    ax1.set_ylabel("Trigger / Detection Rate [%]")
    ax1.set_title("Spor N38 3,000-Trial Real-Data Benchmark", fontweight="bold")
    ax1.legend(loc="center right", fontsize=8.2, framealpha=0.93)
    ax1.grid(axis="y", alpha=0.25)

    # Panel B: Hephaistos II 7/7 recovery
    ax2 = fig.add_subplot(gs[0, 1])
    hlbls = [f"Heph {r['label']}\n(γ={float(r['gamma']):.3f})" for r in heph_rows]
    dchi = [float(r["delta_chi2"]) for r in heph_rows]
    cols_h = ["#7b1fa2" if str(r["dyson_sed_triggered"]).lower() == "true" else "#ba68c8" for r in heph_rows]
    xh = np.arange(len(hlbls))
    bars = ax2.bar(xh, dchi, color=cols_h, edgecolor="black", lw=0.7)
    ax2.axhline(25.0, color="#c62828", linestyle="--", lw=1.2, label="Strict Stage 2 Δχ² = 25 (5/7: A–E)")
    ax2.axhline(20.0, color="#43a047", linestyle=":", lw=1.4, label="SED Pre-Cand Δχ² = 20 (7/7: A–G)")
    for rect, v in zip(bars, dchi):
        ax2.text(rect.get_x() + rect.get_width() / 2, v + 5.0, f"{v:.1f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax2.set_xticks(xh)
    ax2.set_xticklabels(hlbls, fontsize=8.0)
    ax2.set_ylim(0, 315)
    ax2.set_ylabel(r"Two-Blackbody SED Improvement $\Delta\chi^2$")
    ax2.set_title("Project Hephaistos II Controls (7/7 IRSA Matched & SED Recovered)", fontweight="bold")
    ax2.legend(loc="upper right", fontsize=8.0, framealpha=0.93)
    ax2.grid(axis="y", alpha=0.25)

    fig.savefig(FIG38 / "fig_n38_03_injection_and_hephaistos_benchmark.png", bbox_inches="tight")
    plt.close(fig)


def fig4_sed_and_cutout_forensics(vet_rows, cutouts_npz) -> None:
    fig = plt.figure(figsize=(15.5, 9.2))
    gs = fig.add_gridspec(3, 5, width_ratios=[1.85, 0.15, 1.0, 1.0, 1.0], wspace=0.14, hspace=0.30)

    # Left big panel spanning all 3 rows: Showcase SEDs
    ax_sed = fig.add_subplot(gs[:, 0])
    waves = np.geomspace(0.4, 30.0, 220)
    w_bands = np.array([0.5036, 0.6218, 0.7769, 1.235, 1.662, 2.159, 3.3526, 4.6028, 11.5608, 22.0883])
    showcase = [
        ("Hephaistos A (146 pc, Tds=155K, g=0.087)", 3264.9, 155.1, 0.08672, 1.0, "#7b1fa2", "-"),
        ("CD-40 8434 / ASOI-05459 (TT* Exo, Tds=212K)", 4616.0, 211.6, 0.03671, 0.30, "#8e24aa", "--"),
        ("Gaia-BH DY Ori (pA* Binary Disk, Tds=436K)", 5955.5, 436.4, 0.31972, 0.08, "#e53935", "-."),
        ("Gaia-BH20 (Background Galaxy Blend, g=0.56)", 5213.0, 110.0, 0.12828, 0.022, "#fb8c00", ":"),
        ("HATS-26b / TROI-00118 (Sub-Gate F-Star, g=0.062)", 6000.5, 106.6, 0.06227, 0.006, "#1e88e5", "--"),
    ]
    for lbl, ts, tds, gam, sc, col, lst in showcase:
        om_s = 1.0 / float(bnu_jy(np.array([1.235]), ts)[0])
        om_d = (gam / (1.0 - gam)) * om_s * ((ts / tds) ** 4)
        f_tot = sc * (om_s * bnu_jy(waves, ts) + om_d * bnu_jy(waves, tds))
        f_star = sc * om_s * bnu_jy(waves, ts)
        ax_sed.loglog(waves, waves * f_tot, color=col, linestyle=lst, lw=2.0, label=lbl)
        ax_sed.loglog(waves, waves * f_star, color=col, linestyle=":", lw=0.9, alpha=0.45)
        pts = sc * (om_s * bnu_jy(w_bands, ts) + om_d * bnu_jy(w_bands, tds))
        ax_sed.scatter(w_bands, w_bands * pts, s=20, color=col, zorder=5)

    for bname, bw in [("J", 1.24), ("W1", 3.35), ("W3", 11.56), ("W4", 22.09)]:
        ax_sed.axvline(bw, color="#b0bec5", linestyle="--", lw=0.8)
        ax_sed.text(bw, 12.2, bname, ha="center", fontsize=8.5, fontweight="bold", color="#37474f")
    ax_sed.set_xlim(0.4, 28.0)
    ax_sed.set_ylim(2e-5, 22.0)
    ax_sed.set_xlabel(r"Wavelength $\lambda$ [$\mu$m]")
    ax_sed.set_ylabel(r"Normalized $\lambda F_\lambda$ [rel., staggered]")
    ax_sed.set_title("10-Band SEDs: Controls, Protoplanetary Exo & BH Binaries", fontweight="bold")
    ax_sed.legend(loc="lower left", fontsize=7.7, framealpha=0.93)
    ax_sed.grid(alpha=0.25, which="both")

    # Right 3x3 Cutout Gallery for 3 key vetted targets with LS-DR10 + unWISE + VLASS
    by_sid = {int(r["source_id"]): r for r in vet_rows}
    gallery_sids = [
        (3010079420827501440, "ASOI-03600 (M YSO Exo)\nE=1.35, VLASS=3.3σ"),
        (4379829841110312704, "BH IRAS 17004-0151\nAB*/LPV, E=2.33, VLASS=2.0σ"),
        (4998260635873407104, "ASOI-08066 (Sub-Gate M)\nE=1.16, W3 SNR=6.8, VLASS=2.7σ"),
    ]
    for r_idx, (sid, title_txt) in enumerate(gallery_sids):
        for c_idx, (pref, col_title, cmap) in enumerate([
            ("ls", "LS DR10 Optical", "viridis"),
            ("uw", "unWISE mid-IR", "inferno"),
            ("vl", "VLASS 3 GHz", "magma"),
        ]):
            ax = fig.add_subplot(gs[r_idx, c_idx + 2])
            k = f"{pref}_{sid}"
            if k in cutouts_npz:
                img = cutouts_npz[k].astype(float)
                img = np.nan_to_num(img, nan=float(np.nanmedian(img)) if np.any(np.isfinite(img)) else 0.0)
                lo, hi = np.percentile(img, [5.0, 99.3])
                if hi <= lo:
                    hi = lo + 1e-6
                ax.imshow(np.clip(img, lo, hi), origin="lower", cmap=cmap)
                h, w = img.shape
                ax.plot(w / 2.0, h / 2.0, "+", color="#00e5ff", markersize=10, markeredgewidth=1.4)
            else:
                ax.text(0.5, 0.5, "N/A", ha="center", va="center", transform=ax.transAxes)
            ax.set_xticks([])
            ax.set_yticks([])
            if r_idx == 0:
                ax.set_title(col_title, fontweight="bold", fontsize=9.8)
            if c_idx == 0:
                ax.set_ylabel(title_txt, fontsize=8.0, fontweight="bold", labelpad=6)

    fig.suptitle("Spor N38 Stage 3 Spectral Energy Distributions & Multi-Survey Cutouts", fontsize=12.8, fontweight="bold", y=0.98)
    fig.savefig(FIG38 / "fig_n38_04_sed_and_cutout_forensics.png", bbox_inches="tight")
    plt.close(fig)


def fig5_bh126_dyson_radio_census(bh_rows, vet_rows) -> None:
    fig = plt.figure(figsize=(15.0, 5.9))
    gs = fig.add_gridspec(1, 2, wspace=0.25)
    vet_map = {int(r["source_id"]): r["final_disposition"] for r in vet_rows}

    ax1 = fig.add_subplot(gs[0, 0])
    disp_styles = {
        "BH_ACCRETION_OR_BINARY_DUST_EXCESS": ("#e53935", "D", "Em*/Be/LPV Binary Disks (15)"),
        "EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF": ("#fb8c00", "s", "Galaxy Blend (Gaia-BH20, 1)"),
        "NEARBY_OPTICAL_BLEND_IN_WISE_PSF": ("#00897b", "P", "Optical PSF Blends (4)"),
        "RADIO_AGN_OR_ACTIVE_STAR_CONTAMINANT": ("#6d4c41", "X", "Radio Active HD 90177 (1)"),
        "SUB_GATE_DEBRIS_OR_PHOTOSPHERIC_TAIL": ("#546e7a", "o", "W3 SNR<5 U-Flag Tails (8)"),
        "PHOTOSPHERIC_CLEAN": ("#1e88e5", "o", "Photospheric Clean BHs (91)"),
    }
    grouped: dict[str, list[tuple[float, float, str]]] = {k: [] for k in disp_styles}
    for r in bh_rows:
        sid = int(r["source_id"])
        m2 = ffloat(r["bh_m2"])
        ew = ffloat(r["e_w1_w3"])
        if not (math.isfinite(m2) and math.isfinite(ew)):
            continue
        d = vet_map.get(sid, "PHOTOSPHERIC_CLEAN")
        grouped.setdefault(d, grouped["PHOTOSPHERIC_CLEAN"]).append((m2, ew, r.get("bh_name") or str(sid)))

    for d, (col, mk, lbl) in disp_styles.items():
        pts = grouped.get(d, [])
        if pts:
            ax1.scatter([p[0] for p in pts], [p[1] for p in pts], s=42 if d != "PHOTOSPHERIC_CLEAN" else 22, c=col, marker=mk, edgecolors="black", lw=0.5, alpha=0.85, label=lbl, zorder=5 if d != "PHOTOSPHERIC_CLEAN" else 3)

    # Annotate Gaia-BH1, BH2, BH3, BH20 with crisp leader arrows
    bh_annots = {
        "Gaia-BH1": (1.28, -0.58),
        "Gaia-BH2": (1.25, 0.52),
        "Gaia-BH3": (1.35, -0.20),
        "Gaia-BH20": (1.18, 2.20),
    }
    for r in bh_rows:
        nm = r.get("bh_name", "")
        if nm in bh_annots:
            m2, ew = ffloat(r["bh_m2"]), ffloat(r["e_w1_w3"])
            if math.isfinite(m2) and math.isfinite(ew):
                xm, dy = bh_annots[nm]
                ax1.annotate(
                    nm, (m2, ew), xytext=(m2 * xm, ew + dy),
                    arrowprops=dict(arrowstyle="-", color="#37474f", lw=0.75),
                    fontsize=8.0, fontweight="bold", color="#263238",
                )

    ax1.axhline(1.0, color="#b71c1c", linestyle="--", lw=1.1, label="Dyson Excess Threshold (+1.0 mag)")
    ax1.set_xscale("log")
    ax1.set_xlim(2.5, 25.0)
    ax1.set_ylim(-0.9, 5.6)
    ax1.set_xlabel(r"Dark Companion Mass $M_2$ [$M_\odot$]")
    ax1.set_ylabel(r"Mid-IR Color Excess $E(W1 - W3)$ [mag]")
    ax1.set_title("Gaia DR4 Black-Hole Census (120 Matched): M2 vs Mid-IR Excess", fontweight="bold")
    ax1.legend(loc="upper left", fontsize=7.6, framealpha=0.93)
    ax1.grid(alpha=0.25, which="both")

    # Panel B: 5sig Gamma sensitivity vs distance + VLASS/RACS overlay
    ax2 = fig.add_subplot(gs[0, 1])
    dists = np.array([ffloat(r["dist_pc"]) for r in bh_rows])
    gams = np.array([ffloat(r["gamma_5sig_300k"]) for r in bh_rows])
    ok = np.isfinite(dists) & np.isfinite(gams)
    ax2.scatter(dists[ok], gams[ok], s=28, c="#1e88e5", alpha=0.72, edgecolors="black", lw=0.4, label=f"300K 5σ Sensitivity Limit (N={int(np.sum(ok))}, med={np.median(gams[ok]):.4f})")
    vlass_ok = ok & np.array([str(r["vlass_covered"]).lower() == "true" for r in bh_rows])
    ax2.scatter(dists[vlass_ok], gams[vlass_ok], s=55, facecolors="none", edgecolors="#43a047", lw=1.0, label=f"VLASS 3 GHz Quiet (<5σ, N={int(np.sum(vlass_ok))})")
    for r in bh_rows:
        if r.get("racs_flux_mjy"):
            d_v, g_v = ffloat(r["dist_pc"]), ffloat(r["gamma_5sig_300k"])
            if math.isfinite(d_v) and math.isfinite(g_v):
                ax2.scatter([d_v], [g_v], s=110, c="#e53935", marker="D", edgecolors="black", zorder=6)
                lbl_r = r.get("bh_name") or "HD 90177"
                xy_off = (-110, -24) if "HD 90177" in lbl_r else (-52, 18)
                ax2.annotate(
                    f"{lbl_r} ({float(r['racs_flux_mjy']):.2f} mJy)",
                    (d_v, g_v), xytext=xy_off, textcoords="offset points",
                    arrowprops=dict(arrowstyle="->", color="#b71c1c", lw=1.0),
                    fontsize=8.0, fontweight="bold", color="#b71c1c",
                )
    ax2.scatter([], [], s=85, c="#e53935", marker="D", edgecolors="black", label="CASDA RACS Match (2)")
    ax2.axhline(0.05, color="#c62828", linestyle="--", lw=1.1, label="5% Dyson Luminosity Benchmark (γ = 0.05)")
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlim(140, 12000)
    ax2.set_ylim(3e-5, 0.35)
    ax2.set_xlabel("Gaia DR4 Distance [pc]")
    ax2.set_ylabel(r"5σ 300 K Dyson Shell Sensitivity $\gamma_{5\sigma}$")
    ax2.set_title("Gaia DR4 Black Holes: Mid-IR Sensitivity & Radio Vetting", fontweight="bold")
    ax2.legend(loc="lower right", fontsize=7.8, framealpha=0.93)
    ax2.grid(alpha=0.25, which="both")

    fig.savefig(FIG38 / "fig_n38_05_bh126_dyson_radio_census.png", bbox_inches="tight")
    plt.close(fig)


def fig6_prevalence_landscape(vet_json) -> None:
    fig = plt.figure(figsize=(15.0, 5.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.28, 1.0], wspace=0.26)
    bb = vet_json["bayesian_bounds"]

    ax1 = fig.add_subplot(gs[0, 0])
    keys = [
        ("COMBINED_N21_N38_EXOPLANET_MATCHED", "United N21+N38 Exoplanets (9,936, k=0)"),
        ("DR4_EXO_ALL_MATCHED", "DR4 Exoplanets All Matched (9,475, k=0)"),
        ("DR4_EXO_BRAND_NEW_VS_N21_MATCHED", "Brand-New DR4 Exo vs N21 (8,639, k=0)"),
        ("DR4_EXO_CLEAN_SENS_G05", "DR4 Exo Sens-Constrained γ≤0.05 (4,264, k=0)"),
        ("COMBINED_N21_N38_EXOPLANET_CLEAN", "United N21+N38 Exo Clean (3,727, k=0)"),
        ("DR4_EXO_CLEAN", "DR4 Exoplanets W3-Clean (3,494, k=0)"),
        ("CLEAN_DIST_LE_500PC", "Clean DR4 d ≤ 500 pc (3,111, k=0)"),
        ("CLEAN_MS_G_SOLAR", "Clean MS G-Type Solar Analogs (1,267, k=0)"),
        ("DR4_TRANSIT_ALL_MATCHED", "DR4 Transiting Exoplanets (996, k=0)"),
        ("DR4_BH_ALL_MATCHED", "Gaia DR4 Black-Hole Binaries (120, k=0)"),
        ("DR4_BH_CLEAN_SENS_G05", "DR4 BH Binaries Sens γ≤0.05 (43, k=0)"),
    ]
    vals = [bb[k]["jeffreys_f95_eff_pct"] for k, _ in keys]
    lbls = [lbl for _, lbl in keys]
    cols = ["#1b5e20" if "COMBINED" in k else ("#e53935" if "BH" in k else "#1e88e5") for k, _ in keys]
    y = np.arange(len(keys))
    ax1.barh(y, vals, color=cols, edgecolor="black", lw=0.7)
    ax1.set_xscale("log")
    ax1.set_xlim(0.01, 20.0)
    for idx, v in enumerate(vals):
        ax1.text(v * 1.15, idx, f"{v:.5f}%" if v < 0.1 else f"{v:.4f}%", va="center", fontsize=8.1, fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels(lbls, fontsize=8.4)
    ax1.invert_yaxis()
    ax1.set_xlabel(r"Effective Bayesian Jeffreys 95% Upper Bound $f_{95}$ [%] ($\gamma \geq 0.05$)")
    ax1.set_title("Spor N38 Stratified Exoplanet & Black-Hole Prevalence Bounds", fontweight="bold")
    ax1.grid(axis="x", alpha=0.25, which="both")

    # Panel B: Exoplanet Dyson-Sphere Bound Scaling (N21 vs N38 vs United N21+N38)
    ax2 = fig.add_subplot(gs[0, 1])
    stages = ["N21 NASA\nExoplanets\n(522)", "N38 DR4 Clean\nW3-Detected\n(3,494)", "N38 DR4 Clean\nSens γ≤0.05\n(4,264)", "United N21+N38\nExoplanets\n(9,936)"]
    n_exo = [522, bb["DR4_EXO_CLEAN"]["n_stars"], bb["DR4_EXO_CLEAN_SENS_G05"]["n_stars"], bb["COMBINED_N21_N38_EXOPLANET_MATCHED"]["n_stars"]]
    f95_exo = [0.37017, bb["DR4_EXO_CLEAN"]["jeffreys_f95_eff_pct"], bb["DR4_EXO_CLEAN_SENS_G05"]["jeffreys_f95_eff_pct"], bb["COMBINED_N21_N38_EXOPLANET_MATCHED"]["jeffreys_f95_eff_pct"]]
    xp = np.arange(len(stages))
    b_cols = ["#78909c", "#42a5f5", "#1e88e5", "#2e7d32"]
    ax2.plot(xp, f95_exo, "o-", color="#c62828", lw=2.3, markersize=9, zorder=5, label="Jeffreys f95 (Eff., %)")
    ax2.set_yscale("log")
    ax2.set_xlim(-0.45, 3.65)
    ax2.set_ylim(0.01, 1.15)
    pt_offsets = [(10, 12), (26, 9), (14, 12), (10, 12)]
    for i, (n_v, f_v) in enumerate(zip(n_exo, f95_exo)):
        va_v = "top" if pt_offsets[i][1] < 0 else "bottom"
        ax2.annotate(
            f"{f_v:.5f}%\n(N={n_v:,})",
            (i, f_v), xytext=pt_offsets[i], textcoords="offset points",
            ha="center", va=va_v, fontsize=8.2, fontweight="bold",
            color="#b71c1c" if i < 3 else "#1b5e20",
        )
    ax2.set_xticks(xp)
    ax2.set_xticklabels(stages, fontsize=8.4)
    ax2.set_ylabel(r"Exoplanet-Host Jeffreys $f_{95}$ [%]")
    ax2.set_title("17.5x Tighter Exoplanet Dyson-Sphere Upper Limit (N21 -> N38)", fontweight="bold")
    ax2.grid(alpha=0.25, which="both")
    ax2.annotate("17.5x Improvement\n0.370% -> 0.021%", xy=(2.95, f95_exo[3]), xytext=(1.55, 0.015),
                 arrowprops=dict(arrowstyle="->", color="#1b5e20", lw=1.6), fontsize=8.8, fontweight="bold", color="#1b5e20")

    fig.savefig(FIG38 / "fig_n38_06_exoplanet_dyson_prevalence_landscape.png", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    FIG38.mkdir(parents=True, exist_ok=True)
    sample_rows = list(csv.DictReader((RES38 / "N38_COLOR_COLOR_SAMPLE.csv").open(encoding="utf-8")))
    vet_rows = list(csv.DictReader((RES38 / "N38_STAGE2_TRIGGERS_VETTED.csv").open(encoding="utf-8")))
    bh_rows = list(csv.DictReader((RES38 / "N38_BH_126_RADIO_DYSON.csv").open(encoding="utf-8")))
    heph_rows = list(csv.DictReader((RES38 / "N38_HEPHAISTOS7_BENCHMARK.csv").open(encoding="utf-8")))
    bench_rows = list(csv.DictReader((RES38 / "N38_INJECTION_BENCHMARK.csv").open(encoding="utf-8")))
    vet_json = json.loads((RES38 / "N38_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    cutouts_npz = np.load(RES38 / "n38_cutouts.npz")

    fig1_allsky_and_cmd(sample_rows, vet_rows, heph_rows)
    fig2_color_excess_and_locus(sample_rows, vet_rows, heph_rows)
    fig3_benchmark_and_hephaistos(bench_rows, heph_rows)
    fig4_sed_and_cutout_forensics(vet_rows, cutouts_npz)
    fig5_bh126_dyson_radio_census(bh_rows, vet_rows)
    fig6_prevalence_landscape(vet_json)
    print("RENDERED 6 N38 FIGURES SUCCESSFULLY", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
