#!/usr/bin/env python3
"""Generate 6 publication-quality 300-DPI figures for Spor N57 (1,000-Star / 205.35B Pixels Sub-ms L+S+C+X & 576 Exoplanet SETI)."""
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
WS = ROOT / "analysis_workspace/work_n57_20261220_1000star_205b_subms_all4bands_exo500_radio"
INP = ROOT / "inputs_n57_20261220"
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
    ROOT / "inputs_n51_20261213/n51_110star_610subms_cx_exo_manifest.json",
    ROOT / "inputs_n55_20261219/n55_110star_720subms_cx_exo_manifest.json",
    ROOT / "inputs_n56_20261219/n56_110star_830subms_cx_exo_manifest.json",
]

BAND_ORDER = ("GBT_L", "GBT_S", "GBT_C", "GBT_X")
BAND_COLORS = {
    "GBT_L": "#2ca02c",
    "GBT_S": "#9467bd",
    "GBT_C": "#d95f02",
    "GBT_X": "#1f78b4",
}

PILLAR_COLORS = {
    "UNRESOLVED_ETI_CANDIDATE": "#d62728",
    "PROVEN_RFI_S2_KNOWN_RFI_BAND": "#2ca02c",
    "PROVEN_RFI_S3_ZERO_DM_COLLAPSE": "#8c564b",
    "PROVEN_RFI_S4_CROSS_SKY_PEER": "#984ea3",
    "PROVEN_RFI_S5_R1_FULLSCAN_OFF": "#ff7f00",
    "PROVEN_RFI_S6_R4_0002_CARRIER": "#1f78b4",
}

PILLAR_LABELS = {
    "UNRESOLVED_ETI_CANDIDATE": "UAFKLARET (k+=1)",
    "PROVEN_RFI_S2_KNOWN_RFI_BAND": "RFI (S2 Sat/Radar)",
    "PROVEN_RFI_S3_ZERO_DM_COLLAPSE": "RFI (S3 Zero-DM)",
    "PROVEN_RFI_S4_CROSS_SKY_PEER": "RFI (S4 Cross-Sky)",
    "PROVEN_RFI_S5_R1_FULLSCAN_OFF": "RFI (S5_R1 5-vin OFF)",
    "PROVEN_RFI_S6_R4_0002_CARRIER": "RFI (S6_R4 .0002.h5)",
}

plt.rcParams.update({
    "font.size": 9.8,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.8,
    "xtick.labelsize": 8.7,
    "ytick.labelsize": 8.7,
    "legend.fontsize": 7.9,
    "figure.titlesize": 12.6,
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


def extract_prior_830_coords() -> list[tuple[float, float]]:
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
    man = json.loads((INP / "n57_170star_1000subms_lscx_exo_manifest.json").read_text(encoding="utf-8"))
    man_by_star = {c["star"]: c for c in man["cadences"]}
    per_star = load_csv(RES / "N57_PER_STAR_SUMMARY.csv")
    bench = load_csv(RES / "N57_INJECTION_BENCHMARK.csv")
    verdicts = load_csv(RES / "N57_STAGE3_FORENSIC_VERDICTS.csv")
    top16 = load_csv(RES / "N57_TOP16_FORENSIC_VETTING.csv")
    analyzer_sum = json.loads((RES / "N57_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    stage3_sum = json.loads((RES / "N57_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n46_sum = json.loads((ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n49_sum = json.loads((ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n52_sum = json.loads((ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics/results/N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n55_sum = json.loads((ROOT / "analysis_workspace/work_n55_20261219_720star_149b_subms_cx309_exo350_radio/results/N55_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n56_sum = json.loads((ROOT / "analysis_workspace/work_n56_20261219_830star_171b_subms_cx419_exo405_radio/results/N56_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n54_sum = json.loads((ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio/results/N54_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    unresolved_set = set(stage3_sum["unresolved_stars_n57_list"])
    rfi_trig_set = {r["star"] for r in verdicts if r["unresolved_eti"] == "0"} - unresolved_set
    prior_pts = extract_prior_830_coords()

    # ------------------------------------------------------------------
    # Fig 1: All-sky 1,000-Star Sub-ms Aitoff Map + 4-Band Freq vs Dist
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(14.6, 6.5), constrained_layout=True)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.52, 1.0])
    ax1 = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax1.grid(True, linestyle=":", alpha=0.45, color="#888888")

    pr_ra = np.array([x[0] for x in prior_pts])
    pr_dec = np.array([x[1] for x in prior_pts])
    ax1.scatter(
        ra_to_aitoff(pr_ra), np.radians(pr_dec),
        s=14, color="#9aa0a6", alpha=0.45, edgecolors="none",
        label="Tidligere N23–N56 sub-ms (830 stjerner)", zorder=2,
    )

    for band in BAND_ORDER:
        sub = [r for r in per_star if r["band_family"] == band]
        ra = np.array([float(r["ra_deg"]) for r in sub])
        dec = np.array([float(r["dec_deg"]) for r in sub])
        exo = np.array([r["is_exoplanet_host"] == "True" for r in sub])
        ax1.scatter(
            ra_to_aitoff(ra[exo]), np.radians(dec[exo]),
            s=54, marker="o", color=BAND_COLORS[band], edgecolors="black", linewidths=0.55,
            label=f"N57 {band} (n={len(sub)}, exo={int(exo.sum())})", zorder=4,
        )
        if np.any(~exo):
            ax1.scatter(
                ra_to_aitoff(ra[~exo]), np.radians(dec[~exo]),
                s=46, marker="^", color=BAND_COLORS[band], edgecolors="black", linewidths=0.55, zorder=4,
            )

    unr_rows = [r for r in per_star if r["star"] in unresolved_set]
    if unr_rows:
        ax1.scatter(
            ra_to_aitoff(np.array([float(r["ra_deg"]) for r in unr_rows])),
            np.radians(np.array([float(r["dec_deg"]) for r in unr_rows])),
            s=185, facecolors="none", edgecolors="#d62728", linewidths=2.1, zorder=6,
            label=f"Uafklarede (k={len(unr_rows)}: TOI-1410, TOI-2084)",
        )
        offsets = {"TIC199444169": (-52, 24), "TIC441738827": (22, -28)}
        for r in unr_rows:
            x_pt = float(ra_to_aitoff(np.array([float(r["ra_deg"])]))[0])
            y_pt = math.radians(float(r["dec_deg"]))
            dx, dy = offsets.get(r["star"], (18, 18))
            ax1.annotate(
                f"{r['star']}\n(GBT_L, k+=1)",
                xy=(x_pt, y_pt), xytext=(dx, dy), textcoords="offset points",
                ha="center", fontsize=7.6, fontweight="bold", color="#a50f15",
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#d62728", alpha=0.94),
                arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.0), zorder=7,
            )
    ax1.set_title("All-Sky 1.000-Stjerne Sub-ms Kort (6.120 Scanninger)", pad=18)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=2, frameon=True, framealpha=0.95)

    # Panel B: Center Frequency vs Distance across all 4 GBT bands
    ax2 = fig.add_subplot(gs[0, 1])
    for band in BAND_ORDER:
        sub = [r for r in per_star if r["band_family"] == band]
        dists = np.array([float(r["dist_pc"]) for r in sub])
        freqs = np.array([float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3 for r in sub])
        ax2.scatter(dists, freqs, s=48, color=BAND_COLORS[band], edgecolors="black", lw=0.55, label=f"{band} (n={len(sub)})")
    if unr_rows:
        ax2.scatter(
            [float(r["dist_pc"]) for r in unr_rows],
            [float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3 for r in unr_rows],
            s=155, facecolors="none", edgecolors="#d62728", lw=2.0, zorder=6,
            label="Uafklarede (k=2, GBT_L)",
        )
        for r in unr_rows:
            dv, fv = float(r["dist_pc"]), float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3
            dy = 28 if r["star"] == "TIC199444169" else -32
            ax2.annotate(
                f"{r['star']} (d={dv:.0f} pc)",
                xy=(dv, fv), xytext=(0, dy), textcoords="offset points",
                ha="center", fontsize=7.3, fontweight="bold", color="#a50f15",
                bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="#d62728", alpha=0.92),
                arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9), zorder=7,
            )
    ax2.set_xscale("log")
    ax2.set_xlim(8, 520)
    ax2.set_ylim(0.8, 13.0)
    ax2.set_xlabel("Afstand d (parsec, log)")
    ax2.set_ylabel("Centerfrekvens (GHz)")
    ax2.set_title("170 GBT L+S+C+X Stjerner (152 Exo, 22 Dual-Regime)")
    ax2.grid(True, which="both", linestyle=":", alpha=0.4)
    ax2.legend(loc="center left", frameon=True, fontsize=7.9)

    fig.suptitle("Spor N57: +170 Urørte GBT L+S+C+X Stjerner → 1.000 Sub-ms Stjerner (205,35 Mia. Pixels)")
    fig.savefig(FIG / "fig1_n57_1000star_sky_and_lscx_bands.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 2: 2,000-Trial 4-Band Benchmark & 4-Band RFI Masking
    # ------------------------------------------------------------------
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.8, 5.3), constrained_layout=True)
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
    ax1.set_title("2.000 Forsøg: 96,25% Recall vs. 0,00% Klassisk")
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
    ], loc="upper left", frameon=True, fontsize=7.9)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)

    rfi_groups = [[float(r["mean_rfi_pct"]) for r in per_star if r["band_family"] == b] for b in BAND_ORDER]
    bp = ax3.boxplot(rfi_groups, tick_labels=[f"{b.replace('GBT_','')}\n(n={len(g)})" for b, g in zip(BAND_ORDER, rfi_groups)], patch_artist=True, widths=0.52)
    for patch, b in zip(bp["boxes"], BAND_ORDER):
        patch.set_facecolor(BAND_COLORS[b]); patch.set_alpha(0.68)
    for idx_b, g in enumerate(rfi_groups, 1):
        med = np.median(g)
        jit = np.linspace(-0.14, 0.14, len(g))
        ax3.scatter(idx_b + jit, sorted(g), s=13, color="#222222", alpha=0.45, zorder=4)
        ax3.text(idx_b, max(g) + 2.5, f"med\n{med:.1f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax3.axhline(80.0, ls="--", color="#d62728", lw=1.1, label="80% ren-kohorte grænse")
    ax3.set_ylim(-4, 114)
    ax3.set_ylabel("Masket RFI-andel (%)")
    ax3.set_title("RFI pr. Bånd (L: 62/70 >80%; S/C/X: 0 >80%)")
    ax3.legend(loc="upper right", frameon=True, fontsize=7.8)
    ax3.grid(axis="y", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N57 4-Bånds Kalibrering (L/S/C/X Stratificeret) & Spektral RFI-Kvalitet")
    fig.savefig(FIG / "fig2_n57_2000trial_benchmark_and_rfi.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 3: 4-Panel ON vs OFF Channel Diagnostics (P1, P2, P3, P4)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(13.4, 10.2), constrained_layout=True)
    panels = [
        (axes[0, 0], "p1_off_max", "p1_on_2nd", 7.0, "P1 Periodisk FFT (2. næststærkeste ON vs OFF max)"),
        (axes[0, 1], "p2_off_max", "p2_on_max", 8.4, "P2 Dispersed / Antidispersed Puls (ON max vs OFF max)"),
        (axes[1, 0], "p3_off_max", "p3_on_max", 8.8, "P3 Subbånd Digital Pakke (ON max vs OFF max)"),
        (axes[1, 1], "p4_off_max", "p4_on_2nd", 6.5, "P4 Kodet PPM-Tog (2. næststærkeste ON vs OFF max)"),
    ]
    rfi_by_col = {
        "p1_on_2nd": {v["star"] for v in verdicts if "P1" in v["channel"] and v["unresolved_eti"] == "0"},
        "p2_on_max": {v["star"] for v in verdicts if "P2" in v["channel"] and v["unresolved_eti"] == "0"},
        "p3_on_max": {v["star"] for v in verdicts if "P3" in v["channel"] and v["unresolved_eti"] == "0"},
        "p4_on_2nd": {v["star"] for v in verdicts if "P4" in v["channel"] and v["unresolved_eti"] == "0"},
    }
    unr_by_col = {
        "p1_on_2nd": {v["star"] for v in verdicts if "P1" in v["channel"] and v["unresolved_eti"] == "1"},
        "p2_on_max": {v["star"] for v in verdicts if "P2" in v["channel"] and v["unresolved_eti"] == "1"},
        "p3_on_max": {v["star"] for v in verdicts if "P3" in v["channel"] and v["unresolved_eti"] == "1"},
        "p4_on_2nd": {v["star"] for v in verdicts if "P4" in v["channel"] and v["unresolved_eti"] == "1"},
    }
    for ax, xcol, ycol, gate, title in panels:
        for b in BAND_ORDER:
            sub = [r for r in per_star if r["band_family"] == b]
            xv = [max(0.5, float(r[xcol])) for r in sub]
            yv = [max(0.5, float(r[ycol])) for r in sub]
            ax.scatter(xv, yv, s=34, color=BAND_COLORS[b], alpha=0.80, edgecolors="black", lw=0.4, label=b)
        max_xy = max(max(float(r[xcol]), float(r[ycol])) for r in per_star) * 2.0
        lo_lim = 0.4 if ycol == "p4_on_2nd" else 1.5
        ax.plot([lo_lim, max_xy], [lo_lim, max_xy], "--", color="#666666", lw=1.0, label="ON = OFF")
        ax.axhline(gate, ls=":", color="#111111", lw=1.0, label=f"Gate ({gate:.1f}σ)")
        first_r = True
        for r in per_star:
            if r["star"] in rfi_by_col[ycol]:
                ax.scatter([max(lo_lim, float(r[xcol]))], [max(lo_lim, float(r[ycol]))], s=115, facecolors="none", edgecolors="#2ca02c", lw=1.5, zorder=5, label="Trigger → RFI" if first_r else None)
                first_r = False
        first_u = True
        for r in per_star:
            if r["star"] in unr_by_col[ycol]:
                xv, yv = max(lo_lim, float(r[xcol])), max(lo_lim, float(r[ycol]))
                ax.scatter([xv], [yv], s=165, facecolors="none", edgecolors="#d62728", lw=2.2, zorder=7, label="UAFKLARET (k=2)" if first_u else None)
                dx, dy = (-12, 22) if r["star"] == "TIC441738827" else (-22, -26)
                ax.annotate(r["star"], xy=(xv, yv), xytext=(dx, dy), textcoords="offset points", ha="center",
                            fontsize=7.3, fontweight="bold", color="#a50f15",
                            bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="#d62728", alpha=0.92),
                            arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.9), zorder=8)
                first_u = False
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlim(lo_lim, max_xy); ax.set_ylim(lo_lim, max_xy)
        ax.set_xlabel("OFF max score (log σ)")
        ax.set_ylabel("ON score (log σ)")
        ax.set_title(title)
        ax.grid(True, which="both", linestyle=":", alpha=0.4)
        ax.legend(loc="lower right", frameon=True, fontsize=7.5)

    fig.suptitle("Spor N57 ON vs. OFF Kanaldiagnostik på Alle 170 GBT L+S+C+X Stjerner (19 RFI + 2 Uafklarede)")
    fig.savefig(FIG / "fig3_n57_on_off_channel_diagnostics.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 4: Stage 3 Forensic Vetting (21 Triggers) & Top-16 Tails
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.4, 8.2), constrained_layout=True)
    y_t = np.arange(len(verdicts))
    t_labels = [f"{r['star']} ({r['channel'].split('_')[0]}, {r['band_family'].replace('GBT_','')})" for r in verdicts]
    on_scores = [float(r["on_score"]) for r in verdicts]
    off_scores = [float(r["off_max_score"]) for r in verdicts]
    colors_v = [PILLAR_COLORS.get(r["forensic_verdict"], "#2ca02c") for r in verdicts]
    ax1.barh(y_t + 0.19, on_scores, height=0.36, color=colors_v, alpha=0.90)
    ax1.barh(y_t - 0.19, off_scores, height=0.36, color="#7f7f7f", alpha=0.68, label="t0=0s OFF max score")
    for idx_v, r in enumerate(verdicts):
        tag = PILLAR_LABELS.get(r["forensic_verdict"], r["forensic_verdict"])
        tc = PILLAR_COLORS.get(r["forensic_verdict"], "#1b7837")
        ax1.text(max(on_scores[idx_v], off_scores[idx_v]) * 1.15, idx_v, tag, va="center", fontsize=7.2, color=tc, fontweight="bold")
    ax1.set_xscale("log")
    ax1.set_xlim(1.0, 5200)
    ax1.set_yticks(y_t)
    ax1.set_yticklabels(t_labels, fontsize=7.8)
    ax1.invert_yaxis()
    ax1.set_xlabel("Detektor-score (log σ)")
    ax1.set_title("Alle 21 Triggere: 19 RFI + 2 Uafklarede (k=2)")
    ax1.legend(handles=[
        Patch(facecolor="#d62728", label="UAFKLARET (n=2)"),
        Patch(facecolor="#2ca02c", label="S2 Sat/Radar (n=2)"),
        Patch(facecolor="#8c564b", label="S3 Zero-DM (n=3)"),
        Patch(facecolor="#984ea3", label="S4 Cross-Sky (n=5)"),
        Patch(facecolor="#ff7f00", label="S5_R1 5-vin OFF (n=4)"),
        Patch(facecolor="#1f78b4", label="S6_R4 .0002.h5 (n=5)"),
        Patch(facecolor="#7f7f7f", alpha=0.68, label="t0=0s OFF max"),
    ], loc="upper right", frameon=True, fontsize=7.4)
    ax1.grid(axis="x", linestyle=":", alpha=0.45)

    y_16 = np.arange(len(top16))
    l_16 = [f"{r['star']} ({r['channel'].split('_')[0]}, {r['band_family'].replace('GBT_','')})" for r in top16]
    s_on = [float(r["on_score"]) for r in top16]
    s_off = [float(r["off_max_score"]) for r in top16]
    ax2.barh(y_16 + 0.19, s_on, height=0.36, color="#4e79a7", alpha=0.88, label="ON score (alle 16: SUB_GATE_CLEAN_TAIL)")
    ax2.barh(y_16 - 0.19, s_off, height=0.36, color="#bab0ac", alpha=0.86, label="OFF max score")
    ax2.set_xscale("log")
    ax2.set_xlim(1.0, 22000)
    ax2.set_yticks(y_16)
    ax2.set_yticklabels(l_16, fontsize=7.9)
    ax2.invert_yaxis()
    ax2.set_xlabel("Score (log σ)")
    ax2.set_title("Top-16 Sub-Tærskel Haler (Alle 16: SUB_GATE_CLEAN_TAIL)")
    ax2.legend(loc="lower right", frameon=True, fontsize=7.8)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N57 Stage 3 Forensik (Zero-Forced-Negatives): 19 RFI-Beviser & 2 GBT_L Kandidater til N58")
    fig.savefig(FIG / "fig4_n57_top16_and_forensic_vetting.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 5: 1,000-Star Sub-ms Trajectory (N23 -> N57) & 4-Band Cohorts
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.9), constrained_layout=True)
    c46 = n46_sum["cohorts"]
    c49 = n49_sum["cohorts"]
    c52 = n52_sum["cohorts"]
    c55 = n55_sum["cohorts"]
    c56 = n56_sum["cohorts"]
    c57 = stage3_sum["cohorts"]

    milestones_stars = [50, 100, 200, 250, 276, 400, 500, 610, 720, 830, 1000]
    milestones_lbls = ["N23\n(50)", "N27–29\n(100)", "N32–33\n(200)", "N35\n(250)", "N37\n(276)", "N45–46\n(400)", "N48–49\n(500)", "N51–52\n(610)", "N55\n(720)", "N56\n(830)", "N57\n(1000)"]
    allsky_hist = [
        3.77, 1.91, 0.96, 0.77, 0.70,
        c46["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["jeffreys_f95_pct"],
        c55["COMBINED_ALLSKY_SUBMS_720STAR_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_ALLSKY_SUBMS_830STAR_EFF"]["jeffreys_f95_pct"],
        c57["COMBINED_ALLSKY_SUBMS_1000STAR_EFF"]["jeffreys_f95_pct"],
    ]
    exo_hist = [
        None, None, None, None, None,
        c46["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_ALLSKY_SUBMS_EXO_296_EFF"]["jeffreys_f95_pct"],
        c55["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c57["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
    ]

    xi = np.arange(len(milestones_stars))
    ax1.plot(xi, allsky_hist, "o-", color="#1f78b4", lw=2.1, ms=6.2, label="All-Sky Sub-ms EFF (k=2 ved N57: 0,569%)")
    ax1.plot([10], [0.197], "s", color="#1f78b4", ms=7.8, mfc="white", mew=2.0, label="Teoretisk k=0 N57-gulv (0,197%)")
    for idx_m, val in enumerate(allsky_hist):
        if idx_m in (8, 9):
            ax1.text(idx_m, val - 0.10, f"{val:.2f}%", ha="center", va="top", fontsize=6.9, fontweight="bold")
        elif idx_m == 10:
            ax1.text(idx_m, val + 0.08, f"{val:.3f}%", ha="center", va="bottom", fontsize=6.8, fontweight="bold")
        else:
            ax1.text(idx_m, val + 0.14, f"{val:.2f}%", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    ax1.text(10.0, 0.08, "0,197%", ha="center", va="top", fontsize=6.7, color="#1f78b4")

    exo_x = [i for i, v in enumerate(exo_hist) if v is not None]
    exo_y = [v for v in exo_hist if v is not None]
    ax1.plot(exo_x, exo_y, "D--", color="#d95f02", lw=2.0, ms=6.2, label="Sub-ms Exoplaneter EFF (k=2: 0,987%)")
    ax1.plot([10], [0.343], "D", color="#d95f02", ms=6.8, mfc="white", mew=1.9, label="Teoretisk k=0 Exo-gulv (0,343%)")
    for ex_i, ey_i in zip(exo_x, exo_y):
        ax1.text(ex_i, ey_i + 0.14, f"{ey_i:.2f}%" if ex_i != 10 else f"{ey_i:.3f}%", ha="center", va="bottom", fontsize=6.9, color="#a63603", fontweight="bold")
    ax1.set_xticks(xi)
    ax1.set_xticklabels(milestones_lbls, fontsize=7.3)
    ax1.set_ylim(-0.18, 4.45)
    ax1.axhline(0.0, color="#cccccc", lw=0.7, zorder=0)
    ax1.set_ylabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("Sub-ms Udvikling N23 → N57 (50 → 1.000 Stjerner, 205,35 Mia. Px)")
    ax1.legend(loc="upper right", frameon=True, fontsize=7.3)
    ax1.grid(True, linestyle=":", alpha=0.45)

    co_items = [
        ("Ren Sub-ms RFI ≤80% (n=903, k=0)", c57["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"], "#2b8cbe"),
        ("GBT C+X Sub-ms (n=454, k=0)", c57["COMBINED_CXBAND_SUBMS_EFF"]["jeffreys_f95_pct"], "#984ea3"),
        ("All-Sky 1.000 Sub-ms (k=2)", c57["COMBINED_ALLSKY_SUBMS_1000STAR_EFF"]["jeffreys_f95_pct"], "#1f78b4"),
        ("Nord GBT Sub-ms (n=892, k=2)", c57["COMBINED_NORTH_GBT_892_EFF"]["jeffreys_f95_pct"], "#74a9cf"),
        ("GBT X-bånd (n=259, k=0)", c57["COMBINED_XBAND_SUBMS_EFF"]["jeffreys_f95_pct"], BAND_COLORS["GBT_X"]),
        ("GBT C-bånd (n=215, k=0)", c57["COMBINED_CBAND_SUBMS_EFF"]["jeffreys_f95_pct"], BAND_COLORS["GBT_C"]),
        ("GBT S-bånd (n=207, k=0)", c57["COMBINED_SBAND_SUBMS_EFF"]["jeffreys_f95_pct"], BAND_COLORS["GBT_S"]),
        ("Sub-ms Exoplaneter (n=576, k=2)", c57["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#a63603"),
        ("Syd Parkes (n=108, k=0)", c57["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"], "#1b9e77"),
        ("GBT L-bånd (n=231, k=2)", c57["COMBINED_LBAND_SUBMS_EFF"]["jeffreys_f95_pct"], BAND_COLORS["GBT_L"]),
    ]
    yc = np.arange(len(co_items))
    vc = [v for _, v, _ in co_items]
    cc = [c for _, _, c in co_items]
    ax2.barh(yc, vc, color=cc, height=0.60, edgecolor="black", lw=0.55)
    for i, val in enumerate(vc):
        ax2.text(
            val + 0.04, i, f"{val:.3f}%", va="center", fontsize=8.0, fontweight="bold",
            bbox=dict(boxstyle="square,pad=0.10", fc="white", ec="none", alpha=0.90), zorder=5,
        )
    ax2.axvline(1.00, color="#666666", ls="--", lw=1.1, label="1,00% reference (S, C, X & Exo < 1%!)")
    ax2.set_xlim(0, 3.05)
    ax2.set_yticks(yc)
    ax2.set_yticklabels([lbl for lbl, _, _ in co_items], fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax2.set_title("N57 Kumulative Kohortegrænser (Zero-Forced-Negatives)")
    ax2.legend(loc="upper right", frameon=True, fontsize=7.6)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N57: 1.000 Sub-ms Stjerner (6.120 Scans, 205,35 Mia. Px) — 3/4 Bånd <1%, k=2 til N58")
    fig.savefig(FIG / "fig5_n57_1000star_subms_trajectory.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 6: Symmetric Dual-Regime Synthesis (1,000 Fine N54 vs 1,000 Sub-ms N57)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.9), constrained_layout=True)
    c54 = n54_sum["cohorts"]

    cats = ["All-Sky\n1.000", "Nord GBT\nSamlet", "Syd Parkes\nSamlet", "Exoplanet\nVærter", "Højfrekvent\nC+X (4–12 GHz)"]
    fine_vals = [
        c54["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"],
    ]
    sub_vals = [
        c57["COMBINED_ALLSKY_SUBMS_1000STAR_EFF"]["jeffreys_f95_pct"],
        c57["COMBINED_NORTH_GBT_892_EFF"]["jeffreys_f95_pct"],
        c57["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"],
        c57["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c57["COMBINED_CXBAND_SUBMS_EFF"]["jeffreys_f95_pct"],
    ]
    xc = np.arange(len(cats))
    bw = 0.34
    bf1 = ax1.bar(xc - bw / 2 - 0.02, fine_vals, width=bw, color="#1b9e77", edgecolor="black", lw=0.6, label="Fin-kanal L+S+C+X (N54: 1.000 stjerner, k=0)")
    bf2 = ax1.bar(xc + bw / 2 + 0.02, sub_vals, width=bw, color="#1f78b4", edgecolor="black", lw=0.6, label="Sub-ms 349,5µs (N57: 1.000 stjerner, k=2)")
    # Theoretical k=0 floor ticks on N57 bars affected by k=2
    for xi_f, fl_v in [(0, 0.197), (1, 0.221), (3, 0.343)]:
        ax1.plot([xi_f + 0.02, xi_f + bw + 0.02], [fl_v, fl_v], color="#d62728", lw=2.0, ls="--", zorder=5,
                 label="Teoretisk k=0 gulv (N58)" if xi_f == 0 else None)
    for b_idx, bars in enumerate((bf1, bf2)):
        for j, rect in enumerate(bars):
            h = rect.get_height()
            dx_b = -0.05 if b_idx == 0 else 0.05
            ax1.text(rect.get_x() + rect.get_width() / 2.0 + dx_b, h + 0.05, f"{h:.3f}%", ha="center", va="bottom", fontsize=7.1, fontweight="bold")
    ax1.axhline(1.00, color="#666666", ls=":", lw=1.0, label="1,00% Dual-Regime Reference")
    ax1.set_xticks(xc)
    ax1.set_xticklabels(cats, fontsize=8.3)
    ax1.set_ylim(0, 2.25)
    ax1.set_ylabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("Symmetrisk Sammenligning: 1.000 Fin-Kanal vs. 1.000 Sub-ms")
    ax1.legend(loc="upper left", frameon=True, fontsize=7.6)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    n_bars = [
        ("Fin-Kanal All-Sky (N54, k=0)", 1000, "#1b9e77"),
        ("Sub-ms All-Sky (N57, k=2)", 1000, "#1f78b4"),
        ("Ren Sub-ms RFI ≤80% (N57, k=0)", 903, "#2b8cbe"),
        ("Sub-ms Exoplaneter (N57, k=2)", 576, "#d95f02"),
        ("Sub-ms C+X (N57, k=0)", 454, "#984ea3"),
        ("Fin-Kanal C+X (N54, k=0)", 432, "#8da0cb"),
        ("Fin-Kanal Exoplaneter (N54, k=0)", 340, "#66c2a5"),
    ]
    yn = np.arange(len(n_bars))
    vn = [v for _, v, _ in n_bars]
    cn = [c for _, _, c in n_bars]
    ax2.barh(yn, vn, color=cn, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(vn):
        ax2.text(val + 16, i, f"n = {val}", va="center", fontsize=8.5, fontweight="bold")
    ax2.set_xlim(0, 1180)
    ax2.set_yticks(yn)
    ax2.set_yticklabels([lbl for lbl, _, _ in n_bars], fontsize=8.4)
    ax2.invert_yaxis()
    ax2.set_xlabel("Antal unikke observerede stjerner / mål")
    ax2.set_title("Symmetrisk Dual-Regime Dækning: 1.000 + 1.000 Stjerner!")
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N57 Dual-Regime Syntese: 1.000 Fin-Kanal (N54, k=0) + 1.000 Sub-ms (N57, k=2 → N58)")
    fig.savefig(FIG / "fig6_n57_symmetric_1000fine_1000subms_synthesis.png", bbox_inches="tight")
    plt.close(fig)
    print("WROTE 6 N57 FIGURES TO:", FIG)


if __name__ == "__main__":
    main()
