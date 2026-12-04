#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N36 (N35A: GBT C/X-Band 4-11 GHz)."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS36 = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio"
RES36 = WS36 / "results"
FIG36 = WS36 / "figures"
FIG36.mkdir(parents=True, exist_ok=True)

WS22_S3 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_STAGE3_SUMMARY.json"
WS25_S3 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_STAGE3_SUMMARY.json"
WS26_S3 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"
WS28_S3 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_STAGE3_SUMMARY.json"
WS30_S3 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_STAGE3_SUMMARY.json"
WS31_S3 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_STAGE3_SUMMARY.json"
WS34_S3 = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_STAGE3_SUMMARY.json"
WS35_S3 = ROOT / "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/results/N35_STAGE3_SUMMARY.json"

CAT_N22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
CAT_N25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_CATALOG.csv"
CAT_N26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_25STAR_PARKES_CATALOG.csv"
CAT_N28 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_50STAR_SBAND_CATALOG.csv"
CAT_N30 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_50STAR_SBAND_CATALOG.csv"
CAT_N31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_50STAR_DR4_CATALOG.csv"
CAT_N34 = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_100STAR_DR4_CATALOG.csv"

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
    out = FIG36 / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)


def fig1_benchmark(s2: dict, trials: list[dict[str, str]]) -> None:
    per_m = s2["injections"]["per_morphology"]
    chans = [
        ("GAJJAR_PLASMA_10_350HZ", "G1 Plasma\nBroadened", "#1f77b4"),
        ("FINE_CURVED_ORBITAL", "G2 Parabolic\nDechirp", "#2ca02c"),
        ("FINE_HARMONIC_COMB", "G3 Harmonic\nSpectral Comb", "#9467bd"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4 Temporal\nOOK Packet", "#d62728"),
        ("NULL_NOISE_FPR", "NULL_NOISE\n(400 trials)", "#4a5568"),
    ]
    n36_vals = [100.0 * float(per_m[k]["n36_rate"]) for k, _, _ in chans]
    cl_vals = [100.0 * float(per_m[k]["classical_1bin_rate"]) for k, _, _ in chans]
    labels = [c[1] for c in chans]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 6.0), gridspec_kw={"width_ratios": [1.28, 1.0]})
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax1.bar(x - w / 2, n36_vals, w, color=[c[2] for c in chans], edgecolor="black", linewidth=0.65,
                 label="Spor N36 4-Ch Pipeline (C+X 4-11 GHz)")
    b2 = ax1.bar(x + w / 2, cl_vals, w, color="#cbd5e1", edgecolor="#475569", hatch="//", linewidth=0.65,
                 label="Classical 1-Bin Fixed-Drift Baseline")

    for i, bar in enumerate(b1):
        v = bar.get_height()
        txt = f"{v:.2f}%" if i < 4 else f"N36:\n{v:.2f}%"
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 2.0, txt, ha="center", va="bottom", fontsize=8.1, fontweight="bold")
    for i, bar in enumerate(b2):
        txt = "0.0%" if i < 4 else "Cl:\n0.0%"
        ax1.text(bar.get_x() + bar.get_width() / 2, 2.0, txt, ha="center", va="bottom", fontsize=7.6, color="#475569")

    ax1.axhline(94.0, color="#0d9488", linestyle="--", linewidth=1.1, label="94% Benchmark Target")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 128)
    ax1.set_ylabel("Recall / False-Positive Rate (%)")
    ax1.set_title("A. Stratified 2,000-Trial Benchmark vs. Classical 1-Bin (All C+X Tiles)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.96)

    bands = [("GBT_C", "GBT C-Band (3.95-8.20 GHz)", "#d97706"),
             ("GBT_X", "GBT X-Band (7.80-11.10 GHz)", "#1f77b4")]
    xb = np.arange(4)
    wb = 0.34
    for bi, (bk, blbl, bcol) in enumerate(bands):
        rec_b = []
        for ck, _, _ in chans[:4]:
            sub_t = [t for t in trials if t["morphology"] == ck and t["band_family"] == bk]
            hit = sum(1 for t in sub_t if str(t["n36_detected"]) == "1")
            rec_b.append(100.0 * hit / max(1, len(sub_t)))
        bs = ax2.bar(xb + (bi - 0.5) * wb, rec_b, wb, color=bcol, edgecolor="black", linewidth=0.55, label=blbl)
        for b in bs:
            v = b.get_height()
            ax2.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v:.1f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold")

    ax2.set_xticks(xb)
    ax2.set_xticklabels(["G1", "G2", "G3", "G4"])
    ax2.set_ylim(82, 106)
    ax2.set_ylabel("C+X Real-Noise Recall (%)")
    ax2.set_title(f"B. C-Band vs. X-Band Sensitivity (Mean = {s2['injections']['mean_signal_recall_pct']:.2f}%)")
    ax2.legend(loc="lower right", frameon=True, framealpha=0.96)

    fig.suptitle("Spor N36 GBT C/X-Band (4-11 GHz) 4-Channel Calibration & Null Benchmark (2,000 Trials)", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n36_01_cxband_4ch_benchmark.png")


def fig2_on_off(diag_rows: list[dict[str, str]]) -> None:
    by_cad: dict[str, dict] = {}
    for d in diag_rows:
        ck = d["cadence_key"]
        bf = d["band_family"]
        st = d["star"]
        cur = by_cad.setdefault(ck, {"star": st, "band": bf, "g1_on": 0.0, "g1_off": 0.0,
                                     "g2_on": 0.0, "g2_off": 0.0, "g3_on": 0.0, "g3_off": 0.0,
                                     "g4_on": 0.0, "g4_off": 0.0})
        for cnm, onk, offk in [("g1", "g1_on2", "g1_off"), ("g2", "g2_on2", "g2_off"),
                               ("g3", "comb_on2", "comb_off_max"), ("g4", "g4_on2", "g4_off")]:
            v_on = float(d[onk])
            if v_on > cur[f"{cnm}_on"]:
                cur[f"{cnm}_on"] = v_on
                cur[f"{cnm}_off"] = max(cur[f"{cnm}_off"], float(d[offk]))

    cads = list(by_cad.values())
    panels = [
        ("g1_on", "g1_off", 14.0, 5.0, "G1 Plasma-Broadened (ON 2nd vs OFF max)"),
        ("g2_on", "g2_off", 14.0, 5.5, "G2 Parabolic Dechirp (ON 2nd vs OFF max)"),
        ("g3_on", "g3_off", 14.0, 10.0, "G3 Fine Spectral Comb v2 (ON 2nd vs OFF max)"),
        ("g4_on", "g4_off", 6.8, 6.0, "G4 Temporal OOK Packet Burst (ON 2nd vs OFF max)"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(14.4, 10.0))
    for ax, (onk, offk, th_on, th_off, title) in zip(axes.ravel(), panels):
        for bf, lbl, col, mk, sz in [
            ("GBT_C", "GBT C-Band (21 cadences, 0 trig)", "#d97706", "s", 52),
            ("GBT_X", "GBT X-Band (25 cadences, 0 trig)", "#1f77b4", "o", 50),
        ]:
            sub = [c for c in cads if c["band"] == bf]
            xs = [c[offk] for c in sub]
            ys = [c[onk] for c in sub]
            ax.scatter(xs, ys, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.5, alpha=0.88, label=lbl, zorder=4)

        lim = max(16.5, max(c[onk] for c in cads) * 1.25, max(c[offk] for c in cads) * 1.25)
        xx = np.linspace(0.0, lim, 50)
        ax.plot(xx, xx, ":", color="#64748b", lw=1.0, label="ON = OFF")
        ax.axhline(th_on, color="#dc2626", ls="--", lw=1.3, label=f"ON Gate ({th_on:.1f} sigma)")
        ax.axvline(th_off, color="#0f766e", ls="-.", lw=1.1, label=f"OFF Veto ({th_off:.1f} sigma)")

        top2 = sorted(cads, key=lambda c: -c[onk])[:2]
        for idx_p, pt in enumerate(top2):
            if pt[offk] < 2.5:
                ox = 14
                oy = 12 if idx_p == 0 else -18
            elif th_on < 8.0:
                ox = -88 if idx_p == 0 else -95
                oy = 14 if idx_p == 0 else -24
            else:
                ox = -84 if idx_p == 0 else -92
                oy = 14 if idx_p == 0 else -22
            ax.annotate(f"{pt['star']}\n({pt['band']})", (pt[offk], pt[onk]), xytext=(ox, oy), textcoords="offset points",
                        fontsize=7.6, fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="#475569", alpha=0.92),
                        arrowprops=dict(arrowstyle="-", color="#475569", lw=0.65), zorder=6)

        ax.set_xlim(-0.4, max(8.5, th_off * 1.45))
        ax.set_ylim(-0.4, max(16.0, th_on * 1.18))
        ax.set_xlabel("OFF-Scan Max Score (sigma)")
        ax.set_ylabel("ON 2nd-Scan Max Score (sigma)")
        ax.set_title(title)
        ax.legend(loc="upper right", fontsize=7.6, frameon=True, framealpha=0.94)

    fig.suptitle("Spor N36 ON vs. OFF Diagnostic Space Across 46 GBT C/X-Band Cadences (0 Stage 2 Triggers)", fontsize=12.8, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n36_02_on_off_diagnostic_4ch.png")


def fig3_sky_and_schelling(cad_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    prior_405 = (load_csv(CAT_N22) + load_csv(CAT_N25) + load_csv(CAT_N26) +
                 load_csv(CAT_N28) + load_csv(CAT_N30) + load_csv(CAT_N31) + load_csv(CAT_N34))

    by_st: dict[str, dict] = {}
    for r in cad_rows:
        st = r["star"]
        ent = by_st.setdefault(st, {"star": st, "ra": float(r["ra_deg"]), "dec": float(r["dec_deg"]),
                                    "dist": float(r["dist_pc"]), "bands": set()})
        ent["bands"].add(r["band_family"])
    dual = [v for v in by_st.values() if len(v["bands"]) == 2]
    c_only = [v for v in by_st.values() if v["bands"] == {"GBT_C"}]
    x_only = [v for v in by_st.values() if v["bands"] == {"GBT_X"}]

    fig = plt.figure(figsize=(14.6, 10.2))
    gs = fig.add_gridspec(2, 1, height_ratios=[2.15, 1.0], hspace=0.45)
    ax = fig.add_subplot(gs[0], projection="aitoff")
    ax.grid(True, alpha=0.35)

    xp, yp = to_aitoff(np.array([float(r["ra_deg"]) for r in prior_405]), np.array([float(r["dec_deg"]) for r in prior_405]))
    ax.scatter(xp, yp, s=26, c="#94a3b8", marker="o", alpha=0.55, edgecolor="#334155", linewidth=0.35,
               label="Prior N22-N34 L+S Baseline (405 stars)", zorder=2)

    for grp, lbl, col, mk, sz, zo in [
        (dual, f"N36 Dual C+X TESS Stars (20 stars, 3.95-11.10 GHz)", "#dc2626", "*", 170, 6),
        (x_only, f"N36 X-Band Only TESS Stars ({len(x_only)} stars)", "#1f77b4", "o", 80, 5),
        (c_only, f"N36 C-Band Only TESS Star ({len(c_only)} star)", "#d97706", "s", 80, 5),
    ]:
        if grp:
            xg, yg = to_aitoff(np.array([g["ra"] for g in grp]), np.array([g["dec"] for g in grp]))
            ax.scatter(xg, yg, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=zo)

    callouts = sorted(by_st.values(), key=lambda v: v["dist"])[:4]
    target_deg = [(-125.0, 26.0), (-58.0, 22.0), (140.0, 44.0), (138.0, 18.0)]
    for i, c in enumerate(callouts):
        xc, yc = to_aitoff(np.array([c["ra"]]), np.array([c["dec"]]))
        tx, ty = to_aitoff(np.array([target_deg[i][0]]), np.array([target_deg[i][1]]))
        ax.annotate(f"{c['star']} ({c['dist']:.1f}pc)", (xc[0], yc[0]), xytext=(tx[0], ty[0]), textcoords="data",
                    fontsize=7.6, fontweight="bold", ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="#991b1b", alpha=0.92),
                    arrowprops=dict(arrowstyle="-", color="#991b1b", lw=0.7), zorder=8)

    ax.axhline(0.0, color="#64748b", ls="--", lw=0.8)
    ax.set_title("A. 431-Star Multi-Band Footprints Across 1.1-11.1 GHz (Northern TESS CVZ C+X Expansion)", pad=20)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2, frameon=True, framealpha=0.96)

    ax_b = fig.add_subplot(gs[1])
    windows = [
        ("HI\n1.42", 1.420, 405, "#64748b", "L-band Prior"),
        ("OH\n1.67", 1.666, 405, "#64748b", None),
        ("DSN\n2.30", 2.295, 405, "#64748b", None),
        ("RAS\n2.70", 2.695, 405, "#64748b", None),
        ("2xHI\n2.84", 2.841, 72, "#64748b", None),
        ("CH\n3.26", 3.264, 72, "#64748b", None),
        ("pi*HI\n4.46", 4.462, 21, "#d97706", "N36 GBT C-Band (21 cads)"),
        ("CH3OH\n6.67", 6.669, 21, "#d97706", None),
        ("3He+\n8.67", 8.666, 25, "#1f77b4", "N36 GBT X-Band (25 cads)"),
        ("RAS\n10.65", 10.650, 25, "#1f77b4", None),
    ]
    xs_w = np.arange(len(windows))
    cols_w = [w[3] for w in windows]
    heights_w = [w[2] for w in windows]
    bars = ax_b.bar(xs_w, heights_w, 0.56, color=cols_w, edgecolor="black", linewidth=0.55)
    for b, w in zip(bars, windows):
        ax_b.text(b.get_x() + b.get_width() / 2, w[2] + 6, f"{w[2]}", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax_b.set_xticks(xs_w)
    ax_b.set_xticklabels([w[0] for w in windows])
    ax_b.set_ylim(0, 465)
    ax_b.set_ylabel("Cadences Covered")
    ax_b.set_title("B. Complete 10-Window Panchromatic Radio Schelling Coverage (1.42 GHz -> 10.65 GHz)")
    leg_h = [
        Patch(facecolor="#64748b", edgecolor="black", label="N22-N34 L+S Windows (405 stars)"),
        Patch(facecolor="#d97706", edgecolor="black", label="Spor N36 GBT C-Band (21 cadences, 3.95-8.20 GHz)"),
        Patch(facecolor="#1f77b4", edgecolor="black", label="Spor N36 GBT X-Band (25 cadences, 7.80-11.10 GHz)"),
    ]
    ax_b.legend(handles=leg_h, loc="upper right", frameon=True, framealpha=0.95)

    fig.suptitle("Spor N36 Sky Footprint & Frequency Expansion to 10.65 GHz (431 Total Distinct Stars)", fontsize=12.8, fontweight="bold", y=0.99)
    _save(fig, "fig_n36_03_cxband_tess_sky_and_schelling.png")


def fig4_prevalence(s3: dict) -> None:
    s22 = json.loads(WS22_S3.read_text(encoding="utf-8"))
    s25 = json.loads(WS25_S3.read_text(encoding="utf-8"))
    s26 = json.loads(WS26_S3.read_text(encoding="utf-8"))
    s28 = json.loads(WS28_S3.read_text(encoding="utf-8"))
    s30 = json.loads(WS30_S3.read_text(encoding="utf-8"))
    s31 = json.loads(WS31_S3.read_text(encoding="utf-8"))
    s34 = json.loads(WS34_S3.read_text(encoding="utf-8"))
    s35 = json.loads(WS35_S3.read_text(encoding="utf-8"))

    c = s3["cohorts"]
    left_items = [
        ("N22 Waterhole L (100)", s22["bayesian_bounds"]["UNIFIED_100_EFF"]),
        ("N25 L+S (130)", s25["cohorts"]["COMBINED_LS_130STAR_EFF"]),
        ("N26 All-Sky L+S (155)", s26["cohorts"]["COMBINED_ALLSKY_LS_155STAR_EFF"]),
        ("N28 Sub-1% L+S (205)", s28["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]),
        ("N30 Sub-0.8% L+S (255)", s30["cohorts"]["COMBINED_ALLSKY_LS_255STAR_EFF"]),
        ("N31 DR4 Sub-0.7% (305)", s31["cohorts"]["COMBINED_ALLSKY_LS_305STAR_EFF"]),
        ("N34 DR4 L+S (405)", s34["cohorts"]["COMBINED_ALLSKY_LS_405STAR_EFF"]),
        ("N36 L+S+C+X 431 (EFF)", c["COMBINED_ALLSKY_LSCX_431STAR_EFF"]),
        ("N36 L+S+C+X 431 (RAW)", c["COMBINED_ALLSKY_LSCX_431STAR_RAW"]),
    ]

    right_items = [
        ("N36 Dual C+X Same Star (20)", c["N36_DUAL_CX_20STAR_EFF"]),
        ("N36 GBT C-Band 4-8 GHz (21)", c["N36_GBT_C_21STAR_EFF"]),
        ("N36 GBT X-Band 8-11 GHz (25)", c["N36_GBT_X_25STAR_EFF"]),
        ("N36 Unique TESS Stars (26)", c["N36_ALL_CX_26STAR_EFF"]),
        ("All-Sky Exo Hosts L+S+C+X (163)", c["COMBINED_ALLSKY_EXO_FINE_EFF"]),
        ("Dual-Regime N35 Sub-ms (250)", s35["cohorts"]["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]),
        ("N36 Clean C/X Blocks (5,824)", c["N36_BLOCKS_5824_EFF"]),
        ("All-Sky Fine Blocks (51,264)", c["COMBINED_ALLSKY_51264BLOCKS_EFF"]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.2, 7.0), gridspec_kw={"width_ratios": [1.18, 1.0]})
    for ax, items, xlim_v, thr, thr_lbl, title in [
        (ax1, left_items, 3.65, 0.50, "SUB-0.50% Reference (0.463% Achieved)", "A. Multi-Band 431-Star Fine-Channel Prevalence Trajectory"),
        (ax2, right_items, 18.0, 0.80, "N35 Sub-ms 250-Star Reference (0.784%)", "B. C/X-Band, Dual-Band, 163 Exoplanet & Block-Level Bounds"),
    ]:
        labels = [x[0] for x in items]
        jeff = [float(x[1]["jeffreys_f95_pct"]) for x in items]
        unif = [float(x[1]["uniform_f95_pct"]) for x in items]
        y = np.arange(len(labels))
        h = 0.37
        b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", edgecolor="black", linewidth=0.45, label="Jeffreys 95% Upper Limit (%)")
        b2 = ax.barh(y - h / 2, unif, height=h, color="#f59e0b", edgecolor="black", linewidth=0.45, label="Uniform Bayes 95% Upper Limit (%)")
        if thr is not None:
            ax.axvline(thr, color="#dc2626", ls="--", lw=1.5, label=thr_lbl)
        for bar, val in zip(b1, jeff):
            dx = 0.05 if xlim_v < 10 else 0.18
            tx = max(val + dx, thr + 0.12) if (xlim_v >= 10 and val < thr) else (val + dx)
            ax.text(tx, bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=7.8, fontweight="bold", color="#0f172a")
        for bar, val in zip(b2, unif):
            dx = 0.05 if xlim_v < 10 else 0.18
            tx = max(val + dx, thr + 0.12) if (xlim_v >= 10 and val < thr) else (val + dx)
            ax.text(tx, bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=7.6, color="#92400e")
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(0, xlim_v)
        ax.set_xlabel("Bayesian 95% Credible Upper Limit f_95 (%)")
        ax.set_title(title)
        ax.legend(loc="upper right", fontsize=7.9, frameon=True, framealpha=0.95)

    fig.suptitle("Spor N36 Statistical Closure: 431 Stars Across 1.1-11.1 GHz (0.463% EFF / 0.444% RAW, 0.00388%/Block)", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n36_04_431star_lscx_prevalence.png")


def fig5_tails_and_rfi(vet_rows: list[dict[str, str]], diag_rows: list[dict[str, str]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 5.8), gridspec_kw={"width_ratios": [1.32, 1.0]})

    y = np.arange(len(vet_rows))[::-1]
    on_s = [float(r["on_2nd_score"]) for r in vet_rows]
    off_s = [float(r["off_max_score"]) for r in vet_rows]
    gates = [float(r["gate_threshold"]) for r in vet_rows]
    lbls = [f"{r['star']} ({r['slab'][:6]}, {r['channel'][:2]})" for r in vet_rows]

    ax1.barh(y + 0.17, on_s, 0.32, color="#2563eb", edgecolor="black", linewidth=0.45, label="ON 2nd-Scan Max Score")
    ax1.barh(y - 0.17, off_s, 0.32, color="#94a3b8", edgecolor="black", linewidth=0.45, label="OFF Counterpart Max Score")
    ax1.axvline(14.0, color="#dc2626", ls="--", lw=1.3, label="G1-G3 Gate (14.0 sigma)")
    ax1.axvline(6.8, color="#d97706", ls=":", lw=1.3, label="G4 Gate (6.8 sigma)")
    for yi, os_v in zip(y, on_s):
        ax1.text(os_v + 0.28, yi + 0.17, f"{os_v:.2f}", va="center", ha="left", fontsize=7.3, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none", alpha=0.88))
    ax1.set_yticks(y)
    ax1.set_yticklabels(lbls, fontsize=8.0)
    ax1.set_xlim(0, 16.5)
    ax1.set_xlabel("Sub-Gate Statistic Score (sigma)")
    ax1.set_title("A. Top 16 Sub-Gate Tails (4/Channel): All Safely Below Gates")
    ax1.legend(loc="lower right", fontsize=7.6, frameon=True, framealpha=0.95)

    slabs = [
        ("PI_HI_4462", "pi*HI\n4462 MHz", "#d97706"),
        ("CH3OH_6668", "CH3OH\n6668 MHz", "#f59e0b"),
        ("HE3_8666", "3He+\n8666 MHz", "#1f77b4"),
        ("RAS_10650", "ITU RAS\n10650 MHz", "#0f766e"),
    ]
    data_rfi = [[float(d["rfi_5sig_pct"]) for d in diag_rows if d["slab"] == s[0] and float(d["rfi_5sig_pct"]) > 0] for s in slabs]
    bp = ax2.boxplot(data_rfi, patch_artist=True, widths=0.52, showfliers=True)
    for patch, s in zip(bp["boxes"], slabs):
        patch.set_facecolor(s[2])
        patch.set_alpha(0.82)
    for med in bp["medians"]:
        med.set_color("black")
        med.set_linewidth(1.5)
    for i, vals in enumerate(data_rfi, start=1):
        med_v = float(np.median(vals))
        ax2.text(i, med_v + 0.0025, f"med:\n{med_v:.4f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))
    ax2.set_xticks([1, 2, 3, 4])
    ax2.set_xticklabels([s[1] for s in slabs])
    ax2.set_ylim(0, 0.032)
    ax2.set_ylabel("Per-Block >5 sigma Occupancy (%)")
    ax2.set_title("B. Ultra-Quiet High-Frequency RFI Across 5,824 Clean Blocks")

    fig.suptitle("Spor N36 Stage 3 Sub-Gate Tail Audit (16/16 Resolved) & 4-11 GHz RFI Environment", fontsize=12.8, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n36_05_stage3_tail_audit_and_rfi.png")


def fig6_cutouts_and_eirp(cad_rows: list[dict[str, str]], cutouts: np.lib.npyio.NpzFile) -> None:
    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.0, 1.0, 1.55], hspace=0.44, wspace=0.28)

    show = [
        (0, 0, "FLAG_TIC154089169_PI_HI_4462_REF", "TIC154089169 C-Band (4462 MHz pi*HI)"),
        (0, 1, "FLAG_TIC154089169_CH3OH_6668_REF", "TIC154089169 C-Band (6668 MHz CH3OH)"),
        (1, 0, "FLAG_TIC154089169_HE3_8666_REF", "TIC154089169 X-Band (8666 MHz 3He+)"),
        (1, 1, "FLAG_TIC154089169_RAS_10650_REF", "TIC154089169 X-Band (10650 MHz RAS)"),
    ]
    for r_i, c_i, key, ttl in show:
        ax = fig.add_subplot(gs[r_i, c_i])
        raw = cutouts[key].astype(np.float32)  # (6, 16, 256)
        n_scan, n_t, n_f = raw.shape
        arr = raw.reshape(n_scan * n_t, n_f)
        vmin, vmax = np.percentile(arr, [2.0, 99.0])
        if vmax <= vmin:
            vmax = vmin + 1.0
        ax.imshow(arr, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax)
        for s_sep in range(1, n_scan):
            ax.axhline(s_sep * n_t - 0.5, color="white", lw=0.75, alpha=0.85)
        ax.set_yticks([i * n_t + n_t / 2.0 - 0.5 for i in range(n_scan)])
        ax.set_yticklabels(["A1", "B", "A2", "C", "A3", "D"], fontsize=7.8)
        ax.set_title(ttl, fontsize=9.1)
        ax.set_xlabel("Channel Offset (2.794 Hz bins)")
        ax.set_ylabel("ABACAD Scan")

    ax_e = fig.add_subplot(gs[:, 2])
    for bf, lbl, col, mk in [
        ("GBT_C", "GBT C-Band (21 stars, SEFD=10 Jy)", "#d97706", "s"),
        ("GBT_X", "GBT X-Band (25 stars, SEFD=15 Jy)", "#1f77b4", "o"),
    ]:
        sub = [r for r in cad_rows if r["band_family"] == bf]
        ds = [float(r["dist_pc"]) for r in sub]
        es = [float(r["eirp_w1_gw"]) for r in sub]
        ax_e.scatter(ds, es, s=60, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=4)

    d_grid = np.logspace(np.log10(30.0), np.log10(7000.0), 120)
    k_c = 1120.9796 / (36.81 ** 2)
    k_x = k_c * 1.5
    ax_e.plot(d_grid, k_c * d_grid ** 2, "--", color="#b45309", linewidth=1.3, label="GBT C-Band 10-sigma Floor (SEFD=10 Jy)")
    ax_e.plot(d_grid, k_x * d_grid ** 2, ":", color="#1d4ed8", linewidth=1.3, label="GBT X-Band 10-sigma Floor (SEFD=15 Jy)")
    ax_e.set_xscale("log")
    ax_e.set_yscale("log")
    ax_e.set_xlabel("Gaia DR4 Distance (pc)")
    ax_e.set_ylabel("10-sigma Narrowband EIRP Threshold (GW)")
    ax_e.set_title("Physical CW / Telemetry EIRP Sensitivity Across 37-6,051 pc")
    ax_e.legend(loc="upper left", fontsize=7.6, frameon=True, framealpha=0.95)

    fig.suptitle("Spor N36 ABACAD Cutouts Across 4-11 GHz Schelling Windows & EIRP Sensitivity", fontsize=12.8, fontweight="bold", y=1.01)
    _save(fig, "fig_n36_06_cutouts_and_eirp_cx.png")


def main() -> int:
    s2 = json.loads((RES36 / "N36_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES36 / "N36_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES36 / "N36_26STAR_46CADENCE_CXBAND_CATALOG.csv")
    diag_rows = load_csv(RES36 / "N36_BLOCK_DIAGNOSTICS.csv")
    vet_rows = load_csv(RES36 / "N36_STAGE3_FORENSIC_VETTING.csv")
    trials = load_csv(RES36 / "N36_INJECTION_BENCHMARK.csv")
    cutouts = np.load(RES36 / "n36_cutouts.npz")

    fig1_benchmark(s2, trials)
    fig2_on_off(diag_rows)
    fig3_sky_and_schelling(cad_rows)
    fig4_prevalence(s3)
    fig5_tails_and_rfi(vet_rows, diag_rows)
    fig6_cutouts_and_eirp(cad_rows, cutouts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
