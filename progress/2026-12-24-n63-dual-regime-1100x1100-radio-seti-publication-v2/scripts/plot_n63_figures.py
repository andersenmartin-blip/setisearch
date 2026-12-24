#!/usr/bin/env python3
"""Generate 6 publication-grade 300-DPI figures for Spor N63 v2 (1,100 x 1,100 Dual-Regime Radio-SETI)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
RES = WS63 / "results"
FIG = WS63 / "figures"

plt.rcParams.update({
    "font.size": 9.3,
    "axes.titlesize": 10.8,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.2,
    "legend.fontsize": 7.6,
    "figure.facecolor": "white",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict]:
    with p.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    syn = json.loads((RES / "N63_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    master = load_csv(RES / "N63_UNIFIED_MASTER_CATALOG.csv")
    lin = load_csv(RES / "N63_CAMPAIGN_LINEAGE_40.csv")
    co = syn["cohorts"]
    um = syn["union_meta"]

    def ra_to_aitoff(ra_deg: np.ndarray) -> np.ndarray:
        return np.radians(((180.0 - ra_deg + 180.0) % 360.0) - 180.0)

    # ------------------------------------------------------------------
    # Fig 01: All-Sky Aitoff — 1,401 Unique Stars (799 Dual / 301 Fine / 301 Sub-ms)
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(10.6, 5.2), dpi=300)
    ax = fig.add_subplot(111, projection="aitoff")
    cls_cfg = [
        ("DUAL_REGIME", "#7c3aed", "o", 18, f"Dual-Regime (n={um['dual_regime_total']})"),
        ("FINE_ONLY", "#0284c7", "^", 16, f"Fine-Channel Only (n={um['fine_only']})"),
        ("SUBMS_ONLY", "#0f766e", "s", 14, f"Sub-ms Only (n={um['subms_only']})"),
    ]
    for cls, col, mk, sz, lbl in cls_cfg:
        sub = [r for r in master if r["coverage_class"] == cls]
        ra = ra_to_aitoff(np.array([float(r["ra_deg"]) for r in sub]))
        dec = np.radians(np.array([float(r["dec_deg"]) for r in sub]))
        ax.scatter(ra, dec, s=sz, c=col, marker=mk, alpha=0.75, linewidths=0.2, edgecolors="#0f172a", label=lbl)
    ax.grid(True, alpha=0.35)
    ax.set_title("All-Sky Radio-SETI v2 Footprint: 1,401 Unique Stars (1,100 Fine × 1,100 Sub-ms, 0 ETI)", pad=16, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.20), ncol=3, frameon=True)
    fig.savefig(FIG / "fig01_n63_allsky_1401star_dual_regime_map.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 02: Symmetric 1,100 x 1,100 Headline Prevalence Milestones (k = 0)
    # ------------------------------------------------------------------
    lbls = [
        f"Union Unique\n({um['union_unique_total']:,})",
        f"Sub-ms All-Sky\n(1,100 EFF)",
        f"Fine All-Sky\n(1,100 EFF)",
        f"Clean Sub-ms\n(1,001 ≤80%)",
        f"North Sub-ms\n(992 GBT)",
        f"North Fine\n(889 GBT)",
        f"Dual-Regime\n({um['dual_regime_total']:,})",
        f"Union Exo\n({um['union_exo_hosts']:,})",
        f"Sub-ms C+X\n(539)",
        f"Parkes South\nFine (211)",
    ]
    vals = [
        co["UNION_ALLSKY_UNIQUE_1401_EFF"]["jeffreys_f95_pct"],
        co["SUBMS_ALLSKY_1100_EFF"]["jeffreys_f95_pct"],
        co["FINE_ALLSKY_1100_EFF"]["jeffreys_f95_pct"],
        co["SUBMS_CLEAN_LE80_1001_EFF"]["jeffreys_f95_pct"],
        co["NORTH_GBT_SUBMS_992_EFF"]["jeffreys_f95_pct"],
        co["NORTH_GBT_FINE_889_EFF"]["jeffreys_f95_pct"],
        co["DUAL_REGIME_799_EFF"]["jeffreys_f95_pct"],
        co["UNION_EXOPLANET_HOSTS_EFF"]["jeffreys_f95_pct"],
        co["SUBMS_CXBAND_539_EFF"]["jeffreys_f95_pct"],
        co["SOUTH_PARKES_FINE_211_EFF"]["jeffreys_f95_pct"],
    ]
    cols = ["#1d4ed8", "#0284c7", "#0369a1", "#0f766e", "#0d9488", "#14b8a6", "#7c3aed", "#d97706", "#b45309", "#16a34a"]
    fig, ax = plt.subplots(figsize=(11.4, 4.7), dpi=300)
    bs = ax.bar(np.arange(len(lbls)), vals, color=cols, edgecolor="#0f172a", lw=0.6, width=0.65)
    ax.axhline(1.00, ls="--", color="#16a34a", lw=0.95, label="1.00% Single-Hemisphere Milestone (Parkes South 0.933%!)")
    ax.axhline(0.20, ls=":", color="#dc2626", lw=0.95, label="0.20% All-Sky / Clean / North Milestone")
    for b, v in zip(bs, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.022, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.0, fontweight="bold",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5, alpha=0.88))
    ax.set_xticks(np.arange(len(lbls)))
    ax.set_xticklabels(lbls, fontsize=7.4)
    ax.set_ylim(0, 1.14)
    ax.set_ylabel("Jeffreys 95% Credible Upper Limit f_95 (%) — EFF")
    ax.set_title("Spor N63 v2: 1,100 × 1,100 Symmetric Dual-Regime Milestones (40 Campaigns, k = 0)")
    ax.legend(loc="upper left", frameon=True)
    fig.savefig(FIG / "fig02_n63_symmetric_1100x1100_milestones.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 03: Fine EIRP & Sub-ms E_iso Transmitter Rate Curves
    # ------------------------------------------------------------------
    frc = syn["fine_rate_curve"]
    src = syn["subms_rate_curve"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.4), dpi=300)
    fx = [1e10, 1e11, 1e12, 1e13, 1e14, 1e15]
    fy = [r["jeffreys_f95_pct"] for r in frc]
    ax1.plot(fx, fy, "o-", color="#0284c7", lw=2.0, markersize=6, label="Fine 1,100-Star f_95 (EFF)")
    for xv, yv, r in zip(fx, fy, frc):
        ox = 14 if xv in (1e11, 1e12) else 0
        ax1.annotate(f"{yv:.2f}%\n(n={r['n_raw']})", xy=(xv, yv), xytext=(ox, 10), textcoords="offset points", ha="center", fontsize=6.4, fontweight="bold")
    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_ylim(0.12, 45.0)
    ax1.set_xlabel("Narrowband EIRP Threshold (W)")
    ax1.set_ylabel("Jeffreys 95% Upper Limit f_95 (%)")
    ax1.set_title("Fine-Channel (1,100 Stars) EIRP Rate Curve")
    ax1.legend(frameon=True)

    sx = [1e14, 1e15, 1e16, 1e17, 1e18, 1e19]
    sy = [r["jeffreys_f95_pct"] for r in src]
    ax2.plot(sx, sy, "s-", color="#7c3aed", lw=2.0, markersize=6, label="Sub-ms 1,100-Star f_95 (EFF)")
    for xv, yv, r in zip(sx, sy, src):
        ox = 14 if xv in (1e15, 1e16) else 0
        ax2.annotate(f"{yv:.2f}%\n(n={r['n_raw']})", xy=(xv, yv), xytext=(ox, 10), textcoords="offset points", ha="center", fontsize=6.4, fontweight="bold")
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_ylim(0.12, 45.0)
    ax2.set_xlabel("Isotropic Pulse Energy E_iso Threshold (J)")
    ax2.set_ylabel("Jeffreys 95% Upper Limit f_95 (%)")
    ax2.set_title("Sub-ms (1,100 Stars) E_iso Rate Curve")
    ax2.legend(frameon=True)
    fig.suptitle("Spor N63 v2: Transmitter Prevalence vs. Minimum Detectable Power / Pulse Energy", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig03_n63_eirp_and_eiso_rate_curves.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 04: 40-Campaign Stage 2 Trigger Lineage (162 / 162 -> k = 0)
    # ------------------------------------------------------------------
    trig_rows = [r for r in lin if int(float(r["stage2_triggers"])) > 0]
    labels_t = [r["campaign"] for r in trig_rows]
    vals_t = [int(float(r["stage2_triggers"])) for r in trig_rows]
    cols_t = ["#0284c7" if "FINE" in r["regime"] else "#7c3aed" for r in trig_rows]
    fig, ax = plt.subplots(figsize=(10.6, 4.3), dpi=300)
    bs = ax.bar(np.arange(len(labels_t)), vals_t, color=cols_t, edgecolor="#0f172a", lw=0.6, width=0.66)
    for b, v in zip(bs, vals_t):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.6, str(v), ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    ax.set_xticks(np.arange(len(labels_t)))
    ax.set_xticklabels(labels_t, fontsize=8.0, rotation=30)
    ax.set_ylim(0, max(vals_t) * 1.22)
    ax.set_ylabel("Stage 2 Triggers (All Objectively Resolved → k = 0)")
    ax.set_title(f"Spor N63 v2: Complete 40-Campaign Trigger Audit ({sum(vals_t)}/{sum(vals_t)} Resolved → 0 ETI)")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor="#0284c7", edgecolor="#0f172a", label="Fine-Channel Campaigns (82 Triggers)"),
                       Patch(facecolor="#7c3aed", edgecolor="#0f172a", label="Sub-ms Campaigns (80 Triggers)")],
              loc="upper right", frameon=True)
    fig.savefig(FIG / "fig04_n63_40campaign_trigger_lineage.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 05: 60,600-Trial Benchmark Summary vs Classical Baseline
    # ------------------------------------------------------------------
    fs = syn["fine_stats"]
    ss = syn["subms_stats"]
    cats = ["Fine-Channel\n32,600 Trials\n(G1–G4 Weighted)", "Sub-ms 349.5 µs\n28,000 Trials\n(P1–P4 Weighted)", "N61 F6 Forensics\n1,000 Trials\n(Celestial ETI)", "N61 F6 RFI\nRejection\n(1420 Birdie)", "Classical\n1-Bin / 18s\nBaseline", "Combined\nNull Noise\nFPR"]
    bvals = [fs["weighted_mean_recall_pct"], ss["weighted_mean_recall_pct"], 99.80, 100.00, 0.00, 0.00]
    bcols = ["#0284c7", "#7c3aed", "#0f766e", "#d97706", "#94a3b8", "#16a34a"]
    fig, ax = plt.subplots(figsize=(10.4, 4.4), dpi=300)
    bs = ax.bar(np.arange(len(cats)), bvals, color=bcols, edgecolor="#0f172a", lw=0.6, width=0.62)
    for b, v in zip(bs, bvals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax.set_xticks(np.arange(len(cats)))
    ax.set_xticklabels(cats, fontsize=8.2)
    ax.set_ylim(0, 114)
    ax.set_ylabel("Rate (%)")
    ax.set_title("Spor N63 v2: 60,600 Survey Benchmark Trials + Forensics Calibration (0.00% Null FPR)")
    fig.savefig(FIG / "fig05_n63_60600trial_benchmark_summary.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 06: Literature Comparison (Unique Stars & Dual-Regime Coverage)
    # ------------------------------------------------------------------
    lit_lbls = ["Enriquez+\n2017\n(GBT L)", "Price+\n2020\n(GBT+PKS)", "N59 v1\n2026\n(1000×1000)", "N63 v2\n2026\n(1100×1100)"]
    lit_stars = [692, 1327, 1305, um["union_unique_total"]]
    lit_colors = ["#94a3b8", "#64748b", "#0284c7", "#1d4ed8"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.3), dpi=300)
    bs1 = ax1.bar(np.arange(len(lit_lbls)), lit_stars, color=lit_colors, edgecolor="#0f172a", lw=0.6, width=0.58)
    for b, v in zip(bs1, lit_stars):
        ax1.text(b.get_x() + b.get_width() / 2, v + 28, f"{v:,}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax1.axhline(1327, ls="--", color="#dc2626", lw=0.9, label="Price+2020 (1,327 stars)")
    ax1.set_xticks(np.arange(len(lit_lbls)))
    ax1.set_xticklabels(lit_lbls, fontsize=8.3)
    ax1.set_ylim(0, 1680)
    ax1.set_ylabel("Unique Stars Searched (k = 0)")
    ax1.set_title("Unique Star Sample vs. Literature")
    ax1.legend(loc="upper left", frameon=True)

    ov_lbls = ["Dual-Regime\n(Fine + Sub-ms)", "Fine-Channel\nOnly", "Sub-ms\nOnly"]
    ov_vals = [um["dual_regime_total"], um["fine_only"], um["subms_only"]]
    bs2 = ax2.bar(np.arange(3), ov_vals, color=["#7c3aed", "#0284c7", "#0f766e"], edgecolor="#0f172a", lw=0.6, width=0.55)
    for b, v in zip(bs2, ov_vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 18, f"{v}\n({100.0*v/um['union_unique_total']:.1f}%)", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax2.set_xticks(np.arange(3))
    ax2.set_xticklabels(ov_lbls, fontsize=8.5)
    ax2.set_ylim(0, 980)
    ax2.set_ylabel("Unique Stars")
    ax2.set_title(f"N63 v2 Regime Partition (Total={um['union_unique_total']:,} Unique)")
    fig.suptitle("Spor N63 v2: Exact Reconciled Star Count (+74 vs. Price et al. 2020) & 57.0% Dual-Regime Overlap", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig06_n63_price2020_comparison_and_overlap.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    print("[OK] Generated 6 300-DPI figures in", FIG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
