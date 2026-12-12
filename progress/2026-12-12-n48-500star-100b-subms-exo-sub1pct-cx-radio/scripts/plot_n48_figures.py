#!/usr/bin/env python3
"""Generate 6 publication-quality 300-DPI figures for Spor N48 (500-Star / >104B Pixels Sub-ms SETI)."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio"
INP = ROOT / "inputs_n48_20261212"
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
]

BAND_COLORS = {
    "PARKES_S": "#1b9e77",
    "GBT_L": "#7570b3",
    "GBT_S": "#e7298a",
    "GBT_C": "#d95f02",
    "GBT_X": "#1f78b4",
}

plt.rcParams.update({
    "font.size": 10.5,
    "axes.titlesize": 12.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "legend.fontsize": 9.0,
    "figure.titlesize": 13.5,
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
    return -lon  # sky convention: East left


def extract_prior_400_coords() -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for p in PRIOR_SUBMS_MANIFESTS:
        if not p.exists():
            continue
        obj = json.loads(p.read_text(encoding="utf-8"))
        items = obj.get("cadences") or obj.get("targets") or obj.get("stars") or []
        for it in items:
            ra = it.get("ra_deg")
            dec = it.get("dec_deg")
            if ra is None and isinstance(it.get("target_meta"), dict):
                ra = it["target_meta"].get("ra_deg")
                dec = it["target_meta"].get("dec_deg")
            if ra is not None and dec is not None:
                pts.append((float(ra), float(dec)))
    return pts


def main() -> None:
    per_star = load_csv(RES / "N48_PER_STAR_SUMMARY.csv")
    bench = load_csv(RES / "N48_INJECTION_BENCHMARK.csv")
    verdicts = load_csv(RES / "N48_STAGE3_FORENSIC_VERDICTS.csv")
    top16 = load_csv(RES / "N48_TOP16_FORENSIC_VETTING.csv")
    analyzer_sum = json.loads((RES / "N48_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    stage3_sum = json.loads((RES / "N48_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n47_sum = json.loads((ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio/results/N47_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n46_sum = json.loads((ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n37_sum = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    unresolved_set = set(stage3_sum["unresolved_stars_n48_list"])
    proven_rfi_set = {r["star"] for r in verdicts if r["unresolved_eti"] == "0"} - unresolved_set

    # ------------------------------------------------------------------
    # Fig 1: All-sky 500-Star Sub-ms Aitoff Map (400 prior + 100 N48)
    # ------------------------------------------------------------------
    prior_pts = extract_prior_400_coords()
    fig = plt.figure(figsize=(12.2, 6.8), constrained_layout=True)
    ax = fig.add_subplot(111, projection="aitoff")
    ax.grid(True, linestyle=":", alpha=0.45, color="#888888")

    if prior_pts:
        pr_ra = np.array([x[0] for x in prior_pts])
        pr_dec = np.array([x[1] for x in prior_pts])
        ax.scatter(
            ra_to_aitoff(pr_ra), np.radians(pr_dec),
            s=22, color="#9aa0a6", alpha=0.55, edgecolors="none",
            label=f"Tidligere N23–N45 sub-ms mål (n={len(prior_pts)})", zorder=2,
        )

    for band in ("PARKES_S", "GBT_L", "GBT_S", "GBT_C", "GBT_X"):
        sub = [r for r in per_star if r["band_family"] == band]
        ra = np.array([float(r["ra_deg"]) for r in sub])
        dec = np.array([float(r["dec_deg"]) for r in sub])
        exo = np.array([r["is_exoplanet_host"] == "True" for r in sub])
        ax.scatter(
            ra_to_aitoff(ra[exo]), np.radians(dec[exo]),
            s=72, marker="o", color=BAND_COLORS[band], edgecolors="black", linewidths=0.7,
            label=f"N48 {band} exoplanet ({int(exo.sum())}) / øvrige ({int((~exo).sum())})", zorder=4,
        )
        if np.any(~exo):
            ax.scatter(
                ra_to_aitoff(ra[~exo]), np.radians(dec[~exo]),
                s=58, marker="^", color=BAND_COLORS[band], edgecolors="black", linewidths=0.7, zorder=4,
            )

    # Highlight the 4 Stage 3 unresolved stars with well-separated callouts
    offsets = {
        "HIP7339": (18, 16),
        "LHS1140": (-68, -22),
        "TIC21832928": (16, -24),
        "TIC239332587": (-76, 18),
    }
    unr_rows = [r for r in per_star if r["star"] in unresolved_set]
    ax.scatter(
        ra_to_aitoff(np.array([float(r["ra_deg"]) for r in unr_rows])),
        np.radians(np.array([float(r["dec_deg"]) for r in unr_rows])),
        s=190, facecolors="none", edgecolors="#d62728", linewidths=2.0, zorder=6,
        label=f"Stage 3 uafklarede kandidater (k={len(unr_rows)})",
    )
    for r in unr_rows:
        x_pt = float(ra_to_aitoff(np.array([float(r["ra_deg"])]))[0])
        y_pt = math.radians(float(r["dec_deg"]))
        dx, dy = offsets.get(r["star"], (14, 14))
        ax.annotate(
            f"{r['star']} ({r['band_family']})",
            xy=(x_pt, y_pt), xytext=(dx, dy), textcoords="offset points",
            fontsize=8.5, fontweight="bold", color="#a50f15",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#d62728", alpha=0.9),
            arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.0),
            zorder=7,
        )

    ax.set_title(
        "Spor N48: All-Sky 500-Stjerne Sub-ms Radio-SETI Kort (3.120 Scanninger, 104,69 Mia. Pixels)",
        pad=26,
    )
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=True, framealpha=0.95)
    fig.savefig(FIG / "fig_n48_01_allsky_500star_100b_subms_map.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 2: 2,000-Trial Multi-Band Injection Benchmark & Classical vs P1-P4
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.6), constrained_layout=True)
    suites = [
        ("P1_PERIODIC_BEACON_FFT", "P1\nPeriodisk\nFFT"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2\nDispers.\nPuls"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3\nSubbånd\nPakke"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4\nKodet\nPPM-tog"),
        ("NULL_NOISE_FPR", "Nullstøj\n(FPR\n0/400)"),
    ]
    cal = analyzer_sum["calibration"]
    x = np.arange(len(suites))
    w = 0.27
    own_vals = [cal[s]["recall_own_pct"] if s != "NULL_NOISE_FPR" else cal[s]["fpr_pct"] for s, _ in suites]
    any_vals = [cal[s]["recall_any_pct"] if s != "NULL_NOISE_FPR" else cal[s]["fpr_pct"] for s, _ in suites]
    cl_vals = [cal[s]["classical_18s_recall_pct"] if s != "NULL_NOISE_FPR" else cal[s]["classical_fpr_pct"] for s, _ in suites]

    b1 = ax1.bar(x - w, own_vals, width=w, color="#1f78b4", label="Sub-ms Egen Kanal (P1–P4)")
    b2 = ax1.bar(x, any_vals, width=w, color="#33a02c", label="Sub-ms Vilkårlig Kanal")
    b3 = ax1.bar(x + w, cl_vals, width=w, color="#7f7f7f", label="Klassisk 18s Smalbånd")

    for b_idx, bars in enumerate((b1, b2, b3)):
        for rect in bars:
            h = rect.get_height()
            if h >= 1.0 or b_idx == 2:
                y_off = 2.0 if b_idx != 1 else 6.0
                ax1.text(rect.get_x() + rect.get_width() / 2.0, h + y_off, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.6)

    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in suites])
    ax1.set_ylim(0, 134)
    ax1.set_ylabel("Detektionsrate / FPR (%)")
    ax1.set_title("2.000 Ægte Båndstøj-Forsøg: 97,19% Recall vs. 0,00% Klassisk 18s")
    ax1.legend(loc="upper right", ncol=2, frameon=True, fontsize=8.3)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    # Panel B: Signal vs Null Score Distributions by Channel
    ch_specs = [
        ("P1_PERIODIC_BEACON_FFT", "p1_score", 7.0, "P1"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_score", 8.4, "P2"),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_score", 8.8, "P3"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_score", 6.5, "P4"),
    ]
    pos_scores, null_scores, labels_b, gates = [], [], [], []
    for s_name, col, gate, short in ch_specs:
        pos = [float(r[col]) for r in bench if r["suite"] == s_name]
        nul = [float(r[col]) for r in bench if r["suite"] == "NULL_NOISE_FPR"]
        pos_scores.append(pos)
        null_scores.append(nul)
        labels_b.append(short)
        gates.append(gate)

    pos_idx = np.arange(len(ch_specs))
    vp_pos = ax2.violinplot(pos_scores, positions=pos_idx - 0.17, widths=0.28, showmedians=True)
    vp_nul = ax2.violinplot(null_scores, positions=pos_idx + 0.17, widths=0.28, showmedians=True)
    for body in vp_pos["bodies"]:
        body.set_facecolor("#1f78b4")
        body.set_alpha(0.65)
    for body in vp_nul["bodies"]:
        body.set_facecolor("#e31a1c")
        body.set_alpha(0.55)
    for i, gate in enumerate(gates):
        ax2.plot([i - 0.34, i + 0.34], [gate, gate], linestyle="--", color="#222222", lw=1.3,
                 label="Låst tærskel" if i == 0 else None)
    ax2.set_yscale("log")
    ax2.set_ylim(0.5, 4000)
    ax2.set_xticks(pos_idx)
    ax2.set_xticklabels(labels_b)
    ax2.set_ylabel("Detektor-score (log σ)")
    ax2.set_title("Injiceret Signal (blå) vs. Autentisk OFF-Nullstøj (rød)")
    from matplotlib.patches import Patch
    handles = [
        Patch(facecolor="#1f78b4", alpha=0.65, label="Injiceret signal (400/kanal)"),
        Patch(facecolor="#e31a1c", alpha=0.55, label="Nullstøj (0/400 FPR)"),
        plt.Line2D([0], [0], color="#222222", lw=1.3, ls="--", label="Blindlåst tærskel"),
    ]
    ax2.legend(handles=handles, loc="upper left", frameon=True)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N48 Kalibrering (PARKES_S + GBT_C/X/S/L Ægte Båndskabeloner)")
    fig.savefig(FIG / "fig_n48_02_calibration_2000trial_p1_p4_multiband.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 3: E_iso Pulse Energy & EIRP Sensitivity vs Distance
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.6), constrained_layout=True)
    for band in ("PARKES_S", "GBT_C", "GBT_X", "GBT_S", "GBT_L"):
        sub = [r for r in per_star if r["band_family"] == band]
        dist = np.array([float(r["dist_pc"]) for r in sub])
        eiso = np.array([float(r["e_iso_pulse_tj"]) for r in sub])
        eirp = np.array([float(r["eirp_peak_gw"]) / 1e6 for r in sub])  # PW (1e15 W) = 1e6 GW
        exo = np.array([r["is_exoplanet_host"] == "True" for r in sub])
        ax1.scatter(dist[exo], eiso[exo], s=56, marker="o", color=BAND_COLORS[band], edgecolors="black", lw=0.6, label=f"{band} (n={len(sub)})")
        if np.any(~exo):
            ax1.scatter(dist[~exo], eiso[~exo], s=50, marker="^", color=BAND_COLORS[band], edgecolors="black", lw=0.6)
        ax2.scatter(dist[exo], eirp[exo], s=56, marker="o", color=BAND_COLORS[band], edgecolors="black", lw=0.6, label=f"{band}")
        if np.any(~exo):
            ax2.scatter(dist[~exo], eirp[~exo], s=50, marker="^", color=BAND_COLORS[band], edgecolors="black", lw=0.6)

    # Annotate nearest landmark stars and unresolved targets
    highlights_dist = {"LHS138_S": (10, -18), "LHS292": (12, 12), "LHS1140": (14, -18), "TIC21832928": (12, 12), "TIC239332587": (-70, 18), "HIP7339": (-64, -22)}
    for r in per_star:
        if r["star"] in highlights_dist:
            dx, dy = highlights_dist[r["star"]]
            d_v = float(r["dist_pc"])
            e_v = float(r["e_iso_pulse_tj"])
            p_v = float(r["eirp_peak_gw"]) / 1e6
            c_txt = "#a50f15" if r["star"] in unresolved_set else "#111111"
            ax1.annotate(r["star"], xy=(d_v, e_v), xytext=(dx, dy), textcoords="offset points",
                         fontsize=8.2, fontweight="bold", color=c_txt,
                         arrowprops=dict(arrowstyle="->", color=c_txt, lw=0.8),
                         bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=c_txt, alpha=0.88))
            ax2.annotate(r["star"], xy=(d_v, p_v), xytext=(dx, dy), textcoords="offset points",
                         fontsize=8.2, fontweight="bold", color=c_txt,
                         arrowprops=dict(arrowstyle="->", color=c_txt, lw=0.8),
                         bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=c_txt, alpha=0.88))

    for ax in (ax1, ax2):
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("Afstand d (parsec, log)")
        ax.grid(True, which="both", linestyle=":", alpha=0.4)

    ax1.set_ylabel(r"8,5$\sigma$ isotrop pulsenergi $E_{\mathrm{iso}}$ (TJ, log)")
    ax1.set_title("Sub-ms Pulsenergi-grænse (349,5 µs, 375 MHz)")
    ax1.legend(loc="lower right", frameon=True)

    ax2.set_ylabel(r"8,5$\sigma$ ækvivalent isotrop spidseffekt EIRP (PW, log)")
    ax2.set_title("Top-effektgrænse (O = Exoplanetvært [80], △ = Øvrig [20])")
    ax2.legend(loc="lower right", frameon=True)

    fig.suptitle("Spor N48 Fysisk Følsomhed på Tværs af Afstand & Frekvensbånd")
    fig.savefig(FIG / "fig_n48_03_eiso_fluence_sensitivity_cx_exo.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 4: Multi-Band RFI Masking & C/X Quietness vs L/S
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.6), constrained_layout=True)
    band_order = ["PARKES_S", "GBT_C", "GBT_X", "GBT_S", "GBT_L"]
    rfi_groups = [[float(r["mean_rfi_pct"]) for r in per_star if r["band_family"] == b] for b in band_order]
    bp = ax1.boxplot(rfi_groups, tick_labels=[f"{b}\n(n={len(g)})" for b, g in zip(band_order, rfi_groups)], patch_artist=True, widths=0.52)
    for patch, b in zip(bp["boxes"], band_order):
        patch.set_facecolor(BAND_COLORS[b])
        patch.set_alpha(0.65)
    for idx_b, (b, g) in enumerate(zip(band_order, rfi_groups), 1):
        med = np.median(g)
        jitter = np.linspace(-0.14, 0.14, len(g)) if len(g) > 1 else [0.0]
        ax1.scatter(idx_b + np.array(jitter), sorted(g), s=18, color="#222222", alpha=0.55, zorder=4)
        ax1.text(idx_b, min(99, max(g) + 3.0), f"med\n{med:.1f}%", ha="center", va="bottom", fontsize=8.2)
    ax1.set_ylim(-3, 108)
    ax1.set_ylabel("Masket spektral RFI-andel (%)")
    ax1.set_title("RFI-belastning pr. Bånd: Parkes S, C/X vs. GBT L")
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    # Panel B: Max ON vs Max OFF Stage 2 normalized score across all 100 stars
    for b in band_order:
        sub = [r for r in per_star if r["band_family"] == b]
        on_pk = [max(float(r["p1_on_2nd"]), float(r["p2_on_max"]), float(r["p3_on_max"]), float(r["p4_on_2nd"])) for r in sub]
        off_pk = [max(float(r["p1_off_max"]), float(r["p2_off_max"]), float(r["p3_off_max"]), float(r["p4_off_max"])) for r in sub]
        ax2.scatter(off_pk, on_pk, s=46, color=BAND_COLORS[b], alpha=0.8, edgecolors="black", lw=0.5, label=b)

    callouts_fig4 = {
        "HIP7339": (14, 6),
        "TIC98796344": (-85, 16),
        "TIC239332587": (14, 10),
        "TIC459837008": (-68, 34),
        "LHS1140": (-58, -28),
        "TIC21832928": (28, -22),
    }
    for r in per_star:
        if r["star"] in unresolved_set or r["star"] in proven_rfi_set:
            on_v = max(float(r["p1_on_2nd"]), float(r["p2_on_max"]), float(r["p3_on_max"]), float(r["p4_on_2nd"]))
            off_v = max(float(r["p1_off_max"]), float(r["p2_off_max"]), float(r["p3_off_max"]), float(r["p4_off_max"]))
            is_u = r["star"] in unresolved_set
            ec = "#d62728" if is_u else "#555555"
            ax2.scatter([off_v], [on_v], s=120, facecolors="none", edgecolors=ec, lw=1.8, zorder=6)
            dx, dy = callouts_fig4.get(r["star"], (12, 8))
            ax2.annotate(r["star"], xy=(off_v, on_v), xytext=(dx, dy), textcoords="offset points",
                         fontsize=7.8, fontweight="bold", color=ec,
                         bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=ec, alpha=0.9),
                         arrowprops=dict(arrowstyle="->", color=ec, lw=0.9), zorder=7)

    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlabel("Stærkeste OFF-reference score (log σ)")
    ax2.set_ylabel("Stærkeste ON-kandidat score (log σ)")
    ax2.set_title("ON vs. OFF Diskrimination på Alle 100 Stjerner")
    lims = [1.5, 40000]
    ax2.plot(lims, lims, "--", color="#666666", lw=1.1, label="ON = OFF (RFI-diagonale)")
    ax2.set_xlim(1.5, 40000)
    ax2.set_ylim(1.5, 12000)
    ax2.legend(loc="lower right", frameon=True, fontsize=8.3)
    ax2.grid(True, which="both", linestyle=":", alpha=0.4)

    fig.suptitle("Spor N48 Bånd-kvalitet & OFF-Scan Vetopower (C/X Stille Vindue vs. L-Bånd)")
    fig.savefig(FIG / "fig_n48_04_multiband_rfi_and_cx_quietness.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 5: Stage 2 & Stage 3 Forensic Vetting + Top-16 Subthreshold Tails
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.8), constrained_layout=True)

    # Panel A: All 9 Stage 2 Triggers with S1-S4 Forensic Verdict
    y_t = np.arange(len(verdicts))
    t_labels = [f"{r['star']}\n({r['channel'].split('_')[0]}, {r['band_family']})" for r in verdicts]
    on_scores = [float(r["on_score"]) for r in verdicts]
    off_scores = [float(r["off_max_score"]) for r in verdicts]
    colors_v = ["#d62728" if r["unresolved_eti"] == "1" else "#2ca02c" for r in verdicts]

    ax1.barh(y_t + 0.18, on_scores, height=0.34, color=colors_v, alpha=0.88, label="ON Stage 2 score")
    ax1.barh(y_t - 0.18, off_scores, height=0.34, color="#7f7f7f", alpha=0.72, label="OFF max score")
    for idx_v, r in enumerate(verdicts):
        tag = "UAFKLARET (overlevede S1–S4)" if r["unresolved_eti"] == "1" else "BEVIST RFI (S3 DM=0 kollaps)"
        ax1.text(max(on_scores[idx_v], off_scores[idx_v]) * 1.15, idx_v, tag, va="center", fontsize=8.0,
                 color="#a50f15" if r["unresolved_eti"] == "1" else "#1b7837", fontweight="bold")

    ax1.set_xscale("log")
    ax1.set_xlim(1.0, 9000)
    ax1.set_yticks(y_t)
    ax1.set_yticklabels(t_labels, fontsize=8.5)
    ax1.invert_yaxis()
    ax1.set_xlabel("Detektor-score (log σ)")
    ax1.set_title("Alle 9 Stage 2 Triggere: Zero-Forced-Negatives S1–S4 Dom")
    ax1.legend(loc="lower right", frameon=True)
    ax1.grid(axis="x", linestyle=":", alpha=0.45)

    # Panel B: Top-16 Tails (Sub-gate CLEAN tails vs Stage 2 triggers)
    y_16 = np.arange(len(top16))
    l_16 = [f"{r['star']} ({r['band_family']})" for r in top16]
    s_on = [float(r["on_score"]) for r in top16]
    s_off = [float(r["off_max_score"]) for r in top16]
    c_16 = ["#d62728" if r["status"] == "TRIGGERED" else "#4e79a7" for r in top16]
    ax2.barh(y_16 + 0.18, s_on, height=0.34, color=c_16, alpha=0.85, label="ON sub-/trigger score")
    ax2.barh(y_16 - 0.18, s_off, height=0.34, color="#bab0ac", alpha=0.85, label="OFF max score (RFI-korreleret)")
    ax2.set_xscale("log")
    ax2.set_yticks(y_16)
    ax2.set_yticklabels(l_16, fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlabel("P3-score (log σ)")
    ax2.set_title("Top-16 Sub-gate & Kandidat Halerevision (0% Forceret RFI)")
    ax2.legend(loc="lower right", frameon=True)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N48 Stage 3 Forensik: 2 RFI Bevist (S3) & 4 Kandidater Ærligt Bevaret")
    fig.savefig(FIG / "fig_n48_05_stage2_stage3_forensics_summary.png", bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 6: 500-Star Cumulative Rate Bounds & Dual-Regime Exoplanet Census
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.8), constrained_layout=True)

    c_n46 = n46_sum["cohorts"]
    c_n48 = stage3_sum["cohorts"]
    c_n47 = n47_sum["cohorts"]
    c_n37 = n37_sum["cohorts"]

    items_a = [
        ("Tidligere 400-Stjerne Sub-ms\n(k=0, n_eff=389.3)", c_n46["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"], "#6baed6"),
        ("Samlet 500-Stjerne Sub-ms\n(k=4, n_eff=486.5)", c_n48["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["jeffreys_f95_pct"], "#d95f02"),
        ("Kumulativ Nord GBT Sub-ms\n(k=4, n_eff=381.3)", c_n48["COMBINED_NORTH_GBT_EFF"]["jeffreys_f95_pct"], "#fd8d3c"),
        ("Kumulativ Syd Parkes Sub-ms\n(k=0, n_eff=105.2, arkiv udtømt)", c_n48["COMBINED_SOUTH_PARKES_EFF"]["jeffreys_f95_pct"], "#1b9e77"),
        ("Ren Sub-ms RFI<=80% Kohorte\n(k=3, n_eff=452.4)", c_n48["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"], "#2b8cbe"),
    ]
    ya = np.arange(len(items_a))
    va = [v for _, v, _ in items_a]
    ca = [col for _, _, col in items_a]
    ax1.barh(ya, va, color=ca, height=0.58, edgecolor="black", lw=0.6)
    for i, val in enumerate(va):
        ax1.text(val + 0.05, i, f"{val:.3f}%", va="center", fontsize=9.0, fontweight="bold")
    ax1.axvline(0.40, color="#333333", ls="--", lw=1.1, label="Teoretisk k=0 mål (0,40%)")
    ax1.set_xlim(0, 2.75)
    ax1.set_yticks(ya)
    ax1.set_yticklabels([lbl for lbl, _, _ in items_a], fontsize=8.8)
    ax1.invert_yaxis()
    ax1.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax1.set_title("500-Stjerne Sub-ms Kohorter (k=4 ærligt bevaret)")
    ax1.legend(loc="lower right", frameon=True)
    ax1.grid(axis="x", linestyle=":", alpha=0.45)

    items_b = [
        ("N47 Fine-Channel Exoplaneter\n(208 værter, k=0)", c_n47["COMBINED_ALLSKY_EXO_FINE_EFF"]["jeffreys_f95_pct"], "#1b9e77"),
        ("N46 Sub-ms Exoplaneter\n(161 værter, k=0)", c_n46["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#6baed6"),
        ("N48 Sub-ms Exoplaneter\n(241 værter, k=3)", c_n48["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["jeffreys_f95_pct"], "#d95f02"),
        ("N37 Sub-ms GBT C/X\n(26 stjerner, k=0)", c_n37["N37_ALL_CX_26STAR_EFF"]["jeffreys_f95_pct"], "#9e9ac8"),
        ("N48 Sub-ms GBT C/X\n(89 stjerner, k=2)", c_n48["COMBINED_CXBAND_SUBMS_EFF"]["jeffreys_f95_pct"], "#1f78b4"),
    ]
    yb = np.arange(len(items_b))
    vb = [v for _, v, _ in items_b]
    cb = [col for _, _, col in items_b]
    ax2.barh(yb, vb, color=cb, height=0.58, edgecolor="black", lw=0.6)
    for i, val in enumerate(vb):
        ax2.text(val + 0.12, i, f"{val:.3f}%", va="center", fontsize=9.0, fontweight="bold")
    ax2.axvline(1.00, color="#1b9e77", ls="--", lw=1.1, label="Sub-1,0% Exo-tærskel")
    ax2.set_xlim(0, 8.6)
    ax2.set_yticks(yb)
    ax2.set_yticklabels([lbl for lbl, _, _ in items_b], fontsize=8.8)
    ax2.invert_yaxis()
    ax2.set_xlabel("Jeffreys 95% øvre grænse f_95 (%)")
    ax2.set_title("Exoplanet (208 Fine vs. 241 Sub-ms) & C/X-Bånd (26 -> 89)")
    ax2.legend(loc="lower right", frameon=True)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)

    fig.suptitle("Spor N48 Rategrænser: 104,69 Mia. Pixels med Zero-Forced-Negatives")
    fig.savefig(FIG / "fig_n48_06_500star_sub0p4pct_dual_exo_sub1pct.png", bbox_inches="tight")
    plt.close(fig)
    print("WROTE 6 FIGURES TO:", FIG)


if __name__ == "__main__":
    main()
