#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N39
(Gaia DR4 500-Star Sub-0.40% All-Sky L+S+C+X Fine-Channel Radio-SETI Census).
"""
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
WS39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio"
WS22_S3 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_STAGE3_SUMMARY.json"
WS25_S3 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_STAGE3_SUMMARY.json"
WS26_S3 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"
WS28_S3 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_STAGE3_SUMMARY.json"
WS30_S3 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_STAGE3_SUMMARY.json"
WS31_S3 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_STAGE3_SUMMARY.json"
WS34_S3 = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_STAGE3_SUMMARY.json"
WS36_S3 = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/results/N36_STAGE3_SUMMARY.json"

PRIOR_FINE_MANIFESTS = [
    ("N11A+N13", ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json"),
    ("N11A+N13", ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json"),
    ("N22", ROOT / "inputs_n22_20261129/n22_cadence_manifest.json"),
    ("N25+N28+N30", ROOT / "inputs_n25_20261130/n25_sband_manifest.json"),
    ("N26", ROOT / "inputs_n26_20261130/n26_parkes_manifest.json"),
    ("N25+N28+N30", ROOT / "inputs_n28_20261201/n28_sband_manifest.json"),
    ("N25+N28+N30", ROOT / "inputs_n30_20261201/n30_sband_manifest.json"),
    ("N31", ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json"),
    ("N34", ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json"),
    ("N36", ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json"),
]

RES = WS39 / "results"
FIG = WS39 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _save(fig: plt.Figure, name: str) -> None:
    out = FIG / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)


def fig01_benchmark(s2: dict) -> None:
    bmk = s2["benchmark"]
    inj = bmk["per_morphology"]
    trials = load_csv(RES / "N39_INJECTION_BENCHMARK.csv")
    specs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Plasma-\nBroadened"),
        ("FINE_CURVED_ORBITAL", "G2: Curved\nOrbital Chirp"),
        ("FINE_HARMONIC_COMB", "G3: Harmonic\nOFDM Comb"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK Packet\nBurst"),
    ]
    n39_rates = [inj[k]["n39_recall_pct"] for k, _ in specs]
    cls_rates = [inj[k]["classical_1bin_pct"] for k, _ in specs]
    labels = [lbl for _, lbl in specs]
    mean_pct = bmk["mean_4ch_recall_pct"]
    n_null = int(inj["NULL_NOISE_FPR"]["n_trials"])
    n_null_hit = int(inj["NULL_NOISE_FPR"]["n39_detected"])
    null_pct = inj["NULL_NOISE_FPR"]["n39_recall_pct"]

    x = np.arange(len(labels))
    w = 0.34
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6), gridspec_kw={"width_ratios": [1.85, 1.0]})

    b1 = ax1.bar(x - w / 2, n39_rates, width=w, color="#1b6ca8", label="N39 4-Channel Blind-Spot v3 (%)")
    b2 = ax1.bar(x + w / 2, cls_rates, width=w, color="#d95f02", label="Classical 1-Bin turboSETI (%)")
    ax1.axhline(mean_pct, color="#0d3b66", ls="--", lw=1.4, label=f"Mean Signal Recall = {mean_pct:.2f}%")
    for bar in b1:
        h = bar.get_height()
        if h >= 85.0:
            ax1.text(bar.get_x() + bar.get_width() / 2, h - 6.0, f"{h:.2f}%", ha="center", va="top", fontsize=8.8, fontweight="bold", color="white")
        else:
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#0d3b66")
    for bar in b2:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#a04000")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 126)
    ax1.set_ylabel("Injection-Recovery Rate (%)")
    ax1.set_title("2,000-Trial Stratified Real-Noise Benchmark (GBT L/S + Parkes S)")
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    fam_order = [k for k, _ in specs] + ["NULL_NOISE_FPR"]
    fam_short = ["G1", "G2", "G3", "G4", f"NULL\n({n_null} trials)"]
    box_vals = [
        [max(float(t["g1_snr"]), float(t["g2_snr"]), float(t["g3_comb"]), float(t["g4_snr"]), 0.5) for t in trials if t["morphology"] == fk]
        for fk in fam_order
    ]
    bp = ax2.boxplot(box_vals, tick_labels=fam_short, patch_artist=True, showfliers=True, flierprops={"markersize": 2.6, "alpha": 0.45})
    for patch, col in zip(bp["boxes"], ["#1b6ca8", "#2b8cbe", "#2bb3c0", "#41ab5d", "#6c757d"]):
        patch.set_facecolor(col)
        patch.set_alpha(0.75)
    ax2.axhline(6.8, color="#c0392b", ls="--", lw=1.2, label="Min Channel Gate (G4: 6.8σ)")
    ax2.set_yscale("log")
    ax2.set_ylim(2.0, 260.0)
    ax2.set_ylabel("Max Detection Score G1–G4 (log)")
    ax2.set_title(f"Null FPR = {null_pct:.2f}% ({n_null_hit}/{n_null}) on Multi-Band Noise")
    ax2.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N39 Calibration Across 69 Untouched Gaia DR4 Stars (GBT L+S & Parkes S)", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n39_01_4ch_benchmark_2000trials.png")


def fig02_6window_rfi_quietness(cad_rows: list[dict[str, str]], diags: list[dict[str, str]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), gridspec_kw={"width_ratios": [1.15, 1.0]})

    order_bf = {"GBT_L": 0, "GBT_S": 1, "PARKES_S": 2}
    cad_sorted = sorted(cad_rows, key=lambda r: (order_bf.get(r["band_family"], 9), float(r["dist_pc"])))
    idx = np.arange(len(cad_sorted))
    rfi_a = [float(r["slab_a_rfi_5sig_pct"]) for r in cad_sorted]
    rfi_b = [float(r["slab_b_rfi_5sig_pct"]) for r in cad_sorted]
    bfams = [r["band_family"] for r in cad_sorted]

    colors_bf = {"GBT_L": "#1b6ca8", "GBT_S": "#2ca02c", "PARKES_S": "#8e44ad"}
    for bf, lbl_nm in [
        ("GBT_L", "GBT L (HI 1420 + OH 1666)"),
        ("GBT_S", "GBT S (DSN 2295 + RAS 2695)"),
        ("PARKES_S", "Parkes S (2xHI 2841 + CH 3264)"),
    ]:
        xs = [i for i, b in zip(idx, bfams) if b == bf]
        ya = [r for r, b in zip(rfi_a, bfams) if b == bf]
        yb = [r for r, b in zip(rfi_b, bfams) if b == bf]
        if xs:
            mval = 0.5 * (np.mean(ya) + np.mean(yb))
            ax1.scatter(xs, ya, s=30, color=colors_bf[bf], marker="o", alpha=0.88, label=f"{lbl_nm} (Mean={mval:.4f}%)")
            ax1.scatter(xs, yb, s=30, color=colors_bf[bf], marker="s", facecolors="none", linewidth=1.15)
    ax1.set_xlabel("Star Index Across 69 Targets (Grouped by Band)")
    ax1.set_ylabel("Fraction >5σ RFI (% of Clean Channels)")
    ax1.set_ylim(0.0, max(max(rfi_a), max(rfi_b)) * 1.28 + 0.004)
    ax1.set_title("Per-Star Quietness Across All 69 Untouched Gaia DR4 Targets")
    ax1.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.95)

    win_order = [
        ("HI_1420", "HI\n1420 MHz", "#1b6ca8"),
        ("OH_1666", "OH\n1666 MHz", "#2b8cbe"),
        ("DSN_2295", "DSN\n2295 MHz", "#2ca02c"),
        ("RAS_2695", "RAS\n2695 MHz", "#27ae60"),
        ("TWO_HI_2841", "2×HI\n2841 MHz", "#8e44ad"),
        ("CH_3264", "ITU CH\n3264 MHz", "#9b59b6"),
    ]
    win_vals = [[float(d["rfi_5sig_pct"]) for d in diags if d["slab"] == w_key] for w_key, _, _ in win_order]
    bp = ax2.boxplot(win_vals, tick_labels=[lbl for _, lbl, _ in win_order], patch_artist=True, showfliers=False)
    for patch, (_, _, col) in zip(bp["boxes"], win_order):
        patch.set_facecolor(col)
        patch.set_alpha(0.72)
    max_mv = 0.0
    for xi, (vals, (_, _, col)) in enumerate(zip(win_vals, win_order), 1):
        mv = float(np.mean(vals)) if vals else 0.0
        q75 = float(np.percentile(vals, 75)) if vals else mv
        iqr = (q75 - float(np.percentile(vals, 25))) if vals else 0.0
        whisker_hi = min(max(vals), q75 + 1.5 * iqr) if vals else mv
        top_y = max(mv, whisker_hi)
        max_mv = max(max_mv, top_y)
        ax2.plot(xi, mv, marker="D", ms=5.5, color="black", zorder=5)
        ax2.text(xi, top_y + 0.00045, f"{mv:.4f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#222222")
    ax2.set_ylim(0.003, max(max_mv * 1.25, 0.016))
    ax2.set_ylabel("Block-Level >5σ RFI (% of Clean Channels)")
    ax2.set_title(f"6-Window Schelling Sub-Block Quietness ({len(diags):,} Clean Blocks)")

    fig.suptitle("Spor N39 Radio Quietness Across 6 Protected L+S Schelling Windows (414 Scans)", fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    _save(fig, "fig_n39_02_6window_rfi_quietness.png")


def fig03_on_vs_off(diags: list[dict[str, str]], cad_rows: list[dict[str, str]], s3: dict) -> None:
    bf_map = {r["star"]: r["band_family"] for r in cad_rows}
    cnt_l = sum(1 for r in cad_rows if r["band_family"] == "GBT_L")
    cnt_s = sum(1 for r in cad_rows if r["band_family"] == "GBT_S")
    cnt_p = sum(1 for r in cad_rows if r["band_family"] == "PARKES_S")
    specs = [
        ("g1_on2", "g1_off", "G1: Plasma-Broadened", 14.0, 5.0),
        ("g2_on2", "g2_off", "G2: Curved Orbital Chirp", 14.0, 5.5),
        ("comb_on2", "comb_off_max", "G3: Fine Harmonic Comb v2", 14.0, 10.0),
        ("g4_on2", "g4_off", "G4: OOK Digital Packet Burst", 6.8, 6.0),
    ]
    by_star: dict[str, list[dict[str, str]]] = {}
    for d in diags:
        by_star.setdefault(d["star"], []).append(d)

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.5))
    for ax, (con, coff, title, th_on, th_off) in zip(axes.flat, specs):
        xs, ys, st_names, btags = [], [], [], []
        for st, rows in by_star.items():
            best = max(rows, key=lambda r: float(r[con]))
            xs.append(float(best[coff]))
            ys.append(float(best[con]))
            st_names.append(st)
            btags.append(bf_map.get(st, "GBT_L"))
        for tg, lbl, col, mk, sz, zo in [
            ("GBT_L", f"GBT L-Band ({cnt_l} stars)", "#1b6ca8", "o", 42, 3),
            ("GBT_S", f"GBT S-Band ({cnt_s} stars)", "#2ca02c", "s", 42, 4),
            ("PARKES_S", f"Parkes S-Band ({cnt_p} stars)", "#8e44ad", "^", 50, 5),
        ]:
            px = [x for x, b in zip(xs, btags) if b == tg]
            py = [y for y, b in zip(ys, btags) if b == tg]
            if px:
                ax.scatter(px, py, s=sz, color=col, marker=mk, edgecolor="black", linewidth=0.45, alpha=0.88, label=lbl, zorder=zo)

        lim_x = max(max(xs) * 1.6, th_off * 2.2, 22.0)
        lim_y = max(max(ys) * 1.6, th_on * 2.2, 26.0)
        xx = np.logspace(-0.3, math.log10(min(lim_x, lim_y)), 60)
        ax.plot(xx, xx, ls=":", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(th_on, color="#c0392b", ls="--", lw=1.2, label=f"ON Gate ({th_on:.1f}σ)")
        ax.axvline(th_off, color="#e67e22", ls="-.", lw=1.2, label=f"OFF Veto ({th_off:.1f}σ)")
        ax.set_xscale("symlog", linthresh=5.0)
        ax.set_yscale("symlog", linthresh=5.0)
        top_idx = np.argsort(ys)[-2:]
        ann_pts = [(int(top_idx[1]), (-72, 10)), (int(top_idx[0]), (-72, -16))]
        if "G3" in title or "G4" in title:
            ann_pts = [(int(top_idx[1]), (-74, 10)), (int(top_idx[0]), (10, -14))]
        for idx_p, (ox, oy) in ann_pts:
            if xs[idx_p] < 2.0 and ox < 0:
                ox = 10
            ax.annotate(
                st_names[idx_p], (xs[idx_p], ys[idx_p]), xytext=(ox, oy), textcoords="offset points",
                fontsize=7.8, fontweight="bold", color="#2c3e50",
                arrowprops={"arrowstyle": "-", "lw": 0.6, "color": "#555555"},
                bbox={"boxstyle": "round,pad=0.12", "facecolor": "white", "edgecolor": "none", "alpha": 0.78},
            )
        ax.set_xlim(-0.2, lim_x)
        ax.set_ylim(-0.2, lim_y)
        ax.set_xlabel("OFF-Scan Counterpart Score (σ, symlog)")
        ax.set_ylabel("ON 2nd-Scan Max Score (σ, symlog)")
        ax.set_title(title)
        leg_loc = "upper left" if "G4" in title else "lower right"
        ax.legend(loc=leg_loc, fontsize=7.6, frameon=True, facecolor="white", framealpha=0.94)

    n_trigs = int(s3["stage2_triggers_total"])
    n_unres = int(s3["unresolved_eti_count"])
    fig.suptitle(f"Spor N39 All 69 Gaia DR4 Stars ON vs OFF Scores ({n_trigs} Triggers -> {n_unres} Unresolved After Stage 3)", fontsize=12.6, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n39_03_69star_g1_g4_on_vs_off.png")


def fig04_allsky_500star_map(n39_rows: list[dict[str, str]], s3: dict) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    prior_groups: dict[str, dict[str, tuple[float, float]]] = {}
    seen_prior: set[str] = set()
    for grp, mp in PRIOR_FINE_MANIFESTS:
        pm = json.loads(mp.read_text(encoding="utf-8"))
        for c in pm["cadences"]:
            nm = str(c.get("star") or c.get("target") or "").strip()
            if nm in seen_prior:
                continue
            seen_prior.add(nm)
            ra_v = c.get("ra_deg")
            dec_v = c.get("dec_deg")
            if (ra_v is None or dec_v is None) and c.get("scans"):
                ra_v = c["scans"][0].get("ra_deg")
                dec_v = c["scans"][0].get("dec_deg")
            if ra_v is not None and dec_v is not None:
                prior_groups.setdefault(grp, {})[nm] = (float(ra_v), float(dec_v))

    n39_l = [r for r in n39_rows if r["band_family"] == "GBT_L"]
    n39_s = [r for r in n39_rows if r["band_family"] == "GBT_S"]
    n39_p = [r for r in n39_rows if r["band_family"] == "PARKES_S"]

    fig = plt.figure(figsize=(14.4, 10.4))
    gs = fig.add_gridspec(2, 1, height_ratios=[2.35, 1.05], hspace=0.62)
    ax = fig.add_subplot(gs[0], projection="aitoff")
    ax.grid(True, alpha=0.35)

    for grp, lbl, col, mk, sz, zo in [
        ("N11A+N13", "Prior N11A+N13 Waterhole (4 stars)", "#7f8c8d", "o", 26, 2),
        ("N22", "Prior N22 GBT L-Band (100 stars)", "#95a5a6", "o", 26, 2),
        ("N25+N28+N30", "Prior N25+N28+N30 GBT S-Band (130 stars)", "#5dade2", "s", 30, 3),
        ("N26", "Prior N26 Parkes S-Band (25 stars)", "#58d68d", "^", 44, 4),
        ("N31", "Prior N31 DR4 Day-Zero L+S (50 stars)", "#af7ac5", "P", 46, 5),
        ("N34", "Prior N34 DR4 L+S (100 stars)", "#f39c12", "D", 44, 5),
        ("N36", "Prior N36 GBT C+X (26 stars)", "#16a085", "v", 46, 5),
    ]:
        pts = list(prior_groups.get(grp, {}).values())
        if pts:
            ras = np.array([p[0] for p in pts])
            decs = np.array([p[1] for p in pts])
            x, y = to_aitoff(ras, decs)
            ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.4, label=lbl, zorder=zo)

    for rows, lbl, col, mk, sz, zo in [
        (n39_l, f"Spor N39 Gaia DR4 GBT L (+{len(n39_l)})", "#0d47a1", "o", 72, 6),
        (n39_s, f"Spor N39 Gaia DR4 GBT S (+{len(n39_s)})", "#d35400", "s", 72, 7),
        (n39_p, f"Spor N39 Gaia DR4 Parkes S (+{len(n39_p)})", "#b71c1c", "*", 145, 8),
    ]:
        if rows:
            ras = np.array([float(r["ra_deg"]) for r in rows])
            decs = np.array([float(r["dec_deg"]) for r in rows])
            x, y = to_aitoff(ras, decs)
            ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.45, label=lbl, zorder=zo)

    nearest6 = sorted(n39_rows, key=lambda r: float(r["dist_pc"]))[:6]
    offsets = [(12, 18), (-72, -18), (-76, -16), (-74, 14), (14, 14), (-68, -20)]
    for idx_e, r in enumerate(nearest6):
        x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
        ox, oy = offsets[idx_e % len(offsets)]
        ax.annotate(
            f"{r['star']} ({float(r['dist_pc']):.1f}pc)", (x[0], y[0]), xytext=(ox, oy), textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#0d3b66",
            arrowprops={"arrowstyle": "-", "lw": 0.65, "color": "#444444"},
            bbox={"boxstyle": "round,pad=0.14", "facecolor": "white", "edgecolor": "none", "alpha": 0.85},
            zorder=9,
        )

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("Gaia DR4 500-Star All-Sky L+S+C+X Fine-Channel Radio-SETI Milestone (3,120 Scans, 60,096 Blocks)", pad=16, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=3, fontsize=7.8, frameon=True, facecolor="white", framealpha=0.95)

    ax_b = fig.add_subplot(gs[1])
    comb_l = int(s3["combined_lband_stars_total"])
    comb_s = int(s3["combined_sband_stars_total"])
    comb_n = int(s3["combined_north_gbt_stars_total"])
    comb_pk = int(s3["combined_south_parkes_stars_total"])
    bars_spec = [
        ("GBT North\nTotal", 359, len(n39_l) + len(n39_s), "#1b6ca8"),
        ("Parkes South\nS-Band", 72, len(n39_p), "#b71c1c"),
        ("All-Sky\nL-Band", comb_l - len(n39_l), len(n39_l), "#2980b9"),
        ("All-Sky\nS-Band", comb_s - len(n39_s) - len(n39_p), len(n39_s) + len(n39_p), "#27ae60"),
        ("All-Sky\nC+X (N36)", 26, 0, "#16a085"),
    ]
    xb = np.arange(len(bars_spec))
    pr_v = [b[1] for b in bars_spec]
    nw_v = [b[2] for b in bars_spec]
    cols_b = [b[3] for b in bars_spec]
    ax_b.bar(xb, pr_v, width=0.50, color="#bdc3c7", edgecolor="black", linewidth=0.6)
    ax_b.bar(xb, nw_v, bottom=pr_v, width=0.50, color=cols_b, edgecolor="black", linewidth=0.6, alpha=0.90)
    handles = [
        Patch(facecolor="#bdc3c7", edgecolor="black", label="Prior N11A–N36 Baseline (431 stars)"),
        Patch(facecolor="#1b6ca8", edgecolor="black", label=f"Spor N39 GBT North (+{len(n39_l)+len(n39_s)} -> {comb_n})"),
        Patch(facecolor="#b71c1c", edgecolor="black", label=f"Spor N39 Parkes South (+{len(n39_p)} -> {comb_pk})"),
        Patch(facecolor="#16a085", edgecolor="black", label="Prior N36 C+X (26 stars)"),
    ]
    for i, (pr, nw) in enumerate(zip(pr_v, nw_v)):
        lbl_txt = f"{pr} + {nw} = {pr + nw}" if nw > 0 else f"{pr}"
        ax_b.text(i, pr + nw + 6, lbl_txt, ha="center", va="bottom", fontsize=9.0, fontweight="bold", color="#222222")
    ax_b.set_xticks(xb)
    ax_b.set_xticklabels([b[0] for b in bars_spec])
    ax_b.set_ylim(0, max(p + n for p, n in zip(pr_v, nw_v)) + 55)
    ax_b.set_ylabel("Unique Stars Covered")
    ax_b.set_title(f"Cumulative 500-Star Hemispheric & Multi-Band Balance (North {comb_n} GBT + South {comb_pk} Parkes)")
    ax_b.legend(handles=handles, loc="upper right", ncol=2, fontsize=8.0, frameon=True, facecolor="white", framealpha=0.95)

    _save(fig, "fig_n39_04_allsky_500star_dr4_sky_map.png")


def fig05_sub0p4pct_500star_f95(s3: dict) -> None:
    s22 = json.loads(WS22_S3.read_text(encoding="utf-8"))
    s25 = json.loads(WS25_S3.read_text(encoding="utf-8"))
    s26 = json.loads(WS26_S3.read_text(encoding="utf-8"))
    s28 = json.loads(WS28_S3.read_text(encoding="utf-8"))
    s30 = json.loads(WS30_S3.read_text(encoding="utf-8"))
    s31 = json.loads(WS31_S3.read_text(encoding="utf-8"))
    s34 = json.loads(WS34_S3.read_text(encoding="utf-8"))
    s36 = json.loads(WS36_S3.read_text(encoding="utf-8"))

    c = s3["cohorts"]
    k_main = int(c["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["k_unresolved"])
    items_all = [
        ("N22 Waterhole L (100, k=0)", s22["bayesian_bounds"]["UNIFIED_100_EFF"]),
        ("N25 L+S (130, k=0)", s25["cohorts"]["COMBINED_LS_130STAR_EFF"]),
        ("N26 All-Sky L+S (155, k=0)", s26["cohorts"]["COMBINED_ALLSKY_LS_155STAR_EFF"]),
        ("N28 Sub-1% L+S (205, k=0)", s28["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]),
        ("N30 Sub-0.8% (255, k=0)", s30["cohorts"]["COMBINED_ALLSKY_LS_255STAR_EFF"]),
        ("N31 DR4 Sub-0.7% (305, k=0)", s31["cohorts"]["COMBINED_ALLSKY_LS_305STAR_EFF"]),
        ("N34 DR4 Sub-0.5% (405, k=0)", s34["cohorts"]["COMBINED_ALLSKY_LS_405STAR_EFF"]),
        ("N36 L+S+C+X (431, k=0)", s36["cohorts"]["COMBINED_ALLSKY_LSCX_431STAR_EFF"]),
        (f"N39 500 L+S+C+X (EFF, k={k_main})", c["COMBINED_ALLSKY_LSCX_500STAR_EFF"]),
        (f"N39 500 L+S+C+X (RAW, k={k_main})", c["COMBINED_ALLSKY_LSCX_500STAR_RAW"]),
    ]

    right_items = [
        (f"N39 Parkes S (28, k={c['N39_PARKES_S_28_EFF']['k_unresolved']})", c["N39_PARKES_S_28_EFF"]),
        (f"N39 GBT S-Band (26, k={c['N39_GBT_S_EFF']['k_unresolved']})", c["N39_GBT_S_EFF"]),
        (f"N39 GBT L-Band (15, k={c['N39_GBT_L_EFF']['k_unresolved']})", c["N39_GBT_L_EFF"]),
        (f"N39 Full Cohort (69, k={k_main})", c["N39_ALL_69_EFF"]),
        (f"All-Sky South Parkes (100, k={c['COMBINED_SOUTH_PARKES_100STAR_EFF']['k_unresolved']})", c["COMBINED_SOUTH_PARKES_100STAR_EFF"]),
        (f"All-Sky Exo Hosts (163, k={c['COMBINED_ALLSKY_EXO_FINE_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_EXO_FINE_EFF"]),
        (f"All-Sky L-Band (164, k={c['COMBINED_ALLSKY_LBAND_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_LBAND_EFF"]),
        (f"All-Sky S-Band (310, k={c['COMBINED_ALLSKY_SBAND_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_SBAND_EFF"]),
        (f"All-Sky North GBT (400, k={c['COMBINED_NORTH_GBT_400STAR_EFF']['k_unresolved']})", c["COMBINED_NORTH_GBT_400STAR_EFF"]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.4, 7.6), gridspec_kw={"width_ratios": [1.15, 1.0]})

    for ax, items, xlim_v, thr, thr_lbl, title in [
        (ax1, items_all, 3.85, 0.40, "500-Star k=0 Floor (0.40%)", "All-Sky 500-Star L+S+C+X Prevalence Ladder (Honest k=3 vs k=0 Floor)"),
        (ax2, right_items, 28.5, None, None, "Hemispheric (North 400 vs South 100), Band & Exoplanet Sub-Cohorts"),
    ]:
        labels = [x[0] for x in items]
        jeff = [x[1]["jeffreys_f95_pct"] for x in items]
        unif = [x[1]["uniform_f95_pct"] for x in items]
        ks = [int(x[1]["k_unresolved"]) for x in items]
        y = np.arange(len(labels))
        h = 0.37
        b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%)")
        b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%)")
        if thr is not None:
            ax.axvline(thr, color="#c0392b", ls="--", lw=1.7, label=thr_lbl)
            ax.axvline(0.50, color="#555555", ls=":", lw=1.2, label="Prior N34 k=0 (0.50%)")
        for bar, val, kv in zip(b1, jeff, ks):
            col = "#900c3f" if kv > 0 else "#0d3b66"
            tag = f"  [k={kv} unres.]" if kv > 0 else ""
            ax.text(val + (0.04 if xlim_v < 10 else 0.25), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%{tag}", va="center", ha="left", fontsize=7.8, fontweight="bold", color=col)
        for bar, val in zip(b2, unif):
            ax.text(val + (0.04 if xlim_v < 10 else 0.25), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=7.7, color="#9c640c")
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(0, xlim_v)
        ax.set_ylim(-0.6, len(labels) + 1.45)
        ax.set_xlabel("Bayesian 95% Upper Limit f_95 (%)")
        ax.set_title(title)
        ax.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.95)

    eff_pct = c["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"]
    fig.suptitle(f"Spor N39 Bayesian Prevalence Across 500 Stars & 60,096 Blocks (k={k_main} Unresolved -> f95={eff_pct:.3f}%, L-Band/Exo k=0)", fontsize=12.6, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n39_05_sub0p4pct_500star_f95.png")


def fig06_cutouts_and_eirp(cat_rows: list[dict[str, str]], npz: np.lib.npyio.NpzFile) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(14.6, 8.6))

    def find_trig(star: str) -> str:
        matches = sorted(k for k in npz.files if k.startswith(f"TRIG_{star}_"))
        if matches:
            return matches[0]
        return sorted(k for k in npz.files if k.startswith("TRIG_"))[0]

    k44722 = find_trig("HIP44722")
    k14445 = find_trig("HIP14445")
    k73184 = find_trig("HIP73184")

    panels = [
        (axes[0, 0], npz[k44722][0], "Unres. #1: HIP44722 ON A1 (2293.564 MHz)", "inferno"),
        (axes[0, 1], npz[k44722][1], "HIP44722 OFF B1 (Clean, Raw Max 3.40σ)", "inferno"),
        (axes[0, 2], npz[k14445][0], "Unres. #2: HIP14445 ON A1 (2295.500 MHz)", "inferno"),
        (axes[1, 0], npz[k14445][3], "HIP14445 OFF C1 (Drifting 7.86σ Sub-Veto)", "viridis"),
        (axes[1, 1], npz[k73184][0], "Unres. #3: HIP73184 ON A1 (3263.000 MHz)", "viridis"),
    ]
    for ax, arr, ttl, cmap_nm in panels:
        sub = arr[:, 64:192].astype(np.float32)
        vmin, vmax = np.percentile(sub, [2, 99.85])
        if vmax <= vmin:
            vmax = vmin + 1.0
        im = ax.imshow(sub, aspect="auto", origin="lower", cmap=cmap_nm, vmin=vmin, vmax=vmax, extent=[64, 192, -0.5, sub.shape[0] - 0.5])
        ax.set_xlabel("Cutout Frequency Bin (2.794 Hz, zoomed 64..192)")
        ax.set_ylabel("Time Integration (0..15)")
        ax.set_title(ttl, fontsize=9.6)
        fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)

    ax = axes[1, 2]
    for bf, lbl, col, mk, sz in [
        ("GBT_L", "GBT L-Band (SEFD=10 Jy)", "#1b6ca8", "o", 42),
        ("GBT_S", "GBT S-Band (SEFD=10 Jy)", "#2ca02c", "s", 42),
        ("PARKES_S", "Parkes S-Band (SEFD=35 Jy)", "#8e44ad", "^", 50),
    ]:
        sub = [r for r in cat_rows if r["band_family"] == bf]
        if sub:
            ax.scatter([float(r["dist_pc"]) for r in sub], [float(r["eirp_w1_gw"]) for r in sub], s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.4, alpha=0.85, label=lbl, zorder=4)
    unres_set = {"HIP44722", "HIP14445", "HIP73184"}
    unres_rows = [r for r in cat_rows if r["star"] in unres_set]
    if unres_rows:
        ax.scatter([float(r["dist_pc"]) for r in unres_rows], [float(r["eirp_w1_gw"]) for r in unres_rows], s=140, c="#e74c3c", marker="*", edgecolor="black", linewidth=0.6, zorder=6, label="3 Unresolved G4 Targets")
        for r, (ox, oy) in zip(sorted(unres_rows, key=lambda x: float(x["dist_pc"])), [(12, -12), (-68, 56), (4, 56)]):
            ax.annotate(r["star"], (float(r["dist_pc"]), float(r["eirp_w1_gw"])), xytext=(ox, oy), textcoords="offset points", fontsize=7.6, fontweight="bold", color="#900c3f", arrowprops={"arrowstyle": "-", "lw": 0.6, "color": "#555555"})
    ax.axhline(13000.0, color="#555555", ls="--", lw=1.1, label="Arecibo 20 TW Planetary Radar")
    ax.set_yscale("log")
    ax.set_xlabel("Gaia DR4 Distance (pc)")
    ax.set_ylabel("10σ W1 EIRP_min Threshold (GW, log)")
    ax.set_title("Multi-Band EIRP Sensitivity (69 DR4 Stars)")
    ax.legend(loc="lower right", fontsize=7.2, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N39 Stage 3B Cutouts of the 3 Unresolved G4 Candidates & Multi-Band EIRP Sensitivity", fontsize=12.6, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n39_06_dynamic_spectra_cutouts.png")


def main() -> int:
    s2 = json.loads((RES / "N39_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N39_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES / "N39_CADENCE_SUMMARY.csv")
    cat_rows = load_csv(RES / "N39_69STAR_DR4_CATALOG.csv")
    diags = load_csv(RES / "N39_BLOCK_DIAGNOSTICS.csv")
    npz = np.load(RES / "n39_cutouts.npz")

    fig01_benchmark(s2)
    fig02_6window_rfi_quietness(cad_rows, diags)
    fig03_on_vs_off(diags, cad_rows, s3)
    fig04_allsky_500star_map(cat_rows, s3)
    fig05_sub0p4pct_500star_f95(s3)
    fig06_cutouts_and_eirp(cat_rows, npz)
    print("[FIG] All 6 300-DPI Spor N39 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
