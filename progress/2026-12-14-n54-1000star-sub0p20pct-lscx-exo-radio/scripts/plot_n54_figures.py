#!/usr/bin/env python3
"""Spor N54 publication figure generator (6 x 300-DPI PNGs)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS54 = ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio"
RES = WS54 / "results"
FIG = WS54 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

PRIOR_FINE_900_MANIFESTS = [
    ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json",
    ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json",
    ROOT / "inputs_n22_20261129/n22_cadence_manifest.json",
    ROOT / "inputs_n25_20261130/n25_sband_manifest.json",
    ROOT / "inputs_n26_20261130/n26_parkes_manifest.json",
    ROOT / "inputs_n28_20261201/n28_sband_manifest.json",
    ROOT / "inputs_n30_20261201/n30_sband_manifest.json",
    ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json",
    ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json",
    ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json",
    ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json",
    ROOT / "inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json",
    ROOT / "inputs_n53_20261213/n53_100star_900lscx_exo_manifest.json",
]

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "legend.fontsize": 8.3,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.edgecolor": "#4a5568",
    "grid.color": "#cbd5e0",
    "grid.alpha": 0.55,
})

BAND_COLORS = {
    "GBT_C": "#2563eb",
    "GBT_X": "#059669",
    "GBT_S": "#7c3aed",
    "GBT_L": "#d97706",
    "PARKES_S": "#dc2626",
}


def load_csv(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_prior_900_coords() -> tuple[list[float], list[float]]:
    seen = {}
    for mp in PRIOR_FINE_900_MANIFESTS:
        d = json.loads(mp.read_text(encoding="utf-8"))
        for c in d.get("cadences", []):
            nm = str(c.get("star") or c.get("target"))
            ra_v = c.get("ra_deg") if c.get("ra_deg") is not None else c.get("ra_deg_cat")
            dec_v = c.get("dec_deg") if c.get("dec_deg") is not None else c.get("dec_deg_cat")
            if (ra_v is None or dec_v is None) and c.get("scans"):
                ra_v = c["scans"][0].get("ra_deg")
                dec_v = c["scans"][0].get("dec_deg")
            if ra_v is not None and dec_v is not None and nm not in seen:
                seen[nm] = (float(ra_v), float(dec_v))
    ras = [((ra + 180.0) % 360.0) - 180.0 for ra, _ in seen.values()]
    decs = [dec for _, dec in seen.values()]
    return list(np.deg2rad(ras)), list(np.deg2rad(decs))


def make_fig1(stars: list[dict], s3: dict, n53_s3: dict) -> Path:
    fig = plt.figure(figsize=(15.4, 6.5))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.48, 1.0], wspace=0.22)

    ax = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax.set_facecolor("#f8fafc")
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.6)

    p_ra, p_dec = load_prior_900_coords()
    ax.scatter(p_ra, p_dec, s=14, c="#94a3b8", marker="o", alpha=0.42, label="Prior N11a–N53 Fine (900 stars)", zorder=2)

    band_labels = {
        "GBT_C": f"N54 GBT C-band ({sum(1 for r in stars if r['band_family']=='GBT_C')})",
        "GBT_X": f"N54 GBT X-band ({sum(1 for r in stars if r['band_family']=='GBT_X')})",
    }
    for band in ["GBT_C", "GBT_X"]:
        sub = [r for r in stars if r["band_family"] == band]
        ra_rad = np.deg2rad([((float(r["ra_deg"]) + 180.0) % 360.0) - 180.0 for r in sub])
        dec_rad = np.deg2rad([float(r["dec_deg"]) for r in sub])
        exo_flags = [r["is_exoplanet_host"] == "True" for r in sub]

        ra_exo = [ra_rad[i] for i in range(len(sub)) if exo_flags[i]]
        dec_exo = [dec_rad[i] for i in range(len(sub)) if exo_flags[i]]
        ra_non = [ra_rad[i] for i in range(len(sub)) if not exo_flags[i]]
        dec_non = [dec_rad[i] for i in range(len(sub)) if not exo_flags[i]]

        if ra_non:
            ax.scatter(ra_non, dec_non, s=46, c=BAND_COLORS[band], marker="o",
                       edgecolors="white", linewidths=0.7, alpha=0.9, label=band_labels[band], zorder=4)
        if ra_exo:
            ax.scatter(ra_exo, dec_exo, s=85, c=BAND_COLORS[band], marker="*",
                       edgecolors="#111827", linewidths=0.55, alpha=0.95,
                       label=(band_labels[band] if not ra_non else None), zorder=5)

    lon_grid = np.linspace(-np.pi, np.pi, 200)
    ax.plot(lon_grid, np.full_like(lon_grid, np.deg2rad(-30.0)),
            color="#475569", linestyle=":", linewidth=1.2, label="GBT South Limit (-30 deg Dec)")

    ax.set_title("1,000-Star All-Sky Map (900 Prior + 100 N54; Stars = 40 New Exo Hosts)", pad=20)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.24), ncol=2, frameon=True)

    ax2 = fig.add_subplot(gs[0, 1])
    c53 = n53_s3["cohorts"]
    c54 = s3["cohorts"]
    cats = [
        "All-Sky L+S+C+X",
        "North GBT (Total)",
        "Combined GBT C+X",
        "All-Sky S-Band",
        "Exoplanet Hosts",
        "All-Sky L-Band",
        "GBT C-Band",
        "GBT X-Band",
        "South Parkes (S)",
    ]
    prior_vals = [
        c53["COMBINED_ALLSKY_LSCX_900STAR_EFF"]["n_raw"],
        c53["COMBINED_NORTH_GBT_EFF"]["n_raw"],
        c53["COMBINED_ALLSKY_CXBAND_EFF"]["n_raw"],
        c53["COMBINED_ALLSKY_SBAND_EFF"]["n_raw"],
        c53["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_raw"],
        c53["COMBINED_ALLSKY_LBAND_EFF"]["n_raw"],
        c53["COMBINED_ALLSKY_CBAND_EFF"]["n_raw"],
        c53["COMBINED_ALLSKY_XBAND_EFF"]["n_raw"],
        c53["COMBINED_SOUTH_PARKES_EFF"]["n_raw"],
    ]
    tot_vals = [
        c54["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["n_raw"],
        c54["COMBINED_NORTH_GBT_EFF"]["n_raw"],
        c54["COMBINED_ALLSKY_CXBAND_EFF"]["n_raw"],
        c54["COMBINED_ALLSKY_SBAND_EFF"]["n_raw"],
        c54["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_raw"],
        c54["COMBINED_ALLSKY_LBAND_EFF"]["n_raw"],
        c54["COMBINED_ALLSKY_CBAND_EFF"]["n_raw"],
        c54["COMBINED_ALLSKY_XBAND_EFF"]["n_raw"],
        c54["COMBINED_SOUTH_PARKES_EFF"]["n_raw"],
    ]
    add_vals = [t - p for p, t in zip(prior_vals, tot_vals)]

    y_pos = np.arange(len(cats))
    ax2.barh(y_pos, prior_vals, height=0.62, color="#94a3b8", label="Prior N11a–N53 (900 stars)")
    ax2.barh(y_pos, add_vals, left=prior_vals, height=0.62, color="#0284c7", label="Spor N54 Added (+100 stars)")
    for i, (a, tot) in enumerate(zip(add_vals, tot_vals)):
        ax2.text(tot + 16, i, f"{tot} (+{a})", va="center", ha="left", fontsize=8.8, fontweight="bold", color="#0f172a")

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cats)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 1210)
    ax2.set_xlabel("Cumulative Fine-Channel Cadences (2.794 Hz)")
    ax2.set_title("Cumulative 1,000-Star Archive Expansion")
    ax2.grid(axis="x", linestyle="--", alpha=0.5)
    ax2.legend(loc="lower right", frameon=True)

    fig.suptitle("Spor N54: All-Sky Fine-Channel Radio Expansion from 900 to 1,000 Beam-Independent Stars",
                 fontsize=13.2, fontweight="bold", y=0.97)
    fig.subplots_adjust(top=0.87, bottom=0.19, left=0.04, right=0.97)
    out = FIG / "fig1_n54_1000star_sky_and_bands.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig2_benchmark(bench: list[dict], s2: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.9))
    pm = s2["calibration"]["per_morphology"]
    morphs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Gajjar\nPlasma\n(10-350 Hz)"),
        ("FINE_CURVED_ORBITAL", "G2: Curved\nOrbital\n(Dechirp)"),
        ("FINE_HARMONIC_COMB", "G3: Harmonic\nComb\n(ACF v2)"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK\nPacket\n(Modulation)"),
        ("NULL_NOISE_FPR", "Null Real-Noise\nControl\n(FPR Test)"),
    ]
    x = np.arange(len(morphs))
    n54_vals = [pm[m[0]]["n54_recall_pct"] for m in morphs]
    cls_vals = [pm[m[0]]["classical_1bin_pct"] for m in morphs]

    ax1.bar(x - 0.19, n54_vals, width=0.36, color=["#059669"] * 4 + ["#dc2626"],
            edgecolor="#0f172a", linewidth=0.7, label="N54 4-Channel Blind-Spot v3")
    ax1.bar(x + 0.19, cls_vals, width=0.36, color="#cbd5e1",
            edgecolor="#475569", linewidth=0.7, label="Classical 1-Bin Threshold (0.00%)")
    for i, v in enumerate(n54_vals):
        ax1.text(x[i] - 0.19, v + 1.8, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0f172a",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85), zorder=5)
    for i, v in enumerate(cls_vals):
        ax1.text(x[i] + 0.19, v + 1.8, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.5, color="#475569")

    mean_rec = s2["calibration"]["mean_4ch_recall_pct"]
    ax1.axhline(mean_rec, color="#0369a1", linestyle="--", linewidth=1.2, label=f"Mean Signal Recall = {mean_rec:.2f}%")
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[1] for m in morphs], fontsize=8.4)
    ax1.set_ylim(0, 128)
    ax1.set_ylabel("Detection Rate / FPR (%) across 400 Trials Each")
    ax1.set_title("2,000-Trial Stratified Real-Noise Benchmark (Blind-Spot v3)")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8.2, frameon=True)

    channel_cols = [
        ("GAJJAR_PLASMA_10_350HZ", "g1_snr", "G1 SNR\n(Gajjar)", "#2563eb"),
        ("FINE_CURVED_ORBITAL", "g2_snr", "G2 SNR\n(Dechirp)", "#059669"),
        ("FINE_HARMONIC_COMB", "g3_comb", "G3 Comb\n(ACF v2)", "#d97706"),
        ("TEMPORAL_OOK_PACKET_BURST", "g4_snr", "G4 SNR\n(OOK)", "#7c3aed"),
        ("NULL_NOISE_FPR", "g1_snr", "Null Noise\n(G1 Max)", "#64748b"),
    ]
    data_lists = [[float(r[col]) for r in bench if r["morphology"] == mk] for mk, col, _, _ in channel_cols]
    bp = ax2.boxplot(data_lists, positions=np.arange(len(channel_cols)), widths=0.52, patch_artist=True,
                     showfliers=True, flierprops=dict(marker="o", markersize=2.8, alpha=0.45))
    for patch, (_, _, _, col_hex) in zip(bp["boxes"], channel_cols):
        patch.set_facecolor(col_hex)
        patch.set_alpha(0.75)
        patch.set_edgecolor("#0f172a")
    for med in bp["medians"]:
        med.set_color("#111827")
        med.set_linewidth(1.8)

    ax2.axhline(14.0, color="#dc2626", linestyle="--", linewidth=1.2, label="G1/G2/G3 Gate = 14.0 sigma")
    ax2.axhline(6.8, color="#7c3aed", linestyle=":", linewidth=1.4, label="G4 Packet Gate = 6.8 sigma")
    ax2.set_xticks(np.arange(len(channel_cols)))
    ax2.set_xticklabels([c[2] for c in channel_cols], fontsize=8.8)
    ax2.set_ylabel("Recovered Channel Statistic (sigma)")
    ax2.set_title("Signal Separability Across 100 Stratified Noise Tiles")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle(f"Spor N54 Empirical Calibration: {mean_rec:.2f}% Recall, 0.00% Null FPR, 0.00% Classical 1-Bin",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig2_n54_2000trial_benchmark_and_rfi.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig3_diagnostics(blocks: list[dict], top16: list[dict], s2: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.9))

    bands = ["GBT_C", "GBT_X"]
    b_data = [[max(float(b["rfi_5sig_pct"]), 1e-4) for b in blocks if b["band_family"] == bd] for bd in bands]
    b_counts = [len(d) for d in b_data]

    vp = ax1.violinplot(b_data, positions=np.arange(len(bands)), showmeans=False, showmedians=True)
    for body, bd in zip(vp["bodies"], bands):
        body.set_facecolor(BAND_COLORS[bd])
        body.set_alpha(0.65)
        body.set_edgecolor("#0f172a")
    vp["cmedians"].set_color("#111827")
    vp["cmedians"].set_linewidth(2.0)

    for i, d in enumerate(b_data):
        med = float(np.median(d))
        mx = float(np.max(d))
        ax1.text(i, min(mx * 1.15, 2.4), f"n={len(d)}\nmed={med:.4f}%\nmax={mx:.2f}%",
                 ha="center", va="bottom", fontsize=8.2, color="#0f172a",
                 bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#cbd5e1", alpha=0.9))

    ax1.set_yscale("log")
    ax1.set_ylim(0.004, 8.0)
    ax1.set_xticks(np.arange(len(bands)))
    ax1.set_xticklabels([f"{bd}\n({cnt} blocks)" for bd, cnt in zip(bands, b_counts)], fontsize=9.5)
    ax1.set_ylabel("Block-Level 5-sigma RFI Occupancy (%, log)")
    ax1.set_title(f"Empirical RFI Occupancy Across {s2['blocks_clean_total']:,} Clean N54 Blocks")
    ax1.grid(axis="y", which="both", linestyle="--", alpha=0.45)

    t_on = [float(r["snr_on_2nd"]) for r in top16]
    t_off = [float(r["snr_off_max"]) for r in top16]
    cols_t = ["#dc2626" if float(r["snr_off_max"]) >= (6.0 if r["channel"] == "G4" else 10.0) else "#0284c7" for r in top16]

    ax2.scatter(t_off, t_on, s=78, c=cols_t, edgecolors="#0f172a", linewidths=0.75, alpha=0.92, zorder=4)
    ax2.scatter([], [], s=78, c="#dc2626", edgecolors="#0f172a", label="OFF-Vetoed Fixed Terrestrial RFI (#1-#12)")
    ax2.scatter([], [], s=78, c="#0284c7", edgecolors="#0f172a", label="Sub-Gate Noise / Low-OFF Tails (#13-#16)")

    ax2.set_xscale("symlog", linthresh=10.0)
    ax2.set_yscale("symlog", linthresh=10.0)
    lim_x = max(t_off) * 1.38
    lim_y = max(t_on) * 1.45
    xs = np.linspace(0, min(lim_x, lim_y), 300)
    ax2.plot(xs, xs, color="#64748b", linestyle=":", linewidth=1.2, label="1:1 Diagonal (ON = OFF)")
    ax2.axhline(14.0, color="#059669", linestyle="--", linewidth=1.2, label="G1/G2/G3 Stage-2 Gate (14.0 sigma)")
    ax2.axvline(6.0, color="#dc2626", linestyle="-.", linewidth=1.1, label="G4 OFF-Veto Threshold (6.0 sigma)")

    ann_map = {
        0: (-95, 18, "#991b1b"),   # #1 HIP43970 (G4)
        1: (-90, -24, "#991b1b"),  # #2 HIP18907 (G4)
        3: (-98, 16, "#991b1b"),   # #4 HIP44001 (G4)
        14: (18, -10, "#0f172a"),  # #15 HIP83207 (G3)
    }
    for idx, (ox, oy, col_txt) in ann_map.items():
        if idx < len(top16):
            r = top16[idx]
            ax2.annotate(f"#{r['rank']} {r['star']} ({r['channel']})",
                         xy=(float(r["snr_off_max"]), float(r["snr_on_2nd"])),
                         xytext=(ox, oy), textcoords="offset points",
                         fontsize=7.7, fontweight="bold", color=col_txt,
                         bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="#cbd5e1", alpha=0.92),
                         arrowprops=dict(arrowstyle="-", color="#64748b", lw=0.75))

    ax2.set_xlim(-0.5, lim_x)
    ax2.set_ylim(5.0, lim_y)
    ax2.set_xlabel("Max Simultaneous OFF Scan SNR (sigma, symlog)")
    ax2.set_ylabel("Stage-2 ON 2nd-Lowest SNR (sigma, symlog)")
    ax2.set_title("Stage-2 Zero Triggers & Top-16 Sub-Threshold Tails Audit")
    ax2.grid(True, linestyle="--", alpha=0.45)
    ax2.legend(loc="upper left", fontsize=7.9, frameon=True)

    fig.suptitle(f"Spor N54 Spectral Cleanliness: 0 Stage-2 Triggers Across {s2['blocks_clean_total']:,} Blocks ({s2['clean_bw_total_mhz']:.2f} MHz Clean BW)",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig3_n54_on_off_channel_diagnostics.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig4_waterfalls(top16_stage2: list[dict]) -> Path:
    npz = np.load(RES / "N54_CANDIDATE_WATERFALLS.npz")
    fig = plt.figure(figsize=(14.8, 7.6))
    gs = fig.add_gridspec(2, 2, hspace=0.38, wspace=0.20)

    scan_roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    for pi in range(4):
        ax = fig.add_subplot(gs[pi // 2, pi % 2])
        tl = top16_stage2[pi]
        arr = npz[tl["cutout_key"]]
        n_s, n_t, _ = arr.shape
        stacked = np.concatenate([arr[si] for si in range(n_s)], axis=0)
        vmax = max(4.5, float(np.percentile(stacked, 99.6)))
        im = ax.imshow(stacked, aspect="auto", origin="upper", cmap="viridis", vmin=-2.0, vmax=vmax, interpolation="nearest")

        for b_idx in range(1, 6):
            ax.axhline(b_idx * n_t - 0.5, color="white", linewidth=1.0, linestyle="--", alpha=0.85)
        ax.set_yticks([(si + 0.5) * n_t for si in range(6)])
        ax.set_yticklabels(scan_roles, fontsize=8.2)
        ax.set_xticks([0, 64, 128, 192, 255])
        ax.set_xticklabels(["-128", "-64", "0 (Center)", "+64", "+128"], fontsize=8.0)
        ax.set_xlabel("Relative Fine-Channel Offset (bins @ 2.794 Hz)")

        off_veto_lim = 6.0 if tl["channel"] == "G4" else 10.0
        status_lbl = "Persistent OFF RFI Vetoed" if float(tl["snr_off_max"]) >= off_veto_lim else "Clean Sub-Gate Tail"
        ax.set_title(
            f"#{pi+1} {tl['star']} ({tl['band_family']}, {tl['channel']}) @ {float(tl['freq_mhz']):.4f} MHz\n"
            f"ON2={float(tl['snr_on_2nd']):.2f} sigma, OFFmax={float(tl['snr_off_max']):.2f} sigma | {status_lbl}",
            fontsize=9.6,
        )
        cbar = fig.colorbar(im, ax=ax, fraction=0.042, pad=0.02)
        cbar.set_label("Normalized Z", fontsize=8.0)

    fig.suptitle("Spor N54 Dynamic Waterfall Verification: Top-4 Cadence Tails Across All 6 ABACAD Scans (Triggers = 0)",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.subplots_adjust(top=0.88, bottom=0.08, left=0.07, right=0.96)
    out = FIG / "fig4_n54_top16_and_forensic_vetting.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig5_trajectory(s3: dict, n53_s3: dict, n50_s3: dict, n47_s3: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 6.0))
    c47 = n47_s3["cohorts"]
    c50 = n50_s3["cohorts"]
    c53 = n53_s3["cohorts"]
    c54 = s3["cohorts"]

    x_labels = [
        "All-Sky\n700\n(N47 EFF)",
        "All-Sky\n800\n(N50 EFF)",
        "All-Sky\n900\n(N53 EFF)",
        "All-Sky\n1,000\n(N54 EFF)",
        "All-Sky\n1,000\n(N54 Raw)",
        "Exoplanets\n254\n(N50 EFF)",
        "Exoplanets\n300\n(N53 EFF)",
        "Exoplanets\n340\n(N54 EFF)",
    ]
    vals = [
        c47["COMBINED_ALLSKY_LSCX_700STAR_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_LSCX_800STAR_EFF"]["jeffreys_f95_pct"],
        c53["COMBINED_ALLSKY_LSCX_900STAR_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_LSCX_1000STAR_RAW"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c53["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
    ]
    cols = ["#94a3b8", "#38bdf8", "#0284c7", "#059669", "#047857", "#93c5fd", "#3b82f6", "#1d4ed8"]
    x = np.arange(len(x_labels))
    ax1.bar(x, vals, width=0.58, color=cols, edgecolor="#0f172a", linewidth=0.8)
    for i, v in enumerate(vals):
        ax1.text(i, v + 0.018, f"{v:.3f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a")

    ax1.axhline(0.20, color="#059669", linestyle="--", linewidth=1.2, label="1,000-Star Sub-0.20% Milestone (0.1990%)")
    ax1.axhline(0.60, color="#1d4ed8", linestyle=":", linewidth=1.4, label="340-Host Exoplanet Sub-0.60% (0.5801%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(x_labels, fontsize=7.9)
    ax1.set_ylim(0, 1.05)
    ax1.set_ylabel("95% Jeffreys Upper Limit f95 (%) @ k = 0")
    ax1.set_title("1,000-Star All-Sky (<0.20%) & 340-Exoplanet (<0.60%) Progression")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", frameon=True)

    band_items = [
        ("GBT C-Band\n(171 -> 218)", c53["COMBINED_ALLSKY_CBAND_EFF"]["jeffreys_f95_pct"], c54["COMBINED_ALLSKY_CBAND_EFF"]["jeffreys_f95_pct"], "#2563eb"),
        ("GBT X-Band\n(161 -> 214)", c53["COMBINED_ALLSKY_XBAND_EFF"]["jeffreys_f95_pct"], c54["COMBINED_ALLSKY_XBAND_EFF"]["jeffreys_f95_pct"], "#059669"),
        ("Combined C+X\n(332 -> 432)", c53["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"], c54["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"], "#0284c7"),
        ("L-Band\n(226 unch.)", c53["COMBINED_ALLSKY_LBAND_EFF"]["jeffreys_f95_pct"], c54["COMBINED_ALLSKY_LBAND_EFF"]["jeffreys_f95_pct"], "#d97706"),
        ("S-Band\n(362 unch.)", c53["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"], c54["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"], "#7c3aed"),
        ("North GBT\n(789 -> 889)", c53["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"], c54["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"], "#0f766e"),
        ("South Parkes\n(111 unch.)", c53["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"], c54["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"], "#dc2626"),
    ]
    xb = np.arange(len(band_items))
    v_b = [b[1] for b in band_items]
    v_a = [b[2] for b in band_items]
    ax2.bar(xb - 0.20, v_b, width=0.38, color="#cbd5e1", edgecolor="#475569", label="After N53 (900-star baseline)")
    ax2.bar(xb + 0.20, v_a, width=0.38, color=[b[3] for b in band_items], edgecolor="#0f172a", label="After N54 (1,000-star census)")
    for i, (vb, va) in enumerate(zip(v_b, v_a)):
        ax2.text(xb[i] - 0.21, vb + 0.035, f"{vb:.2f}%", ha="center", va="bottom", fontsize=7.2, color="#475569")
        y_off_a = va + 0.13 if abs(vb - va) < 0.04 else va + 0.035
        ax2.text(xb[i] + 0.21, y_off_a, f"{va:.2f}%", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="#0f172a",
                 bbox=dict(boxstyle="round,pad=0.10", fc="white", ec="none", alpha=0.88), zorder=5)

    ax2.axhline(1.00, color="#059669", linestyle="--", linewidth=1.2, label="ALL 4 GBT Bands (L, S, C, X) < 1.00%")
    ax2.axhline(0.50, color="#0284c7", linestyle=":", linewidth=1.3, label="Combined C+X Sub-0.50% (0.4560%)")
    ax2.set_xticks(xb)
    ax2.set_xticklabels([b[0] for b in band_items], fontsize=7.9)
    ax2.set_ylim(0, 2.25)
    ax2.set_ylabel("95% Jeffreys Upper Limit f95 (%)")
    ax2.set_title("All 4 GBT Bands < 1.00% (C=0.90%, X=0.92%) & C+X < 0.50%")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.legend(loc="upper left", fontsize=7.8, frameon=True)

    fig.suptitle("Spor N54 Prevalence Bounds: 1,000-Star All-Sky 0.1990% | Exo 0.5801% | C+X 0.4560% (k = 0)",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig5_n54_1000star_lscx_trajectory.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig6_synthesis(s3_n54: dict, s3_n52: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 6.0))
    c54 = s3_n54["cohorts"]
    c52 = s3_n52["cohorts"]

    cats = [
        "All-Sky\nCensus\n(1,000 / 610)",
        "North GBT\nTotal\n(889 / 502)",
        "Exoplanet\nHosts\n(340 / 296)",
        "High-Freq\nGBT C+X\n(432 / 199)",
        "South\nParkes\n(111 / 108)",
    ]
    fine_v = [
        c54["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"],
    ]
    subms_v = [
        c52["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_NORTH_GBT_502_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_ALLSKY_SUBMS_EXO_296_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_CXBAND_SUBMS_199_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"],
    ]

    x = np.arange(len(cats))
    ax1.bar(x - 0.19, fine_v, width=0.36, color="#0284c7", edgecolor="#0f172a", label="Fine-Channel 2.794 Hz (1,000 Stars, N54)")
    ax1.bar(x + 0.19, subms_v, width=0.36, color="#059669", edgecolor="#0f172a", label="Sub-ms 349.5 us (610 Stars, N52)")

    for i, (fv, sv) in enumerate(zip(fine_v, subms_v)):
        ax1.text(x[i] - 0.19, fv + 0.04, f"{fv:.3f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0c4a6e")
        ax1.text(x[i] + 0.19, sv + 0.04, f"{sv:.3f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#064e3b")

    ax1.axhline(1.00, color="#475569", linestyle="--", linewidth=1.1, label="Sub-1.00% Cleared Across All-Sky, Exo & C+X")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=8.1)
    ax1.set_ylim(0, 2.35)
    ax1.set_ylabel("95% Jeffreys Upper Limit f95 (%) @ k = 0")
    ax1.set_title("Dual-Regime Radio Closure (1,000 Fine + 610 Sub-ms = 1,610 Cadences)")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", fontsize=8.0, frameon=True)

    ax2.axis("off")
    ax2.set_title("Spor N54 + Cumulative Dual-Regime Scorecard (100% RAM-Only, k = 0)", loc="left")

    cards = [
        ("ALL-SKY FINE-CHANNEL (1,000 STARS, N11a–N54)",
         f"Jeffreys f95 EFF: {c54['COMBINED_ALLSKY_LSCX_1000STAR_EFF']['jeffreys_f95_pct']:.5f}%  (Raw: {c54['COMBINED_ALLSKY_LSCX_1000STAR_RAW']['jeffreys_f95_pct']:.5f}%)\n"
         f"6,120 ABACAD Scans  |  124,032 Clean Blocks  |  5,683.81 MHz Clean BW  |  k = 0",
         "#eff6ff", "#2563eb"),
        ("ALL-SKY SUB-MS REGIME (610 STARS, N35–N52)",
         f"Jeffreys f95 EFF: {c52['COMBINED_ALLSKY_SUBMS_610STAR_EFF']['jeffreys_f95_pct']:.5f}%  (Raw: {c52['COMBINED_ALLSKY_SUBMS_610STAR_RAW']['jeffreys_f95_pct']:.5f}%)\n"
         f"3,780 Scans  |  126.84B Raw Pixels  |  Full Sub-ms Closure  |  k = 0",
         "#ecfdf5", "#059669"),
        ("DUAL-REGIME EXOPLANET HOSTS (k = 0)",
         f"Fine-Channel (340 Hosts): {c54['COMBINED_ALLSKY_EXO_FINE_EFF']['jeffreys_f95_pct']:.5f}%  (< 0.60% Target Cleared!)\n"
         f"Sub-ms (296 Hosts): {c52['COMBINED_ALLSKY_SUBMS_EXO_296_EFF']['jeffreys_f95_pct']:.5f}%  (< 0.70% Reference)",
         "#f5f3ff", "#7c3aed"),
        ("ALL 4 GBT BANDS < 1.00% EFF (L, S, C, X @ k = 0)",
         f"L(226): {c54['COMBINED_ALLSKY_LBAND_EFF']['jeffreys_f95_pct']:.3f}%  |  S(362): {c54['COMBINED_ALLSKY_SBAND_EFF']['jeffreys_f95_pct']:.3f}%  |  "
         f"C(218): {c54['COMBINED_ALLSKY_CBAND_EFF']['jeffreys_f95_pct']:.3f}%  |  X(214): {c54['COMBINED_ALLSKY_XBAND_EFF']['jeffreys_f95_pct']:.3f}%\n"
         f"Combined C+X (432 Cadences): {c54['COMBINED_ALLSKY_CXBAND_EFF']['jeffreys_f95_pct']:.5f}%  (< 0.50%!)",
         "#fffbeb", "#d97706"),
    ]
    y_starts = [0.76, 0.52, 0.28, 0.04]
    for (title_txt, body_txt, bg, border), ys in zip(cards, y_starts):
        rect = plt.Rectangle((0.02, ys), 0.96, 0.20, facecolor=bg, edgecolor=border, linewidth=1.6, transform=ax2.transAxes)
        ax2.add_patch(rect)
        ax2.text(0.05, ys + 0.145, title_txt, transform=ax2.transAxes, fontsize=9.4, fontweight="bold", color="#0f172a")
        ax2.text(0.05, ys + 0.042, body_txt, transform=ax2.transAxes, fontsize=8.4, color="#1e293b", linespacing=1.45)

    fig.suptitle("Spor N54 Dual-Regime Synthesis: Narrowband 1,000-Star (0.199%) + Sub-ms 610-Star (0.323%) @ k = 0",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig6_n54_dual_regime_1000fine_610subms_synthesis.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main() -> int:
    stars = load_csv(RES / "N54_CADENCE_SUMMARY.csv")
    blocks = load_csv(RES / "N54_BLOCK_DIAGNOSTICS.csv")
    bench = load_csv(RES / "N54_SIGNAL_INJECTION_BENCHMARK.csv")
    top16_s2 = load_csv(RES / "N54_TOP16_SUBTHRESHOLD_TAILS.csv")
    top16_s3 = load_csv(RES / "N54_TOP16_FORENSIC_VETTING.csv")
    s2 = json.loads((RES / "N54_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N54_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n53_s3 = json.loads((ROOT / "analysis_workspace/work_n53_20261213_900star_sub0p22pct_lscx_exo_radio/results/N53_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n50_s3 = json.loads((ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio/results/N50_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n47_s3 = json.loads((ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio/results/N47_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n52_s3 = json.loads((ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics/results/N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    outs = [
        make_fig1(stars, s3, n53_s3),
        make_fig2_benchmark(bench, s2),
        make_fig3_diagnostics(blocks, top16_s3, s2),
        make_fig4_waterfalls(top16_s2),
        make_fig5_trajectory(s3, n53_s3, n50_s3, n47_s3),
        make_fig6_synthesis(s3, n52_s3),
    ]
    for p in outs:
        print(f"Wrote {p.name}: {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
