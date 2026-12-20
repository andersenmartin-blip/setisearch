#!/usr/bin/env python3
"""Generate 6 publication-quality 300-DPI figures for Spor N56 (830-Star / 171.13B Pixels Sub-ms C/X & Exoplanet SETI)."""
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
WS = ROOT / "analysis_workspace/work_n56_20261219_830star_171b_subms_cx419_exo405_radio"
INP = ROOT / "inputs_n56_20261219"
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
]

BAND_COLORS = {
    "GBT_C": "#d95f02",
    "GBT_X": "#1f78b4",
}

PILLAR_COLORS = {
    "PROVEN_RFI_S2_KNOWN_RFI_BAND": "#2ca02c",
    "PROVEN_RFI_S4_CROSS_SKY_PEER": "#984ea3",
    "PROVEN_RFI_S5_R1_FULLSCAN_OFF": "#ff7f00",
    "PROVEN_RFI_S6_R4_0002_CARRIER": "#1f78b4",
}

PILLAR_LABELS = {
    "PROVEN_RFI_S2_KNOWN_RFI_BAND": "RFI (S2 Kendt Sat)",
    "PROVEN_RFI_S4_CROSS_SKY_PEER": "RFI (S4 Cross-Sky)",
    "PROVEN_RFI_S5_R1_FULLSCAN_OFF": "RFI (S5_R1 5-vin OFF)",
    "PROVEN_RFI_S6_R4_0002_CARRIER": "RFI (S6_R4 .0002.h5)",
}

plt.rcParams.update({
    "font.size": 10.0,
    "axes.titlesize": 11.4,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.0,
    "xtick.labelsize": 8.9,
    "ytick.labelsize": 8.9,
    "legend.fontsize": 8.2,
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


def extract_prior_720_coords() -> list[tuple[float, float]]:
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
    man = json.loads((INP / "n56_110star_830subms_cx_exo_manifest.json").read_text(encoding="utf-8"))
    man_by_star = {c["star"]: c for c in man["cadences"]}
    per_star = load_csv(RES / "N56_PER_STAR_SUMMARY.csv")
    bench = load_csv(RES / "N56_INJECTION_BENCHMARK.csv")
    verdicts = load_csv(RES / "N56_STAGE3_FORENSIC_VERDICTS.csv")
    top16 = load_csv(RES / "N56_TOP16_FORENSIC_VETTING.csv")
    analyzer_sum = json.loads((RES / "N56_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    stage3_sum = json.loads((RES / "N56_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n46_sum = json.loads((ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n49_sum = json.loads((ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n52_sum = json.loads((ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics/results/N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n55_sum = json.loads((ROOT / "analysis_workspace/work_n55_20261219_720star_149b_subms_cx309_exo350_radio/results/N55_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n54_sum = json.loads((ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio/results/N54_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    unresolved_set = set(stage3_sum["unresolved_stars_n56_list"])
    rfi_trig_set = {r["star"] for r in verdicts if r["unresolved_eti"] == "0"} - unresolved_set
    prior_pts = extract_prior_720_coords()

    # ------------------------------------------------------------------
    # Fig 1: All-sky 830-Star Sub-ms Aitoff Map + GBT C/X Freq vs Dist
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(14.4, 6.4), constrained_layout=True)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.52, 1.0])
    ax1 = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax1.grid(True, linestyle=":", alpha=0.45, color="#888888")

    pr_ra = np.array([x[0] for x in prior_pts])
    pr_dec = np.array([x[1] for x in prior_pts])
    ax1.scatter(
        ra_to_aitoff(pr_ra), np.radians(pr_dec),
        s=15, color="#9aa0a6", alpha=0.48, edgecolors="none",
        label="Tidligere N23–N55 sub-ms (720 stjerner)", zorder=2,
    )

    for band in ("GBT_C", "GBT_X"):
        sub = [r for r in per_star if r["band_family"] == band]
        ra = np.array([float(r["ra_deg"]) for r in sub])
        dec = np.array([float(r["dec_deg"]) for r in sub])
        exo = np.array([r["is_exoplanet_host"] == "True" for r in sub])
        ax1.scatter(
            ra_to_aitoff(ra[exo]), np.radians(dec[exo]),
            s=62, marker="o", color=BAND_COLORS[band], edgecolors="black", linewidths=0.65,
            label=f"N56 {band} exoplanet ({int(exo.sum())})", zorder=4,
        )
        if np.any(~exo):
            ax1.scatter(
                ra_to_aitoff(ra[~exo]), np.radians(dec[~exo]),
                s=52, marker="^", color=BAND_COLORS[band], edgecolors="black", linewidths=0.65,
                label=f"N56 {band} øvrig ({int((~exo).sum())})", zorder=4,
            )

    trig_rows = [r for r in per_star if r["star"] in rfi_trig_set]
    if trig_rows:
        ax1.scatter(
            ra_to_aitoff(np.array([float(r["ra_deg"]) for r in trig_rows])),
            np.radians(np.array([float(r["dec_deg"]) for r in trig_rows])),
            s=145, facecolors="none", edgecolors="#2ca02c", linewidths=1.8, zorder=6,
            label=f"11 triggere → RFI ({len(trig_rows)} unikke stjerner, k=0)",
        )
    gj_row = [r for r in per_star if r["star"] == "GJ15A"]
    if gj_row:
        r = gj_row[0]
        x_pt = float(ra_to_aitoff(np.array([float(r["ra_deg"])]))[0])
        y_pt = math.radians(float(r["dec_deg"]))
        ax1.annotate(
            "GJ15A\n(3,56 pc)",
            xy=(x_pt, y_pt), xytext=(22, 22), textcoords="offset points",
            ha="center", fontsize=7.8, fontweight="bold", color="#a63603",
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#d95f02", alpha=0.94),
            arrowprops=dict(arrowstyle="->", color="#d95f02", lw=1.0), zorder=7,
        )
    ax1.set_title("All-Sky 830-Stjerne Sub-ms Kort (5.100 Scanninger)", pad=18)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=2, frameon=True, framealpha=0.95)

    # Panel B: Center Frequency vs Distance
    ax2 = fig.add_subplot(gs[0, 1])
    for band in ("GBT_C", "GBT_X"):
        sub = [r for r in per_star if r["band_family"] == band]
        dists = np.array([float(r["dist_pc"]) for r in sub])
        freqs = np.array([float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3 for r in sub])
        exo = np.array([r["is_exoplanet_host"] == "True" for r in sub])
        ax2.scatter(
            dists[exo], freqs[exo], s=56, marker="o", color=BAND_COLORS[band],
            edgecolors="black", lw=0.65, label=f"{band} Exoplanet ({int(exo.sum())})",
        )
        if np.any(~exo):
            ax2.scatter(
                dists[~exo], freqs[~exo], s=48, marker="^", color=BAND_COLORS[band],
                alpha=0.78, edgecolors="black", lw=0.6, label=f"{band} Øvrig ({int((~exo).sum())})",
            )
    if trig_rows:
        ax2.scatter(
            [float(r["dist_pc"]) for r in trig_rows],
            [float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3 for r in trig_rows],
            s=135, facecolors="none", edgecolors="#2ca02c", lw=1.7, zorder=6,
            label=f"Stage 2 → RFI ({len(trig_rows)} stjerner)",
        )
    if gj_row:
        r = gj_row[0]
        d_v = float(r["dist_pc"])
        f_v = float(man_by_star[r["star"]]["center_freq_mhz"]) / 1e3
        ax2.annotate(
            "GJ15A (3,56 pc\n94,5 PW EIRP)",
            xy=(d_v, f_v), xytext=(48, 22), textcoords="offset points",
            ha="center", fontsize=7.6, fontweight="bold", color="#a63603",
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#d95f02", alpha=0.94),
            arrowprops=dict(arrowstyle="->", color="#d95f02", lw=0.95), zorder=7,
        )
    ax2.axhspan(4.5, 9.1, color="#d95f02", alpha=0.06)
    ax2.axhspan(9.1, 12.6, color="#1f78b4", alpha=0.06)
    ax2.set_xscale("log")
    ax2.set_xlim(2.5, 1300)
    ax2.set_ylim(4.6, 12.6)
    ax2.set_xlabel("Afstand d (parsec, log)")
    ax2.set_ylabel("Centerfrekvens (GHz)")
    ax2.set_title("110 GBT C/X Stjerner (61 Exo, 18 Dual-Regime)")
    ax2.grid(True, which="both", linestyle=":", alpha=0.4)
    ax2.legend(loc="center left", frameon=True, fontsize=7.8)

    fig.suptitle("Spor N56: +110 Urørte GBT C/X Stjerner (61 Exoplaneter inkl. GJ15A, 171,13 Mia. Pixels)")
    fig.savefig(FIG / "fig1_n56_830star_sky_and_cx_bands.png", bbox_inches="tight")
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
    ax1.set_title("2.000 Forsøg: 97,25% Recall vs. 0,00% Klassisk")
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
    ax3.set_ylim(-3, 70)
    ax3.set_ylabel("Masket RFI-andel (%)")
    ax3.set_title("RFI-belastning: C-bånd vs. X-bånd (0 stjerner >80%)")
    ax3.grid(axis="y", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N56 Kalibrering (TIC376524552 GBT_C + TIC436875934 GBT_X) & Spektral RFI-Kvalitet")
    fig.savefig(FIG / "fig2_n56_2000trial_benchmark_and_rfi.png", bbox_inches="tight")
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
        first_ring = True
        for r in per_star:
            if r["star"] in trig_stars_by_col[ycol]:
                xv, yv = max(lo_lim, float(r[xcol])), max(lo_lim, float(r[ycol]))
                ax.scatter(
                    [xv], [yv], s=135, facecolors="none", edgecolors="#2ca02c", lw=1.9, zorder=6,
                    label="Trigger → RFI (k=0)" if first_ring else None,
                )
                first_ring = False
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlim(lo_lim, max_xy); ax.set_ylim(lo_lim, max_xy)
        ax.set_xlabel("OFF max score (log σ)")
        ax.set_ylabel("ON score (log σ)")
        ax.set_title(title)
        ax.grid(True, which="both", linestyle=":", alpha=0.4)
        ax.legend(loc="lower right", frameon=True, fontsize=8.0)

    fig.suptitle("Spor N56 ON vs. OFF Kanaldiagnostik på Alle 110 GBT C/X Stjerner (11 Triggere → Alle RFI)")
    fig.savefig(FIG / "fig3_n56_on_off_channel_diagnostics.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 4: Stage 3 Forensic Vetting (11 Triggers) & Top-16 Tails
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 6.4), constrained_layout=True)
    y_t = np.arange(len(verdicts))
    t_labels = [f"{r['star']} ({r['channel'].split('_')[0]}, {r['band_family']})" for r in verdicts]
    on_scores = [float(r["on_score"]) for r in verdicts]
    off_scores = [float(r["off_max_score"]) for r in verdicts]
    colors_v = [PILLAR_COLORS.get(r["forensic_verdict"], "#2ca02c") for r in verdicts]
    ax1.barh(y_t + 0.18, on_scores, height=0.34, color=colors_v, alpha=0.88, label="ON Stage 2 score")
    ax1.barh(y_t - 0.18, off_scores, height=0.34, color="#7f7f7f", alpha=0.72, label="t0=0s OFF max score")
    for idx_v, r in enumerate(verdicts):
        tag = PILLAR_LABELS.get(r["forensic_verdict"], r["forensic_verdict"])
        tc = PILLAR_COLORS.get(r["forensic_verdict"], "#1b7837")
        ax1.text(max(on_scores[idx_v], off_scores[idx_v]) * 1.15, idx_v, tag, va="center", fontsize=7.6, color=tc, fontweight="bold")
    ax1.set_xscale("log")
    ax1.set_xlim(1.0, 5200)
    ax1.set_yticks(y_t)
    ax1.set_yticklabels(t_labels, fontsize=8.2)
    ax1.invert_yaxis()
    ax1.set_xlabel("Detektor-score (log σ)")
    ax1.set_title("Alle 11 Triggere: 4 S2 + 1 S4 + 2 S5_R1 + 4 S6_R4 (k=0)")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.0)
    ax1.grid(axis="x", linestyle=":", alpha=0.45)

    y_16 = np.arange(len(top16))
    l_16 = [f"{r['star']} ({r['channel'].split('_')[0]}, {r['band_family']})" for r in top16]
    s_on = [float(r["on_score"]) for r in top16]
    s_off = [float(r["off_max_score"]) for r in top16]
    c_16 = ["#2ca02c" if r["status"] == "TRIGGERED" else "#4e79a7" for r in top16]
    ax2.barh(y_16 + 0.18, s_on, height=0.34, color=c_16, alpha=0.88, label="ON score (blå=hale, grøn=RFI)")
    ax2.barh(y_16 - 0.18, s_off, height=0.34, color="#bab0ac", alpha=0.86, label="OFF max score")
    ax2.set_xscale("log")
    ax2.set_xlim(1.0, 6500)
    ax2.set_yticks(y_16)
    ax2.set_yticklabels(l_16, fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlabel("Score (log σ)")
    ax2.set_title("Top-16 Rangering (13 Sub-Gate Haler + 3 RFI-Triggere)")
    ax2.legend(loc="lower right", frameon=True, fontsize=8.0)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N56 Stage 3 Forensik: Alle 11/11 Triggere Objektivt Bevist RFI → k = 0 Uafklarede")
    fig.savefig(FIG / "fig4_n56_top16_and_forensic_vetting.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 5: 830-Star Sub-ms Trajectory (N23 -> N56)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.7), constrained_layout=True)
    c46 = n46_sum["cohorts"]
    c49 = n49_sum["cohorts"]
    c52 = n52_sum["cohorts"]
    c55 = n55_sum["cohorts"]
    c56 = stage3_sum["cohorts"]

    milestones_stars = [50, 100, 200, 250, 276, 400, 500, 610, 720, 830]
    milestones_lbls = ["N23\n(50)", "N27–29\n(100)", "N32–33\n(200)", "N35\n(250)", "N37\n(276)", "N45–46\n(400)", "N48–49\n(500)", "N51–52\n(610)", "N55\n(720)", "N56\n(830)"]
    allsky_hist = [
        3.77, 1.91, 0.96, 0.77, 0.70,
        c46["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["jeffreys_f95_pct"],
        c55["COMBINED_ALLSKY_SUBMS_720STAR_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_ALLSKY_SUBMS_830STAR_EFF"]["jeffreys_f95_pct"],
    ]
    exo_hist = [
        None, None, None, None, None,
        c46["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c49["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]["jeffreys_f95_pct"],
        c52["COMBINED_ALLSKY_SUBMS_EXO_296_EFF"]["jeffreys_f95_pct"],
        c55["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
    ]

    xi = np.arange(len(milestones_stars))
    ax1.plot(xi, allsky_hist, "o-", color="#1f78b4", lw=2.2, ms=6.5, label="All-Sky Sub-ms EFF (k=0)")
    for idx_m, val in enumerate(allsky_hist):
        if idx_m == 9:
            ax1.text(idx_m, val - 0.10, f"{val:.3f}%", ha="center", va="top", fontsize=7.2, fontweight="bold")
        elif idx_m == 8:
            ax1.text(idx_m, val - 0.10, f"{val:.2f}%", ha="center", va="top", fontsize=7.2, fontweight="bold")
        else:
            ax1.text(idx_m, val + 0.14, f"{val:.2f}%", ha="center", va="bottom", fontsize=7.3, fontweight="bold")
    exo_x = [i for i, v in enumerate(exo_hist) if v is not None]
    exo_y = [v for v in exo_hist if v is not None]
    ax1.plot(exo_x, exo_y, "D--", color="#d95f02", lw=2.0, ms=6.5, label="Sub-ms Exoplaneter EFF (k=0 → 424 værter)")
    for ex_i, ey_i in zip(exo_x, exo_y):
        ax1.text(ex_i, ey_i + 0.14, f"{ey_i:.2f}%" if ex_i != 9 else f"{ey_i:.3f}%", ha="center", va="bottom", fontsize=7.2, color="#a63603", fontweight="bold")
    ax1.axhline(0.25, color="#1f78b4", ls=":", lw=1.1, label="Sub-0,25% All-Sky mål (brudt: 0,237%)")
    ax1.axhline(0.50, color="#d95f02", ls=":", lw=1.1, label="Sub-0,50% Exo/C+X mål (brudt: 0,464% / 0,469%)")
    ax1.set_xticks(xi)
    ax1.set_xticklabels(milestones_lbls, fontsize=7.6)
    ax1.set_ylim(-0.24, 4.45)
    ax1.axhline(0.0, color="#cccccc", lw=0.7, zorder=0)
    ax1.set_ylabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("Sub-ms Udvikling N23 → N56 (50 → 830 Stjerner, 171,13 Mia. Px)")
    ax1.legend(loc="upper right", frameon=True, fontsize=7.6)
    ax1.grid(True, linestyle=":", alpha=0.45)

    co_items = [
        ("830-Stjerne All-Sky Sub-ms (k=0)", c56["COMBINED_ALLSKY_SUBMS_830STAR_EFF"]["jeffreys_f95_pct"], "#1f78b4"),
        ("Ren Sub-ms RFI ≤80% (n=795, k=0)", c56["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"], "#2b8cbe"),
        ("Kumulativ Nord GBT (n=722, k=0)", c56["COMBINED_NORTH_GBT_722_EFF"]["jeffreys_f95_pct"], "#74a9cf"),
        ("Sub-ms Exoplaneter (n=424, k=0)", c56["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#d95f02"),
        ("Sub-ms GBT C+X (n=419, k=0)", c56["COMBINED_CXBAND_SUBMS_419_EFF"]["jeffreys_f95_pct"], "#984ea3"),
        ("Kumulativ Syd Parkes (n=108, k=0)", c56["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"], "#1b9e77"),
    ]
    yc = np.arange(len(co_items))
    vc = [v for _, v, _ in co_items]
    cc = [c for _, _, c in co_items]
    ax2.barh(yc, vc, color=cc, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(vc):
        ax2.text(
            val + 0.035, i, f"{val:.3f}%", va="center", fontsize=8.3, fontweight="bold",
            bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.90), zorder=5,
        )
    ax2.axvline(0.50, color="#d95f02", ls="--", lw=1.1, label="0,50% Exo & C+X tærskel")
    ax2.axvline(0.25, color="#1f78b4", ls=":", lw=1.1, label="0,25% All-Sky tærskel")
    ax2.set_xlim(0, 2.35)
    ax2.set_yticks(yc)
    ax2.set_yticklabels([lbl for lbl, _, _ in co_items], fontsize=8.3)
    ax2.invert_yaxis()
    ax2.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax2.set_title("N56 Kumulative Kohortegrænser (Alle k = 0)")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.0)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N56 Milepæle: 830 Stjerner (<0,25%), 424 Exo (<0,50%) & 419 C+X (<0,50%) — Alle k = 0")
    fig.savefig(FIG / "fig5_n56_830star_subms_trajectory.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 6: Dual-Regime Radio-SETI Grand Synthesis (Fine 1000 vs Sub-ms 830)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.8), constrained_layout=True)
    c54 = n54_sum["cohorts"]

    cats = ["All-Sky\nSamlet", "Nord GBT\nSamlet", "Syd Parkes\nSamlet", "Exoplanet\nVærter", "Højfrekvent\nC+X (4–12 GHz)"]
    fine_vals = [
        c54["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"],
        c54["COMBINED_ALLSKY_CXBAND_EFF"]["jeffreys_f95_pct"],
    ]
    sub_vals = [
        c56["COMBINED_ALLSKY_SUBMS_830STAR_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_NORTH_GBT_722_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_SOUTH_PARKES_108_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"],
        c56["COMBINED_CXBAND_SUBMS_419_EFF"]["jeffreys_f95_pct"],
    ]
    xc = np.arange(len(cats))
    bw = 0.34
    bf1 = ax1.bar(xc - bw / 2 - 0.02, fine_vals, width=bw, color="#1b9e77", edgecolor="black", lw=0.6, label="Fin-kanal L+S+C+X (N54: 1.000 stjerner, k=0)")
    bf2 = ax1.bar(xc + bw / 2 + 0.02, sub_vals, width=bw, color="#1f78b4", edgecolor="black", lw=0.6, label="Sub-ms 349,5µs (N56: 830 stjerner, k=0)")
    for b_idx, bars in enumerate((bf1, bf2)):
        for j, rect in enumerate(bars):
            h = rect.get_height()
            dx_b = -0.05 if b_idx == 0 else 0.05
            ax1.text(rect.get_x() + rect.get_width() / 2.0 + dx_b, h + 0.05, f"{h:.3f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax1.axhline(0.50, color="#666666", ls="--", lw=1.0, label="0,50% Dual-Regime Reference")
    ax1.set_xticks(xc)
    ax1.set_xticklabels(cats, fontsize=8.4)
    ax1.set_ylim(0, 2.25)
    ax1.set_ylabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("Dual-Regime Sammenligning: 1.000 Fin-Kanal vs. 830 Sub-ms")
    ax1.legend(loc="upper left", frameon=True, fontsize=8.0)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    n_bars = [
        ("Fin-Kanal All-Sky (N54, k=0)", 1000, "#1b9e77"),
        ("Sub-ms All-Sky (N56, k=0)", 830, "#1f78b4"),
        ("Fin-Kanal C+X (N54, k=0)", 432, "#8da0cb"),
        ("Sub-ms Exoplaneter (N56, k=0)", 424, "#d95f02"),
        ("Sub-ms C+X (N56, k=0)", 419, "#984ea3"),
        ("Fin-Kanal Exoplaneter (N54, k=0)", 340, "#66c2a5"),
        ("N56 Nye Dual-Regime (N56)", 18, "#e78ac3"),
    ]
    yn = np.arange(len(n_bars))
    vn = [v for _, v, _ in n_bars]
    cn = [c for _, _, c in n_bars]
    ax2.barh(yn, vn, color=cn, height=0.56, edgecolor="black", lw=0.6)
    for i, val in enumerate(vn):
        ax2.text(val + 16, i, f"n = {val}", va="center", fontsize=8.6, fontweight="bold")
    ax2.set_xlim(0, 1180)
    ax2.set_yticks(yn)
    ax2.set_yticklabels([lbl for lbl, _, _ in n_bars], fontsize=8.5)
    ax2.invert_yaxis()
    ax2.set_xlabel("Antal unikke observerede stjerner / mål")
    ax2.set_title("Dual-Regime Dækning i Tal (Sub-ms Exo 424 & C+X 419 > 400!)")
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N56 Dual-Regime Syntese: 1.000 Fin-Kanal (N54, k=0) + 830 Sub-ms (N56, k=0)")
    fig.savefig(FIG / "fig6_n56_dual_regime_cx_exo_synthesis.png", bbox_inches="tight")
    plt.close(fig)
    print("WROTE 6 N56 FIGURES TO:", FIG)


if __name__ == "__main__":
    main()
