#!/usr/bin/env python3
"""Generate the 6 publication-grade 300-DPI PNG figures for Spor N44."""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS44 = ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics"
RES44 = WS44 / "results"
FIG44 = WS44 / "figures"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "figure.titlesize": 12.0,
})


def fig1_k1_sideband_comb(s: dict, z: dict) -> None:
    df_hz = z["k1_df_hz"]
    dd_t4 = z["k1_dd_t4"]
    dd_mats = z["k1_dd_matrices"]  # (6, 16, n_sb)
    k1 = s["k1_sideband_comb"]

    mask_2d = np.abs(df_hz) <= 360.0
    sub_df = df_hz[mask_2d]
    sub_mats = dd_mats[:, :, mask_2d]

    fig = plt.figure(figsize=(13.5, 8.2), constrained_layout=True)
    gs = fig.add_gridspec(3, 3, height_ratios=[1.0, 1.0, 1.15])
    roles = ["A1 (ON)", "B1 (OFF: HIP43726)", "A2 (ON)", "C1 (OFF: HIP38625)", "A3 (ON)", "D1 (OFF: HIP43456)"]

    for idx in range(6):
        r, c = idx // 3, idx % 3
        ax = fig.add_subplot(gs[r, c])
        im = ax.imshow(
            sub_mats[idx],
            aspect="auto",
            origin="lower",
            extent=[float(sub_df[0]), float(sub_df[-1]), 0, sub_mats.shape[1]],
            vmin=-2.0,
            vmax=8.0,
            cmap="inferno",
        )
        ax.axvline(0.0, color="cyan", ls="--", lw=0.8, alpha=0.7)
        for sb_x in (-243.1, -120.1, +318.5):
            ax.axvline(sb_x, color="lime" if idx in (0, 1) else "white", ls=":", lw=0.7, alpha=0.55)
        ax.set_title(roles[idx], fontweight="bold")
        ax.set_ylabel("Integration #")
        if r == 1:
            ax.set_xlabel("De-drifted offset $\\Delta f$ (Hz) [-0.01223 Hz/s]")
    fig.colorbar(im, ax=fig.axes[:6], shrink=0.8, label="Robust pixel z-score", pad=0.015)

    ax_b = fig.add_subplot(gs[2, :])
    mask_500 = np.abs(df_hz) <= 500.0
    x5 = df_hz[mask_500]
    ax_b.plot(x5, dd_t4[0, mask_500], color="#0072B2", lw=1.1, label="A1 (ON)", alpha=0.9)
    ax_b.plot(x5, dd_t4[1, mask_500], color="#D55E00", lw=1.1, label="B1 (OFF: HIP43726)", alpha=0.88)
    ax_b.plot(x5, np.max(dd_t4[[3, 5]][:, mask_500], axis=0), color="#009E73", lw=0.8, alpha=0.55, label="max(C1, D1 OFF)")
    ax_b.axvspan(-15.0, 15.0, color="gray", alpha=0.18, label="Core carrier mask ($\\pm 15$ Hz)")
    ax_b.axhline(7.0, color="crimson", ls="--", lw=0.9, label="K1 OFF threshold ($7.0\\sigma$)")
    for row in k1["matched_on_sidebands"]:
        if row.get("co_drifting_rfi_hit"):
            dx = float(row["df_hz"])
            yv = max(float(row["a1_t4"]), float(row["b1_max_within_14hz"]))
            ax_b.annotate(
                f"{dx:+.1f} Hz\nA1={row['a1_t4']:.1f}$\\sigma$, B1={row['b1_max_within_14hz']:.1f}$\\sigma$",
                xy=(dx, yv),
                xytext=(dx, yv + 1.4),
                ha="center",
                fontsize=7.8,
                color="#900C3F",
                arrowprops=dict(arrowstyle="->", lw=0.7, color="#900C3F"),
            )
    ax_b.set_xlim(-505, 505)
    ax_b.set_ylim(0, max(12.5, float(np.max(dd_t4[:2, mask_500])) + 3.2))
    ax_b.set_xlabel("De-drifted frequency offset around 2293.5640373 MHz (Hz)")
    ax_b.set_ylabel("Top-4 z-score ($\\sigma$)")
    ax_b.set_title(
        f"De-drifted Sideband Annulus (15-500 Hz): r(A1,B1)={k1['r_sb_a1_b1_15_500hz']:.3f}, "
        f"r(ON,OFF)={k1['r_sb_on_off_15_500hz']:.3f} — Co-drifting ~62 Hz comb hits B1 (OFF)"
    )
    ax_b.legend(loc="upper right", ncol=3)
    fig.suptitle("Spor N44 Pillar K1: De-drifted Sideband Comb Forensics on HIP44722 (2293.5640373 MHz)", fontweight="bold")
    fig.savefig(FIG44 / "fig_n44_01_k1_dedrifted_sideband_comb.png", dpi=300)
    plt.close(fig)


def fig2_k2_cluster_and_peers(s: dict, z: dict) -> None:
    df_khz = z["k2_df_khz"]
    on_t4 = z["k2_on_t4"]
    off_t4 = z["k2_off_t4"]
    k2 = s["k2_cluster_and_peers"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.5, 7.6), constrained_layout=True, gridspec_kw={"height_ratios": [1.15, 1.0]})

    ax1.plot(df_khz, off_t4, color="#D55E00", lw=1.0, label="OFF max (B1, C1, D1)")
    ax1.plot(df_khz, on_t4, color="#0072B2", lw=0.95, alpha=0.85, label="ON 2nd (A1, A2, A3)")
    ax1.axvline(0.0, color="navy", ls="--", lw=0.9, label="HIP44722 carrier (2293.5640 MHz)")
    ax1.axvline(-12.62, color="darkred", ls=":", lw=0.9, label="B1 cluster (-12.6 kHz, 2293.5514 MHz)")
    ax1.axhline(8.0, color="gray", ls="--", lw=0.8, label="Cluster twin gate ($8.0\\sigma$)")
    ax1.set_xlim(-60, 60)
    ax1.set_xlabel("Offset from 2293.5640373 MHz (kHz)")
    ax1.set_ylabel("Top-4 z-score ($\\sigma$)")
    ax1.set_title("Pillar K2a: +-60 kHz Neighborhood Spectrum Around HIP44722 (358 Hz/bin envelope)")
    ax1.legend(loc="upper right", ncol=2)

    peers = [r for r in k2["peer_rows"] if r.get("ok")]
    x = np.arange(len(peers))
    w = 0.26
    y_cand = [float(r["spots"].get("2293.5640", {}).get("max_top4_z", 0.0)) for r in peers]
    y_5514 = [float(r["spots"].get("2293.5514", {}).get("max_top4_z", 0.0)) for r in peers]
    y_2288 = [float(r["spots"].get("2288.4382", {}).get("max_top4_z", 0.0)) for r in peers]

    ax2.bar(x - w, y_cand, width=w, color="#0072B2", label="2293.5640 MHz")
    ax2.bar(x, y_5514, width=w, color="#E69F00", label="2293.5514 MHz")
    ax2.bar(x + w, y_2288, width=w, color="#009E73", label="2288.4382 MHz")
    ax2.axhline(7.5, color="crimson", ls="--", lw=0.9, label="Peer RFI threshold ($7.5\\sigma$)")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{r['source_name']}\n({r['dt_hours_from_a1']:+.2f}h)" for r in peers], rotation=28, ha="right", fontsize=7.8)
    ax2.set_ylabel("Max top-4 z-score ($\\sigma$)")
    ax2.set_title("Pillar K2b: 12 Closest Same-Session AGBT16B_999_32 Peers Across Target & Twin Frequencies")
    ax2.legend(loc="upper right", ncol=2)

    fig.suptitle("Spor N44 Pillar K2: +-60 kHz Cluster & Nearest Session Peer Diagnostics", fontweight="bold")
    fig.savefig(FIG44 / "fig_n44_02_k2_nearby_cluster_and_peers.png", dpi=300)
    plt.close(fig)


def fig3_k3_cross_session(s: dict) -> None:
    k3 = s["k3_cross_session_sweep"]
    rows = sorted([r for r in k3["rows"] if r.get("ok")], key=lambda r: float(r["mjd"]))

    mjds = np.array([float(r["mjd"]) for r in rows])
    y_cand = np.array([float(r["spots"].get("2293.5640", {}).get("max_top4_z", 0.0)) for r in rows])
    y_5514 = np.array([float(r["spots"].get("2293.5514", {}).get("max_top4_z", 0.0)) for r in rows])
    y_2288 = np.array([float(r["spots"].get("2288.4382", {}).get("max_top4_z", 0.0)) for r in rows])
    seps = np.array([float(r["ang_sep_deg"]) for r in rows])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), constrained_layout=True)

    idx = np.arange(len(rows))
    ax1.scatter(idx, y_cand, s=36, color="#0072B2", marker="o", label=f"2293.5640 MHz (max={k3['max_2293_564_top4_z']:.2f}$\\sigma$)")
    ax1.scatter(idx, y_5514, s=28, color="#E69F00", marker="^", alpha=0.8, label=f"2293.5514 MHz (max={k3['max_2293_5514_top4_z']:.2f}$\\sigma$)")
    ax1.scatter(idx, y_2288, s=36, color="#D55E00", marker="s", alpha=0.85, label=f"2288.4382 MHz (hits>={7.5}={k3['hits_2288_438_ge_7p5']})")
    ax1.axhline(7.5, color="crimson", ls="--", lw=0.9, label="K3 RFI threshold ($7.5\\sigma$)")
    ax1.set_ylim(2, 59)
    ax1.set_xlabel("Verified GBT S-band cross-session scans sorted by MJD")
    ax1.set_ylabel("Max top-4 z-score ($\\sigma$)")
    ax1.set_title(f"{k3['scans_succeeded']} Scans Across {k3['distinct_sessions_succeeded']} Sessions (2016-2017)")
    ax1.legend(loc="upper left")

    ax2.scatter(seps, y_cand, s=42, color="#0072B2", label="2293.5640 MHz (HIP44722)")
    ax2.scatter(seps, y_2288, s=42, color="#D55E00", alpha=0.85, label="2288.4382 MHz (persistent satellite)")
    ax2.axhline(7.5, color="crimson", ls="--", lw=0.9)
    ax2.axvline(1.0, color="gray", ls=":", lw=0.9, label="Minimum separation filter (1.0 deg)")
    ax2.set_ylim(2, 59)
    ax2.set_xlabel("Angular separation from HIP44722 (deg)")
    ax2.set_ylabel("Max top-4 z-score ($\\sigma$)")
    ax2.set_title("Sky-Invariance Check (>1 deg off target)")
    ax2.legend(loc="upper right")

    fig.suptitle("Spor N44 Pillar K3: Multi-Epoch Cross-Session GBT S-Band Archive Sweep", fontweight="bold")
    fig.savefig(FIG44 / "fig_n44_03_k3_cross_session_48scans_sweep.png", dpi=300)
    plt.close(fig)


def fig4_k4_full_100mhz(s: dict, z: dict) -> None:
    k4 = s["k4_fullband_and_2288"]
    freqs = z["k4_wb_freqs_mhz"]
    on_t4 = z["k4_wb_on_t4"]
    off_t4 = z["k4_wb_off_t4"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13.2, 7.8), constrained_layout=True, gridspec_kw={"height_ratios": [1.15, 1.0]})

    ax1.plot(freqs, np.clip(off_t4, 0, 60), color="#D55E00", lw=0.7, alpha=0.8, label="OFF max (B1, C1, D1)")
    ax1.plot(freqs, np.clip(on_t4, 0, 60), color="#0072B2", lw=0.75, alpha=0.85, label="ON 2nd (A1, A2, A3)")
    ax1.axvline(2293.5640373, color="navy", ls="--", lw=1.0, label="HIP44722 (2293.564 MHz)")
    ax1.axvline(2288.438224, color="darkgreen", ls=":", lw=1.0, label="2288.438 MHz (-10 mHz/s OFF+ON emitter)")
    ax1.axvspan(2290.0, 2300.0, color="#56B4E9", alpha=0.10, label="ITU/DSN Deep-Space S-band (2290-2300 MHz)")
    ax1.set_xlim(float(np.min(freqs)), float(np.max(freqs)))
    ax1.set_ylim(0, 62)
    ax1.set_xlabel("Frequency (MHz)")
    ax1.set_ylabel("Clamped top-4 z-score ($\\sigma$, max 60)")
    ax1.set_title(
        f"Pillar K4a: Full {k4['bw_covered_mhz']:.1f} MHz ITU S-Band Sweep ({k4['chunks_scanned']} contiguous 1M-bin chunks, "
        f"{k4['total_rfi_peaks_ge_7p5']} emitters >= 7.5$\\sigma$)"
    )
    ax1.legend(loc="upper left", ncol=2)

    ems = k4["top_emitters"]
    dr_vals = np.array([float(e["best_valid_drift_hz_s"]) for e in ems])
    r_vals = np.array([float(e["on_time_pearson_r"]) for e in ems])
    top_vals = np.array([max(float(e["on_top4_2nd"]), float(e["off_top4_max"])) for e in ems])

    ax2_l, ax2_r = ax2, None
    # Two-panel replacement? Keep ax2 clean scatter of drift vs r_on for top emitters + harmonic ladder markers
    sc = ax2.scatter(np.clip(dr_vals, -1.0, 1.0), r_vals, c=np.clip(top_vals, 7.5, 60.0), s=50, cmap="plasma", edgecolors="k", lw=0.4)
    ax2.axvline(-0.01223, color="navy", ls="--", lw=0.9, label="HIP44722 drift (-0.01223 Hz/s)")
    ax2.axhline(0.70, color="crimson", ls="--", lw=0.9, label="Morphology match gate ($r_{ON} \\geq 0.70$)")
    ann_specs = [
        (2200.9257, (-0.72, 0.56)),
        (2252.5202, (0.28, 0.44)),
        (2288.4382, (0.28, -0.42)),
    ]
    for target_f, (tx, ty) in ann_specs:
        cand_e = min(ems, key=lambda e: abs(float(e["freq_mhz"]) - target_f))
        if abs(float(cand_e["freq_mhz"]) - target_f) < 0.05:
            pk_val = max(float(cand_e["on_top4_2nd"]), float(cand_e["off_top4_max"]))
            ax2.annotate(
                f"{cand_e['freq_mhz']:.3f} MHz ({pk_val:.1f}$\\sigma$)\ndrift={cand_e['best_valid_drift_hz_s']:+.4f} Hz/s, r={cand_e['on_time_pearson_r']:.2f}",
                xy=(max(-1.0, min(1.0, float(cand_e["best_valid_drift_hz_s"]))), float(cand_e["on_time_pearson_r"])),
                xytext=(tx, ty),
                fontsize=8.0,
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#b0bec5", alpha=0.9),
                arrowprops=dict(arrowstyle="->", lw=0.8, color="#37474f"),
            )
    ax2.text(
        -0.98, 0.90,
        f"Strict drift twins (|-0.01223| +-0.0025 Hz/s): {k4['strict_drift_twins_count']}\n$r_{{ON}} \\geq 0.70$ lookalikes: {k4['r_twin_lookalikes_count']}",
        fontsize=8.3, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", fc="#fff8e1", ec="#ffb300"),
    )
    fig.colorbar(sc, ax=ax2, label="Emitter max top-4 z-score (clamped 60)")
    ax2.set_xlim(-1.05, 1.05)
    ax2.set_ylim(-0.75, 1.05)
    ax2.set_xlabel("Measured valid drift rate (Hz/s, clipped +-1.0)")
    ax2.set_ylabel("ON 48-pt time Pearson r vs HIP44722")
    ax2.set_title("Pillar K4b: Wideband Emitter Kinematics vs ON Time-Template Correlation")
    ax2.legend(loc="lower right")

    fig.suptitle("Spor N44 Pillar K4: Full ITU Space-Operations & Deep-Space S-Band (2200-2300 MHz)", fontweight="bold")
    fig.savefig(FIG44 / "fig_n44_04_k4_full_100mhz_sband_landscape.png", dpi=300)
    plt.close(fig)


def fig5_2288_and_k5(s: dict, z: dict) -> None:
    c2288 = z["k4_cutouts_2288"]  # (6, 16, w)
    f2288 = z["k4_freqs_2288"]
    k4 = s["k4_fullband_and_2288"]
    k5 = s["k5_kinematics_dsn_horizons"]

    fig = plt.figure(figsize=(13.5, 7.6), constrained_layout=True)
    gs = fig.add_gridspec(2, 4, height_ratios=[1.15, 1.0], width_ratios=[1, 1, 1, 1.45])
    roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    t4_map = k4["twin_2288_per_scan_top4"]
    r_keys = ["A1", "B1", "A2", "C1", "A3", "D1"]

    df_khz = (f2288 - 2288.438224) * 1e3
    mid = len(df_khz) // 2
    sub_sl = slice(max(0, mid - 120), min(len(df_khz), mid + 120))
    df_sub = df_khz[sub_sl]
    if df_sub[0] > df_sub[-1]:
        x_lo, x_hi = float(df_sub[-1]), float(df_sub[0])
        flip_x = True
    else:
        x_lo, x_hi = float(df_sub[0]), float(df_sub[-1])
        flip_x = False

    for i in range(6):
        r, c = i // 3, i % 3
        ax = fig.add_subplot(gs[r, c])
        patch = c2288[i][:, sub_sl]
        if flip_x:
            patch = patch[:, ::-1]
        im = ax.imshow(
            patch,
            aspect="auto",
            origin="lower",
            extent=[x_lo, x_hi, 0, c2288.shape[1]],
            vmin=-2.0,
            vmax=8.0,
            cmap="magma",
        )
        ax.set_title(f"2288.438 MHz {roles[i]}\ntop4={t4_map[r_keys[i]]:.2f}$\\sigma$", fontsize=9.0)
        if c == 0:
            ax.set_ylabel("Integration #")
        if r == 1:
            ax.set_xlabel("$\\Delta f$ (kHz)")

    ax_r1 = fig.add_subplot(gs[0, 3])
    labels = ["Earth rot.\n(barycentric)", "Orbital + Earth\n(net baryc.)", "HIP44722\n(48-pt obs)", "2288.438 MHz\n(OFF B1-D1)"]
    vals = [
        float(k5["earth_rot_drift_hz_s"]),
        float(k5["total_barycentric_correction_drift_hz_s"]),
        float(k5["measured_drift_hz_s"]),
        float(k4["twin_2288_off_drift_hz_s"] or -0.01017),
    ]
    colors = ["#56B4E9", "#0072B2", "#D55E00", "#009E73"]
    bars = ax_r1.bar(range(4), vals, color=colors, edgecolor="k", lw=0.6)
    ax_r1.axhline(0.0, color="k", lw=0.7)
    ax_r1.set_ylim(-0.225, 0.018)
    ax_r1.set_xticks(range(4))
    ax_r1.set_xticklabels(labels, fontsize=7.6, rotation=15, ha="right")
    ax_r1.set_ylabel("Drift rate (Hz/s)")
    ax_r1.set_title("K5 Drift Kinematics Comparison")
    for b, v in zip(bars, vals):
        ax_r1.text(b.get_x() + b.get_width() / 2, v - 0.006, f"{v:+.4f}", ha="center", va="top", fontsize=7.6, fontweight="bold")

    ax_r2 = fig.add_subplot(gs[1, 3])
    ax_r2.axis("off")
    h_ok = [r for r in k5["horizons_rows"] if r.get("ok")]
    sc_txt = (
        f"Closest 2016 probe: {k5['closest_spacecraft']['name']} ({k5['closest_spacecraft']['sep_deg']} deg)"
        if k5.get("closest_spacecraft")
        else "Horizons probes: no sub-deg match"
    )
    summary_txt = (
        "Pillar K5 Physical Summary:\n"
        f"- LST={k5['gbt_lst_deg']:.2f} deg, HA={k5['gbt_ha_deg']:+.2f} deg\n"
        f"- Earth rot drift = {k5['earth_rot_drift_hz_s']:+.5f} Hz/s\n"
        f"- Ratio |Earth/Obs| = {k5['drift_ratio_topo_over_meas']:.1f}x\n"
        f"- Isotropic EIRP @ 14.51 pc:\n  {k5['eirp_gw']:.1f} GW ({k5['eirp_dbw']:.1f} dBW)\n"
        f"- Nearest NASA DSN Ch {k5['nearest_dsn_channel']}:\n"
        f"  {k5['nearest_dsn_freq_mhz']:.4f} MHz ({k5['offset_from_dsn_ch_khz']:+.1f} kHz)\n"
        f"- Horizons OK: {len(h_ok)}/{k5['horizons_queried']}\n"
        f"- {sc_txt}"
    )
    ax_r2.text(0.02, 0.96, summary_txt, va="top", ha="left", fontsize=8.5, family="monospace",
               bbox=dict(boxstyle="round,pad=0.5", facecolor="#f4f6f8", edgecolor="#b0bec5"))

    fig.suptitle("Spor N44 Pillars K4-K5: Full 2D Morphology of 2288.438 MHz Twin & Physical Kinematics", fontweight="bold")
    fig.savefig(FIG44 / "fig_n44_05_k4_2288_twin_and_k5_kinematics.png", dpi=300)
    plt.close(fig)


def fig6_k6_calibration_and_600star(s: dict, s3: dict) -> None:
    k6 = s["k6_calibration"]
    cohs = s3["cohorts"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.5), constrained_layout=True)

    cats = [
        f"ON Single\n(n={k6['sky_single_trials']})",
        f"ON Mod. Comb\n(n={k6['sky_modulated_comb_trials']})",
        f"Null Noise\n(n={k6['null_trials']})",
        f"Combined Recall\n(n={k6['sky_single_trials']+k6['sky_modulated_comb_trials']})",
    ]
    vals = [
        100.0 * k6["single_false_exclusions"] / max(1, k6["sky_single_trials"]),
        100.0 * k6["comb_false_exclusions"] / max(1, k6["sky_modulated_comb_trials"]),
        float(k6["null_false_trigger_pct"]),
        float(k6["signal_recovery_pct"]),
    ]
    colors = ["#009E73", "#009E73", "#0072B2", "#E69F00"]
    bars = ax1.bar(range(4), vals, color=colors, edgecolor="k", lw=0.6)
    ax1.axhline(90.0, color="navy", ls="--", lw=0.8, label="Recall target >= 90.0%")
    ax1.set_xticks(range(4))
    ax1.set_xticklabels(cats, fontsize=8.3)
    ax1.set_ylim(0, 112)
    ax1.set_ylabel("Rate (%)")
    ax1.set_title(f"Pillar K6: {k6['total_trials']}-Trial Empirical Injection Scorecard (Passed={k6['passed']})")
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + 1.8, f"{v:.1f}%", ha="center", fontsize=8.8, fontweight="bold")
    ax1.legend(loc="center right")

    c_keys = [
        ("COMBINED_ALLSKY_LSCX_600STAR_EFF", "All-Sky 600 EFF"),
        ("COMBINED_ALLSKY_LSCX_600STAR_RAW", "All-Sky 600 RAW"),
        ("COMBINED_NORTH_GBT_500STAR_EFF", "North GBT 500 EFF"),
        ("COMBINED_ALLSKY_SBAND_EFF", "All-Sky S-Band EFF"),
        ("COMBINED_ALLSKY_LBAND_EFF", "All-Sky L-Band EFF"),
        ("COMBINED_ALLSKY_EXO_FINE_EFF", "Exoplanet Fine EFF"),
    ]
    y_pos = np.arange(len(c_keys))
    j_vals = [cohs[k]["jeffreys_f95_pct"] for k, _ in c_keys]
    u_vals = [cohs[k]["uniform_f95_pct"] for k, _ in c_keys]
    lbls = [f"{lbl} (k={cohs[k]['k_unresolved']})" for k, lbl in c_keys]

    ax2.barh(y_pos - 0.18, j_vals, height=0.34, color="#0072B2", label="Jeffreys 95% upper bound")
    ax2.barh(y_pos + 0.18, u_vals, height=0.34, color="#D55E00", label="Uniform 95% upper bound")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(lbls, fontsize=8.3)
    ax2.invert_yaxis()
    ax2.set_xlabel("95% Credible Upper Limit $f_{95}$ (%)")
    ax2.set_title(f"600-Star All-Sky L+S+C+X Synthesis (external_contacts_600 = {s3['external_contacts_600']})")
    for y, jv, uv in zip(y_pos, j_vals, u_vals):
        ax2.text(max(jv, uv) + 0.04, y, f"J={jv:.3f}% / U={uv:.3f}%", va="center", fontsize=7.8)
    ax2.set_xlim(0, max(u_vals) * 1.52)
    ax2.legend(loc="upper right")

    fig.suptitle("Spor N44 Calibration & Final 600-Star All-Sky L+S+C+X Posterior Bounds", fontweight="bold")
    fig.savefig(FIG44 / "fig_n44_06_k6_calibration_and_600star_bounds.png", dpi=300)
    plt.close(fig)


def main() -> None:
    FIG44.mkdir(parents=True, exist_ok=True)
    s = json.loads((RES44 / "N44_FORENSIC_SUMMARY.json").read_text())
    s3 = json.loads((RES44 / "N44_STAGE3_SUMMARY.json").read_text())
    z = np.load(RES44 / "n44_forensic_arrays.npz")

    fig1_k1_sideband_comb(s, z)
    fig2_k2_cluster_and_peers(s, z)
    fig3_k3_cross_session(s)
    fig4_k4_full_100mhz(s, z)
    fig5_2288_and_k5(s, z)
    fig6_k6_calibration_and_600star(s, s3)
    print("[plot_n44] Generated 6 300-DPI PNG figures in", FIG44, flush=True)


if __name__ == "__main__":
    main()
