#!/usr/bin/env python3
"""Generate 6 publication-quality 300-DPI figures for Spor N51 (610-Star / 126.84B Pixels Sub-ms C/X & Exoplanet SETI)."""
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
WS = ROOT / "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio"
INP = ROOT / "inputs_n51_20261213"
RES = WS / "results"
FIG = WS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

PRIOR_SUBMS_MANIFESTS = [
    ROOT / "inputs_n23_20261130/n23_subms_manifest.json",
    ROOT / "inputs_n27_20261130/n27_parkes_subms_manifest.json",
    ROOT / "inputs_n29_20261201/n29_gbt_subms_manifest.json",
    ROOT / "inputs_n32_20261203/n32_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n33_20261203/n33_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n35_20261203/n35_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n37_20261204/n37_gbt_cxband_46cadence_subms_manifest.json",
    ROOT / "inputs_n45_20261211/n45_dr4_124star_subms_manifest.json",
    ROOT / "inputs_n48_20261212/n48_100star_500subms_exo_cx_manifest.json",
]

BAND_COLORS = {
    "GBT_C": "#d95f02",
    "GBT_X": "#1f78b4",
}

plt.rcParams.update({
    "font.size": 10.0,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.0,
    "xtick.labelsize": 9.0,
    "ytick.labelsize": 9.0,
    "legend.fontsize": 8.6,
    "figure.titlesize": 13.0,
    "figure.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 300,
})


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def ra_to_aitoff(ra_deg: np.ndarray) -> np.ndarray:
    lon = np.radians(ra_deg)
    lon = np.where(lon > np.pi, lon - 2.0 * np.pi, lon)
    return -lon


def extract_prior_500_coords() -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    seen = set()
    for p in PRIOR_SUBMS_MANIFESTS:
        if not p.exists():
            continue
        obj = json.loads(p.read_text(encoding="utf-8"))
        items = obj.get("cadences") or obj.get("targets") or obj.get("stars") or []
        for it in items:
            ra = it.get("ra_deg") if it.get("ra_deg") is not None else it.get("ra")
            dec = it.get("dec_deg") if it.get("dec_deg") is not None else it.get("dec")
            if ra is not None and dec is not None:
                k = (round(float(ra), 4), round(float(dec), 4))
                if k not in seen:
                    seen.add(k)
                    pts.append((float(ra), float(dec)))
    return pts


def main() -> None:
    man = json.loads((INP / "n51_110star_610subms_cx_exo_manifest.json").read_text(encoding="utf-8"))
    man_by_star = {c["star"]: c for c in man["cadences"]}
    per_star = load_csv(RES / "N51_PER_STAR_SUMMARY.csv")
    bench = load_csv(RES / "N51_INJECTION_BENCHMARK.csv")
    verdicts = load_csv(RES / "N51_STAGE3_FORENSIC_VERDICTS.csv")
    top16 = load_csv(RES / "N51_TOP16_FORENSIC_VETTING.csv")
    analyzer_sum = json.loads((RES / "N51_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    stage3_sum = json.loads((RES / "N51_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n49_sum = json.loads((ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n46_sum = json.loads((ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n50_sum = json.loads((ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio/results/N50_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    unresolved_set = set(stage3_sum["unresolved_stars_n51_list"])
    proven_rfi_set = {r["star"] for r in verdicts if r["unresolved_eti"] == "0"} - unresolved_set
    prior_pts = extract_prior_500_coords()

    # ------------------------------------------------------------------
    # Fig 1: All-sky 610-Star Sub-ms Aitoff Map + GBT C/X Freq vs Dist
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(14.2, 6.2), constrained_layout=True)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1.0])
    ax1 = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax1.grid(True, linestyle=":", alpha=0.45, color="#888888")

    pr_ra = np.array([x[0] for x in prior_pts])
    pr_dec = np.array([x[1] for x in prior_pts])
    ax1.scatter(
        ra_to_aitoff(pr_ra), np.radians(pr_dec),
        s=18, color="#9aa0a6", alpha=0.50, edgecolors="none",
        label=f"Tidligere N23–N48 sub-ms (n=500)", zorder=2,
    )

    for band in ("GBT_C", "GBT_X"):
        sub = [r for r in per_star if r["band_family"] == band]
        ra = np.array([float(r["ra_deg"]) for r in sub])
        dec = np.array([float(r["dec_deg"]) for r in sub])
        exo = np.array([r["is_exoplanet_host"] == "True" for r in sub])
        ax1.scatter(
            ra_to_aitoff(ra[exo]), np.radians(dec[exo]),
            s=66, marker="o", color=BAND_COLORS[band], edgecolors="black", linewidths=0.7,
            label=f"N51 {band} exoplanet ({int(exo.sum())}) / øvrig ({int((~exo).sum())})", zorder=4,
        )
        if np.any(~exo):
            ax1.scatter(
                ra_to_aitoff(ra[~exo]), np.radians(dec[~exo]),
                s=54, marker="^", color=BAND_COLORS[band], edgecolors="black", linewidths=0.7, zorder=4,
            )

    unr_rows = [r for r in per_star if r["star"] in unresolved_set]
    ax1.scatter(
        ra_to_aitoff(np.array([float(r["ra_deg"]) for r in unr_rows])),
        np.radians(np.array([float(r["dec_deg"]) for r in unr_rows])),
        s=180, facecolors="none", edgecolors="#d62728", linewidths=2.0, zorder=6,
        label=f"Stage 3 uafklarede (k={len(unr_rows)}: HIP106400, HIP84862)",
    )
    offsets_sky = {"HIP106400": (18, 16), "HIP84862": (-72, -24)}
    for r in unr_rows:
        x_pt = float(ra_to_aitoff(np.array([float(r["ra_deg"])]))[0])
        y_pt = math.radians(float(r["dec_deg"]))
        dx, dy = offsets_sky.get(r["star"], (14, 14))
        ax1.annotate(
            f"{r['star']} ({r['band_family']})",
            xy=(x_pt, y_pt), xytext=(dx, dy), textcoords="offset points",
            fontsize=8.2, fontweight="bold", color="#a50f15",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#d62728", alpha=0.92),
            arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.0),
            zorder=7,
        )
    ax1.set_title("All-Sky 610-Stjerne Sub-ms Kort (3.780 Scanninger)", pad=18)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, -0.24), ncol=2, frameon=True, framealpha=0.95)

    # Panel B: Center Frequency vs Distance (showing C-band, X-band & Dual-Regime)
    ax2 = fig.add_subplot(gs[0, 1])
    for band in ("GBT_C", "GBT_X"):
        sub = [r for r in per_star if r["band_family"] == band]
        dists = np.array([float(r["dist_pc"]) for r in sub])
        freqs = np.array([float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3 for r in sub])
        dual = np.array([r["is_dual_regime_fine_subms"] == "True" for r in sub])
        ax2.scatter(dists[dual], freqs[dual], s=58, marker="o", color=BAND_COLORS[band], edgecolors="black", lw=0.65,
                    label=f"{band} Dual-Regime (n={int(dual.sum())})")
        if np.any(~dual):
            ax2.scatter(dists[~dual], freqs[~dual], s=52, marker="s", color=BAND_COLORS[band], alpha=0.65, edgecolors="black", lw=0.6,
                        label=f"{band} Kun Sub-ms (n={int((~dual).sum())})")
    for r in unr_rows:
        d_v = float(r["dist_pc"])
        f_v = float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3
        dx, dy = (12, -16) if r["star"] == "HIP106400" else (12, 12)
        ax2.scatter([d_v], [f_v], s=140, facecolors="none", edgecolors="#d62728", lw=1.8, zorder=6)
        ax2.annotate(r["star"], xy=(d_v, f_v), xytext=(dx, dy), textcoords="offset points",
                     fontsize=8.2, fontweight="bold", color="#a50f15",
                     bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#d62728", alpha=0.92),
                     arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9), zorder=7)
    ax2.axhspan(4.0, 8.35, color="#d95f02", alpha=0.06)
    ax2.axhspan(8.35, 12.0, color="#1f78b4", alpha=0.06)
    ax2.set_xscale("log")
    ax2.set_xlim(6.5, 220)
    ax2.set_ylim(6.0, 12.5)
    ax2.set_xlabel("Afstand d (parsec, log)")
    ax2.set_ylabel("Centerfrekvens (GHz)")
    ax2.set_title("110 GBT C/X Stjerner: Frekvens vs. Afstand (77 Dual-Regime)")
    ax2.grid(True, which="both", linestyle=":", alpha=0.4)
    ax2.legend(loc="lower right", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N51: +110 Urørte GBT C/X Stjerner (55 Exoplaneter, 77 Dual-Regime, 126,84 Mia. Pixels)")
    fig.savefig(FIG / "fig1_n51_610star_sky_and_cx_bands.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 2: 2,000-Trial Stratified Benchmark & GBT C vs X RFI Masking
    # ------------------------------------------------------------------
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.5, 5.2), constrained_layout=True)
    suites = [
        ("P1_PERIODIC_BEACON_FFT", "P1\nFFT"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2\nDisp."),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3\nPakke"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4\nPPM"),
        ("NULL_NOISE_FPR", "Null\n(0/400)"),
    ]
    cal = analyzer_sum["calibration"]
    x = np.arange(len(suites))
    w = 0.28
    own_vals = [cal[s]["recall_own_pct"] if s != "NULL_NOISE_FPR" else cal[s]["fpr_pct"] for s, _ in suites]
    cl_vals = [cal[s]["classical_18s_recall_pct"] if s != "NULL_NOISE_FPR" else cal[s]["classical_fpr_pct"] for s, _ in suites]
    b1 = ax1.bar(x - w / 2 - 0.03, own_vals, width=w, color="#1f78b4", label="Sub-ms P1–P4")
    b2 = ax1.bar(x + w / 2 + 0.03, cl_vals, width=w, color="#7f7f7f", label="Klassisk 18s")
    for idx_b, bars in enumerate((b1, b2)):
        for j, rect in enumerate(bars):
            h = rect.get_height()
            dx_lbl = -0.04 if (j == 4 and idx_b == 0) else (0.04 if (j == 4 and idx_b == 1) else 0.0)
            ax1.text(rect.get_x() + rect.get_width() / 2.0 + dx_lbl, h + 2.0, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.4)
    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in suites])
    ax1.set_ylim(0, 122)
    ax1.set_ylabel("Detektionsrate / FPR (%)")
    ax1.set_title("2.000 Forsøg: 97,19% Recall vs. 0,00% Klassisk")
    ax1.legend(loc="upper right", frameon=True)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    ch_specs = [
        ("P1_PERIODIC_BEACON_FFT", "p1_score", 7.0, "P1"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_score", 8.4, "P2"),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_score", 8.8, "P3"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_score", 6.5, "P4"),
    ]
    pos_scores = [[float(r[col]) for r in bench if r["suite"] == s_name] for s_name, col, _, _ in ch_specs]
    null_scores = [[float(r[col]) for r in bench if r["suite"] == "NULL_NOISE_FPR"] for _, col, _, _ in ch_specs]
    pos_idx = np.arange(len(ch_specs))
    vp_pos = ax2.violinplot(pos_scores, positions=pos_idx - 0.17, widths=0.28, showmedians=True)
    vp_nul = ax2.violinplot(null_scores, positions=pos_idx + 0.17, widths=0.28, showmedians=True)
    for body in vp_pos["bodies"]:
        body.set_facecolor("#1f78b4"); body.set_alpha(0.65)
    for body in vp_nul["bodies"]:
        body.set_facecolor("#e31a1c"); body.set_alpha(0.55)
    for i, (_, _, gate, _) in enumerate(ch_specs):
        ax2.plot([i - 0.34, i + 0.34], [gate, gate], ls="--", color="#222222", lw=1.3)
    ax2.set_yscale("log")
    ax2.set_ylim(0.5, 4500)
    ax2.set_xticks(pos_idx)
    ax2.set_xticklabels([s for _, _, _, s in ch_specs])
    ax2.set_ylabel("Detektor-score (log σ)")
    ax2.set_title("Injiceret Signal vs. Autentisk OFF-Nullstøj")
    ax2.legend(handles=[
        Patch(facecolor="#1f78b4", alpha=0.65, label="Injiceret (400/kanal)"),
        Patch(facecolor="#e31a1c", alpha=0.55, label="Nullstøj (0/400 FPR)"),
        plt.Line2D([0], [0], color="#222222", lw=1.3, ls="--", label="Låst tærskel"),
    ], loc="upper left", frameon=True, fontsize=8.0)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)

    rfi_groups = [[float(r["mean_rfi_pct"]) for r in per_star if r["band_family"] == b] for b in ("GBT_C", "GBT_X")]
    bp = ax3.boxplot(rfi_groups, tick_labels=[f"GBT_C\n(n={len(rfi_groups[0])})", f"GBT_X\n(n={len(rfi_groups[1])})"], patch_artist=True, widths=0.46)
    for patch, b in zip(bp["boxes"], ("GBT_C", "GBT_X")):
        patch.set_facecolor(BAND_COLORS[b]); patch.set_alpha(0.65)
    for idx_b, g in enumerate(rfi_groups, 1):
        med = np.median(g)
        jit = np.linspace(-0.12, 0.12, len(g))
        ax3.scatter(idx_b + jit, sorted(g), s=16, color="#222222", alpha=0.55, zorder=4)
        ax3.text(idx_b, max(g) + 2.5, f"med {med:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax3.set_ylim(-3, 72)
    ax3.set_ylabel("Masket RFI-andel (%)")
    ax3.set_title("RFI-belastning: C-bånd vs. X-bånd (0 stjerner >80%)")
    ax3.grid(axis="y", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N51 Kalibrering (HIP70497 GBT_C + TIC301235044 GBT_X) & Spektral RFI-Kvalitet")
    fig.savefig(FIG / "fig2_n51_2000trial_benchmark_and_rfi.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 3: 4-Panel ON vs OFF Channel Diagnostics (P1, P2, P3, P4)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 10.2), constrained_layout=True)
    panels = [
        (axes[0, 0], "p1_off_max", "p1_on_2nd", 7.0, "P1 Periodisk FFT (2. næststærkeste ON vs OFF max)"),
        (axes[0, 1], "p2_off_max", "p2_on_max", 8.4, "P2 Dispersed / Antidispersed Puls (ON max vs OFF max)"),
        (axes[1, 0], "p3_off_max", "p3_on_max", 8.8, "P3 Subbånd Digital Pakke (ON max vs OFF max)"),
        (axes[1, 1], "p4_off_max", "p4_on_2nd", 6.5, "P4 Kodet PPM-Tog (2. næststærkeste ON vs OFF max)"),
    ]
    callouts_p = {
        ("p2_on_max", "HIP106400"): (14, 14),
        ("p2_on_max", "HIP84862"): (16, -18),
        ("p2_on_max", "HIP54426"): (-70, 16),
        ("p2_on_max", "HIP89348"): (-75, -18),
        ("p3_on_max", "HIP63503"): (14, -10),
        ("p3_on_max", "HIP54426"): (14, 10),
        ("p3_on_max", "HIP89348"): (16, -8),
        ("p3_on_max", "TIC91051152"): (18, 18),
        ("p3_on_max", "HIP4454"): (26, -24),
        ("p4_on_2nd", "HIP54426"): (16, 12),
    }
    trig_stars_by_col = {
        "p1_on_2nd": {v["star"] for v in verdicts if "P1" in v["channel"]},
        "p2_on_max": {v["star"] for v in verdicts if "P2" in v["channel"]},
        "p3_on_max": {v["star"] for v in verdicts if "P3" in v["channel"]},
        "p4_on_2nd": {v["star"] for v in verdicts if "P4" in v["channel"]},
    }
    for ax, xcol, ycol, gate, title in panels:
        for b in ("GBT_C", "GBT_X"):
            sub = [r for r in per_star if r["band_family"] == b]
            xv = [max(0.5, float(r[xcol])) for r in sub]
            yv = [max(0.5, float(r[ycol])) for r in sub]
            ax.scatter(xv, yv, s=38, color=BAND_COLORS[b], alpha=0.82, edgecolors="black", lw=0.45, label=b)
        max_xy = max(max(float(r[xcol]), float(r[ycol])) for r in per_star) * 2.0
        lo_lim = 0.4 if ycol == "p4_on_2nd" else 1.5
        ax.plot([lo_lim, max_xy], [lo_lim, max_xy], "--", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(gate, ls=":", color="#111111", lw=1.0, label=f"Gate ({gate:.1f}σ)")
        for r in per_star:
            if r["star"] in trig_stars_by_col[ycol]:
                xv, yv = max(lo_lim, float(r[xcol])), max(lo_lim, float(r[ycol]))
                is_u = r["star"] in unresolved_set
                ec = "#d62728" if is_u else "#2ca02c"
                ax.scatter([xv], [yv], s=125, facecolors="none", edgecolors=ec, lw=1.8, zorder=6)
                dx, dy = callouts_p.get((ycol, r["star"]), (12, 10))
                ax.annotate(r["star"], xy=(xv, yv), xytext=(dx, dy), textcoords="offset points",
                            fontsize=7.8, fontweight="bold", color=ec,
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=ec, alpha=0.92),
                            arrowprops=dict(arrowstyle="->", color=ec, lw=0.9), zorder=7)
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlim(lo_lim, max_xy); ax.set_ylim(lo_lim, max_xy)
        ax.set_xlabel("OFF max score (log σ)")
        ax.set_ylabel("ON score (log σ)")
        ax.set_title(title)
        ax.grid(True, which="both", linestyle=":", alpha=0.4)
        ax.legend(loc="lower right", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N51 ON vs. OFF Kanaldiagnostik på Alle 110 GBT C/X Stjerner")
    fig.savefig(FIG / "fig3_n51_on_off_channel_diagnostics.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 4: Stage 3 Forensic Vetting (10 Triggers) & Top-16 Tails
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 6.2), constrained_layout=True)
    y_t = np.arange(len(verdicts))
    t_labels = [f"{r['star']} ({r['channel'].split('_')[0]}, {r['band_family']})" for r in verdicts]
    on_scores = [float(r["on_score"]) for r in verdicts]
    off_scores = [float(r["off_max_score"]) for r in verdicts]
    colors_v = ["#d62728" if r["unresolved_eti"] == "1" else ("#2ca02c" if "S2" in r["forensic_verdict"] else "#ff7f00") for r in verdicts]
    ax1.barh(y_t + 0.18, on_scores, height=0.34, color=colors_v, alpha=0.88, label="ON Stage 2 score")
    ax1.barh(y_t - 0.18, off_scores, height=0.34, color="#7f7f7f", alpha=0.72, label="t0=0s OFF max score")
    for idx_v, r in enumerate(verdicts):
        if r["unresolved_eti"] == "1":
            tag, tc = "UAFKLARET (S1–S5_R1)", "#a50f15"
        elif "S5_R1" in r["forensic_verdict"]:
            tag, tc = "RFI (S5_R1 5-vin OFF)", "#b35806"
        else:
            tag, tc = "RFI (S2 Kendt Sat/Radar)", "#1b7837"
        ax1.text(max(on_scores[idx_v], off_scores[idx_v]) * 1.15, idx_v, tag, va="center", fontsize=7.8, color=tc, fontweight="bold")
    ax1.set_xscale("log")
    ax1.set_xlim(1.0, 22000)
    ax1.set_yticks(y_t)
    ax1.set_yticklabels(t_labels, fontsize=8.3)
    ax1.invert_yaxis()
    ax1.set_xlabel("Detektor-score (log σ)")
    ax1.set_title("Alle 10 Stage 2 Triggere: 5 S2 + 3 S5_R1 RFI, 2 Uafklarede")
    ax1.legend(loc="lower right", frameon=True)
    ax1.grid(axis="x", linestyle=":", alpha=0.45)

    y_16 = np.arange(len(top16))
    l_16 = [f"{r['star']} ({r['channel'].split('_')[0]}, {r['band_family']})" for r in top16]
    s_on = [float(r["on_score"]) for r in top16]
    s_off = [float(r["off_max_score"]) for r in top16]
    c_16 = ["#d62728" if r["stage3_status"] == "UNRESOLVED_ETI_CANDIDATE" else ("#2ca02c" if r["status"] == "TRIGGERED" else "#4e79a7") for r in top16]
    ax2.barh(y_16 + 0.18, s_on, height=0.34, color=c_16, alpha=0.86, label="ON score")
    ax2.barh(y_16 - 0.18, s_off, height=0.34, color="#bab0ac", alpha=0.86, label="OFF max score")
    ax2.set_xscale("log")
    ax2.set_xlim(1.0, 3500)
    ax2.set_yticks(y_16)
    ax2.set_yticklabels(l_16, fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlabel("Score (log σ)")
    ax2.set_title("Top-16 Haler & Stage 3 Dom (Zero Forced Negatives)")
    ax2.legend(loc="lower right", frameon=True)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N51 Stage 3 Forensik: 8 Objektive RFI-Beviser & 2 Ærligt Bevarede Kandidater (k=2)")
    fig.savefig(FIG / "fig4_n51_top16_and_forensic_vetting.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 5: 610-Star Sub-ms Trajectory (N23 -> N51)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.6), constrained_layout=True)
    c49 = n49_sum["cohorts"]
    c46 = n46_sum["cohorts"]
    c51 = stage3_sum["cohorts"]

    milestones_stars = [50, 100, 200, 250, 276, 400, 500, 610]
    milestones_lbls = ["N23\n(50)", "N27–N29\n(100)", "N32–N33\n(200)", "N35\n(250)", "N37\n(276)", "N45–N46\n(400)", "N48–N49\n(500)", "N51\n(610)"]
    allsky_hist = [3.77, 1.91, 0.96, 0.77, 0.70, c46["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"], c49["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"], c51["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["jeffreys_f95_pct"]]
    exo_hist = [None, None, None, None, None, c46["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], c49["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]["jeffreys_f95_pct"], c51["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"]]

    xi = np.arange(len(milestones_stars))
    ax1.plot(xi, allsky_hist, "o-", color="#1f78b4", lw=2.2, ms=7, label="All-Sky Sub-ms EFF (k=2 ved N51)")
    ax1.plot([7], [0.323], "s", color="#1f78b4", ms=8, mfc="white", mew=2, label="Teoretisk k=0 N51-gulv (0,323%)")
    for idx_m, val in enumerate(allsky_hist):
        dy = 0.14 if idx_m != 7 else 0.14
        ax1.text(idx_m, val + dy, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax1.text(7.0, 0.21, "0,323%", ha="center", va="top", fontsize=7.8, color="#1f78b4")
    exo_x = [i for i, v in enumerate(exo_hist) if v is not None]
    exo_y = [v for v in exo_hist if v is not None]
    ax1.plot(exo_x, exo_y, "D--", color="#d95f02", lw=2.0, ms=7, label="Sub-ms Exoplaneter EFF (k=0 -> 296 værter)")
    for ex_i, ey_i in zip(exo_x, exo_y):
        if ex_i == 7:
            ax1.text(ex_i - 0.16, ey_i - 0.06, f"{ey_i:.2f}%", ha="right", va="top", fontsize=8.0, color="#a63603", fontweight="bold")
        else:
            ax1.text(ex_i, ey_i + 0.16, f"{ey_i:.2f}%", ha="center", va="bottom", fontsize=8.0, color="#a63603", fontweight="bold")
    ax1.axhline(0.70, color="#d95f02", ls=":", lw=1.1, label="Sub-0,70% Exoplanetmål (brudt: 0,664%)")
    ax1.set_xticks(xi)
    ax1.set_xticklabels(milestones_lbls, fontsize=8.2)
    ax1.set_ylim(0, 4.45)
    ax1.set_ylabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("Sub-ms Udvikling N23 -> N51 (50 -> 610 Stjerner, 126,84 Mia. Pixels)")
    ax1.legend(loc="upper right", frameon=True, fontsize=8.0)
    ax1.grid(True, linestyle=":", alpha=0.45)

    co_items = [
        ("610-Stjerne All-Sky Sub-ms (k=2)", c51["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["jeffreys_f95_pct"], "#1f78b4"),
        ("Ren Sub-ms RFI <=80% (n=575, k=2)", c51["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"], "#2b8cbe"),
        ("Kumulativ Nord GBT (n=502, k=2)", c51["COMBINED_NORTH_GBT_502_EFF"]["jeffreys_f95_pct"], "#74a9cf"),
        ("Kumulativ Syd Parkes (n=108, k=0)", c51["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"], "#1b9e77"),
        ("Sub-ms Exoplaneter (n=296, k=0!)", c51["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#d95f02"),
        ("Sub-ms GBT C+X (n=199, k=2)", c51["COMBINED_CXBAND_SUBMS_199_EFF"]["jeffreys_f95_pct"], "#984ea3"),
    ]
    yc = np.arange(len(co_items))
    vc = [v for _, v, _ in co_items]
    cc = [c for _, _, c in co_items]
    ax2.barh(yc, vc, color=cc, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(vc):
        ax2.text(val + 0.06, i, f"{val:.3f}%", va="center", fontsize=8.8, fontweight="bold")
    ax2.axvline(0.70, color="#d95f02", ls="--", lw=1.1, label="0,70% Exoplanet-tærskel")
    ax2.set_xlim(0, 3.75)
    ax2.set_yticks(yc)
    ax2.set_yticklabels([lbl for lbl, _, _ in co_items], fontsize=8.5)
    ax2.invert_yaxis()
    ax2.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax2.set_title("N51 Kumulative Kohortegrænser (Zero-Forced-Negatives)")
    ax2.legend(loc="upper right", frameon=True)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N51 Sub-ms Trajektorie: 296 Exoplaneter Bryder 0,70% (0,664%, k=0) & 2 C/X-Kandidater til N52")
    fig.savefig(FIG / "fig5_n51_610star_subms_trajectory.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 6: Dual-Regime Radio-SETI Grand Synthesis (Fine 800 vs Sub-ms 610)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), constrained_layout=True)
    c50 = n50_sum["cohorts"]

    cats = ["All-Sky\nSamlet", "Nord GBT\nSamlet", "Syd Parkes\nSamlet", "Exoplanet\nVærter", "Højfrekvent\nC+X (4–11 GHz)"]
    fine_vals = [
        c50["COMBINED_ALLSKY_LSCX_800STAR_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c50["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"],
    ]
    sub_vals = [
        c51["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["jeffreys_f95_pct"],
        c51["COMBINED_NORTH_GBT_502_EFF"]["jeffreys_f95_pct"],
        c51["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"],
        c51["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c51["COMBINED_CXBAND_SUBMS_199_EFF"]["jeffreys_f95_pct"],
    ]
    xc = np.arange(len(cats))
    bw = 0.34
    bf1 = ax1.bar(xc - bw / 2 - 0.02, fine_vals, width=bw, color="#1b9e77", edgecolor="black", lw=0.6, label="Fin-kanal L+S+C+X (N50: 800 stjerner, k=0)")
    bf2 = ax1.bar(xc + bw / 2 + 0.02, sub_vals, width=bw, color="#1f78b4", edgecolor="black", lw=0.6, label="Sub-ms 349,5µs (N51: 610 stjerner, k=2)")
    for b_idx, bars in enumerate((bf1, bf2)):
        for j, rect in enumerate(bars):
            h = rect.get_height()
            dx_b = -0.05 if b_idx == 0 else 0.05
            dy_b = 0.06 if not (j == 2 and b_idx == 1) else 0.14
            ax1.text(rect.get_x() + rect.get_width() / 2.0 + dx_b, h + dy_b, f"{h:.3f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax1.axhline(1.00, color="#666666", ls="--", lw=1.0, label="1,00% Dual-Regime Reference")
    ax1.set_xticks(xc)
    ax1.set_xticklabels(cats, fontsize=8.4)
    ax1.set_ylim(0, 3.35)
    ax1.set_ylabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("Dual-Regime Sammenligning: 800 Fin-Kanal vs. 610 Sub-ms")
    ax1.legend(loc="upper left", frameon=True, fontsize=8.0)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    n_bars = [
        ("Fin-Kanal All-Sky (N50, k=0)", 800, "#1b9e77"),
        ("Sub-ms All-Sky (N51, k=2)", 610, "#1f78b4"),
        ("Sub-ms Exoplaneter (N51, k=0)", 296, "#d95f02"),
        ("Fin-Kanal Exoplaneter (N50, k=0)", 254, "#66c2a5"),
        ("Fin-Kanal C+X (N50, k=0)", 232, "#8da0cb"),
        ("Sub-ms C+X (N51, k=2)", 199, "#984ea3"),
        ("N51 Dual-Regime Overlap (N51)", 77, "#e78ac3"),
    ]
    yn = np.arange(len(n_bars))
    vn = [v for _, v, _ in n_bars]
    cn = [c for _, _, c in n_bars]
    ax2.barh(yn, vn, color=cn, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(vn):
        ax2.text(val + 14, i, f"n = {val}", va="center", fontsize=8.6, fontweight="bold")
    ax2.set_xlim(0, 960)
    ax2.set_yticks(yn)
    ax2.set_yticklabels([lbl for lbl, _, _ in n_bars], fontsize=8.5)
    ax2.invert_yaxis()
    ax2.set_xlabel("Antal unikke observerede stjerner / mål")
    ax2.set_title("Dual-Regime Dækning i Tal (77 Nye Dual-Regime i N51)")
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N51 Dual-Regime Syntese: 800 Fin-Kanal (2.794 Hz) + 610 Sub-ms (349,5 µs)")
    fig.savefig(FIG / "fig6_n51_dual_regime_cx_exo_synthesis.png", bbox_inches="tight")
    plt.close(fig)
    print("WROTE 6 N51 FIGURES TO:", FIG)


if __name__ == "__main__":
    main()
