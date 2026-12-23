#!/usr/bin/env python3
"""Generate 6 publication-grade 300-DPI figures for Spor N61 (HIP117542 Deep Forensics)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS61 = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics"
RES = WS61 / "results"
FIG = WS61 / "figures"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.0,
    "figure.facecolor": "white",
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(p: Path) -> list[dict]:
    with p.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    fsum = json.loads((RES / "N61_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N61_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    peers = load_csv(RES / "N61_PEER_CENSUS_93.csv")
    ladder = load_csv(RES / "N61_HARMONIC_LADDER.csv")
    npz = np.load(RES / "N61_FORENSIC_SPECTRA.npz")

    # ------------------------------------------------------------------
    # Fig 01: Six-Pillar Verdict Dashboard
    # ------------------------------------------------------------------
    f1, f2, f3, f4, f5, f6 = (
        fsum["f1_full_cadence"], fsum["f2_harmonic_ladder"],
        fsum["f3_cross_sky_peers"], fsum["f4_same_session_peers"],
        fsum["f5_zero_doppler_diag"], fsum["f6_calibration"],
    )
    items = [
        ("F1: Full 6-Scan ON/OFF", f"OFF max = {f1['off_max_full_z']:.1f}σ | df/dt = {f1['df_dt_hz_s']:+.5f} Hz/s", "PROVEN RFI" if f1["pass_rfi"] else "NOT TRIGGERED", f1["pass_rfi"]),
        ("F2: 1 MHz Harmonic Ladder", f"Other ≥7σ: {f2['other_harmonics_ge7']}/5 | Ctrl: {f2['controls_ge7']}/6", "PROVEN RFI" if f2["pass_rfi"] else "SINGLE CARRIER", f2["pass_rfi"]),
        ("F3: 93-Peer All-Sky (≥10°)", f"1420 ≥7σ: {f3['peers_1420_ge7']}/{f3['peers_ok']} (≥10σ: {f3['peers_1420_ge10']}) | Ctrl ≥7σ: {f3['ctrl_peers_ge7']}", "PROVEN RFI" if f3["pass_rfi"] else "NOT TRIGGERED", f3["pass_rfi"]),
        ("F4: Same-Session Peers (≤2 d)", f"1420 ≥7σ: {f4['same_session_ge7']}/{f4['same_session_total']} | Ctrl ≥7σ: {f4['same_session_ctrl_ge7']}", "PROVEN RFI" if f4["pass_rfi"] else "NOT TRIGGERED", f4["pass_rfi"]),
        ("F5: Zero-Doppler Diagnostic", f"Δf = {f5['offset_hz_from_1420mhz']:+.2f} Hz | Rot = {f5['expected_earth_rot_drift_hz_s']:+.4f} Hz/s", "STATIONARY" if f5["stationary_consistent"] else "DRIFTING", f5["stationary_consistent"]),
        ("F6: 1,000-Trial Calibration", f"ETI={f6['eti_recovery_pct']:.1f}% | FalseExcl={f6['false_exclusion_pct']:.2f}% | RFI={f6['rfi_rejection_pct']:.1f}%", "VERIFIED", f6["false_exclusion_pct"] == 0.0),
    ]
    fig, ax = plt.subplots(figsize=(10.2, 4.6), dpi=300)
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(items) + 1.1)
    ax.text(5.0, len(items) + 0.6, f"Spor N61: Six-Pillar Verdict — HIP117542 @ 1420.00001144 MHz → {s3['verdict']} (k = {s3['unresolved_eti_count']})",
            ha="center", va="center", fontsize=11.0, fontweight="bold", color="#0e1e30")
    for idx, (title, detail, badge, ok) in enumerate(reversed(items)):
        y = idx + 0.45
        color = "#dcfce7" if ok else "#f1f5f9"
        edge = "#16a34a" if ok else "#64748b"
        bcol = "#15803d" if ok else "#475569"
        ax.add_patch(plt.Rectangle((0.2, y - 0.34), 9.6, 0.72, facecolor=color, edgecolor=edge, linewidth=1.1))
        ax.text(0.45, y + 0.02, title, va="center", ha="left", fontsize=9.8, fontweight="bold", color="#0f172a")
        ax.text(3.7, y + 0.02, detail, va="center", ha="left", fontsize=8.8, color="#1e293b")
        ax.text(8.8, y + 0.02, badge, va="center", ha="center", fontsize=8.5, fontweight="bold", color="white",
                bbox=dict(boxstyle="round,pad=0.3", facecolor=bcol, edgecolor="none"))
    fig.savefig(FIG / "fig01_n61_six_pillar_verdict_dashboard.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 02: F1 6-scan ON/OFF spectra & dynamic waterfall around 1420.000011 MHz
    # Note: Parkes .fil channels run in descending frequency (foff < 0), so true
    # physical frequency offset relative to 1420.00001144 MHz is -rel_hz.
    # ------------------------------------------------------------------
    specs = npz["f1_specs"]
    dyn = npz["f1_dyn"]
    rel_hz = -npz["f1_rel_hz"]
    dyn_hz = -npz["f1_dyn_rel_hz"]
    roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "B2 (OFF)", "A3 (ON)", "B3 (OFF)"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.5), dpi=300)
    for si in range(6):
        c = "#2563eb" if si % 2 == 0 else "#ea580c"
        ls = "-" if si % 2 == 0 else "--"
        ax1.plot(rel_hz, specs[si], color=c, ls=ls, lw=1.1, alpha=0.85, label=f"{roles[si]}: {f1['scans'][si]['full_z']:.1f}σ")
    ax1.set_xlim(-300, 300)
    ax1.axvline(-11.44, ls=":", color="#0f172a", lw=1.0, label="Exact 1420.000000 MHz")
    ax1.set_xlabel("True Frequency Offset from 1420.00001144 MHz (Hz)")
    ax1.set_ylabel("Full-Scan Integrated SNR (σ)")
    ax1.set_title("HIP117542 Full 6-Scan ABABAB Spectra (F1)")
    ax1.legend(fontsize=7.1, loc="upper right", frameon=True)

    # Stacked dynamic spectrum of A1 (top) vs B1 (bottom)
    # Reverse column order to match ascending physical frequency axis
    comb = np.vstack([dyn[0, :, ::-1], np.full((2, dyn.shape[2]), np.nan), dyn[1, :, ::-1]])
    im = ax2.imshow(comb, aspect="auto", origin="lower", extent=[float(dyn_hz.min()), float(dyn_hz.max()), 0, comb.shape[0]], cmap="viridis", vmin=-3, vmax=35)
    ax2.axhline(dyn.shape[1] + 0.5, color="white", lw=1.6)
    ax2.text(float(dyn_hz.min()) + 15, dyn.shape[1] * 0.5, "A1 (ON)", color="white", fontweight="bold", va="center")
    ax2.text(float(dyn_hz.min()) + 15, dyn.shape[1] + 2 + dyn.shape[1] * 0.5, "B1 (OFF)", color="white", fontweight="bold", va="center")
    ax2.set_xlabel("True Frequency Offset from 1420.00001144 MHz (Hz)")
    ax2.set_ylabel("Integration Row Index")
    ax2.set_title("A1 (ON) & B1 (OFF) Dynamic Waterfall")
    fig.colorbar(im, ax=ax2, label="Row Z-score (σ)")
    fig.suptitle("Spor N61 (Pillar F1): HIP117542 Persistent Zero-Drift Carrier in ALL ON & OFF Scans", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig02_n61_f1_hip117542_6scan_waterfall_and_spectra.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 03: F2 Integer-MHz Harmonic Ladder vs +0.373 MHz Controls
    # ------------------------------------------------------------------
    harm = [r for r in ladder if str(r["is_control"]).lower() != "true"]
    ctrl = [r for r in ladder if str(r["is_control"]).lower() == "true"]
    x = np.arange(len(harm))
    w = 0.36
    fig, ax = plt.subplots(figsize=(9.8, 4.4), dpi=300)
    b1 = ax.bar(x - w / 2, [float(r["max_z"]) for r in harm], w, color="#dc2626", edgecolor="#1e293b", lw=0.6, label="Integer-MHz Target (1418–1422, 2840 MHz)")
    b2 = ax.bar(x + w / 2, [float(r["max_z"]) for r in ctrl], w, color="#0f766e", edgecolor="#1e293b", lw=0.6, label="Non-Integer Control (+0.373 MHz)")
    ax.axhline(7.0, ls="--", color="#334155", lw=1.0, label="7.0σ Detection Gate")
    for b in list(b1) + list(b2):
        v = b.get_height()
        dy = 1.4 if v > 10.0 else 0.7
        ax.text(b.get_x() + b.get_width() / 2, v + dy, f"{v:.1f}σ", ha="center", va="bottom", fontsize=7.3, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{float(r['freq_mhz']):.0f} MHz" for r in harm])
    ax.set_ylim(0, max(max(float(r["max_z"]) for r in harm), 10.0) * 1.18)
    ax.set_ylabel("Peak Full-Scan SNR (σ, ±50 Hz Window)")
    ax.set_title("Spor N61 (Pillar F2): Single Discrete 1420.0000 MHz Carrier (Not a Broadband 1 MHz Comb)")
    ax.legend(loc="upper right", frameon=True)
    fig.savefig(FIG / "fig03_n61_f2_integer_mhz_harmonic_ladder.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 04: F3/F4 All 93 >=10 deg PKSUWL Peers
    # ------------------------------------------------------------------
    okp = [p for p in peers if str(p["ok"]).lower() == "true"]
    z1420 = np.array([float(p["max_z_1420"]) for p in okp])
    zctrl = np.array([float(p["ctrl_max_z"]) for p in okp])
    sep = np.array([float(p["sep_deg"]) for p in okp])
    ss = np.array([str(p["same_session_2d"]).lower() == "true" for p in okp])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.4), dpi=300)
    ax1.scatter(sep[~ss], z1420[~ss], s=26, c="#2563eb", alpha=0.78, label=f"Other Epochs (n={int((~ss).sum())})")
    ax1.scatter(sep[ss], z1420[ss], s=40, c="#dc2626", alpha=0.88, marker="^", label=f"Same-Session ≤2 d (n={int(ss.sum())})")
    ax1.scatter(sep, zctrl, s=16, c="#0f766e", alpha=0.55, marker="x", label="Control 1420.773 MHz")
    ax1.axhline(7.0, ls="--", color="#334155", lw=0.9, label="7.0σ Gate")
    ax1.annotate("HIP111978\nctrl 22.2σ", xy=(15.109, 22.242), xytext=(22.0, 22.0),
                 fontsize=6.8, color="#0f766e", fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color="#0f766e", lw=0.8), va="center")
    ax1.set_ylim(-8, 206)
    ax1.set_xlabel("Angular Separation from HIP117542 (deg)")
    ax1.set_ylabel("Peak Full-Scan SNR (σ)")
    ax1.set_title(f"1420.0000 MHz Across {len(okp)} Sky-Separated Peers")
    ax1.legend(fontsize=7.0, loc="upper right", ncol=2, frameon=True)

    bins = np.linspace(0, max(10.0, float(np.max(z1420)) * 1.05), 25)
    ax2.hist(z1420, bins=bins, color="#dc2626", alpha=0.75, label=f"1420.0000 MHz (≥7σ: {f3['peers_1420_ge7']}/{f3['peers_ok']})")
    ax2.hist(zctrl, bins=bins, color="#0f766e", alpha=0.75, label=f"1420.773 MHz Ctrl (≥7σ: {f3['ctrl_peers_ge7']}/{f3['peers_ok']})")
    ax2.axvline(7.0, ls="--", color="#334155", lw=1.0)
    ax2.set_xlabel("Peak Full-Scan SNR (σ)")
    ax2.set_ylabel("Number of PKSUWL Peers")
    ax2.set_title("Signal vs. Off-Frequency Control Distribution")
    ax2.legend(fontsize=7.6, frameon=True)
    fig.suptitle("Spor N61 (Pillars F3 & F4): Universal 1420.0000 MHz Presence Across the Southern Sky", fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIG / "fig04_n61_f3_f4_93peer_allsky_1420mhz_census.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 05: F6 1,000-trial calibration
    # ------------------------------------------------------------------
    cats = ["Celestial ETI\n(All 500)", "Celestial G4\n(OOK 250)", "Celestial G1/G2\n(CW 250)", "False Exclusion\n(ETI → RFI)", "1420 MHz Birdie\nRFI Rejection", "Null Noise\nFPR"]
    vals = [f6["eti_recovery_pct"], f6["eti_g4_recovery_pct"], f6["eti_g1g2_recovery_pct"], f6["false_exclusion_pct"], f6["rfi_rejection_pct"], f6["null_fpr_pct"]]
    cols = ["#0f766e", "#2563eb", "#0891b2", "#16a34a", "#d97706", "#64748b"]
    fig, ax = plt.subplots(figsize=(9.8, 4.4), dpi=300)
    bs = ax.bar(np.arange(len(cats)), vals, color=cols, edgecolor="#1e293b", lw=0.6, width=0.62)
    for b, v in zip(bs, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.set_xticks(np.arange(len(cats)))
    ax.set_xticklabels(cats)
    ax.set_ylim(0, 114)
    ax.set_ylabel("Rate (%)")
    ax.set_title(f"Spor N61 (Pillar F6): {f6['n_trials']:,}-Trial Forensic Calibration on {f6['n_ctrl_tiles']} Real PKSUWL Tiles")
    fig.savefig(FIG / "fig05_n61_f6_1000trial_calibration.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 06: Historic k=0 Milestones (South <1%, Fine 1,100, Union 1,403 > Price+2020)
    # ------------------------------------------------------------------
    co = s3["cohorts"]
    labels = ["Parkes South\n211 Stars", "All-Sky L/HI\n326 Stars", "All-Sky S\n462 Stars", "Fine Exo\n349 Stars", "Dual-Regime\n697 Stars", "North GBT\n889 Stars", "Sub-ms Ref\n1,000 Stars", "Fine Total\n1,100 Stars", "All-Sky Union\n1,403 Unique"]
    vals6 = [
        co["COMBINED_SOUTH_PARKES_FINE_211_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_ALLSKY_LBAND_HI_326_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_ALLSKY_SBAND_462_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_ALLSKY_EXO_FINE_349_EFF"]["jeffreys_f95_pct"],
        co["DUAL_REGIME_INTERSECTION_697_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_NORTH_GBT_FINE_889_EFF"]["jeffreys_f95_pct"],
        co["SUBMS_1000_REFERENCE_EFF"]["jeffreys_f95_pct"],
        co["COMBINED_ALLSKY_FINE_1100_EFF"]["jeffreys_f95_pct"],
        co["UNION_ALLSKY_UNIQUE_1403_EFF"]["jeffreys_f95_pct"],
    ]
    c6 = ["#0f766e" if v < 1.0 else "#dc2626" for v in vals6]
    c6[-1] = "#1d4ed8"
    c6[-2] = "#0284c7"
    fig, ax = plt.subplots(figsize=(11.0, 4.7), dpi=300)
    bs = ax.bar(np.arange(len(labels)), vals6, color=c6, edgecolor="#1e293b", lw=0.6, width=0.64)
    ax.axhline(1.0, ls="--", color="#dc2626", lw=1.0, label="1.00% Single-Hemisphere Milestone (Parkes South < 1%!)")
    ax.axhline(0.20, ls=":", color="#0f766e", lw=1.0, label="0.20% All-Sky Milestone")
    for b, v in zip(bs, vals6):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.3f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, fontsize=8.0)
    ax.set_ylim(0, max(vals6) * 1.24)
    ax.set_ylabel("Jeffreys 95% Credible Upper Limit f_95 (%) — EFF")
    ax.set_title("Spor N61 Unlocked Milestones (k = 0): Parkes South 0.933% | Fine 1,100 0.181% | Union 1,403 0.141%")
    ax.legend(loc="upper right", frameon=True)
    fig.savefig(FIG / "fig06_n61_south_sub1pct_and_1403star_union_milestone.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    print("[OK] Generated 6 300-DPI figures in", FIG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
