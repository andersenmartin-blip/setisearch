#!/usr/bin/env python3
"""Generate 6 publication-grade 300-DPI figures for Spor N62 (1,100 x 1,100 Symmetric Dual-Regime Sub-ms)."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS62 = ROOT / "analysis_workspace/work_n62_20261223_1100star_225b_subms_dual_regime_cx_radio"
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
RES = WS62 / "results"
FIG = WS62 / "figures"

plt.rcParams.update({
    "font.size": 9.3,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.3,
    "legend.fontsize": 7.8,
    "figure.facecolor": "white",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict]:
    with p.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    an = json.loads((RES / "N62_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N62_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    per_star = load_csv(RES / "N62_PER_STAR_SUMMARY.csv")
    verdicts = load_csv(RES / "N62_STAGE3_FORENSIC_VERDICTS.csv")
    top16 = load_csv(RES / "N62_TOP16_FORENSIC_VETTING.csv")
    subms_prior = load_csv(WS59 / "results/N59_SUBMS_1000_CATALOG.csv")

    def ra_to_aitoff(ra_deg: np.ndarray) -> np.ndarray:
        return np.radians(((180.0 - ra_deg + 180.0) % 360.0) - 180.0)

    # ------------------------------------------------------------------
    # Fig 01: All-Sky Aitoff — 1,100 Sub-ms + 100 N62 Dual-Regime Highlights
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(10.5, 5.2), dpi=300)
    ax = fig.add_subplot(111, projection="aitoff")
    ra_p = ra_to_aitoff(np.array([float(r["ra_deg"]) for r in subms_prior]))
    dec_p = np.radians(np.array([float(r["dec_deg"]) for r in subms_prior]))
    ax.scatter(ra_p, dec_p, s=11, c="#94a3b8", alpha=0.55, label=f"Prior Sub-ms (N23–N58, n={len(subms_prior)})")

    bcols = {"GBT_C": "#0284c7", "GBT_X": "#7c3aed", "GBT_S": "#0f766e"}
    bmarks = {"GBT_C": "o", "GBT_X": "^", "GBT_S": "s"}
    for bf in ("GBT_C", "GBT_X", "GBT_S"):
        sub = [r for r in per_star if r["band_family"] == bf]
        if sub:
            ra_s = ra_to_aitoff(np.array([float(r["ra_deg"]) for r in sub]))
            dec_s = np.radians(np.array([float(r["dec_deg"]) for r in sub]))
            ax.scatter(ra_s, dec_s, s=34, c=bcols[bf], marker=bmarks[bf], edgecolors="#0f172a", linewidths=0.35,
                       alpha=0.92, label=f"N62 {bf} Dual-Regime (n={len(sub)})")
    ax.grid(True, alpha=0.35)
    ax.set_title("Spor N62 All-Sky Coverage: 1,100 Sub-ms Stars (100 New Dual-Regime GBT C/X/S)", pad=16, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=True)
    fig.savefig(FIG / "fig01_n62_sky_coverage_and_dual_regime_map.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 02: 2,000-Trial 4-Channel Benchmark vs Classical 18s
    # ------------------------------------------------------------------
    cal = an["calibration"]
    labels = ["P1\nPeriodic FFT", "P2\nDispersed", "P3\nDigital Packet", "P4\nCoded PPM", "4-Ch Mean\nRecall", "Null Noise\nFPR"]
    vals_own = [
        cal["P1_PERIODIC_BEACON_FFT"]["recall_own_pct"],
        cal["P2_DISPERSED_ANTIDISPERSED_PULSE"]["recall_own_pct"],
        cal["P3_SUBBAND_DIGITAL_PACKET"]["recall_own_pct"],
        cal["P4_NONPERIODIC_CODED_PPM_TRAIN"]["recall_own_pct"],
        an["mean_signal_recall_pct"],
        an["null_fpr_pct"],
    ]
    vals_cl = [
        cal["P1_PERIODIC_BEACON_FFT"]["classical_18s_recall_pct"],
        cal["P2_DISPERSED_ANTIDISPERSED_PULSE"]["classical_18s_recall_pct"],
        cal["P3_SUBBAND_DIGITAL_PACKET"]["classical_18s_recall_pct"],
        cal["P4_NONPERIODIC_CODED_PPM_TRAIN"]["classical_18s_recall_pct"],
        an["classical_18s_recall_pct"],
        cal["NULL_NOISE_FPR"]["classical_fpr_pct"],
    ]
    x = np.arange(len(labels))
    w = 0.37
    fig, ax = plt.subplots(figsize=(10.2, 4.4), dpi=300)
    b1 = ax.bar(x - w / 2, vals_own, w, color=["#0f766e", "#0284c7", "#7c3aed", "#d97706", "#1d4ed8", "#16a34a"], edgecolor="#1e293b", lw=0.6, label="Spor N62 Blind-Spot Sub-ms Kernel")
    b2 = ax.bar(x + w / 2, vals_cl, w, color="#94a3b8", edgecolor="#1e293b", lw=0.6, label="Classical ~11.45 s Narrowband Baseline")
    for b in list(b1) + list(b2):
        v = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, v + 1.4, f"{v:.2f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 122)
    ax.set_ylabel("Rate (%)")
    ax.set_title(f"Spor N62: 2,000-Trial Real-Sky Benchmark (Mean={an['mean_signal_recall_pct']:.2f}%, Null FPR={an['null_fpr_pct']:.2f}%)")
    ax.legend(loc="upper center", ncol=2, frameon=True)
    fig.savefig(FIG / "fig02_n62_2000trial_4ch_benchmark.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 03: RFI% Distribution & Isotropic Pulse Energy E_iso Sensitivity
    # ------------------------------------------------------------------
    rfi = np.array([float(r["mean_rfi_pct"]) for r in per_star])
    eiso = np.array([float(r["e_iso_pulse_tj"]) for r in per_star])
    bfs = [r["band_family"] for r in per_star]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.3), dpi=300)
    ax1.hist(rfi, bins=np.linspace(0, max(15.0, float(rfi.max()) * 1.08), 22), color="#0284c7", edgecolor="#0f172a", alpha=0.82)
    ax1.axvline(float(np.median(rfi)), ls="--", color="#dc2626", lw=1.1, label=f"Median={np.median(rfi):.2f}% (Max={np.max(rfi):.2f}%)")
    ax1.axvline(80.0, ls=":", color="#475569", lw=1.0, label="80% Clean Threshold (98/100 ≤80%)")
    ax1.set_xlabel("Mean Masked RFI Fraction per Star (%)")
    ax1.set_ylabel("Number of N62 Stars")
    ax1.set_title(f"Sub-ms RFI Masking ({s3['clean_rfi_le80_n62']}/100 ≤80% Clean)")
    ax1.legend(fontsize=7.3, frameon=True)

    for bf in ("GBT_C", "GBT_X", "GBT_S"):
        vals_e = np.array([float(r["e_iso_pulse_tj"]) for r in per_star if r["band_family"] == bf and float(r["e_iso_pulse_tj"]) > 0])
        if vals_e.size > 0:
            ax2.hist(np.log10(vals_e), bins=14, alpha=0.72, color=bcols[bf], edgecolor="#0f172a", label=f"{bf} (n={vals_e.size}, min={vals_e.min():.1f} TJ)")
    ax2.set_xlabel("log10(E_iso Minimum Detectable Pulse Energy [TJ])")
    ax2.set_ylabel("Number of N62 Stars")
    ax2.set_title("Isotropic Pulse Energy Sensitivity (8.5σ)")
    ax2.legend(fontsize=7.3, frameon=True)
    fig.suptitle("Spor N62: Spectral Cleanliness & Isotropic Energy Sensitivity (100 Dual-Regime Stars)", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig03_n62_rfi_and_eiso_sensitivity.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 04: Stage 2 Trigger Vetting Outcomes (S1-S7) & Top-16 Tails
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.4), dpi=300)
    vc = Counter(v["forensic_verdict"] for v in verdicts)
    if vc:
        vk = list(vc.keys())
        vv = [vc[k] for k in vk]
        vshort = [k.replace("PROVEN_RFI_", "").replace("UNRESOLVED_ETI_CANDIDATE", "UNRESOLVED") for k in vk]
        vcolors = ["#dc2626" if "UNRESOLVED" in k else "#0f766e" for k in vk]
        bs = ax1.barh(np.arange(len(vk)), vv, color=vcolors, edgecolor="#0f172a", lw=0.6)
        ax1.set_yticks(np.arange(len(vk)))
        ax1.set_yticklabels(vshort, fontsize=7.6)
        for b, v in zip(bs, vv):
            ax1.text(v + 0.1, b.get_y() + b.get_height() / 2, str(v), va="center", fontweight="bold")
        ax1.set_xlim(0, max(vv) * 1.25 + 0.5)
        ax1.set_xlabel("Stage 2 Triggers")
        ax1.set_title(f"S1–S7 Vetting ({len(verdicts)} Triggers → k={s3['unresolved_eti_stars_n62']})")
    else:
        ax1.axis("off")
        ax1.text(0.5, 0.55, "0 Stage 2 Triggers", ha="center", va="center", fontsize=14, fontweight="bold", color="#0f766e")
        ax1.text(0.5, 0.40, f"Across 100 Dual-Regime Stars / 600 Scans\n(k = {s3['unresolved_eti_stars_n62']})", ha="center", va="center", fontsize=10, color="#334155")
        ax1.set_title("S1–S7 Vetting Summary")

    t_on = np.array([float(r["on_score"]) for r in top16])
    t_off = np.array([float(r["off_max_score"]) for r in top16])
    t_y = np.arange(len(top16))[::-1]
    t_lbl = [f"#{r['rank']} {r['star']} ({r['channel'][:2]})" for r in top16]
    ax2.scatter(t_on, t_y, s=34, c="#2563eb", label="ON Score")
    ax2.scatter(t_off, t_y, s=30, c="#ea580c", marker="x", label="OFF Max")
    for yy, xo, xf in zip(t_y, t_on, t_off):
        ax2.plot([xo, xf], [yy, yy], color="#94a3b8", lw=0.7, zorder=0)
    ax2.set_yticks(t_y)
    ax2.set_yticklabels(t_lbl, fontsize=6.7)
    ax2.set_xlabel("Detection Statistic (σ)")
    ax2.set_title("Top-16 Highest ON Events (Sub-Gate + Triggered)")
    ax2.legend(fontsize=7.3, loc="lower right", frameon=True)
    fig.suptitle("Spor N62 Stage 3: Zero-Forced-Negatives Raw HDF5 Forensics (S1–S7)", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig04_n62_stage2_triggers_and_s1_s7_forensics.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 05: 1,100 x 1,100 Symmetric Milestones & 797 Dual-Regime
    # ------------------------------------------------------------------
    co = s3["cohorts"]
    m_lbls = [
        f"Union Unique\n({s3['combined_union_unique_stars_total']:,})",
        f"Sub-ms All-Sky\n({s3['combined_1100star_subms_stars_total']:,} EFF)",
        "Fine All-Sky\n(1,100 EFF, N61)",
        f"Clean ≤80% RFI\n({co['COMBINED_CLEAN_RFI_LE80_EFF']['n_raw']:,})",
        f"North GBT\n({s3['combined_north_gbt_total']:,})",
        f"Dual-Regime\n({s3['combined_dual_regime_stars_total']:,})",
        f"Sub-ms Exo\n({s3['combined_exoplanet_hosts_total']:,})",
        f"Sub-ms C+X\n({s3['combined_cx_stars_total']:,})",
        f"Parkes South\n({s3['combined_south_parkes_total']:,})",
    ]
    m_vals = [
        co["UNION_ALLSKY_UNIQUE_1403_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_ALLSKY_SUBMS_1100_EFF"]["jeffreys_f95_pct"],
        co["N61_REFERENCE_FINE_1100_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_NORTH_GBT_992_EFF"]["jeffreys_f95_pct"],
        co["DUAL_REGIME_INTERSECTION_797_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_CXBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"],
    ]
    m_cols = ["#1d4ed8", "#0284c7", "#0369a1", "#0f766e", "#0d9488", "#7c3aed", "#d97706", "#b45309", "#64748b"]
    fig, ax = plt.subplots(figsize=(11.2, 4.7), dpi=300)
    bs = ax.bar(np.arange(len(m_lbls)), m_vals, color=m_cols, edgecolor="#1e293b", lw=0.6, width=0.64)
    ax.axhline(0.20, ls="--", color="#dc2626", lw=0.95, label="0.20% Sub-ms / Clean Milestone")
    ax.axhline(0.25, ls=":", color="#7c3aed", lw=0.95, label="0.25% Dual-Regime Milestone")
    for b, v in zip(bs, m_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.03, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.8, alpha=0.88))
    ax.set_xticks(np.arange(len(m_lbls)))
    ax.set_xticklabels(m_lbls, fontsize=7.8)
    ax.set_ylim(0, max(m_vals) * 1.18)
    ax.set_ylabel("Jeffreys 95% Credible Upper Limit f_95 (%) — EFF")
    k_tot = s3["unresolved_eti_stars_n62"]
    ax.set_title(f"Spor N62: 1,100 × 1,100 Symmetric Radio-SETI Milestones (k_N62 = {k_tot}, 225.5B Raw Sub-ms Pixels)")
    ax.legend(loc="upper left", frameon=True)
    fig.savefig(FIG / "fig05_n62_symmetric_1100x1100_and_797_dual_milestones.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 06: Sub-ms Prevalence Evolution (N23 -> N62) & All 4 Bands
    # ------------------------------------------------------------------
    hist_n = [50, 75, 100, 150, 200, 250, 276, 400, 500, 610, 720, 830, 1000, 1100]
    hist_lbl = ["N23", "N27", "N29", "N32", "N33", "N35", "N37", "N46", "N49", "N52", "N55", "N56", "N58", "N62"]
    hist_f = [3.851, 2.589, 1.953, 1.302, 0.980, 0.784, 0.710, 0.492, 0.394, 0.323, 0.274, 0.237, 0.197,
              co["COMBINED_ALLSKY_SUBMS_1100_EFF"]["jeffreys_f95_pct"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.4), dpi=300)
    ax1.plot(hist_n, hist_f, "o-", color="#0284c7", lw=2.0, markersize=5.5, label="Cumulative Sub-ms f_95 (EFF)")
    ax1.axhline(0.20, ls="--", color="#dc2626", lw=0.9, label="0.20% Threshold")
    for xn, yn, lb in [(50, 3.851, "N23"), (200, 0.980, "N33"), (400, 0.492, "N46"), (1000, 0.197, "N58"), (1100, hist_f[-1], "N62")]:
        off = (22, -4) if lb == "N23" else ((0, 12) if lb == "N58" else ((0, 8) if lb != "N62" else (-2, 10)))
        ax1.annotate(f"{lb}\n{yn:.3f}%", xy=(xn, yn), xytext=off, textcoords="offset points", ha="center", fontsize=6.6, fontweight="bold")
    ax1.set_yscale("log")
    ax1.set_ylim(0.14, 6.2)
    ax1.set_xlabel("Cumulative Sub-ms Stars")
    ax1.set_ylabel("Jeffreys f_95 (%, log scale)")
    ax1.set_title("Sub-ms Scaling Trajectory (N23 → N62)")
    ax1.legend(frameon=True)

    b_lbls = [
        f"L-band\n({co['COMBINED_LBAND_SUBMS_EFF']['n_raw']})",
        f"S-band\n({co['COMBINED_SBAND_SUBMS_EFF']['n_raw']})",
        f"C-band\n({co['COMBINED_CBAND_SUBMS_EFF']['n_raw']})",
        f"X-band\n({co['COMBINED_XBAND_SUBMS_EFF']['n_raw']})",
        f"C+X\n({co['COMBINED_CXBAND_SUBMS_EFF']['n_raw']})",
    ]
    b_vals = [
        co["COMBINED_LBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_SBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_CBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_XBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_CXBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
    ]
    b_c = ["#64748b", "#0f766e", "#0284c7", "#7c3aed", "#1d4ed8"]
    bs2 = ax2.bar(np.arange(len(b_lbls)), b_vals, color=b_c, edgecolor="#0f172a", lw=0.6, width=0.62)
    ax2.axhline(1.0, ls="--", color="#dc2626", lw=0.9, label="1.00% Threshold")
    for b, v in zip(bs2, b_vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.025, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax2.set_xticks(np.arange(len(b_lbls)))
    ax2.set_xticklabels(b_lbls)
    ax2.set_ylim(0, max(b_vals) * 1.22)
    ax2.set_ylabel("Jeffreys f_95 (%) — EFF")
    ax2.set_title("Sub-ms Constraints Across All 4 GBT/Parkes Bands")
    ax2.legend(frameon=True)
    fig.suptitle("Spor N62: 14-Campaign Sub-ms Progression & All-Band Depth (1.1–11.1 GHz)", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig06_n62_all4bands_and_hemisphere_prevalence_evolution.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    print("[OK] Generated 6 300-DPI figures in", FIG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
