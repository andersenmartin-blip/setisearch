#!/usr/bin/env python3
"""Render 4 publication-quality 300-DPI PNG figures for Spor N24-PREP:
Gaia DR4 (Dec 2, 2026) x Breakthrough Listen Information-Bearing Radio-SETI Readiness.
"""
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
WS24 = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness"
RES = WS24 / "results"
FIG = WS24 / "figures"

plt.rcParams.update({
    "font.size": 10.5,
    "axes.titlesize": 12.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def is_true(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes")


def to_aitoff_rad(ra_deg_list, dec_deg_list):
    ras = np.array([float(x) for x in ra_deg_list])
    ras = np.where(ras > 180.0, ras - 360.0, ras)
    decs = np.array([float(x) for x in dec_deg_list])
    return np.radians(ras), np.radians(decs)


def fig01_sky_and_etz(cat_rows: list[dict], s0: dict) -> Path:
    fig = plt.figure(figsize=(11.6, 5.8), constrained_layout=True)
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, alpha=0.28)

    # Ecliptic plane curve (Earth Transit Zone centerline +/- 0.267 deg)
    eps = math.radians(23.4392911)
    lam = np.linspace(0, 2 * np.pi, 720)
    ra_ecl = np.degrees(np.arctan2(np.sin(lam) * math.cos(eps), np.cos(lam))) % 360.0
    dec_ecl = np.degrees(np.arcsin(np.sin(lam) * math.sin(eps)))
    order = np.argsort(np.where(ra_ecl > 180.0, ra_ecl - 360.0, ra_ecl))
    rx_e, dx_e = to_aitoff_rad(ra_ecl[order], dec_ecl[order])
    ax.plot(rx_e, dx_e, color="#d97706", lw=2.0, ls="-", alpha=0.85, label="Ecliptic Centerline (Earth Transit Zone, |beta| <= 0.267 deg)")

    bg = [r for r in cat_rows if not is_true(r["etz_any_5kyr"]) and not is_true(r["covered_any_prior_radio"]) and not is_true(r["has_parkes_s_name"])]
    pk = [r for r in cat_rows if is_true(r["has_parkes_s_name"]) and not is_true(r["covered_any_prior_radio"])]
    cov = [r for r in cat_rows if is_true(r["covered_any_prior_radio"])]
    etz = [r for r in cat_rows if is_true(r["etz_any_5kyr"])]

    r_bg, d_bg = to_aitoff_rad([r["ra_deg"] for r in bg], [r["dec_deg"] for r in bg])
    ax.scatter(r_bg, d_bg, s=4, c="#64748b", alpha=0.32, rasterized=True, label=f"Master BL x Gaia DR3 Untouched ({len(bg)} shown)")

    r_pk, d_pk = to_aitoff_rad([r["ra_deg"] for r in pk], [r["dec_deg"] for r in pk])
    ax.scatter(r_pk, d_pk, s=22, c="#0ea5e9", alpha=0.80, edgecolors="#0369a1", lw=0.4, label=f"Untouched Parkes South *_S ({len(pk)} matched)")

    r_cov, d_cov = to_aitoff_rad([r["ra_deg"] for r in cov], [r["dec_deg"] for r in cov])
    ax.scatter(r_cov, d_cov, s=34, c="#10b981", marker="^", alpha=0.90, edgecolors="#065f46", lw=0.5, label=f"Prior N10-N23 Radio-Scanned ({len(cov)} matched)")

    r_etz, d_etz = to_aitoff_rad([r["ra_deg"] for r in etz], [r["dec_deg"] for r in etz])
    ax.scatter(r_etz, d_etz, s=95, c="#ef4444", marker="*", edgecolors="#7f1d1d", lw=0.7, zorder=6,
               label=f"Earth Transit Zone +/-5 kyr ({s0['etz_any_5kyr_total']} total; {s0['etz_now_total']} active now)")

    ax.set_title(
        f"Master Breakthrough Listen x Gaia DR3 Catalog ({s0['bl_gaia_dr3_matched_total']} Stars) & Earth Transit Zone (ETZ)",
        pad=18,
    )
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=2, fontsize=9.0, frameon=True)
    out = FIG / "fig_n24_01_bl_gaia_master_sky_and_etz.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig02_ruwe_discovery_space(cat_rows: list[dict], s0: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.2), constrained_layout=True)

    # Panel 1: RUWE vs Distance <= 100 pc
    near = [r for r in cat_rows if r["dist_pc"] != "" and float(r["dist_pc"]) <= 100.0 and r["ruwe"] != ""]
    norm_pts = [r for r in near if float(r["ruwe"]) < 1.4 and not is_true(r["pre_dr4_exoplanet_host"])]
    exo_pts = [r for r in near if is_true(r["pre_dr4_exoplanet_host"])]
    hi_pts = [r for r in near if float(r["ruwe"]) >= 1.4 and not is_true(r["pre_dr4_exoplanet_host"])]
    etz_pts = [r for r in near if is_true(r["etz_any_5kyr"])]

    ax1.scatter([float(r["dist_pc"]) for r in norm_pts], [min(25.0, float(r["ruwe"])) for r in norm_pts],
                s=10, c="#94a3b8", alpha=0.40, label=f"Standard RUWE < 1.4 ({len(norm_pts)} <= 100 pc)")
    ax1.scatter([float(r["dist_pc"]) for r in hi_pts], [min(25.0, float(r["ruwe"])) for r in hi_pts],
                s=22, c="#7c3aed", alpha=0.72, label=f"High RUWE >= 1.4 Pre-DR4 ({len(hi_pts)} <= 100 pc)")
    ax1.scatter([float(r["dist_pc"]) for r in exo_pts], [min(25.0, float(r["ruwe"])) for r in exo_pts],
                s=36, c="#0284c7", marker="D", alpha=0.85, edgecolors="#0c4a6e", lw=0.5, label=f"Pre-DR4 Exoplanet Hosts ({len(exo_pts)} <= 100 pc)")
    ax1.scatter([float(r["dist_pc"]) for r in etz_pts], [min(25.0, float(r["ruwe"])) for r in etz_pts],
                s=90, c="#ef4444", marker="*", edgecolors="#7f1d1d", zorder=6, label=f"ETZ +/-5 kyr ({len(etz_pts)} <= 100 pc)")

    ax1.axhline(1.4, color="#7c3aed", ls="--", lw=1.4, label="DR4 Astrometric Acceleration/Companion Threshold (RUWE=1.4)")
    ax1.axvline(50.0, color="#0f766e", ls=":", lw=1.3)
    ax1.axhspan(1.4, 28.0, xmin=0.0, xmax=0.50, color="#f3e8ff", alpha=0.35, zorder=0)
    ax1.text(2.5, 22.0, f"Prime DR4 Discovery Zone\n(<= 50 pc, RUWE >= 1.4):\n{s0['dr3_high_ruwe_ge_1p4_le_50pc_untouched']} untouched BL stars",
             fontsize=8.8, fontweight="bold", color="#581c87", bbox=dict(boxstyle="round,pad=0.35", facecolor="#faf5ff", edgecolor="#7c3aed"))

    ax1.set_yscale("log")
    ax1.set_xlim(0, 102)
    ax1.set_ylim(0.55, 36.0)
    ax1.set_xlabel("Gaia DR3 Distance (pc)")
    ax1.set_ylabel("Gaia DR3 RUWE (capped at 25 for display)")
    ax1.set_title("Pre-DR4 Astrometric Anomaly Space in Breakthrough Listen")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.6, frameon=True)

    # Panel 2: Key Discovery Pool Counts Ready for Dec 2 Gaia DR4 Cross-Match
    cats = [
        ("Matched BL x Gaia\nUntouched Stars", s0["untouched_stars_total"], "#3b82f6"),
        ("Untouched Parkes\nSouth <= 50 pc", s0["parkes_s_le_50pc_untouched"], "#0ea5e9"),
        ("DR3 Non-Single\nStars (NSS Baseline)", s0["dr3_nss_any_matched"], "#6366f1"),
        ("Pre-DR4 Confirmed\nExoplanet Hosts", s0["pre_dr4_exoplanet_hosts_matched"], "#14b8a6"),
        ("High RUWE >= 1.4\n(<= 50 pc Untouched)", s0["dr3_high_ruwe_ge_1p4_le_50pc_untouched"], "#7c3aed"),
        ("ETZ Corridor\n(|beta| <= 1 deg)", s0["etz_corridor_1deg_now_total"], "#f59e0b"),
        ("Earth Transit Zone\n(+/- 5 kyr Untouched)", s0["etz_any_5kyr_untouched"], "#ef4444"),
    ]
    labels = [c[0] for c in cats][::-1]
    vals = [c[1] for c in cats][::-1]
    cols = [c[2] for c in cats][::-1]
    y = np.arange(len(labels))
    bars = ax2.barh(y, vals, color=cols, alpha=0.88, edgecolor="#1e293b", lw=0.6)
    ax2.set_xscale("log")
    ax2.set_xlim(10, max(vals) * 3.5)
    for b, v in zip(bars, vals):
        ax2.text(v * 1.15, b.get_y() + b.get_height() / 2, f"{v:,}", va="center", fontsize=9.2, fontweight="bold")
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=9.2)
    ax2.set_xlabel("Star Count (Log Scale)")
    ax2.set_title("Gaia DR4 Pre-Indexed BL Target Pools")

    out = FIG / "fig_n24_02_ruwe_nss_pre_dr4_discovery_space.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig03_multiband_readiness(s1: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), constrained_layout=True)

    # Panel 1: Priority Cohort & Telescope Readiness out of 250 Pre-Indexed Stars
    coh_map = [
        ("COHORT_A_ETZ_ACTIVE_OR_5KYR", "Cohort A: ETZ\n(+/- 5 kyr)", "#ef4444"),
        ("COHORT_B_PARKES_SOUTHERN_NEARBY", "Cohort B: Parkes\nSouth <= 50 pc", "#0ea5e9"),
        ("COHORT_C_NEARBY_HIGH_RUWE_PRE_DR4", "Cohort C: High RUWE\n<= 50 pc", "#7c3aed"),
        ("COHORT_D_NEARBY_SOLAR_AND_EXO_HOSTS", "Cohort D: Nearby\nHosts <= 25 pc", "#10b981"),
    ]
    c_labels = [c[1] for c in coh_map]
    c_vals = [s1["cohort_counts"].get(c[0], 0) for c in coh_map]
    c_cols = [c[2] for c in coh_map]
    x1 = np.arange(len(c_labels))
    b1 = ax1.bar(x1, c_vals, color=c_cols, alpha=0.88, edgecolor="#1e293b")
    for r, v in zip(b1, c_vals):
        ax1.text(r.get_x() + r.get_width() / 2, v + 1.8, str(v), ha="center", va="bottom", fontweight="bold", fontsize=10.0)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(c_labels, fontsize=9.3)
    ax1.set_ylim(0, max(c_vals) * 1.24)
    ax1.set_ylabel("Pre-Indexed Untouched Targets")
    ax1.set_title(f"Top {s1['priority_targets_queried']} Pre-Indexed Untouched Priority Targets")
    ax1.text(0.03, 0.94, f"Live BL API Coverage:\n{s1['targets_with_any_radio_files']}/{s1['priority_targets_queried']} w/ archived files\nGBT={s1['telescope_counts']['GBT']} | Parkes={s1['telescope_counts']['Parkes']}",
             transform=ax1.transAxes, va="top", fontsize=8.8, bbox=dict(boxstyle="round,pad=0.35", facecolor="#f0f9ff", edgecolor="#0284c7"))

    # Panel 2: Radio Band & Information-Mode Coverage
    modes = [
        ("L-Band\n1.1-1.9\nGHz", s1["band_counts"]["L"], "#2563eb"),
        ("S-Band\n1.9-3.8\nGHz", s1["band_counts"]["S"], "#0891b2"),
        ("C-Band\n3.8-8.0\nGHz", s1["band_counts"]["C"], "#0d9488"),
        ("X-Band\n8.0-12.5\nGHz", s1["band_counts"]["X"], "#4f46e5"),
        ("Fine-Freq\nN22\nG1-G4", s1["targets_with_fine_h5"], "#ea580c"),
        ("Sub-ms\nN23\nP1-P4", s1["targets_with_subms_h5"], "#dc2626"),
        ("Dual-Mode\nBoth\nReady", s1["targets_with_dual_mode"], "#16a34a"),
    ]
    m_labels = [m[0] for m in modes]
    m_vals = [m[1] for m in modes]
    m_cols = [m[2] for m in modes]
    x2 = np.arange(len(m_labels))
    b2 = ax2.bar(x2, m_vals, color=m_cols, alpha=0.88, edgecolor="#1e293b")
    for r, v in zip(b2, m_vals):
        ax2.text(r.get_x() + r.get_width() / 2, v + 3.0, str(v), ha="center", va="bottom", fontweight="bold", fontsize=9.2)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(m_labels, fontsize=8.8)
    ax2.set_ylim(0, max(m_vals) * 1.18 if max(m_vals) > 0 else 10)
    ax2.set_ylabel("Targets Available")
    ax2.set_title("Multi-Band & Info-Channel Readiness (Metadata)")

    out = FIG / "fig_n24_03_bl_multiband_radio_readiness.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig04_architecture_and_dryrun(dr3_sum: dict, launch_man: dict, probe: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), gridspec_kw={"width_ratios": [1.05, 1.0]}, constrained_layout=True)

    # Left Panel: Clean Dec 2 Day-Zero Execution Pipeline Diagram
    ax1.axis("off")
    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 10)
    ax1.set_title("Dec 2, 2026 Day-Zero Gaia DR4 -> BL Radio Pipeline", pad=8)

    n_ok_m = sum(1 for m in probe["mirrors"] if m["has_gaiadr3"] or m["has_gaiadr4"])
    boxes = [
        (5.0, 8.6, "1. Gaia DR4 4-Mirror Failover Client\n(ESA -> ARI -> AIP -> VizieR | HTML Guard + VOTABLE)\n" + f"Probe Verified Today: {n_ok_m}/4 Mirrors Healthy; DR4 Cutover Guarded", "#eff6ff", "#1d4ed8"),
        (5.0, 6.4, "2. Day-Zero Exoplanet + NSS + 6D ETZ Ranker\n(dr3_neighbourhood + nss_masses.exoplanet_hrd_proba + orbits)\n" + f"Dry-Run DR3 Verified: {dr3_sum['targets_matched']:,} BL Stars Ranked ({dr3_sum['untouched_targets_matched']:,} Untouched)", "#f5f3ff", "#6d28d9"),
        (5.0, 4.2, "3. HTTP-Range Blind-Lock Radio Launcher\n(ABACAD >= 300\" Exclusion + HEAD 200 + HDF5 Header Check)\n" + f"Live Dry-Run Verified: {launch_man['verified_stars_count']} Stars / {launch_man['verified_scans_total']} Scans ({launch_man['total_remote_gib']} GiB, 0 Disk)", "#ecfdf5", "#047857"),
        (5.0, 2.0, "4. Dual Information-Bearing Radio Detectors + Stage 3\nN22 Fine G1-G4 (Modulated/OOK) + N23 Sub-ms P1-P4 (349.5 us)\nPure-Stdlib 12/12 Audit + Forensic OFF-Scan & DM-Bowtie Vetting", "#fff7ed", "#c2410c"),
    ]
    for cx, cy, txt, fc, ec in boxes:
        ax1.text(cx, cy, txt, ha="center", va="center", fontsize=8.8, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.55", facecolor=fc, edgecolor=ec, lw=1.6))
    for y_top, y_bot in [(7.75, 7.20), (5.55, 5.00), (3.35, 2.80)]:
        ax1.annotate("", xy=(5.0, y_bot), xytext=(5.0, y_top), arrowprops=dict(arrowstyle="->", lw=2.2, color="#334155"))

    # Right Panel: Verified Dry-Run DR3 Tier Breakdown & Verified Radio Cadences
    tc = dr3_sum["tier_counts"]
    tiers = [
        ("Tier 1: Exoplanet\nCandidate Match", tc.get("TIER_1_NEW_GAIA_EXOPLANET_CANDIDATE", 0), "#dc2626"),
        ("Tier 2: ETZ Active\nor +/- 5 kyr", tc.get("TIER_2_ETZ_ACTIVE_OR_5KYR", 0), "#f59e0b"),
        ("Tier 3: NSS Orbit /\nAccel (<= 50 pc)", tc.get("TIER_3_NEW_NSS_ORBIT_OR_ACCEL", 0), "#7c3aed"),
        ("Tier 4: Nearby\n<= 25 pc Untouched", tc.get("TIER_4_NEARBY_LOW_NOISE_EXO_OR_SOLAR", 0), "#10b981"),
        ("Tier 5: Background\nBL x Gaia Stars", tc.get("TIER_5_BACKGROUND", 0), "#64748b"),
    ]
    t_labels = [t[0] for t in tiers][::-1]
    t_vals = [max(0.8, float(t[1])) for t in tiers][::-1]
    t_raw = [t[1] for t in tiers][::-1]
    t_cols = [t[2] for t in tiers][::-1]
    y2 = np.arange(len(t_labels))
    bars = ax2.barh(y2, t_vals, color=t_cols, alpha=0.88, edgecolor="#1e293b")
    ax2.set_xscale("log")
    ax2.set_xlim(0.5, max(t_raw) * 5.0)
    for b, rv in zip(bars, t_raw):
        ax2.text(max(0.9, float(rv)) * 1.18, b.get_y() + b.get_height() / 2, f"{rv:,}", va="center", fontsize=9.5, fontweight="bold")
    ax2.set_yticks(y2)
    ax2.set_yticklabels(t_labels, fontsize=9.0)
    ax2.set_xlabel("Matched Targets in End-to-End DR3 Dry-Run (Log Scale)")
    ax2.set_title("DR3 Dry-Run Tiers (Swap Schema -> gaiadr4)")

    ax2.text(0.97, 0.96, f"Live Launcher Check:\n{launch_man['verified_stars_count']} untouched stars verified\n{launch_man['verified_scans_total']} HDF5 scans HEAD-200 OK\nMin Pairwise Sep: {launch_man['min_new_pairwise_beam_sep_arcsec']}\" (>=300\")",
             transform=ax2.transAxes, ha="right", va="top", fontsize=8.3,
             bbox=dict(boxstyle="round,pad=0.38", facecolor="#ecfdf5", edgecolor="#047857"))

    out = FIG / "fig_n24_04_day0_gaia_dr4_architecture_and_dryrun.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    with (RES / "N24_BL_MASTER_GAIA_CATALOG.csv").open(encoding="utf-8") as fh:
        cat_rows = list(csv.DictReader(fh))
    s0 = json.loads((RES / "N24_STAGE0_SUMMARY.json").read_text(encoding="utf-8"))
    s1 = json.loads((RES / "N24_STAGE1_PREINDEX_SUMMARY.json").read_text(encoding="utf-8"))
    dr3_sum = json.loads((RES / "N24_DRYRUN_DR3_SUMMARY.json").read_text(encoding="utf-8"))
    probe = json.loads((RES / "N24_DR4_ENDPOINT_PROBE.json").read_text(encoding="utf-8"))
    launch_man = json.loads((RES / "dryrun_launcher_check/n24_verified_radio_manifest.json").read_text(encoding="utf-8"))

    outs = [
        fig01_sky_and_etz(cat_rows, s0),
        fig02_ruwe_discovery_space(cat_rows, s0),
        fig03_multiband_readiness(s1),
        fig04_architecture_and_dryrun(dr3_sum, launch_man, probe),
    ]
    for p in outs:
        print(f"Rendered {p.name} ({p.stat().st_size // 1024} KB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
