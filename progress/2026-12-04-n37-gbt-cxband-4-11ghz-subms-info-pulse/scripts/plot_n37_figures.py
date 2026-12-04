#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N37
(GBT C/X-Band 4-11 GHz Sub-ms SETI & 276-Star All-Sky L+S+C+X Closure).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS37 = ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse"
RES37 = WS37 / "results"
FIG37 = WS37 / "figures"
FIG37.mkdir(parents=True, exist_ok=True)

N23_CAT_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
N27_CAT_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv"
N29_CAT_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv"
N32_CAT_PATH = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv"
N33_CAT_PATH = ROOT / "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_50STAR_DR4_SUBMS_CATALOG.csv"
N35_CAT_PATH = ROOT / "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/results/N35_50STAR_DR4_SUBMS_CATALOG.csv"

N23_S3_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_STAGE3_SUMMARY.json"
N27_S3_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_STAGE3_SUMMARY.json"
N29_S3_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_STAGE3_SUMMARY.json"
N32_S3_PATH = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_STAGE3_SUMMARY.json"
N33_S3_PATH = ROOT / "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_STAGE3_SUMMARY.json"
N35_S3_PATH = ROOT / "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/results/N35_STAGE3_SUMMARY.json"
N36_S3_PATH = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/results/N36_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.8,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.2,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _save(fig: plt.Figure, name: str) -> None:
    out = FIG37 / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)


def fig1_benchmark(subms: dict, trials: list[dict[str, str]]) -> None:
    bench = subms["benchmark"]
    chans = [
        ("P1_PERIODIC_BEACON_FFT", "P1 Periodic\nFFT Beacon", "#1f77b4"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2 Dispersed/\nAnti-Dispersed", "#2ca02c"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3 Sub-Band\nDigital Packet", "#9467bd"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4 Non-Periodic\nCoded PPM", "#d62728"),
    ]
    labels = [c[1] for c in chans] + ["NULL_NOISE\n(400 trials)"]
    n37_vals = [float(bench[c[0]]["recall_own_pct"]) for c in chans] + [float(bench["NULL_NOISE_FPR"]["fpr_pct"])]
    cl_vals = [float(bench[c[0]]["classical_18s_recall_pct"]) for c in chans] + [float(bench["NULL_NOISE_FPR"]["classical_fpr_pct"])]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 6.0), gridspec_kw={"width_ratios": [1.28, 1.0]})

    x = np.arange(len(labels))
    w = 0.36
    cols = [c[2] for c in chans] + ["#4a5568"]
    bars1 = ax1.bar(x - w / 2, n37_vals, w, color=cols, edgecolor="black", linewidth=0.65, label="Spor N37 C/X Sub-ms Pipeline (dt = 349.5 us)")
    bars2 = ax1.bar(x + w / 2, cl_vals, w, color="#cbd5e1", edgecolor="#475569", hatch="//", linewidth=0.65, label="Classical 18.25s Time-Collapsed Baseline")

    for i, b in enumerate(bars1):
        v = b.get_height()
        txt = f"{v:.2f}%" if i < 4 else f"N37:\n{v:.2f}%"
        ax1.text(b.get_x() + b.get_width() / 2, v + 2.0, txt, ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#0f172a")
    for i, b in enumerate(bars2):
        txt = "0.0%" if i < 4 else "Cl:\n0.0%"
        ax1.text(b.get_x() + b.get_width() / 2, 2.0, txt, ha="center", va="bottom", fontsize=7.6, color="#475569")

    ax1.axhline(94.0, color="#0d9488", linestyle="--", linewidth=1.1, alpha=0.8, label="94% Benchmark Target")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 130)
    ax1.set_ylabel("Recall / False-Positive Rate (%)")
    ax1.set_title("A. Stratified 2,000-Trial Benchmark vs. Classical 18s (All C+X Scans)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.96)

    bands = [
        ("GBT_C", "GBT C-Band (CH3OH 6.67 GHz OFF)", "#d97706"),
        ("GBT_X", "GBT X-Band (ITU RAS 10.65 GHz OFF)", "#1f77b4"),
    ]
    ch_short = ["P1", "P2", "P3", "P4"]
    xb = np.arange(4)
    wb = 0.34
    for bi, (bk, blbl, bcol) in enumerate(bands):
        rec_b = []
        for ck, _, _ in chans:
            sub_t = [t for t in trials if t["suite"] == ck and t["band_family"] == bk]
            hit = sum(1 for t in sub_t if str(t["detected_own"]) in ("1", "true", "True"))
            rec_b.append(100.0 * hit / max(1, len(sub_t)))
        bs = ax2.bar(xb + (bi - 0.5) * wb, rec_b, wb, color=bcol, edgecolor="black", linewidth=0.55, label=blbl)
        for b in bs:
            v = b.get_height()
            ax2.text(b.get_x() + b.get_width() / 2, v + 0.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold")

    ax2.set_xticks(xb)
    ax2.set_xticklabels(ch_short)
    ax2.set_ylim(88, 105)
    ax2.set_ylabel("Own-Channel Injection Recall (%)")
    ax2.set_title(f"B. C-Band vs. X-Band Sub-ms Sensitivity (Mean = {bench['mean_signal_recall_pct']:.2f}%)")
    ax2.legend(loc="lower right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N37 GBT C/X-Band (4-11 GHz) Sub-Millisecond Calibration & Null Benchmark (2,000 Trials)", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n37_01_cxband_subms_4ch_benchmark.png")


def fig2_on_off(cad_rows: list[dict[str, str]], vet_rows: list[dict[str, str]]) -> None:
    vet_map = {(v["cadence_key"], v["channel"]): v["verdict"] for v in vet_rows if v["row_type"] == "STAGE2_TRIGGER"}

    panels = [
        ("P1_PERIODIC_BEACON_FFT", "p1_on_2nd", "p1_off_max", 7.0, 14.0, "P1 Periodic FFT (2nd ON vs OFF max)"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_on_max", "p2_off_max", 8.4, 9.5, "P2 Dispersed/Anti-Dispersed Pulse (ON vs OFF max)"),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_on_max", "p3_off_max", 8.8, 9.5, "P3 Sub-Band Digital Packet (ON vs OFF max)"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_on_2nd", "p4_off_max", 6.5, 9.0, "P4 Coded PPM Train (2nd ON vs OFF max)"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(14.4, 10.0))
    axes_flat = axes.ravel()

    for ax, (ch, on_col, off_col, gate, ax_lim, title) in zip(axes_flat, panels):
        g_vals = np.linspace(0.0, ax_lim, 50)
        ax.plot(g_vals, g_vals, linestyle="--", color="#64748b", linewidth=1.0, alpha=0.75, label="ON = OFF")
        ax.plot(g_vals, 1.30 * g_vals, linestyle=":", color="#0f766e", linewidth=1.0, alpha=0.75, label="ON = 1.3x OFF")
        ax.axhline(gate, color="#dc2626", linestyle="-.", linewidth=1.2, alpha=0.82, label=f"Stage 2 Gate ({gate:.1f} sigma)")

        non_trig = [r for r in cad_rows if (r["cadence_key"], ch) not in vet_map]
        trigs = [r for r in cad_rows if (r["cadence_key"], ch) in vet_map]

        for band, col, mk, sz, lbl in [
            ("GBT_C", "#d97706", "s", 46, "GBT C-Band (CH3OH 6.67 GHz)"),
            ("GBT_X", "#1f77b4", "o", 44, "GBT X-Band (RAS 10.65 GHz)"),
        ]:
            sub = [r for r in non_trig if r["band_family"] == band]
            if not sub:
                continue
            xs = [max(0.0, float(r[off_col])) for r in sub]
            ys = [max(0.0, float(r[on_col])) for r in sub]
            ax.scatter(xs, ys, s=sz, c=col, marker=mk, alpha=0.82, edgecolor="black", linewidth=0.45, label=lbl, zorder=4)

        for r in trigs:
            x0, y0 = float(r[off_col]), float(r[on_col])
            ax.scatter([x0], [y0], s=180, c="#dc2626", marker="*", edgecolor="black", linewidth=0.75,
                       label="Trigger: TIC281731203 (ZDM-HP Ringing)", zorder=6)
            ax.annotate("TIC281731203 (GBT_C)\nf0=2.794 Hz DM=0 HP Ring", (x0, y0), xytext=(8.2, 8.7), textcoords="data",
                        fontsize=7.8, fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.16", fc="#fef2f2", ec="#dc2626", alpha=0.94),
                        arrowprops=dict(arrowstyle="->", color="#dc2626", lw=0.85), zorder=7)

        # Label top non-trigger point clearly when quiet
        top_nt = sorted(non_trig, key=lambda r: -float(r[on_col]))[:1]
        for pt in top_nt:
            x0, y0 = float(pt[off_col]), float(pt[on_col])
            ox = -115 if ch == "P1_PERIODIC_BEACON_FFT" else (-95 if x0 > ax_lim * 0.55 else 12)
            oy = -28 if ch == "P1_PERIODIC_BEACON_FFT" else (-16 if y0 > ax_lim * 0.75 else 10)
            ax.annotate(f"{pt['star']}\n({pt['band_family']})", (x0, y0), xytext=(ox, oy), textcoords="offset points",
                        fontsize=7.3, fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="#475569", alpha=0.88),
                        arrowprops=dict(arrowstyle="-", color="#475569", lw=0.6), zorder=5)

        ax.set_xlim(0.0, ax_lim)
        ax.set_ylim(0.0, ax_lim)
        ax.set_xlabel("OFF-Scan Max Score (sigma)")
        ax.set_ylabel("ON-Scan Gate Score (sigma)")
        ax.set_title(title)
        leg_loc = "upper left" if ch == "P1_PERIODIC_BEACON_FFT" else "upper right"
        ax.legend(loc=leg_loc, fontsize=7.4, frameon=True, framealpha=0.94)

    fig.suptitle("Spor N37 ON vs. OFF Sub-Millisecond Space Across 46 C/X Cadences (1 Trigger, 0 Unresolved ETI)", fontsize=12.8, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n37_02_on_off_diagnostic_4ch.png")


def fig3_sky_and_bands(cad_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    prior_250 = (load_csv(N23_CAT_PATH) + load_csv(N27_CAT_PATH) + load_csv(N29_CAT_PATH) +
                 load_csv(N32_CAT_PATH) + load_csv(N33_CAT_PATH) + load_csv(N35_CAT_PATH))

    by_st: dict[str, dict] = {}
    for r in cad_rows:
        st = r["star"]
        ent = by_st.setdefault(st, {"star": st, "ra": float(r["ra_deg"]), "dec": float(r["dec_deg"]),
                                    "dist": float(r["dist_pc"]), "bands": set()})
        ent["bands"].add(r["band_family"])
    dual = [v for v in by_st.values() if len(v["bands"]) == 2]
    x_only = [v for v in by_st.values() if v["bands"] == {"GBT_X"}]
    c_only = [v for v in by_st.values() if v["bands"] == {"GBT_C"}]

    fig = plt.figure(figsize=(14.8, 10.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.55, 1.0], hspace=0.50, wspace=0.22)

    ax_sky = fig.add_subplot(gs[0, :], projection="aitoff")
    ax_sky.grid(True, alpha=0.35)
    xp, yp = to_aitoff(np.array([float(r["ra_deg"]) for r in prior_250]), np.array([float(r["dec_deg"]) for r in prior_250]))
    ax_sky.scatter(xp, yp, s=28, c="#94a3b8", marker="o", alpha=0.58, edgecolor="#334155", linewidth=0.35,
                   label="Prior N23-N35 L+S Sub-ms Baseline (250 stars: 175 GBT + 75 Parkes)", zorder=2)

    for grp, lbl, col, mk, sz, zo in [
        (dual, "N37 Dual C+X TESS Exoplanet Hosts (20 stars, 6.67 + 10.65 GHz)", "#dc2626", "*", 175, 6),
        (x_only, f"N37 X-Band Only TESS Hosts ({len(x_only)} stars)", "#1f77b4", "o", 82, 5),
        (c_only, f"N37 C-Band Only TESS Host ({len(c_only)} star)", "#d97706", "s", 82, 5),
    ]:
        if grp:
            xg, yg = to_aitoff(np.array([g["ra"] for g in grp]), np.array([g["dec"] for g in grp]))
            ax_sky.scatter(xg, yg, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=zo)

    nearest4 = sorted(by_st.values(), key=lambda v: v["dist"])[:4]
    target_deg = [(-125.0, 22.0), (-58.0, 22.0), (125.0, 44.0), (118.0, -26.0)]
    for i, c in enumerate(nearest4):
        xc, yc = to_aitoff(np.array([c["ra"]]), np.array([c["dec"]]))
        tx, ty = to_aitoff(np.array([target_deg[i][0]]), np.array([target_deg[i][1]]))
        ax_sky.annotate(f"{c['star']} ({c['dist']:.1f}pc)", (xc[0], yc[0]), xytext=(tx[0], ty[0]), textcoords="data",
                        fontsize=7.6, fontweight="bold", ha="center", va="center",
                        bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="#991b1b", alpha=0.92),
                        arrowprops=dict(arrowstyle="-", color="#991b1b", lw=0.7), zorder=8)

    # Also annotate equatorial TIC281731203
    eq = by_st["TIC281731203"]
    xe, ye = to_aitoff(np.array([eq["ra"]]), np.array([eq["dec"]]))
    txe, tye = to_aitoff(np.array([150.0]), np.array([18.0]))
    ax_sky.annotate("TIC281731203 (215.9pc)\nP1 Trigger -> 0 ETI", (xe[0], ye[0]), xytext=(txe[0], tye[0]), textcoords="data",
                    fontsize=7.4, fontweight="bold", ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.14", fc="#fef2f2", ec="#dc2626", alpha=0.92),
                    arrowprops=dict(arrowstyle="->", color="#dc2626", lw=0.7), zorder=8)

    ax_sky.set_title("A. Complete 276-Star All-Sky L+S+C+X Sub-ms Census Footprint (201 GBT North + 75 Parkes South)", pad=20)
    ax_sky.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2, frameon=True, framealpha=0.96)

    # Panel B: Scattering Suppression (nu^-4) Across L -> S -> C -> X Sub-ms
    ax_b = fig.add_subplot(gs[1, 0])
    bands_freq = [
        ("GBT L-band\n1.42 GHz", 1.42, 1.0, "#1f77b4"),
        ("GBT/PKS S\n2.50 GHz", 2.50, (1.42 / 2.50) ** 4, "#16a34a"),
        ("N37 GBT C\n6.67 GHz", 6.6685, (1.42 / 6.6685) ** 4, "#d97706"),
        ("N37 GBT X\n10.65 GHz", 10.65, (1.42 / 10.65) ** 4, "#dc2626"),
    ]
    xb = np.arange(len(bands_freq))
    scat = [b[2] for b in bands_freq]
    bars = ax_b.bar(xb, scat, 0.54, color=[b[3] for b in bands_freq], edgecolor="black", linewidth=0.55)
    for b, bf in zip(bars, bands_freq):
        sup = 1.0 / bf[2]
        ax_b.text(b.get_x() + b.get_width() / 2, max(bf[2], 0.01) * 1.35, f"{sup:.0f}x\nquieter", ha="center", va="bottom", fontsize=7.9, fontweight="bold")
    ax_b.set_yscale("log")
    ax_b.set_ylim(1e-4, 3.5)
    ax_b.set_xticks(xb)
    ax_b.set_xticklabels([b[0] for b in bands_freq])
    ax_b.set_ylabel("Relative Scatter Broadening (tau_s / tau_1.4GHz)")
    ax_b.set_title("B. Interstellar Scatter-Broadening Suppression (nu^-4)")

    # Panel C: Band Architecture Across 276 Stars
    ax_c = fig.add_subplot(gs[1, 1])
    regs = [
        ("GBT L\n(N23-N35)", 98, "#1f77b4"),
        ("GBT S\n(N29-N35)", 77, "#0284c7"),
        ("Parkes S\n(N23-N35)", 75, "#16a34a"),
        ("N37 C\n6.67 GHz", 21, "#d97706"),
        ("N37 X\n10.65 GHz", 25, "#dc2626"),
    ]
    xr = np.arange(len(regs))
    bars_c = ax_c.bar(xr, [r[1] for r in regs], 0.56, color=[r[2] for r in regs], edgecolor="black", linewidth=0.55)
    for b, rg in zip(bars_c, regs):
        ax_c.text(b.get_x() + b.get_width() / 2, rg[1] + 2.0, str(rg[1]), ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax_c.set_xticks(xr)
    ax_c.set_xticklabels([r[0] for r in regs])
    ax_c.set_ylim(0, 118)
    ax_c.set_ylabel("Cadences Covered (Total = 296 on 276 Stars)")
    ax_c.set_title("C. All-Sky 1.1-11.1 GHz Sub-ms Frequency Coverage")

    fig.suptitle("Spor N37 Sky Footprint & Multi-Band Sub-Millisecond Expansion to 10.65 GHz (276 Distinct Stars)", fontsize=12.8, fontweight="bold", y=0.99)
    _save(fig, "fig_n37_03_276star_lscx_subms_sky_and_bands.png")


def fig4_prevalence(
    n23_s3: dict, n27_s3: dict, n29_s3: dict, n32_s3: dict,
    n33_s3: dict, n35_s3: dict, n36_s3: dict, n37_s3: dict,
) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.2, 6.6), gridspec_kw={"width_ratios": [1.14, 1.35]})

    steps = [
        ("N23\n(50)", float(n23_s3["cohorts"]["N23_ALL_50"]["jeffreys_f95_pct"]), float(n23_s3["cohorts"]["N23_ALL_50"]["n_eff"])),
        ("N27\n(75)", float(n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]["jeffreys_f95_pct"]), float(n27_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]["n_eff"])),
        ("N29\n(100)", float(n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["jeffreys_f95_pct"]), float(n29_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["n_eff"])),
        ("N32\n(150)", float(n32_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]["jeffreys_f95_pct"]), float(n32_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]["n_eff"])),
        ("N33\n(200)", float(n33_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_200STAR_EFF"]["jeffreys_f95_pct"]), float(n33_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_200STAR_EFF"]["n_eff"])),
        ("N35\n(250)", float(n35_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["jeffreys_f95_pct"]), float(n35_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["n_eff"])),
        ("N37\n(276)", float(n37_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_276STAR_EFF"]["jeffreys_f95_pct"]), float(n37_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_276STAR_EFF"]["n_eff"])),
    ]
    xs = np.arange(len(steps))
    vals = [s[1] for s in steps]
    cols_s = ["#64748b", "#2ca02c", "#1f77b4", "#ea580c", "#9333ea", "#d97706", "#dc2626"]
    bars = ax1.bar(xs, vals, 0.56, color=cols_s, edgecolor="black", linewidth=0.65)
    fine_431 = float(n36_s3["cohorts"]["COMBINED_ALLSKY_LSCX_431STAR_EFF"]["jeffreys_f95_pct"])
    ax1.axhline(0.72, color="#b91c1c", linestyle="--", linewidth=1.35, label="SUB-0.72% Achieved (0.710%)")
    ax1.axhline(fine_431, color="#0d9488", linestyle="-.", linewidth=1.2, label=f"Fine L+S+C+X 431-Star N36 ({fine_431:.3f}%)")
    for b, st in zip(bars, steps):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.08,
                 f"{st[1]:.3f}%\n(N_eff={st[2]:.0f})", ha="center", va="bottom", fontsize=7.4, fontweight="bold")
    ax1.set_xticks(xs)
    ax1.set_xticklabels([s[0] for s in steps])
    ax1.set_ylim(0, 4.75)
    ax1.set_ylabel("Jeffreys 95% Prevalence Upper Bound (%)")
    ax1.set_title("A. Dual-Regime Sub-ms Trajectory: N23 (50) -> N37 (276 Stars)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.95)

    coh = n37_s3["cohorts"]
    rows_show = [
        ("Combined All-Sky Raw (276)", "COMBINED_ALLSKY_SUBMS_276STAR_RAW", "#0f766e"),
        ("Combined All-Sky Eff (276)", "COMBINED_ALLSKY_SUBMS_276STAR_EFF", "#dc2626"),
        ("Clean <=80% RFI Eff (266)", "COMBINED_CLEAN_RFI_LE80_266STAR_EFF", "#0284c7"),
        ("Combined North GBT Eff (201)", "COMBINED_NORTH_GBT_201STAR_EFF", "#1f77b4"),
        ("All-Sky Sub-ms Exo Hosts (160)", "COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF", "#9333ea"),
        ("Combined South Parkes (75)", "COMBINED_SOUTH_PARKES_75STAR_EFF", "#16a34a"),
        ("N37 Unique C/X TESS (26)", "N37_ALL_CX_26STAR_EFF", "#ea580c"),
        ("N37 GBT X-Band 10.65 GHz (25)", "N37_GBT_X_25STAR_EFF", "#2563eb"),
        ("N37 GBT C-Band 6.67 GHz (21)", "N37_GBT_C_21STAR_EFF", "#d97706"),
        ("N37 Dual C+X Same Star (20)", "N37_DUAL_CX_20STAR_EFF", "#b45309"),
    ][::-1]
    y = np.arange(len(rows_show))
    jf_vals = [float(coh[k]["jeffreys_f95_pct"]) for _, k, _ in rows_show]
    uf_vals = [float(coh[k]["uniform_f95_pct"]) for _, k, _ in rows_show]
    cols = [c for _, _, c in rows_show]

    ax2.barh(y + 0.16, jf_vals, 0.30, color=cols, edgecolor="black", linewidth=0.5, label="Jeffreys 95% Bound")
    ax2.barh(y - 0.16, uf_vals, 0.30, color=cols, alpha=0.35, edgecolor="black", linewidth=0.5, hatch="//", label="Uniform 95% Bound")
    ax2.axvline(0.72, color="#b91c1c", linestyle="--", linewidth=1.2, label="0.72% / 1.00% Benchmarks")
    ax2.axvline(1.00, color="#1d4ed8", linestyle=":", linewidth=1.1)

    for yi, jv, uv in zip(y, jf_vals, uf_vals):
        ax2.text(max(jv, uv) + 0.25, yi, f"{jv:.3f}% (Unif {uv:.2f}%)", va="center", ha="left", fontsize=7.7, fontweight="bold")

    ax2.set_yticks(y)
    ax2.set_yticklabels([lbl for lbl, _, _ in rows_show])
    ax2.set_xlim(0, 18.8)
    ax2.set_xlabel("95% Credible Upper Limit f_95 (k = 0 Unresolved ETI) (%)")
    ax2.set_title("B. 1.1-11.1 GHz Sub-ms Bounds Across Hemisphere, Band & Exoplanets")
    ax2.legend(loc="upper right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N37 Dual-Regime Statistical Closure: 276 Stars Across 1.1-11.1 GHz (0.710% EFF / 0.693% RAW)", fontsize=12.6, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n37_04_276star_lscx_subms_prevalence.png")


def fig5_forensics_and_rfi(raw_for: list[dict], vet_rows: list[dict[str, str]], cad_rows: list[dict[str, str]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.2, 6.0), gridspec_kw={"width_ratios": [1.08, 1.0]})

    # Panel A: TIC281731203_GBT_C Live Raw Forensics (DM=0 Block-HP Ringing Proof)
    fo = raw_for[0]
    scans = fo["scans"]
    roles = [f"{s['role']}\n({s['on_off']})" for s in scans]
    xs = np.arange(len(roles))
    raw_z = [max(0.0, float(s["p1_z_at_2794_raw"])) for s in scans]
    zdm_z = [max(0.0, float(s["p1_z_at_2794_zdm"])) for s in scans]
    nohp_2794 = [float(s["nohp_p_2794hz"]) for s in scans]

    w = 0.28
    ax1.bar(xs - w / 2, raw_z, w, color="#dc2626", edgecolor="black", linewidth=0.55, label="P1 z@2.794 Hz (Pre-ZDM Sawtooth Ring)")
    ax1.bar(xs + w / 2, zdm_z, w, color="#0284c7", edgecolor="black", linewidth=0.55, label="P1 z@2.794 Hz (Post-Eatough ZDM)")
    ax1.axhline(7.0, color="#dc2626", ls="--", lw=1.1, label="P1 2/3 Gate (7.0 sigma)")
    for i, (rz, zz, npw) in enumerate(zip(raw_z, zdm_z, nohp_2794)):
        if i == 3:
            ax1.text(i, 1.8, f"0/64 b\nNO-HP\n{npw:.0f}x", ha="center", va="bottom", fontsize=6.9, fontweight="bold",
                     bbox=dict(boxstyle="round,pad=0.10", fc="#fef2f2", ec="#dc2626"))
        else:
            ax1.text(i - w / 2, rz + 0.3, f"{rz:.1f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
            ax1.text(i + w / 2, zz + 0.3, f"{zz:.1f}", ha="center", va="bottom", fontsize=7.3, fontweight="bold", color="#0369a1")
    ax1.annotate("Zero-DM collapses ON\n14.24 -> 1.66 (h1 8,178x)\n+ 4462 MHz identical!\nNO-HP B1=791 > A1=686",
                 xy=(0, 14.24), xytext=(1.55, 11.4), fontsize=7.5, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.18", fc="#fef2f2", ec="#dc2626"),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=0.9))
    ax1.set_xticks(xs)
    ax1.set_xticklabels(roles)
    ax1.set_ylim(0, 17.5)
    ax1.set_ylabel("P1 Z-Score at 2.794 Hz (sigma)")
    ax1.set_title("A. TIC281731203_GBT_C Stage 3: Block-HP Ringing on DM=0 Drift (0 ETI)")
    ax1.legend(loc="upper right", fontsize=7.4, frameon=True, framealpha=0.95)

    # Panel B: Top 16 Sub-Gate Tails Across P1..P4 (all safely below gates)
    tails = [r for r in vet_rows if r["row_type"] == "SUB_GATE_TAIL"]
    yt = np.arange(len(tails))[::-1]
    on_s = [float(r["on_score"]) for r in tails]
    off_s = [float(r["off_max_score"]) for r in tails]
    gates = [float(r["gate_threshold"]) for r in tails]
    lbls = [f"{r['star']} ({r['band_family'][-1]}, {r['channel'][:2]})" for r in tails]

    ax2.barh(yt + 0.17, on_s, 0.32, color="#2563eb", edgecolor="black", linewidth=0.45, label="ON Gate Score")
    ax2.barh(yt - 0.17, off_s, 0.32, color="#94a3b8", edgecolor="black", linewidth=0.45, label="OFF Counterpart Max")
    ax2.scatter(gates, yt, color="#dc2626", marker="|", s=140, linewidths=2.0, label="Channel Gate Threshold", zorder=5)
    for yi, os_v in zip(yt, on_s):
        ax2.text(os_v - 0.16, yi + 0.17, f"{os_v:.2f}", va="center", ha="right", fontsize=7.2, fontweight="bold", color="white")
    ax2.set_yticks(yt)
    ax2.set_yticklabels(lbls, fontsize=7.9)
    ax2.set_xlim(0, 10.6)
    ax2.set_xlabel("Sub-Gate Statistic Score (sigma)")
    ax2.set_title("B. Top 16 Sub-Gate Tails (P1-P4): All Safely Below Gates")
    ax2.legend(loc="lower right", fontsize=7.4, frameon=True, framealpha=0.95)

    fig.suptitle("Spor N37 Stage 3 Zero-Forced-Negatives Forensic Adjudication (1 Trigger + 16 Sub-Gate Tails -> 0 ETI)", fontsize=12.6, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n37_05_stage3_forensics_and_rfi.png")


def fig6_cutouts_and_eiso(cad_rows: list[dict[str, str]], cutouts: np.lib.npyio.NpzFile) -> None:
    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 1.55], hspace=0.44, wspace=0.28)

    show_specs = [
        (0, 0, "TIC154089169_GBT_C_a1_256x64", "TIC154089169 A1 (GBT_C 6.67 GHz ON, rfi=0%)"),
        (0, 1, "TIC281731203_GBT_C_a1_256x64", "TIC281731203 A1 (GBT_C ON, P1 Ringing)"),
        (1, 0, "TIC154089169_GBT_X_a1_256x64", "TIC154089169 A1 (GBT_X 10.65 GHz ON)"),
        (1, 1, "TIC154089169_GBT_X_b1_256x64", "TIC154089169 B1 (GBT_X 10.65 GHz OFF)"),
    ]
    for r_i, c_i, key, ttl in show_specs:
        ax = fig.add_subplot(gs[r_i, c_i])
        arr = cutouts[key].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2.0, 99.0])
        if vmax <= vmin:
            vmax = vmin + 1.0
        ax.imshow(arr.T, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax, extent=[0, 11.45, 0, 375.0])
        ax.set_title(ttl, fontsize=9.0)
        ax.set_xlabel("Time Slice (s)")
        ax.set_ylabel("Sub-Band Offset (MHz)")

    ax_e = fig.add_subplot(gs[:, 2])
    for bf, lbl, col, mk in [
        ("GBT_C", "GBT C-Band (21 cad, SEFD=10 Jy)", "#d97706", "s"),
        ("GBT_X", "GBT X-Band (25 cad, SEFD=15 Jy)", "#1f77b4", "o"),
    ]:
        sub = [r for r in cad_rows if r["band_family"] == bf]
        ds = [float(r["dist_pc"]) for r in sub]
        es = [float(r["e_iso_pulse_j"]) for r in sub]
        ax_e.scatter(ds, es, s=60, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=4)

    d_grid = np.logspace(np.log10(30.0), np.log10(7000.0), 120)
    m_per_pc = 3.085677581491367e16
    bw_hz = 375.0e6
    e_c = 4.0 * np.pi * (d_grid * m_per_pc) ** 2 * (0.05803 * 1e-29) * bw_hz
    e_x = 4.0 * np.pi * (d_grid * m_per_pc) ** 2 * (0.08704 * 1e-29) * bw_hz
    ax_e.plot(d_grid, e_c, "--", color="#b45309", linewidth=1.35, label="GBT C 8.5-sigma (0.058 Jy ms, 10 Jy)")
    ax_e.plot(d_grid, e_x, ":", color="#1d4ed8", linewidth=1.35, label="GBT X 8.5-sigma (0.087 Jy ms, 15 Jy)")
    ax_e.set_xscale("log")
    ax_e.set_yscale("log")
    ax_e.set_xlabel("Gaia DR4 Distance (pc)")
    ax_e.set_ylabel("Isotropic Sub-ms Pulse Energy E_iso (J)")
    ax_e.set_title("Sub-ms Fluence & E_iso Sensitivity (37-6,051 pc)")
    ax_e.legend(loc="upper left", fontsize=7.5, frameon=True, framealpha=0.95)

    fig.suptitle("Spor N37 C/X Dynamic Spectrum Cutouts (349.5 us) & Pulse Energy Reach Across 26 TESS Hosts", fontsize=12.6, fontweight="bold", y=1.01)
    _save(fig, "fig_n37_06_pulse_cutouts_and_eiso_cx.png")


def main() -> int:
    subms = json.loads((RES37 / "N37_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n37_s3 = json.loads((RES37 / "N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    raw_for = json.loads((RES37 / "N37_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES37 / "N37_26STAR_46CADENCE_CXBAND_SUBMS_CATALOG.csv")
    vet_rows = load_csv(RES37 / "N37_STAGE3_FORENSIC_VETTING.csv")
    trials = load_csv(RES37 / "N37_INJECTION_BENCHMARK.csv")
    cutouts = np.load(RES37 / "n37_pulse_cutouts.npz")

    n23_s3 = json.loads(N23_S3_PATH.read_text(encoding="utf-8"))
    n27_s3 = json.loads(N27_S3_PATH.read_text(encoding="utf-8"))
    n29_s3 = json.loads(N29_S3_PATH.read_text(encoding="utf-8"))
    n32_s3 = json.loads(N32_S3_PATH.read_text(encoding="utf-8"))
    n33_s3 = json.loads(N33_S3_PATH.read_text(encoding="utf-8"))
    n35_s3 = json.loads(N35_S3_PATH.read_text(encoding="utf-8"))
    n36_s3 = json.loads(N36_S3_PATH.read_text(encoding="utf-8"))

    fig1_benchmark(subms, trials)
    fig2_on_off(cad_rows, vet_rows)
    fig3_sky_and_bands(cad_rows)
    fig4_prevalence(n23_s3, n27_s3, n29_s3, n32_s3, n33_s3, n35_s3, n36_s3, n37_s3)
    fig5_forensics_and_rfi(raw_for, vet_rows, cad_rows)
    fig6_cutouts_and_eiso(cad_rows, cutouts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
