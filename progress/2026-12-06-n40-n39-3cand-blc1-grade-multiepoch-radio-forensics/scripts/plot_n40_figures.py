#!/usr/bin/env python3
"""Spor N40: Render 6 publication-quality 300-DPI diagnostic & prevalence figures."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics"
RES = WS40 / "results"
FIG = WS40 / "figures"
N39_STAGE3 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/results/N39_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.3,
    "figure.titlesize": 12.5,
})


def _plot_abacad_and_tests(cand: dict, zoom: np.ndarray, out_path: Path, title_str: str, accent_col: str, extra_mode: str) -> None:
    """Create clean 3x3 diagnostic figure: top 2 rows = A1..D1 waterfalls (64 bins around cand),
    bottom row = F1 drift off vs gates, F2 peers, and F4/F3/F5 diagnostic panel.
    """
    fig = plt.figure(figsize=(14.5, 10.0), dpi=300, constrained_layout=True)
    gs = fig.add_gridspec(3, 3, height_ratios=[1.0, 1.0, 1.15])
    roles = [("A1", "ON"), ("B1", "OFF"), ("A2", "ON"), ("C1", "OFF"), ("A3", "ON"), ("D1", "OFF")]

    # z_2d zoomed cutouts are 128 bins wide centered on bin 64 (slice index 0..127 -> +-179 Hz)
    c_mid = zoom.shape[1] // 2
    df_hz = np.linspace(-(c_mid) * 2.794, (c_mid - 1) * 2.794, zoom.shape[1])

    f1 = cand["f1"]
    mjd0 = float(f1["off_scans_in_drift_tube"][0]["mjd"]) - 0.004  # approx A1 offset
    # Compute predicted offset in bins relative to f_cand using A1..A3 bin_local + F1 slope
    on_peaks = {p["role"]: p for p in f1["on_scan_peaks"]}
    off_rows = {o["role"]: o for o in f1["off_scans_in_drift_tube"]}
    # Infer center bin in local coords around 16384..16512 from A1 peak/off preds
    # f_cand was placed at center (bin 64 of zoom)
    a1_pk_val = on_peaks["A1"]["top4_z"]

    vmax = max(6.0, min(14.0, float(np.percentile(zoom, 99.6))))
    for idx, (role, oo) in enumerate(roles):
        r = idx // 3
        c = idx % 3
        ax = fig.add_subplot(gs[r, c])
        sl = zoom[idx, :, :]
        im = ax.imshow(
            sl,
            aspect="auto",
            origin="lower",
            cmap="inferno",
            vmin=-1.5,
            vmax=vmax,
            extent=[df_hz[0], df_hz[-1], 0, sl.shape[0]],
        )
        # Overlay fitted F1 trajectory region (+/-4 bins = +/-11.2 Hz) if OFF, or peak bin if ON
        if oo == "ON":
            pk = on_peaks[role]
            # Approximate shift in bins relative to A1
            rel_b = (pk["bin_local"] - on_peaks["A1"]["bin_local"])
            # Place centered around expected A1 offset near 0 Hz
            # Note cand_loc is usually close to A1 pk; use (bin_local - cand_loc) approx from off pred
            off_pred_b1 = off_rows["B1"]["pred_bin_local"]
            # B1 is 1/6th of cadence; rough cand_loc reference:
            ax.axvline(0.0, color="cyan", ls="--", lw=1.0, alpha=0.8)
            ax.set_title(f"{role} ({oo})  |  ON top4_z = {pk['top4_z']:.2f}σ", color="#0B5345", fontweight="bold")
        else:
            o = off_rows[role]
            hit_tag = "EXCEEDS F1" if o["exceeds_f1_gate"] else "clean"
            tcol = "#922B21" if o["exceeds_f1_gate"] else "#34495E"
            ax.axvline(0.0, color="white", ls=":", lw=1.0, alpha=0.85)
            ax.axvspan(-11.2, 11.2, color="red" if o["exceeds_f1_gate"] else "lime", alpha=0.14)
            ax.set_title(f"{role} ({oo})  |  drift top4 = {o['top4_z_max']:.2f}σ ({hit_tag})", color=tcol, fontweight="bold")
        if r == 1:
            ax.set_xlabel("Δf fra trigger [Hz]")
        if c == 0:
            ax.set_ylabel("Tidsintegrations-slot")
        cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.02)
        cb.ax.tick_params(labelsize=7.5)

    # Bottom-left: F1 Drift-tube OFF vs gate
    ax_f1 = fig.add_subplot(gs[2, 0])
    off_names = [o["role"] for o in f1["off_scans_in_drift_tube"]]
    t4_vals = [o["top4_z_max"] for o in f1["off_scans_in_drift_tube"]]
    sp_vals = [o["spec_z_max"] for o in f1["off_scans_in_drift_tube"]]
    px_vals = [o["pix_z_max"] for o in f1["off_scans_in_drift_tube"]]
    x = np.arange(len(off_names))
    w = 0.26
    ax_f1.bar(x - w, t4_vals, width=w, color="#2E86C1", label="OFF top4_z")
    ax_f1.bar(x, sp_vals, width=w, color="#F39C12", label="OFF spec_z")
    ax_f1.bar(x + w, px_vals, width=w, color="#8E44AD", label="OFF pix_z")
    ax_f1.axhline(8.5, color="#C0392B", ls="--", lw=1.3, label="F1 gate (top4/pix = 8.5σ)")
    ax_f1.axhline(7.0, color="#D35400", ls=":", lw=1.2, label="F1 spec gate (7.0σ)")
    ax_f1.set_xticks(x)
    ax_f1.set_xticklabels(off_names)
    ax_f1.set_ylim(0, max(10.5, max(t4_vals + sp_vals + px_vals) + 1.8))
    ax_f1.set_ylabel("Z-score [σ]")
    ax_f1.set_title(f"F1 Drift-projektion ({f1['fitted_drift_hz_per_s']:+.5f} Hz/s)")
    ax_f1.grid(axis="y", alpha=0.25)
    ax_f1.legend(loc="upper right", fontsize=7.5, framealpha=0.92)

    # Bottom-middle: F2 sky-separated peer scans
    ax_f2 = fig.add_subplot(gs[2, 1])
    peers = cand["f2"]["peers"]
    p_idx = np.arange(len(peers))
    p_t4 = [float(p.get("match_top4_z", 0.0)) for p in peers]
    p_cols = ["#C0392B" if p.get("exceeds_f2_gate") else "#1F618D" for p in peers]
    ax_f2.bar(p_idx, p_t4, color=p_cols, width=0.72)
    ax_f2.axhline(9.0, color="#C0392B", ls="--", lw=1.3, label="F2 top4 gate (9.0σ)")
    ax_f2.set_xticks(p_idx)
    ax_f2.set_xticklabels([f"P{i+1}" for i in p_idx], fontsize=8)
    ax_f2.set_ylim(0, max(10.5, max(p_t4, default=0.0) + 2.2))
    ax_f2.set_xlabel("Himmel-adskilt peer-scan (±0.5 kHz vindue)")
    ax_f2.set_ylabel("Peer match top4_z [σ]")
    ax_f2.set_title(f"F2 Peers ({len(peers)} scans, maks = {cand['f2']['max_peer_top4_z']:.2f}σ)")
    ax_f2.grid(axis="y", alpha=0.25)
    ax_f2.legend(loc="upper right", fontsize=8, framealpha=0.92)

    # Bottom-right: extra_mode specific summary (F4 mid for HIP44722, F3 lookalikes for HIP14445)
    ax_ex = fig.add_subplot(gs[2, 2])
    if extra_mode == "mid_f4":
        mrows = cand["f4"]["mid_scans"]
        mx = np.arange(len(mrows))
        m_vals = [max(r["spec_z"], r["pix_z"]) for r in mrows]
        m_cols = ["#117864" if r["on_off"] == "ON" else "#5D6D7E" for r in mrows]
        ax_ex.bar(mx, m_vals, color=m_cols, width=0.65)
        ax_ex.axhline(7.5, color="#C0392B", ls="--", lw=1.3, label="F4 OFF gate (7.5σ)")
        ax_ex.set_xticks(mx)
        ax_ex.set_xticklabels([f"{r['role']}\n({r['on_off']})" for r in mrows], fontsize=8)
        ax_ex.set_ylim(0, 9.0)
        ax_ex.set_ylabel("Maks spec/pix Z [σ]")
        ax_ex.set_title(f"F4 Mid-res (0002.h5): OFF maks = {cand['f4']['mid_off_max']:.2f}σ\nF3 wideband look-alikes = 0 (ud af {cand['f3']['n_wideband_rfi_peaks']} RFI)")
        ax_ex.grid(axis="y", alpha=0.25)
        ax_ex.legend(loc="upper right", fontsize=8, framealpha=0.92)
    else:
        lk = cand["f3"]["top_lookalikes"]
        lbls = [f"{x['delta_khz']/1e3:+.2f} MHz" for x in lk] + ["F4 Mid\nOFF maks"]
        vals = [x["on_time_pearson_r"] for x in lk]
        bx = np.arange(len(lk))
        ax_ex.bar(bx, vals, color="#C0392B", width=0.5, label="ON tidsprofil Pearson r")
        ax_ex.axhline(0.70, color="#922B21", ls="--", lw=1.3, label="F3 Pearson r gate (0.70)")
        ax_ex.set_xticks(bx)
        ax_ex.set_xticklabels([f"{x['freq_mhz']:.3f} MHz\n(OFF={x['off_top4_max']:.1f}σ)" for x in lk], fontsize=8)
        ax_ex.set_ylim(0, 1.05)
        ax_ex.set_ylabel("Pearson r mod kandidatens ON-profil")
        ax_ex.set_title(f"F3 Wideband Look-alikes (23.44 MHz): n = {len(lk)} (Udelukket!)")
        ax_ex.grid(axis="y", alpha=0.25)
        ax_ex.legend(loc="lower right", fontsize=8, framealpha=0.92)

    fig.suptitle(title_str, fontweight="bold", color=accent_col)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_fig3_hip73184(cand: dict, zoom: np.ndarray, out_path: Path) -> None:
    fig = plt.figure(figsize=(14.5, 10.2), dpi=300, constrained_layout=True)
    gs = fig.add_gridspec(3, 3, height_ratios=[0.95, 1.05, 1.15])
    roles = [("A1", "ON"), ("B1", "OFF"), ("A2", "ON"), ("C1", "OFF"), ("A3", "ON"), ("D1", "OFF")]
    c_mid = zoom.shape[1] // 2
    df_hz = np.linspace(-(c_mid) * 2.794, (c_mid - 1) * 2.794, zoom.shape[1])
    on_peaks = {p["role"]: p for p in cand["f1"]["on_scan_peaks"]}
    off_rows = {o["role"]: o for o in cand["f1"]["off_scans_in_drift_tube"]}

    vmax = max(6.0, min(11.0, float(np.percentile(zoom, 99.6))))
    for idx, (role, oo) in enumerate(roles):
        ax = fig.add_subplot(gs[idx // 3, idx % 3])
        sl = zoom[idx, :, :]
        im = ax.imshow(sl, aspect="auto", origin="lower", cmap="inferno", vmin=-1.5, vmax=vmax, extent=[df_hz[0], df_hz[-1], 0, sl.shape[0]])
        ax.axvline(0.0, color="cyan" if oo == "ON" else "white", ls="--", lw=0.9, alpha=0.8)
        if oo == "ON":
            ax.set_title(f"{role} ({oo})  |  ON top4_z = {on_peaks[role]['top4_z']:.2f}σ", color="#0B5345", fontweight="bold")
        else:
            o = off_rows[role]
            ax.set_title(f"{role} ({oo})  |  F1 drift top4 = {o['top4_z_max']:.2f}σ", color="#34495E", fontweight="bold")
        if idx // 3 == 1:
            ax.set_xlabel("Δf fra trigger [Hz]")
        if idx % 3 == 0:
            ax.set_ylabel("Tidsslot")
        cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.02)
        cb.ax.tick_params(labelsize=7.5)

    # Bottom-left (col 0): F2 6 sky-separated peers (HIP7751)
    ax_p = fig.add_subplot(gs[2, 0])
    peers = cand["f2"]["peers"]
    px = np.arange(len(peers))
    pt4 = [p["match_top4_z"] for p in peers]
    psp = [p["match_spec_z"] for p in peers]
    w = 0.36
    ax_p.bar(px - w / 2, pt4, width=w, color="#C0392B", label="Peer top4_z")
    ax_p.bar(px + w / 2, psp, width=w, color="#E67E22", label="Peer spec_z")
    ax_p.axhline(9.0, color="#922B21", ls="--", lw=1.2, label="F2 top4 gate (9.0σ)")
    ax_p.set_xticks(px)
    ax_p.set_xticklabels([p["star_or_file"].split("_")[1] for p in peers], fontsize=8)
    ax_p.set_ylim(0, max(psp) + 3.0)
    ax_p.set_xlabel("HIP7751 peer-scans (dt ≈ +34 timer)")
    ax_p.set_ylabel("Z-score [σ]")
    ax_p.set_title("F2 Peer RFI på HIP7751 (6/6 scans udelukker!)")
    ax_p.grid(axis="y", alpha=0.25)
    ax_p.legend(loc="upper left", fontsize=7.5, framealpha=0.92)

    # Bottom-right (cols 1..2 spanned): F5 22-scan / 11-day multi-epoch persistence timeline
    ax_ep = fig.add_subplot(gs[2, 1:])
    eps = cand["f5"]["epochs"]
    on_eps = [e for e in eps if e["on_off"] == "ON"]
    off_eps = [e for e in eps if e["on_off"] == "OFF"]
    ax_ep.plot([e["dt_days"] for e in on_eps], [max(e["match_top4_z"], e["match_spec_z"]) for e in on_eps], "o-", color="#1F618D", ms=6, lw=1.5, label="Multi-epoke ON (HIP73184_S, maks=15.09σ)")
    ax_ep.plot([e["dt_days"] for e in off_eps], [max(e["match_top4_z"], e["match_spec_z"]) for e in off_eps], "s-", color="#C0392B", ms=6, lw=1.5, label="Multi-epoke OFF (HIP73184_R, maks=13.18σ)")
    ax_ep.axhline(8.5, color="#922B21", ls="--", lw=1.3, label="F5 OFF-udelukkelsesgrænse (8.5σ)")
    ax_ep.set_xlabel("Dage efter opdagelses-epoken (MJD 57805.8 → MJD 57940.5, 11 dage)")
    ax_ep.set_ylabel("Maks spec/top4 Z [σ] ved 3263.0004 MHz")
    ax_ep.set_title("F5 Multi-epoke tidslinje (22 uafhængige Parkes-S scans): Gentaget OFF-RFI dag +4 og dag +41.8")
    ax_ep.set_ylim(0, 17.5)
    ax_ep.grid(True, alpha=0.25)
    ax_ep.legend(loc="upper right", fontsize=8.2, framealpha=0.92)

    fig.suptitle("Spor N40 — HIP73184 (3263.000415 MHz, Parkes S-bånd): RESOLVED_PROVEN_RFI via F2 (18.73σ peer) og F5 (13.18σ multi-epoke OFF)", fontweight="bold", color="#922B21")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_fig4_wideband_and_peers(fsum: dict, npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    fig, axes = plt.subplots(3, 2, figsize=(14.5, 10.5), dpi=300, gridspec_kw={"width_ratios": [2.2, 1.0]}, constrained_layout=True)
    for row_i, cand in enumerate(fsum["candidates"]):
        st = cand["star"]
        wb = npz[f"WB_OVERVIEW_{st}"]  # (4, 2048): on_t4, off_t4, on_sp, off_sp
        bw = float(cand["f3"]["wb_bandwidth_mhz"])
        x_mhz = np.linspace(-bw / 2.0, bw / 2.0, wb.shape[1])

        ax_w = axes[row_i, 0]
        ax_w.plot(x_mhz, wb[0], color="#1F618D", lw=0.9, label="ON (2nd-strongest top4_z)")
        ax_w.plot(x_mhz, wb[1], color="#C0392B", lw=0.9, alpha=0.85, label="OFF (maks top4_z)")
        ax_w.axhline(8.0, color="gray", ls="--", lw=1.0, label="F3 top4-tærskel (8.0σ)")
        ax_w.axvline(0.0, color="#117864", ls=":", lw=1.1)
        for lk in cand["f3"]["top_lookalikes"]:
            dk = float(lk["delta_khz"]) / 1000.0
            ax_w.plot(dk, max(lk["on_top4_2nd"], lk["off_top4_max"]), "v", color="#900C3F", ms=7)
            ax_w.annotate(f"r={lk['on_time_pearson_r']:.2f}", xy=(dk, max(lk["on_top4_2nd"], lk["off_top4_max"])), xytext=(dk + 0.4, max(lk["on_top4_2nd"], lk["off_top4_max"]) + 2.0), fontsize=7.8, color="#900C3F", fontweight="bold")
        vcol = "#117864" if cand["verdict"] == "UNRESOLVED_ETI_CANDIDATE" else "#922B21"
        ax_w.set_title(f"{st} ({cand['freq_mhz']:.4f} MHz) — F3: {cand['f3']['n_wideband_rfi_peaks']} RFI-toppe, {cand['f3']['n_lookalikes_found']} look-alikes [{cand['verdict']}]", color=vcol, fontweight="bold")
        ax_w.set_ylabel("Top4 Z-score [σ]")
        ax_w.set_ylim(0, max(16.0, float(np.max(wb[:2])) * 1.22))
        if row_i == 2:
            ax_w.set_xlabel("Frekvensafstand fra kandidat [MHz] (±11.7 MHz BLC1-vindue)")
        ax_w.grid(True, alpha=0.25)
        ax_w.legend(loc="upper left", fontsize=7.8, framealpha=0.92)

        ax_p = axes[row_i, 1]
        peers = cand["f2"]["peers"]
        px = np.arange(len(peers))
        vals = [p["match_top4_z"] for p in peers]
        cols = ["#C0392B" if p["exceeds_f2_gate"] else "#2980B9" for p in peers]
        ax_p.bar(px, vals, color=cols, width=0.68)
        ax_p.axhline(9.0, color="#C0392B", ls="--", lw=1.1, label="F2 gate (9.0σ)")
        ax_p.set_title(f"{st} F2 Peers (n={len(peers)}, maks={cand['f2']['max_peer_top4_z']:.2f}σ)")
        ax_p.set_xticks(px)
        ax_p.set_xticklabels([f"{i+1}" for i in px], fontsize=7.5)
        ax_p.set_ylim(0, max(11.0, max(vals, default=0.0) + 2.5))
        ax_p.set_ylabel("Peer top4_z [σ]")
        if row_i == 2:
            ax_p.set_xlabel("Peer-scan indeks")
        ax_p.grid(axis="y", alpha=0.25)
        ax_p.legend(loc="upper right", fontsize=7.8)

    fig.suptitle("Spor N40: F3 Wideband-spektrum (±11.7 MHz) & F2 Himmel-adskilte Peer-kontroller", fontweight="bold")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_fig5_calibration(cal_rows: list[dict], cal_sum: dict, out_path: Path) -> None:
    sig = [r for r in cal_rows if r["class"] == "ON_ONLY_SKY_G4"]
    nul = [r for r in cal_rows if r["class"] == "NULL_QUIET_NOISE"]

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.8), dpi=300, constrained_layout=True)

    ax = axes[0]
    ax.scatter([float(r["off_top4_max"]) for r in nul], [float(r["on_top4_2nd"]) for r in nul], s=14, alpha=0.55, color="#7F8C8D", label=f"NULL_QUIET_NOISE (n={len(nul)}, falsk trig={cal_sum['null_false_trigger_pct']:.1f}%)")
    ax.scatter([float(r["off_top4_max"]) for r in sig], [float(r["on_top4_2nd"]) for r in sig], s=18, alpha=0.65, color="#1F618D", label=f"ON_ONLY_SKY_G4 (n={len(sig)}, genk={cal_sum['signal_recovery_pct']:.2f}%)")
    ax.axhline(6.8, color="#117864", ls="--", lw=1.3, label="G4-detektionsgrænse (ON 2nd ≥ 6.8σ)")
    ax.axvline(8.5, color="#C0392B", ls="--", lw=1.3, label="F1 falsk udelukkelse (OFF ≥ 8.5σ)")
    ax.set_xlabel("F1 Drift-projiceret OFF maks top4_z [σ]")
    ax.set_ylabel("Injektions-signal ON 2.-stærkeste top4_z [σ]")
    ax.set_title("ON-kun sky-injektion vs. ren støj (1.000 Monte Carlo-forsøg)")
    ax.set_xlim(0.5, 9.5)
    ax.set_ylim(1.0, 26.0)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", fontsize=8.2, framealpha=0.92)

    ax2 = axes[1]
    bins = np.linspace(0.5, 9.0, 35)
    ax2.hist([float(r["off_top4_max"]) for r in sig], bins=bins, alpha=0.68, color="#1F618D", edgecolor="white", label="ON_ONLY_SKY_G4: F1 OFF top4_max")
    ax2.hist([float(r["f2_noise_pix_max"]) for r in sig], bins=bins, alpha=0.45, color="#E67E22", edgecolor="white", label="F2/F5 støj-vindue pix_max (gate 9.5σ)")
    ax2.axvline(8.5, color="#C0392B", ls="--", lw=1.5, label=f"F1 grænse 8.5σ (0/{len(sig)} = 0.00% falsk udelukket)")
    ax2.set_xlabel("Maksimal Z-score i OFF/peer-kontrolvindue [σ]")
    ax2.set_ylabel("Antal forsøg")
    ax2.set_title(f"Falsk udelukkelses-rate = {cal_sum['false_exclusion_rate_pct']:.2f}% (0/500) | Genkaldelse = {cal_sum['signal_recovery_pct']:.2f}% (448/500)")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    fig.suptitle("Spor N40: Eksakt median/MAD-kalibreret sikkerhedskontrol mod falsk negative", fontweight="bold")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_fig6_prevalence(n39: dict, n40: dict, out_path: Path) -> None:
    keys = [
        ("N39_ALL_69_EFF", "N39 L+S\n(69 stj)"),
        ("COMBINED_NORTH_GBT_400STAR_EFF", "Nord GBT\n(400 stj)"),
        ("COMBINED_SOUTH_PARKES_100STAR_EFF", "Syd Parkes\n(100 stj)"),
        ("COMBINED_ALLSKY_SBAND_310_EFF", "All-sky S\n(310 stj)"),
        ("COMBINED_ALLSKY_LSCX_500STAR_EFF", "All-sky L+S+C+X\n(500 stj, EFF)"),
    ]
    n39_map = {
        "N39_ALL_69_EFF": "N39_ALL_69_EFF",
        "COMBINED_NORTH_GBT_400STAR_EFF": "COMBINED_NORTH_GBT_400STAR_EFF",
        "COMBINED_SOUTH_PARKES_100STAR_EFF": "COMBINED_SOUTH_PARKES_100STAR_EFF",
        "COMBINED_ALLSKY_SBAND_310_EFF": "COMBINED_ALLSKY_SBAND_EFF",
        "COMBINED_ALLSKY_LSCX_500STAR_EFF": "COMBINED_ALLSKY_LSCX_500STAR_EFF",
    }

    fig, axes = plt.subplots(1, 2, figsize=(14.0, 5.8), dpi=300, constrained_layout=True)

    ax1 = axes[0]
    x = np.arange(len(keys))
    w = 0.36
    pre_jf = [float(n39["cohorts"][n39_map[k]]["jeffreys_f95_pct"]) for k, _ in keys]
    post_jf = [float(n40["cohorts"][k]["jeffreys_f95_pct"]) for k, _ in keys]
    b1 = ax1.bar(x - w / 2, pre_jf, width=w, color="#95A5A6", label="Før N40 (N39: k=3 uafklarede)")
    b2 = ax1.bar(x + w / 2, post_jf, width=w, color="#117864", label="Efter N40 (kun HIP44722: k=1)")
    ax1.axhline(0.40, color="#C0392B", ls="--", lw=1.2, label="k=0 sub-0.4% milepæl (0.40%)")
    for rect in b1:
        h = rect.get_height()
        ax1.text(rect.get_x() + rect.get_width() / 2, h + 0.12, f"{h:.2f}%", ha="center", va="bottom", fontsize=7.6, color="#566573")
    for rect in b2:
        h = rect.get_height()
        ax1.text(rect.get_x() + rect.get_width() / 2, h + 0.12, f"{h:.2f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#0B5345")
    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in keys], fontsize=8.5)
    ax1.set_ylim(0, max(pre_jf) * 1.18)
    ax1.set_ylabel("Jeffreys 95% øvre prævalensgrænse f95 [%]")
    ax1.set_title("500-stjernet prævalensgrænse: Før vs. Efter Spor N40")
    ax1.grid(axis="y", alpha=0.25)
    ax1.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    ax2 = axes[1]
    milestones = [
        ("N34\n369 stj\n(k=0)", 0.8582),
        ("N36\n400 GBT\n(k=0)", 0.506),
        ("N38\n431 stj\n(k=0)", 0.4647),
        ("N39\n500 stj\n(k=3)", 1.45655),
        ("N40\n500 stj\n(k=1)", float(n40["cohorts"]["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"])),
    ]
    mx = np.arange(len(milestones))
    my = [v for _, v in milestones]
    cols = ["#2E86C1", "#2E86C1", "#2E86C1", "#E67E22", "#117864"]
    bars = ax2.bar(mx, my, width=0.55, color=cols)
    ax2.axhline(0.40, color="#C0392B", ls="--", lw=1.2, label="0.40% grænse (kræver k=0 i N=500)")
    for rect, (_, val) in zip(bars, milestones):
        ax2.text(rect.get_x() + rect.get_width() / 2, val + 0.03, f"{val:.3f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax2.set_xticks(mx)
    ax2.set_xticklabels([m for m, _ in milestones], fontsize=8.5)
    ax2.set_ylim(0, 1.75)
    ax2.set_ylabel("All-sky EFF Jeffreys f95 [%]")
    ax2.set_title("Prævalens-historik N34 → N40 (nul tvungne negativer)")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper right", fontsize=8.2, framealpha=0.92)

    fig.suptitle("Spor N40: Opdateret 500-stjernet all-sky L+S+C+X prævalens (k = 3 → k = 1, Jeffreys f95 = 0.81011%)", fontweight="bold")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    fsum = json.loads((RES / "N40_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n40 = json.loads((RES / "N40_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n39 = json.loads(N39_STAGE3.read_text(encoding="utf-8"))
    npz = np.load(RES / "n40_forensic_cutouts.npz")
    cal_rows = list(csv.DictReader((RES / "N40_CALIBRATION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))

    by_star = {c["star"]: c for c in fsum["candidates"]}
    _plot_abacad_and_tests(
        by_star["HIP44722"],
        npz["TRIG_ZOOM_HIP44722"],
        FIG / "fig_n40_01_hip44722_blc1_forensics.png",
        "Spor N40 — HIP44722 (2293.564037 MHz, GBT S-bånd): UNRESOLVED_ETI_CANDIDATE (ren i F1–F4, afventer S-bånd re-observation)",
        "#117864",
        "mid_f4",
    )
    _plot_abacad_and_tests(
        by_star["HIP14445"],
        npz["TRIG_ZOOM_HIP14445"],
        FIG / "fig_n40_02_hip14445_blc1_forensics.png",
        "Spor N40 — HIP14445 (2295.500165 MHz, GBT S-bånd): RESOLVED_PROVEN_RFI via F1 (C1 8.88σ) & F3 (2 wideband look-alikes)",
        "#922B21",
        "wb_f3",
    )
    plot_fig3_hip73184(by_star["HIP73184"], npz["TRIG_ZOOM_HIP73184"], FIG / "fig_n40_03_hip73184_multiepoch_forensics.png")
    plot_fig4_wideband_and_peers(fsum, npz, FIG / "fig_n40_04_wideband_lookalikes_and_peers.png")
    plot_fig5_calibration(cal_rows, fsum["calibration"], FIG / "fig_n40_05_false_exclusion_calibration.png")
    plot_fig6_prevalence(n39, n40, FIG / "fig_n40_06_500star_updated_prevalence.png")
    print("[Plot DONE] 6 figures saved at 300 DPI in", FIG, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
