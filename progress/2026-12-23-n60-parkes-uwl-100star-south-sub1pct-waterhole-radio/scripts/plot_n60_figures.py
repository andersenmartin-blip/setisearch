#!/usr/bin/env python3
"""Generate 6 publication-grade 300-DPI figures for Spor N60 (Parkes UWL 100-Star South Expansion)."""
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
WS60 = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio"
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
RES = WS60 / "results"
FIG = WS60 / "figures"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.2,
    "figure.facecolor": "white",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict]:
    with p.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ra_to_mollweide(ra_deg: np.ndarray) -> np.ndarray:
    lon = np.radians(ra_deg)
    lon = np.remainder(lon + np.pi, 2.0 * np.pi) - np.pi
    return -lon


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    asum = json.loads((RES / "N60_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N60_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n59 = json.loads((WS59 / "results/N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))

    cad60 = load_csv(RES / "N60_CADENCE_SUMMARY.csv")
    diags = load_csv(RES / "N60_BLOCK_DIAGNOSTICS.csv")
    bench = load_csv(RES / "N60_INJECTION_BENCHMARK.csv")
    vet = load_csv(RES / "N60_STAGE3_FORENSIC_VETTING.csv")
    fine59 = load_csv(WS59 / "results/N59_FINE_1000_CATALOG.csv")

    # ------------------------------------------------------------------
    # Fig 01: All-sky Mollweide map highlighting 100 new N60 PKSUWL stars
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(10.5, 5.6), dpi=300)
    ax = fig.add_subplot(111, projection="mollweide")
    gbt_ra = np.array([float(r["ra_deg"]) for r in fine59 if "GBT" in r["telescope"].upper()])
    gbt_dec = np.array([float(r["dec_deg"]) for r in fine59 if "GBT" in r["telescope"].upper()])
    pks_old_ra = np.array([float(r["ra_deg"]) for r in fine59 if "PARKES" in r["telescope"].upper()])
    pks_old_dec = np.array([float(r["dec_deg"]) for r in fine59 if "PARKES" in r["telescope"].upper()])
    n60_ra = np.array([float(r["ra_deg"]) for r in cad60])
    n60_dec = np.array([float(r["dec_deg"]) for r in cad60])
    n60_exo = np.array([str(r["is_exoplanet_host"]).lower() == "true" for r in cad60])

    ax.scatter(ra_to_mollweide(gbt_ra), np.radians(gbt_dec), s=10, c="#94a3b8", alpha=0.55, label=f"Prior GBT North ({len(gbt_ra)})")
    ax.scatter(ra_to_mollweide(pks_old_ra), np.radians(pks_old_dec), s=22, c="#2563eb", alpha=0.75, marker="^", label=f"Prior Parkes 10 cm S ({len(pks_old_ra)})")
    ax.scatter(ra_to_mollweide(n60_ra[~n60_exo]), np.radians(n60_dec[~n60_exo]), s=30, c="#e11d48", alpha=0.88, marker="o", label=f"New N60 PKSUWL ({int((~n60_exo).sum())})")
    if np.any(n60_exo):
        ax.scatter(ra_to_mollweide(n60_ra[n60_exo]), np.radians(n60_dec[n60_exo]), s=72, c="#f59e0b", edgecolors="#1e293b", linewidths=0.7, marker="*", zorder=5, label=f"New N60 Exoplanet Hosts ({int(n60_exo.sum())})")

    lon_line = np.linspace(-np.pi, np.pi, 360)
    ax.plot(lon_line, np.full_like(lon_line, np.radians(-15.0)), ls="--", lw=0.9, c="#475569", alpha=0.7, label="Approx. GBT / Parkes Boundary (Dec = -15°)")
    ax.set_title(f"Spor N60: All-Sky Fine-Channel Expansion to {len(fine59)+len(cad60):,} Stars (Parkes South: {len(pks_old_ra)+len(cad60)})", pad=16)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=True)
    fig.savefig(FIG / "fig01_n60_southern_sky_parkes_uwl_map.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 02: UWL_HI_1420 vs UWL_HI2_2841 RFI distribution & blocks
    # ------------------------------------------------------------------
    rfi_hi = np.array([float(d["rfi_5sig_pct"]) for d in diags if d["slab"] == "UWL_HI_1420"])
    rfi_h2 = np.array([float(d["rfi_5sig_pct"]) for d in diags if d["slab"] == "UWL_HI2_2841"])
    rfi_star = np.array([float(r["mean_rfi_5sig_pct"]) for r in cad60])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=300)
    bins = np.linspace(0.0, max(0.05, float(np.percentile(np.concatenate([rfi_hi, rfi_h2]), 99.5))), 28)
    ax1.hist(rfi_hi, bins=bins, alpha=0.68, color="#2563eb", label=f"UWL HI 1420.4 MHz (med {np.median(rfi_hi):.4f}%)")
    ax1.hist(rfi_h2, bins=bins, alpha=0.68, color="#ea580c", label=f"UWL 2×HI 2840.8 MHz (med {np.median(rfi_h2):.4f}%)")
    ax1.set_xlabel("Block >5σ RFI Fraction (%)")
    ax1.set_ylabel("Clean Spectral Blocks (16,384 ch each)")
    ax1.set_title(f"Block-Level RFI Across {len(diags):,} Clean Blocks")
    ax1.legend(frameon=True)

    order = np.argsort(rfi_star)
    ax2.plot(np.arange(1, len(order) + 1), rfi_star[order], color="#0f766e", lw=2.0)
    ax2.axhline(np.median(rfi_star), ls="--", color="#334155", lw=1.0, label=f"Median: {np.median(rfi_star):.4f}%")
    ax2.set_xlabel("N60 Parkes UWL Star Rank (Sorted by Mean RFI)")
    ax2.set_ylabel("Star Mean >5σ RFI Fraction (%)")
    ax2.set_title(f"Per-Star Quietness (BW = {asum['bw_clean_mhz_total']:.2f} MHz Clean)")
    ax2.legend(frameon=True)
    fig.suptitle("Spor N60: Parkes UWL Waterhole (HI 1420 & 2×HI 2841) Radio Environment", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig02_n60_uwl_bandpass_rfi_and_blocks.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 03: 2,000-trial Blind-Spot v3 injection benchmark
    # ------------------------------------------------------------------
    cats = ["G1\nGajjar Plasma", "G2\nCurved Dechirp", "G3\nFine Comb v2", "G4\nOOK Packet", "Mean\n(G1–G4)", "Null FPR\n(Noise)", "Classical\n1-Bin"]
    vals = [
        float(asum["g1_recall_pct"]),
        float(asum["g2_recall_pct"]),
        float(asum["g3_recall_pct"]),
        float(asum["g4_recall_pct"]),
        float(asum["mean_signal_recall_pct"]),
        float(asum["null_noise_fpr_pct"]),
        float(asum["classical_1bin_completeness_pct"]),
    ]
    colors = ["#2563eb", "#0891b2", "#7c3aed", "#d97706", "#0f766e", "#16a34a", "#dc2626"]
    fig, ax = plt.subplots(figsize=(9.8, 4.4), dpi=300)
    bars = ax.bar(np.arange(len(cats)), vals, color=colors, edgecolor="#1e293b", linewidth=0.6, width=0.62)
    ax.axhline(95.0, ls="--", color="#64748b", lw=0.9, label="95% Completeness Reference")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2.0, v + 1.5, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.set_xticks(np.arange(len(cats)))
    ax.set_xticklabels(cats)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Recovery / False-Positive Rate (%)")
    ax.set_title(f"Spor N60: Blind-Spot v3 Real-Sky Calibration ({asum['bench_trials_total']:,} Trials on {asum['bench_tiles_used']} Parkes UWL Tiles)")
    ax.legend(loc="upper right", frameon=True)
    fig.savefig(FIG / "fig03_n60_blindspot_v3_calibration_benchmark.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 04: Stage 2 forensic ledger & Top-20 sub-threshold tails
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.4), dpi=300)
    tails = asum.get("top_subthreshold_tails", [])[:16]
    if tails:
        on_z = np.array([float(t["snr_on2"]) for t in tails])
        off_z = np.array([float(t["snr_off_max"]) for t in tails])
        idx = np.arange(1, len(tails) + 1)
        ax1.bar(idx - 0.18, on_z, width=0.35, color="#2563eb", label="ON 2nd-Highest SNR")
        ax1.bar(idx + 0.18, off_z, width=0.35, color="#ea580c", label="OFF Max Veto SNR")
        ax1.axhline(10.0, ls="--", color="#dc2626", lw=0.9, label="3/3 Gate (10σ)")
        ax1.axhline(5.0, ls=":", color="#16a34a", lw=1.0, label="OFF Veto (5σ)")
        ax1.set_xticks(idx)
        ax1.set_xlabel("Top-16 Sub-Threshold Tail Rank")
        ax1.set_ylabel("Detection SNR (σ)")
        ax1.set_title("Top-16 Sub-Threshold Tails (ON vs. OFF Veto)")
        ax1.legend(frameon=True, fontsize=7.5)
    else:
        ax1.text(0.5, 0.5, "No sub-threshold tails recorded", ha="center", va="center")

    vc = s3.get("verdict_counts", {})
    if vc:
        labels = [k.replace("PROVEN_RFI_", "").replace("_", "\n") for k in vc.keys()]
        counts = [int(v) for v in vc.values()]
        bar_c = ["#0f766e" if "PROVEN_RFI" in k else "#dc2626" for k in vc.keys()]
        bs = ax2.barh(np.arange(len(labels)), counts, color=bar_c, edgecolor="#1e293b", linewidth=0.6)
        for b, c in zip(bs, counts):
            ax2.text(c + 0.1, b.get_y() + b.get_height() / 2.0, str(c), va="center", fontweight="bold")
        ax2.set_yticks(np.arange(len(labels)))
        ax2.set_yticklabels(labels, fontsize=8.0)
        ax2.set_xlabel("Stage 2 Triggers")
        ax2.set_title(f"Stage 3 Forensics: {len(vet)} Trigger{'s' if len(vet)!=1 else ''} → k = {s3['unresolved_eti_count_n60']}")
    else:
        ax2.text(0.5, 0.55, "0 Stage 2 Triggers\nAcross All 3,200 Clean Blocks", ha="center", va="center", fontsize=12, fontweight="bold", color="#0f766e")
        ax2.text(0.5, 0.35, f"Unresolved ETI k = {s3['unresolved_eti_count_n60']}\n(zero_forced_negatives: true)", ha="center", va="center", fontsize=9.5, color="#334155")
        ax2.set_xticks([])
        ax2.set_yticks([])
        ax2.set_title("Stage 3 Forensic Ledger")
    fig.suptitle("Spor N60: Objective Forensics & Sub-Threshold Tail Audit", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig04_n60_forensics_and_subthreshold_tails.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 05: Before (N59) vs Honest N60 (k=1) vs Theoretical k=0 Floor
    # ------------------------------------------------------------------
    def _beta_cdf(x: float, a: float, b: float) -> float:
        if x <= 0.0: return 0.0
        if x >= 1.0: return 1.0
        bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
        def cf(x0, a0, b0):
            qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
            c, d = 1.0, 1.0 / (1.0 - qab * x0 / qap)
            h = d
            for m in range(1, 200):
                m2 = 2 * m
                aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
                d = 1.0 / (1.0 + aa * d); c = 1.0 + aa / c; h *= d * c
                aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
                d = 1.0 / (1.0 + aa * d); c = 1.0 + aa / c; dl = d * c; h *= dl
                if abs(dl - 1.0) < 1e-12: break
            return h
        return bt * cf(x, a, b) / a if x < (a + 1.0) / (a + b + 2.0) else 1.0 - bt * cf(1.0 - x, b, a) / b
    def _jf95_k0(neff: float) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            if _beta_cdf(mid, 0.5, neff + 0.5) < 0.95: lo = mid
            else: hi = mid
        return 50.0 * (lo + hi)

    co60 = s3["cohorts"]
    co59 = n59["cohorts"]
    labels = [
        "Parkes South\n(Fine-Ch)",
        "All-Sky L/HI\n(North+South)",
        "All-Sky S-Band\n(Fine-Ch)",
        "Exoplanet Hosts\n(Fine-Ch)",
        "All-Sky Fine\n(Total)",
        "Dual-Regime\nUnion (Unique)",
    ]
    before = [
        co59["FINE_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"],
        co59["FINE_LBAND_EFF"]["jeffreys_f95_pct"],
        co59["FINE_SBAND_EFF"]["jeffreys_f95_pct"],
        co59["FINE_EXO_340_EFF"]["jeffreys_f95_pct"],
        co59["FINE_1000_EFF"]["jeffreys_f95_pct"],
        co59["UNION_ALLSKY_UNIQUE_EFF"]["jeffreys_f95_pct"],
    ]
    after = [
        co60["COMBINED_SOUTH_PARKES_FINE_EFF"]["jeffreys_f95_pct"],
        co60["COMBINED_ALLSKY_LBAND_HI_EFF"]["jeffreys_f95_pct"],
        co60["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"],
        co60["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        co60["COMBINED_ALLSKY_FINE_1100_EFF"]["jeffreys_f95_pct"],
        co60["UNION_ALLSKY_UNIQUE_EFF"]["jeffreys_f95_pct"],
    ]
    k0_floor = [
        _jf95_k0(co60["COMBINED_SOUTH_PARKES_FINE_EFF"]["n_eff"]),
        _jf95_k0(co60["COMBINED_ALLSKY_LBAND_HI_EFF"]["n_eff"]),
        _jf95_k0(co60["COMBINED_ALLSKY_SBAND_EFF"]["n_eff"]),
        _jf95_k0(co60["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_eff"]),
        _jf95_k0(co60["COMBINED_ALLSKY_FINE_1100_EFF"]["n_eff"]),
        _jf95_k0(co60["UNION_ALLSKY_UNIQUE_EFF"]["n_eff"]),
    ]
    x = np.arange(len(labels))
    w = 0.27
    fig, ax = plt.subplots(figsize=(10.8, 4.9), dpi=300)
    b1 = ax.bar(x - w, before, w, color="#94a3b8", edgecolor="#1e293b", lw=0.5, label="Before (Spor N59: 1,000 Fine / 111 South / 1,307 Union, k = 0)")
    b2 = ax.bar(x, after, w, color="#dc2626", alpha=0.88, edgecolor="#1e293b", lw=0.5, label=f"Spor N60 Honest k = {s3['unresolved_eti_count_n60']} (HIP117542 @ 1420.000011 MHz)")
    b3 = ax.bar(x + w, k0_floor, w, color="#0f766e", edgecolor="#1e293b", lw=0.5, hatch="//", label="Theoretical k = 0 Floor (Pending Spor N61 Forensics)")
    ax.axhline(1.0, ls="--", color="#334155", lw=0.9, label="1.00% Single-Hemisphere Benchmark")
    ax.axhline(0.20, ls=":", color="#2563eb", lw=1.0, label="0.20% All-Sky Benchmark")
    for bars_grp, bold in ((b1, False), (b2, True), (b3, False)):
        for b in bars_grp:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 0.03, f"{v:.3f}%", ha="center", va="bottom", fontsize=6.5, fontweight="bold" if bold else "normal", rotation=90)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(max(before), max(after)) * 1.32)
    ax.set_ylabel("Jeffreys 95% Credible Upper Limit f_95 (%) — EFF")
    ax.set_title("Spor N60: Honest k = 1 Limits vs. k = 0 Floor (Parkes South 211 / Fine 1,100 / Union 1,403)")
    ax.legend(loc="upper right", frameon=True, fontsize=7.6)
    fig.savefig(FIG / "fig05_n60_south_sub1pct_and_1100star_limits.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 06: EIRP sensitivity vs distance (Parkes UWL)
    # ------------------------------------------------------------------
    dist = np.array([float(r["dist_pc"]) for r in cad60])
    eirp_w1 = np.array([float(r["eirp_w1_gw"]) for r in cad60])
    eirp_g4 = np.array([float(r["eirp_g4_gw"]) for r in cad60])
    exo = np.array([str(r["is_exoplanet_host"]).lower() == "true" for r in cad60])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4), dpi=300)
    ax1.scatter(dist[~exo], eirp_w1[~exo], s=26, c="#2563eb", alpha=0.72, label="W=1 Narrowband (Non-Exo)")
    if np.any(exo):
        ax1.scatter(dist[exo], eirp_w1[exo], s=68, c="#f59e0b", edgecolors="#1e293b", lw=0.6, marker="*", label="W=1 Exoplanet Hosts")
    ax1.scatter(dist, eirp_g4, s=16, c="#ea580c", alpha=0.55, marker="^", label="G4 OOK Packet (4/16 slots)")
    ax1.set_yscale("log")
    ax1.set_xlabel("Distance (pc)")
    ax1.set_ylabel("Minimum Detectable EIRP (GW, 10σ, SEFD = 40 Jy)")
    ax1.set_title(f"EIRP Sensitivity (Med W=1: {np.median(eirp_w1):.1f} GW)")
    ax1.legend(frameon=True, fontsize=7.6)

    ax2.hist(dist, bins=20, color="#0891b2", alpha=0.78, edgecolor="#1e293b", linewidth=0.5)
    ax2.axvline(np.median(dist), ls="--", color="#dc2626", lw=1.1, label=f"Median: {np.median(dist):.1f} pc")
    ax2.set_xlabel("Distance (pc)")
    ax2.set_ylabel("Number of N60 Stars")
    ax2.set_title(f"Distance Distribution (N = {len(dist)}, Exo = {int(exo.sum())})")
    ax2.legend(frameon=True)
    fig.suptitle("Spor N60: Parkes UWL Radiometer EIRP Sensitivity & Distance Profile", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig06_n60_eirp_sensitivity_and_distance_profile.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    print("[OK] Generated 6 300-DPI figures in", FIG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
