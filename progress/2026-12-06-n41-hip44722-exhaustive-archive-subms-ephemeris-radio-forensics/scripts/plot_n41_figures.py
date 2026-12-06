#!/usr/bin/env python3
"""Spor N41: Render 6 publication-quality 300-DPI figures for HIP44722 exhaustive forensics."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics"
RES = WS41 / "results"
FIG = WS41 / "figures"
N39_S3 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/results/N39_STAGE3_SUMMARY.json"
N40_S3 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/results/N40_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "figure.titlesize": 12.2,
})


def plot_01_session53(fsum: dict, out_path: Path) -> None:
    peers = sorted(fsum["h1_session_peers"]["peers"], key=lambda p: p["dt_hours"])
    dt = [p["dt_hours"] for p in peers]
    t4_fix = [p["fixed_top4_z"] for p in peers]
    t4_dr = [p["drift_top4_z"] for p in peers]
    sp_max = [p["max_spec_z"] for p in peers]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 5.6), dpi=300, gridspec_kw={"width_ratios": [2.2, 1.0]}, constrained_layout=True)

    ax1.plot(dt, t4_fix, "o-", color="#1F618D", ms=4.8, lw=1.2, label="Fast 2293.5640 MHz top4_z")
    ax1.plot(dt, t4_dr, "s--", color="#117864", ms=4.0, lw=1.0, alpha=0.85, label="Drift-ekstrapoleret (-0.01223 Hz/s) top4_z")
    ax1.plot(dt, sp_max, "^:", color="#E67E22", ms=4.2, lw=1.0, alpha=0.85, label="Maks spec_z")
    ax1.axvspan(0.0, 0.48, color="#2ECC71", alpha=0.16, label="HIP44722 ABACAD (0015–0020)")
    ax1.axhline(9.0, color="#C0392B", ls="--", lw=1.3, label="H1 top4 udelukkelsesgrænse (9.0σ)")
    ax1.axhline(8.0, color="#D35400", ls=":", lw=1.1, label="H1 spec grænse (8.0σ)")
    ax1.set_xlabel("Timer relativt til HIP44722 A1 (AGBT16B_999_32, MJD 57660.58–57660.75)")
    ax1.set_ylabel("Maksimal Z-score inden for ±0.5 kHz [σ]")
    ax1.set_title(f"H1: Fuld 5-timers GBT-session ({len(peers)} himmel-adskilte peers, maks = {fsum['h1_session_peers']['max_top4_z']:.3f}σ)")
    ax1.set_ylim(0, 10.6)
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    top_p = sorted(peers, key=lambda p: -p["max_top4_z"])[:10]
    y = np.arange(len(top_p))
    ax2.barh(y, [p["max_top4_z"] for p in top_p], color="#2874A6", height=0.65)
    ax2.axvline(9.0, color="#C0392B", ls="--", lw=1.3, label="Gate 9.0σ")
    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{p['source_name']} ({p['seq_num']:04d})" for p in top_p], fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 10.2)
    ax2.set_xlabel("Maks top4_z [σ]")
    ax2.set_title("Top-10 kraftigste peers i AGBT16B_999_32")
    ax2.grid(axis="x", alpha=0.25)
    ax2.legend(loc="lower right", fontsize=8.0)

    fig.suptitle("Spor N41 H1 — HIP44722 (2293.5640 MHz) fraværende i alle 53 øvrige GBT-session-scans", fontweight="bold", color="#117864")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_02_subms(fsum: dict, npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    scans = fsum["h2_subms_349us"]["scans"]
    env = npz["SUBMS_ENV_1024"]  # (6, 1024)
    wfreq = npz["SUBMS_WELCH_FREQS"]
    welch = npz["SUBMS_WELCH_Z"]

    fig, axes = plt.subplots(3, 2, figsize=(14.2, 9.8), dpi=300, constrained_layout=True)
    for i, sc in enumerate(scans):
        ax_l = axes[i // 2, (i % 2)] if False else None  # render time on left col? Wait: 6 scans -> 3x2 grid for time? Or 2 cols: left=time env, right=Welch?
    plt.close(fig)

    # Better: 6 rows x 2 cols OR 3 rows x 2 cols comparing ON vs OFF pairs side by side + bottom Welch summary
    fig, axes = plt.subplots(3, 2, figsize=(14.4, 9.6), dpi=300, constrained_layout=True)
    t_s = np.linspace(0.0, 293.5, env.shape[1])
    for r in range(3):
        sc_on = scans[2 * r]
        sc_off = scans[2 * r + 1]
        ax_t = axes[r, 0]
        ax_t.plot(t_s, env[2 * r], color="#117864", lw=0.8, alpha=0.9, label=f"{sc_on['role']} (ON) w16..256 maks={sc_on['zero_dm_burst_max_z']:.2f}σ")
        ax_t.plot(t_s, env[2 * r + 1] - 6.0, color="#5D6D7E", lw=0.8, alpha=0.85, label=f"{sc_off['role']} (OFF, -6σ shift) maks={sc_off['zero_dm_burst_max_z']:.2f}σ")
        ax_t.axhline(8.5, color="#C0392B", ls="--", lw=1.0, label="H2 burst gate (8.5σ)")
        ax_t.set_ylabel("Z-score [σ]")
        ax_t.set_ylim(-9.5, 11.0)
        if r == 2:
            ax_t.set_xlabel("Scan-tid [s] (839.680 prøver à 349.5 µs, zero-DM-renset)")
        ax_t.set_title(f"Par {r+1}: {sc_on['role']} vs {sc_off['role']} tidsprofil (.8.0001.h5 ch 1167)")
        ax_t.grid(True, alpha=0.25)
        ax_t.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

        ax_f = axes[r, 1]
        ax_f.plot(wfreq, welch[2 * r], color="#1F618D", lw=0.8, alpha=0.9, label=f"{sc_on['role']} Welch maks={sc_on['fft_hi_max_z']:.2f}σ @ {sc_on['fft_hi_peak_hz']:.1f} Hz")
        ax_f.plot(wfreq, welch[2 * r + 1], color="#D35400", lw=0.8, alpha=0.75, label=f"{sc_off['role']} Welch maks={sc_off['fft_hi_max_z']:.2f}σ @ {sc_off['fft_hi_peak_hz']:.1f} Hz")
        ax_f.axhline(9.0, color="#C0392B", ls="--", lw=1.0, label="H2 FFT par-gate (9.0σ)")
        ax_f.set_ylabel("Welch PSD Z [σ]")
        ax_f.set_ylim(-3.5, 10.5)
        if r == 2:
            ax_f.set_xlabel("Modulationsfrekvens [Hz] (50–500 Hz; lav-frekvens 0.1–89.4 Hz maks 4.79σ)")
        ax_f.set_title(f"Par {r+1}: Periodisk FFT/Welch-spektrum ({sc_on['role']} lav-frekvens {sc_on['fft_low_max_z']:.2f}σ)")
        ax_f.grid(True, alpha=0.25)
        ax_f.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    fig.suptitle("Spor N41 H2 — 6/6 Sub-Millisekund (349.5 µs, .8.0001.h5) Zero-DM Puls & Periodicitetskontrol (CLEAN)", fontweight="bold", color="#117864")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_03_wideband_harmonics(fsum: dict, npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    wb = npz["WB_OVERVIEW_HIP44722"]  # (4, 4096)
    h3 = fsum["h3_wideband_and_harmonics"]
    bw = float(h3["wb_bandwidth_mhz"])
    x_mhz = np.linspace(-bw / 2.0, bw / 2.0, wb.shape[1])

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14.2, 8.6), dpi=300, height_ratios=[1.15, 1.0], constrained_layout=True)

    ax1.plot(x_mhz, wb[0], color="#1F618D", lw=0.8, label="ON (2nd-strongest top4_z)")
    ax1.plot(x_mhz, wb[1], color="#C0392B", lw=0.8, alpha=0.85, label="OFF (maks top4_z)")
    ax1.axhline(8.0, color="gray", ls="--", lw=1.1, label="H3 top4-tærskel (8.0σ)")
    ax1.axvline(0.0, color="#117864", ls=":", lw=1.2, label="HIP44722 (2293.5640 MHz)")
    for lk in h3["top_lookalikes"]:
        dk = float(lk["delta_khz"]) / 1000.0
        yv = max(lk["on_top4_2nd"], lk["off_top4_max"])
        ax1.plot(dk, yv, "v", color="#900C3F", ms=7.5)
        ax1.annotate(f"1 drift-twin OFF ({yv:.1f}σ, r={lk['on_time_pearson_r']:.2f})", xy=(dk, yv), xytext=(dk + 1.0, yv + 4.5), arrowprops=dict(arrowstyle="->", color="#900C3F", lw=1.0), fontsize=8.0, color="#900C3F", fontweight="bold")
    ax1.set_xlabel("Frekvensafstand fra HIP44722 [MHz] (±23.44 MHz, 16 coarse chunks = 2270.1–2317.0 MHz)")
    ax1.set_ylabel("Top4 Z-score [σ]")
    ax1.set_title(f"H3 Udvidet 46.88 MHz Wideband: {h3['n_rfi_peaks']} RFI-toppe, kun {h3['n_wb_lookalikes']} look-alike (grænse ≥ 2) — L-bånd samme IF ch={h3['lband_if_check'].get('if_top4_z', 0):.2f}σ")
    ax1.set_ylim(0, max(30.0, float(np.max(wb[:2])) * 1.18))
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    spots = h3["harmonic_spots"]
    sx = np.arange(len(spots))
    on_s = [s["on_top4_2nd_max"] for s in spots]
    off_s = [s["off_top4_max"] for s in spots]
    w = 0.38
    ax2.bar(sx - w / 2, on_s, width=w, color="#117864", label="ON 2.-stærkeste top4_z")
    ax2.bar(sx + w / 2, off_s, width=w, color="#7F8C8D", label="OFF maks top4_z")
    ax2.set_yscale("log")
    ax2.set_ylim(1.0, 4000.0)
    ax2.set_xticks(sx)
    ax2.set_xticklabels([f"{s['label']}\n(r={s['on_time_pearson_r']:+.2f})" for s in spots], rotation=42, ha="right", fontsize=7.2)
    ax2.set_ylabel("Maks top4_z [σ] (log-skala)")
    ax2.set_title(f"H3 Fuld-Bånd (1.8–2.8 GHz) {len(spots)} Harmoniske / LO / PFB-Alias Testpunkter: 0 kvalificerende look-alikes (maks r = {max(s['on_time_pearson_r'] for s in spots):+.3f})")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    fig.suptitle("Spor N41 H3 — Udvidet 46.88 MHz Wideband & 24-Punkts Fuld-Bånd Harmonisk Kontrol", fontweight="bold", color="#117864")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_04_2d_ncc_sideband(fsum: dict, npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    h4 = fsum["h4_2d_ncc_and_sideband"]
    zoom = npz["TRIG_ZOOM_HIP44722"]  # (6, 16, 128)
    ncc_rows = h4["off_scans_2d_ncc"]
    sb_rows = h4["sideband_plus13hz"]

    fig = plt.figure(figsize=(14.2, 6.2), dpi=300, constrained_layout=True)
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1.0, 1.0])

    ax1 = fig.add_subplot(gs[0, 0])
    c_mid = zoom.shape[2] // 2
    df_hz = np.linspace(-c_mid * 2.794, (c_mid - 1) * 2.794, zoom.shape[2])
    im = ax1.imshow(zoom[0], aspect="auto", origin="lower", cmap="inferno", vmin=-1.5, vmax=12.0, extent=[df_hz[0], df_hz[-1], 0, zoom.shape[1]])
    ax1.axvline(0.0, color="cyan", ls="--", lw=1.0, label="Trigger (19.41σ)")
    ax1.axvspan(8.0, 18.0, color="lime", alpha=0.18, label="+13 Hz testbånd")
    ax1.set_xlim(-60.0, 60.0)
    ax1.set_xlabel("Δf fra trigger [Hz] (A1 skabelon)")
    ax1.set_ylabel("Tidsslot (0..15)")
    ax1.set_title("A1 2D-skabelon & +13 Hz sidebånd-fokus")
    ax1.legend(loc="upper left", fontsize=8.0, framealpha=0.9)
    fig.colorbar(im, ax=ax1, fraction=0.045, pad=0.02)

    ax2 = fig.add_subplot(gs[0, 1])
    rx = np.arange(len(ncc_rows))
    ax2.bar(rx - 0.18, [r["max_2d_ncc"] for r in ncc_rows], width=0.35, color="#1F618D", label="Maks 2D NCC (±25 kHz)")
    ax2.axhline(0.78, color="#C0392B", ls="--", lw=1.3, label="H4 NCC grænse (0.78)")
    for i, r in enumerate(ncc_rows):
        ax2.text(i - 0.18, r["max_2d_ncc"] + 0.02, f"{r['max_2d_ncc']:.3f}\n(top4={r['top4_at_max_ncc']:.1f}σ)", ha="center", va="bottom", fontsize=7.8)
    ax2.set_xticks(rx)
    ax2.set_xticklabels([f"{r['role']} (OFF)\n25k maks={r['max_top4_within_25khz']:.1f}σ" for r in ncc_rows], fontsize=8.0)
    ax2.set_ylim(0, 1.0)
    ax2.set_ylabel("2D normaliseret krydskorrelation (NCC)")
    ax2.set_title("H4 ±25 kHz 2D NCC i OFF-scans (B1, C1, D1)")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper right", fontsize=8.0)

    ax3 = fig.add_subplot(gs[0, 2])
    sx = np.arange(len(sb_rows))
    cols = ["#117864" if r["on_off"] == "ON" else "#7F8C8D" for r in sb_rows]
    ax3.bar(sx - 0.18, [r["sideband_13hz_top4_z"] for r in sb_rows], width=0.35, color=cols, label="+13 Hz top4_z")
    ax3.bar(sx + 0.18, [r["sideband_13hz_pix_z"] for r in sb_rows], width=0.35, color="#F39C12", alpha=0.8, label="+13 Hz pix_z")
    ax3.set_xticks(sx)
    ax3.set_xticklabels([f"{r['role']}\n({r['on_off']})" for r in sb_rows], fontsize=8.0)
    ax3.set_ylim(0, 6.0)
    ax3.set_ylabel("Z-score [σ]")
    ax3.set_title("+13 Hz sidebånd målt i hele ABACAD")
    ax3.grid(axis="y", alpha=0.25)
    ax3.legend(loc="upper right", fontsize=8.0)

    fig.suptitle("Spor N41 H4 — ±25 kHz 2D Matched-Filter NCC (maks 0.629 < 0.78) & +13 Hz Kontrol", fontweight="bold", color="#117864")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_05_horizons(fsum: dict, out_path: Path) -> None:
    h5 = fsum["h5_horizons_spacecraft"]
    scs = [r for r in h5["spacecraft"] if r.get("status") == "OK"]
    above = [r for r in scs if r["el_deg"] > 0]
    below = [r for r in scs if r["el_deg"] <= 0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 5.8), dpi=300, constrained_layout=True)

    ax1.scatter([r["sep_hip44722_deg"] for r in below], [r["el_deg"] for r in below], color="#95A5A6", s=34, alpha=0.75, label=f"Under GBT-horisont (n={len(below)})")
    ax1.scatter([r["sep_hip44722_deg"] for r in above], [r["el_deg"] for r in above], color="#1F618D", s=46, label=f"Over GBT-horisont (n={len(above)}, min={h5['min_sep_deg_above_horizon']:.2f}°)")
    ax1.axhline(0.0, color="black", lw=1.0, ls=":")
    ax1.axvline(15.0, color="#C0392B", ls="--", lw=1.3, label="H5 vinkelfelt-gate (≤ 15.0°, GBT beam = 0.09°)")
    offsets = [(-16, 12), (10, 14), (-20, -14), (-18, -28), (12, -2)]
    for r, (dx, dy) in zip(sorted(above, key=lambda x: x["sep_hip44722_deg"])[:5], offsets):
        ax1.annotate(
            r["spacecraft"],
            xy=(r["sep_hip44722_deg"], r["el_deg"]),
            xytext=(r["sep_hip44722_deg"] + dx, r["el_deg"] + dy),
            arrowprops=dict(arrowstyle="-", lw=0.7, color="#34495E"),
            fontsize=7.8,
        )
    ax1.set_xlabel("Vinkelafstand fra HIP44722 [grader]")
    ax1.set_ylabel("Topocentrisk elevation ved GBT [grader]")
    ax1.set_title(f"NASA JPL Horizons: {h5['spacecraft_resolved']}/38 aktive 2016-rumfartøjer løst")
    ax1.set_xlim(0, 155)
    ax1.set_ylim(-75, 80)
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="lower left", fontsize=8.0, framealpha=0.92)

    near_above = sorted(above, key=lambda x: x["sep_hip44722_deg"])[:10]
    y = np.arange(len(near_above))
    drifts = [r["pred_drift_hz_s"] for r in near_above]
    ax2.barh(y, drifts, color="#2E86C1", height=0.62, label="Rumfartøjs topocentrisk df/dt [Hz/s]")
    ax2.axvline(-0.01223, color="#117864", ls="--", lw=1.6, label="HIP44722 målt drift (-0.01223 Hz/s)")
    ax2.axvline(h5["sidereal_earth_rot_drift_hz_s"], color="#8E44AD", ls="-.", lw=1.4, label=f"Siderisk jordrotation ({h5['sidereal_earth_rot_drift_hz_s']:+.3f} Hz/s)")
    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{r['spacecraft']} ({r['sep_hip44722_deg']:.1f}°)" for r in near_above], fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlim(-0.55, 0.55)
    ax2.set_xlabel("Topocentrisk Doppler-drift ved 2293.564 MHz [Hz/s] (afskåret ±0.55)")
    ax2.set_title("Doppler-drift for de 10 nærmeste rumfartøjer over horisonten")
    ax2.grid(axis="x", alpha=0.25)
    ax2.legend(loc="lower left", fontsize=7.8, framealpha=0.92)

    fig.suptitle("Spor N41 H5 — NASA JPL Horizons Rumfartøjs-Efemerider & Siderisk Jordrotationsfysik (2016-09-29 15:19 UTC)", fontweight="bold", color="#117864")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_06_calibration_and_prevalence(fsum: dict, n39: dict, n40: dict, n41: dict, out_path: Path) -> None:
    cal_rows = list(csv.DictReader((RES / "N41_CALIBRATION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))
    sig = [r for r in cal_rows if r["class"] == "ON_ONLY_SKY_G4"]
    nul = [r for r in cal_rows if r["class"] == "NULL_QUIET_NOISE"]
    cal = fsum["calibration"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.8), dpi=300, constrained_layout=True)

    ax1.scatter([float(r["off_top4_max"]) for r in nul], [float(r["on_top4_2nd"]) for r in nul], s=14, alpha=0.5, color="#7F8C8D", label=f"NULL_QUIET_NOISE (n={len(nul)}, FPR={cal['null_false_trigger_pct']:.1f}%)")
    ax1.scatter([float(r["off_top4_max"]) for r in sig], [float(r["on_top4_2nd"]) for r in sig], s=18, alpha=0.65, color="#1F618D", label=f"ON_ONLY_SKY_G4 (n={len(sig)}, genk={cal['signal_recovery_pct']:.2f}%)")
    ax1.axhline(6.8, color="#117864", ls="--", lw=1.3, label="G4 ON grænse (6.8σ)")
    ax1.axvline(8.5, color="#C0392B", ls="--", lw=1.3, label=f"Falsk udelukkelse = {cal['false_exclusion_rate_pct']:.2f}% (0/500)")
    ax1.set_xlabel("Maks OFF top4_z [σ]")
    ax1.set_ylabel("ON 2.-stærkeste top4_z [σ]")
    ax1.set_title("H6 1.000-forsøgs kalibrering på HIP44722-støj (består alle 3 krav)")
    ax1.set_xlim(0.5, 9.2)
    ax1.set_ylim(1.0, 26.0)
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    stages = [
        ("N39\n500 stj.\n(k=3)", float(n39["cohorts"]["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"]), "#E67E22"),
        ("N40\n500 stj.\n(k=1)", float(n40["cohorts"]["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"]), "#2E86C1"),
        ("N41\n500 stj.\n(k=1)", float(n41["cohorts"]["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"]), "#117864"),
        ("Syd Parkes\n100 stj.\n(k=0)", float(n41["cohorts"]["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"]), "#1B4F72"),
        ("Nord GBT\n400 stj.\n(k=1)", float(n41["cohorts"]["COMBINED_NORTH_GBT_400STAR_EFF"]["jeffreys_f95_pct"]), "#2874A6"),
    ]
    bx = np.arange(len(stages))
    vals = [s[1] for s in stages]
    bars = ax2.bar(bx, vals, width=0.55, color=[s[2] for s in stages])
    ax2.axhline(0.40, color="#C0392B", ls="--", lw=1.2, label="0.40% sub-milepæl (kræver k=0 i N=500)")
    for rect, v in zip(bars, vals):
        ax2.text(rect.get_x() + rect.get_width() / 2, v + 0.04, f"{v:.3f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax2.set_xticks(bx)
    ax2.set_xticklabels([s[0] for s in stages], fontsize=8.3)
    ax2.set_ylim(0, 2.35)
    ax2.set_ylabel("Effektiv Jeffreys 95% øvre grænse f95 [%]")
    ax2.set_title("Opdateret 500-stjernet status (HIP44722 bevares ærligt som k=1)")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper left", fontsize=8.0, framealpha=0.92)

    fig.suptitle("Spor N41 H6 — Sikkerhedskalibrering (94.80% / 0.00%) & Ærlig 500-Stjernet Prævalensstatus", fontweight="bold")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    fsum = json.loads((RES / "N41_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n39 = json.loads(N39_S3.read_text(encoding="utf-8"))
    n40 = json.loads(N40_S3.read_text(encoding="utf-8"))
    n41 = json.loads((RES / "N41_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    npz = np.load(RES / "n41_forensic_cutouts.npz")

    plot_01_session53(fsum, FIG / "fig_n41_01_hip44722_session53_timeline.png")
    plot_02_subms(fsum, npz, FIG / "fig_n41_02_hip44722_subms_349us_forensics.png")
    plot_03_wideband_harmonics(fsum, npz, FIG / "fig_n41_03_hip44722_wideband_47mhz_and_harmonics.png")
    plot_04_2d_ncc_sideband(fsum, npz, FIG / "fig_n41_04_hip44722_2d_ncc_and_sideband.png")
    plot_05_horizons(fsum, FIG / "fig_n41_05_jpl_horizons_spacecraft_and_drift.png")
    plot_06_calibration_and_prevalence(fsum, n39, n40, n41, FIG / "fig_n41_06_calibration_and_500star_prevalence.png")
    print("[Plot N41 DONE] 6 figures saved at 300 DPI in", FIG, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
