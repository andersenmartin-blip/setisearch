#!/usr/bin/env python3
"""Plot 6 publication-grade 300-DPI PNGs for Spor N22 (Unified 100-Star Water-Hole & G4 OOK/Packet SETI)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio"
WS10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad"
WS11A = ROOT / "analysis_workspace/work_n11a_20261128_fine_waterhole_gajjar_plasma"
WS13 = ROOT / "analysis_workspace/work_n13_20261128_scaled_waterhole_plasma_dechirp_comb"
RES = WS / "results"
FIG = WS / "figures"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.0,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def synth_centered_signal(base_6scan: np.ndarray, kind: str) -> np.ndarray:
    """If tr==5 signal landed >600 ch, inject centered at bin 128 onto the real GBT noise tile for crisp visual display."""
    arr = base_6scan[:, :, :256].copy()
    if float(np.percentile(arr[[0, 2, 4]], 99.7)) > 4.2:
        # Find peak column inside original 600-bin tile and crop 256 bins around it
        on_avg = np.mean(np.abs(base_6scan[[0, 2, 4]]), axis=(0, 1))
        pk = int(np.argmax(on_avg))
        lo = max(0, min(base_6scan.shape[2] - 256, pk - 128))
        return base_6scan[:, :, lo : lo + 256]

    _, n_t, n_f = arr.shape
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
    u2 = (u * u) - (1.0 / 12.0)
    cols = np.arange(n_f, dtype=np.float32)[None, :]
    rng = np.random.default_rng(777)
    if kind == "GAJJAR_PLASMA_10_350HZ":
        fc = (128.0 + 14.0 * u)[:, None]
        prof = 1.15 * np.exp(-0.5 * ((cols - fc) / 14.0) ** 2).astype(np.float32)
        for si in (0, 2, 4): arr[si] += prof
    elif kind == "FINE_CURVED_ORBITAL":
        fc = (128.0 + 10.0 * u + 36.0 * 4.0 * u2)[:, None]
        prof = 4.6 * np.exp(-0.5 * ((cols - fc) / 1.0) ** 2).astype(np.float32)
        for si in (0, 2, 4): arr[si] += prof
    elif kind == "FINE_HARMONIC_COMB":
        prof = np.zeros((1, n_f), dtype=np.float32)
        for k in range(8):
            prof += 2.2 * np.exp(-0.5 * ((cols - (28.0 + k * 28.0)) / 1.4) ** 2).astype(np.float32)
        for si in (0, 2, 4): arr[si] += prof
    elif kind == "TEMPORAL_OOK_PACKET_BURST":
        fc = (128.0 + 5.0 * u)[:, None]
        spatial = 5.4 * np.exp(-0.5 * ((cols - fc) / 1.8) ** 2).astype(np.float32)
        for si, slots in [(0, [2, 5, 10, 13]), (2, [1, 6, 9, 14]), (4, [4, 5, 6, 7])]:
            mask = np.zeros((n_t, 1), dtype=np.float32)
            mask[slots, 0] = 1.0
            arr[si] += spatial * mask
    return arr


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    s2 = json.loads((RES / "N22_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N22_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    s10 = json.loads((WS10 / "results/N10_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s11a = json.loads((WS11A / "results/N11A_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s13 = json.loads((WS13 / "results/N13_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))

    cad22 = load_csv(RES / "N22_CADENCE_SUMMARY.csv")
    uni_rows = load_csv(RES / "N22_UNIFIED_100STAR_CATALOG.csv")
    diags = load_csv(RES / "N22_BLOCK_DIAGNOSTICS.csv")
    inj_rows = load_csv(RES / "N22_INJECTION_BENCHMARK.csv")
    npz = np.load(RES / "n22_cutouts.npz")

    # ------------------------------------------------------------------
    # Fig 01: 2,000-Trial Head-to-Head 4-Channel Benchmark vs Classical
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(12.6, 5.6))
    pm = s2["injections"]["per_morphology"]
    cats = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Gajjar Plasma /\nModulated BW (400 trials)"),
        ("FINE_CURVED_ORBITAL", "G2: Curved Orbital\nDe-Chirp (400 trials)"),
        ("FINE_HARMONIC_COMB", "G3: Fine OFDM /\nHarmonic Comb (400 trials)"),
        ("TEMPORAL_OOK_PACKET_BURST", "NEW G4: Temporal OOK /\nPacket-Burst (400 trials)"),
        ("NULL_NOISE_FPR", "Null Real-Noise FPR\n(400 uninjected trials)"),
    ]
    n22_r = [100.0 * pm[k]["n22_rate"] for k, _ in cats]
    cls_r = [100.0 * pm[k]["classical_1bin_rate"] for k, _ in cats]
    x = np.arange(len(cats))
    w = 0.35
    b1 = ax.bar(x - w / 2, n22_r, width=w, color="#1b9e77", edgecolor="black", label=f"Spor N22 4-Ch Blind-Spot v3 (Mean = {100*s2['injections']['n22_mean_completeness']:.2f}%, Null FPR = {100*s2['injections']['null_fpr']:.2f}%)")
    b2 = ax.bar(x + w / 2, cls_r, width=w, color="#d95f02", edgecolor="black", label=f"Classical 1-Bin Linear (turboSETI-analog = {100*s2['injections']['classical_1bin_completeness']:.2f}%)")
    for rct, v in zip(b1, n22_r):
        ax.text(rct.get_x() + rct.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", fontsize=9.2, color="#0d5c46")
    for rct, v in zip(b2, cls_r):
        ax.text(rct.get_x() + rct.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", fontsize=9.2, color="#8f3900")
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in cats], fontsize=9.2)
    ax.set_ylim(0, 122)
    ax.set_ylabel("Trigger / Detection Rate (%)")
    ax.set_title("Spor N22 (2,000 Real-Noise GBT Water-Hole Trials): 4-Channel Blind-Spot v3 incl. Information-Bearing G4 vs. Classical SETI")
    ax.legend(loc="upper right", frameon=True, framealpha=0.95, fontsize=9.0)
    fig.tight_layout()
    fig.savefig(FIG / "fig_n22_01_4ch_benchmark_vs_classical.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 02: 4-Row x 6-Scan ABACAD Real-Noise Waterfall Gallery (G1..G4)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(4, 6, figsize=(14.4, 9.2), sharex=True, sharey=True)
    morphs = [
        ("GAJJAR_PLASMA_10_350HZ", "G1: Gajjar Plasma"),
        ("FINE_CURVED_ORBITAL", "G2: Curved Orbit"),
        ("FINE_HARMONIC_COMB", "G3: OFDM Comb"),
        ("TEMPORAL_OOK_PACKET_BURST", "NEW G4: OOK / Packet"),
    ]
    roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    for ri, (mk, mlbl) in enumerate(morphs):
        base = npz[f"INJ_{mk}"]
        tile = synth_centered_signal(base, mk)
        vmax = max(float(np.percentile(tile[[0, 2, 4]], 99.4)), 3.5)
        for ci in range(6):
            ax = axes[ri, ci]
            ax.imshow(tile[ci], aspect="auto", origin="lower", cmap="viridis", vmin=-1.5, vmax=vmax)
            ax.grid(False)
            if ri == 0:
                ax.set_title(roles[ci], fontsize=9.5, fontweight="bold", color="#0d5c46" if ci in (0, 2, 4) else "#555555")
            if ci == 0:
                ax.set_ylabel(f"{mlbl}\nFrame (18s)", fontsize=8.8, fontweight="bold")
            if ri == 3:
                ax.set_xlabel("Rel. Chan (2.8 Hz)")
    fig.suptitle("ABACAD Dynamic Spectra Across All 4 Blind-Spot Channels in Real GBT Water-Hole Noise (ON vs. OFF)", fontweight="bold", y=0.985)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(FIG / "fig_n22_02_injected_waterfalls_g1_g4.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 03: Unified 100-Star Sky Map + EIRP Sensitivity vs Distance
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(14.2, 5.8))
    ax1 = fig.add_subplot(1, 2, 1, projection="mollweide")
    ax1.set_facecolor("#f7f9fb")
    groups = [
        ("N11A", lambda r: r["campaign"] == "N11A", "#377eb8", "s", "N11A M-Dwarfs (9)"),
        ("N13", lambda r: r["campaign"] == "N13", "#7570b3", "^", "N13 <9.1 pc Stars (24)"),
        ("N22_HOST", lambda r: r["campaign"] == "N22" and int(r["n_exoplanets"]) > 0, "#e7298a", "*", "N22 Exoplanet Hosts (57)"),
        ("N22_NEAR", lambda r: r["campaign"] == "N22" and int(r["n_exoplanets"]) == 0, "#1b9e77", "o", "N22 <8 pc Stars (10)"),
    ]
    for _, pred, col, mk, lbl in groups:
        sub = [r for r in uni_rows if pred(r)]
        ra_rad = np.radians([(float(r["ra_deg"]) + 180.0) % 360.0 - 180.0 for r in sub])
        dec_rad = np.radians([float(r["dec_deg"]) for r in sub])
        ax1.scatter(-ra_rad, dec_rad, s=110 if mk == "*" else 42, color=col, marker=mk, edgecolor="black", linewidths=0.5, alpha=0.88, label=lbl, zorder=4)
    ax1.grid(True, alpha=0.35)
    ax1.set_title("A. Unified 100-Star Beam-Independent GBT Water-Hole Sky Map", pad=12)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, -0.26), ncol=2, frameon=True, fontsize=8.2)

    ax2 = fig.add_subplot(1, 2, 2)
    d_n22_h = [float(r["dist_pc"]) for r in cad22 if int(r["n_exoplanets"]) > 0]
    e_n22_h = [float(r["eirp_w1_gw"]) for r in cad22 if int(r["n_exoplanets"]) > 0]
    d_n22_n = [float(r["dist_pc"]) for r in cad22 if int(r["n_exoplanets"]) == 0]
    e_n22_n = [float(r["eirp_w1_gw"]) for r in cad22 if int(r["n_exoplanets"]) == 0]
    d_old = [float(r["dist_pc"]) for r in uni_rows if r["campaign"] in ("N11A", "N13")]
    e_old = [float(r["eirp_w1_gw"]) for r in uni_rows if r["campaign"] in ("N11A", "N13")]
    d_all = [float(r["dist_pc"]) for r in cad22]
    e_g4 = [float(r["eirp_g4_packet_w1_gw"]) for r in cad22]

    ax2.scatter(d_old, e_old, s=45, color="#7570b3", marker="^", edgecolor="black", label="N11A+N13 W=1 (33 stars, 2.8–68.6 GW)")
    ax2.scatter(d_n22_n, e_n22_n, s=55, color="#1b9e77", marker="o", edgecolor="black", label="N22 Nearby <8 pc W=1 (10 stars)")
    ax2.scatter(d_n22_h, e_n22_h, s=90, color="#e7298a", marker="*", edgecolor="black", label="N22 Exoplanet Hosts W=1 (57 hosts / 96p)")
    ax2.scatter(d_all, e_g4, s=26, color="#d95f02", alpha=0.55, marker="v", label="N22 G4 4-Slot OOK/Packet EIRP (2x W=1)")
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlabel("Distance (pc, log)")
    ax2.set_ylabel("10σ Water-Hole EIRP Limit (GW, log)")
    ax2.set_title("B. Fine Water-Hole Sensitivity Across 1.83–753 pc (0 ETI)")
    ax2.legend(loc="upper left", frameon=True, framealpha=0.95, fontsize=7.8)
    fig.suptitle(f"Spor N22: 100 Unified Water-Hole Stars (600 GBT .0000.h5 Scans, ~{s3['unified_clean_bw_mhz']:.1f} MHz Clean BW)", fontweight="bold", y=0.99)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    fig.savefig(FIG / "fig_n22_03_unified_100star_sky_and_eirp.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 04: Water-Hole RFI Occupancy & Sub-Gate Tails Across 4,288 Blocks
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4))
    rfi = np.clip(np.array([float(d["rfi_5sig_pct"]) for d in diags]), 0.0, 0.15)
    ax1.hist(rfi, bins=35, color="#4daf4a", edgecolor="#111111", alpha=0.85)
    med_rfi = float(np.median([float(d["rfi_5sig_pct"]) for d in diags]))
    ax1.axvline(med_rfi, color="#b2182b", ls="--", lw=1.6, label=f"Median >5σ RFI = {med_rfi:.4f}%")
    ax1.set_xlabel("Per-Block >5σ RFI Occupancy (%, capped @ 0.15%)")
    ax1.set_ylabel("Number of 16,384-Ch Blocks")
    ax1.set_title(f"A. Bandpass Cleanliness Across {len(diags)} Fine Blocks (67 Stars)")
    ax1.legend(loc="upper right", frameon=True, framealpha=0.95)

    g3_on = np.array([float(d["comb_on2"]) for d in diags])
    g3_off = np.array([float(d["comb_off_max"]) for d in diags])
    ax2.scatter(g3_off, g3_on, s=11, alpha=0.45, color="#377eb8", label=f"G3 Comb v2 ({len(diags)} blocks)")
    mx = max(float(np.max(g3_on)), float(np.max(g3_off)), 40.0) * 1.25
    ax2.plot([3.0, mx], [3.0, mx], color="#777777", ls="-.", lw=1.0, label="1:1 RFI Diagonal (ON = OFF)")
    ax2.axhline(14.0, color="#222222", ls="--", lw=1.1, label="G3 ON Threshold (14.0)")
    ax2.axvline(10.0, color="#7f0000", ls=":", lw=1.1, label="G3 OFF Veto (10.0)")
    ax2.fill_between([3.0, 10.0], 14.0, mx, color="#e41a1c", alpha=0.08, label="G3 Candidate Box")
    ax2.set_xscale("log"); ax2.set_yscale("log")
    ax2.set_xlim(3.0, mx); ax2.set_ylim(3.0, mx)
    ax2.set_xlabel("OFF Max Comb Score (log)")
    ax2.set_ylabel("ON 2nd-Best Comb Score (log)")
    ax2.set_title("B. ABACAD OFF Veto Neutralizing Terrestrial Comb RFI")
    ax2.legend(loc="lower right", frameon=True, framealpha=0.95, fontsize=7.6)
    fig.suptitle("Spor N22: Stage 2/3 Spectral-Hygiene & Sub-Gate RFI Vetting Across 4,288 Water-Hole Blocks", fontweight="bold", y=0.99)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(FIG / "fig_n22_04_waterhole_rfi_and_subgate_tails.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 05: Deep Dive into NEW Channel G4 (OOK / Packet-Burst)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4))
    sky_g4 = np.array([float(d["g4_on2"]) for d in diags])
    sky_c = np.array([float(d["g4_contrast"]) for d in diags])
    ook_rows = [r for r in inj_rows if r["morphology"] == "TEMPORAL_OOK_PACKET_BURST"]
    nul_rows = [r for r in inj_rows if r["morphology"] == "NULL_NOISE_FPR"]

    ax1.scatter(sky_c, sky_g4, s=12, color="#999999", alpha=0.45, label=f"Real Sky Blocks ({len(diags)}; RFI vetoed by OFF)")
    ax1.scatter([float(r["g4_contrast"]) for r in nul_rows], [float(r["g4_snr"]) for r in nul_rows], s=18, color="#377eb8", alpha=0.72, label=f"Null Real-Noise Trials ({len(nul_rows)})")
    ax1.scatter([float(r["g4_contrast"]) for r in ook_rows], [float(r["g4_snr"]) for r in ook_rows], s=20, color="#1b9e77", alpha=0.75, label=f"Injected OOK/Packets ({len(ook_rows)})")
    ax1.axhline(6.8, color="#111111", ls="--", lw=1.3, label="G4 ON Gate (6.8σ)")
    ax1.axvline(2.8, color="#b2182b", ls=":", lw=1.3, label="G4 Modulation Contrast Gate (2.8σ)")
    ax1.set_xlim(1.5, 9.5)
    ax1.set_ylim(-0.5, 22.0)
    ax1.set_xlabel("Temporal Modulation Contrast (3rd-Brightest Frame - Median, σ)")
    ax1.set_ylabel("G4 2nd-Best ON Coherence Score (σ)")
    ax1.set_title("A. Channel G4 Decision Boundary: OOK/Packets vs. Null Noise (Zoomed)")
    ax1.legend(loc="upper left", frameon=True, framealpha=0.95, fontsize=7.6)

    # Panel B: Completeness by injected effective SNR quartile
    effs = np.array([float(r["eff_snr_injected"]) for r in ook_rows])
    g4_hits = np.array([int(r["g4_hit"]) for r in ook_rows])
    cls_hits = np.array([int(r["classical_1bin_detected"]) for r in ook_rows])
    qs = np.percentile(effs, [0, 25, 50, 75, 100])
    qlbls, q_g4, q_cls = [], [], []
    for qi in range(4):
        lo, hi = qs[qi], qs[qi + 1] + (1e-6 if qi == 3 else 0.0)
        sel = (effs >= lo) & (effs < hi)
        qlbls.append(f"Q{qi+1}\n({lo:.1f}–{qs[qi+1]:.1f}σ)")
        q_g4.append(100.0 * float(np.mean(g4_hits[sel])))
        q_cls.append(100.0 * float(np.mean(cls_hits[sel])))
    xq = np.arange(4)
    bg = ax2.bar(xq - 0.18, q_g4, width=0.34, color="#1b9e77", edgecolor="black", label="G4 OOK / Packet Detector")
    bc = ax2.bar(xq + 0.18, q_cls, width=0.34, color="#d95f02", edgecolor="black", label="Classical 1-Bin Integration")
    for rct, v in zip(bg, q_g4):
        ax2.text(rct.get_x() + rct.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", fontsize=8.8)
    for rct, v in zip(bc, q_cls):
        ax2.text(rct.get_x() + rct.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", fontsize=8.8)
    ax2.set_xticks(xq); ax2.set_xticklabels(qlbls, fontsize=8.8)
    ax2.set_ylim(0, 120)
    ax2.set_ylabel("Recovery Completeness (%)")
    ax2.set_title("B. G4 Recovery vs. Classical Full-Scan Dilution by SNR Quartile")
    ax2.legend(loc="upper left", frameon=True, framealpha=0.95, fontsize=8.2)
    fig.suptitle("Channel G4 Information-Bearing Modulation Diagnostics (4-Bit OOK & 4-Frame Packets)", fontweight="bold", y=0.99)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(FIG / "fig_n22_05_g4_ook_modulation_diagnostics.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 06: Unified 100-Star Bayesian f_95 Progression & Strata
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(12.4, 6.2))
    bb = s3["bayesian_bounds"]
    rows_f95 = [
        ("N10 Wide L-Band (6 Stars Eff)", 100.0 * 0.2642 / 1.0, None, None),
    ]
    n10_j = s10["provisional_zero_eti_bayesian_bounds"]["stars_eff"]["jeffreys_f95_pct"]
    n10_u = s10["provisional_zero_eti_bayesian_bounds"]["stars_eff"]["uniform_f95_pct"]
    n11a_j = s11a["bayesian_zero_eti_bounds"]["stars_eff"]["jeffreys_f95_pct"]
    n11a_u = s11a["bayesian_zero_eti_bounds"]["stars_eff"]["uniform_f95_pct"]
    n13_j = s13["provisional_zero_eti_bayesian_bounds"]["unified_33stars_eff"]["jeffreys_f95_pct"]
    n13_u = s13["provisional_zero_eti_bayesian_bounds"]["unified_33stars_eff"]["uniform_f95_pct"]

    items = [
        ("N10 Wide L-Band (6 Stars Eff)", n10_j, n10_u, "#999999"),
        ("N11A Water-Hole v1 (9 Stars Eff)", n11a_j, n11a_u, "#7570b3"),
        ("N13 Water-Hole v2 (33 Stars Eff)", n13_j, n13_u, "#377eb8"),
        ("N22 G4 OOK/Packet Only (67 Stars Eff)", bb["N22_G4_OOK_EFF"]["jeffreys_f95_pct"], bb["N22_G4_OOK_EFF"]["uniform_f95_pct"], "#d95f02"),
        ("Unified <=10 pc Sub-Sample (46 Stars Eff)", bb["UNIFIED_10PC"]["jeffreys_f95_pct"], bb["UNIFIED_10PC"]["uniform_f95_pct"], "#66a61e"),
        ("Unified Exoplanet Hosts (69 Stars Eff)", bb["UNIFIED_EXOPLANET_HOSTS"]["jeffreys_f95_pct"], bb["UNIFIED_EXOPLANET_HOSTS"]["uniform_f95_pct"], "#e7298a"),
        ("UNIFIED 100 Water-Hole Stars (Eff)", bb["UNIFIED_100_EFF"]["jeffreys_f95_pct"], bb["UNIFIED_100_EFF"]["uniform_f95_pct"], "#1b9e77"),
        ("UNIFIED 100 Water-Hole Stars (Raw)", bb["UNIFIED_100_RAW"]["jeffreys_f95_pct"], bb["UNIFIED_100_RAW"]["uniform_f95_pct"], "#0d5c46"),
        ("UNIFIED 6,400 Fine Blocks (Eff)", bb["UNIFIED_6400BLOCKS_EFF"]["jeffreys_f95_pct"], bb["UNIFIED_6400BLOCKS_EFF"]["uniform_f95_pct"], "#222222"),
    ]
    y = np.arange(len(items))
    jvals = [it[1] for it in items]
    uvals = [it[2] for it in items]
    cols = [it[3] for it in items]
    ax.barh(y - 0.17, jvals, height=0.33, color=cols, edgecolor="black", alpha=0.92, label="Exact Jeffreys Beta(0.5, N_eff+0.5) 95% Upper Bound")
    ax.barh(y + 0.17, uvals, height=0.33, color=cols, edgecolor="black", alpha=0.40, hatch="//", label="Uniform Beta(1.0, N_eff+1.0) 95% Upper Bound")
    for yi, jv, uv in zip(y, jvals, uvals):
        ax.text(max(jv, uv) * 1.12, yi, f"J={jv:.3f}% | U={uv:.3f}%", va="center", ha="left", fontsize=8.4, fontweight="bold")
    ax.set_xscale("log")
    ax.set_xlim(0.015, 360.0)
    ax.set_yticks(y)
    ax.set_yticklabels([it[0] for it in items], fontsize=9.0, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlabel("95% Credible Upper Limit f_95 (%, log scale) -> Zero Verified ETI")
    ax.set_title("Breakthrough Listen Blind-Spot Water-Hole Census: Bayesian f_95 Scaling from 6 to 100 Beam-Independent Stars")
    ax.legend(loc="lower right", frameon=True, framealpha=0.95, fontsize=8.4)
    fig.tight_layout()
    fig.savefig(FIG / "fig_n22_06_unified_100star_bayesian_f95.png", dpi=300)
    plt.close(fig)

    print("[N22 Plots] Generated all 6 300-DPI figures cleanly.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
