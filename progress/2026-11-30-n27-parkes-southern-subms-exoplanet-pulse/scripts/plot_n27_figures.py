#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N27 Parkes Southern Sub-ms SETI."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse"
RES = WS / "results"
FIG = WS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

N23_CAT_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
N23_STAGE3_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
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


def fig01_benchmark(subms: dict) -> None:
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

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6), gridspec_kw={"width_ratios": [2.25, 1.0]})
    b1 = ax1.bar(x - w, own, width=w, color="#1b6ca8", label="N27 Matched Channel Recall (%)")
    b2 = ax1.bar(x, any_r, width=w, color="#2bb3c0", label="N27 Any-Channel Recall (%)")
    b3 = ax1.bar(x + w, cls, width=w, color="#d95f02", label="Classical 18 s Spectral Recall (%)")
    ax1.axhline(bench["mean_signal_recall_pct"], color="#0d3b66", ls="--", lw=1.4, label=f"Mean Signal Recall = {bench['mean_signal_recall_pct']:.2f}%")
    for b_idx, bars in enumerate((b1, b2, b3)):
        for bar in bars:
            h = bar.get_height()
            if b_idx == 0:
                ax1.text(bar.get_x() + bar.get_width() * 0.42, h + 1.4, f"{h:.2f}%", ha="right", va="bottom", fontsize=7.6, fontweight="bold", color="#0d3b66")
            elif b_idx == 1:
                ax1.text(bar.get_x() + bar.get_width() * 0.58, h + 1.4, f"{h:.2f}%", ha="left", va="bottom", fontsize=7.6, fontweight="bold", color="#0b6e78")
            else:
                ax1.text(bar.get_x() + bar.get_width() * 0.55, h + 1.4, f"{h:.2f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#a04000")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 128)
    ax1.set_ylabel("Injection-Recovery Rate (%)")
    ax1.set_title("Parkes S-Band Sub-ms Injection Benchmark (2,000 Noise-Calibrated Trials)")
    ax1.legend(loc="upper right", ncol=2, fontsize=8.3, frameon=True, facecolor="white", framealpha=0.94)

    # Panel 2: Trial-by-trial SNR distributions from CSV
    trials = load_csv(RES / "N27_SUBMS_BENCHMARK_TRIALS.csv")
    fam_order = [k for k, _ in keys] + ["NULL_NOISE_FPR"]
    fam_short = ["P1", "P2", "P3", "P4", "NULL\n(400 trials)"]
    box_vals = []
    for fk in fam_order:
        vals = []
        for t in trials:
            if t["suite"] == fk:
                mx = max(float(t["p1_score"]), float(t["p2_score"]), float(t["p3_score"]), float(t["p4_score"]))
                vals.append(mx)
        box_vals.append(vals)

    bp = ax2.boxplot(box_vals, tick_labels=fam_short, patch_artist=True, showfliers=True, flierprops={"markersize": 3, "alpha": 0.45})
    colors = ["#1b6ca8", "#2b8cbe", "#2bb3c0", "#41ab5d", "#6c757d"]
    for patch, col in zip(bp["boxes"], colors):
        patch.set_facecolor(col)
        patch.set_alpha(0.72)
    ax2.axhline(8.5, color="#c0392b", ls="--", lw=1.3, label="N27 Gate (~8.0-8.5σ)")
    ax2.set_yscale("log")
    ax2.set_ylim(2.0, 250.0)
    ax2.set_ylabel("Max Detection Z-Score across P1–P4 (log)")
    ax2.set_title(f"Null FPR = {bench['NULL_NOISE_FPR']['fpr_pct']:.2f}% (0/400) on GJ1061 R3")
    ax2.legend(loc="upper right", frameon=True, facecolor="white")

    fig.suptitle("Spor N27 Calibration on Authentic Parkes 64m S-Band Background (dt = 349.525 us, 375 MHz)", fontsize=13, fontweight="bold", y=1.02)
    _save(fig, "fig_n27_01_parkes_subms_benchmark.png")


def fig02_25star_scores(cad_rows: list[dict[str, str]], trig_rows: list[dict[str, str]]) -> None:
    trig_set = {(r["star"], r["channel"]) for r in trig_rows}
    specs = [
        ("P1_PERIODIC_BEACON_FFT", "P1: Periodic FFT Beacon (2nd-best ON vs OFF)", "p1_on_2nd", "p1_off_max", 8.0, False),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2: Dispersed / Anti-Dispersed Pulse", "p2_on_max", "p2_off_max", 8.5, False),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3: Sub-Band Digital Packet Burst (log)", "p3_on_max", "p3_off_max", 8.5, True),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4: Non-Periodic PPM Code Train", "p4_on_2nd", "p4_off_max", 7.8, False),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.6))
    for ax, (ch, title, c_on, c_off, gate, use_log) in zip(axes.flat, specs):
        for r in cad_rows:
            x = float(r[c_off])
            y = float(r[c_on])
            is_trig = (r["star"], ch) in trig_set
            if is_trig:
                ax.scatter(x, y, s=95, color="#d62728", edgecolor="black", linewidth=0.9, zorder=5, marker="*")
                dx, dy = (7, 7) if r["star"] == "HIP47780" else ((6, -6) if r["star"] == "HIP86214" else (6, 4))
                ax.annotate(r["star"], (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=8.5, fontweight="bold", color="#900c3f")
            else:
                col = "#1f77b4" if int(r["n_exoplanets"]) > 0 else "#9467bd"
                ax.scatter(x, y, s=46, color=col, alpha=0.82, edgecolor="white", linewidth=0.5, zorder=3)
                if y > gate or (ch == "P3_SUBBAND_DIGITAL_PACKET" and x > 10.0) or (ch == "P1_PERIODIC_BEACON_FFT" and x > 10.0):
                    ox, oy = (-10, 7) if r["star"] == "HIP24186" else (5, 4)
                    ax.annotate(r["star"], (x, y), xytext=(ox, oy), textcoords="offset points", fontsize=7.8, color="#333333")
        lim_lo = 1.0 if use_log else 0.0
        lim_hi = max([float(r[c_on]) for r in cad_rows] + [float(r[c_off]) for r in cad_rows]) * (1.35 if use_log else 1.12)
        lim_hi = max(lim_hi, gate * 1.3)
        xx = np.linspace(max(lim_lo, 0.5), lim_hi, 100)
        ax.plot(xx, xx, ls=":", color="#555555", lw=1.1, label="ON = OFF")
        ax.plot(xx, 1.25 * xx, ls="-.", color="#888888", lw=1.0, label="ON = 1.25×OFF")
        ax.axhline(gate, color="#c0392b", ls="--", lw=1.2, label=f"Stage 2 Gate ({gate:.1f}σ)")
        if use_log:
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlim(3.0, lim_hi)
            ax.set_ylim(3.0, lim_hi)
        else:
            ax.set_xlim(0.8, lim_hi)
            ax.set_ylim(0.5, lim_hi)
        ax.set_xlabel("Max OFF-Scan Score (σ)")
        ax.set_ylabel("Max / 2nd-Scan ON Score (σ)")
        ax.set_title(title)
        leg_loc = "upper left" if ch in ("P1_PERIODIC_BEACON_FFT", "P4_NONPERIODIC_CODED_PPM_TRAIN") else "lower right"
        ax.legend(loc=leg_loc, fontsize=8.0, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N27 All 25 Southern Parkes Stars: Stage 2 ON vs OFF Channel Scores (4 Triggers Vetted in Stage 3)", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n27_02_25star_parkes_p1_p4_scores.png")


def fig03_raw_forensics(raw_fx: dict) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.6))

    # Panel A: HIP106440 DM-bowtie W=1 vs W=8
    ax = axes[0, 0]
    bt_s1 = raw_fx["HIP106440"]["S1"]["dm_bowtie"]
    bt_r1 = raw_fx["HIP106440"]["R1"]["dm_bowtie"]
    dms = sorted(float(k) for k in bt_s1.keys())
    w1_s1 = [bt_s1[str(d)]["max_w1"] for d in dms]
    w8_s1 = [bt_s1[str(d)]["max_w8"] for d in dms]
    w1_r1 = [bt_r1[str(d)]["max_w1"] for d in dms]
    ax.plot(dms, w1_s1, "o-", lw=2.2, color="#d62728", label="S1 (ON) W=1 (349.5 µs) — Peaks at DM=0 (567.8σ)")
    ax.plot(dms, w8_s1, "s--", lw=1.7, color="#1f77b4", label="S1 (ON) W=8 Boxcar (Smeared Plateau ~209σ)")
    ax.plot(dms, w1_r1, "^:", lw=1.6, color="#2ca02c", label="R1 (OFF) W=1 — Matching DM=0 RFI (22.0σ)")
    ax.axvline(0.0, color="#333333", ls="--", lw=1.0)
    ax.axvline(-46.45, color="#9467bd", ls=":", lw=1.1, label="Stage 2 P2 Trigger DM = -46.45")
    ax.set_yscale("log")
    ax.set_xlabel("Dispersion Measure DM (pc cm$^{-3}$)")
    ax.set_ylabel("Matched Peak Z-Score (log)")
    ax.set_title("HIP106440 (GJ 832) S1 Raw DM-Bowtie: Single-Sample DM=0 Spark (6.13×)")
    ax.legend(loc="lower center", fontsize=7.9, frameon=True, facecolor="white", framealpha=0.92)

    # Panel B: GJ887 S2 & S3 800 Hz radar burst time distribution across 1s buckets
    ax = axes[0, 1]
    bins = np.arange(12) + 0.5
    gj_s2 = raw_fx["GJ887"]["S2"]["peak_64band_gt8_per_1s"]
    gj_s3 = raw_fx["GJ887"]["S3"]["peak_64band_gt8_per_1s"]
    gj_r2 = raw_fx["GJ887"]["R2"]["peak_64band_gt8_per_1s"]
    ax.bar(bins - 0.2, gj_s2, width=0.38, color="#e6550d", label="GJ887 S2 (2808.4 MHz, Z_max=481.7, FFT=800.0 Hz)")
    ax.bar(bins + 0.2, gj_s3, width=0.38, color="#3182bd", label="GJ887 S3 (2809.1 MHz, 7.4 ms burst @ t=6.59s)")
    ax.plot(bins, gj_r2, "k--", lw=1.2, label="GJ887 R2 (OFF, 0 bursts > 8σ)")
    ax.set_xticks(bins)
    ax.set_xticklabels([f"{i}-{i+1}s" for i in range(12)], rotation=30, ha="right")
    ax.set_ylim(0, 178)
    ax.set_ylabel("Subband Samples > 8σ per 1s Bin")
    ax.set_title("GJ887 S2/S3 Temporal Profile: 800 Hz PRF Aeronautical Radar (2808 MHz)")
    ax.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.94)

    # Panel C: Top Raw Channel Spectra across S-band Radar Allocations [2700-3100 MHz]
    ax = axes[1, 0]
    ax.axvspan(2700.0, 2900.0, color="#fdebd0", alpha=0.55, label="ITU/ACMA Aeronautical ASR & Met Radar [2700–2900 MHz]")
    ax.axvspan(2900.0, 3100.0, color="#d6eaf8", alpha=0.50, label="ITU/ACMA Maritime/Aero Radar [2900–3100 MHz]")
    for tag, st, rl, col, mk in [
        ("GJ887 S2 (ON)", "GJ887", "S2", "#d62728", "o"),
        ("HIP86214 S3 (ON)", "HIP86214", "S3", "#8e44ad", "s"),
        ("HIP47780 S3 (ON)", "HIP47780", "S3", "#27ae60", "^"),
        ("HIP86214 R2 (OFF DM=0)", "HIP86214", "R2", "#7f8c8d", "x"),
        ("HIP47780 R3 (OFF DM=0)", "HIP47780", "R3", "#34495e", "+"),
    ]:
        chs = raw_fx[st][rl]["top_raw_channels"]
        fs = [c["freq_mhz"] for c in chs]
        zs = [c["max_z"] for c in chs]
        ax.scatter(fs, zs, s=52, color=col, marker=mk, label=tag, zorder=4)
    ax.axhline(8.5, color="#c0392b", ls="--", lw=1.0)
    ax.set_yscale("log")
    ax.set_xlim(2750, 3160)
    ax.set_ylim(4.0, 900.0)
    ax.set_xlabel("Sky Frequency (MHz)")
    ax.set_ylabel("Raw 1,024-ch Peak Z-Score (log)")
    ax.set_title("Frequency Footprint Inside Australian ACMA S-Band Radar Allocations")
    ax.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor="white", framealpha=0.92)

    # Panel D: Forensic Summary Evidence Matrix
    ax = axes[1, 1]
    stars = ["GJ887\n(P3 S2/S3)", "HIP86214\n(P3 S3)", "HIP47780\n(P3 S3)", "HIP106440\n(P2 S1)"]
    x = np.arange(len(stars))
    duty_pct = [
        raw_fx["GJ887"]["S2"]["frac_time_gt8_at_peak_ch"] * 100.0,
        raw_fx["HIP86214"]["S3"]["frac_time_gt8_at_peak_ch"] * 100.0,
        max(raw_fx["HIP47780"]["S3"]["frac_time_gt8_at_peak_ch"] * 100.0, 0.001),
        max(raw_fx["HIP106440"]["S1"]["frac_time_gt8_at_peak_ch"] * 100.0, 0.003),
    ]
    dm0_on = [
        raw_fx["GJ887"]["S2"]["band_dm0_w1_max_z"],
        raw_fx["HIP86214"]["S3"]["band_dm0_w1_max_z"],
        raw_fx["HIP47780"]["S3"]["band_dm0_w1_max_z"],
        raw_fx["HIP106440"]["S1"]["band_dm0_w1_max_z"],
    ]
    dm0_off = [
        raw_fx["GJ887"]["R3"]["band_dm0_w1_max_z"],
        raw_fx["HIP86214"]["R2"]["band_dm0_w1_max_z"],
        raw_fx["HIP47780"]["R3"]["band_dm0_w1_max_z"],
        raw_fx["HIP106440"]["R1"]["band_dm0_w1_max_z"],
    ]
    w = 0.28
    b_on = ax.bar(x - w / 2, dm0_on, width=w, color="#d95f02", label="DM=0 Impulse Z (Peak ON Scan)")
    b_off = ax.bar(x + w / 2, dm0_off, width=w, color="#7570b3", label="DM=0 Impulse Z (Neighbor OFF Scan)")
    for bars in (b_on, b_off):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h * 1.12, f"{h:.1f}σ", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    for idx, dty in enumerate(duty_pct):
        ax.text(idx, 1.35, f"duty={dty:.2f}%\n→ VETTED", ha="center", va="bottom", fontsize=7.6, color="#1b4332", fontweight="bold")
    ax.set_yscale("log")
    ax.set_ylim(1.0, 2200.0)
    ax.set_xticks(x)
    ax.set_xticklabels(stars)
    ax.set_ylabel("DM=0 Impulsive Component Z (log)")
    ax.set_title("Zero-Forced-Negatives Verdict: 4 Triggers → 0 Unresolved ETI")
    ax.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N27 Stage 3 Raw HDF5 Forensic Verification of All 4 Triggers", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n27_03_stage3_raw_forensics.png")


def fig04_sky_map(n23_rows: list[dict[str, str]], n27_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    fig = plt.figure(figsize=(13.6, 6.8))
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, alpha=0.35)

    gbt = [r for r in n23_rows if r["telescope"] == "GBT"]
    pk_n23 = [r for r in n23_rows if r["telescope"] == "Parkes"]
    pk_n27_exo = [r for r in n27_rows if int(r["n_exoplanets"]) > 0]
    pk_n27_ruwe = [r for r in n27_rows if int(r["n_exoplanets"]) == 0]

    for sub, lbl, col, mk, sz in [
        (gbt, "N23 GBT Northern L/C-Band (47 stars)", "#1f77b4", "o", 48),
        (pk_n23, "N23 Parkes Southern Core (3 stars)", "#ff7f0e", "s", 64),
        (pk_n27_exo, "N27 Parkes S-Band Exoplanet Hosts (24 stars, 52 planets)", "#d62728", "^", 76),
        (pk_n27_ruwe, "N27 Parkes High-RUWE Target HIP99240 (1 star, RUWE=2.86)", "#2ca02c", "D", 82),
    ]:
        ras = np.array([float(r["ra_deg"]) for r in sub])
        decs = np.array([float(r["dec_deg"]) for r in sub])
        x, y = to_aitoff(ras, decs)
        ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=4)

    # Annotate notable closest / triggered N27 stars without overlap
    label_offsets = {
        "GJ887": (6, 4),
        "GJ1061": (-4, -12),
        "HIP24186": (-36, 4),
        "HIP106440": (6, 4),
        "HIP86214": (6, 4),
        "HIP47780": (6, 4),
        "HIP99240": (7, 4),
        "HIP15510": (6, 6),
        "HIP102409": (-12, -13),
    }
    for r in n27_rows:
        if r["star"] in label_offsets:
            x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
            dx, dy = label_offsets[r["star"]]
            ax.annotate(r["common_name"] if len(r["common_name"]) <= 9 else r["star"], (x[0], y[0]), xytext=(dx, dy), textcoords="offset points", fontsize=7.6, fontweight="bold", color="#2c3e50")

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("All-Sky 75-Star Sub-Millisecond Radio-SETI Census (N23: 50 + N27: 25 = 450 Scans)", pad=18, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig_n27_04_allsky_75star_subms_sky_map.png")


def fig05_bayesian_f95(n23_s3: dict, n27_s3: dict) -> None:
    cohorts = [
        ("N23 South Parkes\n(n=3)", n23_s3["cohorts"]["SOUTHERN_PARKES"]),
        ("N27 Parkes RUWE>=1.4\n(n=3)", n27_s3["cohorts"]["N27_HIGH_RUWE_GE_1P4"]),
        ("N27 Parkes M-Dwarfs\n(n=11)", n27_s3["cohorts"]["N27_SPECTRAL_M"]),
        ("N27 Parkes G/K-Stars\n(n=13)", n27_s3["cohorts"]["N27_SPECTRAL_GK"]),
        ("N27 Parkes d<=10 pc\n(n=15)", n27_s3["cohorts"]["N27_DIST_LE_10PC"]),
        ("N27 Parkes Exo Hosts\n(n=24, 52 planets)", n27_s3["cohorts"]["N27_EXOPLANET_HOSTS_24"]),
        ("N27 Parkes All\n(n=25 eff=24.33)", n27_s3["cohorts"]["N27_ALL_25_EFF"]),
        ("All South Parkes\n(n=28 eff=27.25)", n27_s3["cohorts"]["COMBINED_SOUTH_PARKES_28STAR_EFF"]),
        ("N23 All (n=50\neff=48.66)", n23_s3["cohorts"]["N23_ALL_50"]),
        ("All-Sky Sub-ms Exo\n(n=73 eff=71.04)", n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_EXO_EFF"]),
        ("All-Sky Sub-ms Total\n(n=75 eff=72.98)", n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]),
    ]
    names = [c[0] for c in cohorts]
    jeff = [c[1]["jeffreys_f95_pct"] for c in cohorts]
    unif = [c[1]["uniform_f95_pct"] for c in cohorts]
    y = np.arange(len(names))
    h = 0.37

    fig, ax = plt.subplots(figsize=(13.2, 7.6))
    b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%) [k=0]")
    b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%) [k=0]")
    for bar in b1:
        w = bar.get_width()
        ax.text(w + 0.5, bar.get_y() + bar.get_height() / 2, f"{w:.2f}%", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#0d3b66")
    for bar in b2:
        w = bar.get_width()
        ax.text(w + 0.5, bar.get_y() + bar.get_height() / 2, f"{w:.2f}%", va="center", ha="left", fontsize=8.0, color="#9c640c")

    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlim(0, 62.0)
    ax.set_xlabel("Bayesian 95% Upper Limit on Sub-ms Information-Transmitting Prevalence f_95 (%)")
    ax.set_title("Sub-ms Bayesian Prevalence Bounds: Southern Parkes Expansion (3 → 28 Stars) & All-Sky Census (75 Stars)")
    ax.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig_n27_05_bayesian_f95_allsky_75star.png")


def fig06_cutouts() -> None:
    npz = np.load(RES / "n27_cutouts.npz")
    panels = [
        ("SYN_P2_DISP", "Injected P2 Dispersed / Anti-Dispersed Benchmark", "inferno"),
        ("SYN_P4_PPM", "Injected P4 Non-Periodic Coded PPM Benchmark", "magma"),
        ("GJ887_a1_256x64", "GJ887 S1 (ON) Coarsened 256×64 Dynamic Spectrum", "viridis"),
        ("HIP106440_a1_256x64", "HIP106440 S1 (ON) — Raw DM=0 Impulse at t=5.93s", "inferno"),
        ("GJ1061_a1_256x64", "GJ1061 S1 (ON) Quiet M5.5V Exoplanet Host", "viridis"),
        ("GJ1061_b1_256x64", "GJ1061 R3 (OFF) Calibration Noise Template", "viridis"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(14.2, 8.2))
    for ax, (key, title, cmap) in zip(axes.flat, panels):
        arr = npz[key].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2, 99.7])
        if vmax <= vmin:
            vmax = vmin + 1e-3
        im = ax.imshow(arr.T, aspect="auto", origin="lower", cmap=cmap, vmin=vmin, vmax=vmax, extent=[0.0, 11.45, 0, 64])
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Sub-Band Index (0–63)")
        ax.set_title(title, fontsize=10.0)
        cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)
        cb.ax.tick_params(labelsize=7.5)

    fig.suptitle("Spor N27 Planted Information-Pulse Templates vs Authentic Parkes 256×64 Cutouts", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n27_06_p1_p4_planted_vs_empirical.png")


def main() -> int:
    subms = json.loads((RES / "N27_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    raw_fx = json.loads((RES / "N27_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))
    n23_s3 = json.loads(N23_STAGE3_PATH.read_text(encoding="utf-8"))
    n27_s3 = json.loads((RES / "N27_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES / "N27_CADENCE_SUMMARY.csv")
    trig_rows = load_csv(RES / "N27_TRIGGER_LOG.csv")
    n23_rows = load_csv(N23_CAT_PATH)
    n27_rows = load_csv(RES / "N27_25STAR_PARKES_SUBMS_CATALOG.csv")

    fig01_benchmark(subms)
    fig02_25star_scores(cad_rows, trig_rows)
    fig03_raw_forensics(raw_fx)
    fig04_sky_map(n23_rows, n27_rows)
    fig05_bayesian_f95(n23_s3, n27_s3)
    fig06_cutouts()
    print("[FIG] All 6 300-DPI Spor N27 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
