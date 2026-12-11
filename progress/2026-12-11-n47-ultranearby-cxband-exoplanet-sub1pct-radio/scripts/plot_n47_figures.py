#!/usr/bin/env python3
"""Spor N47 publication figure generator (6 x 300-DPI PNGs)."""

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


WS47 = Path("/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio")
RES = WS47 / "results"
FIG = WS47 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "legend.fontsize": 8.8,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.edgecolor": "#4a5568",
    "grid.color": "#cbd5e0",
    "grid.alpha": 0.55,
})

BAND_COLORS = {
    "GBT_C": "#2563eb",     # crisp royal blue
    "GBT_X": "#059669",     # emerald
    "PARKES_S": "#d97706",  # amber/orange
    "GBT_S": "#7c3aed",     # violet
}
BAND_LABELS = {
    "GBT_C": "GBT C-band (39)",
    "GBT_X": "GBT X-band (48)",
    "PARKES_S": "Parkes S-band (11)",
    "GBT_S": "GBT S-band (2)",
}


def load_csv(path):
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def make_fig1(stars, s3):
    fig = plt.figure(figsize=(14.5, 6.2))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0], wspace=0.22)

    # Panel A: Mollweide sky projection (RA wrapped [-pi, pi], Dec [-pi/2, pi/2])
    ax = fig.add_subplot(gs[0, 0], projection="mollweide")
    ax.set_facecolor("#f8fafc")
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.65)

    for band in ["GBT_X", "GBT_C", "PARKES_S", "GBT_S"]:
        sub = [r for r in stars if r["band_family"] == band]
        ra_rad = np.deg2rad([((float(r["ra_deg"]) + 180.0) % 360.0) - 180.0 for r in sub])
        dec_rad = np.deg2rad([float(r["dec_deg"]) for r in sub])
        is_exo = [r["is_exoplanet_host"] == "True" for r in sub]

        ra_exo = [ra_rad[i] for i in range(len(sub)) if is_exo[i]]
        dec_exo = [dec_rad[i] for i in range(len(sub)) if is_exo[i]]
        ra_non = [ra_rad[i] for i in range(len(sub)) if not is_exo[i]]
        dec_non = [dec_rad[i] for i in range(len(sub)) if not is_exo[i]]

        if ra_non:
            ax.scatter(ra_non, dec_non, s=46, c=BAND_COLORS[band], marker="o",
                       edgecolors="white", linewidths=0.7, alpha=0.88,
                       label=f"{BAND_LABELS[band]}", zorder=3)
        if ra_exo:
            ax.scatter(ra_exo, dec_exo, s=74, c=BAND_COLORS[band], marker="*",
                       edgecolors="#111827", linewidths=0.5, alpha=0.95,
                       label=(f"{BAND_LABELS[band]}" if not ra_non else None), zorder=4)

    # Highlight Cohort A + closest exoplanet hosts with clean, non-overlapping offsets
    highlights = {
        "PROXCEN_S": ("Proxima Cen (1.30 pc)", (-132, -14)),
        "ALPHACEN_S": ("Alpha Cen (1.34 pc)", (16, -20)),
        "GJ15A": ("GJ 15 A (3.56 pc)", (14, 10)),
        "HIP8102": ("tau Cet (3.65 pc)", (14, -14)),
        "LHS138_S": ("YZ Cet (3.71 pc)", (-92, 12)),
        "LHS292": ("LHS 292 (4.56 pc)", (-46, 22)),
        "LHS288_S": ("LHS 288 (4.83 pc)", (-92, -18)),
    }
    star_map = {r["star"]: r for r in stars}
    for key, (lbl, offset) in highlights.items():
        r = star_map[key]
        x = np.deg2rad(((float(r["ra_deg"]) + 180.0) % 360.0) - 180.0)
        y = np.deg2rad(float(r["dec_deg"]))
        ax.scatter([x], [y], s=140, facecolors="none", edgecolors="#dc2626", linewidths=1.7, zorder=5)
        ax.annotate(lbl, xy=(x, y), xytext=offset, textcoords="offset points",
                    fontsize=7.8, fontweight="bold", color="#991b1b",
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#fca5a5", alpha=0.9),
                    arrowprops=dict(arrowstyle="-", color="#dc2626", lw=0.8), zorder=6)

    # Telescope horizon reference line at Dec = -30 deg
    lon_grid = np.linspace(-np.pi, np.pi, 200)
    ax.plot(lon_grid, np.full_like(lon_grid, np.deg2rad(-30.0)),
            color="#475569", linestyle=":", linewidth=1.2, label="GBT South limit (-30° Dec)")

    ax.set_title("N47 All-Sky 100-Star Distribution (Stars = Exoplanet Hosts)", pad=14)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, -0.20), ncol=2, frameon=True)

    # Panel B: 700-star Fine-Channel Program Composition
    ax2 = fig.add_subplot(gs[0, 1])
    cohorts = s3["cohorts"]
    cats = [
        "All-Sky L+S+C+X\n(Total)",
        "North GBT\n(L+S+C+X)",
        "South Parkes\n(S-band)",
        "All-Sky\nS-band",
        "All-Sky\nL-band",
        "Exoplanet\nHosts",
        "GBT+All\nX-band",
        "GBT+All\nC-band",
    ]
    prior_600 = [600, 500, 100, 348, 225, 164, 25, 22]
    n47_add = [100, 89, 11, 13, 0, 44, 48, 39]
    totals = [p + a for p, a in zip(prior_600, n47_add)]

    y_pos = np.arange(len(cats))
    ax2.barh(y_pos, prior_600, height=0.62, color="#94a3b8", label="N11A–N46 Prior (600 stars)")
    ax2.barh(y_pos, n47_add, left=prior_600, height=0.62, color="#0284c7", label="Spor N47 Added (+100 stars)")

    for i, (p, a, tot) in enumerate(zip(prior_600, n47_add, totals)):
        txt = f"{tot} (+{a})" if a > 0 else f"{tot} (+0)"
        ax2.text(tot + 12, i, txt, va="center", ha="left", fontsize=9, fontweight="bold", color="#0f172a")

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cats)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 845)
    ax2.set_xlabel("Cumulative Fine-Channel Cadences (2.794 Hz)")
    ax2.set_title("Cumulative 700-Star Archive Growth")
    ax2.grid(axis="x", linestyle="--", alpha=0.5)
    ax2.legend(loc="lower right", frameon=True)

    fig.suptitle("Spor N47: 100-Star Ultra-Nearby, Exoplanet & C/X-Band Radio Expansion (600 -> 700 Stars)",
                 fontsize=13.5, fontweight="bold", y=0.98)
    fig.subplots_adjust(top=0.87, bottom=0.17, left=0.04, right=0.97)
    out = FIG / "fig_n47_01_allsky_700star_ultranearby_cx_exo_map.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig2(bench, analyzer_summary):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 5.8))

    pm = analyzer_summary["calibration"]["per_morphology"]
    morphs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Gajjar\nPlasma\n(10–350 Hz)"),
        ("FINE_CURVED_ORBITAL", "G2: Curved\nOrbital\n(Dechirp)"),
        ("FINE_HARMONIC_COMB", "G3: Harmonic\nComb\n(ACF)"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK\nPacket\n(Modulation)"),
        ("NULL_NOISE_FPR", "Null Real-Noise\nControl\n(FPR Test)"),
    ]
    x = np.arange(len(morphs))
    n47_vals = [pm[m[0]]["n47_recall_pct"] for m in morphs]
    cls_vals = [pm[m[0]]["classical_1bin_pct"] for m in morphs]

    ax1.bar(x - 0.19, n47_vals, width=0.36, color=["#059669"]*4 + ["#dc2626"],
            edgecolor="#0f172a", linewidth=0.7, label="N47 4-Channel Blind-Spot v3")
    ax1.bar(x + 0.19, cls_vals, width=0.36, color="#cbd5e1",
            edgecolor="#475569", linewidth=0.7, label="Classical 1-Bin Fixed Threshold (0.00%)")

    for i, v in enumerate(n47_vals):
        ax1.text(x[i] - 0.19, v + 1.8, f"{v:.2f}%", ha="center", va="bottom",
                 fontsize=8.8, fontweight="bold", color="#0f172a")
    for i, v in enumerate(cls_vals):
        ax1.text(x[i] + 0.19, v + 1.8, f"{v:.1f}%", ha="center", va="bottom",
                 fontsize=8.5, color="#475569")

    ax1.axhline(97.75, color="#0369a1", linestyle="--", linewidth=1.2,
                label="Mean 4-Morphology Signal Recall = 97.75%")
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[1] for m in morphs], fontsize=8.4)
    ax1.set_ylim(0, 129)
    ax1.set_ylabel("Detection Rate / FPR (%) across 400 Trials Each")
    ax1.set_title("2,000-Trial Stratified Real-Noise Benchmark (Blind-Spot v3)")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8.4, frameon=True)

    # Panel B: Matched SNR boxplot / distribution across morphologies
    channel_cols = [
        ("GAJJAR_PLASMA_10_350HZ", "g1_snr", "G1 SNR\n(Gajjar)", 14.0, "#2563eb"),
        ("FINE_CURVED_ORBITAL", "g2_snr", "G2 SNR\n(Dechirp)", 14.0, "#059669"),
        ("FINE_HARMONIC_COMB", "g3_comb", "G3 Comb\n(ACF)", 14.0, "#d97706"),
        ("TEMPORAL_OOK_PACKET_BURST", "g4_snr", "G4 SNR\n(OOK Burst)", 6.8, "#7c3aed"),
        ("NULL_NOISE_FPR", "g1_snr", "Null Noise\n(G1 Max)", 14.0, "#64748b"),
    ]
    data_lists = []
    null_cls = []
    for morph_key, col, _, _, _ in channel_cols:
        vals = [float(r[col]) for r in bench if r["morphology"] == morph_key]
        data_lists.append(vals)

    bp = ax2.boxplot(data_lists, positions=np.arange(len(channel_cols)), widths=0.52,
                     patch_artist=True, showfliers=True,
                     flierprops=dict(marker="o", markersize=3, alpha=0.45))
    for patch, (_, _, _, _, col_hex) in zip(bp["boxes"], channel_cols):
        patch.set_facecolor(col_hex)
        patch.set_alpha(0.75)
        patch.set_edgecolor("#0f172a")
    for med in bp["medians"]:
        med.set_color("#111827")
        med.set_linewidth(1.8)

    ax2.axhline(14.0, color="#dc2626", linestyle="--", linewidth=1.2, label="G1/G2/G3 Gate = 14.0σ")
    ax2.axhline(6.8, color="#7c3aed", linestyle=":", linewidth=1.4, label="G4 Packet Gate = 6.8σ")
    ax2.set_xticks(np.arange(len(channel_cols)))
    ax2.set_xticklabels([c[2] for c in channel_cols], fontsize=9)
    ax2.set_ylabel("Recovered Channel Statistic (σ)")
    ax2.set_title("Injected Signal Separability vs. Null Real-Noise Pool (100 Tiles)")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle("Blind-Spot v3 Calibration on N47 Empirical C/X/S Noise (97.75% Recall, 0.00% FPR, 0.00% Classical 1-Bin)",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig_n47_02_calibration_2000trial_blindspot_v3.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig3(stars):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.9))

    for band in ["GBT_X", "GBT_C", "PARKES_S", "GBT_S"]:
        sub = [r for r in stars if r["band_family"] == band]
        d_exo = [float(r["dist_pc"]) for r in sub if r["is_exoplanet_host"] == "True"]
        e_exo = [float(r["eirp_w1_gw"]) for r in sub if r["is_exoplanet_host"] == "True"]
        d_non = [float(r["dist_pc"]) for r in sub if r["is_exoplanet_host"] != "True"]
        e_non = [float(r["eirp_w1_gw"]) for r in sub if r["is_exoplanet_host"] != "True"]
        if d_non:
            ax1.scatter(d_non, e_non, s=45, c=BAND_COLORS[band], marker="o", alpha=0.82,
                        edgecolors="white", linewidths=0.5, label=BAND_LABELS[band])
        if d_exo:
            ax1.scatter(d_exo, e_exo, s=85, c=BAND_COLORS[band], marker="*", alpha=0.95,
                        edgecolors="#111827", linewidths=0.5,
                        label=BAND_LABELS[band] if not d_non else None)

    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_ylim(3.2, 42000.0)
    ax1.axhline(20000.0, color="#dc2626", linestyle="--", linewidth=1.1, label="Arecibo 1974 EIRP (~20 TW)")
    ax1.axhline(10.0, color="#0284c7", linestyle=":", linewidth=1.3, label="Cold-War Radar / DSN Class (~10 GW)")

    star_map = {r["star"]: r for r in stars}
    annots = [
        ("PROXCEN_S", "Proxima Cen\n5.61 GW (1.30 pc)", (8, -22)),
        ("ALPHACEN_S", "Alpha Cen\n5.93 GW (1.34 pc)", (-6, 26)),
        ("GJ15A", "GJ 15 A\n15.75 GW (3.56 pc)", (16, -24)),
        ("LHS292", "LHS 292\n17.18 GW (4.56 pc)", (14, 14)),
        ("HIP8102", "tau Cet\n44.13 GW", (-74, 16)),
        ("LHS138_S", "YZ Cet\n45.61 GW", (-22, 46)),
        ("LHS288_S", "LHS 288\n77.28 GW", (16, 12)),
    ]
    for key, txt, off in annots:
        r = star_map[key]
        x, y = float(r["dist_pc"]), float(r["eirp_w1_gw"])
        ax1.annotate(txt, xy=(x, y), xytext=off, textcoords="offset points",
                     fontsize=7.6, fontweight="bold", color="#0f172a",
                     bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#94a3b8", alpha=0.92),
                     arrowprops=dict(arrowstyle="-", color="#475569", lw=0.8))

    ax1.set_xlabel("Gaia / Catalog Distance (pc, log)")
    ax1.set_ylabel("10σ Narrowband Threshold EIRP (GW, W=1, log)")
    ax1.set_title("N47 Distance vs. Narrowband EIRP Sensitivity (100 Stars)")
    ax1.grid(True, which="both", linestyle="--", alpha=0.4)
    ax1.legend(loc="lower right", fontsize=8.0, frameon=True)

    # Panel B: Top 10 most sensitive stars (W=1, G4 packet, W=10)
    top10 = sorted(stars, key=lambda r: float(r["eirp_w1_gw"]))[:10]
    labels = [f"{r['star']} ({r['band_family']}, {float(r['dist_pc']):.2f} pc)" for r in top10]
    w1 = [float(r["eirp_w1_gw"]) for r in top10]
    g4 = [float(r["eirp_g4_packet_w1_gw"]) for r in top10]
    w10 = [float(r["eirp_w10_gw"]) for r in top10]

    y = np.arange(len(top10))
    h = 0.26
    ax2.barh(y - h, w1, height=h, color="#059669", label="EIRP W=1 bin (2.79 Hz)")
    ax2.barh(y, g4, height=h, color="#7c3aed", label="EIRP G4 OOK Packet")
    ax2.barh(y + h, w10, height=h, color="#2563eb", label="EIRP W=10 bins (~28 Hz)")
    for i, val in enumerate(w1):
        ax2.text(w10[i] + 8, i, f"W1={val:.2f} GW", va="center", ha="left", fontsize=8.2, fontweight="bold")

    ax2.set_yticks(y)
    ax2.set_yticklabels(labels, fontsize=8.8)
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(w10) * 1.42)
    ax2.set_xlabel("10σ Equivalent Isotropic Radiated Power (GW)")
    ax2.set_title("Top-10 Ultra-Sensitive Stars in Spor N47 (< 160 GW @ W=1)")
    ax2.grid(axis="x", linestyle="--", alpha=0.5)
    ax2.legend(loc="center right", frameon=True)

    fig.suptitle("Spor N47 Record Fine-Channel Radio Sensitivity: 5.61 GW at Proxima Centauri (1.302 pc)",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig_n47_03_eirp_sensitivity_ultranearby_record.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig4(blocks, stars):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 5.8))

    bands = ["GBT_C", "GBT_X", "PARKES_S", "GBT_S"]
    b_data = [[float(b["rfi_5sig_pct"]) for b in blocks if b["band_family"] == bd] for bd in bands]
    b_counts = [len(d) for d in b_data]

    vp = ax1.violinplot(b_data, positions=np.arange(len(bands)), showmeans=False, showmedians=True)
    for body, bd in zip(vp["bodies"], bands):
        body.set_facecolor(BAND_COLORS[bd])
        body.set_alpha(0.65)
        body.set_edgecolor("#0f172a")
    vp["cmedians"].set_color("#111827")
    vp["cmedians"].set_linewidth(2.0)

    for i, (bd, d) in enumerate(zip(bands, b_data)):
        med = float(np.median(d))
        p99 = float(np.percentile(d, 99))
        mx = float(np.max(d))
        ax1.text(i, mx + 0.008, f"n={len(d)}\nmed={med:.4f}%\nmax={mx:.3f}%",
                 ha="center", va="bottom", fontsize=8.0, color="#0f172a")

    ax1.set_yscale("log")
    ax1.set_ylim(0.004, 1.5)
    ax1.set_xticks(np.arange(len(bands)))
    ax1.set_xticklabels([f"{bd}\n({cnt} blocks)" for bd, cnt in zip(bands, b_counts)], fontsize=9.2)
    ax1.set_ylabel("Block-Level 5σ RFI Occupancy (%, log)")
    ax1.set_title("Empirical RFI Occupancy Across All 12,800 Clean Blocks")
    ax1.grid(axis="y", which="both", linestyle="--", alpha=0.45)

    # Panel B: Per-star mean RFI vs max Stage-2 Channel SNR
    for bd in bands:
        sub = [r for r in stars if r["band_family"] == bd]
        x = [float(r["mean_rfi_5sig_pct"]) for r in sub]
        y = [max(float(r["max_g1_snr"]), float(r["max_g2_snr"]), float(r["max_g3_comb"]), float(r["max_g4_snr"])) for r in sub]
        ax2.scatter(x, y, s=55, c=BAND_COLORS[bd], alpha=0.82, edgecolors="white", linewidths=0.6, label=BAND_LABELS[bd])

    trig_stars = [r for r in stars if int(r["total_triggers"]) > 0]
    for r in trig_stars:
        rx = float(r["mean_rfi_5sig_pct"])
        ry = max(float(r["max_g1_snr"]), float(r["max_g2_snr"]), float(r["max_g3_comb"]), float(r["max_g4_snr"]))
        ax2.scatter([rx], [ry], s=140, facecolors="none", edgecolors="#dc2626", linewidths=1.8, zorder=5)
        off = (-95, 16) if r["star"] == "HIP75722" else (12, 12)
        ax2.annotate(f"{r['star']}\n(trig={r['total_triggers']} -> Stage 3 RFI)",
                     xy=(rx, ry), xytext=off, textcoords="offset points",
                     fontsize=8.2, fontweight="bold", color="#991b1b",
                     bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#fca5a5", alpha=0.92),
                     arrowprops=dict(arrowstyle="-", color="#dc2626", lw=0.9))

    ax2.set_xscale("log")
    ax2.set_xlabel("Star Mean 5σ RFI Occupancy (%, log)")
    ax2.set_ylabel("Max Stage-2 Statistic Across G1–G4 (σ)")
    ax2.set_title("Per-Star RFI Environment vs. Peak Stage-2 Candidate SNR")
    ax2.grid(True, which="both", linestyle="--", alpha=0.45)
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle("Spor N47 C/X/S Spectral Environment: Median 0.008–0.009% RFI Across 12,800 Blocks (585.84 MHz Clean)",
                 fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig_n47_04_cxband_rfi_quietness_and_blocks.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig5(verdicts, top16):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.9))

    labels = [f"{v['star']} b{v['block']}\n({v['channel'][:2]}, {float(v['freq_mhz']):.3f} MHz)" for v in verdicts]
    on2 = [float(v["snr_on_2nd"]) for v in verdicts]
    off_s2 = [float(v["snr_off_max"]) for v in verdicts]
    r1 = [float(v["r1_off_max"]) for v in verdicts]
    f1 = [float(v["f1_off_top4_max"]) for v in verdicts]
    k1_n = [int(v["k1_sidebands"]) for v in verdicts]
    k1_r = [float(v["k1_corr_max"]) for v in verdicts]

    x = np.arange(len(verdicts))
    w = 0.20
    ax1.bar(x - 1.5*w, on2, width=w, color="#2563eb", label="Stage-2 ON 2nd-Min SNR")
    ax1.bar(x - 0.5*w, off_s2, width=w, color="#94a3b8", label="Stage-2 Local OFF Max (<5σ)")
    ax1.bar(x + 0.5*w, r1, width=w, color="#dc2626", label="Stage-3 R1 Fixed-Freq OFF SNR")
    ax1.bar(x + 1.5*w, f1, width=w, color="#ea580c", label="Stage-3 F1 Dechirp OFF SNR")

    ax1.axhline(7.5, color="#991b1b", linestyle="--", linewidth=1.1, label="R1 Fixed-OFF Veto Threshold (7.5σ)")
    for i in range(len(verdicts)):
        top_y = max(on2[i], r1[i], f1[i]) + 1.0
        ax1.text(x[i], top_y, f"R1={r1[i]:.1f}σ\nK1 r={k1_r[i]:.2f} (n={k1_n[i]})",
                 ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#7f1d1d")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.8)
    ax1.set_ylim(0, max(r1 + f1) * 1.24)
    ax1.set_ylabel("Detection / Forensic Statistic (σ)")
    ax1.set_title("All 4 Stage-2 Triggers Proven RFI by N47 Stage-3 Forensics")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", fontsize=8.0, frameon=True)

    # Panel B: Top-16 subthreshold tails ON vs OFF
    t_on = [float(r["snr_on_2nd"]) for r in top16]
    t_off = [float(r["snr_off_max"]) for r in top16]
    t_lbl = [f"{r['star']} ({r['channel']})" for r in top16]

    sc = ax2.scatter(t_off, t_on, s=78, c="#0284c7", edgecolors="#0f172a", linewidths=0.7, alpha=0.9, label="Top-16 Subthreshold Tails")
    lim = max(max(t_off), max(t_on)) * 1.1
    xs = np.linspace(0, lim, 200)
    ax2.plot(xs, xs, color="#64748b", linestyle=":", linewidth=1.1, label="1:1 (ON = OFF)")
    ax2.plot(xs, 2.2 * xs, color="#dc2626", linestyle="--", linewidth=1.2, label="Stage-2 Filter Boundary (ON = 2.2 × OFF)")

    label_offsets = {
        0: (-66, -16),
        3: (10, 4),
        8: (10, 10),
        12: (14, -4),
        15: (10, -14),
    }
    for i, off_xy in label_offsets.items():
        r = top16[i]
        ax2.annotate(f"#{r['rank']} {r['star']}", xy=(float(r["snr_off_max"]), float(r["snr_on_2nd"])),
                     xytext=off_xy, textcoords="offset points", fontsize=7.8, fontweight="bold",
                     color="#0f172a", arrowprops=dict(arrowstyle="-", color="#64748b", lw=0.7))

    ax2.set_xlim(0, lim)
    ax2.set_ylim(0, max(t_on) * 1.28)
    ax2.set_xlabel("Max Simultaneous OFF SNR (σ)")
    ax2.set_ylabel("Stage-2 ON 2nd-Lowest SNR (σ)")
    ax2.set_title("Top-16 Tails Audit: Zero Unexplained ON-Only Candidates")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper left", frameon=True)

    fig.suptitle("Spor N47 Stage-3 Forensic Audit (Zero Forced Negatives): 4/4 Triggers = PROVEN_RFI_R1_FIXED_OFF, Unresolved = 0",
                 fontsize=12.8, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig_n47_05_stage2_stage3b_forensics_summary.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig6(s3, n44_s3):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.9))
    cohorts = s3["cohorts"]
    c44 = n44_s3["cohorts"]

    # Panel A: Progression N44 (600 stars) -> N47 (700 stars) for All-Sky & Exoplanets
    all_eff_600 = c44["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["jeffreys_f95_pct"]
    all_eff_700 = cohorts["COMBINED_ALLSKY_LSCX_700STAR_EFF"]["jeffreys_f95_pct"]
    all_raw_700 = cohorts["COMBINED_ALLSKY_LSCX_700STAR_RAW"]["jeffreys_f95_pct"]

    exo_600 = c44["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"]
    exo_700 = cohorts["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"]

    x_labels = [
        "All-Sky 600\n(N44/N46 Base)",
        "All-Sky 700\n(Eff, N47)",
        "All-Sky 700\n(Raw, N47)",
        "Exoplanets 164\n(N44/N46 Base)",
        "Exoplanets 208\n(Eff, N47)",
    ]
    vals = [all_eff_600, all_eff_700, all_raw_700, exo_600, exo_700]
    cols = ["#94a3b8", "#059669", "#047857", "#cbd5e1", "#2563eb"]

    x = np.arange(len(x_labels))
    ax1.bar(x, vals, width=0.56, color=cols, edgecolor="#0f172a", linewidth=0.8)
    for i, v in enumerate(vals):
        if i == 4:
            ax1.text(i, v - 0.11, f"{v:.3f}%", ha="center", va="center", fontsize=9.4, fontweight="bold", color="white")
        else:
            ax1.text(i, v + 0.035, f"{v:.3f}%", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#0f172a")

    ax1.axhline(0.30, color="#059669", linestyle="--", linewidth=1.2, label="All-Sky Sub-0.30% Target (Passed: 0.285%)")
    ax1.axhline(1.00, color="#2563eb", linestyle=":", linewidth=1.4, label="Exoplanet Sub-1.00% Target (Passed: 0.946%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(x_labels, fontsize=8.8)
    ax1.set_ylim(0, 1.45)
    ax1.set_ylabel("95% Jeffreys Upper Limit f95 (%) @ k = 0")
    ax1.set_title("Sub-0.30% All-Sky & Sub-1.00% Exoplanet Milestones Reached")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", frameon=True)

    # Panel B: Band & Hemisphere 700-star Jeffreys f95 comparison (600 vs 700)
    band_keys = [
        ("C-Band\n(22 -> 61)", c44["COMBINED_ALLSKY_CBAND_EFF"]["jeffreys_f95_pct"], cohorts["COMBINED_ALLSKY_CBAND_EFF"]["jeffreys_f95_pct"], "#2563eb"),
        ("X-Band\n(25 -> 73)", c44["COMBINED_ALLSKY_XBAND_EFF"]["jeffreys_f95_pct"], cohorts["COMBINED_ALLSKY_XBAND_EFF"]["jeffreys_f95_pct"], "#059669"),
        ("South Parkes\n(100 -> 111)", c44["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"], cohorts["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"], "#d97706"),
        ("L-Band\n(225 unchanged)", c44["COMBINED_ALLSKY_LBAND_EFF"]["jeffreys_f95_pct"], cohorts["COMBINED_ALLSKY_LBAND_EFF"]["jeffreys_f95_pct"], "#64748b"),
        ("S-Band\n(348 -> 361)", c44["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"], cohorts["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"], "#7c3aed"),
        ("North GBT\n(500 -> 589)", c44["COMBINED_NORTH_GBT_500STAR_EFF"]["jeffreys_f95_pct"], cohorts["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"], "#0284c7"),
    ]
    xb = np.arange(len(band_keys))
    v_before = [k[1] for k in band_keys]
    v_after = [k[2] for k in band_keys]

    ax2.bar(xb - 0.19, v_before, width=0.36, color="#cbd5e1", edgecolor="#475569", label="Before N47 (600-star baseline)")
    ax2.bar(xb + 0.19, v_after, width=0.36, color=[k[3] for k in band_keys], edgecolor="#0f172a", label="After N47 (700-star archive)")

    for i, (vb, va) in enumerate(zip(v_before, v_after)):
        ax2.text(xb[i] - 0.19, vb + 0.15, f"{vb:.2f}%", ha="center", va="bottom", fontsize=7.6, color="#475569")
        ax2.text(xb[i] + 0.19, va + 0.15, f"{va:.2f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a")

    ax2.set_xticks(xb)
    ax2.set_xticklabels([k[0] for k in band_keys], fontsize=8.6)
    ax2.set_ylim(0, 9.8)
    ax2.set_ylabel("95% Jeffreys Upper Limit f95 (%)")
    ax2.set_title("C-Band (-63% Bound) & X-Band (-65% Bound) Deep Compression")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle("700-Star Fine-Channel Radio Bounds: All-Sky 0.285% | Exoplanets 0.946% | C-Band 3.17% | X-Band 2.65%",
                 fontsize=12.8, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig_n47_06_700star_exo_sub1pct_and_cx_progression.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main():
    stars = load_csv(RES / "N47_PER_STAR_SUMMARY.csv")
    blocks = load_csv(RES / "N47_BLOCK_DIAGNOSTICS.csv")
    bench = load_csv(RES / "N47_INJECTION_BENCHMARK.csv")
    verdicts = load_csv(RES / "N47_STAGE3_FORENSIC_VERDICTS.csv")
    top16 = load_csv(RES / "N47_TOP16_FORENSIC_VETTING.csv")
    with open(RES / "N47_STAGE3_SUMMARY.json", "r", encoding="utf-8") as f:
        s3 = json.load(f)
    with open(RES / "N47_ANALYZER_SUMMARY.json", "r", encoding="utf-8") as f:
        analyzer_summary = json.load(f)
    n44_path = Path("/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics/results/N44_STAGE3_SUMMARY.json")
    with open(n44_path, "r", encoding="utf-8") as f:
        n44_s3 = json.load(f)

    outs = [
        make_fig1(stars, s3),
        make_fig2(bench, analyzer_summary),
        make_fig3(stars),
        make_fig4(blocks, stars),
        make_fig5(verdicts, top16),
        make_fig6(s3, n44_s3),
    ]
    for p in outs:
        print(f"Wrote {p.name}: {p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
