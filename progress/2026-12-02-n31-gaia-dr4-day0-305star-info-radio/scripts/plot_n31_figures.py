#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N31 (Gaia DR4 Day-Zero 305-Star All-Sky Radio-SETI Census)."""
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
WS31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch"
WS22_S3 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_STAGE3_SUMMARY.json"
WS25_S3 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_STAGE3_SUMMARY.json"
WS26_S3 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"
WS28_S3 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_STAGE3_SUMMARY.json"
WS30_S3 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_STAGE3_SUMMARY.json"

CAT_N22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
CAT_N25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_CATALOG.csv"
CAT_N26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_25STAR_PARKES_CATALOG.csv"
CAT_N28 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_50STAR_SBAND_CATALOG.csv"
CAT_N30 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_50STAR_SBAND_CATALOG.csv"

RES = WS31 / "results"
FIG = WS31 / "figures"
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


def is_true(v: str) -> bool:
    return str(v or "").strip().lower() in ("true", "1", "yes", "t")


def _save(fig: plt.Figure, name: str) -> None:
    out = FIG / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)


def fig01_benchmark(s2: dict) -> None:
    inj = s2["injections"]["per_morphology"]
    trials = load_csv(RES / "N31_INJECTION_BENCHMARK.csv")
    specs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Plasma-\nBroadened"),
        ("FINE_CURVED_ORBITAL", "G2: Curved\nOrbital Chirp"),
        ("FINE_HARMONIC_COMB", "G3: Harmonic\nOFDM Comb"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK Packet\nBurst"),
    ]
    n31_rates = [100.0 * inj[k]["n31_rate"] for k, _ in specs]
    cls_rates = [100.0 * inj[k]["classical_1bin_rate"] for k, _ in specs]
    labels = [lbl for _, lbl in specs]
    mean_pct = 100.0 * s2["injections"]["n31_mean_completeness"]
    n_null = int(s2["injections"]["null_fpr_trials"])
    n_null_hit = int(inj["NULL_NOISE_FPR"]["n31_positive"])

    x = np.arange(len(labels))
    w = 0.34
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6), gridspec_kw={"width_ratios": [1.85, 1.0]})

    b1 = ax1.bar(x - w / 2, n31_rates, width=w, color="#1b6ca8", label="N31 4-Channel Blind-Spot v3 (%)")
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
    ax2.set_title(f"Null FPR = {100.0 * s2['injections']['null_fpr']:.2f}% ({n_null_hit}/{n_null}) on Multi-Band Noise")
    ax2.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N31 Calibration Across 50 Untouched Gaia DR4 Day-Zero Stars (GBT L+S & Parkes S)", fontsize=13, fontweight="bold", y=1.01)
    _save(fig, "fig_n31_01_dr4_4ch_benchmark.png")


def fig02_6window_rfi_quietness(cad_rows: list[dict[str, str]], diags: list[dict[str, str]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), gridspec_kw={"width_ratios": [1.15, 1.0]})

    order_bf = {"GBT_L": 0, "GBT_S": 1, "PARKES_S": 2}
    cad_sorted = sorted(cad_rows, key=lambda r: (order_bf.get(r["band_family"], 9), float(r["dist_pc"])))
    idx = np.arange(len(cad_sorted))
    rfi_a = [float(r["slab_a_rfi_5sig_pct"]) for r in cad_sorted]
    rfi_b = [float(r["slab_b_rfi_5sig_pct"]) for r in cad_sorted]
    bfams = [r["band_family"] for r in cad_sorted]

    colors_bf = {"GBT_L": "#1b6ca8", "GBT_S": "#2ca02c", "PARKES_S": "#8e44ad"}
    for bf, lbl_nm in [("GBT_L", "GBT L (HI 1420 + OH 1666)"), ("GBT_S", "GBT S (DSN 2295 + RAS 2695)"), ("PARKES_S", "Parkes S (2xHI 2841 + CH 3264)")]:
        xs = [i for i, b in zip(idx, bfams) if b == bf]
        ya = [r for r, b in zip(rfi_a, bfams) if b == bf]
        yb = [r for r, b in zip(rfi_b, bfams) if b == bf]
        if xs:
            mval = 0.5 * (np.mean(ya) + np.mean(yb))
            ax1.scatter(xs, ya, s=36, color=colors_bf[bf], marker="o", alpha=0.85, label=f"{lbl_nm} (Mean={mval:.4f}%)")
            ax1.scatter(xs, yb, s=36, color=colors_bf[bf], marker="s", facecolors="none", linewidth=1.2)
    ax1.set_xlabel("Star Index (Grouped by GBT L, GBT S, Parkes S)")
    ax1.set_ylabel("Fraction >5σ RFI (% of Clean Channels)")
    ax1.set_ylim(0.0, max(max(rfi_a), max(rfi_b)) * 1.18 + 0.005)
    ax1.set_title("Per-Star Quietness Across All 50 Untouched Gaia DR4 Targets")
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
        max_mv = max(max_mv, mv)
        ax2.plot(xi, mv, marker="D", ms=5.5, color="black", zorder=5)
        ax2.text(xi, mv + 0.0010, f"{mv:.4f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#222222")
    ax2.set_ylim(0.004, max(max_mv * 1.24, 0.026))
    ax2.set_ylabel("Block-Level >5σ RFI (% of Clean Channels)")
    ax2.set_title("6-Window Schelling Sub-Block Quietness (6,400 Clean Blocks)")

    fig.suptitle("Spor N31 Radio Quietness Across 6 Protected L+S Schelling Windows (300 Scans)", fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    _save(fig, "fig_n31_02_6window_rfi_quietness.png")


def fig03_on_vs_off(diags: list[dict[str, str]], cad_rows: list[dict[str, str]]) -> None:
    exo_set = {r["star"] for r in cad_rows if is_true(r["gaia_exoplanet_cand"])}
    nss_set = {r["star"] for r in cad_rows if is_true(r["nss_any"]) and r["star"] not in exo_set}
    specs = [
        ("g1_on2", "g1_off", "G1: Plasma-Broadened", 14.0, 5.0),
        ("g2_on2", "g2_off", "G2: Curved Orbital Chirp", 14.0, 5.5),
        ("comb_on2", "comb_off_max", "G3: Fine Harmonic Comb v2", 14.0, 10.0),
        ("g4_on2", "g4_off", "G4: OOK Digital Packet Burst", 6.8, 6.0),
    ]
    by_star: dict[str, list[dict[str, str]]] = {}
    for d in diags:
        by_star.setdefault(d["star"], []).append(d)

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.4))
    for ax, (con, coff, title, th_on, th_off) in zip(axes.flat, specs):
        xs, ys, st_names, cat_tag = [], [], [], []
        for st, rows in by_star.items():
            best = max(rows, key=lambda r: float(r[con]))
            xs.append(float(best[coff]))
            ys.append(float(best[con]))
            st_names.append(st)
            cat_tag.append("EXO" if st in exo_set else ("NSS" if st in nss_set else "NEAR"))
        for tg, lbl, col, mk, sz, zo in [
            ("NEAR", "Solar Neighborhood <20 pc (10 stars)", "#2ca02c", "o", 46, 3),
            ("NSS", "New DR4 NSS Orbits <=50 pc (31 stars)", "#1f77b4", "s", 46, 4),
            ("EXO", "Brand-New DR4 Exoplanets (9 stars)", "#ffd700", "*", 125, 6),
        ]:
            px = [x for x, c in zip(xs, cat_tag) if c == tg]
            py = [y for y, c in zip(ys, cat_tag) if c == tg]
            if px:
                ax.scatter(px, py, s=sz, color=col, marker=mk, edgecolor="black" if tg == "EXO" else "white", linewidth=0.55, label=lbl, zorder=zo)

        lim_x = max(max(xs) * 1.6, th_off * 2.0, 20.0)
        lim_y = max(max(ys) * 1.6, th_on * 2.0, 25.0)
        xx = np.logspace(-0.3, math.log10(min(lim_x, lim_y)), 60)
        ax.plot(xx, xx, ls=":", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(th_on, color="#c0392b", ls="--", lw=1.2, label=f"ON Gate ({th_on:.1f}σ)")
        ax.axvline(th_off, color="#e67e22", ls="-.", lw=1.2, label=f"OFF Veto ({th_off:.1f}σ)")
        ax.set_xscale("symlog", linthresh=5.0)
        ax.set_yscale("symlog", linthresh=5.0)
        top_idx = np.argsort(ys)[-2:]
        for i, idx_p in enumerate(top_idx):
            ox, oy = (8, 6) if i == 1 else (8, -12)
            if xs[idx_p] > 0.35 * lim_x:
                ox = -68
            if ys[idx_p] > 0.45 * lim_y:
                oy = -14
            ax.annotate(st_names[idx_p], (xs[idx_p], ys[idx_p]), xytext=(ox, oy), textcoords="offset points", fontsize=8.0, fontweight="bold", color="#2c3e50")
        ax.set_xlim(-0.2, lim_x)
        ax.set_ylim(-0.2, lim_y)
        ax.set_xlabel("OFF-Scan Counterpart Score (σ, symlog)")
        ax.set_ylabel("ON 2nd-Scan Max Score (σ, symlog)")
        ax.set_title(title)
        ax.legend(loc="lower right" if "G4" in title or "G3" in title else "upper right", fontsize=7.6, frameon=True, facecolor="white", framealpha=0.92)

    n_trigs = sum(int(r["total_triggers"]) for r in cad_rows)
    fig.suptitle(f"Spor N31 All 50 Gaia DR4 Stars ON vs OFF Scores ({n_trigs} Triggers -> 0 Unresolved After Stage 3+3B)", fontsize=12.6, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n31_03_50star_g1_g4_on_vs_off.png")


def fig04_allsky_305star_map(n31_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    n22_rows = load_csv(CAT_N22)
    n25_rows = load_csv(CAT_N25)
    n26_rows = load_csv(CAT_N26)
    n28_rows = load_csv(CAT_N28)
    n30_rows = load_csv(CAT_N30)

    n31_exo = [r for r in n31_rows if is_true(r["gaia_exoplanet_cand"])]
    n31_nss = [r for r in n31_rows if not is_true(r["gaia_exoplanet_cand"]) and is_true(r["nss_any"])]
    n31_near = [r for r in n31_rows if not is_true(r["gaia_exoplanet_cand"]) and not is_true(r["nss_any"])]

    fig = plt.figure(figsize=(14.0, 7.2))
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, alpha=0.35)

    for rows, lbl, col, mk, sz, zo in [
        (n22_rows, "Spor N22 GBT Waterhole L-Band (100 stars)", "#7f8c8d", "o", 30, 2),
        (n25_rows + n28_rows + n30_rows, "Spor N25+N28+N30 GBT S-Band (130 stars)", "#1f77b4", "s", 40, 3),
        (n26_rows, "Spor N26 Parkes Southern S-Band (25 stars)", "#2ca02c", "^", 55, 4),
        (n31_near + n31_nss, f"Spor N31 Gaia DR4 NSS & <20pc GBT/Parkes ({len(n31_near)+len(n31_nss)} stars)", "#9b59b6", "P", 70, 5),
        (n31_exo, f"Spor N31 Brand-New Gaia DR4 Exoplanets ({len(n31_exo)} stars)", "#ffd700", "*", 180, 6),
    ]:
        if not rows:
            continue
        ras = np.array([float(r["ra_deg"]) for r in rows])
        decs = np.array([float(r["dec_deg"]) for r in rows])
        x, y = to_aitoff(ras, decs)
        ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.5, label=lbl, zorder=zo)

    exo_offsets = {
        "HIP22361": (10, 4),
        "HIP14286": (10, 4),
        "HIP94346": (-56, 6),
        "HIP34017": (-60, 6),
        "HIP34284": (-58, 12),
        "HIP21039": (8, -14),
        "HIP28267": (-62, -10),
        "HIP86723": (-18, -16),
        "HIP80725": (10, 8),
    }
    for idx_e, r in enumerate(n31_exo):
        x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
        ox, oy = exo_offsets.get(r["star"], ((8, 6) if idx_e % 2 == 0 else (-55, -10)))
        ax.annotate(
            r["star"], (x[0], y[0]), xytext=(ox, oy), textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#0d3b66",
            arrowprops={"arrowstyle": "-", "lw": 0.65, "color": "#444444"},
            bbox={"boxstyle": "round,pad=0.14", "facecolor": "white", "edgecolor": "none", "alpha": 0.78},
            zorder=8,
        )

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("Gaia DR4 Day-Zero 305-Star All-Sky Fine-Channel Radio-SETI Census (1,830 Scans, 6 Windows)", pad=18, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.23), ncol=2, frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig_n31_04_allsky_305star_dr4_sky_map.png")


def fig05_sub0p7pct_f95(s3: dict) -> None:
    s22 = json.loads(WS22_S3.read_text(encoding="utf-8"))
    s25 = json.loads(WS25_S3.read_text(encoding="utf-8"))
    s26 = json.loads(WS26_S3.read_text(encoding="utf-8"))
    s28 = json.loads(WS28_S3.read_text(encoding="utf-8"))
    s30 = json.loads(WS30_S3.read_text(encoding="utf-8"))

    c = s3["cohorts"]
    items_all = [
        ("N22 Waterhole L (100)", s22["bayesian_bounds"]["UNIFIED_100_EFF"]),
        ("N25 L+S (130)", s25["cohorts"]["COMBINED_LS_130STAR_EFF"]),
        ("N26 All-Sky L+S (155)", s26["cohorts"]["COMBINED_ALLSKY_LS_155STAR_EFF"]),
        ("N28 Sub-1% L+S (205)", s28["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]),
        ("N30 Sub-0.8% L+S (255)", s30["cohorts"]["COMBINED_ALLSKY_LS_255STAR_EFF"]),
        (f"N31 DR4 305 (EFF={c['COMBINED_ALLSKY_LS_305STAR_EFF']['n_eff']:.1f})", c["COMBINED_ALLSKY_LS_305STAR_EFF"]),
        ("N31 DR4 305 (RAW, 32.6k blks)", c["COMBINED_ALLSKY_LS_305STAR_RAW"]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 6.8), gridspec_kw={"width_ratios": [1.15, 1.0]})

    for ax, items, xlim_v, thr, thr_lbl, title in [
        (ax1, items_all, 3.6, 0.70, "Sub-0.70% Milestone (0.70%)", "All-Sky 305-Star L+S Prevalence Ladder"),
        (
            ax2,
            [
                (f"N31 New DR4 Exoplanets ({c['N31_GAIA_DR4_EXO_9STAR_EFF']['n_raw']})", c["N31_GAIA_DR4_EXO_9STAR_EFF"]),
                (f"N31 DR4 NSS Orbits ({c['N31_GAIA_DR4_NSS_ORBITS_EFF']['n_raw']})", c["N31_GAIA_DR4_NSS_ORBITS_EFF"]),
                ("N31 Full Cohort (50 DR4)", c["N31_ALL_50_EFF"]),
                (f"All-Sky L-Band ({c['COMBINED_ALLSKY_LBAND_EFF']['n_raw']})", c["COMBINED_ALLSKY_LBAND_EFF"]),
                (f"All-Sky Exo Hosts ({c['COMBINED_ALLSKY_EXO_HOSTS_EFF']['n_raw']})", c["COMBINED_ALLSKY_EXO_HOSTS_EFF"]),
                (f"All-Sky S-Band ({c['COMBINED_ALLSKY_SBAND_EFF']['n_raw']})", c["COMBINED_ALLSKY_SBAND_EFF"]),
            ],
            31.0, None, None,
            "Gaia DR4 Sub-Cohorts & Unified 137 Exoplanet Hosts"
        ),
    ]:
        labels = [x[0] for x in items]
        jeff = [x[1]["jeffreys_f95_pct"] for x in items]
        unif = [x[1]["uniform_f95_pct"] for x in items]
        y = np.arange(len(labels))
        h = 0.37
        b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%)")
        b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%)")
        if thr is not None:
            ax.axvline(thr, color="#c0392b", ls="--", lw=1.6, label=thr_lbl)
            ax.axvline(0.80, color="#555555", ls=":", lw=1.2, label="Prior N30 Threshold (0.80%)")
        for bar, val in zip(b1, jeff):
            col = "#900c3f" if (thr is not None and val < thr) else "#0d3b66"
            tag = "  ★ SUB-0.7%" if (thr is not None and val < thr) else ""
            ax.text(val + (0.05 if xlim_v < 10 else 0.30), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%{tag}", va="center", ha="left", fontsize=8.0, fontweight="bold", color=col)
        for bar, val in zip(b2, unif):
            ax.text(val + (0.05 if xlim_v < 10 else 0.30), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=7.9, color="#9c640c")
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(0, xlim_v)
        ax.set_xlabel("Bayesian 95% Upper Limit f_95 (%)")
        ax.set_title(title)
        ax.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N31 Bayesian Prevalence Bounds Across 305 Stars, 32,640 Blocks, and Gaia DR4 Discoveries", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n31_05_sub0p7pct_305star_f95.png")


def fig06_cutouts_and_eirp(cat_rows: list[dict[str, str]], npz: np.lib.npyio.NpzFile) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(14.2, 8.2))

    inj_panels = [
        (axes[0, 0], npz["INJ_FINE_CURVED_ORBITAL"][0], "Injected G2 Parabolic Orbital Chirp (A1)"),
        (axes[0, 1], npz["INJ_TEMPORAL_OOK_PACKET_BURST"][0], "Injected G4 OOK Digital Packet Burst (A1)"),
    ]
    ref_keys = sorted(k for k in npz.files if k.startswith("FLAG_"))
    if ref_keys:
        inj_panels.append((axes[0, 2], npz[ref_keys[0]][0], f"Real Quiet Reference ({ref_keys[0].split('_')[1]} A1)"))
    for ax, arr, ttl in inj_panels:
        sub = arr[:, :220].astype(np.float32)
        vmin, vmax = np.percentile(sub, [2, 99.5])
        im = ax.imshow(sub, aspect="auto", origin="lower", cmap="inferno", vmin=vmin, vmax=vmax)
        ax.set_xlabel("Fine Frequency Bin (2.794 Hz)")
        ax.set_ylabel("Time Integration (0..15)")
        ax.set_title(ttl, fontsize=10.0)
        fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)

    tail_g3 = sorted(k for k in npz.files if "_G3_" in k and k.startswith("TAIL_"))[0]
    tail_g4 = sorted(k for k in npz.files if "_G4_" in k and k.startswith("TAIL_"))[0]
    for ax, tk, prefix in [
        (axes[1, 0], tail_g3, "Top Sub-Gate G3 Tail"),
        (axes[1, 1], tail_g4, "Top Sub-Gate G4 Tail"),
    ]:
        arr = npz[tk][0].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2, 99.5])
        im = ax.imshow(arr, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax)
        ax.set_xlabel("Fine Frequency Bin (256-ch Cutout)")
        ax.set_ylabel("Time Integration")
        ax.set_title(f"{prefix}: {tk.split('_')[1]}", fontsize=9.8)
        fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)

    ax = axes[1, 2]
    for bf, lbl, col, mk, sz in [
        ("GBT_L", "GBT L-Band (SEFD=10 Jy)", "#1b6ca8", "o", 48),
        ("GBT_S", "GBT S-Band (SEFD=10 Jy)", "#2ca02c", "s", 48),
        ("PARKES_S", "Parkes S-Band (SEFD=35 Jy)", "#8e44ad", "^", 56),
    ]:
        sub = [r for r in cat_rows if r["band_family"] == bf]
        if sub:
            ax.scatter([float(r["dist_pc"]) for r in sub], [float(r["eirp_w1_gw"]) for r in sub], s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.45, label=lbl, zorder=4)
    exo_sub = [r for r in cat_rows if is_true(r["gaia_exoplanet_cand"])]
    if exo_sub:
        ax.scatter([float(r["dist_pc"]) for r in exo_sub], [float(r["eirp_w1_gw"]) for r in exo_sub], s=140, facecolors="none", edgecolor="#d4ac0d", linewidth=1.8, label="Brand-New DR4 Exoplanet Host", zorder=6)
    ax.axhline(13000.0, color="#555555", ls="--", lw=1.1, label="Arecibo 20 TW Planetary Radar")
    ax.set_yscale("log")
    ax.set_xlabel("Gaia DR4 / Fallback Distance (pc)")
    ax.set_ylabel("10σ W1 EIRP_min Threshold (GW, log)")
    ax.set_title("Multi-Band EIRP Sensitivity (50 DR4 Stars)")
    ax.legend(loc="lower right", fontsize=7.5, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N31 Signal Cutouts, Tail Diagnostics, and Multi-Band EIRP Sensitivity", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n31_06_cutouts_and_eirp.png")


def main() -> int:
    s2 = json.loads((RES / "N31_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N31_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES / "N31_CADENCE_SUMMARY.csv")
    cat_rows = load_csv(RES / "N31_50STAR_DR4_CATALOG.csv")
    diags = load_csv(RES / "N31_BLOCK_DIAGNOSTICS.csv")
    npz = np.load(RES / "n31_cutouts.npz")

    fig01_benchmark(s2)
    fig02_6window_rfi_quietness(cad_rows, diags)
    fig03_on_vs_off(diags, cad_rows)
    fig04_allsky_305star_map(cat_rows)
    fig05_sub0p7pct_f95(s3)
    fig06_cutouts_and_eirp(cat_rows, npz)
    print("[FIG] All 6 300-DPI Spor N31 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
