#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI PNG figures for Spor N26:
Southern Hemisphere Parkes 64m S-Band (2xHI 2840.81 MHz + ITU CH 3263.79 MHz)
& All-Sky 155-Star L+S-Band Radio-SETI Census (N22 + N25 + N26).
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
WS26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio"
WS25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio"
WS22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio"
RES = WS26 / "results"
FIG = WS26 / "figures"

plt.rcParams.update({
    "font.size": 10.5,
    "axes.titlesize": 11.4,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.0,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def fig01_benchmark(s2: dict) -> Path:
    inj = s2["injections"]
    pm = inj["per_morphology"]
    suites = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Gajjar Plasma\nBroadened (10-350 Hz)"),
        ("FINE_CURVED_ORBITAL", "G2: Parabolic\nOrbital De-Chirp"),
        ("FINE_HARMONIC_COMB", "G3: Fine Spectral\nHarmonic Comb v2"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK / Digital\nPacket Burst"),
    ]
    labels = [s[1] for s in suites] + ["Mean Signal\nRecall (4 Ch)"]
    n26_vals = [100.0 * pm[s[0]]["n26_rate"] for s in suites] + [100.0 * inj["n26_mean_completeness"]]
    cl_vals = [100.0 * pm[s[0]]["classical_1bin_rate"] for s in suites] + [100.0 * inj["classical_1bin_completeness"]]

    fig, ax = plt.subplots(figsize=(10.6, 5.6), constrained_layout=True)
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax.bar(x - w / 2, n26_vals, width=w, color="#0d6efd", edgecolor="#083d8c", label="Spor N26 Parkes S-Band 4-Ch Detector (2.794 Hz)")
    b2 = ax.bar(x + w / 2, cl_vals, width=w, color="#dc3545", edgecolor="#8b1d28", alpha=0.86, label="Classical 1-Bin Integrated (turboSETI-equiv)")

    for rect, v in zip(b1, n26_vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", color="#083d8c", fontsize=9.5)
    for rect, v in zip(b2, cl_vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", color="#8b1d28", fontsize=9.5)

    ax.axhline(88.0, color="#198754", ls="--", lw=1.3, label="N26 Pre-Sealed Completeness Target (>=88%)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 134)
    ax.set_ylabel("Detection Completeness (% over 400 Parkes trials/class)")
    ax.set_title("Spor N26 Parkes 64m S-Band (2xHI + CH 3264 MHz) 2,000-Trial Benchmark", pad=10)
    ax.legend(loc="upper right", fontsize=8.8, frameon=True)

    null_r = 100.0 * pm["NULL_NOISE_FPR"]["n26_rate"]
    null_c = 100.0 * pm["NULL_NOISE_FPR"]["classical_1bin_rate"]
    ax.text(0.015, 0.96, f"NULL_NOISE_FPR (n=400 Parkes tiles):\nN26 = {null_r:.2f}%  |  Classical = {null_c:.2f}%",
            transform=ax.transAxes, va="top", fontsize=9.2, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.38", facecolor="#eef6ff", edgecolor="#0d6efd"))

    out = FIG / "fig_n26_01_parkes_benchmark_vs_classical.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out


def fig02_sky_and_eirp(cat26: list[dict], cat25: list[dict], cat22: list[dict]) -> Path:
    fig = plt.figure(figsize=(13.4, 5.6), constrained_layout=True)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.18, 1.0])

    ax1 = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax1.grid(True, alpha=0.28)

    def to_aitoff(rows):
        ras = np.array([float(r["ra_deg"]) for r in rows])
        ras = np.where(ras > 180.0, ras - 360.0, ras)
        decs = np.array([float(r["dec_deg"]) for r in rows])
        return np.radians(ras), np.radians(decs)

    ra22, dec22 = to_aitoff(cat22)
    ra25, dec25 = to_aitoff(cat25)
    exo26 = [r for r in cat26 if int(r["n_exoplanets"]) > 0]
    ruwe26 = [r for r in cat26 if int(r["n_exoplanets"]) == 0]
    re_, de_ = to_aitoff(exo26)
    rr_, dr_ = to_aitoff(ruwe26)

    ax1.scatter(ra22, dec22, s=30, c="#94a3b8", alpha=0.68, edgecolors="#334155", lw=0.4, label=f"N22 GBT L-Band ({len(cat22)})")
    ax1.scatter(ra25, dec25, s=46, c="#0284c7", alpha=0.82, edgecolors="#0c4a6e", lw=0.5, label=f"N25 GBT S-Band ({len(cat25)})")
    ax1.scatter(re_, de_, s=140, marker="*", c="#ea580c", edgecolors="#7c2d12", lw=0.7, zorder=5, label=f"N26 Parkes Exo Hosts ({len(exo26)})")
    ax1.scatter(rr_, dr_, s=78, c="#16a34a", edgecolors="#14532d", lw=0.7, zorder=4, label=f"N26 Parkes High-RUWE ({len(ruwe26)})")

    ax1.set_title("All-Sky 155-Star L+S Radio Census (North GBT + South Parkes)", fontsize=11.0, pad=14)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=2, fontsize=8.2, frameon=True)

    ax2 = fig.add_subplot(gs[0, 1])
    ax2.scatter([float(r["dist_pc"]) for r in exo26], [float(r["eirp_w1_gw"]) for r in exo26],
                s=130, marker="*", c="#ea580c", edgecolors="#7c2d12", zorder=5, label="N26 Parkes Exoplanet Hosts (W=1, 10sig)")
    ax2.scatter([float(r["dist_pc"]) for r in ruwe26], [float(r["eirp_w1_gw"]) for r in ruwe26],
                s=64, c="#16a34a", edgecolors="#14532d", zorder=4, label="N26 Parkes High-RUWE >= 1.4")
    ax2.scatter([float(r["dist_pc"]) for r in cat26], [float(r["eirp_g4_packet_w1_gw"]) for r in cat26],
                s=34, marker="^", c="#2563eb", alpha=0.78, label="N26 G4 4-Slot OOK/Packet Threshold")

    # Annotate 5 closest flagships without overlapping
    ann_picks = [
        ("GJ887", "GJ 887", (8, -6)),
        ("GJ1061", "GJ 1061", (8, -11)),
        ("HIP24186", "Kapteyn", (8, -1)),
        ("HIP15510", "HD 20794", (8, -12)),
        ("HIP99240", "HIP99240 (dPav)", (-2, 10)),
    ]
    by_star = {r["star"]: r for r in cat26}
    for st, lbl, off in ann_picks:
        if st in by_star:
            r = by_star[st]
            ax2.annotate(lbl, (float(r["dist_pc"]), float(r["eirp_w1_gw"])), xytext=off, textcoords="offset points", fontsize=8.0, fontweight="bold")

    ax2.set_yscale("log")
    ax2.set_xlabel("Distance from Earth (pc)")
    ax2.set_ylabel("Minimum Detectable EIRP (GW)")
    ax2.set_title("Parkes 64m S-Band Sensitivity vs Distance (SEFD=40 Jy)", fontsize=10.8)
    ax2.legend(loc="lower right", fontsize=8.0, frameon=True)

    out = FIG / "fig_n26_02_allsky_155_and_parkes_eirp.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out


def fig03_hi2_vs_ch(diags: list[dict]) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), constrained_layout=True)

    hi2 = [d for d in diags if d["slab"] == "HI2_2841"]
    ch = [d for d in diags if d["slab"] == "CH_3264"]

    rfi_h = [float(d["rfi_5sig_pct"]) for d in hi2]
    rfi_c = [float(d["rfi_5sig_pct"]) for d in ch]
    bins = np.linspace(0, max(0.25, np.percentile(rfi_h + rfi_c, 99.5)), 40)
    ax1.hist(rfi_h, bins=bins, alpha=0.65, color="#2563eb", label=f"2xHI 2841 MHz (n={len(hi2)}, med={np.median(rfi_h):.4f}%)")
    ax1.hist(rfi_c, bins=bins, alpha=0.65, color="#ea580c", label=f"ITU CH 3264 MHz (n={len(ch)}, med={np.median(rfi_c):.4f}%)")
    ax1.set_yscale("log")
    ax1.set_xlabel("Masked RFI Fraction >5sig per 16k-ch Block (%)")
    ax1.set_ylabel("Block Count (Log Scale)")
    ax1.set_title("Parkes Spectral Quietness: 2xHI 2841 vs ITU CH 3264 MHz", fontsize=10.8)
    ax1.legend(loc="upper right", fontsize=8.4, frameon=True)

    ch_defs = [("G1", "g1_on2", "g1_off", 14.0), ("G2", "g2_on2", "g2_off", 14.0), ("G3", "comb_on2", "comb_off_max", 14.0), ("G4", "g4_on2", "g4_off", 6.8)]
    pos = np.arange(len(ch_defs))
    on_vals = [[float(d[c_on]) for d in diags] for _, c_on, _, _ in ch_defs]
    off_vals = [[float(d[c_off]) for d in diags] for _, _, c_off, _ in ch_defs]

    vp1 = ax2.violinplot(on_vals, positions=pos - 0.16, widths=0.28, showmedians=True)
    vp2 = ax2.violinplot(off_vals, positions=pos + 0.16, widths=0.28, showmedians=True)
    for b in vp1["bodies"]:
        b.set_facecolor("#2563eb"); b.set_alpha(0.70)
    for b in vp2["bodies"]:
        b.set_facecolor("#64748b"); b.set_alpha(0.65)
    for xi, (_, _, _, th) in zip(pos, ch_defs):
        ax2.plot([xi - 0.32, xi + 0.32], [th, th], color="#dc2626", ls="--", lw=1.6)
    ax2.set_xticks(pos)
    ax2.set_xticklabels(["G1 Gajjar", "G2 De-Chirp", "G3 Comb v2", "G4 OOK/Pkt"])
    ax2.set_ylabel("Normalized Detection Statistic (Z / Comb)")
    ax2.set_title(f"4-Channel ON vs OFF Distributions (n={len(diags)} Parkes Blocks)", fontsize=10.8)
    ax2.plot([], [], color="#2563eb", lw=6, alpha=0.7, label="ON-Source (2nd-of-3)")
    ax2.plot([], [], color="#64748b", lw=6, alpha=0.65, label="OFF-Source Max")
    ax2.plot([], [], color="#dc2626", ls="--", lw=1.6, label="Stage 2 Gate")
    ax2.legend(loc="upper right", fontsize=8.4, frameon=True)

    out = FIG / "fig_n26_03_hi2_vs_ch_rfi_and_scores.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out


def fig04_waterfalls(cuts: np.lib.npyio.NpzFile) -> Path:
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 8.0), constrained_layout=True)
    axes_flat = axes.ravel()

    trig_k = sorted(k for k in cuts.files if k.startswith("TRIG_"))
    tail_k = sorted(k for k in cuts.files if k.startswith("TAIL_"))
    flag_k = sorted(k for k in cuts.files if k.startswith("FLAG_"))
    inj_k = sorted(k for k in cuts.files if k.startswith("INJ_"))

    picks = []
    if flag_k:
        picks.append((flag_k[0], f"Clean Parkes Exo Baseline ({flag_k[0].replace('FLAG_', '').replace('_REF', '')})"))
    if trig_k:
        picks.append((trig_k[0], f"Stage 2 Trigger Forensics ({trig_k[0].replace('TRIG_', '')})"))
    for tk in tail_k[: max(0, 3 - len(picks))]:
        picks.append((tk, f"Top Sub-Gate Tail ({tk.replace('TAIL_', '')})"))
    if inj_k:
        picks.append((inj_k[0], f"Planted Signal Reference ({inj_k[0].replace('INJ_', '')})"))

    for ax, (key, title) in zip(axes_flat, picks[:4]):
        arr = cuts[key]
        n_t = arr.shape[1]
        stitched = np.concatenate([arr[si, :, :256] for si in range(6)], axis=0)
        vmax = max(4.5, float(np.percentile(stitched, 99.5)))
        im = ax.imshow(stitched, aspect="auto", cmap="viridis", vmin=-2.5, vmax=vmax, interpolation="nearest")
        for s_idx, role in enumerate(["S1 (ON)", "R1 (OFF)", "S2 (ON)", "R2 (OFF)", "S3 (ON)", "R3 (OFF)"]):
            if s_idx > 0:
                ax.axhline(s_idx * n_t - 0.5, color="white", lw=1.0, ls="--")
            ax.text(4, s_idx * n_t + 3, role, color="white", fontsize=7.8, fontweight="bold", va="top")
        ax.set_xlabel("Fine Channel Offset (2.794 Hz bins)")
        ax.set_ylabel(f"ABABAB Frame Index (6 x {n_t} frames)")
        ax.set_title(title, fontsize=10.2)
        fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)

    out = FIG / "fig_n26_04_flagship_parkes_waterfalls.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out


def fig05_bayesian_and_5window_frontier(s3: dict, s2: dict, s22: dict, s25: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.5), constrained_layout=True)

    coh = s3["cohorts"]
    keys = [
        ("COMBINED_ALLSKY_LS_13440_BLOCKS_EFF", "All-Sky L+S 13,440 Blocks"),
        ("COMBINED_ALLSKY_LS_155STAR_EFF", "All-Sky L+S 155 Stars (Eff)"),
        ("COMBINED_ALLSKY_LS_155STAR_RAW", "All-Sky L+S 155 Stars (Raw)"),
        ("COMBINED_SBAND_NS_55STAR_EFF", "N+S S-Band 55 Stars (Eff)"),
        ("N26_ALL_3200_BLOCKS_EFF", "N26 Parkes 3,200 Blocks"),
        ("N26_HI2_2841_BLOCKS_EFF", "N26 2xHI 2841 MHz Blocks"),
        ("N26_CH_3264_BLOCKS_EFF", "N26 ITU CH 3264 MHz Blocks"),
        ("N26_ALL_25_EFF", "N26 Parkes 25 Stars (Eff)"),
        ("N26_EXO_HOSTS_EFF", "N26 18 Exo Hosts (39 pl.)"),
        ("N26_HIGH_RUWE_PRE_DR4_EFF", "N26 High-RUWE >= 1.4"),
    ][::-1]
    labels = [k[1] for k in keys]
    jf = [coh[k[0]]["jeffreys_f95_pct"] for k in keys]
    uf = [coh[k[0]]["uniform_f95_pct"] for k in keys]

    y = np.arange(len(labels))
    h = 0.36
    ax1.barh(y - h / 2, jf, height=h, color="#0d6efd", label="Jeffreys 95% UL")
    ax1.barh(y + h / 2, uf, height=h, color="#7c3aed", alpha=0.84, label="Uniform 95% UL")
    for yi, jv, uv in zip(y, jf, uf):
        ax1.text(uv + 0.5, yi, f"J={jv:.2f}% / U={uv:.2f}%", va="center", fontsize=8.1)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=8.8)
    ax1.set_xlim(0, max(uf) * 1.44)
    ax1.set_xlabel("Bayesian 95% Prevalence Upper Limit f95 (%)")
    ax1.set_title("Spor N26 & All-Sky 155-Star L+S Prevalence Upper Limits", fontsize=10.8)
    ax1.legend(loc="upper right", fontsize=8.4, frameon=True)

    bw_n22 = float(s22["unified_clean_bw_mhz"])
    bw_n25_each = float(s25["total_clean_bw_mhz"]) / 2.0
    bw_n26_each = float(s2["total_clean_bw_mhz"]) / 2.0
    tot_allsky = float(s2["combined_allsky_clean_bw_mhz"])
    bands = [
        ("N22 GBT L-Band\nWater-Hole\n(1425 MHz)", 1.425, bw_n22, 100, "#2563eb", (0, -48)),
        ("N25 GBT S-Band\nITU DSN\n(2295 MHz)", 2.295, bw_n25_each, 30, "#059669", (-18, 22)),
        ("N25 GBT S-Band\nITU RAS Quiet\n(2695 MHz)", 2.695, bw_n25_each, 30, "#0891b2", (0, 62)),
        ("N26 Parkes S-Band\n2xHI Harmonic\n(2841 MHz)", 2.841, bw_n26_each, 25, "#ea580c", (0, -52)),
        ("N26 Parkes S-Band\nITU CH Line\n(3264 MHz)", 3.264, bw_n26_each, 25, "#7c3aed", (0, 24)),
    ]
    ax2.scatter([b[1] for b in bands], [b[2] for b in bands], s=[b[3] * 4.5 for b in bands],
                c=[b[4] for b in bands], alpha=0.88, edgecolors="#0f172a", lw=1.2, zorder=5)
    for lbl, fx, fy, nst, _, off in bands:
        ax2.annotate(f"{lbl}\n({nst} stars, {fy:.1f} MHz)", (fx, fy), xytext=off,
                     textcoords="offset points", ha="center", fontsize=8.0, fontweight="bold",
                     bbox=dict(boxstyle="round,pad=0.28", facecolor="#f8fafc", edgecolor="#64748b"),
                     arrowprops=dict(arrowstyle="-", color="#94a3b8", lw=0.8))
    ax2.set_xlim(1.05, 3.65)
    ax2.set_ylim(0, 355)
    ax2.set_xlabel("Center Frequency (GHz)")
    ax2.set_ylabel("Total Clean Analyzed Fine-Freq Bandwidth (MHz)")
    ax2.set_title(f"5-Window L+S Schelling Coverage ({tot_allsky:.1f} MHz Total)", fontsize=10.8)

    out = FIG / "fig_n26_05_bayesian_f95_and_5window_frontier.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out


def fig06_planted_vs_empirical(diags: list[dict], bench_rows: list[dict]) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), constrained_layout=True)

    emp_g2 = [float(d["g2_on2"]) for d in diags]
    emp_g4 = [float(d["g4_on2"]) for d in diags]
    sig_g2 = [float(b["g2_snr"]) for b in bench_rows if b["morphology"] == "FINE_CURVED_ORBITAL"]
    sig_g4 = [float(b["g4_snr"]) for b in bench_rows if b["morphology"] == "TEMPORAL_OOK_PACKET_BURST"]
    g2_of_g4 = [float(b["g2_snr"]) for b in bench_rows if b["morphology"] == "TEMPORAL_OOK_PACKET_BURST"]
    g4_of_g2 = [float(b["g4_snr"]) for b in bench_rows if b["morphology"] == "FINE_CURVED_ORBITAL"]

    ax1.scatter(emp_g2, emp_g4, s=10, c="#64748b", alpha=0.45, label=f"Empirical Parkes Blocks (n={len(diags)})")
    ax1.scatter(sig_g2, g4_of_g2, s=22, c="#0284c7", alpha=0.65, label="Planted G2 Curved Orbital (n=400)")
    ax1.scatter(g2_of_g4, sig_g4, s=22, c="#16a34a", alpha=0.65, label="Planted G4 OOK / Packet Burst (n=400)")
    ax1.axvline(14.0, color="#dc2626", ls="--", lw=1.2)
    ax1.axhline(6.8, color="#dc2626", ls="--", lw=1.2)
    ax1.set_xlabel("Channel G2 De-Chirp Score")
    ax1.set_ylabel("Channel G4 OOK/Packet Score")
    ax1.set_title("Planted Information Signals vs 3,200 Parkes Blocks", fontsize=10.8)
    ax1.legend(loc="upper right", fontsize=8.3, frameon=True)

    emp_g1 = [float(d["g1_on2"]) for d in diags]
    emp_g3 = [float(d["comb_on2"]) for d in diags]
    p_g1 = [float(b["g1_snr"]) for b in bench_rows if b["morphology"] == "GAJJAR_PLASMA_10_350HZ"]
    p_g3_g1 = [float(b["g3_comb"]) for b in bench_rows if b["morphology"] == "GAJJAR_PLASMA_10_350HZ"]
    c_g1 = [float(b["g1_snr"]) for b in bench_rows if b["morphology"] == "FINE_HARMONIC_COMB"]
    c_g3 = [float(b["g3_comb"]) for b in bench_rows if b["morphology"] == "FINE_HARMONIC_COMB"]

    ax2.scatter(emp_g1, emp_g3, s=10, c="#64748b", alpha=0.45, label=f"Empirical Parkes Blocks (n={len(diags)})")
    ax2.scatter(p_g1, p_g3_g1, s=22, c="#ea580c", alpha=0.65, label="Planted G1 Plasma-Broadened (n=400)")
    ax2.scatter(c_g1, c_g3, s=22, c="#7c3aed", alpha=0.65, label="Planted G3 Harmonic Comb (n=400)")
    ax2.axvline(14.0, color="#dc2626", ls="--", lw=1.2)
    ax2.axhline(14.0, color="#dc2626", ls="--", lw=1.2)
    ax2.set_xlabel("Channel G1 Gajjar Broadened Score")
    ax2.set_ylabel("Channel G3 Harmonic Comb v2 Score")
    ax2.set_title("Channel G1 & G3 Benchmark vs Parkes Observations", fontsize=10.8)
    ax2.legend(loc="upper right", fontsize=8.3, frameon=True)

    out = FIG / "fig_n26_06_planted_vs_empirical_vetting.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    return out


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    s2 = json.loads((RES / "N26_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N26_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    s22 = json.loads((WS22 / "results/N22_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s25 = json.loads((WS25 / "results/N25_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    cat26 = load_csv(RES / "N26_25STAR_PARKES_CATALOG.csv")
    cat25 = load_csv(WS25 / "results/N25_30STAR_SBAND_CATALOG.csv")
    cat22 = load_csv(WS22 / "results/N22_UNIFIED_100STAR_CATALOG.csv")
    diags = load_csv(RES / "N26_BLOCK_DIAGNOSTICS.csv")
    bench = load_csv(RES / "N26_INJECTION_BENCHMARK.csv")
    cuts = np.load(RES / "n26_cutouts.npz")

    outs = [
        fig01_benchmark(s2),
        fig02_sky_and_eirp(cat26, cat25, cat22),
        fig03_hi2_vs_ch(diags),
        fig04_waterfalls(cuts),
        fig05_bayesian_and_5window_frontier(s3, s2, s22, s25),
        fig06_planted_vs_empirical(diags, bench),
    ]
    for p in outs:
        print(f"Rendered {p.name} ({p.stat().st_size // 1024} KB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
