#!/usr/bin/env python3
"""Spor N43: Render 6 publication-quality 300-DPI PNG figures for the exhaustive
Six-Pillar radio forensics of HIP43726_A, HIP43726_B, and HIP108156 + 600-star update.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics"
RES = WS43 / "results"
FIG = WS43 / "figures"
N42_S3 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio/results/N42_STAGE3_SUMMARY.json"

plt.rcParams.update({
    "font.size": 9.2,
    "axes.titlesize": 10.2,
    "axes.labelsize": 9.2,
    "xtick.labelsize": 8.2,
    "ytick.labelsize": 8.2,
    "legend.fontsize": 7.8,
    "figure.titlesize": 12.0,
})


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def plot_01_dynamic_spectra(fsum: dict, npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    trigs = ["HIP43726_A", "HIP43726_B", "HIP108156"]
    roles = ["A1 (ON)", "B1 (OFF)", "A2 (ON)", "C1 (OFF)", "A3 (ON)", "D1 (OFF)"]
    fig, axes = plt.subplots(3, 6, figsize=(15.6, 8.8), dpi=300, constrained_layout=True)

    for r_idx, tid in enumerate(trigs):
        td = fsum["triggers"][tid]
        arr = npz[f"TRIG_ZOOM_{tid}"]  # (6, n_t, 128)
        n_t, n_f = arr.shape[1], arr.shape[2]
        foff_khz = -2.8355e-3 if td["star"] == "HIP43726" else -2.7940e-3
        x_extent = [-0.5 * n_f * abs(foff_khz), 0.5 * n_f * abs(foff_khz)]
        vmax = max(6.0, min(14.0, float(np.percentile(arr, 99.6))))

        on_pks = {p["role"]: p for p in td["kinematics"]["on_peaks"]}
        off_pks = {p["role"]: p for p in td["p4_2d_ncc"]["off_scans_2d_ncc"]}

        for c_idx in range(6):
            ax = axes[r_idx, c_idx]
            img = np.clip(arr[c_idx], -2.5, vmax)
            ax.imshow(img, aspect="auto", origin="lower", cmap="viridis", extent=[x_extent[0], x_extent[1], 0, n_t - 1], vmin=-2.0, vmax=vmax)
            ax.axvline(0.0, color="white", ls=":", lw=0.7, alpha=0.65)
            short_r = roles[c_idx].split()[0]
            if short_r in on_pks:
                sc_lbl = f"{roles[c_idx]}\ntop4={on_pks[short_r]['top4_z']:.1f}σ"
                tcol = "#117864"
            else:
                op = off_pks[short_r]
                sc_lbl = f"{roles[c_idx]}\ndrift_t4={op['drift_proj_top4_z']:.1f}σ"
                tcol = "#C0392B" if op["exceeds_p4_gate"] else "#34495E"
            if r_idx == 0:
                ax.set_title(sc_lbl, fontsize=8.6, color=tcol, fontweight="bold")
            else:
                ax.set_title(sc_lbl, fontsize=8.4, color=tcol)
            if c_idx == 0:
                ax.set_ylabel(f"{tid}\n({td['freq_mhz']:.5f} MHz)\nTidsbin", fontsize=8.4)
            else:
                ax.set_yticks([])
            if r_idx == 2:
                ax.set_xlabel("Δf [kHz]")
            else:
                ax.set_xticks([])

    fig.suptitle(
        "Spor N43 — Dynamiske spektre (A1–D1) for N42's 3 L-bånd-triggere viser klar drift-projiceret OFF-emission",
        fontweight="bold",
        color="#1B2631",
    )
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_02_p1_peers(fsum: dict, peer_rows: list[dict], out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14.8, 9.2), dpi=300, gridspec_kw={"width_ratios": [1.85, 1.0]}, constrained_layout=True)

    panel_cfg = [
        ("HIP43726_B", "HIP43726 (36 peers: 24 session + 12 contemp. L-bånd; vises for _B & _A)"),
        ("HIP108156", "HIP108156 (59 peers: 53 session + 6 contemp. L-bånd)"),
    ]
    for r_idx, (tid, p_title) in enumerate(panel_cfg):
        td = fsum["triggers"][tid]
        rows = sorted([r for r in peer_rows if r["trigger_id"] == tid], key=lambda x: float(x["dt_hours_from_a1"]))
        sess = [r for r in rows if str(r["relation"]).startswith("SAME_SESSION")]
        cont = [r for r in rows if not str(r["relation"]).startswith("SAME_SESSION")]

        ax_l = axes[r_idx, 0]
        ax_l.scatter([float(r["dt_hours_from_a1"]) for r in sess], [float(r["max_top4_z"]) for r in sess], c="#1F618D", s=34, alpha=0.85, label="Session-peer top4_z")
        if cont:
            ax_l.scatter([float(r["dt_hours_from_a1"]) for r in cont], [float(r["max_top4_z"]) for r in cont], c="#8E44AD", marker="D", s=36, alpha=0.85, label="Contemp L-bånd peer top4_z")
        hits = [r for r in rows if str(r["exceeds_p1_gate"]).lower() == "true"]
        if hits:
            ax_l.scatter([float(r["dt_hours_from_a1"]) for r in hits], [float(r["max_top4_z"]) for r in hits], facecolors="none", edgecolors="#C0392B", s=110, lw=1.8, label=f"Over P1-grænse ({len(hits)} hits)")
        ax_l.axhline(9.0, color="#C0392B", ls="--", lw=1.3, label="P1 top4-grænse (9.0σ)")
        ax_l.axhline(8.0, color="#D35400", ls=":", lw=1.1, label="P1 spec-grænse (8.0σ)")
        ax_l.axvspan(0.0, 0.5, color="#2ECC71", alpha=0.14, label="Kandidatens ABACAD")
        ax_l.set_ylabel("Maks top4_z inden for ±0.5 kHz [σ]")
        ax_l.set_xlabel("Timer relativt til kandidatens A1-scan")
        ax_l.set_title(f"{p_title} | maks top4={td['p1_peers']['max_top4_z']:.2f}σ", fontweight="bold")
        ax_l.set_ylim(3.5, max(12.0, max(float(r["max_top4_z"]) for r in rows) * 1.15))
        ax_l.grid(True, alpha=0.25)
        ax_l.legend(loc="upper center", fontsize=7.6, framealpha=0.94)

        ax_r = axes[r_idx, 1]
        top10 = sorted(rows, key=lambda x: -float(x["max_top4_z"]))[:10]
        y = np.arange(len(top10))
        cols = ["#C0392B" if str(r["exceeds_p1_gate"]).lower() == "true" else "#2874A6" for r in top10]
        vals = [float(r["max_top4_z"]) for r in top10]
        ax_r.barh(y, vals, color=cols, height=0.65)
        ax_r.axvline(9.0, color="#C0392B", ls="--", lw=1.3)
        ax_r.set_yticks(y)
        ax_r.set_yticklabels([f"{r['source_name']} ({int(r['seq_num']):04d})" for r in top10], fontsize=7.8)
        ax_r.invert_yaxis()
        ax_r.set_xlim(0, max(11.5, max(vals) * 1.15))
        ax_r.set_xlabel("Maks top4_z [σ]")
        ax_r.set_title(f"Top-10 kraftigste peers — {tid} (P1 hits = {len(hits)})")
        ax_r.grid(axis="x", alpha=0.25)

    fig.suptitle(
        "Spor N43 P1 — Fuld-session & L-bånd peer-sweep påviser direkte peer-RFI på HIP43726",
        fontweight="bold",
        color="#1B2631",
    )
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_03_p2_subms(fsum: dict, npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14.6, 8.8), dpi=300, constrained_layout=True)

    cfgs = [
        ("HIP43726", "HIP43726_A", "HIP43726 (ch 1388, 1417.97 MHz)"),
        ("HIP108156", "HIP108156", "HIP108156 (ch 1382, 1420.01 MHz)"),
    ]
    for r_idx, (star, tid, stitle) in enumerate(cfgs):
        p2 = fsum["triggers"][tid]["p2_subms_349us"]
        scans = p2["scans"]
        env = npz[f"SUBMS_ENV_1024_{star}"]
        wf = npz[f"SUBMS_WELCH_FREQS_{star}"]
        wz = npz[f"SUBMS_WELCH_Z_{star}"]
        t_s = np.linspace(0.0, 293.5, env.shape[1])

        ax_t = axes[r_idx, 0]
        on_idx = [i for i, s in enumerate(scans) if s["on_off"] == "ON"][0]
        off_idx = [i for i, s in enumerate(scans) if s["on_off"] == "OFF"][0]
        ax_t.plot(t_s, env[on_idx], color="#117864", lw=0.85, label=f"{scans[on_idx]['role']} ON env (w16..256 maks={p2['on_burst_max']:.2f}σ)")
        ax_t.plot(t_s, env[off_idx] - 4.0, color="#5D6D7E", lw=0.85, label=f"{scans[off_idx]['role']} OFF env (-4σ shift, maks={p2['off_burst_max']:.2f}σ)")
        ax_t.axhline(8.5, color="#C0392B", ls="--", lw=1.2, label="P2 burst-grænse (8.5σ)")
        ax_t.set_ylabel("Zero-DM normaliseret amplitude [σ]")
        ax_t.set_xlabel("Scan-tid [s] (~840k prøver à 349.5 µs)")
        ax_t.set_title(f"{stitle} — Tidsdomæne (excluded={p2['excluded_by_p2']})", fontweight="bold")
        ax_t.grid(True, alpha=0.25)
        ax_t.legend(loc="upper right", fontsize=7.6)

        ax_w = axes[r_idx, 1]
        ax_w.plot(wf, np.maximum(0.0, wz[on_idx]), color="#1F618D", lw=0.9, label=f"{scans[on_idx]['role']} ON Welch maks={scans[on_idx]['fft_low_max_z']:.1f}σ @ {scans[on_idx]['fft_low_peak_hz']:.3f} Hz")
        ax_w.plot(wf, np.maximum(0.0, wz[off_idx]), color="#D35400", lw=0.9, alpha=0.85, label=f"{scans[off_idx]['role']} OFF Welch maks={scans[off_idx]['fft_low_max_z']:.1f}σ @ {scans[off_idx]['fft_low_peak_hz']:.3f} Hz")
        ax_w.axhline(9.0, color="#C0392B", ls="--", lw=1.2, label="P2 FFT-pargrænse (9.0σ)")
        ax_w.set_xscale("log")
        ax_w.set_yscale("symlog", linthresh=10.0)
        if r_idx == 0:
            ax_w.set_ylim(-0.5, 6000.0)
        else:
            ax_w.set_ylim(-0.5, 16.0)
        ax_w.set_ylabel("Welch PSD Z-score [σ, symlog]")
        ax_w.set_xlabel("Modulationsfrekvens [Hz]")
        ax_w.set_title(f"{stitle} — Sub-ms Welch FFT-periodicitet (pair_match={p2['fft_pair_match']})")
        ax_w.grid(True, which="both", alpha=0.22)
        ax_w.legend(loc="upper right", fontsize=7.6)

    fig.suptitle(
        "Spor N43 P2 — Sub-millisekund (349.5 µs) tids- og FFT-diagnostik afklarer periodisk RFI i HIP43726",
        fontweight="bold",
        color="#1B2631",
    )
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_04_p3_wideband(fsum: dict, wb_rows: list[dict], spot_rows: list[dict], npz: np.lib.npyio.NpzFile, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14.8, 8.8), dpi=300, gridspec_kw={"width_ratios": [1.8, 1.0]}, constrained_layout=True)

    cfgs = [
        ("HIP43726", "HIP43726_A", "HIP43726 (8 chunks, ~23.79 MHz omkring 1417.97 MHz)"),
        ("HIP108156", "HIP108156", "HIP108156 (8 chunks, ~23.44 MHz omkring 1420.01 MHz)"),
    ]
    for r_idx, (star, tid, stitle) in enumerate(cfgs):
        wb = npz[f"WB_OVERVIEW_{star}"]  # (4, N): f_ov, on_ov, off_ov, both_ov
        f_ov, on_ov, off_ov = wb[0], wb[1], wb[2]
        p3 = fsum["triggers"][tid]["p3_wideband_harmonics"]
        f_cand = float(fsum["triggers"][tid]["freq_mhz"])

        ax_l = axes[r_idx, 0]
        ax_l.plot(f_ov, np.clip(off_ov, 0, 120), color="#7F8C8D", lw=0.75, alpha=0.85, label="OFF maks top4_z (klippet v. 120σ)")
        ax_l.plot(f_ov, np.clip(on_ov, 0, 120), color="#1F618D", lw=0.8, alpha=0.9, label="ON 2.-højeste top4_z")
        ax_l.axvline(f_cand, color="#27AE60", ls="-", lw=1.4, label=f"Kandidat ({f_cand:.4f} MHz)")
        ax_l.axhline(8.0, color="#C0392B", ls="--", lw=1.1, label="P3 tærskel (8.0σ)")
        ax_l.set_ylim(0, min(125.0, max(16.0, float(np.percentile(np.maximum(on_ov, off_ov), 99.7)) * 1.15)))
        ax_l.set_xlabel("Frekvens [MHz]")
        ax_l.set_ylabel("Top-4 Z-score [σ]")
        ax_l.set_title(f"{stitle} | RFI-peaks={p3['n_rfi_peaks']}, WB lookalikes={p3['n_wb_lookalikes']}", fontweight="bold")
        ax_l.grid(True, alpha=0.25)
        ax_l.legend(loc="upper right", fontsize=7.6)

        ax_r = axes[r_idx, 1]
        w_sub = [r for r in wb_rows if r["star"] == star]
        s_sub = [r for r in spot_rows if r["star"] == star]
        if w_sub:
            ax_r.scatter([float(r["on_time_pearson_r"]) for r in w_sub], [max(float(r["on_top4_2nd"]), float(r["off_top4_max"])) for r in w_sub], c="#2874A6", s=28, alpha=0.8, label=f"WB lookalikes ({len(w_sub)})")
        if s_sub:
            ax_r.scatter([float(r["on_time_pearson_r"]) for r in s_sub], [max(float(r["on_top4_2nd"]), float(r["off_top4_max"])) for r in s_sub], c="#D35400", marker="^", s=34, alpha=0.85, label=f"Harm./LO-spots ({len(s_sub)})")
        ax_r.axvline(0.70, color="#C0392B", ls="--", lw=1.1)
        ax_r.axhline(8.0, color="#C0392B", ls="--", lw=1.1)
        ax_r.axvspan(0.70, 1.05, ymin=0.0, ymax=1.0, color="#E74C3C", alpha=0.08)
        ax_r.set_xlim(-0.5, 1.05)
        ax_r.set_yscale("symlog", linthresh=10.0)
        y_pts = [max(float(r["on_top4_2nd"]), float(r["off_top4_max"])) for r in (w_sub + s_sub)]
        ax_r.set_ylim(-1.0, max(120.0, max(y_pts, default=20.0) * 2.5))
        ax_r.set_xlabel("ON tidsprofil Pearson r mod kandidat")
        ax_r.set_ylabel("Maks top4_z [σ, symlog]")
        ax_r.set_title(f"{star} — Lookalike-korrelation vs SNR (P3 excl={p3['excluded_by_p3']})")
        ax_r.grid(True, alpha=0.25)
        ax_r.legend(loc="upper left", fontsize=7.6)

    fig.suptitle(
        "Spor N43 P3 — Bredbåndssøgning (~23.5 MHz pr. stjerne) og harmoniske LO-kamme",
        fontweight="bold",
        color="#1B2631",
    )
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_05_p4_p5(fsum: dict, mid_rows: list[dict], sc_rows: list[dict], out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14.8, 8.8), dpi=300, constrained_layout=True)

    trigs = ["HIP43726_A", "HIP43726_B", "HIP108156"]
    off_roles = ["B1", "C1", "D1"]

    # Panel A: P4 Drift-projected OFF top4_z per scan (B1, C1, D1)
    ax1 = axes[0, 0]
    x = np.arange(len(trigs))
    w = 0.24
    for j, rname in enumerate(off_roles):
        vals = [next(o["drift_proj_top4_z"] for o in fsum["triggers"][t]["p4_2d_ncc"]["off_scans_2d_ncc"] if o["role"] == rname) for t in trigs]
        ax1.bar(x + (j - 1) * w, vals, width=w, label=f"OFF-scan {rname}", color=["#1F618D", "#2E86C1", "#5DADE2"][j])
    ax1.axhline(9.0, color="#C0392B", ls="--", lw=1.3, label="P4b drift-OFF grænse (9.0σ)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(trigs)
    ax1.set_ylim(0, 17.2)
    ax1.set_ylabel("Drift-projiceret OFF top4_z [σ]")
    ax1.set_title("P4b: Lineær drift-ekstrapoleret OFF-emission (alle 3 > 11σ)", fontweight="bold")
    ax1.grid(axis="y", alpha=0.25)
    ax1.legend(loc="upper left", fontsize=7.8)

    # Panel B: P4a 2D NCC across +-25 kHz vs off_top4 at best NCC
    ax2 = axes[0, 1]
    ncc_vals = [fsum["triggers"][t]["p4_2d_ncc"]["max_off_2d_ncc"] for t in trigs]
    same_vals = [fsum["triggers"][t]["p4_2d_ncc"]["max_off_same_freq_top4"] for t in trigs]
    drift_vals = [fsum["triggers"][t]["p4_2d_ncc"]["max_off_drift_proj_top4"] for t in trigs]
    ax2.bar(x - 0.2, same_vals, width=0.25, label="Samme-frekvens (±0.5 kHz) OFF top4_z", color="#85929E")
    ax2.bar(x + 0.08, drift_vals, width=0.25, label="Drift-projiceret OFF top4_z", color="#C0392B")
    ax2.axhline(9.0, color="#C0392B", ls="--", lw=1.2)
    ax2.set_ylim(0, 18.2)
    ax2_t = ax2.twinx()
    ax2_t.plot(x, ncc_vals, "D--", color="#117864", ms=7, lw=1.4, label="2D NCC (±25 kHz)")
    ax2_t.axhline(0.78, color="#117864", ls=":", lw=1.1)
    ax2_t.set_ylim(0, 1.0)
    ax2_t.set_ylabel("Maks 2D NCC", color="#117864")
    ax2.set_xticks(x)
    ax2.set_xticklabels(trigs)
    ax2.set_ylabel("Maks OFF top4_z [σ]")
    ax2.set_title("P4a/b: 2D-pixel NCC vs drift-projiceret OFF-detektion")
    ax2.grid(axis="y", alpha=0.25)
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_t.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=7.4)

    # Panel C: P5a 1-second Mid-res (.0002.h5)
    ax3 = axes[1, 0]
    stars = ["HIP43726", "HIP108156"]
    sx = np.arange(len(stars))
    on_m = [fsum["triggers"]["HIP43726_A" if st == "HIP43726" else "HIP108156"]["p5_midres_ephemeris"]["midres"]["on_1s_max_z"] for st in stars]
    off_m = [fsum["triggers"]["HIP43726_A" if st == "HIP43726" else "HIP108156"]["p5_midres_ephemeris"]["midres"]["off_1s_max_z"] for st in stars]
    ax3.bar(sx - 0.16, on_m, width=0.3, color="#1F618D", label="ON ~1s maks Z")
    ax3.bar(sx + 0.16, off_m, width=0.3, color="#E67E22", label="OFF ~1s maks Z")
    ax3.axhline(9.0, color="#C0392B", ls="--", lw=1.2, label="P5a bredbåndsgrænse (9.0σ)")
    ax3.set_xticks(sx)
    ax3.set_xticklabels(stars)
    ax3.set_ylabel("1-sekunds Z-score [σ]")
    ax3.set_title(f"P5a: Mid-opløsning (.0002.h5) 1s transienter (HIP43726 OFF = {off_m[0]:.2f}σ)")
    ax3.grid(axis="y", alpha=0.25)
    ax3.legend(loc="upper right", fontsize=7.8)

    # Panel D: P5b JPL Horizons spacecraft separation above horizon
    ax4 = axes[1, 1]
    for idx_s, st in enumerate(stars):
        sub_sc = [r for r in sc_rows if r["star"] == st and r["status"] == "OK" and float(r["el_deg"]) > 0.0]
        seps = sorted([float(r["min_sep_deg"]) for r in sub_sc])
        ax4.plot(np.arange(1, len(seps) + 1), seps, "o-", ms=4.2, color=["#1F618D", "#117864"][idx_s], label=f"{st} ({len(seps)} over hor., min={min(seps) if seps else 180:.1f}°)")
    ax4.axhline(15.0, color="#C0392B", ls="--", lw=1.3, label="P5b eksklusionskegle (15.0°)")
    ax4.set_xlabel("Rumfartøjer sorteret efter vinkelafstand over GBT-horisonten")
    ax4.set_ylabel("Minimum vinkelafstand [grader]")
    ax4.set_title("P5b: JPL Horizons 2016-efemerider (ingen rumfartøjs-sammenfald)")
    ax4.set_ylim(0, 180)
    ax4.grid(True, alpha=0.25)
    ax4.legend(loc="lower right", fontsize=7.8)

    fig.suptitle(
        "Spor N43 P4 & P5 — Alle 3 triggere bryder P4b drift-projiceret OFF (>11σ); 0 rumfartøjs-matches",
        fontweight="bold",
        color="#1B2631",
    )
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_06_calibration_bounds(fsum: dict, s3: dict, cal_rows: list[dict], out_path: Path) -> None:
    n42 = json.loads(N42_S3.read_text(encoding="utf-8"))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 5.8), dpi=300, constrained_layout=True)

    sig_r = [r for r in cal_rows if r["class"] == "ON_ONLY_SKY_G4"]
    nul_r = [r for r in cal_rows if r["class"] == "NULL_QUIET_NOISE"]
    cal = fsum["calibration"]

    ax1.scatter([float(r["on_top4_2nd"]) for r in nul_r], [float(r["off_top4_max"]) for r in nul_r], c="#7F8C8D", s=14, alpha=0.55, label=f"NULL støj ({len(nul_r)} forsøg)")
    ax1.scatter([float(r["on_top4_2nd"]) for r in sig_r], [float(r["off_top4_max"]) for r in sig_r], c="#117864", s=16, alpha=0.65, label=f"ON-only G4-pakke ({len(sig_r)} forsøg)")
    ax1.axvline(6.8, color="#1B2631", ls="--", lw=1.1, label="Detektionsgrænse ON_2nd ≥ 6.8σ")
    ax1.axhline(6.0, color="#C0392B", ls="--", lw=1.1, label="OFF-veto < 6.0σ")
    ax1.set_ylim(3.75, 6.22)
    ax1.set_xlabel("ON næsthøjeste top4_z [σ]")
    ax1.set_ylabel("OFF maksimale top4_z [σ]")
    ax1.set_title(
        f"P6: {cal['trials_total']} forsøg på ægte GBT L-bånd-støj\n"
        f"Recall={cal['signal_recovery_pct']:.2f}%, Falsk ekskl.={cal['false_exclusion_rate_pct']:.2f}%, Nul-FPR={cal['null_false_trigger_pct']:.2f}%",
        fontweight="bold",
    )
    ax1.grid(True, alpha=0.25)
    ax1.legend(loc="upper left", fontsize=7.8)

    cohorts_show = [
        ("COMBINED_ALLSKY_LSCX_600STAR_EFF", "All-Sky 600★\n(L+S+C+X eff)"),
        ("COMBINED_NORTH_GBT_500STAR_EFF", "Nord GBT 500★\n(eff)"),
        ("COMBINED_ALLSKY_LBAND_EFF", "All-Sky L-bånd\n225★ (eff)"),
        ("COMBINED_ALLSKY_SBAND_EFF", "All-Sky S-bånd\n348★ (eff)"),
        ("COMBINED_ALLSKY_EXO_FINE_EFF", "Exoplanet-værter\n164★ (eff)"),
        ("N42_ALL_100_EFF", "N42-kohorte\n100★ (eff)"),
    ]
    x = np.arange(len(cohorts_show))
    v_n42 = [float(n42["cohorts"][k]["jeffreys_f95_pct"]) for k, _ in cohorts_show]
    v_n43 = [float(s3["cohorts"][k]["jeffreys_f95_pct"]) for k, _ in cohorts_show]
    ax2.bar(x - 0.18, v_n42, width=0.35, color="#95A5A6", label="Før N43 (N42 blind-tilstand: k=3)")
    ax2.bar(x + 0.18, v_n43, width=0.35, color="#1F618D", label=f"Efter N43 (k={s3['external_contacts_600']} uafklaret)")
    for xi, (a, b) in enumerate(zip(v_n42, v_n43)):
        ax2.text(xi - 0.18, a + 0.08, f"{a:.2f}%", ha="center", va="bottom", fontsize=7.2, color="#566573")
        ax2.text(xi + 0.18, b + 0.08, f"{b:.2f}%", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="#154360")
    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl in cohorts_show], fontsize=8.0)
    ax2.set_ylabel("95% Bayesiansk Jeffreys øvre grænse [%]")
    ax2.set_ylim(0, max(max(v_n42), max(v_n43)) * 1.18)
    ax2.set_title("Opdaterede 600-stjerners All-Sky L+S+C+X udbredelsesgrænser (N42 → N43)", fontweight="bold")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper left", fontsize=7.8)

    fig.suptitle(
        f"Spor N43 P6 & 600-Stjerne Syntese — {cal['trials_total']} kalibreringsforsøg & skærpede All-Sky-grænser",
        fontweight="bold",
        color="#1B2631",
    )
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    fsum = json.loads((RES / "N43_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((RES / "N43_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    npz = np.load(RES / "n43_forensic_arrays.npz")

    peer_rows = load_csv(RES / "N43_SESSION_PEERS.csv")
    wb_rows = load_csv(RES / "N43_WIDEBAND_LOOKALIKES.csv")
    spot_rows = load_csv(RES / "N43_HARMONIC_SPOTS.csv")
    mid_rows = load_csv(RES / "N43_MIDRES_1S_FORENSICS.csv")
    sc_rows = load_csv(RES / "N43_HORIZONS_SPACECRAFT.csv")
    cal_rows = load_csv(RES / "N43_CALIBRATION_BENCHMARK.csv")

    plot_01_dynamic_spectra(fsum, npz, FIG / "fig01_n43_dynamic_spectra_3triggers.png")
    plot_02_p1_peers(fsum, peer_rows, FIG / "fig02_n43_p1_session_contemp_peers.png")
    plot_03_p2_subms(fsum, npz, FIG / "fig03_n43_p2_subms_349us_time_fft.png")
    plot_04_p3_wideband(fsum, wb_rows, spot_rows, npz, FIG / "fig04_n43_p3_wideband_23mhz_lookalikes.png")
    plot_05_p4_p5(fsum, mid_rows, sc_rows, FIG / "fig05_n43_p4_ncc_p5_midres_horizons.png")
    plot_06_calibration_bounds(fsum, s3, cal_rows, FIG / "fig06_n43_p6_calibration_600star_bounds.png")
    print("[PLOT DONE] Generated 6 figures in", FIG, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
