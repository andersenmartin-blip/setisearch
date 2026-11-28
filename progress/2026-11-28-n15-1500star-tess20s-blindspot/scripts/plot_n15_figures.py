#!/usr/bin/env python3
"""Generate all 6 publication-quality 300-DPI figures for Spor N15."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS7 = ROOT / "analysis_workspace/work_n7_20261127_tess_milky_way_megastructures/results"
WS13 = ROOT / "analysis_workspace/work_n13_20261128_scaled_waterhole_plasma_dechirp_comb/results"
WS14 = ROOT / "analysis_workspace/work_n14_20261128_300star_harps_transient_comb/results"
WS15 = ROOT / "analysis_workspace/work_n15_20261128_1500star_tess20s_blindspot"
RES = WS15 / "results"
FIG = WS15 / "figures"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "figure.titlesize": 12.0,
    "figure.titleweight": "bold",
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    stars = load_csv(RES / "N15_STAR_SUMMARY.csv")
    vetted = load_csv(RES / "N15_CANDIDATES_VETTED.csv")
    s15 = json.loads((RES / "N15_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    v15 = json.loads((RES / "N15_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    s7v = json.loads((WS7 / "N7_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    s13 = json.loads((WS13 / "N13_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s14 = json.loads((WS14 / "N14_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    npz = np.load(RES / "n15_cutouts.npz", allow_pickle=True)

    # ------------------------------------------------------------------
    # Fig 1: H-R Diagram & Photometric Noise Census of 1,500 20s Stars
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), gridspec_kw={"width_ratios": [1.25, 1.0]})

    teff = np.array([float(r["teff"]) for r in stars])
    rad = np.array([float(r["rad_rsun"]) for r in stars])
    f40 = np.array([float(r["flash_10sig_40s_ppm"]) for r in stars])
    trig_flag = np.array([int(r["triggered"]) == 1 for r in stars])

    sc = ax1.scatter(teff[~trig_flag], rad[~trig_flag], c=np.log10(np.clip(f40[~trig_flag], 100.0, 2e5)),
                     cmap="viridis_r", s=16, alpha=0.75, edgecolors="none", label="Clean 20s Stars (1,480)")
    ax1.scatter(teff[trig_flag], rad[trig_flag], s=58, marker="*", color="#dc2626", edgecolors="black",
                linewidths=0.6, zorder=5, label="Stage 2 Triggers (20 -> 0 ETI)")
    cbar = fig.colorbar(sc, ax=ax1, pad=0.02)
    cbar.set_label("$\\log_{10}$($10\\sigma$ 40s Flash Limit [ppm])")
    ax1.set_xlim(13000, 2600)
    ax1.set_yscale("log")
    ax1.set_ylim(0.1, 30.0)
    ax1.set_xlabel("Effective Temperature $T_{\\mathrm{eff}}$ [K]")
    ax1.set_ylabel("Stellar Radius [$R_\\odot$]")
    ax1.set_title("1,500 Milky Way TESS 20-Second Targets Across the H-R Diagram")
    ax1.legend(loc="lower left", frameon=True)

    # Right panel: Sector coverage & 40s 10-sigma sensitivity distribution
    secs = sorted({int(r["sector"]) for r in stars})
    sec_cnts = [sum(1 for r in stars if int(r["sector"]) == sc_i) for sc_i in secs]
    bars = ax2.bar([f"Sec {s}" for s in secs], sec_cnts, color="#0284c7", alpha=0.88)
    for b in bars:
        h = b.get_height()
        ax2.text(b.get_x() + b.get_width() / 2, h + 4, f"{int(h)}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax2.set_ylim(0, max(sec_cnts) * 1.62)
    ax2.set_ylabel("Clean Stars Analyzed")
    ax2.set_title(f"Sector Coverage ({len(stars):,} Stars, {s15['total_valid_20s_cadences']/1e6:.2f}M Pts)")
    txt_box = (f"Unified TESS Milky Way Census:\n"
               f"  N7 (2-min): 558 stars / 8.64M pts\n"
               f"  N15 (20s): 1,500 stars / 139.22M pts\n"
               f"  Combined: 2,058 stars / 147.86M pts\n"
               f"  Median 20s MAD: {s15['median_sigma_mad_ppm']:.1f} ppm\n"
               f"  Median 10$\\sigma$ 40s flash: {s15['median_flash_10sig_40s_ppm']:.0f} ppm")
    ax2.text(0.97, 0.96, txt_box, transform=ax2.transAxes, ha="right", va="top", fontsize=8.0,
             bbox=dict(boxstyle="round,pad=0.45", facecolor="#f8fafc", edgecolor="#cbd5e1"))

    fig.suptitle("Spor N15: 1,500 New NASA TESS 20-Second Stars (139.22M Measurements, 20.81 GiB in RAM)")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG / "figN15_01_1500star_hr_and_cadence_census.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 2: 1,400-Trial Head-to-Head Benchmark (20s vs Classical 2-min)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), gridspec_kw={"width_ratios": [1.22, 1.0]})

    inj = s15["injections"]["per_morphology"]
    cats = [
        ("F1_SUBMINUTE_LASER", "F1 Sub-Min\nLaser (400)"),
        ("F2_SUPER_NYQUIST_PULSE_TRAIN", "F2 Pulse\nTrain* (400)"),
        ("F3_ASYMMETRIC_OCCULTER", "F3 Asym.\nOcculter (200)"),
        ("FRED_STELLAR_FLARE", "FRED Flare\nFPR (200)"),
        ("CR_1PX", "1-Frame CR\nFPR (100)"),
        ("PURE_SINUSOID", "Sinusoid\nFPR (100)"),
    ]
    n15_r = [inj[k]["n15_rate"] * 100.0 for k, _ in cats]
    cls_r = [inj[k]["classical_2min_rate"] * 100.0 for k, _ in cats]
    xb = np.arange(len(cats))
    w = 0.36
    b1 = ax1.bar(xb - w / 2, n15_r, width=w, color=["#0d9488", "#0d9488", "#0d9488", "#64748b", "#64748b", "#64748b"], label="N15 20s Detector (F1/F2/F3)")
    b2 = ax1.bar(xb + w / 2, cls_r, width=w, color="#dc2626", alpha=0.80, label="Classical 2-Min Baseline")
    for idx_b, rect in enumerate(b1):
        h = rect.get_height()
        ax1.text(rect.get_x() + rect.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    for idx_b, rect in enumerate(b2):
        h = rect.get_height()
        lbl = f"{h:.1f}%" + ("*" if idx_b == 1 else "")
        ax1.text(rect.get_x() + rect.get_width() / 2, h + 1.8, lbl, ha="center", va="bottom", fontsize=7.6, color="#991b1b", fontweight="bold")
    ax1.set_xticks(xb)
    ax1.set_xticklabels([c[1] for c in cats], fontsize=8.0)
    ax1.set_ylabel("Trigger Rate [%]")
    ax1.set_ylim(0, 134)
    ax1.set_title("1,400-Trial Stress Test: Completeness vs Artifact FPR")
    ax1.legend(loc="upper center", ncol=2, frameon=True)
    ax1.text(0.02, -0.17, "*2-min F2 triggers only via unresolvable Nyquist fold-down aliasing, indistinguishable from its 89% pure-sinusoid FPR.",
             transform=ax1.transAxes, fontsize=7.4, color="#475569")

    # Right panel: Cutout waveforms from n15_cutouts.npz
    z_f1 = np.asarray(npz["BENCH_F1_ZPDC"], dtype=np.float64)
    z_f1_2m = np.asarray(npz["BENCH_F1_Z2M"], dtype=np.float64)
    z_fred = np.asarray(npz["BENCH_FRED_ZPDC"], dtype=np.float64)
    t_f1 = (np.arange(z_f1.size) - 30) * (20.0 / 60.0)
    t_2m = np.linspace(-7.0, 15.0, z_f1_2m.size)
    t_fr = (np.arange(z_fred.size) - 15) * (20.0 / 60.0)
    ax2.plot(t_fr, z_fred, color="#f59e0b", lw=1.6, ls="--", label="FRED Flare (Vetoed by Tail Ratio)")
    ax2.plot(t_f1, z_f1, color="#0d9488", lw=2.0, label="F1 Sub-Minute Laser (20s Cadence)")
    ax2.step(t_2m, z_f1_2m, where="mid", color="#dc2626", lw=1.8, alpha=0.85, label="Same Laser Smeared in 2-Min Binning")
    ax2.set_xlim(-5.0, 12.0)
    ax2.set_xlabel("Time Relative to Peak [minutes]")
    ax2.set_ylabel("Normalized Flux Residual [$\\sigma$]")
    ax2.set_title("Sub-Min Laser vs FRED Flare vs 2-Min Bin")
    ax2.legend(loc="upper right", frameon=True, fontsize=7.8)

    fig.suptitle("Spor N15 Benchmark: 81.0% Sub-Minute Laser Recovery at 0.00% CR/Sinusoid & 0.50% Flare FPR")
    fig.tight_layout(rect=[0, 0.03, 1, 0.94])
    fig.savefig(FIG / "figN15_02_head_to_head_20s_vs_2min_benchmark.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 3: Super-Nyquist (>360 c/d) Pulse Train Showcase
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2))
    seg20 = np.asarray(npz["BENCH_F2_SEG20S"], dtype=np.float64)
    t_seg = np.arange(seg20.size) * (20.0 / 60.0)
    ax1.plot(t_seg, seg20, color="#0284c7", lw=1.3, label="20s Detrended Flux")
    ax1.axhline(3.0, color="#dc2626", ls=":", lw=1.1, label="$+3\\sigma$ Single-Pulse Guide")
    ax1.set_xlabel("Time Segment [minutes]")
    ax1.set_ylabel("Significance [$\\sigma$]")
    ax1.set_title("Injected Super-Nyquist Pulse Train (20s Time Series)")
    ax1.legend(loc="upper right", frameon=True)

    fr = np.asarray(npz["BENCH_F2_FREQ"], dtype=np.float64)
    zh = np.asarray(npz["BENCH_F2_ZHARM"], dtype=np.float64)
    f0_inj = float(npz["BENCH_F2_F0"][0])
    # Downsample slightly for crisp plotting while preserving peak exact
    step = 4
    pk_i = int(np.argmax(zh))
    ax2.plot(fr[::step], zh[::step], color="#1e293b", lw=0.8, alpha=0.85, label="Harmonic-Summed Spectrum $Z_{\\mathrm{harm}}$")
    ax2.scatter([fr[pk_i]], [zh[pk_i]], color="#0d9488", s=60, zorder=5, label=f"Recovered Peak $f_0 = {fr[pk_i]:.2f}$ c/d ($Z={zh[pk_i]:.0f}$)")
    ax2.axvline(360.0, color="#dc2626", ls="--", lw=1.3, label="2-Min Nyquist Wall (360 c/d)")
    ax2.annotate(f"True $f_0={f0_inj:.1f}$ c/d\n($P={86400/f0_inj:.1f}$ s)", xy=(fr[pk_i], zh[pk_i]),
                 xytext=(min(1450, fr[pk_i] + 140), zh[pk_i] * 0.78),
                 arrowprops=dict(arrowstyle="->", color="#0d9488", lw=1.1), fontsize=8.3, fontweight="bold", color="#0f766e")
    ax2.set_xlim(340, 1720)
    ax2.set_xlabel("Fundamental Frequency $f_0$ [cycles/day]")
    ax2.set_ylabel("Harmonic-Summed Significance $Z_{\\mathrm{harm}}$")
    ax2.set_title("Super-Nyquist Optical Pulse-Train Harmonic Transform (370–1,700 c/d)")
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle("Channel F2 Super-Nyquist Probe: Breaking the 360 c/d TESS 2-Minute Nyquist Barrier")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG / "figN15_03_super_nyquist_pulse_train_showcase.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 4: Real-Trigger Diagnostics & Stage 3 Forensic Resolution
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.5), gridspec_kw={"width_ratios": [1.1, 1.15]})

    dmom = np.array([float(r["d_mom_px"]) for r in vetted])
    tail = np.array([float(r["tail_gt2_15m"]) for r in vetted])
    vcol = {
        "SUBMINUTE_STELLAR_FLARE_TAIL_OR_ACTIVE_HOST": ("#f59e0b", "M-Dwarf Flare / Active Host"),
        "TESS_ARGABRIGHTENING_OR_IMPULSIVE_OUTLIER_BIT64_1024": ("#dc2626", "TESS Bit 64/1024 Quality"),
        "SCATTERED_LIGHT_OR_FULL_APERTURE_GLINT": ("#7c3aed", "Background / Full-Aperture Glint"),
        "OFFCENTER_APERTURE_GLINT_OR_MOVING_SOURCE_CENTROID": ("#2563eb", "Off-Center Centroid Glint"),
        "KNOWN_ECLIPSING_BINARY": ("#059669", "Known Eclipsing Binary (EB*)"),
        "ISOLATED_NONREPEATING_2FRAME_COSMIC_OR_SOLAR_SYSTEM_CROSSING": ("#64748b", "Isolated 2-Frame CR / Crossing"),
        "ORBIT_DOWNLINK_GAP_THERMAL_RAMP": ("#0f172a", "F3 Orbit-Gap Thermal Ramp"),
    }
    for vr, (col, lbl) in vcol.items():
        m = np.array([r["veto_reason"] == vr for r in vetted])
        if np.any(m):
            ax1.scatter(dmom[m], tail[m], s=58, color=col, edgecolors="white", linewidths=0.5, label=f"{lbl} ({int(np.sum(m))})", zorder=4)
    ax1.axvline(0.025, color="#2563eb", ls="--", lw=1.1, label="Centroid Jump Gate (0.025 px)")
    ax1.axhline(1.5, color="#f59e0b", ls=":", lw=1.1, label="Extended +15m Tail Gate")
    ax1.annotate("TIC 308454245 (+295$\\sigma$)\nFull-Aperture Glint\n($\\Sigma Z_{\\mathrm{bkg}}=8.4$, Bit 1024)",
                 xy=(0.0049, 0.0), xytext=(0.000, 2.5),
                 arrowprops=dict(arrowstyle="->", color="#7c3aed", lw=1.0), fontsize=7.6, color="#5b21b6", fontweight="bold")
    ax1.set_xlim(-0.002, 0.045)
    ax1.set_ylim(-0.4, 9.8)
    ax1.set_xlabel("Peak Aperture Centroid Shift $\\Delta r_{\\mathrm{MOM}}$ [pixels]")
    ax1.set_ylabel("Extended +1..+15 min Tail Excess ($\\Sigma Z > 2$)")
    ax1.set_title("Stage 3 Diagnostic Plane Across All 20 Stage 2 Triggers")
    ax1.legend(loc="upper left", ncol=2, fontsize=6.8, frameon=True)

    vmap = v15["veto_breakdown"]
    pretty = {
        "TESS_ARGABRIGHTENING_OR_IMPULSIVE_OUTLIER_BIT64_1024": "TESS Bit 64/1024 (Argabright/Outlier)",
        "SUBMINUTE_STELLAR_FLARE_TAIL_OR_ACTIVE_HOST": "Sub-Min Flare / Active Star (SIMBAD)",
        "OFFCENTER_APERTURE_GLINT_OR_MOVING_SOURCE_CENTROID": "Off-Center Centroid Glint (>=0.025 px)",
        "SCATTERED_LIGHT_OR_FULL_APERTURE_GLINT": "Scattered Light / Full-Aperture Glint",
        "ISOLATED_NONREPEATING_2FRAME_COSMIC_OR_SOLAR_SYSTEM_CROSSING": "Isolated 2-Frame CR / Crossing",
        "KNOWN_ECLIPSING_BINARY": "Known Eclipsing Binary (SIMBAD EB*)",
        "ORBIT_DOWNLINK_GAP_THERMAL_RAMP": "F3 Orbit-Gap Thermal Ramp (5.15h)",
    }
    items = sorted(vmap.items(), key=lambda kv: kv[1])
    lbls = [pretty.get(k, k) for k, _ in items] + ["Verified ETI Candidates"]
    cnts = [v for _, v in items] + [0]
    y_p = np.arange(len(lbls))
    ax2.barh(y_p, cnts, color=["#0284c7" if c > 0 else "#dc2626" for c in cnts], alpha=0.88)
    for yi, cv in enumerate(cnts):
        ax2.text(cv + 0.15, yi, f"{cv}", va="center", ha="left", fontsize=8.8, fontweight="bold", color=("#991b1b" if cv == 0 else "#0f172a"))
    ax2.set_yticks(y_p)
    ax2.set_yticklabels(lbls, fontsize=8.1)
    ax2.set_xlim(0, max(cnts) + 1.5)
    ax2.set_xlabel("Trigger Count Vetted")
    ax2.set_title("Stage 3 Forensic Resolution (20 Triggers -> 0 Verified ETI)")

    fig.suptitle("Spor N15 Stage 3 Vetting: 139.22M Cadences -> 20 Triggers -> 10 Sec-2 Checks -> 0 ETI")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG / "figN15_04_subminute_flare_vs_laser_and_stage3.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 5: Bayesian f_95 Scaling (N7 558 -> N15 1,500 -> Unified 2,058)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.2))
    stages = [
        ("Spor N7 Only\n(558 MW Stars)", s7v["bayesian_limits_pure_milky_way_zero_eti"]["all_pure_mw_master_raw"]["jeffreys_f95_pct"],
         s7v["bayesian_limits_pure_milky_way_zero_eti"]["all_pure_mw_master_eff"]["jeffreys_f95_pct"],
         s7v["bayesian_limits_pure_milky_way_zero_eti"]["all_pure_mw_master_eff"]["uniform_f95_pct"]),
        ("Spor N15 New Only\n(1,500 20s Stars)", s15["provisional_zero_eti_bayesian_bounds"]["n15_1500stars_raw"]["jeffreys_f95_pct"],
         s15["provisional_zero_eti_bayesian_bounds"]["n15_1500stars_eff"]["jeffreys_f95_pct"],
         s15["provisional_zero_eti_bayesian_bounds"]["n15_1500stars_eff"]["uniform_f95_pct"]),
        ("Unified TESS MW\n(2,058 Stars)", s15["provisional_zero_eti_bayesian_bounds"]["unified_2058_tess_raw"]["jeffreys_f95_pct"],
         s15["provisional_zero_eti_bayesian_bounds"]["unified_2058_tess_eff"]["jeffreys_f95_pct"],
         s15["provisional_zero_eti_bayesian_bounds"]["unified_2058_tess_eff"]["uniform_f95_pct"]),
    ]
    xs = np.arange(len(stages))
    w5 = 0.25
    b_jr = ax1.bar(xs - w5, [x[1] for x in stages], width=w5, color="#0d9488", label="Jeffreys $f_{95}$ (Raw $N$)")
    b_je = ax1.bar(xs, [x[2] for x in stages], width=w5, color="#2563eb", label="Jeffreys $f_{95}$ ($N_{\\mathrm{eff}}$)")
    b_ue = ax1.bar(xs + w5, [x[3] for x in stages], width=w5, color="#64748b", alpha=0.80, label="Uniform $f_{95}$ ($N_{\\mathrm{eff}}$)")
    for i_r, rect in enumerate(list(b_jr) + list(b_je) + list(b_ue)):
        h = rect.get_height()
        off = 0.025 if i_r in (3, 4, 5) else 0.01
        ax1.text(rect.get_x() + rect.get_width() / 2, h + off, f"{h:.4f}%", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax1.axhline(0.20, color="#dc2626", ls="--", lw=1.2, label="0.20% Sub-Fifth-Percent Line")
    ax1.set_xticks(xs)
    ax1.set_xticklabels([x[0] for x in stages])
    ax1.set_ylabel("95% Upper Limit $f_{95}$ [%]")
    ax1.set_ylim(0, 0.95)
    ax1.set_title("Star-Level TESS Photometric SETI Scaling (0.0933% Raw / 0.1811% Eff.)")
    ax1.legend(loc="upper right", frameon=True)

    # Right panel: Per-star-day & cadence exposure bounds
    d_lbls = ["N7 (15,184 d)", "N15 (37,242 d)", "Unified (52,425 d)"]
    dj = [100 * 1.9207 / (15183.78 + 0.5), 100 * 1.9207 / (37241.6 + 0.5), s15["provisional_zero_eti_bayesian_bounds"]["per_star_day_unified"]["jeffreys_f95_pct"]]
    du = [100 * 2.9957 / (15183.78 + 1.0), 100 * 2.9957 / (37241.6 + 1.0), s15["provisional_zero_eti_bayesian_bounds"]["per_star_day_unified"]["uniform_f95_pct"]]
    xd = np.arange(3)
    b_dj = ax2.bar(xd - 0.18, dj, width=0.35, color="#0d9488", label="Jeffreys $f_{95}$ per Star-Day")
    b_du = ax2.bar(xd + 0.18, du, width=0.35, color="#475569", alpha=0.80, label="Uniform $f_{95}$ per Star-Day")
    for rect in list(b_dj) + list(b_du):
        h = rect.get_height()
        ax2.text(rect.get_x() + rect.get_width() / 2, h + 0.0004, f"{h:.5f}%", ha="center", va="bottom", fontsize=7.4, fontweight="bold")
    ax2.set_xticks(xd)
    ax2.set_xticklabels(d_lbls)
    ax2.set_ylabel("Duty-Cycle Upper Limit per Star-Day [%]")
    ax2.set_ylim(0, max(du) * 1.25)
    ax2.set_title("Daily Duty-Cycle Across 52,425.38 Star-Days")
    ax2.legend(loc="upper right", frameon=True)

    fig.suptitle("Unified 2,058-Star TESS Milky Way Census Breaks Below 0.10% Raw / 0.1811% Effective")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG / "figN15_05_bayesian_f95_scaling_2058_tess.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Fig 6: Strictly Milky Way Blind-Spot Heptalogy (Spor N7–N15)
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(13.2, 5.5))
    tracks = [
        ("N7: TESS 2-min SPOC\n(558 MW Stars)", 558, "f95=0.35% raw / 0.51% eff | 8.64M cadences -> 0 ETI", "#0284c7"),
        ("N8: GC + ATNF Pulsars\n(2,501 Pulsars + 222 Bulge)", 2501, "f95=0.077% / 0.080% eff | 0.86% Bulge gamma -> 0 ETI", "#7c3aed"),
        ("N9: Gaia DR3 + HGCA/PMa\n(996 Stars + Gaia BH1)", 996, "f95=0.193% / 0.220% eff | Dark >=1.4 M_sun -> 0 ETI", "#9333ea"),
        ("N10: Raw BL GBT ABACAD\n(6 <5 pc M-Dwarfs)", 6, "90.3% vs 0.0% classical | 136 triggers vetted -> 0 ETI", "#ea580c"),
        ("N11A+N13: Water-Hole 2.8 Hz\n(33 Stars, 198 H5 Scans)", 33, f"96.42% v2 | f95={s13['provisional_zero_eti_bayesian_bounds']['unified_33stars_eff']['jeffreys_f95_pct']:.2f}% eff -> 0 ETI", "#d97706"),
        ("N11B+N12+N14: ESO HARPS\n(300 Hosts / 508 Planets)", 300, f"92.75% T1 & 88.75% T2 | f95={s14['provisional_zero_eti_bayesian_bounds']['unified_300stars_eff']['jeffreys_f95_pct']:.4f}% eff -> 0 ETI", "#0d9488"),
        ("N15: TESS 20-sec Ultra-Fast\n(1,500 New / 2,058 Unified)", 1500, f"81.0% sub-min F1 | Unified 2,058 f95={s15['provisional_zero_eti_bayesian_bounds']['unified_2058_tess_eff']['jeffreys_f95_pct']:.4f}% -> 0 ETI", "#0369a1"),
    ]
    yt = np.arange(len(tracks))
    vals = [t[1] for t in tracks]
    cols = [t[3] for t in tracks]
    ax.barh(yt, vals, color=cols, alpha=0.90, height=0.62)
    ax.set_xscale("log")
    for idx_t, (name, val, note, col) in enumerate(tracks):
        ax.text(val * 1.18, idx_t, note, va="center", ha="left", fontsize=8.1, fontweight="bold", color="#0f172a")
    ax.set_yticks(yt)
    ax.set_yticklabels([t[0] for t in tracks], fontsize=8.5)
    ax.set_xlim(3.0, 4.0e5)
    ax.set_xlabel("Milky Way Targets Analyzed (Log Scale)")
    ax.set_title("Seven Strictly Milky Way Blind-Spot Tracks (Spor N7–N15): 0 Verified ETI Across All Regimes")
    fig.tight_layout()
    fig.savefig(FIG / "figN15_06_milky_way_blindspot_heptalogy.png", dpi=300)
    plt.close(fig)

    print("Generated 6 figures in", FIG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
