#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N28 (205-Star Sub-1% All-Sky S-Band Census)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS28 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio"
WS26_S3 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"
WS25_S3 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_STAGE3_SUMMARY.json"
WS22_S3 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_STAGE3_SUMMARY.json"

CAT_N22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
CAT_N25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_CATALOG.csv"
CAT_N26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_25STAR_PARKES_CATALOG.csv"

RES = WS28 / "results"
FIG = WS28 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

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


def _save(fig: plt.Figure, name: str) -> None:
    out = FIG / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    print(f"[FIG] {name}: {out.stat().st_size / 1024:.1f} KB", flush=True)


def fig01_benchmark(s2: dict) -> None:
    inj = s2["injections"]["per_morphology"]
    trials = load_csv(RES / "N28_INJECTION_BENCHMARK.csv")
    specs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Plasma-\nBroadened"),
        ("FINE_CURVED_ORBITAL", "G2: Curved\nOrbital Chirp"),
        ("FINE_HARMONIC_COMB", "G3: Harmonic\nOFDM Comb"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK Packet\nBurst"),
    ]
    n28_rates = [100.0 * inj[k]["n28_rate"] for k, _ in specs]
    cls_rates = [100.0 * inj[k]["classical_1bin_rate"] for k, _ in specs]
    labels = [lbl for _, lbl in specs]
    mean_pct = 100.0 * s2["injections"]["n28_mean_completeness"]

    x = np.arange(len(labels))
    w = 0.34
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6), gridspec_kw={"width_ratios": [1.85, 1.0]})

    b1 = ax1.bar(x - w / 2, n28_rates, width=w, color="#1b6ca8", label="N28 4-Channel Blind-Spot v3 (%)")
    b2 = ax1.bar(x + w / 2, cls_rates, width=w, color="#d95f02", label="Classical 1-Bin turboSETI (%)")
    ax1.axhline(mean_pct, color="#0d3b66", ls="--", lw=1.4, label=f"Mean Signal Recall = {mean_pct:.2f}%")
    for bar in b1:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#0d3b66")
    for bar in b2:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.4, fontweight="bold", color="#a04000")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 126)
    ax1.set_ylabel("Injection-Recovery Rate (%)")
    ax1.set_title("2,000-Trial Authentic GBT S-Band Noise Benchmark (100 Quiet Tiles)")
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    fam_order = [k for k, _ in specs] + ["NULL_NOISE_FPR"]
    fam_short = ["G1", "G2", "G3", "G4", "NULL\n(400 trials)"]
    box_vals = []
    for fk in fam_order:
        vals = []
        for t in trials:
            if t["morphology"] == fk:
                vals.append(max(float(t["g1_snr"]), float(t["g2_snr"]), float(t["g3_comb"]), float(t["g4_snr"]), 0.5))
        box_vals.append(vals)
    bp = ax2.boxplot(box_vals, tick_labels=fam_short, patch_artist=True, showfliers=True, flierprops={"markersize": 2.8, "alpha": 0.45})
    for patch, col in zip(bp["boxes"], ["#1b6ca8", "#2b8cbe", "#2bb3c0", "#41ab5d", "#6c757d"]):
        patch.set_facecolor(col)
        patch.set_alpha(0.75)
    ax2.axhline(6.8, color="#c0392b", ls="--", lw=1.2, label="Min Channel Gate (G4: 6.8σ)")
    ax2.set_yscale("log")
    ax2.set_ylim(2.0, 260.0)
    ax2.set_ylabel("Max Detection Score G1–G4 (log)")
    ax2.set_title(f"Null FPR = {100.0 * s2['injections']['null_fpr']:.2f}% (0/400) on Real S-Band Noise")
    ax2.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N28 Calibration on 50 Untouched GBT 100m S-Band Stars (DSN 2295 + RAS 2695 MHz)", fontsize=13, fontweight="bold", y=1.01)
    _save(fig, "fig_n28_01_sband_4ch_benchmark.png")


def fig02_rfi_quietness(cad_rows: list[dict[str, str]], npz: np.lib.npyio.NpzFile) -> None:
    stars = [r["star"] for r in cad_rows]
    dsn_rfi = [float(r["dsn_rfi_5sig_pct"]) for r in cad_rows]
    ras_rfi = [float(r["ras_rfi_5sig_pct"]) for r in cad_rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.8))

    # Left: Per-star DSN vs RAS RFI floor across all 50 stars
    idx = np.arange(len(stars))
    ax1.plot(idx, dsn_rfi, "o-", ms=4.2, lw=1.2, color="#1f77b4", label=f"DSN 2295 MHz (Mean={np.mean(dsn_rfi):.5f}%)")
    ax1.plot(idx, ras_rfi, "s-", ms=4.2, lw=1.2, color="#2ca02c", label=f"RAS 2695 MHz (Mean={np.mean(ras_rfi):.5f}%)")
    ax1.set_xlabel("Star Index (1–50, Ordered by Priority / Distance)")
    ax1.set_ylabel("Fraction >5σ RFI (% of Clean Channels)")
    ax1.set_ylim(0.0, max(max(dsn_rfi), max(ras_rfi)) * 1.25)
    ax1.set_title("ITU Protected S-Band Window Quietness Across All 50 N28 Stars")
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    # Right: Averaged 64-block spectral RFI profile across 50 stars in DSN_2295 and RAS_2695
    dsn_f = np.mean([npz[f"BP_FREQ_{s}_DSN_2295"] for s in stars], axis=0)
    dsn_r = 100.0 * np.mean([npz[f"BP_RFI_{s}_DSN_2295"] for s in stars], axis=0)
    ras_f = np.mean([npz[f"BP_FREQ_{s}_RAS_2695"] for s in stars], axis=0)
    ras_r = 100.0 * np.mean([npz[f"BP_RFI_{s}_RAS_2695"] for s in stars], axis=0)

    o_d = np.argsort(dsn_f)
    o_r = np.argsort(ras_f)
    ax2_twin = ax2.twiny()
    l1, = ax2.plot(dsn_f[o_d], dsn_r[o_d], lw=1.6, color="#1f77b4", label="DSN 2295 MHz Profile (Bottom X)")
    l2, = ax2_twin.plot(ras_f[o_r], ras_r[o_r], lw=1.6, color="#2ca02c", ls="--", label="RAS 2695 MHz Profile (Top X)")
    ax2.set_xlabel("DSN Bandpass Frequency (MHz)", color="#1f77b4")
    ax2_twin.set_xlabel("RAS Bandpass Frequency (MHz)", color="#2ca02c")
    ax2.set_ylabel("50-Star Mean >5σ RFI (%)")
    ax2.set_title("Sub-Block (16,384-ch) Bandpass Quietness Across 6,400 Blocks")
    lines = [l1, l2]
    ax2.legend(lines, [l.get_label() for l in lines], loc="upper left", frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N28 Record Radio Quietness in Dual ITU S-Band Schelling Windows (300 HDF5 Scans)", fontsize=13, fontweight="bold", y=1.02)
    _save(fig, "fig_n28_02_dsn_ras_rfi_quietness.png")


def fig03_on_vs_off(diags: list[dict[str, str]], vet_rows: list[dict[str, str]]) -> None:
    specs = [
        ("g1_on2", "g1_off", "G1: Plasma-Broadened", 14.0, 5.0),
        ("g2_on2", "g2_off", "G2: Curved Orbital Chirp", 14.0, 5.5),
        ("comb_on2", "comb_off_max", "G3: Fine Harmonic Comb v2", 14.0, 10.0),
        ("g4_on2", "g4_off", "G4: OOK Digital Packet Burst", 6.8, 6.0),
    ]
    # Aggregate per-star max across its 128 blocks
    by_star: dict[str, list[dict[str, str]]] = {}
    for d in diags:
        by_star.setdefault(d["star"], []).append(d)

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.4))
    for ax, (con, coff, title, th_on, th_off) in zip(axes.flat, specs):
        xs, ys, st_names = [], [], []
        for st, rows in by_star.items():
            best = max(rows, key=lambda r: float(r[con]))
            xs.append(float(best[coff]))
            ys.append(float(best[con]))
            st_names.append(st)
        ax.scatter(xs, ys, s=48, color="#1f77b4", alpha=0.82, edgecolor="white", linewidth=0.5, label="50 N28 Stars (Peak/128 blks)", zorder=3)
        lim_x = max(max(xs) * 1.15, th_off * 1.4, 8.0)
        lim_y = max(max(ys) * 1.18, th_on * 1.25, 10.0)
        xx = np.linspace(0, min(lim_x, lim_y), 50)
        ax.plot(xx, xx, ls=":", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(th_on, color="#c0392b", ls="--", lw=1.2, label=f"ON Gate ({th_on:.1f}σ)")
        ax.axvline(th_off, color="#e67e22", ls="-.", lw=1.2, label=f"OFF Veto ({th_off:.1f}σ)")
        # Annotate top 2 tail points clearly
        top_idx = np.argsort(ys)[-2:]
        for i, idx_p in enumerate(top_idx):
            ox, oy = (6, 4) if i == 1 else (6, -9)
            if xs[idx_p] > 0.78 * lim_x:
                ox = -58
            ax.annotate(st_names[idx_p], (xs[idx_p], ys[idx_p]), xytext=(ox, oy), textcoords="offset points", fontsize=8.0, fontweight="bold", color="#2c3e50")
        ax.set_xlim(-0.3, lim_x)
        ax.set_ylim(-0.3, lim_y)
        ax.set_xlabel("OFF-Scan Counterpart Score (σ)")
        ax.set_ylabel("ON 2nd-Scan Max Score (σ)")
        ax.set_title(title)
        ax.legend(loc="lower right" if "G4" in title or "G3" in title else "upper right", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N28 All 50 Stars ON vs OFF Scores Across 6,400 S-Band Blocks (0 Stage 2 Triggers, 16/16 Tails Clear)", fontsize=12.8, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n28_03_50star_g1_g4_on_vs_off.png")


def fig04_allsky_205star_map(n28_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    n22_rows = load_csv(CAT_N22)
    n25_rows = load_csv(CAT_N25)
    n26_rows = load_csv(CAT_N26)

    fig = plt.figure(figsize=(13.8, 7.0))
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, alpha=0.35)

    for rows, lbl, col, mk, sz in [
        (n22_rows, "Spor N22 GBT Waterhole L-Band (100 stars)", "#7f8c8d", "o", 36),
        (n25_rows, "Spor N25 GBT S-Band ETZ/RUWE (30 stars)", "#ff7f0e", "s", 52),
        (n26_rows, "Spor N26 Parkes Southern S-Band (25 stars)", "#2ca02c", "^", 66),
        (n28_rows, "Spor N28 New GBT S-Band Untouched (50 stars)", "#1b6ca8", "D", 56),
    ]:
        ras = np.array([float(r["ra_deg"]) for r in rows])
        decs = np.array([float(r["dec_deg"]) for r in rows])
        x, y = to_aitoff(ras, decs)
        ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.5, label=lbl, zorder=4 if "N28" in lbl or "N26" in lbl else 3)

    # Highlight a few closest N28 exoplanet & neighbor flagships
    hl = {
        "HIP74995": (7, 4),
        "HIP51317": (8, 5),
        "HIP67155": (7, -8),
        "HIP40693": (-58, -10),
        "HIP91919": (7, 4),
    }
    for r in n28_rows:
        if r["star"] in hl:
            x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
            dx, dy = hl[r["star"]]
            ax.annotate(r["common_name"] if len(r["common_name"]) <= 11 else r["star"], (x[0], y[0]), xytext=(dx, dy), textcoords="offset points", fontsize=7.8, fontweight="bold", color="#0d3b66")

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("Historic 205-Star All-Sky Information-Bearing Radio-SETI Census (N22 + N25 + N26 + N28 = 1,230 Scans)", pad=18, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig_n28_04_allsky_205star_sky_map.png")


def fig05_sub1pct_progression(s3: dict) -> None:
    s22 = json.loads(WS22_S3.read_text(encoding="utf-8"))
    s25 = json.loads(WS25_S3.read_text(encoding="utf-8"))
    s26 = json.loads(WS26_S3.read_text(encoding="utf-8"))

    # Progressive milestones for Jeffreys & Uniform f95%
    n22_eff = s22["bayesian_bounds"]["UNIFIED_100_EFF"]
    n25_comb = s25["cohorts"]["COMBINED_LS_130STAR_EFF"]
    n26_sb = s26["cohorts"]["COMBINED_SBAND_NS_55STAR_EFF"]
    n26_all = s26["cohorts"]["COMBINED_ALLSKY_LS_155STAR_EFF"]
    n28_only = s3["cohorts"]["N28_ALL_50_EFF"]
    n28_sb = s3["cohorts"]["COMBINED_SBAND_105STAR_EFF"]
    n28_exo = s3["cohorts"]["COMBINED_ALLSKY_EXO_HOSTS_EFF"]
    n28_205_eff = s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]
    n28_205_raw = s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_RAW"]

    items = [
        ("N28 GBT S-Band\n(50 new, eff=48.78)", n28_only),
        ("N25+N26 S-Band\n(55 stars)", n26_sb),
        ("N22 Waterhole L\n(100 stars)", n22_eff),
        ("All S-Band N+S\n(105 stars)", n28_sb),
        ("All-Sky Exo Hosts\n(113 hosts)", n28_exo),
        ("N22+N25 L+S\n(130 stars)", n25_comb),
        ("N22+N25+N26 L+S\n(155 stars)", n26_all),
        ("N28 ALL-SKY 205 (EFF)\n(n_eff=194.73)", n28_205_eff),
        ("N28 ALL-SKY 205 (RAW)\n(n=205, 19,840 blks)", n28_205_raw),
    ]
    labels = [x[0] for x in items]
    jeff = [x[1]["jeffreys_f95_pct"] for x in items]
    unif = [x[1]["uniform_f95_pct"] for x in items]

    y = np.arange(len(labels))
    h = 0.37
    fig, ax = plt.subplots(figsize=(13.2, 7.2))
    b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%) [k=0]")
    b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%) [k=0]")
    ax.axvline(1.0, color="#c0392b", ls="--", lw=1.6, label="Historic Sub-1% Threshold (f_95 = 1.00%)")

    for bar, val in zip(b1, jeff):
        col = "#900c3f" if val < 1.0 else "#0d3b66"
        tag = "  ★ SUB-1%" if val < 1.0 else ""
        ax.text(val + 0.08, bar.get_y() + bar.get_height() / 2, f"{val:.3f}%{tag}", va="center", ha="left", fontsize=8.3, fontweight="bold", color=col)
    for bar, val in zip(b2, unif):
        ax.text(val + 0.08, bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=8.1, color="#9c640c")

    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 7.2)
    ax.set_xlabel("Bayesian 95% Upper Limit on Transmitting ETI Prevalence f_95 (%)")
    ax.set_title("Breaking the Sub-1% Prevalence Barrier: All-Sky 205-Star L+S Information-SETI Progression")
    ax.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig_n28_05_sub1pct_bayesian_f95.png")


def fig06_cutouts_and_eirp(cat_rows: list[dict[str, str]], npz: np.lib.npyio.NpzFile) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(14.2, 8.2))

    # Top row: Inj G2, Inj G4, Real Quiet REF
    inj_panels = [
        (axes[0, 0], npz["INJ_FINE_CURVED_ORBITAL"][0], "Injected G2 Parabolic Orbital Chirp (A1)"),
        (axes[0, 1], npz["INJ_TEMPORAL_OOK_PACKET_BURST"][0], "Injected G4 OOK Digital Packet Burst (A1)"),
    ]
    ref_keys = sorted(k for k in npz.files if k.startswith("FLAG_"))
    if ref_keys:
        inj_panels.append((axes[0, 2], npz[ref_keys[0]][0], f"Real GBT S-Band Quiet Reference ({ref_keys[0].split('_')[1]} A1)"))
    for ax, arr, ttl in inj_panels:
        sub = arr[:, :220].astype(np.float32)
        vmin, vmax = np.percentile(sub, [2, 99.5])
        im = ax.imshow(sub, aspect="auto", origin="lower", cmap="inferno", vmin=vmin, vmax=vmax)
        ax.set_xlabel("Fine Frequency Bin (2.794 Hz)")
        ax.set_ylabel("Time Integration (0..15)")
        ax.set_title(ttl, fontsize=10.0)
        fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)

    # Bottom left & middle: Top sub-gate tails (G3 & G4 RFI-vetoed)
    tail_g3 = sorted(k for k in npz.files if "_G3_" in k and k.startswith("TAIL_"))[0]
    tail_g4 = sorted(k for k in npz.files if "_G4_" in k and k.startswith("TAIL_"))[0]
    for ax, tk, prefix in [
        (axes[1, 0], tail_g3, "Top Sub-Gate G3 Tail (Thermal Noise)"),
        (axes[1, 1], tail_g4, "Top G4 Tail (OFF-Scan RFI Vetoed)"),
    ]:
        arr = npz[tk][0].astype(np.float32)
        vmin, vmax = np.percentile(arr, [2, 99.5])
        im = ax.imshow(arr, aspect="auto", origin="lower", cmap="viridis", vmin=vmin, vmax=vmax)
        ax.set_xlabel("Fine Frequency Bin (256-ch Cutout)")
        ax.set_ylabel("Time Integration")
        ax.set_title(f"{prefix}: {tk.split('_')[1]}", fontsize=9.8)
        fig.colorbar(im, ax=ax, fraction=0.045, pad=0.03)

    # Bottom right: EIRP sensitivity vs distance across 50 N28 stars
    ax = axes[1, 2]
    exo = [r for r in cat_rows if int(r["n_exoplanets"]) > 0]
    ruwe = [r for r in cat_rows if int(r["n_exoplanets"]) == 0 and float(r["ruwe"]) >= 1.4]
    nbr = [r for r in cat_rows if int(r["n_exoplanets"]) == 0 and float(r["ruwe"]) < 1.4]
    for sub, lbl, col, mk in [
        (exo, "Exoplanet Hosts (24 stars)", "#d62728", "^"),
        (ruwe, "Pre-DR4 High-RUWE >=1.4 (19 stars)", "#2ca02c", "s"),
        (nbr, "Nearest Neighbors (7 stars)", "#1f77b4", "o"),
    ]:
        if sub:
            d = [float(r["dist_pc"]) for r in sub]
            e = [float(r["eirp_w1_gw"]) for r in sub]
            ax.scatter(d, e, s=46, c=col, marker=mk, edgecolor="black", linewidth=0.4, label=lbl, zorder=4)
    ax.axhline(13000.0, color="#555555", ls="--", lw=1.1, label="Arecibo 20 TW Planetary Radar")
    ax.set_yscale("log")
    ax.set_xlabel("Gaia DR3 Distance (pc)")
    ax.set_ylabel("10σ W1 EIRP_min Threshold (GW, log)")
    ax.set_title("Sensitivity Across All 50 Untouched GBT S-Band Stars")
    ax.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N28 Signal Cutouts, Tail Diagnostics, and Distance-Calibrated EIRP Sensitivity", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n28_06_cutouts_and_eirp.png")


def main() -> int:
    s2 = json.loads((RES / "N28_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N28_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES / "N28_CADENCE_SUMMARY.csv")
    cat_rows = load_csv(RES / "N28_50STAR_SBAND_CATALOG.csv")
    diags = load_csv(RES / "N28_BLOCK_DIAGNOSTICS.csv")
    vet_rows = load_csv(RES / "N28_STAGE3_FORENSIC_VETTING.csv")
    npz = np.load(RES / "n28_cutouts.npz")

    fig01_benchmark(s2)
    fig02_rfi_quietness(cad_rows, npz)
    fig03_on_vs_off(diags, vet_rows)
    fig04_allsky_205star_map(cat_rows)
    fig05_sub1pct_progression(s3)
    fig06_cutouts_and_eirp(cat_rows, npz)
    print("[FIG] All 6 300-DPI Spor N28 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
