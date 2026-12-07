#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI figures for Spor N42
(Gaia DR4 600-Star All-Sky L+S+C+X Fine-Channel Radio-SETI & Stage 3B BLC1 Forensics).
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS42 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio"
WS22_S3 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_STAGE3_SUMMARY.json"
WS25_S3 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_STAGE3_SUMMARY.json"
WS26_S3 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"
WS28_S3 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_STAGE3_SUMMARY.json"
WS30_S3 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_STAGE3_SUMMARY.json"
WS31_S3 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_STAGE3_SUMMARY.json"
WS34_S3 = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_STAGE3_SUMMARY.json"
WS36_S3 = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/results/N36_STAGE3_SUMMARY.json"
WS41_S3 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics/results/N41_STAGE3_SUMMARY.json"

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
    ("N39", ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json"),
]

RES = WS42 / "results"
FIG = WS42 / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 9.8,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.0,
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
    out = FIG / name
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    print(f"[FIG] Saved {name} ({out.stat().st_size // 1024} KB)", flush=True)


def fig01_allsky_600star_footprint(cat_rows: list[dict[str, str]], s3: dict) -> None:
    def to_aitoff(ra_deg: np.ndarray, dec_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ra_wrap = ((ra_deg + 180.0) % 360.0) - 180.0
        return -np.radians(ra_wrap), np.radians(dec_deg)

    prior_groups: dict[str, dict[str, tuple[float, float]]] = {}
    all_coords: dict[str, tuple[float, float]] = {}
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
                coord = (float(ra_v), float(dec_v))
                prior_groups.setdefault(grp, {})[nm] = coord
                all_coords[nm] = coord

    for r in cat_rows:
        all_coords[r["star"]] = (float(r["ra_deg"]), float(r["dec_deg"]))

    n42_l = [r for r in cat_rows if r["band_family"] == "GBT_L"]
    n42_s = [r for r in cat_rows if r["band_family"] == "GBT_S"]
    n42_c = [r for r in cat_rows if r["band_family"] == "GBT_C"]

    fig = plt.figure(figsize=(14.6, 10.6))
    gs = fig.add_gridspec(2, 1, height_ratios=[2.35, 1.05], hspace=0.58)
    ax = fig.add_subplot(gs[0], projection="aitoff")
    ax.grid(True, alpha=0.35)

    for grp, lbl, col, mk, sz, zo in [
        ("N11A+N13", "Prior N11A–N22 GBT L-Band (104 stars)", "#85929e", "o", 24, 2),
        ("N22", None, "#85929e", "o", 24, 2),
        ("N25+N28+N30", "Prior N25/N28/N30 GBT S-Band (130 stars)", "#5dade2", "s", 26, 3),
        ("N26", "Prior N26/N31/N34/N39 Parkes S (100 stars)", "#58d68d", "^", 38, 4),
        ("N31", "Prior N31+N34 DR4 L+S GBT (120 stars)", "#af7ac5", "P", 32, 4),
        ("N34", None, "#af7ac5", "P", 32, 4),
        ("N36", "Prior N36 GBT C+X (26 stars)", "#16a085", "v", 42, 5),
        ("N39", "Prior N39 DR4 L+S+Pks (69 stars)", "#f39c12", "D", 38, 5),
    ]:
        pts = list(prior_groups.get(grp, {}).values())
        if pts:
            ras = np.array([p[0] for p in pts])
            decs = np.array([p[1] for p in pts])
            x, y = to_aitoff(ras, decs)
            ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.35, alpha=0.72, label=lbl, zorder=zo)

    for rows, lbl, col, mk, sz, zo in [
        (n42_l, f"Spor N42 GBT L-Band ({len(n42_l)} new)", "#c0392b", "o", 56, 7),
        (n42_s, f"Spor N42 GBT S-Band ({len(n42_s)} new)", "#1f618d", "s", 56, 7),
        (n42_c, f"Spor N42 GBT C-Band ({len(n42_c)} new)", "#d4ac0d", "*", 140, 8),
    ]:
        if rows:
            ras = np.array([float(r["ra_deg"]) for r in rows])
            decs = np.array([float(r["dec_deg"]) for r in rows])
            x, y = to_aitoff(ras, decs)
            ax.scatter(x, y, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, label=lbl, zorder=zo)

    # Highlight the 3 unresolved ETI candidates across all 600 stars
    unr_info = [
        ("HIP44722", "HIP44722 (N39/N41 GBT_S, k=1 prior)", (14, -18)),
        ("HIP43726", "HIP43726 (N42 DR4 Exo GBT_L)", (14, 14)),
        ("HIP108156", "HIP108156 (N42 GBT_L)", (-108, -22)),
    ]
    unr_pts = [all_coords[nm] for nm, _, _ in unr_info if nm in all_coords]
    if unr_pts:
        ux, uy = to_aitoff(np.array([p[0] for p in unr_pts]), np.array([p[1] for p in unr_pts]))
        ax.scatter(ux, uy, s=220, facecolors="none", edgecolors="#900c3f", linewidths=2.0, label="3 Unresolved ETI Candidates (k=3/600)", zorder=10)
        for (nm, txt, (ox, oy)) in unr_info:
            if nm in all_coords:
                px, py = to_aitoff(np.array([all_coords[nm][0]]), np.array([all_coords[nm][1]]))
                ax.annotate(
                    txt, (px[0], py[0]), xytext=(ox, oy), textcoords="offset points",
                    fontsize=7.8, fontweight="bold", color="#7b241c",
                    arrowprops={"arrowstyle": "->", "lw": 0.9, "color": "#7b241c"},
                    bbox={"boxstyle": "round,pad=0.18", "facecolor": "#fdf2e9", "edgecolor": "#900c3f", "lw": 0.6, "alpha": 0.94},
                    zorder=11,
                )

    ax.axhline(0.0, color="#666666", ls="--", lw=0.9)
    ax.set_title("Gaia DR4 600-Star All-Sky L+S+C+X Fine-Channel Radio-SETI Footprint (3,720 Scans, 72,896 Blocks)", pad=24, fontweight="bold")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.29), ncol=3, fontsize=7.6, frameon=True, facecolor="white", framealpha=0.95)

    ax_b = fig.add_subplot(gs[1])
    comb_n = int(s3["combined_north_gbt_stars_total"])
    comb_pk = int(s3["combined_south_parkes_stars_total"])
    comb_l = int(s3["combined_lband_stars_total"])
    comb_s = int(s3["combined_sband_stars_total"])
    comb_c = int(s3["combined_cband_cadences_total"])
    comb_x = int(s3["combined_xband_cadences_total"])

    bars_spec = [
        ("GBT North\nTotal", 400, len(cat_rows), "#c0392b"),
        ("Parkes South\nS-Band", 100, 0, "#27ae60"),
        ("All-Sky\nL-Band", comb_l - len(n42_l), len(n42_l), "#e74c3c"),
        ("All-Sky\nS-Band", comb_s - len(n42_s), len(n42_s), "#1f618d"),
        ("All-Sky\nC-Band Cad.", comb_c - len(n42_c), len(n42_c), "#d4ac0d"),
        ("All-Sky\nX-Band Cad.", comb_x, 0, "#16a085"),
    ]
    xb = np.arange(len(bars_spec))
    pr_v = [b[1] for b in bars_spec]
    nw_v = [b[2] for b in bars_spec]
    cols_b = [b[3] for b in bars_spec]
    ax_b.bar(xb, pr_v, width=0.52, color="#bdc3c7", edgecolor="black", linewidth=0.6)
    ax_b.bar(xb, nw_v, bottom=pr_v, width=0.52, color=cols_b, edgecolor="black", linewidth=0.6, alpha=0.90)
    handles = [
        Patch(facecolor="#bdc3c7", edgecolor="black", label="Prior N11A–N41 Baseline (500 stars: 400 GBT + 100 Parkes)"),
        Patch(facecolor="#c0392b", edgecolor="black", label=f"Spor N42 GBT Expansion (+{len(cat_rows)} -> {comb_n} GBT / 600 total)"),
        Patch(facecolor="#27ae60", edgecolor="black", label=f"Parkes South Baseline ({comb_pk} stars, k=0)"),
    ]
    for i, (pr, nw) in enumerate(zip(pr_v, nw_v)):
        lbl_txt = f"{pr} + {nw} = {pr + nw}" if nw > 0 else f"{pr}"
        ax_b.text(i, pr + nw + 8, lbl_txt, ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#222222")
    ax_b.set_xticks(xb)
    ax_b.set_xticklabels([b[0] for b in bars_spec])
    ax_b.set_ylim(0, max(p + n for p, n in zip(pr_v, nw_v)) + 75)
    ax_b.set_ylabel("Unique Stars / Cadences")
    ax_b.set_title(f"Cumulative 600-Star Multi-Band & Telescope Coverage (20 New Southern-Dec dec<0° Stars in GBT N42)")
    ax_b.legend(handles=handles, loc="upper right", ncol=1, fontsize=8.0, frameon=True, facecolor="white", framealpha=0.95)

    _save(fig, "fig_n42_01_allsky_600star_footprint.png")


def fig02_benchmark(s2: dict) -> None:
    bm = s2["benchmark"]
    pm = bm["per_morphology"]
    order = [
        ("NULL_NOISE_FPR", "Null-Noise\nFalse Positives"),
        ("GAJJAR_PLASMA_10_350HZ", "Gajjar Plasma\n10–350 Hz Broad."),
        ("FINE_CURVED_ORBITAL", "Curved Orbital\nParabolic Dechirp"),
        ("FINE_HARMONIC_COMB", "Fine Harmonic\nSpectral Comb"),
        ("TEMPORAL_OOK_PACKET_BURST", "Temporal OOK\nPacket Burst"),
    ]
    labels = [x[1] for x in order] + ["Mean 4-Ch\nSignal Recall"]
    n42_vals = [pm[k]["n42_recall_pct"] for k, _ in order] + [bm["mean_4ch_recall_pct"]]
    cls_vals = [pm[k]["classical_1bin_pct"] for k, _ in order] + [bm["classical_1bin_completeness_pct"]]

    x = np.arange(len(labels))
    w = 0.36
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), gridspec_kw={"width_ratios": [1.35, 1.0]})

    b1 = ax1.bar(x - w / 2, n42_vals, width=w, color=["#27ae60"] + ["#1b6ca8"] * 4 + ["#0b5345"], edgecolor="black", linewidth=0.6, label="Spor N42 4-Channel Blind Kernel (G1–G4)")
    b2 = ax1.bar(x + w / 2, cls_vals, width=w, color="#95a5a6", edgecolor="black", linewidth=0.6, label="Classical 1-Bin >=10σ Search")
    for bar, val, idx in zip(b1, n42_vals, range(len(n42_vals))):
        tag = f"{val:.2f}%" if idx == 0 else f"{val:.1f}%"
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 1.8, tag, ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#0b5345" if idx == 5 else "#111111")
    for bar, val in zip(b2, cls_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 1.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.0, color="#555555")
    ax1.axhline(94.25, color="#0b5345", ls="--", lw=1.2, alpha=0.75, label="Observed Mean Signal Recall (94.25%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylim(0, 130)
    ax1.set_ylabel("Detection / False-Positive Rate (%)")
    ax1.set_title(f"2,000 Real-Noise Calibration Trials Across 100 Quiet GBT Tiles")
    ax1.legend(loc="upper left", ncol=2, fontsize=7.6, frameon=True, facecolor="white", framealpha=0.95)

    sig_keys = [x[0] for x in order[1:]]
    sig_lbls = [x[1] for x in order[1:]]
    x2 = np.arange(len(sig_keys))
    for ch_key, lbl, col, off_x in [
        ("g1_hits", "G1 Gajjar Plasma", "#1b6ca8", -0.27),
        ("g2_hits", "G2 Parabolic Dechirp", "#8e44ad", -0.09),
        ("g3_hits", "G3 Spectral Comb v2", "#d4ac0d", 0.09),
        ("g4_hits", "G4 Temporal OOK", "#c0392b", 0.27),
    ]:
        vals = [100.0 * pm[k][ch_key] / float(pm[k]["n_trials"]) for k in sig_keys]
        bars = ax2.bar(x2 + off_x, vals, width=0.17, color=col, edgecolor="black", linewidth=0.5, label=lbl)
        for bar, v in zip(bars, vals):
            if v >= 5.0:
                ax2.text(bar.get_x() + bar.get_width() / 2, v + 1.4, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(sig_lbls)
    ax2.set_ylim(0, 124)
    ax2.set_ylabel("Single-Channel Fire Rate (%)")
    ax2.set_title("Per-Channel Specialization Across Signal Morphologies")
    ax2.legend(loc="upper left", ncol=2, fontsize=7.8, frameon=True, facecolor="white", framealpha=0.95)

    fig.suptitle("Spor N42 Blind Injection Calibration: 94.25% Mean 4-Channel Recall vs 0.00% Null FPR & 0.00% Classical 1-Bin", fontsize=12.2, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n42_02_injection_benchmark_4ch.png")


def fig03_stage3b_blc1_vetting(vet_rows: list[dict[str, str]], s3: dict) -> None:
    vc = s3["verdict_counts"]
    cats = [
        ("RAW_HDF5_OFF_SCAN_RFI_CONFIRMED", "Raw HDF5 Fixed-OFF RFI\n(>=10σ in B1/C1/D1 OFF)", "#2c3e50"),
        ("BLC1_F1_DRIFT_PROJECTED_OFF_RFI", "BLC1 F1 Drift-Projected\nOFF Tube RFI", "#2980b9"),
        ("BLC1_F2_SKY_SEPARATED_PEER_RFI", "BLC1 F2 Same-Session\nSky Peer RFI", "#8e44ad"),
        ("UNRESOLVED_ETI_CANDIDATE", "Unresolved ETI Candidate\n(Zero Forced Negatives)", "#c0392b"),
    ]
    labels = [c[1] for c in cats]
    vals = [int(vc.get(c[0], 0)) for c in cats]
    cols = [c[2] for c in cats]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.9), gridspec_kw={"width_ratios": [1.0, 1.35]})

    y = np.arange(len(labels))
    bars = ax1.barh(y, vals, height=0.55, color=cols, edgecolor="black", linewidth=0.7)
    for bar, v in zip(bars, vals):
        ax1.text(v + 0.4, bar.get_y() + bar.get_height() / 2, f"{v} ({100.0*v/max(1, len(vet_rows)):.1f}%)", va="center", ha="left", fontsize=9.2, fontweight="bold")
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(vals) + 6.5)
    ax1.set_xlabel("Stage 2 Triggers Count (Total = 35)")
    ax1.set_title("Stage 3B BLC1-Grade Disposition (All 35 Triggers in GBT L-Band)")

    # Right panel: ON 2nd score vs max(raw_off, f1_off, f2_peer)
    color_map = {
        "RAW_HDF5_OFF_SCAN_RFI_CONFIRMED": ("#2c3e50", "o", "Proven Fixed-OFF RFI (20)"),
        "BLC1_F1_DRIFT_PROJECTED_OFF_RFI": ("#2980b9", "s", "Proven BLC1 F1 Drift-OFF RFI (8)"),
        "BLC1_F2_SKY_SEPARATED_PEER_RFI": ("#8e44ad", "^", "Proven BLC1 F2 Same-Session Peer RFI (4)"),
        "UNRESOLVED_ETI_CANDIDATE": ("#c0392b", "*", "Unresolved ETI Candidate (3 trig / 2 stars)"),
    }
    plotted_lbls = set()
    pts_all = []
    for r in vet_rows:
        v = r["forensic_verdict"]
        col, mk, lbl = color_map[v]
        on_v = float(r["snr_on_2nd"])
        ev_max = max(
            float(r["raw_off_loc_max"] or 0.0),
            float(r["f1_off_top4_max"] or 0.0),
            float(r["f2_peer_top4_max"] or 0.0),
        )
        sz = 160 if v == "UNRESOLVED_ETI_CANDIDATE" else 56
        zo = 8 if v == "UNRESOLVED_ETI_CANDIDATE" else 4
        ax2.scatter(ev_max, on_v, s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.55, zorder=zo, label=(lbl if lbl not in plotted_lbls else None))
        plotted_lbls.add(lbl)
        pts_all.append((r, ev_max, on_v))

    ax2.axvline(10.0, color="#2c3e50", ls="--", lw=1.1, label="Fixed-OFF / F1-F2 Veto Line (~8.5–10σ)")
    ax2.set_xscale("symlog", linthresh=5.0)
    ax2.set_yscale("symlog", linthresh=5.0)
    ax2.set_xlim(1.5, 65.0)
    ax2.set_ylim(5.0, 320.0)
    ax2.set_xlabel("Max Proven OFF / F1-Drift / F2-Peer Score (σ, symlog)")
    ax2.set_ylabel("Discovery ON 2nd-Scan Score (σ, symlog)")
    ax2.set_title("ON Discovery S/N vs Live HDF5 Forensic Counterpart Evidence")
    ax2.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor="white", framealpha=0.95)

    # Annotate key points without collisions
    unres = [p for p in pts_all if p[0]["forensic_verdict"] == "UNRESOLVED_ETI_CANDIDATE"]
    ann_specs = []
    if len(unres) >= 3:
        unres_sorted = sorted(unres, key=lambda p: p[2])
        ann_specs.append((unres_sorted[0], "HIP43726 (7.2σ & 7.7σ, F2 peers 5.4–5.8σ)", (14, -22)))
        ann_specs.append((unres_sorted[2], "HIP108156 (12.3σ ON, 9.65σ OFF @ HI 1420.005 MHz)", (-155, 22)))
    top_rfi = max([p for p in pts_all if p[0]["forensic_verdict"] != "UNRESOLVED_ETI_CANDIDATE"], key=lambda p: p[2])
    ann_specs.append((top_rfi, f"{top_rfi[0]['star']} OH 1666.99 MHz\n({top_rfi[2]:.1f}σ ON, {top_rfi[1]:.1f}σ OFF)", (-180, -14)))
    for (r, x_p, y_p), txt, (ox, oy) in ann_specs:
        ax2.annotate(
            txt, (x_p, y_p), xytext=(ox, oy), textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#222222",
            arrowprops={"arrowstyle": "->", "lw": 0.75, "color": "#444444"},
            bbox={"boxstyle": "round,pad=0.16", "facecolor": "white", "edgecolor": "#888888", "alpha": 0.92},
            zorder=10,
        )

    s3b = s3["stage3b_raw_forensics_summary"]
    fig.suptitle(f"Spor N42 Inline Stage 3B BLC1-Grade Forensics: {s3b['scans_streamed_in_ram']} Raw HDF5 Scans Streamed ({s3b['bytes_streamed_in_ram']/1e9:.2f} GB) -> 32 Proven RFI, 3 Unresolved", fontsize=12.0, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n42_03_stage3b_blc1_vetting_matrix.png")


def fig04_subgate_tails(diags: list[dict[str, str]], cat_rows: list[dict[str, str]], s3: dict) -> None:
    bf_map = {r["star"]: r["band_family"] for r in cat_rows}
    by_star: dict[str, list[dict[str, str]]] = {}
    for d in diags:
        by_star.setdefault(d["star"], []).append(d)

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.6))
    specs = [
        (axes[0, 0], "g1_on2", "g1_off", 14.0, 5.5, "G1 Gajjar Plasma-Broadened (per-star max across 128 blocks)"),
        (axes[0, 1], "g2_on2", "g2_off", 14.0, 5.5, "G2 Parabolic Orbital Dechirp (per-star max across 128 blocks)"),
        (axes[1, 0], "comb_on2", "comb_off_max", 14.0, 8.0, "G3 Fine Spectral Comb v2 (per-star max, 0 Stage-2 triggers)"),
        (axes[1, 1], "g4_on2", "g4_off", 6.8, 5.5, "G4 Temporal OOK / Packet Burst (23 Stage-2 triggers in GBT_L)"),
    ]

    for ax, con, coff, th_on, th_off, title in specs:
        xs, ys, st_names, btags = [], [], [], []
        for st, rows in by_star.items():
            best = max(rows, key=lambda r: float(r[con]))
            xs.append(float(best[coff]))
            ys.append(float(best[con]))
            st_names.append(st)
            btags.append(bf_map.get(st, "GBT_L"))
        for tg, lbl, col, mk, sz, zo in [
            ("GBT_L", "GBT L-Band (61 stars)", "#c0392b", "o", 40, 3),
            ("GBT_S", "GBT S-Band (38 stars)", "#1f618d", "s", 40, 4),
            ("GBT_C", "GBT C-Band (1 star)", "#d4ac0d", "*", 110, 5),
        ]:
            px = [x for x, b in zip(xs, btags) if b == tg]
            py = [y for y, b in zip(ys, btags) if b == tg]
            if px:
                ax.scatter(px, py, s=sz, color=col, marker=mk, edgecolor="black", linewidth=0.45, alpha=0.86, label=lbl, zorder=zo)

        lim_x = max(max(xs) * 1.4, th_off * 2.5, 30.0)
        lim_y = max(max(ys) * 1.5, th_on * 2.5, 30.0)
        xx = np.logspace(-0.3, math.log10(min(lim_x, lim_y)), 60)
        ax.plot(xx, xx, ls=":", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(th_on, color="#c0392b", ls="--", lw=1.2, label=f"ON Gate ({th_on:.1f}σ)")
        ax.axvline(th_off, color="#e67e22", ls="-.", lw=1.2, label=f"OFF Veto ({th_off:.1f}σ)")
        ax.set_xscale("symlog", linthresh=5.0)
        ax.set_yscale("symlog", linthresh=5.0)

        top_idx = np.argsort(ys)[-2:]
        ann_cfg = [
            (int(top_idx[1]), (-88, -16)),
            (int(top_idx[0]), (10, -14)),
        ]
        if "G3" in title:
            ann_cfg = [
                (int(top_idx[1]), (-52, 16)),
                (int(top_idx[0]), (-94, -22)),
            ]
        for idx_p, (ox, oy) in ann_cfg:
            if xs[idx_p] < 4.0 and ox < 0:
                ox = 12
            ax.annotate(
                f"{st_names[idx_p]} ({ys[idx_p]:.1f}σ)", (xs[idx_p], ys[idx_p]), xytext=(ox, oy), textcoords="offset points",
                fontsize=7.5, fontweight="bold", color="#2c3e50",
                arrowprops={"arrowstyle": "-", "lw": 0.6, "color": "#555555"},
                bbox={"boxstyle": "round,pad=0.12", "facecolor": "white", "edgecolor": "none", "alpha": 0.85},
            )
        ax.set_xlim(-0.2, lim_x)
        ax.set_ylim(-0.2, lim_y)
        ax.set_xlabel("Matched OFF-Scan Score (σ, symlog)")
        ax.set_ylabel("ON 2nd-Scan Max Score (σ, symlog)")
        ax.set_title(title)
        leg_loc = "lower right" if "G3" not in title else "upper left"
        ax.legend(loc=leg_loc, fontsize=7.5, frameon=True, facecolor="white", framealpha=0.94)

    fig.suptitle("Spor N42 All 100 DR4 Stars (12,800 Fine Blocks): Per-Star Peak ON vs OFF & Audited 16/16 Sub-Gate Tails", fontsize=12.4, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.965])
    _save(fig, "fig_n42_04_subgate_tail_distribution.png")


def fig05_prevalence_trajectory(s3: dict) -> None:
    s22 = json.loads(WS22_S3.read_text(encoding="utf-8"))
    s25 = json.loads(WS25_S3.read_text(encoding="utf-8"))
    s26 = json.loads(WS26_S3.read_text(encoding="utf-8"))
    s28 = json.loads(WS28_S3.read_text(encoding="utf-8"))
    s30 = json.loads(WS30_S3.read_text(encoding="utf-8"))
    s31 = json.loads(WS31_S3.read_text(encoding="utf-8"))
    s34 = json.loads(WS34_S3.read_text(encoding="utf-8"))
    s36 = json.loads(WS36_S3.read_text(encoding="utf-8"))
    s41 = json.loads(WS41_S3.read_text(encoding="utf-8"))

    c = s3["cohorts"]
    k600 = int(c["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["k_unresolved"])
    items_all = [
        ("N22 Waterhole L (100, k=0)", s22["bayesian_bounds"]["UNIFIED_100_EFF"]),
        ("N25 L+S (130, k=0)", s25["cohorts"]["COMBINED_LS_130STAR_EFF"]),
        ("N26 All-Sky L+S (155, k=0)", s26["cohorts"]["COMBINED_ALLSKY_LS_155STAR_EFF"]),
        ("N28 Sub-1% L+S (205, k=0)", s28["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]),
        ("N30 Sub-0.8% (255, k=0)", s30["cohorts"]["COMBINED_ALLSKY_LS_255STAR_EFF"]),
        ("N31 DR4 Sub-0.7% (305, k=0)", s31["cohorts"]["COMBINED_ALLSKY_LS_305STAR_EFF"]),
        ("N34 DR4 Sub-0.5% (405, k=0)", s34["cohorts"]["COMBINED_ALLSKY_LS_405STAR_EFF"]),
        ("N36 L+S+C+X (431, k=0)", s36["cohorts"]["COMBINED_ALLSKY_LSCX_431STAR_EFF"]),
        ("N41 Post-BLC1 (500, k=1)", s41["cohorts"]["COMBINED_ALLSKY_LSCX_500STAR_EFF"]),
        (f"N42 600 L+S+C+X (EFF, k={k600})", c["COMBINED_ALLSKY_LSCX_600STAR_EFF"]),
        (f"N42 600 L+S+C+X (RAW, k={k600})", c["COMBINED_ALLSKY_LSCX_600STAR_RAW"]),
    ]

    right_items = [
        (f"N42 GBT S-Band (38, k={c['N42_GBT_S_EFF']['k_unresolved']})", c["N42_GBT_S_EFF"]),
        (f"N42 GBT L-Band (61, k={c['N42_GBT_L_EFF']['k_unresolved']})", c["N42_GBT_L_EFF"]),
        (f"N42 Full Cohort (100, k={c['N42_ALL_100_EFF']['k_unresolved']})", c["N42_ALL_100_EFF"]),
        (f"All-Sky C-Band Cad. (22, k={c['COMBINED_ALLSKY_CBAND_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_CBAND_EFF"]),
        (f"All-Sky X-Band Cad. (25, k={c['COMBINED_ALLSKY_XBAND_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_XBAND_EFF"]),
        (f"South Parkes S (100, k={c['COMBINED_SOUTH_PARKES_100STAR_EFF']['k_unresolved']})", c["COMBINED_SOUTH_PARKES_100STAR_EFF"]),
        (f"All-Sky Exo Hosts (164, k={c['COMBINED_ALLSKY_EXO_FINE_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_EXO_FINE_EFF"]),
        (f"All-Sky L-Band (225, k={c['COMBINED_ALLSKY_LBAND_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_LBAND_EFF"]),
        (f"All-Sky S-Band (348, k={c['COMBINED_ALLSKY_SBAND_EFF']['k_unresolved']})", c["COMBINED_ALLSKY_SBAND_EFF"]),
        (f"North GBT L+S+C+X (500, k={c['COMBINED_NORTH_GBT_500STAR_EFF']['k_unresolved']})", c["COMBINED_NORTH_GBT_500STAR_EFF"]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.6, 7.8), gridspec_kw={"width_ratios": [1.12, 1.0]})

    for ax, items, xlim_v, draw_refs, title in [
        (ax1, items_all, 3.95, True, "600-Star Cumulative All-Sky Prevalence Trajectory (N22 -> N42)"),
        (ax2, right_items, 16.5, False, "Spor N42, Band, Hemispheric & Exoplanet-Host Sub-Cohorts"),
    ]:
        labels = [x[0] for x in items]
        jeff = [x[1]["jeffreys_f95_pct"] for x in items]
        unif = [x[1]["uniform_f95_pct"] for x in items]
        ks = [int(x[1]["k_unresolved"]) for x in items]
        y = np.arange(len(labels))
        h = 0.37
        b1 = ax.barh(y + h / 2, jeff, height=h, color="#1b6ca8", label="Jeffreys 95% Upper Limit (%)")
        b2 = ax.barh(y - h / 2, unif, height=h, color="#f39c12", label="Uniform Bayes 95% Upper Limit (%)")
        if draw_refs:
            ax.axvline(0.33, color="#27ae60", ls="--", lw=1.4, label="600-Star k=0 Ideal Floor (0.33%)")
            ax.axvline(0.81011, color="#8e44ad", ls=":", lw=1.3, label="N41 Baseline k=1 (0.810%)")
        for bar, val, kv in zip(b1, jeff, ks):
            col = "#900c3f" if kv > 0 else "#0d3b66"
            tag = f"  [k={kv}]" if kv > 0 else ""
            ax.text(val + (0.04 if xlim_v < 10 else 0.16), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%{tag}", va="center", ha="left", fontsize=7.7, fontweight="bold", color=col)
        for bar, val in zip(b2, unif):
            ax.text(val + (0.04 if xlim_v < 10 else 0.16), bar.get_y() + bar.get_height() / 2, f"{val:.3f}%", va="center", ha="left", fontsize=7.6, color="#9c640c")
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(0, xlim_v)
        ax.set_ylim(-0.6, len(labels) + 1.5)
        ax.set_xlabel("Bayesian 95% Upper Limit f_95 (%)")
        ax.set_title(title)
        ax.legend(loc="upper right", fontsize=7.9, frameon=True, facecolor="white", framealpha=0.95)

    eff_pct = c["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["jeffreys_f95_pct"]
    blk_pct = c["COMBINED_ALLSKY_72896BLOCKS_EFF"]["jeffreys_f95_pct"]
    fig.suptitle(f"Spor N42 Bayesian Prevalence Across 600 Stars & 72,896 Blocks (k={k600} Unresolved -> f95={eff_pct:.3f}% / {blk_pct:.4f}% per Block)", fontsize=12.4, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n42_05_prevalence_trajectory_600star.png")


def fig06_hemispheric_band_eirp(cat_rows: list[dict[str, str]], s3: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.9))

    for bf, lbl, col, mk, sz in [
        ("GBT_L", "GBT L-Band (61 stars, SEFD=10 Jy)", "#c0392b", "o", 44),
        ("GBT_S", "GBT S-Band (38 stars, SEFD=12 Jy)", "#1f618d", "s", 44),
        ("GBT_C", "GBT C-Band (1 star, SEFD=10 Jy)", "#d4ac0d", "^", 75),
    ]:
        sub = [r for r in cat_rows if r["band_family"] == bf]
        if sub:
            ax1.scatter([float(r["dist_pc"]) for r in sub], [float(r["eirp_w1_gw"]) for r in sub], s=sz, c=col, marker=mk, edgecolor="black", linewidth=0.45, alpha=0.86, label=lbl, zorder=4)

    unres = [r for r in cat_rows if int(r["unresolved_star"]) > 0]
    if unres:
        ax1.scatter([float(r["dist_pc"]) for r in unres], [float(r["eirp_w1_gw"]) for r in unres], s=170, facecolors="none", edgecolors="#900c3f", linewidths=2.0, zorder=6, label="2 N42 Unresolved Targets")
        for r, (ox, oy) in zip(sorted(unres, key=lambda x: float(x["dist_pc"])), [(-78, 22), (8, -22)]):
            ax1.annotate(f"{r['star']} (unres.)", (float(r["dist_pc"]), float(r["eirp_w1_gw"])), xytext=(ox, oy), textcoords="offset points", fontsize=7.8, fontweight="bold", color="#900c3f", arrowprops={"arrowstyle": "->", "lw": 0.7, "color": "#900c3f"})

    nearest = min(cat_rows, key=lambda r: float(r["dist_pc"]))
    ax1.annotate(f"Nearest: {nearest['star']} ({float(nearest['dist_pc']):.2f} pc, {float(nearest['eirp_w1_gw']):.2f} GW)", (float(nearest["dist_pc"]), float(nearest["eirp_w1_gw"])), xytext=(16, 14), textcoords="offset points", fontsize=7.6, fontweight="bold", color="#0b5345", arrowprops={"arrowstyle": "->", "lw": 0.7, "color": "#0b5345"})

    ax1.axhline(13000.0, color="#555555", ls="--", lw=1.1, label="Arecibo 20 TW Planetary Radar (13,000 GW)")
    ax1.set_yscale("log")
    ax1.set_ylim(22.0, 22000.0)
    ax1.set_xlabel("Gaia DR4 / Fallback Distance (pc)")
    ax1.set_ylabel("10σ W1 EIRP_min Sensitivity (GW, log)")
    ax1.set_title("Single-Bin Equivalent EIRP_min Across 100 N42 DR4 Stars")
    ax1.legend(loc="lower right", fontsize=7.5, frameon=True, facecolor="white", framealpha=0.94)

    # Right panel: RFI occupancy per band + cumulative clean BW comparison
    rfi_l = [float(r["mean_rfi_5sig_pct"]) for r in cat_rows if r["band_family"] == "GBT_L"]
    rfi_s = [float(r["mean_rfi_5sig_pct"]) for r in cat_rows if r["band_family"] == "GBT_S"]
    rfi_c = [float(r["mean_rfi_5sig_pct"]) for r in cat_rows if r["band_family"] == "GBT_C"]

    data_bp = [rfi_l, rfi_s, rfi_c]
    bp = ax2.boxplot(data_bp, positions=[0, 1, 2], widths=0.42, patch_artist=True, showfliers=True)
    for patch, col in zip(bp["boxes"], ["#c0392b", "#1f618d", "#d4ac0d"]):
        patch.set_facecolor(col)
        patch.set_alpha(0.65)
        patch.set_edgecolor("black")
    for med in bp["medians"]:
        med.set_color("black")
        med.set_linewidth(1.8)

    for idx_b, (vals_b, lbl_n) in enumerate([(rfi_l, f"n=61\nmed={np.median(rfi_l):.4f}%"), (rfi_s, f"n=38\nmed={np.median(rfi_s):.4f}%"), (rfi_c, f"n=1\n{rfi_c[0]:.4f}%")]):
        ax2.text(idx_b, max(vals_b) + 0.0012, lbl_n, ha="center", va="bottom", fontsize=8.0, fontweight="bold")

    ax2.set_xticks([0, 1, 2])
    ax2.set_xticklabels(["GBT L-Band\n(1420 + 1666 MHz)", "GBT S-Band\n(2295 + 2695 MHz)", "GBT C-Band\n(4462 + 6668 MHz)"])
    ax2.set_ylim(0, max(max(rfi_l), max(rfi_s), max(rfi_c)) + 0.0065)
    ax2.set_ylabel("Mean Dual-Slab >5σ RFI Occupancy (%)")
    ax2.set_title(f"Spectrum Cleanliness & Clean Bandwidth ({s3['combined_allsky_clean_bw_mhz']:.1f} MHz Total)")

    fig.suptitle("Spor N42 Multi-Band Physical Sensitivity & Spectrum Cleanliness Across 100 New DR4 Stars (588.80 MHz N42 BW)", fontsize=12.1, fontweight="bold", y=1.01)
    fig.tight_layout()
    _save(fig, "fig_n42_06_hemispheric_and_band_progress.png")


def main() -> int:
    s2 = json.loads((RES / "N42_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N42_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cat_rows = load_csv(RES / "N42_100STAR_DR4_CATALOG.csv")
    vet_rows = load_csv(RES / "N42_STAGE3_FORENSIC_VETTING.csv")
    diags = load_csv(RES / "N42_BLOCK_DIAGNOSTICS.csv")

    fig01_allsky_600star_footprint(cat_rows, s3)
    fig02_benchmark(s2)
    fig03_stage3b_blc1_vetting(vet_rows, s3)
    fig04_subgate_tails(diags, cat_rows, s3)
    fig05_prevalence_trajectory(s3)
    fig06_hemispheric_band_eirp(cat_rows, s3)
    print("[FIG] All 6 300-DPI Spor N42 figures generated.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
