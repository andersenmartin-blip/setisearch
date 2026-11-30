#!/usr/bin/env python3
"""Render 6 publication-quality 300-DPI PNG figures for Spor N23."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti"
RES = WS / "results"
FIG = WS / "figures"

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "legend.fontsize": 9,
    "figure.facecolor": "white",
    "axes.facecolor": "#fcfcfd",
    "axes.grid": True,
    "grid.alpha": 0.25,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def fig01_benchmark(s2: dict) -> Path:
    b = s2["benchmark"]
    suites = [
        ("P1_PERIODIC_BEACON_FFT", "P1: Periodic\nFFT Beacon"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2: Dispersed /\nAnti-Dispersed"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3: Sub-Band\nDigital Packet"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4: Aperiodic\nCoded PPM"),
    ]
    labels = [s[1] for s in suites] + ["Mean Signal\nRecall (4 Ch)"]
    n23_vals = [b[s[0]]["recall_own_pct"] for s in suites] + [b["mean_signal_recall_pct"]]
    cl_vals = [b[s[0]]["classical_18s_recall_pct"] for s in suites] + [
        float(np.mean([b[s[0]]["classical_18s_recall_pct"] for s in suites]))
    ]

    fig, ax = plt.subplots(figsize=(10.5, 5.6), constrained_layout=True)
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax.bar(x - w / 2, n23_vals, width=w, color="#0d6efd", edgecolor="#083d8c", label="Spor N23 Sub-ms Detector (349.5 µs)")
    b2 = ax.bar(x + w / 2, cl_vals, width=w, color="#dc3545", edgecolor="#8b1d28", alpha=0.85, label="Classical Integrated 18.25 s Search")

    for rect, v in zip(b1, n23_vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", color="#083d8c", fontsize=9.5)
    for rect, v in zip(b2, cl_vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", color="#8b1d28", fontsize=9.5)

    ax.axhline(88.0, color="#198754", linestyle="--", linewidth=1.3, label="N23 Pre-Sealed Completeness Target (>=88%)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 132)
    ax.set_ylabel("Detection Completeness (% over 400 trials/class)")
    ax.set_title("Spor N23 Sub-Millisecond Information-Bearing Benchmark (2,000 Authentic-Noise Trials)\nN23 Sub-ms (349.5 µs) vs. Classical Integrated (~18.25 s) SETI", pad=10)
    ax.legend(loc="upper right", fontsize=8.8, frameon=True)

    null_b = b["NULL_NOISE_FPR"]
    ax.text(
        0.015, 0.97,
        f"NULL_NOISE_FPR (n={null_b['n']}):\nN23 = {null_b['fpr_pct']:.2f}%  |  Classical = {null_b['classical_fpr_pct']:.2f}%",
        transform=ax.transAxes, va="top", ha="left",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#eef6ff", edgecolor="#0d6efd", alpha=0.95),
        fontsize=9.3, fontweight="bold",
    )
    out = FIG / "fig_n23_01_benchmark_subms_vs_classical.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig02_sky_and_sensitivity(cad_rows: list[dict[str, str]]) -> Path:
    fig = plt.figure(figsize=(13.2, 5.4), constrained_layout=True)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.15, 1.0])

    ax1 = fig.add_subplot(gs[0, 0], projection="aitoff")
    ax1.grid(True, alpha=0.3)
    parkes = [r for r in cad_rows if r["telescope"] == "Parkes"]
    gbt = [r for r in cad_rows if r["telescope"] == "GBT"]

    def to_aitoff(rows):
        ras = np.array([float(r["ra_deg"]) for r in rows])
        ras = np.where(ras > 180.0, ras - 360.0, ras)
        decs = np.array([float(r["dec_deg"]) for r in rows])
        return np.radians(ras), np.radians(decs)

    ra_g, dec_g = to_aitoff(gbt)
    ra_p, dec_p = to_aitoff(parkes)
    ax1.scatter(ra_g, dec_g, s=48, c="#0d6efd", alpha=0.85, edgecolors="#062c65", linewidth=0.6, label=f"GBT L-Band North/Eq ({len(gbt)} Exoplanet Hosts)")
    ax1.scatter(ra_p, dec_p, s=160, marker="*", c="#ff5722", edgecolors="#7c1d00", linewidth=0.8, zorder=5, label=f"Parkes S-Band South ({len(parkes)} Flagships)")

    for r, xp, yp in zip(parkes, ra_p, dec_p):
        if r["star"] == "PROXCEN":
            dx, dy = -0.32, -0.18
        elif r["star"] == "ALPHACEN":
            dx, dy = 0.14, 0.14
        else:
            dx, dy = 0.10, 0.10
        ax1.annotate(r["common_name"], (xp, yp), xytext=(xp + dx, yp + dy), fontsize=8.5, fontweight="bold", color="#7c1d00",
                     arrowprops=dict(arrowstyle="-", color="#7c1d00", lw=0.7))
    gj699 = next(r for r in gbt if r["star"] == "GJ699")
    rg6, dg6 = to_aitoff([gj699])
    ax1.annotate("Barnard's Star\n(1.83 pc, 4 pl)", (rg6[0], dg6[0]), xytext=(rg6[0] - 0.55, dg6[0] + 0.25), fontsize=8.3, color="#062c65",
                 arrowprops=dict(arrowstyle="-", color="#062c65", lw=0.7))
    ax1.set_title("Dual-Hemisphere 50-Star Sub-ms Sky Coverage (300 Scans, min sep >= 2.48 deg)", pad=12)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=1, fontsize=8.5, frameon=True)

    ax2 = fig.add_subplot(gs[0, 1])
    dist_g = [float(r["dist_pc"]) for r in gbt]
    eiso_g = [float(r["e_iso_pulse_j"]) / 1e9 for r in gbt]  # GJ
    dist_p = [float(r["dist_pc"]) for r in parkes]
    eiso_p = [float(r["e_iso_pulse_j"]) / 1e9 for r in parkes]

    ax2.scatter(dist_g, eiso_g, s=46, c="#0d6efd", alpha=0.85, edgecolors="#062c65", label="GBT L-Band (SEFD=10 Jy, F_8.5sig=0.058 Jy·ms)")
    ax2.scatter(dist_p, eiso_p, s=150, marker="*", c="#ff5722", edgecolors="#7c1d00", zorder=5, label="Parkes S-Band (SEFD=40 Jy, F_8.5sig=0.232 Jy·ms)")
    offsets = {
        "PROXCEN": (10, -11),
        "ALPHACEN": (10, 7),
        "HIP8102": (8, 5),
        "GJ699": (9, -4),
    }
    for r in parkes + [gj699]:
        ox, oy = offsets.get(r["star"], (6, 4))
        ax2.annotate(r["star"], (float(r["dist_pc"]), float(r["e_iso_pulse_j"]) / 1e9),
                     xytext=(ox, oy), textcoords="offset points", fontsize=8.3, fontweight="bold",
                     arrowprops=dict(arrowstyle="-", color="#444444", lw=0.6))
    ax2.set_yscale("log")
    ax2.set_xlabel("Distance from Earth (pc)")
    ax2.set_ylabel("8.5σ Single-Pulse Isotropic Energy Limit E_iso (GJ)")
    ax2.set_title("Sub-ms (349.5 µs) Pulse Energy Sensitivity vs. Distance", pad=10)
    ax2.legend(loc="lower right", fontsize=8.5, frameon=True)

    out = FIG / "fig_n23_02_dual_hemisphere_sky_and_sensitivity.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig03_on_off_distributions(cad_rows: list[dict[str, str]]) -> Path:
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 9.2), constrained_layout=True)
    panels = [
        ("P1: Periodic Beacon FFT", "p1_on_2nd", "p1_off_max", 7.0, 6.2),
        ("P2: Dispersed / Anti-Dispersed Pulse", "p2_on_max", "p2_off_max", 8.4, 6.5),
        ("P3: Localized Sub-Band Digital Packet", "p3_on_max", "p3_off_max", 8.8, 6.6),
        ("P4: Aperiodic Coded PPM Train", "p4_on_2nd", "p4_off_max", 6.5, 5.2),
    ]
    gbt = [r for r in cad_rows if r["telescope"] == "GBT"]
    parkes = [r for r in cad_rows if r["telescope"] == "Parkes"]

    for ax, (title, on_col, off_col, on_th, off_th) in zip(axes.flat, panels):
        xg = [float(r[off_col]) for r in gbt]
        yg = [float(r[on_col]) for r in gbt]
        xp = [float(r[off_col]) for r in parkes]
        yp = [float(r[on_col]) for r in parkes]
        all_xy = xg + yg + xp + yp
        hi = max(max(all_xy) * 1.15, on_th * 1.35)
        lo = min(min(all_xy) * 0.85, 1.0)
        if title.startswith("P3") and hi > 40:
            ax.set_xscale("log")
            ax.set_yscale("log")
            lo = max(lo, 2.5)
        ax.scatter(xg, yg, s=42, alpha=0.82, c="#0d6efd", edgecolors="#062c65", label="GBT L-band (47)")
        ax.scatter(xp, yp, s=130, marker="*", c="#ff5722", edgecolors="#7c1d00", zorder=5, label="Parkes S-band (3)")
        ax.plot([lo, hi], [lo, hi], "k--", alpha=0.45, linewidth=1.0, label="ON = OFF (1:1)")
        ax.axhline(on_th, color="#198754", linestyle=":", linewidth=1.3, label=f"ON Gate = {on_th:.1f}")
        ax.axvline(off_th, color="#dc3545", linestyle="-.", linewidth=1.2, label=f"OFF Veto = {off_th:.1f}")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel("OFF Scan Peak Score (B1/C1/D1 max)")
        ax.set_ylabel("ON Scan Score (A1/A2/A3)")
        ax.set_title(title)
        ax.legend(loc="lower right", fontsize=8, frameon=True)

    fig.suptitle("Spor N23 Four-Channel ON vs. OFF Vetting Across All 50 Targets (300 Sub-ms Scans)", fontsize=13, fontweight="bold")
    out = FIG / "fig_n23_03_4channel_on_off_distributions.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig04_flagship_cutouts(cad_rows: list[dict[str, str]], cutouts: np.lib.npyio.NpzFile) -> Path:
    flag_order = ["PROXCEN", "ALPHACEN", "HIP8102", "GJ699"]
    cad_map = {r["star"]: r for r in cad_rows}
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.6), constrained_layout=True)

    for ax, st in zip(axes.flat, flag_order):
        r = cad_map[st]
        arr = cutouts[f"{st}_a1_256x64"].astype(np.float32).T  # shape (64 freq, 256 time)
        im = ax.imshow(arr, aspect="auto", origin="lower", cmap="viridis", extent=[0.0, 11.453, 0, 375.0], vmin=-0.5, vmax=0.8)
        cb = fig.colorbar(im, ax=ax, pad=0.02)
        cb.set_label("Norm. Z", fontsize=8.5)
        ax.set_xlabel("Elapsed Scan Time (s)")
        ax.set_ylabel("Relative Sub-Band Offset (MHz)")
        ax.set_title(
            f"{st} ({r['common_name']}) | {r['telescope']} {r['band']} | d={r['dist_pc']} pc\n"
            f"RFI={r['mean_rfi_pct']}% | P2={r['p2_on_max']}/{r['p2_off_max']} | E_iso={float(r['e_iso_pulse_j'])/1e9:.1f} GJ | Trig=0",
            fontsize=10,
        )

    fig.suptitle("Flagship Dynamic Spectra (A1 Scans, 349.5 µs Native Resolution, 375.0 MHz Wideband)", fontsize=12.5, fontweight="bold")
    out = FIG / "fig_n23_04_flagship_dynamic_spectra_and_dm.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig05_bayesian_and_frontier(s3: dict) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.8), constrained_layout=True)

    cohort_keys = [
        ("N23_ALL_50", "All 50 Stars (N23)"),
        ("EXOPLANET_HOSTS", "Exoplanet Hosts (49)"),
        ("DIST_LE_25PC", "d <= 25 pc (50)"),
        ("NORTHERN_GBT", "GBT L-Band (47)"),
        ("P3_SUBBAND_DIGITAL_PACKET", "P3 Packet Channel"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P2 Dispersed Pulse"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "P4 Coded PPM Train"),
        ("P1_PERIODIC_BEACON_FFT", "P1 Periodic FFT"),
        ("SPECTRAL_M", "M-Dwarfs"),
        ("SPECTRAL_GK", "G/K-Dwarfs"),
        ("DIST_LE_10PC", "d <= 10 pc"),
        ("SOUTHERN_PARKES", "Parkes S-Band (3)"),
    ]
    cohorts = s3["cohorts"]
    labels = [c[1] for c in cohort_keys][::-1]
    jf = [cohorts[c[0]]["jeffreys_f95_pct"] for c in cohort_keys][::-1]
    uf = [cohorts[c[0]]["uniform_f95_pct"] for c in cohort_keys][::-1]

    y = np.arange(len(labels))
    h = 0.36
    ax1.barh(y - h / 2, jf, height=h, color="#0d6efd", label="Jeffreys Beta(0.5, N_eff+0.5) 95% UL")
    ax1.barh(y + h / 2, uf, height=h, color="#6f42c1", alpha=0.82, label="Uniform Beta(1, N_eff+1) 95% UL")
    for yi, jv, uv in zip(y, jf, uf):
        ax1.text(uv + 0.6, yi, f"J={jv:.2f}% / U={uv:.2f}%", va="center", fontsize=8.3)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels)
    ax1.set_xlim(0, max(uf) * 1.32)
    ax1.set_xlabel("95% Credible Upper Limit f95 (%)")
    ax1.set_title("Sub-ms Bayesian Prevalence Upper Limits (Zero Unresolved ETI)")
    ax1.legend(loc="upper right", fontsize=8.3, frameon=True)

    # Time-resolution vs Bandwidth Discovery Frontier
    n22_dt = 18.2536
    n22_bw = 2.97
    n23_dt = 0.0003495253
    n23_bw = 375.0
    ax2.scatter([n22_dt], [n22_bw], s=180, c="#6c757d", marker="s", edgecolors="black", zorder=5,
                label="N22 / Classical Integrated Radio-SETI\n(dt = 18.25 s, BW = 2.97 MHz Water-Hole)")
    ax2.scatter([n23_dt], [n23_bw], s=260, c="#0d6efd", marker="*", edgecolors="#062c65", zorder=6,
                label="Spor N23 Sub-ms Information Frontier\n(dt = 349.5 µs, BW = 375.0 MHz)")
    ax2.annotate("", xy=(n23_dt, n23_bw), xytext=(n22_dt, n22_bw),
                 arrowprops=dict(arrowstyle="->", lw=2.0, color="#198754", ls="--"))
    ax2.text(0.08, 45.0, "52,224x Finer Time Resolution\n& 126x Wider Instantaneous Band\n(>10.07 Billion Sub-ms Pixels)",
             fontsize=9.5, fontweight="bold", color="#145a32",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="#eafaf1", edgecolor="#198754"))
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlim(1e-4, 100.0)
    ax2.set_ylim(1.0, 1000.0)
    ax2.invert_xaxis()
    ax2.set_xlabel("Time Resolution Δt (s)  [Finer Sub-ms Rightward ->]")
    ax2.set_ylabel("Simultaneous Analyzed Bandwidth (MHz)")
    ax2.set_title("52,000x Time-Resolution Technosignature Frontier")
    ax2.legend(loc="lower left", fontsize=8.5, frameon=True)

    out = FIG / "fig_n23_05_bayesian_f95_and_sensitivity_frontier.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def fig06_planted_and_vetting(vet_rows: list[dict[str, str]], cutouts: np.lib.npyio.NpzFile) -> Path:
    bt = json.loads((RES / "N23_HIP109388_FORENSIC_DM_BOWTIE.json").read_text(encoding="utf-8"))
    fig = plt.figure(figsize=(14.2, 5.8), constrained_layout=True)
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.0, 1.35])

    ax1 = fig.add_subplot(gs[0, 0])
    syn_p2 = cutouts["SYN_P2_DISP"].astype(np.float32).T
    ax1.imshow(syn_p2, aspect="auto", origin="lower", cmap="magma", extent=[0.0, 11.453, 0, 375.0], vmin=-0.4, vmax=1.0)
    ax1.set_xlabel("Time (s)")
    ax1.set_ylabel("Sub-Band Offset (MHz)")
    ax1.set_title("Planted P2 Dispersed Sweep\n(Invisible to 18.25 s Search: 0%)")

    ax2 = fig.add_subplot(gs[0, 1])
    syn_p4 = cutouts["SYN_P4_PPM"].astype(np.float32).T
    ax2.imshow(syn_p4, aspect="auto", origin="lower", cmap="magma", extent=[0.0, 11.453, 0, 375.0], vmin=-0.4, vmax=1.0)
    ax2.set_xlabel("Time (s)")
    ax2.set_ylabel("Sub-Band Offset (MHz)")
    ax2.set_title("Planted P4 Aperiodic PPM Bit-Train\n(16-24 Coded Sub-ms Pulses)")

    ax3 = fig.add_subplot(gs[0, 2])
    dms = bt["dms"]
    styles = [
        ("A3", "#dc3545", "-o", 2.2, "A3 (ON)  sym=0.943"),
        ("A1", "#fd7e14", "-s", 1.8, "A1 (ON)  sym=0.950"),
        ("C1", "#0d6efd", "--^", 1.6, "C1 (OFF) max=33.3"),
        ("B1", "#6c757d", ":v", 1.6, "B1 (OFF) max=13.6"),
    ]
    for role, col, mk, lw, lbl in styles:
        vals = [bt["scans"][role]["curve"][str(d)]["z_p4"] for d in dms]
        ax3.plot(dms, vals, mk, color=col, lw=lw, ms=5, label=lbl)
    ax3.axvline(-6.63, color="#7c1d00", ls=":", lw=1.2, alpha=0.7)
    ax3.axvline(6.63, color="#7c1d00", ls=":", lw=1.2, alpha=0.7)
    ax3.axhline(6.5, color="#198754", ls="--", lw=1.1, label="P4 2-of-3 Gate (6.5)")
    ax3.text(0.0, 74.0, "Zero-DM\nNotch", ha="center", va="bottom", fontsize=8.5, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.2", facecolor="#fff3cd", edgecolor="#fd7e14"))
    ax3.set_xlabel("Trial Dispersion Measure DM (pc cm⁻³)")
    ax3.set_ylabel("P4 Coded-PPM Z-Score (σ)")
    ax3.set_title("HIP109388 Forensic DM-Bowtie Proof\n(Symmetric ±1 Rings -> 0 Unresolved ETI)")
    ax3.legend(loc="upper right", fontsize=8.0, frameon=True)

    out = FIG / "fig_n23_06_planted_subms_vs_stage3_vetting.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    cad_rows = load_csv(RES / "N23_CADENCE_SUMMARY.csv")
    vet_rows = load_csv(RES / "N23_STAGE3_FORENSIC_VETTING.csv")
    s2 = json.loads((RES / "N23_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N23_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cutouts = np.load(RES / "n23_cutouts.npz")

    outs = [
        fig01_benchmark(s2),
        fig02_sky_and_sensitivity(cad_rows),
        fig03_on_off_distributions(cad_rows),
        fig04_flagship_cutouts(cad_rows, cutouts),
        fig05_bayesian_and_frontier(s3),
        fig06_planted_and_vetting(vet_rows, cutouts),
    ]
    for p in outs:
        print(f"Rendered {p.name} ({p.stat().st_size // 1024} KB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
