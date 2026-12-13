#!/usr/bin/env python3
"""Spor N50 publication figure generator (6 x 300-DPI PNGs)."""

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS50 = ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio"
RES = WS50 / "results"
FIG = WS50 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

PRIOR_FINE_MANIFESTS = [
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
]

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "legend.fontsize": 8.4,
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
BAND_LABELS = {
    "GBT_C": "N50 GBT C-band (54)",
    "GBT_X": "N50 GBT X-band (44)",
    "GBT_S": "N50 GBT S-band (1)",
    "GBT_L": "N50 GBT L-band (1)",
}


def load_csv(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_prior_700_coords() -> tuple[list[float], list[float]]:
    seen = {}
    for mp in PRIOR_FINE_MANIFESTS:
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


def make_fig1(stars: list[dict], s3: dict, n47_s3: dict) -> Path:
    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.52, 1.0], wspace=0.22)

    ax = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax.set_facecolor("#f8fafc")
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.6)

    p_ra, p_dec = load_prior_700_coords()
    ax.scatter(p_ra, p_dec, s=16, c="#94a3b8", marker="o", alpha=0.45, label="Prior N11a–N47 Fine (700 stars)", zorder=2)

    for band in ["GBT_C", "GBT_X", "GBT_S", "GBT_L"]:
        sub = [r for r in stars if r["band_family"] == band]
        if not sub:
            continue
        ra_rad = np.deg2rad([((float(r["ra_deg"]) + 180.0) % 360.0) - 180.0 for r in sub])
        dec_rad = np.deg2rad([float(r["dec_deg"]) for r in sub])
        exo_flags = [r["is_exoplanet_host"] == "True" for r in sub]

        ra_exo = [ra_rad[i] for i in range(len(sub)) if exo_flags[i]]
        dec_exo = [dec_rad[i] for i in range(len(sub)) if exo_flags[i]]
        ra_non = [ra_rad[i] for i in range(len(sub)) if not exo_flags[i]]
        dec_non = [dec_rad[i] for i in range(len(sub)) if not exo_flags[i]]

        if ra_non:
            ax.scatter(ra_non, dec_non, s=46, c=BAND_COLORS[band], marker="o",
                       edgecolors="white", linewidths=0.7, alpha=0.9, label=BAND_LABELS[band], zorder=4)
        if ra_exo:
            ax.scatter(ra_exo, dec_exo, s=82, c=BAND_COLORS[band], marker="*",
                       edgecolors="#111827", linewidths=0.55, alpha=0.95,
                       label=(BAND_LABELS[band] if not ra_non else None), zorder=5)

    # Ring cross-regime N48+N50 stars
    xreg = [r for r in stars if r.get("is_crossregime_subms") == "True"]
    if xreg:
        xr_ra = np.deg2rad([((float(r["ra_deg"]) + 180.0) % 360.0) - 180.0 for r in xreg])
        xr_dec = np.deg2rad([float(r["dec_deg"]) for r in xreg])
        ax.scatter(xr_ra, xr_dec, s=140, facecolors="none", edgecolors="#dc2626", linewidths=1.3,
                   label="Cross-Regime Sub-ms+Fine (14)", zorder=6)

    lon_grid = np.linspace(-np.pi, np.pi, 200)
    ax.plot(lon_grid, np.full_like(lon_grid, np.deg2rad(-30.0)),
            color="#475569", linestyle=":", linewidth=1.2, label="GBT South Limit (-30 deg Dec)")

    ax.set_title("800-Star All-Sky Map (700 Prior + 100 N50; Stars = Exoplanets)", pad=14)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.26), ncol=2, frameon=True)

    # Panel B: Cumulative 800-star fine-channel cohort composition
    ax2 = fig.add_subplot(gs[0, 1])
    c47 = n47_s3["cohorts"]
    c50 = s3["cohorts"]
    cats = [
        "All-Sky L+S+C+X",
        "North GBT (Total)",
        "All-Sky S-Band",
        "Exoplanet Hosts",
        "Combined GBT C+X",
        "All-Sky L-Band",
        "GBT X-Band",
        "GBT C-Band",
        "South Parkes (S)",
    ]
    prior_vals = [
        c47["COMBINED_ALLSKY_LSCX_700STAR_EFF"]["n_raw"],
        c47["COMBINED_NORTH_GBT_EFF"]["n_raw"],
        c47["COMBINED_ALLSKY_SBAND_EFF"]["n_raw"],
        c47["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_raw"],
        c47["COMBINED_ALLSKY_CBAND_EFF"]["n_raw"] + c47["COMBINED_ALLSKY_XBAND_EFF"]["n_raw"],
        c47["COMBINED_ALLSKY_LBAND_EFF"]["n_raw"],
        c47["COMBINED_ALLSKY_XBAND_EFF"]["n_raw"],
        c47["COMBINED_ALLSKY_CBAND_EFF"]["n_raw"],
        c47["COMBINED_SOUTH_PARKES_EFF"]["n_raw"],
    ]
    tot_vals = [
        c50["COMBINED_ALLSKY_LSCX_800STAR_EFF"]["n_raw"],
        c50["COMBINED_NORTH_GBT_EFF"]["n_raw"],
        c50["COMBINED_ALLSKY_SBAND_EFF"]["n_raw"],
        c50["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_raw"],
        c50["COMBINED_ALLSKY_CXBAND_EFF"]["n_raw"],
        c50["COMBINED_ALLSKY_LBAND_EFF"]["n_raw"],
        c50["COMBINED_ALLSKY_XBAND_EFF"]["n_raw"],
        c50["COMBINED_ALLSKY_CBAND_EFF"]["n_raw"],
        c50["COMBINED_SOUTH_PARKES_EFF"]["n_raw"],
    ]
    add_vals = [t - p for p, t in zip(prior_vals, tot_vals)]

    y_pos = np.arange(len(cats))
    ax2.barh(y_pos, prior_vals, height=0.62, color="#94a3b8", label="Prior N11a–N47 (700 stars)")
    ax2.barh(y_pos, add_vals, left=prior_vals, height=0.62, color="#0284c7", label="Spor N50 Added (+100 stars)")
    for i, (a, tot) in enumerate(zip(add_vals, tot_vals)):
        ax2.text(tot + 12, i, f"{tot} (+{a})", va="center", ha="left", fontsize=8.8, fontweight="bold", color="#0f172a")

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(cats)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 960)
    ax2.set_xlabel("Cumulative Fine-Channel Cadences (2.794 Hz)")
    ax2.set_title("Cumulative 800-Star Archive Expansion")
    ax2.grid(axis="x", linestyle="--", alpha=0.5)
    ax2.legend(loc="lower right", frameon=True)

    fig.suptitle("Spor N50: All-Sky Fine-Channel Radio Expansion from 700 to 800 Beam-Independent Stars",
                 fontsize=13.2, fontweight="bold", y=0.97)
    fig.subplots_adjust(top=0.87, bottom=0.20, left=0.04, right=0.97)
    out = FIG / "fig1_n50_800star_allsky_map.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig2(s3: dict, n47_s3: dict, n44_s3: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.9))
    c44 = n44_s3["cohorts"]
    c47 = n47_s3["cohorts"]
    c50 = s3["cohorts"]

    # Panel A: All-Sky & Exoplanet progression N44 -> N47 -> N50
    x_labels = [
        "All-Sky\n600\n(N44 EFF)",
        "All-Sky\n700\n(N47 EFF)",
        "All-Sky\n800\n(N50 EFF)",
        "All-Sky\n800\n(N50 Raw)",
        "Exoplanets\n164\n(N44 EFF)",
        "Exoplanets\n208\n(N47 EFF)",
        "Exoplanets\n254\n(N50 EFF)",
    ]
    vals = [
        c44["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["jeffreys_f95_pct"],
        c47["COMBINED_ALLSKY_LSCX_700STAR_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_LSCX_800STAR_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_LSCX_800STAR_RAW"]["jeffreys_f95_pct"],
        c44["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c47["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
    ]
    cols = ["#94a3b8", "#38bdf8", "#059669", "#047857", "#cbd5e1", "#60a5fa", "#2563eb"]
    x = np.arange(len(x_labels))
    ax1.bar(x, vals, width=0.58, color=cols, edgecolor="#0f172a", linewidth=0.8)
    for i, v in enumerate(vals):
        ax1.text(i, v + 0.025, f"{v:.3f}%", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#0f172a")

    ax1.axhline(0.25, color="#059669", linestyle="--", linewidth=1.2, label="All-Sky Sub-0.25% Milestone (0.2492%)")
    ax1.axhline(0.80, color="#2563eb", linestyle=":", linewidth=1.4, label="Exoplanet Sub-0.80% Milestone (0.7760%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(x_labels, fontsize=8.3)
    ax1.set_ylim(0, 1.48)
    ax1.set_ylabel("95% Jeffreys Upper Limit f95 (%) @ k = 0")
    ax1.set_title("Sub-0.25% All-Sky & Sub-0.80% Exoplanet Milestones")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", frameon=True)

    # Panel B: Band & Hemisphere progression N47 -> N50
    import math
    def _j95(n_eff: float) -> float:
        def _bcf(x: float, a: float, b: float) -> float:
            qab, qap, qam = a + b, a + 1.0, a - 1.0
            c, d = 1.0, 1.0 / max(1e-30, 1.0 - qab * x / qap)
            h = d
            for m in range(1, 250):
                m2 = 2 * m
                for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
                    d = 1.0 / max(1e-30, 1.0 + aa * d)
                    c = max(1e-30, 1.0 + aa / c)
                    h *= d * c
            return h
        def _bcdf(x: float, a: float, b: float) -> float:
            if x <= 0.0: return 0.0
            if x >= 1.0: return 1.0
            bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
            return (bt * _bcf(x, a, b) / a) if x < (a + 1.0) / (a + b + 2.0) else (1.0 - bt * _bcf(1.0 - x, b, a) / b)
        lo, hi = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if _bcdf(mid, 0.5, max(n_eff + 0.5, 0.5)) < 0.95: lo = mid
            else: hi = mid
        return 100.0 * 0.5 * (lo + hi)

    cx47_f95 = _j95(float(c47["COMBINED_ALLSKY_CBAND_EFF"]["n_eff"]) + float(c47["COMBINED_ALLSKY_XBAND_EFF"]["n_eff"]))
    band_items = [
        ("GBT C-Band\n(61 -> 115)", c47["COMBINED_ALLSKY_CBAND_EFF"]["jeffreys_f95_pct"], c50["COMBINED_ALLSKY_CBAND_EFF"]["jeffreys_f95_pct"], "#2563eb"),
        ("GBT X-Band\n(73 -> 117)", c47["COMBINED_ALLSKY_XBAND_EFF"]["jeffreys_f95_pct"], c50["COMBINED_ALLSKY_XBAND_EFF"]["jeffreys_f95_pct"], "#059669"),
        ("Combined C+X\n(134 -> 232)", cx47_f95, c50["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"], "#0284c7"),
        ("South Parkes\n(111 unch.)", c47["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"], c50["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"], "#d97706"),
        ("L-Band\n(225 -> 226)", c47["COMBINED_ALLSKY_LBAND_EFF"]["jeffreys_f95_pct"], c50["COMBINED_ALLSKY_LBAND_EFF"]["jeffreys_f95_pct"], "#64748b"),
        ("S-Band\n(361 -> 362)", c47["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"], c50["COMBINED_ALLSKY_SBAND_EFF"]["jeffreys_f95_pct"], "#7c3aed"),
        ("North GBT\n(589 -> 689)", c47["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"], c50["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"], "#0f766e"),
    ]
    xb = np.arange(len(band_items))
    v_b = [b[1] for b in band_items]
    v_a = [b[2] for b in band_items]
    ax2.bar(xb - 0.21, v_b, width=0.38, color="#cbd5e1", edgecolor="#475569", label="After N47 (700-star baseline)")
    ax2.bar(xb + 0.21, v_a, width=0.38, color=[b[3] for b in band_items], edgecolor="#0f172a", label="After N50 (800-star census)")
    for i, (vb, va) in enumerate(zip(v_b, v_a)):
        ax2.text(xb[i] - 0.22, vb + 0.06, f"{vb:.2f}%", ha="center", va="bottom", fontsize=7.0, color="#475569")
        y_off_a = va + 0.17 if abs(vb - va) < 0.08 else va + 0.06
        ax2.text(xb[i] + 0.22, y_off_a, f"{va:.2f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#0f172a")

    ax2.axhline(2.00, color="#64748b", linestyle="--", linewidth=1.0, label="2.00% Individual C/X Target (Both < 1.71%)")
    ax2.axhline(1.00, color="#0284c7", linestyle=":", linewidth=1.2, label="1.00% Combined C+X Target (0.847%)")
    ax2.set_xticks(xb)
    ax2.set_xticklabels([b[0] for b in band_items], fontsize=8.0)
    ax2.set_ylim(0, 3.85)
    ax2.set_ylabel("95% Jeffreys Upper Limit f95 (%)")
    ax2.set_title("C-Band, X-Band & Combined C+X Sub-1% Compression")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)
    ax2.legend(loc="upper right", fontsize=8.0, frameon=True)

    fig.suptitle("Spor N50 Prevalence Bounds: All-Sky 0.2492% | Exoplanets 0.7760% | C+X 0.8473% (k = 0)",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig2_n50_sub0p25_prevalence_evolution.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig3(bench: list[dict], s2: dict) -> Path:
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
    n50_vals = [pm[m[0]]["n50_recall_pct"] for m in morphs]
    cls_vals = [pm[m[0]]["classical_1bin_pct"] for m in morphs]

    ax1.bar(x - 0.19, n50_vals, width=0.36, color=["#059669"] * 4 + ["#dc2626"],
            edgecolor="#0f172a", linewidth=0.7, label="N50 4-Channel Blind-Spot v3")
    ax1.bar(x + 0.19, cls_vals, width=0.36, color="#cbd5e1",
            edgecolor="#475569", linewidth=0.7, label="Classical 1-Bin Threshold (0.00%)")
    for i, v in enumerate(n50_vals):
        ax1.text(x[i] - 0.19, v + 1.8, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0f172a")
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

    fig.suptitle(f"Spor N50 Empirical Calibration: {mean_rec:.2f}% Recall, 0.00% Null FPR, 0.00% Classical 1-Bin",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig3_n50_4ch_calibration_matrix.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig4(blocks: list[dict], stars: list[dict], top16: list[dict]) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.9))

    bands = ["GBT_C", "GBT_X", "GBT_S", "GBT_L"]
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
        ax1.text(i, min(mx * 1.15, 2.2), f"n={len(d)}\nmed={med:.4f}%\nmax={mx:.2f}%",
                 ha="center", va="bottom", fontsize=7.8, color="#0f172a")

    ax1.set_yscale("log")
    ax1.set_ylim(0.004, 7.0)
    ax1.set_xticks(np.arange(len(bands)))
    ax1.set_xticklabels([f"{bd}\n({cnt} blocks)" for bd, cnt in zip(bands, b_counts)], fontsize=9.0)
    ax1.set_ylabel("Block-Level 5-sigma RFI Occupancy (%, log)")
    ax1.set_title("Empirical RFI Occupancy Across All 12,800 Clean Blocks")
    ax1.grid(axis="y", which="both", linestyle="--", alpha=0.45)

    # Panel B: Top-16 sub-threshold tails ON vs OFF
    t_on = [float(r["snr_on_2nd"]) for r in top16]
    t_off = [float(r["snr_off_max"]) for r in top16]
    cols_t = ["#dc2626" if r["channel"] == "G4" else "#0284c7" for r in top16]

    ax2.scatter(t_off, t_on, s=82, c=cols_t, edgecolors="#0f172a", linewidths=0.75, alpha=0.92, zorder=4)
    ax2.scatter([], [], s=82, c="#0284c7", edgecolors="#0f172a", label="G3/G1 Sub-Gate Noise Tails (#2-#16)")
    ax2.scatter([], [], s=82, c="#dc2626", edgecolors="#0f172a", label="#1 TIC98796344 G4 Persistent RFI (OFF-Vetoed)")

    lim = max(max(t_off), max(t_on)) * 1.12
    xs = np.linspace(0, lim, 200)
    ax2.plot(xs, xs, color="#64748b", linestyle=":", linewidth=1.2, label="1:1 Diagonal (ON = OFF)")
    ax2.axhline(14.0, color="#059669", linestyle="--", linewidth=1.2, label="G1/G2/G3 Stage-2 Gate (14.0 sigma)")
    ax2.axvline(6.0, color="#dc2626", linestyle="-.", linewidth=1.1, label="G4 OFF-Veto Threshold (6.0 sigma)")

    ann_map = {
        0: (-115, 14, "#991b1b"),
        1: (-52, 26, "#0f172a"),
        2: (22, -22, "#0f172a"),
        5: (14, -14, "#0f172a"),
    }
    for idx, (ox, oy, col_txt) in ann_map.items():
        if idx < len(top16):
            r = top16[idx]
            ax2.annotate(f"#{r['rank']} {r['star']} ({r['channel']})",
                         xy=(float(r["snr_off_max"]), float(r["snr_on_2nd"])),
                         xytext=(ox, oy), textcoords="offset points",
                         fontsize=7.8, fontweight="bold", color=col_txt,
                         bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="#cbd5e1", alpha=0.9),
                         arrowprops=dict(arrowstyle="-", color="#64748b", lw=0.75))

    ax2.set_xlim(0, lim)
    ax2.set_ylim(0, 15.6)
    ax2.set_xlabel("Max Simultaneous OFF Scan SNR (sigma)")
    ax2.set_ylabel("Stage-2 ON 2nd-Lowest SNR (sigma)")
    ax2.set_title("Stage-2 Zero Triggers & Top-16 Sub-Threshold Tails Audit")
    ax2.grid(True, linestyle="--", alpha=0.45)
    ax2.legend(loc="upper left", fontsize=7.9, frameon=True)

    fig.suptitle("Spor N50 Spectral Cleanliness: 0 Stage-2 Triggers Across 12,800 Blocks (585.84 MHz Clean BW)",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig4_n50_stage2_trigger_distribution_and_tails.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig5(top16_stage2: list[dict], top16_s3: list[dict]) -> Path:
    npz = np.load(RES / "N50_CANDIDATE_WATERFALLS.npz")
    fig = plt.figure(figsize=(14.8, 7.6))
    gs = fig.add_gridspec(2, 2, hspace=0.36, wspace=0.20)

    # Top 4 Stage-2 tail dynamic cutouts stacked across all 6 scans [A1, B1, A2, C1, A3, D1]
    scan_roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    for pi in range(4):
        ax = fig.add_subplot(gs[pi // 2, pi % 2])
        tl = top16_stage2[pi]
        tl_s3 = top16_s3[pi]
        arr = npz[tl["cutout_key"]]  # shape (6, n_t, 256)
        # Concatenate 6 scans vertically with thin 1-row separator
        n_s, n_t, n_f = arr.shape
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
            fontsize=9.8,
        )
        cbar = fig.colorbar(im, ax=ax, fraction=0.042, pad=0.02)
        cbar.set_label("Normalized Z", fontsize=8.0)

    fig.suptitle("Spor N50 Dynamic Waterfall Verification: Top-4 Cadence Tails Across All 6 ABACAD Scans (Triggers = 0)",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.subplots_adjust(top=0.88, bottom=0.08, left=0.07, right=0.96)
    out = FIG / "fig5_n50_stage3_forensic_waterfalls.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def make_fig6(s3_n50: dict, s3_n49: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 6.0))
    c50 = s3_n50["cohorts"]
    c49 = s3_n49["cohorts"]

    # Panel A: Dual-Regime Unified Radio-SETI Upper Bounds (Fine 800 vs Sub-ms 500)
    cats = [
        "All-Sky\nCensus\n(800 / 500)",
        "North GBT\nTotal\n(689 / 392)",
        "Exoplanet\nHosts\n(254 / 241)",
        "High-Freq\nGBT C+X\n(232 / 89)",
        "South\nParkes\n(111 / 108)",
    ]
    fine_v = [
        c50["COMBINED_ALLSKY_LSCX_800STAR_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"],
    ]
    subms_v = [
        c49["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_NORTH_GBT_392_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_CXBAND_SUBMS_89_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"],
    ]

    x = np.arange(len(cats))
    ax1.bar(x - 0.19, fine_v, width=0.36, color="#0284c7", edgecolor="#0f172a", label="Fine-Channel 2.794 Hz (800 Stars, N50)")
    ax1.bar(x + 0.19, subms_v, width=0.36, color="#059669", edgecolor="#0f172a", label="Sub-ms 349.5 us (500 Stars, N49)")

    for i, (fv, sv) in enumerate(zip(fine_v, subms_v)):
        ax1.text(x[i] - 0.19, fv + 0.05, f"{fv:.3f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0c4a6e")
        ax1.text(x[i] + 0.19, sv + 0.05, f"{sv:.3f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#064e3b")

    ax1.axhline(1.00, color="#475569", linestyle="--", linewidth=1.1, label="1.00% Threshold (Both Exoplanet Regimes < 0.82%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontsize=8.1)
    ax1.set_ylim(0, 2.65)
    ax1.set_ylabel("95% Jeffreys Upper Limit f95 (%) @ k = 0")
    ax1.set_title("Dual-Regime Radio Closure (800 Fine + 500 Sub-ms = 1,300 Cadences)")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", fontsize=8.0, frameon=True)

    # Panel B: Executive Scorecard & Coverage Summary
    ax2.axis("off")
    ax2.set_title("Spor N50 + Cumulative Dual-Regime Scorecard (100% RAM-Only, k = 0)", loc="left")

    cards = [
        ("ALL-SKY FINE-CHANNEL (800 STARS, N11a–N50)",
         f"Jeffreys f95 EFF: {c50['COMBINED_ALLSKY_LSCX_800STAR_EFF']['jeffreys_f95_pct']:.5f}%  (Raw: {c50['COMBINED_ALLSKY_LSCX_800STAR_RAW']['jeffreys_f95_pct']:.5f}%)\n"
         f"4,920 ABACAD Scans  |  98,496 Clean Blocks  |  4,515.06 MHz Clean BW  |  k = 0",
         "#eff6ff", "#2563eb"),
        ("ALL-SKY SUB-MS REGIME (500 STARS, N35–N49)",
         f"Jeffreys f95 EFF: {c49['COMBINED_ALLSKY_SUBMS_500STAR_EFF']['jeffreys_f95_pct']:.5f}%  (Raw: {c49['COMBINED_ALLSKY_SUBMS_500STAR_RAW']['jeffreys_f95_pct']:.5f}%)\n"
         f"3,120 Scans  |  104.69B Raw Pixels  |  Full Parkes _time.h5 Exhausted  |  k = 0",
         "#ecfdf5", "#059669"),
        ("DUAL-REGIME EXOPLANET HOSTS (k = 0)",
         f"Fine-Channel (254 Hosts): {c50['COMBINED_ALLSKY_EXO_FINE_EFF']['jeffreys_f95_pct']:.5f}%  (< 0.80% Target Cleared)\n"
         f"Sub-ms (241 Hosts): {c49['COMBINED_ALLSKY_SUBMS_EXO_241_EFF']['jeffreys_f95_pct']:.5f}%  |  14 Cross-Regime N48+N50 Dual-Probed Stars",
         "#f5f3ff", "#7c3aed"),
        ("HIGH-FREQ GBT C & X EXPANSION (FINE-CHANNEL, k = 0)",
         f"C-Band (115): {c50['COMBINED_ALLSKY_CBAND_EFF']['jeffreys_f95_pct']:.5f}%  |  X-Band (117): {c50['COMBINED_ALLSKY_XBAND_EFF']['jeffreys_f95_pct']:.5f}%\n"
         f"Combined C+X (232 Cadences): {c50['COMBINED_ALLSKY_CXBAND_EFF']['jeffreys_f95_pct']:.5f}%  (< 0.85%)",
         "#fffbeb", "#d97706"),
    ]
    y_starts = [0.76, 0.52, 0.28, 0.04]
    for (title_txt, body_txt, bg, border), ys in zip(cards, y_starts):
        rect = plt.Rectangle((0.02, ys), 0.96, 0.20, facecolor=bg, edgecolor=border, linewidth=1.6, transform=ax2.transAxes)
        ax2.add_patch(rect)
        ax2.text(0.05, ys + 0.145, title_txt, transform=ax2.transAxes, fontsize=9.6, fontweight="bold", color="#0f172a")
        ax2.text(0.05, ys + 0.045, body_txt, transform=ax2.transAxes, fontsize=8.7, color="#1e293b", linespacing=1.45)

    fig.suptitle("Spor N50 Dual-Regime Synthesis: Narrowband 800-Star (< 0.25%) + Sub-ms 500-Star (< 0.40%) @ k = 0",
                 fontsize=13.0, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = FIG / "fig6_n50_dual_regime_summary_dashboard.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main() -> int:
    stars = load_csv(RES / "N50_CADENCE_SUMMARY.csv")
    blocks = load_csv(RES / "N50_BLOCK_DIAGNOSTICS.csv")
    bench = load_csv(RES / "N50_SIGNAL_INJECTION_BENCHMARK.csv")
    top16_s2 = load_csv(RES / "N50_TOP16_SUBTHRESHOLD_TAILS.csv")
    top16_s3 = load_csv(RES / "N50_TOP16_FORENSIC_VETTING.csv")
    s2 = json.loads((RES / "N50_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N50_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n47_s3 = json.loads((ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio/results/N47_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n44_s3 = json.loads((ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics/results/N44_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n49_s3 = json.loads((ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    outs = [
        make_fig1(stars, s3, n47_s3),
        make_fig2(s3, n47_s3, n44_s3),
        make_fig3(bench, s2),
        make_fig4(blocks, stars, top16_s3),
        make_fig5(top16_s2, top16_s3),
        make_fig6(s3, n49_s3),
    ]
    for p in outs:
        print(f"Wrote {p.name}: {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
