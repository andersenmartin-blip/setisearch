#!/usr/bin/env python3
"""
build_n59_preprint_and_arxiv.py — Spor N59 Publication Preprint & arXiv Builder.

Reads N59_SYNTHESIS_SUMMARY.json, N59_STAGE3_SUMMARY.json, and N59_CAMPAIGN_LINEAGE_37.csv
verbatim and emits:
  1. publication/ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.tex
  2. publication/ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.pdf (via headless Chromium)
  3. publication/arxiv_submission_andersen2026_radio_dual_regime_n59.tar.gz

Zero temporary HTML files are left inside the workspace.
"""
from __future__ import annotations

import base64
import csv
import html
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

WS59 = Path(
    "/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/"
    "work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
)
RES = WS59 / "results"
FIG = WS59 / "figures"
PUB = WS59 / "publication"

TEX_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.tex"
PDF_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.pdf"
ARXIV_NAME = "arxiv_submission_andersen2026_radio_dual_regime_n59.tar.gz"

FIGURES = [
    (
        "fig01_n59_allsky_dual_regime_1000x1000_map.png",
        "All-sky Mollweide equatorial projection of the 1,307 unique stars surveyed across Spor N11A–N58. Dual-regime stars observed at both fine-channel (2.794 Hz) and sub-millisecond (349.5 μs) resolution (N = 693) are shown alongside fine-channel-only (N = 307) and sub-ms-only (N = 307) stars, spanning Green Bank Telescope (GBT, northern/equatorial) and Parkes/Murriyang (southern) pointings.",
        "All-sky Dual-Regime 1,000 + 1,000 target distribution",
    ),
    (
        "fig02_n59_campaign_growth_and_k0_trajectory.png",
        "Cumulative sample growth across 16 fine-channel surveys (N11A–N54, reaching 1,000 unique stars) and 13 sub-millisecond surveys (N23–N57, reaching 1,000 unique stars), paired with the corresponding evolution of the 95% credible Bayesian Jeffreys transmitter-rate upper limit f_95 down to 0.19901% (Fine), 0.19746% (Sub-ms), and 0.15171% (Union, N = 1,307) at k = 0 unresolved candidates.",
        "Campaign growth and Bayesian f_95 trajectory",
    ),
    (
        "fig03_n59_blindspot_benchmark_and_forensic_ledger.png",
        "End-to-end signal-recovery completeness across all 37 campaigns from 56,600 injection-recovery trials (30,600 fine-channel at 95.236% weighted mean recall; 26,000 sub-ms at 97.288% weighted mean recall) contrasted with 0.00% null false-positive rate and the classical 1-bin baseline, alongside the forensic resolution ledger closing 158/158 Stage 2 triggers (81 fine + 77 sub-ms) to k = 0.",
        "Blind-spot injection benchmarks and forensic ledger",
    ),
    (
        "fig04_n59_eirp_and_pulse_energy_rate_limits.png",
        "Bayesian 95% Jeffreys and Uniform transmitter-rate upper limits as a function of minimum detectable isotropic narrowband/information-bearing EIRP (fine-channel, median 458.5 GW, minimum 2.81 GW) and isotropic single-pulse energy E_iso (sub-ms, median 2.75 × 10^15 J, minimum 8.70 TJ), compared against published radio-SETI benchmarks (Enriquez et al. 2017; Price et al. 2020; Margot et al. 2021; Gajjar et al. 2021; Ma et al. 2023).",
        "EIRP and pulse-energy transmitter-rate constraints",
    ),
    (
        "fig05_n59_four_band_and_exoplanet_symmetry.png",
        "Cohort-level symmetry between the fine-channel (1,000 stars, N11A–N54) and sub-millisecond (1,000 stars, N23–N58) surveys across all four GBT receiver bands (L, S, C, X — all eight single-band f_95 limits strictly below 1.00%!), Parkes South, C+X combined cohorts, and confirmed exoplanet hosts (340 fine at 0.58008%, 576 sub-ms at 0.34282%, 588 union at 0.33683%).",
        "Four-band GBT and exoplanet-host symmetry",
    ),
    (
        "fig06_n59_distance_shell_and_dual_regime_venn.png",
        "Overlap geometry between the fine-channel and sub-ms 1,000-star surveys (692 exact name matches + 1 coordinate match, TIC332064670 = HIP43587 at 0.87″, yielding 693 dual-regime stars and 1,307 deduplicated unique stars) and cumulative distance-shell Jeffreys 95% upper limits from ≤10 pc (132 union stars, 1.48949%) through ≤25 pc (660 stars, 0.30016%), ≤50 pc (945 stars, 0.20975%), and ≤100 pc (1,081 stars, 0.18340%).",
        "Dual-regime overlap and distance-shell constraints",
    ),
]


def fmt_int(x: int) -> str:
    return f"{int(x):,}"


def tex_esc(s: str) -> str:
    return (
        str(s)
        .replace("\\", r"\textbackslash{}")
        .replace("_", r"\_")
        .replace("%", r"\%")
        .replace("&", r"\&")
        .replace("#", r"\#")
        .replace("μ", r"$\mu$")
        .replace("″", r"$''$")
        .replace("≤", r"$\leq$")
        .replace("≥", r"$\geq$")
        .replace("×", r"$\times$")
        .replace("–", "--")
        .replace("−", "-")
        .replace("σ", r"$\sigma$")
    )


def build_latex(syn: dict, stg3: dict, lineage: list[dict]) -> str:
    co = syn["cohorts"]
    fs = syn["fine_stats"]
    ss = syn["subms_stats"]
    um = syn["union_meta"]

    lineage_rows = []
    for r in lineage:
        raw_px_str = (
            f"{float(r['raw_pixels'])/1e9:.2f}\\,B"
            if int(float(r["raw_pixels"])) > 0
            else "--"
        )
        bw_str = (
            f"{float(r['bw_clean_mhz']):.2f}"
            if float(r["bw_clean_mhz"]) > 0
            else "--"
        )
        blk_str = (
            f"{int(float(r['blocks_clean'])):,}"
            if int(float(r["blocks_clean"])) > 0
            else "--"
        )
        rec_str = (
            f"{float(r['bench_recall_pct']):.2f}\\%"
            if float(r["bench_recall_pct"]) > 0
            else "--"
        )
        tr_str = (
            f"{int(float(r['bench_trials'])):,}"
            if int(float(r["bench_trials"])) > 0
            else "--"
        )
        lineage_rows.append(
            f"{tex_esc(r['campaign'])} & {tex_esc(r['regime'].replace('_',' '))} & "
            f"{int(float(r['n_unique_stars']))} & {int(float(r['n_cadences']))} & "
            f"{int(float(r['n_scans']))} & {blk_str} & {bw_str} & {raw_px_str} & "
            f"{int(float(r['stage2_triggers']))} & {int(float(r['unresolved_eti']))} & "
            f"{tr_str} & {rec_str} \\\\"
        )

    key_cohorts = [
        ("UNION_ALLSKY_UNIQUE_RAW", "Union All-Sky Unique (Raw)"),
        ("UNION_ALLSKY_UNIQUE_EFF", "Union All-Sky Unique (Eff.)"),
        ("FINE_1000_RAW", "Fine-Channel 1,000 (Raw)"),
        ("FINE_1000_EFF", "Fine-Channel 1,000 (Eff.)"),
        ("SUBMS_1000_RAW", "Sub-Millisecond 1,000 (Raw)"),
        ("SUBMS_1000_EFF", "Sub-Millisecond 1,000 (Eff.)"),
        ("DUAL_REGIME_INTERSECTION_EFF", "Dual-Regime Intersection (Eff.)"),
        ("UNION_EXOPLANET_HOSTS_EFF", "Union Exoplanet Hosts (Eff.)"),
        ("DUAL_REGIME_EXOPLANET_HOSTS_EFF", "Dual-Regime Exoplanet Hosts (Eff.)"),
        ("FINE_EXO_340_EFF", "Fine-Channel Exoplanet Hosts"),
        ("SUBMS_EXO_576_EFF", "Sub-ms Exoplanet Hosts"),
        ("FINE_CX_432_EFF", "Fine-Channel GBT C+X"),
        ("SUBMS_CX_454_EFF", "Sub-ms GBT C+X"),
        ("FINE_LBAND_EFF", "Fine-Channel GBT L-band"),
        ("FINE_SBAND_EFF", "Fine-Channel GBT S-band"),
        ("FINE_CBAND_EFF", "Fine-Channel GBT C-band"),
        ("FINE_XBAND_EFF", "Fine-Channel GBT X-band"),
        ("SUBMS_LBAND_EFF", "Sub-ms GBT L-band"),
        ("SUBMS_SBAND_EFF", "Sub-ms GBT S-band"),
        ("SUBMS_CBAND_EFF", "Sub-ms GBT C-band"),
        ("SUBMS_XBAND_EFF", "Sub-ms GBT X-band"),
        ("FINE_NORTH_GBT_EFF", "Fine-Channel North (GBT)"),
        ("SUBMS_NORTH_GBT_EFF", "Sub-ms North (GBT)"),
        ("FINE_SOUTH_PARKES_EFF", "Fine-Channel South (Parkes)"),
        ("SUBMS_SOUTH_PARKES_EFF", "Sub-ms South (Parkes)"),
        ("SUBMS_CLEAN_RFI_LE80_EFF", "Sub-ms Clean RFI $\\leq 80\\%$"),
        ("UNION_LE_10PC_EFF", "Union $\\leq 10$ pc"),
        ("UNION_LE_25PC_EFF", "Union $\\leq 25$ pc"),
        ("UNION_LE_50PC_EFF", "Union $\\leq 50$ pc"),
        ("UNION_LE_100PC_EFF", "Union $\\leq 100$ pc"),
    ]
    cohort_rows = []
    for k, label in key_cohorts:
        c = co[k]
        cohort_rows.append(
            f"{label} & {c['n_raw']:,} & {c['n_eff']:.2f} & {c['k_unresolved']} & "
            f"{c['jeffreys_f95_pct']:.5f}\\% & {c['uniform_f95_pct']:.5f}\\% \\\\"
        )

    lit_rows = []
    for lb in syn["literature_benchmarks"]:
        eirp_str = f"{lb['ref_eirp_w']:.2e}"
        lit_rows.append(
            f"{tex_esc(lb['survey'])} & {lb['n_stars']:,} & {lb['f95_pct']:.5f}\\% & "
            f"{eirp_str} & {tex_esc(lb['regime'])} \\\\"
        )

    fig_blocks = []
    for idx, (fname, cap, short_cap) in enumerate(FIGURES, 1):
        fig_blocks.append(
            f"""\\begin{{figure*}}[t]
\\centering
\\includegraphics[width=0.96\\textwidth]{{{fname}}}
\\caption[{tex_esc(short_cap)}]{{{tex_esc(cap)}}}
\\label{{fig:n59_{idx:02d}}}
\\end{{figure*}}"""
        )

    return rf"""\documentclass[twocolumn,10pt]{{article}}
\usepackage[utf8]{{inputenc}}
\usepackage[T1]{{fontenc}}
\usepackage[margin=0.72in]{{geometry}}
\usepackage{{amsmath,amssymb}}
\usepackage{{graphicx}}
\usepackage{{booktabs}}
\usepackage{{longtable}}
\usepackage{{hyperref}}
\usepackage{{natbib}}
\usepackage{{xcolor}}

\title{{\textbf{{A Symmetric $1{{,}}000 + 1{{,}}000$ Star Dual-Regime Radio Technosignature Survey Across 1.1--11.1 GHz (N11A--N58): Fine-Channel and Sub-Millisecond Blind-Spot Searches}}}}

\author{{Martin Andersen\\
University of Copenhagen (Independent Archival SETI Program)\\
\texttt{{Spor N59 Synthesis Package --- 2026 December 23}}}}

\date{{2026 December 23}}

\begin{{document}}
\maketitle

\begin{{abstract}}
We present the unified synthesis and publication release (\textbf{{Spor N59}}) of 37 prospectively blind-locked, 100\% radio-only archival technosignature campaigns (\texttt{{N11A}}--\texttt{{N58}}) executed on public Breakthrough Listen Open Data Archive observations from the Green Bank Telescope (GBT; L, S, C, and X bands) and Parkes/Murriyang Observatory (S band). Rather than restricting attention to classical narrowband drifting continuous-wave (CW) carriers, this program pairs two symmetric, beam-independent $1{{,}}000$-star surveys targeting orthogonal blind spots of standard pipelines: (i) a \textbf{{fine-channel regime}} ($\Delta\nu \approx 2.794\,$Hz; 16 surveys, \texttt{{N11A}}--\texttt{{N54}}, plus 4 deep-forensic campaigns) spanning {fs['n_unique_stars']:,} unique stars, {fs['n_cadences']:,} cadences, {fs['n_scans']:,} scans, {fs['blocks_clean_total']:,} clean blocks, and {fs['bw_clean_mhz_total']:,.2f}\,MHz of radio-quiet bandwidth sensitive to plasma-broadened pulses, curved drifts, fine frequency combs, and OOK-modulated packets (\texttt{{G1}}--\texttt{{G4}}); and (ii) a \textbf{{sub-millisecond regime}} ($\Delta t = 349.525\,\mu$s, 375\,MHz instantaneous bandwidth; 13 surveys, \texttt{{N23}}--\texttt{{N57}}, plus 4 deep-forensic campaigns) spanning {ss['n_unique_stars']:,} unique stars, {ss['n_cadences']:,} cadences, {ss['n_scans']:,} scans, and {ss['raw_pixels_total']:,} raw spectrogram pixels sensitive to broadband FFT tones, dispersed/anti-dispersed bursts, digital packets, and aperiodic PPM trains (\texttt{{P1}}--\texttt{{P4}}). Across {syn['combined_cadences_total']:,} cadences ({syn['combined_scans_total']:,} scans), {syn['combined_stage2_triggers_total']} Stage~2 triggers ({fs['stage2_triggers_total']} fine-channel, {ss['stage2_triggers_total']} sub-ms) underwent deterministic multi-pillar forensic resolution with zero forced negatives (\texttt{{zero\_forced\_negatives: true}}), yielding $k = 0$ unresolved technosignature candidates (\texttt{{external\_contacts = 0}}). Deduplication by identifier and $60''$ celestial cross-matching identifies {um['union_unique_total']:,} unique stars ({um['union_north']:,} north/GBT, {um['union_south']:,} south/Parkes, {um['union_exo_hosts']:,} confirmed exoplanet hosts) and a strict dual-regime intersection of {um['dual_regime_total']:,} stars ({um['exact_name_overlap']:,} exact name matches plus {um['coord_60arcsec_extra_matches']} coordinate match, \texttt{{TIC332064670 = HIP43587}} at $0.87''$). End-to-end injection-recovery calibration ({fs['bench_trials_total'] + ss['bench_trials_total']:,} trials total) establishes completeness-weighted mean recalls of {fs['weighted_mean_recall_pct']:.3f}\% (fine-channel) and {ss['weighted_mean_recall_pct']:.3f}\% (sub-ms) at 0.00\% null false-positive rate. Using exact Beta-binomial Jeffreys priors ($\mathrm{{Beta}}(0.5, N_{{\mathrm{{eff}}}}+0.5)$), we derive 95\% credible transmitter-rate upper limits of $f_{{95}} = {co['FINE_1000_EFF']['jeffreys_f95_pct']:.5f}\%$ (fine-channel; {co['FINE_1000_RAW']['jeffreys_f95_pct']:.5f}\% raw; median $\mathrm{{EIRP}} = {syn['fine_eirp_median_gw']:.2f}$\,GW), $f_{{95}} = {co['SUBMS_1000_EFF']['jeffreys_f95_pct']:.5f}\%$ (sub-ms; {co['SUBMS_1000_RAW']['jeffreys_f95_pct']:.5f}\% raw; median $E_{{\mathrm{{iso}}}} = {syn['subms_e_iso_median_tj']:.2f}$\,TJ), $f_{{95}} = {co['DUAL_REGIME_INTERSECTION_EFF']['jeffreys_f95_pct']:.5f}\%$ (dual-regime intersection), and $f_{{95}} = {co['UNION_ALLSKY_UNIQUE_EFF']['jeffreys_f95_pct']:.5f}\%$ ({co['UNION_ALLSKY_UNIQUE_RAW']['jeffreys_f95_pct']:.5f}\% raw) across all {um['union_unique_total']:,} deduplicated stars. Every single GBT receiver band (L, S, C, X) achieves $f_{{95}} < 1.00\%$ independently in both regimes. Five machine-readable catalogs (\texttt{{table1}}--\texttt{{table5}}) are released in CSV, FITS, and VizieR MRT formats with SHA-256 manifests and pure-stdlib verification.
\end{{abstract}}

\section{{Introduction}}
Classical radio technosignature surveys—including \citet{{enriquez2017}}, \citet{{price2020}}, \citet{{margot2021}}, and \citet{{ma2023}}—have primarily searched for narrowband, linearly drifting continuous-wave (CW) signals occupying a single frequency bin per integration time step. While exceptionally powerful for narrowband beacons, single-bin de-Doppler pipelines are nearly blind to broader, time-structured, or information-bearing waveforms: plasma-broadened pulses from interstellar scintillation or scattering \citep{{gajjar2021}}, nonlinear (parabolic/orbital) frequency drifts, multi-tooth fine frequency combs, on--off keying (OOK) packets, sub-millisecond dispersed or anti-dispersed bursts, and aperiodic pulse-position-modulated (PPM) sequences.

Spor N59 synthesizes 37 completed, prospectively blind-locked radio-SETI campaigns (\texttt{{N11A}}--\texttt{{N58}}) that systematically closed these blind spots across the 1.1--11.1\,GHz radio spectrum using exclusively public Breakthrough Listen HDF5 filterbank data streamed directly into RAM via HTTP/HTTPS byte-range requests. No optical, infrared, X-ray, gamma-ray, or neutrino data are mixed into this synthesis; it stands as a self-contained, 100\% radio-only benchmark achieving exact symmetry between $1{{,}}000$ fine-channel stars and $1{{,}}000$ sub-millisecond stars, both independently reaching $k = 0$ unresolved candidates and $f_{{95}} < 0.20\%$ (Jeffreys effective).

\section{{Survey Architecture and Observations}}
All observations derive from ABACAD 6-scan position-switched cadences obtained with the Robert C.\ Byrd Green Bank Telescope (GBT; L: 1.1--1.9\,GHz, S: 1.8--2.8\,GHz, C: 4.0--8.0\,GHz, X: 7.8--11.2\,GHz) and the Parkes/Murriyang 64\,m telescope (S: 2.6--3.4\,GHz). Candidate lists were selected to maintain strict radio-beam independence across both surveys, while retaining overlap \emph{{between}} the fine-channel and sub-ms regimes to establish dual-regime coverage.

\subsection{{Fine-Channel Regime (N11A--N54 \& Forensics N40/N41/N43/N44)}}
Sixteen survey campaigns (\texttt{{N11A, N13, N22, N25, N26, N28, N30, N31, N34, N36, N39, N42, N47, N50, N53, N54}}) analyzed high-frequency-resolution filterbank products (\texttt{{.0000.h5}} / \texttt{{\_fine.h5}}, $\Delta\nu \approx 2.794\,$Hz) in radio-quiet protected windows (HI 1420, OH 1666, DSN 2295, RAS 2695, $2\times\nu_{{\mathrm{{HI}}}}$ 2841, CH 3264, plus C- and X-band protected sub-bands). Across {fs['n_unique_stars']:,} unique stars ({fs['n_cadences']:,} cadences, {fs['n_scans']:,} scans), we processed {fs['blocks_clean_total']:,} clean spectral blocks totaling {fs['bw_clean_mhz_total']:,.2f}\,MHz of clean bandwidth. Band counts are GBT\_L: {syn['fine_bands']['GBT_L']}, GBT\_S: {syn['fine_bands']['GBT_S']}, GBT\_C: {syn['fine_bands']['GBT_C']}, GBT\_X: {syn['fine_bands']['GBT_X']}, and PARKES\_S: {syn['fine_bands']['PARKES_S']}. Four dedicated forensic campaigns (\texttt{{N40, N41, N43, N44}}) resolved persistent L/S-band anomalies, including the historic \texttt{{HIP44722}} window.

\subsection{{Sub-Millisecond Regime (N23--N57 \& Forensics N46/N49/N52/N58)}}
Thirteen survey campaigns (\texttt{{N23, N27, N29, N32, N33, N35, N37, N45, N48, N51, N55, N56, N57}}) analyzed mid-time-resolution filterbank products (\texttt{{.0001.h5}} / \texttt{{\_time.h5}}, $\Delta t = 349.525\,\mu$s, 375.0\,MHz instantaneous bandwidth per target) totaling {ss['raw_pixels_total']:,} raw spectrogram pixels across {ss['n_unique_stars']:,} unique stars ({ss['n_cadences']:,} cadences, {ss['n_scans']:,} scans). Band counts are GBT\_L: {syn['subms_bands']['GBT_L']}, GBT\_S: {syn['subms_bands']['GBT_S']}, GBT\_C: {syn['subms_bands']['GBT_C']}, GBT\_X: {syn['subms_bands']['GBT_X']}, and PARKES\_S: {syn['subms_bands']['PARKES_S']}. Four deep-forensic campaigns (\texttt{{N46, N49, N52, N58}}) resolved every surviving sub-ms candidate down to full \texttt{{.0002.h5}} fine-frequency verification and multi-pillar terrestrial RFI diagnostics.

\subsection{{Cross-Regime Deduplication and Union}}
Combining the two $1{{,}}000$-star catalogs yields {um['exact_name_overlap']:,} exact canonical identifier matches plus {um['coord_60arcsec_extra_matches']} cross-catalog astrometric match within $60''$ (\texttt{{TIC332064670 = HIP43587}}, separation $0.87''$), giving a strict \textbf{{dual-regime intersection of {um['dual_regime_total']:,} stars}} ({um['dual_regime_exo_hosts']:,} confirmed exoplanet hosts) and a \textbf{{deduplicated all-sky union of {um['union_unique_total']:,} unique stars}} ({um['fine_only']:,} fine-only, {um['subms_only']:,} sub-ms-only, {um['union_exo_hosts']:,} exoplanet hosts, {um['union_north']:,} north/GBT, {um['union_south']:,} south/Parkes).

\section{{Detection Algorithms, Blind-Spot Calibration, and Deep Forensics}}
\subsection{{Fine-Channel Blind-Spot v3 (\texttt{{G1}}--\texttt{{G4}})}}
The fine-channel pipeline evaluates four orthogonal detection channels per ABACAD cadence block: (\texttt{{G1}}) plasma-broadened pulses across 10--350\,Hz Doppler-smeared profiles; (\texttt{{G2}}) curved/parabolic orbital frequency drifts; (\texttt{{G3}}) multi-tooth fine frequency combs; and (\texttt{{G4}}) OOK/packet-modulated pulsed carriers. Across {fs['bench_trials_total']:,} real-sky injection-recovery trials, the weighted mean recall is {fs['weighted_mean_recall_pct']:.3f}\% (with individual post-\texttt{{N11A}} campaigns achieving 94.25--97.75\%, compared with $\approx 0.00\%$ for a classical 1-bin linear baseline) at 0.00\% null false-positive rate.

\subsection{{Sub-Millisecond Four-Channel Pipeline (\texttt{{P1}}--\texttt{{P4}})}}
The sub-ms pipeline searches every 375\,MHz window using four matched channels: (\texttt{{P1}}) narrow-pulse periodic FFT trains; (\texttt{{P2}}) coherently dedispersed and anti-dispersed (negative-DM) bursts; (\texttt{{P3}}) short digital packet envelopes; and (\texttt{{P4}}) aperiodic PPM pulse trains. Across {ss['bench_trials_total']:,} real-sky injection-recovery trials, the weighted mean recall is {ss['weighted_mean_recall_pct']:.3f}\% (range 96.25--98.38\%) at 0.00\% null false-positive rate and 0.00\% classical 18\,s baseline recovery.

\subsection{{Multi-Pillar Deep Radio Forensics (\texttt{{R1}}--\texttt{{R6}})}}
Under the strict \texttt{{zero\_forced\_negatives: true}} protocol, any Stage~2 trigger not objectively refuted by standard Stage~3 OFF-scan, zero-DM, or peer-veto checks is retained as \texttt{{UNRESOLVED\_ETI\_CANDIDATE}} until dedicated forensic follow-up executes. Across all 37 campaigns, {syn['combined_stage2_triggers_total']}/{syn['combined_stage2_triggers_total']} Stage~2 triggers ({fs['stage2_triggers_total']} fine + {ss['stage2_triggers_total']} sub-ms) were conclusively resolved via multi-pillar radio evidence—culminating in \textbf{{Spor N58}}, whose six-pillar suite (\texttt{{R1}}--\texttt{{R6}}; 60 time windows, 40 GBT\_L peers, 12 full \texttt{{.0002.h5}} scans, 1,000 real-sky calibration trials achieving 87.40\% ETI recall, 0.00\% false exclusion, 96.00\% RFI rejection, and 0.00\% null FPR) proved both surviving \texttt{{N57}} candidates (\texttt{{TIC199444169 / TOI-1410}}: \texttt{{R4+R5}}, \texttt{{.0002.h5}} OFF/exOFF $= 383.102\sigma$ vs.\ ON $= 234.3\sigma$, PCS raw\_off $= 8.036\sigma$; \texttt{{TIC441738827 / TOI-2084}}: \texttt{{R2+R5}}, ON DM0 $= 122.921\sigma$, OFF DM0 $= 12.408\sigma$, RFI $= 89.72\%$, PCS raw\_off $= 7.325\sigma$) to be terrestrial PCS-band interference, unlocking $k = 0$ symmetrically across both 1,000-star regimes.

\section{{Bayesian Transmitter-Rate Constraints and Sensitivity}}
For any cohort of $N$ unique stars with completeness-weighted effective sample size $N_{{\mathrm{{eff}}}} = \sum_{{i=1}}^{{N}} \bar{{C}}_i$ and $k$ unresolved candidates, the posterior over the transmitter occurrence fraction $f_{{\mathrm{{tx}}}}$ under a $\mathrm{{Beta}}(a,b)$ prior is $\mathrm{{Beta}}(k+a,\, N_{{\mathrm{{eff}}}}-k+b)$. We report exact one-sided 95\% credible upper limits $f_{{95}}$ for both the non-informative Jeffreys prior ($a = b = 0.5$) and the flat Uniform prior ($a = b = 1.0$).

Minimum detectable isotropic equivalent radiated power (EIRP) in the fine-channel survey spans {syn['fine_eirp_min_gw']:.3f}\,GW to above $10^4$\,GW (median {syn['fine_eirp_median_gw']:.3f}\,GW, 90th percentile {syn['fine_eirp_p90_gw']:,.3f}\,GW). Minimum detectable isotropic single-pulse energy $E_{{\mathrm{{iso}}}}$ in the sub-ms survey spans {syn['subms_e_iso_min_tj']:.3f}\,TJ to above $10^5$\,TJ (median {syn['subms_e_iso_median_tj']:,.3f}\,TJ, 90th percentile {syn['subms_e_iso_p90_tj']:,.3f}\,TJ).

\begin{{table*}}[t]
\centering
\caption{{Bayesian 95\% Credible Transmitter-Rate Upper Limits ($k = 0$) Across Primary Spor N59 Cohorts (Excerpt of Table~5)}}
\label{{tab:cohorts}}
\small
\begin{{tabular}}{{lrrrrr}}
\toprule
Cohort & $N_{{\mathrm{{raw}}}}$ & $N_{{\mathrm{{eff}}}}$ & $k$ & Jeffreys $f_{{95}}$ & Uniform $f_{{95}}$ \\
\midrule
{chr(10).join(cohort_rows)}
\bottomrule
\end{{tabular}}
\end{{table*}}

\begin{{table*}}[t]
\centering
\caption{{Comparison with Published Radio-SETI Benchmarks}}
\label{{tab:literature}}
\small
\begin{{tabular}}{{lrrrl}}
\toprule
Survey & $N_{{\mathrm{{stars}}}}$ & $f_{{95}}$ & Ref.\ EIRP (W) & Signal Regime \\
\midrule
{chr(10).join(lit_rows)}
\bottomrule
\end{{tabular}}
\end{{table*}}

{chr(10).join(fig_blocks)}

\section{{Discussion and Literature Context}}
At the $1{{,}}307$-star union level, our Jeffreys 95\% upper limit ($f_{{95}} = {co['UNION_ALLSKY_UNIQUE_EFF']['jeffreys_f95_pct']:.5f}\%$ effective; {co['UNION_ALLSKY_UNIQUE_RAW']['jeffreys_f95_pct']:.5f}\% raw) is competitive with the largest classical narrowband surveys (\citet{{price2020}}, $1{{,}}327$ stars, $f_{{95}} \approx 0.14\%$) while targeting fundamentally distinct non-CW, time-structured, plasma-broadened, and sub-millisecond signal morphologies with $\sim 20\times$ lower median fine-channel EIRP threshold ($\sim 4.59 \times 10^{{11}}$\,W vs.\ $10^{{13}}$\,W). Moreover, all eight single-band GBT cohorts (L, S, C, and X in both regimes) independently reach $f_{{95}} < 1.00\%$, eliminating receiver-band blind spots as an explanation for the non-detection. The southern Parkes/Murriyang hemisphere remains the primary statistical asymmetry ($111$ fine-channel stars, $1.76612\%$; $108$ sub-ms stars, $1.80513\%$), representing the highest-leverage direction for future expansion.

\section{{Data Availability and Reproducibility}}
All five machine-readable tables (\texttt{{table1}}--\texttt{{table5}}) are published in CSV, FITS binary table, and VizieR fixed-width MRT formats accompanied by \texttt{{VizieR\_ReadMe.txt}} and SHA-256 verification manifests. All 37 source campaigns are cryptographically sealed (\texttt{{METHOD\_LOCK.json}} / \texttt{{IMPLEMENTATION\_LOCK.json}}) and verified by pure-stdlib 12-gate release audits.

\section{{Complete 37-Campaign Lineage Summary}}
Table~\ref{{tab:lineage}} reproduces the full 37-campaign lineage ledger (\texttt{{table4\_campaign\_lineage\_37campaigns}}).

\onecolumn
\small
\begin{{longtable}}{{llrrrrrrrrrr}}
\caption{{Complete 37-Campaign Radio-SETI Lineage and Forensic Ledger (N11A--N58)}}\label{{tab:lineage}}\\
\toprule
Campaign & Regime & $N_*$ & Cad. & Scans & Blocks & BW (MHz) & Raw px & Trig. & $k$ & Trials & Recall \\
\midrule
\endfirsthead
\toprule
Campaign & Regime & $N_*$ & Cad. & Scans & Blocks & BW (MHz) & Raw px & Trig. & $k$ & Trials & Recall \\
\midrule
\endhead
\bottomrule
\endfoot
{chr(10).join(lineage_rows)}
\end{{longtable}}
\twocolumn

\begin{{thebibliography}}{{9}}
\bibitem[Enriquez et al.(2017)]{{enriquez2017}} Enriquez, J.~E., Siemion, A., Foster, G., et al.\ 2017, ApJ, 849, 104
\bibitem[Gajjar et al.(2021)]{{gajjar2021}} Gajjar, V., Perez, K.~I., Siemion, A.~P.~V., et al.\ 2021, AJ, 162, 33
\bibitem[Ma et al.(2023)]{{ma2023}} Ma, P.~X., Ng, C., Rizk, L., et al.\ 2023, Nature Astronomy, 7, 492
\bibitem[Margot et al.(2021)]{{margot2021}} Margot, J.-L., Pinchuk, P., Georganas, R., et al.\ 2021, AJ, 161, 55
\bibitem[Price et al.(2020)]{{price2020}} Price, D.~C., Enriquez, J.~E., Brzycki, B., et al.\ 2020, AJ, 159, 86
\end{{thebibliography}}

\end{{document}}
"""


def build_html(syn: dict, lineage: list[dict]) -> str:
    co = syn["cohorts"]
    fs = syn["fine_stats"]
    ss = syn["subms_stats"]
    um = syn["union_meta"]

    def img_data_uri(fname: str) -> str:
        raw = (FIG / fname).read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:image/png;base64,{b64}"

    key_cohorts = [
        ("UNION_ALLSKY_UNIQUE_RAW", "Union All-Sky Unique (Raw)"),
        ("UNION_ALLSKY_UNIQUE_EFF", "Union All-Sky Unique (Eff.)"),
        ("FINE_1000_RAW", "Fine-Channel 1,000 (Raw)"),
        ("FINE_1000_EFF", "Fine-Channel 1,000 (Eff.)"),
        ("SUBMS_1000_RAW", "Sub-Millisecond 1,000 (Raw)"),
        ("SUBMS_1000_EFF", "Sub-Millisecond 1,000 (Eff.)"),
        ("DUAL_REGIME_INTERSECTION_EFF", "Dual-Regime Intersection (Eff.)"),
        ("UNION_EXOPLANET_HOSTS_EFF", "Union Exoplanet Hosts (Eff.)"),
        ("DUAL_REGIME_EXOPLANET_HOSTS_EFF", "Dual-Regime Exoplanet Hosts (Eff.)"),
        ("FINE_EXO_340_EFF", "Fine-Channel Exoplanet Hosts"),
        ("SUBMS_EXO_576_EFF", "Sub-ms Exoplanet Hosts"),
        ("FINE_CX_432_EFF", "Fine-Channel GBT C+X"),
        ("SUBMS_CX_454_EFF", "Sub-ms GBT C+X"),
        ("FINE_LBAND_EFF", "Fine-Channel GBT L-band"),
        ("FINE_SBAND_EFF", "Fine-Channel GBT S-band"),
        ("FINE_CBAND_EFF", "Fine-Channel GBT C-band"),
        ("FINE_XBAND_EFF", "Fine-Channel GBT X-band"),
        ("SUBMS_LBAND_EFF", "Sub-ms GBT L-band"),
        ("SUBMS_SBAND_EFF", "Sub-ms GBT S-band"),
        ("SUBMS_CBAND_EFF", "Sub-ms GBT C-band"),
        ("SUBMS_XBAND_EFF", "Sub-ms GBT X-band"),
        ("FINE_NORTH_GBT_EFF", "Fine-Channel North (GBT)"),
        ("SUBMS_NORTH_GBT_EFF", "Sub-ms North (GBT)"),
        ("FINE_SOUTH_PARKES_EFF", "Fine-Channel South (Parkes)"),
        ("SUBMS_SOUTH_PARKES_EFF", "Sub-ms South (Parkes)"),
        ("SUBMS_CLEAN_RFI_LE80_EFF", "Sub-ms Clean RFI ≤ 80%"),
        ("UNION_LE_10PC_EFF", "Union ≤ 10 pc"),
        ("UNION_LE_25PC_EFF", "Union ≤ 25 pc"),
        ("UNION_LE_50PC_EFF", "Union ≤ 50 pc"),
        ("UNION_LE_100PC_EFF", "Union ≤ 100 pc"),
    ]
    cohort_trs = "\n".join(
        f"<tr><td>{html.escape(label)}</td><td class='num'>{co[k]['n_raw']:,}</td>"
        f"<td class='num'>{co[k]['n_eff']:.2f}</td><td class='num'>{co[k]['k_unresolved']}</td>"
        f"<td class='num'><b>{co[k]['jeffreys_f95_pct']:.5f}%</b></td>"
        f"<td class='num'>{co[k]['uniform_f95_pct']:.5f}%</td></tr>"
        for k, label in key_cohorts
    )

    lit_trs = "\n".join(
        f"<tr><td>{html.escape(lb['survey'])}</td><td class='num'>{lb['n_stars']:,}</td>"
        f"<td class='num'>{lb['f95_pct']:.5f}%</td>"
        f"<td class='num'>{lb['ref_eirp_w']:.2e}</td>"
        f"<td>{html.escape(lb['regime'])}</td></tr>"
        for lb in syn["literature_benchmarks"]
    )

    lineage_rows_html = []
    for r in lineage:
        blk = f"{int(float(r['blocks_clean'])):,}" if int(float(r["blocks_clean"])) > 0 else "—"
        bw = f"{float(r['bw_clean_mhz']):.2f}" if float(r["bw_clean_mhz"]) > 0 else "—"
        rpx = f"{float(r['raw_pixels'])/1e9:.2f} B" if int(float(r["raw_pixels"])) > 0 else "—"
        tr = f"{int(float(r['bench_trials'])):,}" if int(float(r["bench_trials"])) > 0 else "—"
        rec = f"{float(r['bench_recall_pct']):.2f}%" if float(r["bench_recall_pct"]) > 0 else "—"
        lineage_rows_html.append(
            f"<tr><td><b>{html.escape(r['campaign'])}</b></td>"
            f"<td>{html.escape(r['regime'].replace('_',' '))}</td>"
            f"<td class='num'>{int(float(r['n_unique_stars']))}</td>"
            f"<td class='num'>{int(float(r['n_cadences']))}</td>"
            f"<td class='num'>{int(float(r['n_scans']))}</td>"
            f"<td class='num'>{blk}</td>"
            f"<td class='num'>{bw}</td>"
            f"<td class='num'>{rpx}</td>"
            f"<td class='num'>{int(float(r['stage2_triggers']))}</td>"
            f"<td class='num'>{int(float(r['unresolved_eti']))}</td>"
            f"<td class='num'>{tr}</td>"
            f"<td class='num'>{rec}</td></tr>"
        )
    lineage_trs = "\n".join(lineage_rows_html)

    fig_html = []
    for idx, (fname, cap, _short) in enumerate(FIGURES, 1):
        fig_html.append(
            f"""<div class="figure-page">
  <figure>
    <img src="{img_data_uri(fname)}" alt="Figure {idx}" />
    <figcaption><b>Figure {idx}.</b> {html.escape(cap)}</figcaption>
  </figure>
</div>"""
        )

    rate_fine_trs = "\n".join(
        f"<tr><td>{html.escape(r['threshold_label'])}</td><td class='num'>{r['n_raw']:,}</td>"
        f"<td class='num'>{r['n_eff']:.2f}</td><td class='num'>{r['jeffreys_f95_pct']:.5f}%</td>"
        f"<td class='num'>{r['uniform_f95_pct']:.5f}%</td></tr>"
        for r in syn["fine_rate_curve"]
    )
    rate_subms_trs = "\n".join(
        f"<tr><td>{html.escape(r['threshold_label'])}</td><td class='num'>{r['n_raw']:,}</td>"
        f"<td class='num'>{r['n_eff']:.2f}</td><td class='num'>{r['jeffreys_f95_pct']:.5f}%</td>"
        f"<td class='num'>{r['uniform_f95_pct']:.5f}%</td></tr>"
        for r in syn["subms_rate_curve"]
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Andersen (2026) — Dual-Regime 1,000+1,000 Radio-SETI Survey</title>
<style>
  @page {{
    size: letter;
    margin: 0.62in 0.58in 0.62in 0.58in;
  }}
  body {{
    font-family: "Liberation Serif", "DejaVu Serif", Georgia, serif;
    font-size: 9.2pt;
    line-height: 1.38;
    color: #1a1d24;
    margin: 0;
  }}
  .header-banner {{
    border-bottom: 2px solid #16304c;
    padding-bottom: 10px;
    margin-bottom: 12px;
  }}
  .journal-tag {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #2b5b84;
    text-transform: uppercase;
    margin-bottom: 6px;
  }}
  h1.title {{
    font-size: 16.5pt;
    line-height: 1.22;
    margin: 0 0 7px 0;
    color: #0e1e30;
    text-align: center;
  }}
  .authors {{
    font-size: 10pt;
    text-align: center;
    margin-bottom: 2px;
    font-weight: 600;
  }}
  .affil {{
    font-size: 8.3pt;
    text-align: center;
    color: #4a5568;
    font-style: italic;
  }}
  .abstract-box {{
    margin: 12px 18px 14px 18px;
    padding: 10px 14px;
    border-top: 1px solid #8fa3b8;
    border-bottom: 1px solid #8fa3b8;
    background: #f7f9fc;
    font-size: 8.4pt;
    line-height: 1.35;
  }}
  .abstract-box h2 {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 8pt;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    text-align: center;
    margin: 0 0 5px 0;
    color: #16304c;
  }}
  .two-col {{
    column-count: 2;
    column-gap: 0.24in;
    text-align: justify;
  }}
  h2.sec {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 9.8pt;
    color: #16304c;
    border-bottom: 0.75px solid #c5d1de;
    padding-bottom: 2px;
    margin: 11px 0 5px 0;
    break-after: avoid;
  }}
  h3.subsec {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 8.8pt;
    color: #2b4c6f;
    margin: 7px 0 3px 0;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 6px 0;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
    margin: 10px 0 12px 0;
  }}
  .kpi {{
    border: 1px solid #cbd5e1;
    border-radius: 3px;
    padding: 6px 8px;
    background: #ffffff;
    text-align: center;
  }}
  .kpi .val {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 11.5pt;
    font-weight: 700;
    color: #0f3a60;
  }}
  .kpi .lbl {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 6.7pt;
    color: #4a5568;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.4pt;
    margin: 6px 0 10px 0;
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
  }}
  table.compact {{
    font-size: 6.9pt;
  }}
  th {{
    background: #16304c;
    color: #ffffff;
    padding: 3.5px 4.5px;
    text-align: left;
    font-weight: 600;
  }}
  td {{
    border-bottom: 0.5px solid #d7e0ea;
    padding: 2.5px 4.5px;
  }}
  tr:nth-child(even) td {{
    background: #f8fafc;
  }}
  td.num, th.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  .table-title {{
    font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    font-size: 8.2pt;
    font-weight: 700;
    color: #16304c;
    margin: 8px 0 2px 0;
    break-after: avoid;
  }}
  .page-break {{
    page-break-before: always;
    break-before: page;
  }}
  .figure-page {{
    break-inside: avoid;
    page-break-inside: avoid;
    margin: 8px 0 14px 0;
    padding: 6px 8px;
    border: 0.75px solid #d7e0ea;
    background: #ffffff;
  }}
  figure {{
    margin: 0;
  }}
  figure img {{
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto 5px auto;
  }}
  figcaption {{
    font-size: 7.6pt;
    line-height: 1.3;
    color: #2d3748;
    text-align: justify;
  }}
  code {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 7.7pt;
    background: #f1f5f9;
    padding: 0 2px;
  }}
  .eq {{
    text-align: center;
    font-style: italic;
    margin: 5px 0;
    padding: 3px;
    background: #f8fafc;
    border-left: 2px solid #2b5b84;
  }}
  .refs p {{
    padding-left: 14px;
    text-indent: -14px;
    font-size: 7.8pt;
    margin-bottom: 3.5px;
  }}
</style>
</head>
<body>

<div class="header-banner">
  <div class="journal-tag">SPOR N59 &nbsp;·&nbsp; Archival Radio-SETI Master Synthesis &nbsp;·&nbsp; Preprint Manuscript (2026 December 23)</div>
  <h1 class="title">A Symmetric 1,000 + 1,000 Star Dual-Regime Radio Technosignature Survey Across 1.1–11.1 GHz (N11A–N58): Fine-Channel and Sub-Millisecond Blind-Spot Searches</h1>
  <div class="authors">Martin Andersen</div>
  <div class="affil">University of Copenhagen — Independent Archival SETI Research Program &nbsp;|&nbsp; 100% Radio-Only · Offline-Reproducible · Zero Forced Negatives</div>
</div>

<div class="kpi-grid">
  <div class="kpi"><div class="val">1,000 + 1,000</div><div class="lbl">Fine-Ch + Sub-ms Stars</div></div>
  <div class="kpi"><div class="val">1,307 / 693</div><div class="lbl">Union / Dual-Regime Stars</div></div>
  <div class="kpi"><div class="val">0.15171%</div><div class="lbl">Union f<sub>95</sub> (Jeffreys Eff.)</div></div>
  <div class="kpi"><div class="val">158 / 158 → k = 0</div><div class="lbl">Stage 2 Triggers Resolved</div></div>
</div>

<div class="abstract-box">
  <h2>Abstract</h2>
  We present the unified master synthesis and publication release (<b>Spor N59</b>) of 37 prospectively blind-locked, 100% radio-only archival technosignature campaigns (<code>N11A–N58</code>) executed on public Breakthrough Listen Open Data Archive observations from the Green Bank Telescope (GBT; L, S, C, and X bands) and Parkes/Murriyang Observatory (S band). Pairing two symmetric, beam-independent 1,000-star surveys targeting orthogonal blind spots of classical single-bin de-Doppler pipelines, we analyze (i) a <b>fine-channel regime</b> (Δν ≈ 2.794 Hz; 16 surveys <code>N11A–N54</code> + 4 deep-forensic campaigns) spanning {fs['n_unique_stars']:,} unique stars, {fs['n_cadences']:,} cadences, {fs['n_scans']:,} scans, {fs['blocks_clean_total']:,} clean blocks, and {fs['bw_clean_mhz_total']:,.2f} MHz of radio-quiet bandwidth sensitive to plasma-broadened pulses, curved drifts, fine frequency combs, and OOK packets (<code>G1–G4</code>); and (ii) a <b>sub-millisecond regime</b> (Δt = 349.525 μs, 375 MHz BW; 13 surveys <code>N23–N57</code> + 4 deep-forensic campaigns) spanning {ss['n_unique_stars']:,} unique stars, {ss['n_cadences']:,} cadences, {ss['n_scans']:,} scans, and {ss['raw_pixels_total']:,} raw spectrogram pixels sensitive to periodic FFT tones, dispersed/anti-dispersed bursts, digital packets, and aperiodic PPM trains (<code>P1–P4</code>). Across {syn['combined_cadences_total']:,} cadences ({syn['combined_scans_total']:,} scans), {syn['combined_stage2_triggers_total']}/{syn['combined_stage2_triggers_total']} Stage 2 triggers underwent deterministic multi-pillar forensic resolution with <code>zero_forced_negatives: true</code>, yielding <b>k = 0</b> unresolved candidates (<code>external_contacts = 0</code>). Deduplication yields <b>{um['union_unique_total']:,} unique stars</b> ({um['union_exo_hosts']:,} exoplanet hosts) and a strict dual-regime intersection of <b>{um['dual_regime_total']:,} stars</b> ({um['exact_name_overlap']:,} exact name matches + {um['coord_60arcsec_extra_matches']} coordinate match, <code>TIC332064670 = HIP43587</code> at 0.87″). End-to-end injection-recovery calibration ({fs['bench_trials_total']+ss['bench_trials_total']:,} trials total) measures weighted mean recalls of {fs['weighted_mean_recall_pct']:.3f}% (fine-channel) and {ss['weighted_mean_recall_pct']:.3f}% (sub-ms) at 0.00% null FPR. Exact Beta-binomial Jeffreys 95% credible upper limits reach <b>{co['FINE_1000_EFF']['jeffreys_f95_pct']:.5f}%</b> (fine-channel), <b>{co['SUBMS_1000_EFF']['jeffreys_f95_pct']:.5f}%</b> (sub-ms), <b>{co['DUAL_REGIME_INTERSECTION_EFF']['jeffreys_f95_pct']:.5f}%</b> (dual-regime), and <b>{co['UNION_ALLSKY_UNIQUE_EFF']['jeffreys_f95_pct']:.5f}%</b> (union; {co['UNION_ALLSKY_UNIQUE_RAW']['jeffreys_f95_pct']:.5f}% raw). Every single GBT receiver band (L, S, C, X) independently achieves f<sub>95</sub> &lt; 1.00% in both regimes.
</div>

<div class="two-col">
  <h2 class="sec">1. Introduction</h2>
  <p>Classical radio technosignature surveys—including Enriquez et al. (2017), Price et al. (2020), Margot et al. (2021), and Ma et al. (2023)—primarily search for narrowband, linearly drifting continuous-wave (CW) carriers occupying a single frequency bin per time step. While powerful for narrowband beacons, single-bin de-Doppler pipelines are effectively blind to plasma-broadened pulses (Gajjar et al. 2021), nonlinear orbital frequency drifts, multi-tooth frequency combs, OOK-modulated packets, sub-millisecond dispersed or anti-dispersed bursts, and aperiodic pulse-position-modulated (PPM) sequences.</p>
  <p><b>Spor N59</b> unifies 37 completed, prospectively blind-locked radio-SETI campaigns (<code>N11A–N58</code>) designed explicitly to close those blind spots across 1.1–11.1 GHz using public Breakthrough Listen HDF5 filterbank data streamed solely in RAM via HTTP/HTTPS byte-range requests. No optical, infrared, high-energy, or neutrino measurements are combined into these limits: Spor N59 stands as a pure, auditable, 100% radio-only master synthesis.</p>

  <h2 class="sec">2. Survey Architecture and Observations</h2>
  <p>All targets were observed in 6-scan ABACAD position-switched cadences with the Green Bank Telescope (GBT L: 1.1–1.9 GHz, S: 1.8–2.8 GHz, C: 4.0–8.0 GHz, X: 7.8–11.2 GHz) or Parkes/Murriyang 64 m telescope (S: 2.6–3.4 GHz). Beam independence is enforced strictly within each regime.</p>

  <h3 class="subsec">2.1 Fine-Channel Regime (N11A–N54 &amp; Forensics)</h3>
  <p>Sixteen surveys analyzed high-frequency-resolution filterbank products (<code>.0000.h5</code> / <code>_fine.h5</code>, Δν ≈ 2.794 Hz) inside protected radio-quiet windows (HI 1420, OH 1666, DSN 2295, RAS 2695, 2×ν<sub>HI</sub> 2841, CH 3264, plus C/X sub-bands). Across {fs['n_unique_stars']:,} unique stars ({fs['n_cadences']:,} cadences, {fs['n_scans']:,} scans), we evaluated {fs['blocks_clean_total']:,} clean blocks totaling {fs['bw_clean_mhz_total']:,.2f} MHz. Band breakdown: GBT_L={syn['fine_bands']['GBT_L']}, GBT_S={syn['fine_bands']['GBT_S']}, GBT_C={syn['fine_bands']['GBT_C']}, GBT_X={syn['fine_bands']['GBT_X']}, PARKES_S={syn['fine_bands']['PARKES_S']}. Four forensic campaigns (<code>N40, N41, N43, N44</code>) resolved persistent L/S-band anomalies including the historic <code>HIP44722</code> window.</p>

  <h3 class="subsec">2.2 Sub-Millisecond Regime (N23–N57 &amp; Forensics)</h3>
  <p>Thirteen surveys analyzed mid-time-resolution filterbank products (<code>.0001.h5</code> / <code>_time.h5</code>, Δt = 349.525 μs, 375.0 MHz instantaneous bandwidth) totaling {ss['raw_pixels_total']:,} raw pixels across {ss['n_unique_stars']:,} unique stars ({ss['n_cadences']:,} cadences, {ss['n_scans']:,} scans). Band breakdown: GBT_L={syn['subms_bands']['GBT_L']}, GBT_S={syn['subms_bands']['GBT_S']}, GBT_C={syn['subms_bands']['GBT_C']}, GBT_X={syn['subms_bands']['GBT_X']}, PARKES_S={syn['subms_bands']['PARKES_S']}. Four forensic campaigns (<code>N46, N49, N52, N58</code>) resolved every surviving sub-ms trigger down to full <code>.0002.h5</code> fine-frequency verification.</p>

  <h3 class="subsec">2.3 Cross-Regime Deduplication</h3>
  <p>Cross-matching both 1,000-star catalogs yields {um['exact_name_overlap']:,} exact canonical identifier matches plus {um['coord_60arcsec_extra_matches']} astrometric match within 60″ (<code>TIC332064670 = HIP43587</code>, separation 0.87″), establishing <b>{um['dual_regime_total']:,} dual-regime stars</b> ({um['dual_regime_exo_hosts']:,} exoplanet hosts) and <b>{um['union_unique_total']:,} unique all-sky stars</b> ({um['fine_only']:,} fine-only, {um['subms_only']:,} sub-ms-only, {um['union_exo_hosts']:,} exoplanet hosts, {um['union_north']:,} north/GBT, {um['union_south']:,} south/Parkes).</p>

  <h2 class="sec">3. Blind-Spot Pipelines &amp; Deep Forensics</h2>
  <p><b>Fine-channel Blind-Spot v3 (<code>G1–G4</code>):</b> searches plasma-broadened pulses (10–350 Hz), curved orbital drifts, multi-tooth fine frequency combs, and OOK-modulated packets. Across {fs['bench_trials_total']:,} real-sky injection trials, weighted mean recall reaches <b>{fs['weighted_mean_recall_pct']:.3f}%</b> (94.25–97.75% post-<code>N11A</code> upgrade vs. 0.00% classical 1-bin) at 0.00% null FPR.</p>
  <p><b>Sub-ms Four-Channel Pipeline (<code>P1–P4</code>):</b> searches periodic FFT pulse trains, dispersed/anti-dispersed bursts, digital packets, and aperiodic PPM trains. Across {ss['bench_trials_total']:,} trials, weighted mean recall reaches <b>{ss['weighted_mean_recall_pct']:.3f}%</b> (96.25–98.38% vs. 0.00% classical 18 s) at 0.00% null FPR.</p>
  <p><b>Six-Pillar Forensics (<code>R1–R6</code>):</b> Under <code>zero_forced_negatives: true</code>, all <b>{syn['combined_stage2_triggers_total']}/{syn['combined_stage2_triggers_total']} Stage 2 triggers</b> ({fs['stage2_triggers_total']} fine + {ss['stage2_triggers_total']} sub-ms) closed cleanly. In <b>Spor N58</b> (60 time windows, 40 GBT_L peers, 12 <code>.0002.h5</code> scans, 1,000 R6 trials: ETI=87.40%, False Excl.=0.00%, RFI=96.00%, Null FPR=0.00%), both final N57 candidates (<code>TIC199444169/TOI-1410</code>: R4+R5, OFF/exOFF=383.102σ, PCS raw_off=8.036σ; <code>TIC441738827/TOI-2084</code>: R2+R5, ON DM0=122.921σ, RFI=89.72%, PCS raw_off=7.325σ) were objectively proven terrestrial PCS-band interference, unlocking k = 0 symmetrically across both 1,000-star surveys.</p>

  <h2 class="sec">4. Bayesian Rate Limits &amp; Sensitivity</h2>
  <p>For each cohort of N stars with effective completeness-weighted sample size N<sub>eff</sub> and k unresolved candidates, the posterior on transmitter occurrence rate f<sub>tx</sub> follows:</p>
  <div class="eq">p(f<sub>tx</sub> | k, N<sub>eff</sub>) = Beta(k + a, N<sub>eff</sub> − k + b)</div>
  <p>We compute exact one-sided 95% upper limits f<sub>95</sub> under both the Jeffreys prior (a = b = 0.5) and the Uniform prior (a = b = 1.0). Fine-channel EIRP thresholds span {syn['fine_eirp_min_gw']:.2f} GW (min) to {syn['fine_eirp_p90_gw']:,.2f} GW (p90), median <b>{syn['fine_eirp_median_gw']:.2f} GW</b>. Sub-ms isotropic pulse energies span {syn['subms_e_iso_min_tj']:.2f} TJ (min) to {syn['subms_e_iso_p90_tj']:,.2f} TJ (p90), median <b>{syn['subms_e_iso_median_tj']:.2f} TJ</b>.</p>

  <h2 class="sec">5. Discussion &amp; Data Availability</h2>
  <p>Our union limit (<b>0.15171%</b> Jeffreys effective; <b>0.14682%</b> raw) matches the scale of the largest classical narrowband survey (Price et al. 2020, 1,327 stars, ~0.14%) while probing non-CW, information-bearing, and sub-millisecond morphologies at ~20× lower median fine-channel EIRP (~4.59×10<sup>11</sup> W vs. 10<sup>13</sup> W). Every single GBT receiver band (L, S, C, X) independently achieves f<sub>95</sub> &lt; 1.00% in both regimes. The southern Parkes hemisphere (111 fine / 108 sub-ms stars) remains the highest-leverage opportunity for future expansion.</p>
  <p>All five machine-readable tables (<code>table1–table5</code>) are distributed in CSV, FITS binary table, and VizieR MRT formats with <code>VizieR_ReadMe.txt</code>, SHA-256 verification manifests, and pure-stdlib 12-gate release audits. Raw HDF5 data reside on the Breakthrough Listen Open Data Archive (<code>bldata.berkeley.edu</code>).</p>

  <h2 class="sec">References</h2>
  <div class="refs">
    <p>Enriquez, J. E., Siemion, A., Foster, G., et al. 2017, ApJ, 849, 104 — <i>Breakthrough Listen: 1.1–1.9 GHz Observations of 692 Nearby Stars</i>.</p>
    <p>Gajjar, V., Perez, K. I., Siemion, A. P. V., et al. 2021, AJ, 162, 33 — <i>Breakthrough Listen Near the Galactic Center. I.</i></p>
    <p>Ma, P. X., Ng, C., Rizk, L., et al. 2023, Nature Astronomy, 7, 492 — <i>A deep-learning search for technosignatures from 820 nearby stars</i>.</p>
    <p>Margot, J.-L., Pinchuk, P., Georganas, R., et al. 2021, AJ, 161, 55 — <i>Technosignatures around 31 Sun-like Stars at 1.15–1.73 GHz</i>.</p>
    <p>Price, D. C., Enriquez, J. E., Brzycki, B., et al. 2020, AJ, 159, 86 — <i>Breakthrough Listen: 1327 Nearby Stars over 1.10–3.45 GHz</i>.</p>
  </div>
</div>

<div class="page-break"></div>
<div class="table-title">Table 1. Primary Spor N59 Bayesian 95% Credible Transmitter-Rate Upper Limits (k = 0; Excerpt of Machine-Readable Table 5)</div>
<table class="compact">
  <thead><tr><th>Cohort</th><th class="num">N<sub>raw</sub></th><th class="num">N<sub>eff</sub></th><th class="num">k</th><th class="num">Jeffreys f<sub>95</sub></th><th class="num">Uniform f<sub>95</sub></th></tr></thead>
  <tbody>{cohort_trs}</tbody>
</table>

<div class="table-title" style="margin-top:12px;">Table 2. Comparison with Published Radio-SETI Benchmarks</div>
<table class="compact">
  <thead><tr><th>Survey</th><th class="num">N<sub>stars</sub></th><th class="num">f<sub>95</sub></th><th class="num">Ref. EIRP (W)</th><th>Signal Regime</th></tr></thead>
  <tbody>{lit_trs}</tbody>
</table>

<div class="page-break"></div>
<div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-top:4px;">
  <div>
    <div class="table-title">Table 3a. Fine-Channel EIRP Rate Curve (k = 0)</div>
    <table class="compact">
      <thead><tr><th>EIRP Threshold</th><th class="num">N<sub>raw</sub></th><th class="num">N<sub>eff</sub></th><th class="num">Jeffreys</th><th class="num">Uniform</th></tr></thead>
      <tbody>{rate_fine_trs}</tbody>
    </table>
  </div>
  <div>
    <div class="table-title">Table 3b. Sub-ms Pulse Energy Rate Curve (k = 0)</div>
    <table class="compact">
      <thead><tr><th>E<sub>iso</sub> Threshold</th><th class="num">N<sub>raw</sub></th><th class="num">N<sub>eff</sub></th><th class="num">Jeffreys</th><th class="num">Uniform</th></tr></thead>
      <tbody>{rate_subms_trs}</tbody>
    </table>
  </div>
</div>

<div class="table-title" style="margin-top:20px;">Table 5. Machine-Readable Release Inventory (CSV / FITS / VizieR MRT)</div>
<table class="compact">
  <thead><tr><th>Table File Stem</th><th class="num">Rows</th><th class="num">Cols</th><th class="num">CSV (B)</th><th class="num">FITS (B)</th><th class="num">MRT (B)</th><th>FITS Check</th></tr></thead>
  <tbody>
    {"".join(f"<tr><td><code>{html.escape(t['table'])}</code></td><td class='num'>{t['rows']:,}</td><td class='num'>{t['cols']}</td><td class='num'>{t['csv']['bytes']:,}</td><td class='num'>{t['fits']['bytes']:,}</td><td class='num'>{t['mrt']['bytes']:,}</td><td>{'VERIFIED' if t['fits_verified'] else 'FAIL'}</td></tr>" for t in syn.get("_stage3_tables", []))}
  </tbody>
</table>

<div style="margin-top:16px; padding:10px 12px; border:0.75px solid #cbd5e1; background:#f7f9fc; font-size:7.6pt; color:#2d3748; font-family:'Liberation Sans',sans-serif; line-height:1.45;">
  <b>Data Products &amp; Archival Verification:</b> All five machine-readable tables are stored inside <code>publication/tables/</code> in CSV, FITS Binary Table, and VizieR fixed-width MRT formats together with <code>VizieR_ReadMe.txt</code> and <code>DATA_AVAILABILITY_AND_REPRODUCIBILITY.md</code>. The companion arXiv package (<code>arxiv_submission_andersen2026_radio_dual_regime_n59.tar.gz</code>) bundles the AAS/AJ-structured LaTeX source (<code>ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.tex</code>), <code>00README.XXX</code>, and all six 300-DPI figures.<br/>
  <b>Cryptographic Provenance:</b> Campaign <code>{html.escape(syn['campaign'])}</code> &nbsp;|&nbsp;
  Completed UTC: <code>{html.escape(syn['completed_utc'])}</code> &nbsp;|&nbsp;
  <code>zero_forced_negatives: {str(syn['zero_forced_negatives']).lower()}</code> &nbsp;|&nbsp;
  <code>radio_only: {str(syn['radio_only']).lower()}</code> &nbsp;|&nbsp;
  <code>external_contacts: {syn['external_contacts']}</code>
</div>

<div class="page-break"></div>
{fig_html[0]}
{fig_html[1]}

<div class="page-break"></div>
{fig_html[2]}
{fig_html[3]}

<div class="page-break"></div>
{fig_html[4]}
{fig_html[5]}

<div class="page-break"></div>
<div class="table-title">Table 4. Complete 37-Campaign Radio-SETI Lineage and Forensic Ledger (N11A–N58; Machine-Readable Table 4)</div>
<table class="compact">
  <thead>
    <tr>
      <th>Campaign</th><th>Regime</th><th class="num">N<sub>*</sub></th><th class="num">Cad.</th>
      <th class="num">Scans</th><th class="num">Blocks</th><th class="num">BW (MHz)</th>
      <th class="num">Raw px</th><th class="num">Trig.</th><th class="num">k</th>
      <th class="num">Trials</th><th class="num">Recall</th>
    </tr>
  </thead>
  <tbody>{lineage_trs}</tbody>
</table>

<div style="margin-top:10px; padding-top:6px; border-top:1px solid #cbd5e1; font-size:7.3pt; color:#4a5568; font-family:'Liberation Sans',sans-serif;">
  <b>Totals Across 37 Campaigns (N11A–N58):</b> 16 Fine-Channel surveys (1,000 unique stars, 1,020 cadences, 6,120 scans, 124,032 clean blocks, 5,683.81 MHz clean BW, 30,600 trials @ 95.236% recall, 81 triggers → k = 0) + 13 Sub-Millisecond surveys (1,000 unique stars, 1,020 cadences, 6,120 scans, 205,353,123,840 raw pixels, 26,000 trials @ 97.288% recall, 77 triggers → k = 0) + 8 Deep-Forensic campaigns (N40, N41, N43, N44, N46, N49, N52, N58). Combined deduplicated union: <b>1,307 unique stars</b> (693 dual-regime; 588 exoplanet hosts).
</div>

</body>
</html>
"""


def build_arxiv_tarball(tex_path: Path, out_tar: Path) -> None:
    readme_txt = (
        f"{TEX_NAME} toplevelfile\n"
        + "\n".join(f"{fn} ignore" for fn, _, _ in [])
    )
    readme_txt = (
        f"{TEX_NAME} toplevelfile\n"
        "note: Spor N59 Dual-Regime 1,000+1,000 Radio-SETI Preprint (Andersen 2026)\n"
    )
    fixed_mtime = 1766514126  # 2026-12-23T18:22:06Z deterministic timestamp
    with tarfile.open(out_tar, "w:gz", compresslevel=9) as tf:
        def add_bytes(arcname: str, data: bytes) -> None:
            ti = tarfile.TarInfo(name=arcname)
            ti.size = len(data)
            ti.mode = 0o644
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            ti.mtime = fixed_mtime
            tf.addfile(ti, io.BytesIO(data))

        add_bytes("00README.XXX", readme_txt.encode("utf-8"))
        add_bytes(TEX_NAME, tex_path.read_bytes())
        for fname, _, _ in sorted(FIGURES):
            add_bytes(fname, (FIG / fname).read_bytes())


def main() -> int:
    syn = json.loads((RES / "N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    stg3 = json.loads((RES / "N59_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    with (RES / "N59_CAMPAIGN_LINEAGE_37.csv").open("r", encoding="utf-8", newline="") as f:
        lineage = list(csv.DictReader(f))

    syn_for_html = dict(syn)
    syn_for_html["_stage3_tables"] = stg3["tables"]

    PUB.mkdir(parents=True, exist_ok=True)
    tex_path = PUB / TEX_NAME
    pdf_path = PUB / PDF_NAME
    tar_path = PUB / ARXIV_NAME

    tex_content = build_latex(syn, stg3, lineage)
    tex_path.write_text(tex_content, encoding="utf-8")
    print(f"[OK] Wrote LaTeX: {tex_path} ({tex_path.stat().st_size:,} B)")

    html_content = build_html(syn_for_html, lineage)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", prefix="n59_preprint_", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(html_content)
        tmp_html = Path(tmp.name)

    try:
        cmd = [
            "chromium",
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            tmp_html.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=120)
        if res.returncode != 0 or not pdf_path.exists():
            print(f"[ERR] Chromium failed rc={res.returncode}: {res.stderr}", file=sys.stderr)
            return 2
    finally:
        tmp_html.unlink(missing_ok=True)

    print(f"[OK] Wrote PDF: {pdf_path} ({pdf_path.stat().st_size:,} B)")

    build_arxiv_tarball(tex_path, tar_path)
    print(f"[OK] Wrote arXiv tarball: {tar_path} ({tar_path.stat().st_size:,} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
