#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N29 (100-Star Sub-2% All-Sky Sub-ms SETI)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse"
RES = WS / "results"
FIG = WS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

N23_CAT_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
N23_STAGE3_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_STAGE3_SUMMARY.json"
N27_CAT_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv"
N27_STAGE3_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_STAGE3_SUMMARY.json"
N28_STAGE3_PATH = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.6,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _save(fig: plt.Figure, name: str) -> Path:
    out = FIG / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)
    return out


def fig1_allsky_map(n23_rows: list[dict[str, str]], n27_rows: list[dict[str, str]], n29_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    fig = plt.figure(figsize=(13.8, 7.1))
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, alpha=0.35)

    n23_gbt = [r for r in n23_rows if r["telescope"] == "GBT"]
    n23_pks = [r for r in n23_rows if r["telescope"] == "Parkes"]
    n27_pks = n27_rows
    n29_etz = [r for r in n29_rows if str(r["etz_any_5kyr"]).lower() == "true"]
    n29_ruwe = [r for r in n29_rows if float(r["ruwe"]) >= 1.4 and str(r["etz_any_5kyr"]).lower() != "true"]
    n29_exo = [r for r in n29_rows if int(r["n_exoplanets"]) > 0 and float(r["ruwe"]) < 1.4 and str(r["etz_any_5kyr"]).lower() != "true"]

    groups = [
        (n23_gbt, "N23 GBT Northern L-Band (47 stars)", "#1f77b4", "o", 42),
        (n23_pks, "N23 Parkes South Core (3 stars)", "#ff7f0e", "s", 64),
        (n27_pks, "N27 Parkes South Exoplanets (25 stars)", "#2ca02c", "^", 62),
        (n29_exo, "N29 GBT Exoplanet Hosts (18 L/S stars)", "#d62728", "D", 70),
        (n29_etz, "N29 GBT Earth Transit Zone ±5 kyr (4 stars)", "#ffd700", "*", 155),
        (n29_ruwe, "N29 GBT High-RUWE / Multi-Planet (3 stars, incl. HIP71253 & HIP7513)", "#9b59b6", "P", 95),
    ]
    for sub, lbl, col, mk, sz in groups:
        if not sub:
            continue
        ras = np.array([float(r["ra_deg"]) for r in sub])
        decs = np.array([float(r["dec_deg"]) for r in sub])
        x, y = to_aitoff(ras, decs)
        ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=4 if mk != "*" else 6)

    label_offsets = {
        "HIP33226": (6, 4),
        "HIP96100": (6, -8),
        "HIP74995": (6, -10),
        "HIP51317": (6, 10),
        "HIP71253": (-42, 6),
        "HIP7513": (6, 5),
        "HIP13258": (8, 5),
        "HIP33537": (-48, -10),
        "HIP22715": (-46, 6),
        "HIP13601": (-50, -10),
    }
    for r in n29_rows:
        if r["star"] in label_offsets:
            x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
            dx, dy = label_offsets[r["star"]]
            lbl = r["common_name"] if r["common_name"] not in (r["star"],) and len(r["common_name"]) <= 9 else r["star"]
            ax.annotate(lbl, (x[0], y[0]), xytext=(dx, dy), textcoords="offset points", fontsize=7.6, fontweight="bold", color="#1a252f")

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("100-Star All-Sky Sub-Millisecond Radio-SETI Census (600 Scans, 20.13 Billion Raw Pixels)", pad=18, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.25), ncol=2, frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig1_n29_100star_allsky_subms_map.png")


def fig2_benchmark(subms: dict, n23_s3: dict, n27_s3: dict) -> None:
    bench = subms["benchmark"]
    keys = [
        ("P1_PERIODIC_BEACON_FFT", "P1: Periodic\nFFT Beacon"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2: Dispersed /\nAnti-Dispersed"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3: Sub-Band\nPacket Burst"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4: Non-Periodic\nPPM Code Train"),
    ]
    own = [bench[k]["recall_own_pct"] for k, _ in keys]
    any_r = [bench[k]["recall_any_pct"] for k, _ in keys]
    cls = [bench[k]["classical_18s_recall_pct"] for k, _ in keys]
    labels = [lbl for _, lbl in keys]
    x = np.arange(len(labels))
    w = 0.25

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.4, 5.4), gridspec_kw={"width_ratios": [1.9, 1.0, 1.0]})
    b1 = ax1.bar(x - w, own, width=w, color="#1b6ca8", label="Matched Channel Recall (%)")
    b2 = ax1.bar(x, any_r, width=w, color="#2bb3c0", label="Any-Channel Recall (%)")
    b3 = ax1.bar(x + w, cls, width=w, color="#d95f02", label="Classical 18 s Spectral (%)")
    ax1.axhline(bench["mean_signal_recall_pct"], color="#0d3b66", ls="--", lw=1.4, label=f"N29 Mean = {bench['mean_signal_recall_pct']:.2f}%")
    for b_idx, bars in enumerate((b1, b2, b3)):
        for bar in bars:
            h = bar.get_height()
            if b_idx == 0:
                ax1.text(bar.get_x() + bar.get_width() * 0.42, h + 1.5, f"{h:.1f}%", ha="right", va="bottom", fontsize=7.5, fontweight="bold", color="#0d3b66")
            elif b_idx == 1:
                ax1.text(bar.get_x() + bar.get_width() * 0.58, h + 1.5, f"{h:.1f}%", ha="left", va="bottom", fontsize=7.5, fontweight="bold", color="#0b6e78")
            else:
                ax1.text(bar.get_x() + bar.get_width() * 0.55, h + 1.5, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#a04000")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 130)
    ax1.set_ylabel("Injection-Recovery Rate (%)")
    ax1.set_title("N29 GBT Benchmark (2,000 Trials)")
    ax1.legend(loc="upper right", ncol=2, fontsize=7.8, frameon=True, facecolor="white", framealpha=0.95)

    trials = load_csv(RES / "N29_SUBMS_BENCHMARK_TRIALS.csv")
    fam_order = [k for k, _ in keys] + ["NULL_NOISE_FPR"]
    fam_short = ["P1", "P2", "P3", "P4", "NULL\n(400)"]
    box_vals = []
    for fk in fam_order:
        vals = [max(float(t["p1_score"]), float(t["p2_score"]), float(t["p3_score"]), float(t["p4_score"])) for t in trials if t["suite"] == fk]
        box_vals.append(vals)
    bp = ax2.boxplot(box_vals, tick_labels=fam_short, patch_artist=True, showfliers=True, flierprops={"markersize": 2.8, "alpha": 0.45})
    for patch, col in zip(bp["boxes"], ["#1b6ca8", "#2b8cbe", "#2bb3c0", "#41ab5d", "#6c757d"]):
        patch.set_facecolor(col)
        patch.set_alpha(0.75)
    ax2.axhline(8.5, color="#c0392b", ls="--", lw=1.2, label="Gate (~8.0–8.5σ)")
    ax2.set_yscale("log")
    ax2.set_ylim(2.0, 260.0)
    ax2.set_ylabel("Max Detection Z-Score (log)")
    ax2.set_title(f"Null FPR = {bench['NULL_NOISE_FPR']['fpr_pct']:.2f}% (0/400)")
    ax2.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="white")

    # Panel 3: Recall consistency across N23 (GBT/Parkes), N27 (Parkes), N29 (GBT)
    camps = ["N23\n(50 stars)", "N27\n(25 Parkes)", "N29\n(25 GBT)"]
    recs = [
        n23_s3["mean_signal_recall_pct"],
        n27_s3["mean_signal_recall_pct"],
        subms["benchmark"]["mean_signal_recall_pct"],
    ]
    b_c = ax3.bar(camps, recs, width=0.52, color=["#1f77b4", "#2ca02c", "#d62728"], edgecolor="black", linewidth=0.6)
    for bar in b_c:
        h = bar.get_height()
        ax3.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax3.set_ylim(80.0, 105.0)
    ax3.set_ylabel("Mean Signal Recall (%)")
    ax3.set_title("Cross-Telescope Consistency")

    fig.suptitle("Spor N29 Benchmark Calibration on Authentic GBT L-Band Noise (HIP65859 D1, RFI = 1.37%)", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    _save(fig, "fig2_n29_benchmark_p1_p4_vs_classical.png")


def fig3_sub2pct_milestone(n23_s3: dict, n27_s3: dict, n29_s3: dict) -> None:
    cohorts = [
        ("N29 GBT ETZ ±5 kyr\n(n=4 eff=3.86)", n29_s3["cohorts"]["N29_ETZ_5KYR"]),
        ("N29 GBT Dist ≤ 15 pc\n(n=10 eff=9.66)", n29_s3["cohorts"]["N29_DIST_LE_15PC"]),
        ("N29 GBT Exo Hosts\n(n=20 eff=19.31)", n29_s3["cohorts"]["N29_EXOPLANET_HOSTS"]),
        ("N29 GBT New Cohort\n(n=25 eff=24.14)", n29_s3["cohorts"]["N29_ALL_25_EFF"]),
        ("All South Parkes (N23+N27)\n(n=28 eff=27.25)", n29_s3["cohorts"]["COMBINED_SOUTH_PARKES_28STAR_EFF"]),
        ("N23 Baseline Census\n(n=50 eff=48.66)", n23_s3["cohorts"]["N23_ALL_50"]),
        ("All North GBT (N23+N29)\n(n=72 eff=69.88)", n29_s3["cohorts"]["COMBINED_NORTH_GBT_72STAR_EFF"]),
        ("N23+N27 Combined\n(n=75 eff=72.98)", n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]),
        ("All-Sky Sub-ms Exo Hosts\n(n=93 eff=90.35)", n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_EXO_EFF"]),
        ("All-Sky Sub-ms Weighted\n(N=100 eff=97.12)", n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]),
        ("All-Sky Sub-ms Raw\n(N=100 eff=100.0)", n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_RAW"]),
    ]
    names = [c[0] for c in cohorts]
    jeff = [c[1]["jeffreys_f95_pct"] for c in cohorts]
    unif = [c[1]["uniform_f95_pct"] for c in cohorts]
    y = np.arange(len(names))
    h = 0.37

    fig, ax = plt.subplots(figsize=(13.4, 7.8))
    b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%) [k=0]")
    b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%) [k=0]")
    ax.axvline(2.0, color="#c0392b", ls="--", lw=1.6, label="Sub-2.00% Milestone Threshold (2.00%)")
    for bar in b1:
        w = bar.get_width()
        ax.text(w + 0.45, bar.get_y() + bar.get_height() / 2, f"{w:.2f}%", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#0d3b66")
    for bar in b2:
        w = bar.get_width()
        ax.text(w + 0.45, bar.get_y() + bar.get_height() / 2, f"{w:.2f}%", va="center", ha="left", fontsize=8.0, color="#9c640c")

    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlim(0, 52.0)
    ax.set_xlabel("Bayesian 95% Upper Limit on Sub-ms Information-Transmitting Prevalence f_95 (%)")
    ax.set_title("Sub-ms Bayesian Prevalence Ladder: 100-Star All-Sky Census Breaks < 2.00% (1.953% Eff / 1.898% Raw)")
    ax.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig3_n29_100star_sub2pct_prevalence_milestone.png")


def fig4_scores_and_tails(cad_rows: list[dict[str, str]], tail_rows: list[dict[str, str]]) -> None:
    specs = [
        ("P1_PERIODIC_BEACON_FFT", "P1: Periodic FFT Beacon (2nd-best ON vs OFF)", "p1_on_2nd", "p1_off_max", 7.0, False),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2: Dispersed / Anti-Dispersed Pulse", "p2_on_max", "p2_off_max", 8.4, False),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3: Sub-Band Digital Packet Burst (log)", "p3_on_max", "p3_off_max", 8.8, True),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4: Non-Periodic PPM Code Train (log)", "p4_on_2nd", "p4_off_max", 6.5, True),
    ]
    top_tails = {(r["star"], r["channel"]) for r in tail_rows}
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.6))
    for ax, (ch, title, c_on, c_off, gate, use_log) in zip(axes.flat, specs):
        for r in cad_rows:
            x = float(r[c_off])
            y = float(r[c_on])
            is_tail = (r["star"], ch) in top_tails
            is_etz = str(r["etz_any_5kyr"]).lower() == "true"
            col = "#ffd700" if is_etz else ("#d62728" if is_tail else "#1f77b4")
            sz = 82 if is_etz or is_tail else 46
            mk = "*" if is_etz else ("D" if is_tail else "o")
            ax.scatter(x, y, s=sz, color=col, marker=mk, alpha=0.88, edgecolor="black", linewidth=0.55, zorder=4 if is_tail or is_etz else 3)
            if is_tail:
                custom_off = {
                    ("P3_SUBBAND_DIGITAL_PACKET", "HIP29432"): (-48, 8),
                    ("P3_SUBBAND_DIGITAL_PACKET", "HIP33226"): (-34, 14),
                    ("P3_SUBBAND_DIGITAL_PACKET", "HIP81375"): (-58, 12),
                    ("P3_SUBBAND_DIGITAL_PACKET", "HIP98698"): (-24, -26),
                    ("P4_NONPERIODIC_CODED_PPM_TRAIN", "HIP51317"): (-42, 8),
                    ("P4_NONPERIODIC_CODED_PPM_TRAIN", "HIP33226"): (10, 12),
                    ("P4_NONPERIODIC_CODED_PPM_TRAIN", "HIP33537"): (-56, 12),
                    ("P4_NONPERIODIC_CODED_PPM_TRAIN", "HIP99452"): (-58, -14),
                }.get((ch, r["star"]))
                if custom_off is None:
                    ox, oy = (-18, 7) if y > 400 or x > 600 else (5, 4)
                    ax.annotate(r["star"], (x, y), xytext=(ox, oy), textcoords="offset points", fontsize=7.5, fontweight="bold", color="#2c3e50")
                else:
                    ax.annotate(
                        r["star"], (x, y), xytext=custom_off, textcoords="offset points",
                        fontsize=7.5, fontweight="bold", color="#2c3e50",
                        arrowprops={"arrowstyle": "-", "color": "#555555", "lw": 0.7},
                    )

        lim_lo = 0.8 if use_log else 0.0
        vals = [float(r[c_on]) for r in cad_rows] + [float(r[c_off]) for r in cad_rows]
        lim_hi = max(max(vals) * (1.45 if use_log else 1.15), gate * 1.4)
        xx = np.linspace(max(lim_lo, 0.5), lim_hi, 120)
        ax.plot(xx, xx, ls=":", color="#555555", lw=1.1, label="ON = OFF (Terrestrial Symmetry)")
        ax.plot(xx, 1.30 * xx, ls="-.", color="#888888", lw=1.0, label="ON = 1.30×OFF Contrast")
        ax.axhline(gate, color="#c0392b", ls="--", lw=1.2, label=f"Stage 2 ON Gate ({gate:.1f}σ)")
        if use_log:
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlim(1.2, lim_hi)
            ax.set_ylim(0.8, lim_hi)
        else:
            ax.set_xlim(0.5, lim_hi)
            ax.set_ylim(0.5, lim_hi)
        ax.set_xlabel("Max OFF-Scan Score (σ)")
        ax.set_ylabel("Max / 2nd-Scan ON Score (σ)")
        ax.set_title(title)
        leg_loc = "lower right" if ch in ("P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN") else "upper left"
        ax.legend(loc=leg_loc, fontsize=7.8, frameon=True, facecolor="white", framealpha=0.93)

    fig.suptitle("Spor N29 All 25 GBT Stars: ON vs OFF P1–P4 Distributions (0 Stage 2 Triggers, 16 Top Tails Vetted)", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig4_n29_stage2_trigger_and_tail_distributions.png")


def fig5_eirp_and_rfi(n23_rows: list[dict[str, str]], n27_rows: list[dict[str, str]], n29_rows: list[dict[str, str]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8))

    # Panel 1: EIRP_peak vs Distance across all 100 stars
    for sub, lbl, col, mk, sz in [
        ([r for r in n23_rows if r["telescope"] == "Parkes"] + n27_rows, "Parkes 64m S-band (28 stars, SEFD=40 Jy, F=0.232 Jy ms)", "#2ca02c", "^", 52),
        ([r for r in n23_rows if r["telescope"] == "GBT"], "N23 GBT 100m L-band (47 stars, SEFD=10 Jy, F=0.058 Jy ms)", "#1f77b4", "o", 42),
        ([r for r in n29_rows if r["band"] == "L-band"], "N29 GBT 100m L-band (15 stars, SEFD=10 Jy)", "#d62728", "D", 64),
        ([r for r in n29_rows if r["band"] == "S-band"], "N29 GBT 100m S-band (10 stars, SEFD=10 Jy)", "#9467bd", "s", 64),
    ]:
        ds = [float(r["dist_pc"]) for r in sub]
        es = [float(r["eirp_peak_gw"]) / 1e9 for r in sub]
        ax1.scatter(ds, es, s=sz, color=col, marker=mk, alpha=0.88, edgecolor="black", linewidth=0.45, label=lbl, zorder=4)

    for star_lbl, off in [("HIP33226", (6, -14)), ("HIP74995", (10, -8)), ("HIP13601", (-54, 10))]:
        r = next(x for x in n29_rows if x["star"] == star_lbl)
        ax1.annotate(
            r["star"], (float(r["dist_pc"]), float(r["eirp_peak_gw"]) / 1e9),
            xytext=off, textcoords="offset points", fontsize=7.8, fontweight="bold",
            arrowprops={"arrowstyle": "-", "color": "#555555", "lw": 0.7},
        )

    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xlabel("Gaia DR3 Distance d (pc)")
    ax1.set_ylabel("8.5σ Peak Sub-ms Pulse EIRP Threshold (10$^{9}$ GW = 10$^{18}$ W)")
    ax1.set_title("Sub-ms Pulse Energy & EIRP Sensitivity Across All 100 Stars")
    ax1.legend(loc="upper left", fontsize=7.6, frameon=True, facecolor="white", framealpha=0.94)

    # Panel 2: N29 RFI channel-masking budget sorted by star
    s_n29 = sorted(n29_rows, key=lambda r: float(r["mean_rfi_pct"]))
    names = [r["star"] for r in s_n29]
    vals = [float(r["mean_rfi_pct"]) for r in s_n29]
    cols = ["#1b6ca8" if r["band"] == "L-band" else "#9b59b6" for r in s_n29]
    y = np.arange(len(names))
    ax2.barh(y, vals, color=cols, edgecolor="black", linewidth=0.4)
    for idx, v in enumerate(vals):
        ax2.text(v + 0.8, idx, f"{v:.1f}%", va="center", ha="left", fontsize=7.3)
    ax2.set_yticks(y)
    ax2.set_yticklabels(names, fontsize=7.6)
    ax2.set_xlim(0, 74.0)
    ax2.set_xlabel("Mean Masked Raw Channels (%) [64-Subband Hygiene]")
    ax2.set_title("N29 RFI Masking Hygiene (Blue = GBT L-band, Purple = GBT S-band)")

    fig.suptitle("Spor N29 Physical Sensitivity & Raw Channel Hygiene (dt = 349.525 µs, BW = 375 MHz)", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig5_n29_eirp_fluence_and_rfi_budget.png")


def fig6_pre_dr4_scorecard(n28_s3: dict, n29_s3: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.8), gridspec_kw={"width_ratios": [1.25, 1.15]})

    # Panel 1: Dual-Mode All-Sky Census comparison (Fine-Channel vs Sub-Millisecond)
    cats = [
        "All-Sky Stars\nAudited",
        "All-Sky Scans\n(ABACAD/SRSRSR)",
        "Exoplanet Hosts\nCovered",
        "South Parkes\nStars",
        "North GBT\nStars",
    ]
    fine_vals = [
        int(n28_s3["combined_allsky_ls_stars_total"]),
        int(n28_s3["combined_allsky_ls_scans_total"]),
        int(n28_s3["cohorts"]["COMBINED_ALLSKY_EXO_HOSTS_EFF"]["n_raw"]),
        30,  # N22 (5) + N26 (25) Southern Parkes Fine-Channel
        175, # N22 (95) + N25 (30) + N28 (50) Northern GBT Fine-Channel
    ]
    subms_vals = [
        n29_s3["combined_with_n23_n27"]["combined_stars"],
        n29_s3["combined_with_n23_n27"]["combined_scans"],
        n29_s3["combined_with_n23_n27"]["combined_exoplanet_hosts"],
        n29_s3["combined_with_n23_n27"]["combined_south_parkes_stars"],
        n29_s3["combined_with_n23_n27"]["combined_north_gbt_stars"],
    ]
    x = np.arange(len(cats))
    w = 0.36
    b1 = ax1.bar(x - w / 2, fine_vals, width=w, color="#1b6ca8", label="Fine-Channel Mode (N22+N25+N26+N28: 205 Stars, 19,840 Blocks)")
    b2 = ax1.bar(x + w / 2, subms_vals, width=w, color="#d95f02", label="Sub-ms Mode (N23+N27+N29: 100 Stars, 20.13B Raw Pixels)")
    for b_idx, bars in enumerate((b1, b2)):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h * 1.07, f"{int(h)}", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax1.set_yscale("log")
    ax1.set_ylim(10, 3200)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats)
    ax1.set_ylabel("Count (log scale)")
    ax1.set_title("Pre-Gaia-DR4 Dual-Mode All-Sky Blind-Spot Census Footprint")
    ax1.legend(loc="upper right", fontsize=7.8, frameon=True, facecolor="white", framealpha=0.94)

    # Panel 2: Key Bayesian f_95 upper limits across both modes
    milestones = [
        ("Sub-ms N23\n(50 stars)", 3.851, 5.855),
        ("Sub-ms N23+N27\n(75 stars)", 2.589, 3.968),
        ("Sub-ms 100-Star\n(N29 Weighted)", n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["jeffreys_f95_pct"], n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["uniform_f95_pct"]),
        ("Sub-ms 100-Star\n(N29 Raw)", n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_RAW"]["jeffreys_f95_pct"], n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_RAW"]["uniform_f95_pct"]),
        ("Fine-Ch 205-Star\n(N28 Weighted)", n28_s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]["jeffreys_f95_pct"], n28_s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]["uniform_f95_pct"]),
        ("Fine-Ch 205-Star\n(N28 Raw)", n28_s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_RAW"]["jeffreys_f95_pct"], n28_s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_RAW"]["uniform_f95_pct"]),
    ]
    m_lbls = [m[0] for m in milestones]
    m_j = [m[1] for m in milestones]
    m_u = [m[2] for m in milestones]
    xm = np.arange(len(m_lbls))
    b_j = ax2.bar(xm - w / 2, m_j, width=w, color="#1b4332", label="Jeffreys 95% Upper Limit (%)")
    b_u = ax2.bar(xm + w / 2, m_u, width=w, color="#f39c12", label="Uniform 95% Upper Limit (%)")
    for idx, (bj, bu) in enumerate(zip(b_j, b_u)):
        ax2.text(bj.get_x() + bj.get_width() * 0.42, bj.get_height() + 0.10, f"{bj.get_height():.2f}%", ha="right", va="bottom", fontsize=7.4, fontweight="bold", color="#1b4332")
        ax2.text(bu.get_x() + bu.get_width() * 0.58, bu.get_height() + 0.10, f"{bu.get_height():.2f}%", ha="left", va="bottom", fontsize=7.4, fontweight="bold", color="#9c640c")
    ax2.axhline(2.0, color="#c0392b", ls="--", lw=1.2, label="2.00% Milestone")
    ax2.axhline(1.0, color="#2c3e50", ls=":", lw=1.2, label="1.00% Milestone")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(m_lbls, rotation=18, ha="right", fontsize=8.2)
    ax2.set_ylim(0, 7.2)
    ax2.set_ylabel("Prevalence Upper Limit f_95 (%) [0 ETI]")
    ax2.set_title("Sub-1% Fine-Channel & Sub-2% Sub-ms Readiness for Dec 2 Gaia DR4")
    ax2.legend(loc="upper right", fontsize=7.8, frameon=True, facecolor="white", framealpha=0.94)

    fig.suptitle("Spor N29 Pre-Gaia-DR4 Dual-Mode Radio-SETI Readiness Synthesis (Dec 1, 2026)", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig6_n29_pre_dr4_readiness_synthesis.png")


def main() -> int:
    subms = json.loads((RES / "N29_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n23_s3 = json.loads(N23_STAGE3_PATH.read_text(encoding="utf-8"))
    n27_s3 = json.loads(N27_STAGE3_PATH.read_text(encoding="utf-8"))
    n28_s3 = json.loads(N28_STAGE3_PATH.read_text(encoding="utf-8"))
    n29_s3 = json.loads((RES / "N29_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES / "N29_CADENCE_SUMMARY.csv")
    tail_rows = load_csv(RES / "N29_SUBGATE_TAIL_AUDIT.csv")
    n23_rows = load_csv(N23_CAT_PATH)
    n27_rows = load_csv(N27_CAT_PATH)
    n29_rows = load_csv(RES / "N29_25STAR_GBT_SUBMS_CATALOG.csv")

    fig1_allsky_map(n23_rows, n27_rows, n29_rows)
    fig2_benchmark(subms, n23_s3, n27_s3)
    fig3_sub2pct_milestone(n23_s3, n27_s3, n29_s3)
    fig4_scores_and_tails(cad_rows, tail_rows)
    fig5_eirp_and_rfi(n23_rows, n27_rows, n29_rows)
    fig6_pre_dr4_scorecard(n28_s3, n29_s3)
    print("[FIG] All 6 300-DPI Spor N29 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
