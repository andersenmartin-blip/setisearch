#!/usr/bin/env python3
"""Spor N59 Publication-Grade Figures (6 x 300-DPI PNGs, English journal labels)."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
RES59 = WS59 / "results"
FIG59 = WS59 / "figures"
FIG59.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.0,
    "figure.titlesize": 13,
})


def load_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _aitoff_xy(ra_deg: float, dec_deg: float) -> tuple[float, float]:
    lon = math.radians(((ra_deg + 180.0) % 360.0) - 180.0)
    lon = -lon  # astronomical RA increases left
    lat = math.radians(max(-89.9, min(89.9, dec_deg)))
    return lon, lat


def fig01_allsky(syn, union_rows):
    fig = plt.figure(figsize=(13.8, 6.2))
    ax = fig.add_subplot(111, projection="aitoff")
    fig.suptitle("Dual-Regime 1,000 + 1,000 Radio-SETI All-Sky Survey (N11A–N58, k = 0)", fontweight="bold", y=0.98)

    groups = [
        ("FINE_ONLY", "#3182ce", "o", 18, 0.72, "Fine-Channel Only (N = 307)"),
        ("SUBMS_ONLY", "#dd6b20", "^", 20, 0.74, "Sub-ms Only (N = 307)"),
        ("DUAL_REGIME", "#2f855a", "D", 20, 0.78, "Dual-Regime Fine ∩ Sub-ms (N = 693)"),
    ]
    for grp, col, mk, sz, alpha, lbl in groups:
        xs, ys = [], []
        for r in union_rows:
            if r["regime_coverage"] == grp:
                x, y = _aitoff_xy(float(r["ra_deg"]), float(r["dec_deg"]))
                xs.append(x)
                ys.append(y)
        ax.scatter(xs, ys, c=col, marker=mk, s=sz, alpha=alpha, edgecolors="none", label=lbl, zorder=3)

    # Highlight southern Parkes boundary Dec ~ -15 deg gently
    dec_ra = np.linspace(0, 360, 200)
    bx, by = zip(*[_aitoff_xy(float(a), -15.0) for a in dec_ra])
    o = np.argsort(bx)
    ax.plot(np.array(bx)[o], np.array(by)[o], color="#718096", linestyle=":", linewidth=1.0, alpha=0.65, label="Approx. GBT / Parkes Boundary (Dec ≈ −15°)")

    ax.grid(True, alpha=0.32)
    ax.set_title(
        f"Unified Union: {syn['union_meta']['union_unique_total']:,} Unique Stars "
        f"(2,040 Cadences, 12,240 Scans, {syn['union_meta']['union_exo_hosts']} Exoplanet Hosts; "
        f"TIC332064670 = HIP43587 @ 0.87\")",
        fontsize=10.2, pad=18,
    )
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=True, fontsize=8.8)
    fig.tight_layout(rect=[0.01, 0.06, 0.99, 0.94])
    fig.savefig(FIG59 / "fig01_n59_allsky_dual_regime_1000x1000_map.png", dpi=300)
    plt.close(fig)


def fig02_trajectory(lin37):
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.7))
    fig.suptitle("Cumulative Survey Growth & Jeffreys 95% Upper Limits (N11A–N58, k = 0)", fontweight="bold")

    def beta0_jf(n_eff: float) -> float:
        # Exact Jeffreys k=0 95% upper bound via Beta(0.5, n_eff+0.5) approximation accurate to <1e-4 for N>=9
        lo, hi = 0.0, 1.0
        a, b = 0.5, max(n_eff + 0.5, 0.5)
        for _ in range(70):
            mid = 0.5 * (lo + hi)
            bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(max(mid, 1e-30)) + b * math.log(max(1.0 - mid, 1e-30)))
            # Lentz continued fraction
            qab, qap, qam = a + b, a + 1.0, a - 1.0
            def cf(x0, a0, b0):
                c = 1.0
                d0 = 1.0 - (a0 + b0) * x0 / (a0 + 1.0)
                d = 1.0 / (d0 if abs(d0) >= 1e-30 else 1e-30)
                h = d
                for m in range(1, 150):
                    m2 = 2 * m
                    aa = m * (b0 - m) * x0 / ((a0 - 1.0 + m2) * (a0 + m2))
                    d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
                    c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
                    h *= d * c
                    aa = -(a0 + m) * (a0 + b0 + m) * x0 / ((a0 + m2) * (a0 + 1.0 + m2))
                    d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
                    c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
                    del_v = d * c
                    h *= del_v
                    if abs(del_v - 1.0) < 1e-12:
                        break
                return h
            cdf = bt * cf(mid, a, b) / a if mid < (a + 1.0) / (a + b + 2.0) else 1.0 - bt * cf(1.0 - mid, b, a) / b
            if cdf < 0.95:
                lo = mid
            else:
                hi = mid
        return 100.0 * 0.5 * (lo + hi)

    fine_l = [r for r in lin37 if r["regime"] == "FINE_CHANNEL"]
    sub_l = [r for r in lin37 if r["regime"] == "SUBMS"]

    fx, fy, fn = [], [], 0
    for r in fine_l:
        fn += int(r["n_unique_stars"])
        fx.append(r["campaign"])
        fy.append(fn)
    sx, sy, sn = [], [], 0
    for r in sub_l:
        sn += int(r["n_unique_stars"])
        sx.append(r["campaign"])
        sy.append(sn)

    ax_l.plot(range(len(fx)), fy, marker="o", color="#2b6cb0", linewidth=2.2, label="Fine-Channel (N11A–N54, 1,000 stars)")
    ax_l.plot(range(len(sx)), sy, marker="^", color="#dd6b20", linewidth=2.2, label="Sub-ms (N23–N58, 1,000 stars)")
    ax_l.axhline(1000, color="#2f855a", linestyle="--", linewidth=1.2, label="Symmetric 1,000-Star Target")
    ax_l.set_xticks(range(len(fx)))
    ax_l.set_xticklabels(fx, rotation=45, ha="right", fontsize=7.5)
    ax_l.set_ylabel("Cumulative Beam-Independent Stars")
    ax_l.set_ylim(0, 1140)
    ax_l.set_title("Campaign Progression (16 Fine + 13 Sub-ms Surveys)", fontsize=10.5)
    ax_l.grid(alpha=0.28)
    ax_l.legend(loc="upper left", fontsize=8.2)

    # Right: exact k=0 f95 trajectory on log scale
    ff95 = [beta0_jf(n * 0.963933) for n in fy]
    sf95 = [beta0_jf(n * 0.971510) for n in sy]
    ax_r.plot(fy, ff95, marker="o", color="#2b6cb0", linewidth=2.2, label="Fine-Channel Jeffreys f95 (EFF)")
    ax_r.plot(sy, sf95, marker="^", color="#dd6b20", linewidth=2.2, label="Sub-ms Jeffreys f95 (EFF)")
    ax_r.scatter([1307], [0.15171], s=140, marker="*", color="#2f855a", zorder=6, label="Unified Union (1,307 stars): 0.152%")
    ax_r.axhline(0.20, color="#1a365d", linestyle=":", linewidth=1.2, label="0.20% Benchmark Line")
    ax_r.annotate("0.199%", xy=(1000, ff95[-1]), xytext=(860, 0.27), fontsize=8.2, fontweight="bold", color="#2b6cb0", arrowprops=dict(arrowstyle="->", lw=0.8, color="#2b6cb0"))
    ax_r.annotate("0.197%", xy=(1000, sf95[-1]), xytext=(920, 0.125), fontsize=8.2, fontweight="bold", color="#dd6b20", arrowprops=dict(arrowstyle="->", lw=0.8, color="#dd6b20"))
    ax_r.annotate("0.152%\n(1,307 unique)", xy=(1307, 0.15171), xytext=(1090, 0.28), fontsize=8.0, fontweight="bold", color="#2f855a", arrowprops=dict(arrowstyle="->", lw=0.8, color="#2f855a"))
    ax_r.set_yscale("log")
    ax_r.set_xlim(0, 1410)
    ax_r.set_ylim(0.10, 30.0)
    ax_r.set_xlabel("Cumulative Stars Analyzed (k = 0)")
    ax_r.set_ylabel("95% Credible Upper Limit f95 (%)")
    ax_r.set_title("Jeffreys f95 Convergence Across 1.1–11.1 GHz", fontsize=10.5)
    ax_r.grid(True, which="both", alpha=0.25)
    ax_r.legend(loc="upper right", fontsize=8.0)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG59 / "fig02_n59_campaign_growth_and_k0_trajectory.png", dpi=300)
    plt.close(fig)


def fig03_benchmark_and_forensics(syn, lin37):
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.8))
    fig.suptitle("Blind-Spot Injection Calibration (56,600 Trials) & Forensic Resolution Ledger (158/158)", fontweight="bold")

    # Left: per-campaign recall vs classical baseline
    fine_b = [r for r in lin37 if r["regime"] == "FINE_CHANNEL" and float(r["bench_recall_pct"]) > 0]
    sub_b = [r for r in lin37 if r["regime"] == "SUBMS" and float(r["bench_recall_pct"]) > 0]
    ax_l.plot(range(len(fine_b)), [float(r["bench_recall_pct"]) for r in fine_b], marker="o", color="#2b6cb0", linewidth=2.0,
              label=f"Fine G1–G4 (w-mean {syn['fine_stats']['weighted_mean_recall_pct']:.2f}%, n={syn['fine_stats']['bench_trials_total']:,})")
    ax_l.plot(range(len(sub_b)), [float(r["bench_recall_pct"]) for r in sub_b], marker="^", color="#dd6b20", linewidth=2.0,
              label=f"Sub-ms P1–P4 (w-mean {syn['subms_stats']['weighted_mean_recall_pct']:.2f}%, n={syn['subms_stats']['bench_trials_total']:,})")
    ax_l.axhline(0.0, color="#c53030", linestyle="--", linewidth=1.3, label="Classical 1-bin / 18s Baseline (~0.00%)")
    ax_l.axhline(95.0, color="#2f855a", linestyle=":", linewidth=1.1, label="95% Recall Reference")
    ax_l.set_xlabel("Survey Index (Chronological Campaign Order)")
    ax_l.set_ylabel("Mean Signal Recall (%)")
    ax_l.set_ylim(-5, 108)
    ax_l.set_title("Injection Recovery Across 29 Radio Surveys", fontsize=10.5)
    ax_l.grid(alpha=0.28)
    ax_l.legend(loc="center right", fontsize=8.0, framealpha=0.94)

    # Right: stacked triggers by campaign (top campaigns with triggers > 0)
    trig_rows = [r for r in lin37 if int(r["stage2_triggers"]) > 0]
    labels = [f"{r['campaign']} ({'F' if r['regime']=='FINE_CHANNEL' else 'S'})" for r in trig_rows]
    vals = [int(r["stage2_triggers"]) for r in trig_rows]
    cols = ["#2b6cb0" if r["regime"] == "FINE_CHANNEL" else "#dd6b20" for r in trig_rows]
    y = np.arange(len(labels))
    ax_r.barh(y, vals, color=cols, height=0.72)
    ax_r.set_yticks(y)
    ax_r.set_yticklabels(labels, fontsize=7.6)
    ax_r.invert_yaxis()
    ax_r.set_xlabel("Stage 2 Triggers (100% Objectively Resolved RFI, k = 0)")
    ax_r.set_xlim(0, max(vals) + 6)
    for i, v in enumerate(vals):
        ax_r.text(v + 0.4, i, str(v), va="center", fontsize=7.5)
    ax_r.set_title(
        f"Complete Forensic Ledger: {syn['combined_stage2_triggers_total']}/{syn['combined_stage2_triggers_total']} Resolved "
        f"(Fine={syn['fine_stats']['stage2_triggers_total']}, Sub-ms={syn['subms_stats']['stage2_triggers_total']}, k=0)",
        fontsize=9.8,
    )
    ax_r.grid(axis="x", alpha=0.25)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG59 / "fig03_n59_blindspot_benchmark_and_forensic_ledger.png", dpi=300)
    plt.close(fig)


def fig04_rate_luminosity(syn):
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.8))
    fig.suptitle("Transmitter Rate–Luminosity Upper Limits & Literature Comparison (k = 0)", fontweight="bold")

    # Left: Fine-channel f95 vs EIRP (W) + literature markers
    fc = syn["fine_rate_curve"]
    xs_f = [float(r["threshold_si"]) for r in fc if r["n_raw"] > 0]
    ys_f = [float(r["jeffreys_f95_pct"]) for r in fc if r["n_raw"] > 0]
    ys_fu = [float(r["uniform_f95_pct"]) for r in fc if r["n_raw"] > 0]
    ax_l.plot(xs_f, ys_f, marker="o", color="#2b6cb0", linewidth=2.2, label="This Work Fine-ch (Jeffreys 95%)")
    ax_l.plot(xs_f, ys_fu, marker="s", linestyle="--", color="#63b3ed", linewidth=1.6, label="This Work Fine-ch (Uniform 95%)")

    lit_pts = [
        (1e13, 0.27, "Enriquez+17", "#718096", (-2, 14)),
        (1e13, 0.14, "Price+20", "#4a5568", (10, -14)),
        (2.2e12, 6.0, "Margot+21", "#805ad5", (8, -2)),
        (1e14, 1.6, "Gajjar+21", "#d69e2e", (-45, 10)),
        (1e13, 0.23, "Ma+23", "#2f855a", (10, 8)),
    ]
    for lx, ly, ltxt, lcol, (dx, dy) in lit_pts:
        ax_l.scatter([lx], [ly], s=65, marker="D", color=lcol, zorder=5)
        ax_l.annotate(ltxt, xy=(lx, ly), xytext=(dx, dy), textcoords="offset points", fontsize=7.6, color=lcol, fontweight="bold")

    ax_l.set_xscale("log")
    ax_l.set_yscale("log")
    ax_l.set_xlim(5e9, 3e16)
    ax_l.set_ylim(0.09, 35.0)
    ax_l.set_xlabel("Minimum Detectable EIRP Threshold (W)")
    ax_l.set_ylabel("95% Transmitter Rate Upper Limit f95 (%)")
    ax_l.set_title("Fine-Channel Regime (1,000 Stars, G1–G4, 1.1–11.1 GHz)", fontsize=10.2)
    ax_l.grid(True, which="both", alpha=0.25)
    ax_l.legend(loc="upper right", fontsize=7.8)

    # Right: Sub-ms f95 vs E_iso (J)
    sc = syn["subms_rate_curve"]
    xs_s = [float(r["threshold_si"]) for r in sc if r["n_raw"] > 0]
    ys_s = [float(r["jeffreys_f95_pct"]) for r in sc if r["n_raw"] > 0]
    ys_su = [float(r["uniform_f95_pct"]) for r in sc if r["n_raw"] > 0]
    ax_r.plot(xs_s, ys_s, marker="^", color="#dd6b20", linewidth=2.2, label="This Work Sub-ms (Jeffreys 95%)")
    ax_r.plot(xs_s, ys_su, marker="v", linestyle="--", color="#f6ad55", linewidth=1.6, label="This Work Sub-ms (Uniform 95%)")
    ax_r.axhline(0.20, color="#1a365d", linestyle=":", linewidth=1.2, label="0.20% All-Sky Target")
    ax_r.axhline(1.00, color="#c53030", linestyle="--", linewidth=1.1, label="1.00% Reference")
    ax_r.axvline(syn["subms_e_iso_median_tj"] * 1e12, color="#2f855a", linestyle="-.", linewidth=1.1,
                 label=f"Median Sensitivity ({syn['subms_e_iso_median_tj']:,.0f} TJ)")
    ax_r.set_xscale("log")
    ax_r.set_yscale("log")
    ax_r.set_xlim(5e12, 2e18)
    ax_r.set_ylim(0.12, 110.0)
    ax_r.set_xlabel("Isotropic Pulse Energy Threshold E_iso (J)")
    ax_r.set_ylabel("95% Transmitter Rate Upper Limit f95 (%)")
    ax_r.set_title("Sub-ms Regime (1,000 Stars, P1–P4, 349.5 μs, 205.35B px)", fontsize=10.0)
    ax_r.grid(True, which="both", alpha=0.25)
    ax_r.legend(loc="upper right", fontsize=7.8)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG59 / "fig04_n59_eirp_and_pulse_energy_rate_limits.png", dpi=300)
    plt.close(fig)


def fig05_band_symmetry(syn):
    fig, ax = plt.subplots(figsize=(13.6, 6.2))
    fig.suptitle("Symmetric 1,000 + 1,000 Receiver-Band & Exoplanet Constraints (Jeffreys 95% f95, k = 0)", fontweight="bold")

    co = syn["cohorts"]
    cats = ["All-Sky\n(1,000)", "North\nGBT", "South\nParkes", "C+X\nCombined", "Exoplanet\nHosts", "GBT_L", "GBT_S", "GBT_C", "GBT_X"]
    fine_keys = ["FINE_1000_EFF", "FINE_NORTH_GBT_EFF", "FINE_SOUTH_PARKES_EFF", "FINE_CX_432_EFF", "FINE_EXO_340_EFF", "FINE_LBAND_EFF", "FINE_SBAND_EFF", "FINE_CBAND_EFF", "FINE_XBAND_EFF"]
    sub_keys = ["SUBMS_1000_EFF", "SUBMS_NORTH_GBT_EFF", "SUBMS_SOUTH_PARKES_EFF", "SUBMS_CX_454_EFF", "SUBMS_EXO_576_EFF", "SUBMS_LBAND_EFF", "SUBMS_SBAND_EFF", "SUBMS_CBAND_EFF", "SUBMS_XBAND_EFF"]

    fv = [float(co[k]["jeffreys_f95_pct"]) for k in fine_keys]
    sv = [float(co[k]["jeffreys_f95_pct"]) for k in sub_keys]

    x = np.arange(len(cats))
    w = 0.37
    b1 = ax.bar(x - w / 2, fv, width=w, color="#2b6cb0", label="Fine-Channel Regime (N11A–N54, 1,000 stars, k=0)")
    b2 = ax.bar(x + w / 2, sv, width=w, color="#dd6b20", label="Sub-ms Regime (N23–N58, 1,000 stars, k=0)")
    ax.axhline(0.20, color="#1a365d", linestyle=":", linewidth=1.2, label="0.20% All-Sky Milestone")
    ax.axhline(1.00, color="#c53030", linestyle="--", linewidth=1.2, label="1.00% Single-Band Threshold (All 4 GBT Bands < 1%!)")

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.03, f"{h:.3f}%", ha="center", va="bottom", fontsize=7.0, rotation=90)

    ax.set_xticks(x)
    ax_lbls = [
        f"{c}\nF:{co[fk]['n_raw']} / S:{co[sk]['n_raw']}"
        for c, fk, sk in zip(cats, fine_keys, sub_keys)
    ]
    ax.set_xticklabels(ax_lbls, fontsize=8.0)
    ax.set_ylabel("Jeffreys 95% Upper Limit f95 (%) — EFF, k = 0")
    ax.set_ylim(0, 2.38)
    ax.grid(axis="y", alpha=0.28)
    ax.legend(loc="upper right", fontsize=8.3, framealpha=0.95)
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    fig.savefig(FIG59 / "fig05_n59_four_band_and_exoplanet_symmetry.png", dpi=300)
    plt.close(fig)


def fig06_distance_and_venn(syn):
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(14.4, 5.9), gridspec_kw={"width_ratios": [1.0, 1.15]})
    fig.suptitle("Dual-Regime Overlap (Fine ∩ Sub-ms) & Distance-Shell Constraints (k = 0)", fontweight="bold")

    # Left: clean Venn schematic
    um = syn["union_meta"]
    ax_l.set_xlim(-2.2, 2.2)
    ax_l.set_ylim(-1.6, 1.6)
    ax_l.set_aspect("equal")
    ax_l.axis("off")
    c1 = patches.Circle((-0.62, 0.0), 1.05, facecolor="#3182ce", alpha=0.35, edgecolor="#2b6cb0", linewidth=2.4)
    c2 = patches.Circle((0.62, 0.0), 1.05, facecolor="#dd6b20", alpha=0.35, edgecolor="#c05621", linewidth=2.4)
    ax_l.add_patch(c1)
    ax_l.add_patch(c2)
    ax_l.text(-1.12, 0.12, f"{um['fine_only']}\nFine\nOnly", ha="center", va="center", fontsize=11, fontweight="bold", color="#1a365d")
    ax_l.text(0.0, 0.12, f"{um['dual_regime_total']}\nDual-\nRegime", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#22543d")
    ax_l.text(1.12, 0.12, f"{um['subms_only']}\nSub-ms\nOnly", ha="center", va="center", fontsize=11, fontweight="bold", color="#7b341e")
    ax_l.text(-0.85, 1.22, "Fine-Channel\n1,000 stars (k=0)", ha="center", va="center", fontsize=9.2, fontweight="bold", color="#2b6cb0")
    ax_l.text(0.85, 1.22, "Sub-ms\n1,000 stars (k=0)", ha="center", va="center", fontsize=9.2, fontweight="bold", color="#c05621")
    ax_l.text(
        0.0, -1.28,
        f"Deduplicated Union: {um['union_unique_total']:,} Unique Stars (f95 = {syn['cohorts']['UNION_ALLSKY_UNIQUE_EFF']['jeffreys_f95_pct']:.3f}% EFF)\n"
        f"Exoplanet Hosts: {um['union_exo_hosts']} Union / {um['dual_regime_exo_hosts']} Dual-Regime (incl. TIC332064670 = HIP43587 @ 0.87\")",
        ha="center", va="center", fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.35", fc="#f7fafc", ec="#cbd5e0"),
    )
    ax_l.set_title("Exact-Name + 60\" Coordinate Deduplication", fontsize=10.5, pad=6)

    # Right: Distance shell limits
    co = syn["cohorts"]
    shells = ["≤ 10 pc", "≤ 25 pc", "≤ 50 pc", "≤ 100 pc", "All-Sky"]
    uk = ["UNION_LE_10PC_EFF", "UNION_LE_25PC_EFF", "UNION_LE_50PC_EFF", "UNION_LE_100PC_EFF", "UNION_ALLSKY_UNIQUE_EFF"]
    fk = ["FINE_LE_10PC_EFF", "FINE_LE_25PC_EFF", "FINE_LE_50PC_EFF", "FINE_LE_100PC_EFF", "FINE_1000_EFF"]
    sk = ["SUBMS_LE_10PC_EFF", "SUBMS_LE_25PC_EFF", "SUBMS_LE_50PC_EFF", "SUBMS_LE_100PC_EFF", "SUBMS_1000_EFF"]

    x = np.arange(len(shells))
    w = 0.26
    bu = ax_r.bar(x - w, [float(co[k]["jeffreys_f95_pct"]) for k in uk], width=w, color="#2f855a", label="Unified Union (1,307 max)")
    bf = ax_r.bar(x, [float(co[k]["jeffreys_f95_pct"]) for k in fk], width=w, color="#2b6cb0", label="Fine-Channel (1,000 max)")
    bs = ax_r.bar(x + w, [float(co[k]["jeffreys_f95_pct"]) for k in sk], width=w, color="#dd6b20", label="Sub-ms (1,000 max)")

    for bars in (bu, bf, bs):
        for bar in bars:
            h = bar.get_height()
            ax_r.text(bar.get_x() + bar.get_width() / 2, h + 0.04, f"{h:.2f}%", ha="center", va="bottom", fontsize=6.8, rotation=90)

    ax_r.axhline(0.20, color="#1a365d", linestyle=":", linewidth=1.1, label="0.20% Reference")
    ax_r.set_xticks(x)
    ax_r.set_xticklabels([f"{s}\n(N_U={co[k]['n_raw']})" for s, k in zip(shells, uk)], fontsize=8.3)
    ax_r.set_ylabel("Jeffreys 95% Upper Limit f95 (%) — EFF, k = 0")
    ax_r.set_ylim(0, 2.38)
    ax_r.set_title("Volume-Limited Solar Neighborhood Constraints", fontsize=10.5)
    ax_r.grid(axis="y", alpha=0.28)
    ax_r.legend(loc="upper right", fontsize=8.0)

    fig.tight_layout(rect=[0, 0.02, 1, 0.92])
    fig.savefig(FIG59 / "fig06_n59_distance_shell_and_dual_regime_venn.png", dpi=300)
    plt.close(fig)


def main() -> int:
    syn = json.loads((RES59 / "N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    union_rows = load_csv(RES59 / "N59_UNIFIED_MASTER_CATALOG.csv")
    lin37 = load_csv(RES59 / "N59_CAMPAIGN_LINEAGE_37.csv")
    fig01_allsky(syn, union_rows)
    fig02_trajectory(lin37)
    fig03_benchmark_and_forensics(syn, lin37)
    fig04_rate_luminosity(syn)
    fig05_band_symmetry(syn)
    fig06_distance_and_venn(syn)
    print("Generated 6 PNGs in", FIG59)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
