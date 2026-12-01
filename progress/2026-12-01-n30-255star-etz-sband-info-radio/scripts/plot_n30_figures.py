#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N30 (255-Star Sub-0.8% & Complete GBT S-Band ETZ Census)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS30 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio"
WS28_S3 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_STAGE3_SUMMARY.json"
WS26_S3 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"
WS25_S3 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_STAGE3_SUMMARY.json"
WS22_S3 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_STAGE3_SUMMARY.json"

CAT_N22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
CAT_N25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_CATALOG.csv"
CAT_N26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_25STAR_PARKES_CATALOG.csv"
CAT_N28 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_50STAR_SBAND_CATALOG.csv"

RES = WS30 / "results"
FIG = WS30 / "figures"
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
    trials = load_csv(RES / "N30_INJECTION_BENCHMARK.csv")
    specs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Plasma-\nBroadened"),
        ("FINE_CURVED_ORBITAL", "G2: Curved\nOrbital Chirp"),
        ("FINE_HARMONIC_COMB", "G3: Harmonic\nOFDM Comb"),
        ("TEMPORAL_OOK_PACKET_BURST", "G4: OOK Packet\nBurst"),
    ]
    n30_rates = [100.0 * inj[k]["n30_rate"] for k, _ in specs]
    cls_rates = [100.0 * inj[k]["classical_1bin_rate"] for k, _ in specs]
    labels = [lbl for _, lbl in specs]
    mean_pct = 100.0 * s2["injections"]["n30_mean_completeness"]

    x = np.arange(len(labels))
    w = 0.34
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6), gridspec_kw={"width_ratios": [1.85, 1.0]})

    b1 = ax1.bar(x - w / 2, n30_rates, width=w, color="#1b6ca8", label="N30 4-Channel Blind-Spot v3 (%)")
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
        vals = [max(float(t["g1_snr"]), float(t["g2_snr"]), float(t["g3_comb"]), float(t["g4_snr"]), 0.5) for t in trials if t["morphology"] == fk]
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

    fig.suptitle("Spor N30 Calibration on 50 Untouched GBT 100m S-Band Stars (DSN 2295 + RAS 2695 MHz)", fontsize=13, fontweight="bold", y=1.01)
    _save(fig, "fig_n30_01_sband_4ch_benchmark.png")


def fig02_rfi_quietness(cad_rows: list[dict[str, str]], npz: np.lib.npyio.NpzFile) -> None:
    stars = [r["star"] for r in cad_rows]
    dsn_rfi = [float(r["dsn_rfi_5sig_pct"]) for r in cad_rows]
    ras_rfi = [float(r["ras_rfi_5sig_pct"]) for r in cad_rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.8))
    idx = np.arange(len(stars))
    ax1.plot(idx, dsn_rfi, "o-", ms=4.2, lw=1.2, color="#1f77b4", label=f"DSN 2295 MHz (Mean={np.mean(dsn_rfi):.5f}%)")
    ax1.plot(idx, ras_rfi, "s-", ms=4.2, lw=1.2, color="#2ca02c", label=f"RAS 2695 MHz (Mean={np.mean(ras_rfi):.5f}%)")
    ax1.set_xlabel("Star Index (1–50, Ordered by ETZ / Exoplanet / High-RUWE)")
    ax1.set_ylabel("Fraction >5σ RFI (% of Clean Channels)")
    ax1.set_ylim(0.0, max(max(dsn_rfi), max(ras_rfi)) * 1.25)
    ax1.set_title("ITU Protected S-Band Window Quietness Across All 50 N30 Stars")
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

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
    ax2.legend(lines, [l.get_label() for l in lines], loc="upper right", frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N30 Record Radio Quietness in Dual ITU S-Band Schelling Windows (300 HDF5 Scans)", fontsize=13, fontweight="bold", y=1.02)
    _save(fig, "fig_n30_02_dsn_ras_rfi_quietness.png")


def fig03_on_vs_off(diags: list[dict[str, str]], cad_rows: list[dict[str, str]]) -> None:
    etz_set = {r["star"] for r in cad_rows if str(r["etz_any_5kyr"]).lower() == "true"}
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
        xs, ys, st_names, is_etz_l = [], [], [], []
        for st, rows in by_star.items():
            best = max(rows, key=lambda r: float(r[con]))
            xs.append(float(best[coff]))
            ys.append(float(best[con]))
            st_names.append(st)
            is_etz_l.append(st in etz_set)
        xs_n = [x for x, ez in zip(xs, is_etz_l) if not ez]
        ys_n = [y for y, ez in zip(ys, is_etz_l) if not ez]
        xs_e = [x for x, ez in zip(xs, is_etz_l) if ez]
        ys_e = [y for y, ez in zip(ys, is_etz_l) if ez]
        ax.scatter(xs_n, ys_n, s=46, color="#1f77b4", alpha=0.82, edgecolor="white", linewidth=0.5, label="48 Exo / High-RUWE N30 Stars", zorder=3)
        if xs_e:
            ax.scatter(xs_e, ys_e, s=110, color="#ffd700", marker="*", edgecolor="black", linewidth=0.6, label="2 Final GBT S-Band ETZ Stars", zorder=5)
        lim_x = max(max(xs) * 1.15, th_off * 1.4, 8.0)
        lim_y = max(max(ys) * 1.18, th_on * 1.25, 10.0)
        xx = np.linspace(0, min(lim_x, lim_y), 50)
        ax.plot(xx, xx, ls=":", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(th_on, color="#c0392b", ls="--", lw=1.2, label=f"ON Gate ({th_on:.1f}σ)")
        ax.axvline(th_off, color="#e67e22", ls="-.", lw=1.2, label=f"OFF Veto ({th_off:.1f}σ)")
        top_idx = np.argsort(ys)[-2:]
        for i, idx_p in enumerate(top_idx):
            ox, oy = (8, 6) if i == 1 else (8, -12)
            if xs[idx_p] > 0.72 * lim_x:
                ox = -62
            ax.annotate(st_names[idx_p], (xs[idx_p], ys[idx_p]), xytext=(ox, oy), textcoords="offset points", fontsize=8.0, fontweight="bold", color="#2c3e50")
        ax.set_xlim(-0.3, lim_x)
        ax.set_ylim(-0.3, lim_y)
        ax.set_xlabel("OFF-Scan Counterpart Score (σ)")
        ax.set_ylabel("ON 2nd-Scan Max Score (σ)")
        ax.set_title(title)
        ax.legend(loc="lower right" if "G4" in title or "G3" in title else "upper right", fontsize=7.8, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N30 All 50 Stars ON vs OFF Scores Across 6,400 S-Band Blocks (0 Stage 2 Triggers, 16/16 Tails Clear)", fontsize=12.8, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n30_03_50star_g1_g4_on_vs_off.png")


def fig04_allsky_255star_map(n30_rows: list[dict[str, str]]) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    n22_rows = load_csv(CAT_N22)
    n25_rows = load_csv(CAT_N25)
    n26_rows = load_csv(CAT_N26)
    n28_rows = load_csv(CAT_N28)

    n25_etz = [r for r in n25_rows if str(r.get("etz_any_5kyr", "")).lower() == "true"]
    n25_non_etz = [r for r in n25_rows if str(r.get("etz_any_5kyr", "")).lower() != "true"]
    n30_etz = [r for r in n30_rows if str(r.get("etz_any_5kyr", "")).lower() == "true"]
    n30_exo = [r for r in n30_rows if str(r.get("etz_any_5kyr", "")).lower() != "true" and int(r["n_exoplanets"]) > 0]
    n30_ruwe = [r for r in n30_rows if str(r.get("etz_any_5kyr", "")).lower() != "true" and int(r["n_exoplanets"]) == 0]

    fig = plt.figure(figsize=(14.0, 7.2))
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, alpha=0.35)

    for rows, lbl, col, mk, sz, zo in [
        (n22_rows, "Spor N22 GBT Waterhole L-Band (100 stars)", "#7f8c8d", "o", 34, 2),
        (n25_non_etz + n28_rows, "Spor N25+N28 GBT S-Band (71 Exo/RUWE stars)", "#1f77b4", "s", 46, 3),
        (n26_rows, "Spor N26 Parkes Southern S-Band (25 stars)", "#2ca02c", "^", 62, 4),
        (n30_exo, f"Spor N30 New GBT S-Band Exoplanet Hosts ({len(n30_exo)} stars)", "#d62728", "D", 66, 5),
        (n30_ruwe, f"Spor N30 New GBT S-Band Pre-DR4 High-RUWE ({len(n30_ruwe)} stars)", "#9b59b6", "P", 74, 5),
        (n25_etz + n30_etz, f"Complete GBT S-Band ETZ ±5 kyr Belt ({len(n25_etz)+len(n30_etz)}/11 stars)", "#ffd700", "*", 170, 6),
    ]:
        if not rows:
            continue
        ras = np.array([float(r["ra_deg"]) for r in rows])
        decs = np.array([float(r["dec_deg"]) for r in rows])
        x, y = to_aitoff(ras, decs)
        ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=zo)

    hl = {
        "HIP33537": (-56, -12),
        "HIP22715": (-54, 10),
        "GJ876": (7, -9),
        "HIP33226": (7, 5),
        "HIP96100": (7, 5),
        "HIP7513": (7, 5),
    }
    for r in n30_rows:
        if r["star"] in hl:
            x, y = to_aitoff(np.array([float(r["ra_deg"])]), np.array([float(r["dec_deg"])]))
            dx, dy = hl[r["star"]]
            lbl = r["common_name"] if len(r["common_name"]) <= 10 and r["common_name"] != r["star"] else r["star"]
            ax.annotate(lbl, (x[0], y[0]), xytext=(dx, dy), textcoords="offset points", fontsize=7.8, fontweight="bold", color="#0d3b66")

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("Sub-0.8% 255-Star All-Sky Fine-Channel Radio-SETI Census & 11/11 Complete GBT S-Band ETZ Belt (1,530 Scans)", pad=18, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.25), ncol=2, frameon=True, facecolor="white", framealpha=0.95)
    _save(fig, "fig_n30_04_allsky_255star_etz_sky_map.png")


def fig05_sub0p8pct_and_etz_f95(s3: dict) -> None:
    s22 = json.loads(WS22_S3.read_text(encoding="utf-8"))
    s25 = json.loads(WS25_S3.read_text(encoding="utf-8"))
    s26 = json.loads(WS26_S3.read_text(encoding="utf-8"))
    s28 = json.loads(WS28_S3.read_text(encoding="utf-8"))

    # Panel 1: All-Sky Fine-Channel Sub-0.8% progression
    items_all = [
        ("N22 Waterhole L\n(100 stars)", s22["bayesian_bounds"]["UNIFIED_100_EFF"]),
        ("N22+N25 L+S\n(130 stars)", s25["cohorts"]["COMBINED_LS_130STAR_EFF"]),
        ("N22+N25+N26 L+S\n(155 stars)", s26["cohorts"]["COMBINED_ALLSKY_LS_155STAR_EFF"]),
        ("N28 ALL-SKY 205 (EFF)\n(n_eff=194.73)", s28["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]),
        ("N28 ALL-SKY 205 (RAW)\n(n=205)", s28["cohorts"]["COMBINED_ALLSKY_LS_205STAR_RAW"]),
        ("N30 ALL-SKY 255 (EFF)\n(n_eff=" + f"{s3['cohorts']['COMBINED_ALLSKY_LS_255STAR_EFF']['n_eff']:.2f})", s3["cohorts"]["COMBINED_ALLSKY_LS_255STAR_EFF"]),
        ("N30 ALL-SKY 255 (RAW)\n(N=255, 26,240 blks)", s3["cohorts"]["COMBINED_ALLSKY_LS_255STAR_RAW"]),
    ]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 6.8), gridspec_kw={"width_ratios": [1.15, 1.0]})

    for ax, items, xlim_v, thr, thr_lbl, title in [
        (
            ax1, items_all, 7.2, 0.8, "Sub-0.80% Milestone (0.80%)",
            "All-Sky 255-Star L+S Prevalence Ladder (< 0.80%)"
        ),
        (
            ax2,
            [
                ("Complete BL GBT S-Band\nETZ ±5 kyr (11/11 stars)", s3["cohorts"]["COMBINED_ETZ_5KYR_11STAR_EFF"]),
                ("N30 Exo Hosts\n(15 hosts, 29 planets)", s3["cohorts"]["N30_EXO_HOSTS_EFF"]),
                ("N30 High-RUWE >=1.4\n(36 Pre-DR4 targets)", s3["cohorts"]["N30_HIGH_RUWE_PRE_DR4_EFF"]),
                ("N30 Full Cohort\n(50 GBT S-band stars)", s3["cohorts"]["N30_ALL_50_EFF"]),
                ("All S-Band N+S\n(155 S-band stars)", s3["cohorts"]["COMBINED_SBAND_155STAR_EFF"]),
                ("All-Sky Exo Hosts\n(128 confirmed hosts)", s3["cohorts"]["COMBINED_ALLSKY_EXO_HOSTS_EFF"]),
            ],
            31.0, None, None,
            "Targeted Sub-Cohorts (11/11 Complete ETZ & 128 Exo Hosts)"
        ),
    ]:
        labels = [x[0] for x in items]
        jeff = [x[1]["jeffreys_f95_pct"] for x in items]
        unif = [x[1]["uniform_f95_pct"] for x in items]
        y = np.arange(len(labels))
        h = 0.37
        b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%) [k=0]")
        b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%) [k=0]")
        if thr is not None:
            ax.axvline(thr, color="#c0392b", ls="--", lw=1.6, label=thr_lbl)
            ax.axvline(1.0, color="#555555", ls=":", lw=1.2, label="1.00% Threshold")
        for bar, val in zip(b1, jeff):
            col = "#900c3f" if (thr is not None and val < thr) else "#0d3b66"
            tag = "  ★ SUB-0.8%" if (thr is not None and val < thr) else ""
            ax.text(val + (0.09 if xlim_v < 10 else 0.35), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%{tag}", va="center", ha="left", fontsize=8.0, fontweight="bold", color=col)
        for bar, val in zip(b2, unif):
            ax.text(val + (0.09 if xlim_v < 10 else 0.35), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=7.9, color="#9c640c")
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(0, xlim_v)
        ax.set_xlabel("Bayesian 95% Upper Limit f_95 (%)")
        ax.set_title(title)
        ax.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N30 Bayesian Prevalence Bounds: Breaking < 0.80% Across 255 Stars & 11/11 Complete GBT S-Band ETZ", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n30_05_sub0p8pct_and_etz_f95.png")


def fig06_cutouts_and_eirp(cat_rows: list[dict[str, str]], npz: np.lib.npyio.NpzFile) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(14.2, 8.2))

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

    ax = axes[1, 2]
    etz = [r for r in cat_rows if str(r["etz_any_5kyr"]).lower() == "true"]
    exo = [r for r in cat_rows if str(r["etz_any_5kyr"]).lower() != "true" and int(r["n_exoplanets"]) > 0]
    ruwe = [r for r in cat_rows if str(r["etz_any_5kyr"]).lower() != "true" and int(r["n_exoplanets"]) == 0]
    for sub, lbl, col, mk, sz in [
        (exo, f"Exoplanet Hosts ({len(exo)} stars)", "#d62728", "^", 48),
        (ruwe, f"Pre-DR4 High-RUWE / NSS ({len(ruwe)} stars)", "#2ca02c", "s", 46),
        (etz, f"ETZ ±5 kyr ({len(etz)} stars)", "#ffd700", "*", 115),
    ]:
        if sub:
            d = [float(r["dist_pc"]) for r in sub]
            e = [float(r["eirp_w1_gw"]) for r in sub]
            ax.scatter(d, e, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.45, label=lbl, zorder=4 if mk != "*" else 6)
    ax.axhline(13000.0, color="#555555", ls="--", lw=1.1, label="Arecibo 20 TW Planetary Radar")
    ax.set_yscale("log")
    ax.set_xlabel("Gaia DR3 Distance (pc)")
    ax.set_ylabel("10σ W1 EIRP_min Threshold (GW, log)")
    ax.set_title("Sensitivity Across All 50 Untouched GBT S-Band Stars")
    ax.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor="white", framealpha=0.92)

    fig.suptitle("Spor N30 Signal Cutouts, Tail Diagnostics, and Distance-Calibrated EIRP Sensitivity", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n30_06_cutouts_and_eirp.png")


def main() -> int:
    s2 = json.loads((RES / "N30_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N30_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cad_rows = load_csv(RES / "N30_CADENCE_SUMMARY.csv")
    cat_rows = load_csv(RES / "N30_50STAR_SBAND_CATALOG.csv")
    diags = load_csv(RES / "N30_BLOCK_DIAGNOSTICS.csv")
    npz = np.load(RES / "n30_cutouts.npz")

    fig01_benchmark(s2)
    fig02_rfi_quietness(cad_rows, npz)
    fig03_on_vs_off(diags, cad_rows)
    fig04_allsky_255star_map(cat_rows)
    fig05_sub0p8pct_and_etz_f95(s3)
    fig06_cutouts_and_eirp(cat_rows, npz)
    print("[FIG] All 6 300-DPI Spor N30 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
