#!/usr/bin/env python3
"""
Spor N63 v2: Build Journal-Style Preprint PDF (Chromium headless),
AASTeX/LaTeX Source (.tex), and Deterministic arXiv Submission Tarball (.tar.gz).

Outputs in $WS63/publication/:
  - ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.pdf
  - ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.tex
  - arxiv_submission_andersen2026_radio_dual_regime_n63_v2.tar.gz
"""
from __future__ import annotations

import base64
import gzip
import io
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
RES = WS63 / "results"
FIG = WS63 / "figures"
PUB = WS63 / "publication"

PDF_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.pdf"
TEX_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.tex"
TAR_NAME = "arxiv_submission_andersen2026_radio_dual_regime_n63_v2.tar.gz"

FIG_FILES = [
    ("fig01_n63_allsky_1401star_dual_regime_map.png", "All-sky Aitoff distribution of the 1,401 unique radio-searched stars (799 dual-regime, 301 fine-channel only, 301 sub-ms only)."),
    ("fig02_n63_symmetric_1100x1100_milestones.png", "Jeffreys 95% credible upper limits (f_95, EFF) across headline symmetric 1,100 x 1,100 cohorts (k = 0)."),
    ("fig03_n63_eirp_and_eiso_rate_curves.png", "Transmitter prevalence upper limits as a function of narrowband EIRP (fine-channel, 1,100 stars) and isotropic pulse energy E_iso (sub-ms, 1,100 stars)."),
    ("fig04_n63_40campaign_trigger_lineage.png", "Complete audit of all 162 Stage 2 triggers across 40 campaigns (82 fine-channel + 80 sub-ms), all objectively resolved to k = 0."),
    ("fig05_n63_60600trial_benchmark_summary.png", "Weighted recovery rates across 60,600 survey injection trials and 1,000 N61 F6 forensic calibration trials versus classical baselines (0.00% Null FPR)."),
    ("fig06_n63_price2020_comparison_and_overlap.png", "Comparison of unique star sample size against Enriquez et al. (2017), Price et al. (2020), and reconciled N59 v1, plus regime overlap partition."),
]


def img_data_uri(p: Path) -> str:
    b = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b}"


def build_tex(syn: dict) -> str:
    co = syn["cohorts"]
    um = syn["union_meta"]
    fs = syn["fine_stats"]
    ss = syn["subms_stats"]
    rows_tex = []
    for key, label in [
        ("UNION_ALLSKY_UNIQUE_1401_EFF", "All-Sky Union Unique (EFF)"),
        ("UNION_ALLSKY_UNIQUE_1401_RAW", "All-Sky Union Unique (RAW)"),
        ("SUBMS_ALLSKY_1100_EFF", "Sub-ms All-Sky 1,100 (EFF)"),
        ("FINE_ALLSKY_1100_EFF", "Fine-Channel All-Sky 1,100 (EFF)"),
        ("SUBMS_CLEAN_LE80_1001_EFF", "Clean Sub-ms $\\le 80\\%$ RFI (EFF)"),
        ("NORTH_GBT_SUBMS_992_EFF", "North GBT Sub-ms (EFF)"),
        ("NORTH_GBT_FINE_889_EFF", "North GBT Fine-Channel (EFF)"),
        ("DUAL_REGIME_799_EFF", "Dual-Regime Intersection (EFF)"),
        ("UNION_EXOPLANET_HOSTS_EFF", "Union Exoplanet Hosts (EFF)"),
        ("SUBMS_CXBAND_539_EFF", "Sub-ms C+X 4--11 GHz (EFF)"),
        ("SOUTH_PARKES_FINE_211_EFF", "Parkes South Fine-Channel (EFF)"),
        ("SOUTH_PARKES_SUBMS_108_EFF", "Parkes South Sub-ms (EFF)"),
    ]:
        c = co[key]
        rows_tex.append(
            f"{label} & {c['n_raw']:,} & {c['n_eff']:.3f} & {c['k_unresolved']} & {c['jeffreys_f95_pct']:.5f}\\% & {c['uniform_f95_pct']:.5f}\\% \\\\"
        )
    table_body = "\n".join(rows_tex)

    fig_blocks = []
    for idx, (fn, cap) in enumerate(FIG_FILES, 1):
        fig_blocks.append(
            f"\\begin{{figure}}[htbp]\n\\centering\n\\includegraphics[width=0.95\\textwidth]{{{fn}}}\n"
            f"\\caption{{{cap.replace('%', '\\%').replace('_', '\\_')}}}\n\\label{{fig:{idx}}}\n\\end{{figure}}"
        )
    figs_tex = "\n\n".join(fig_blocks)

    return f"""\\documentclass[twocolumn]{{aastex631}}
\\usepackage{{graphicx}}
\\usepackage{{booktabs}}
\\usepackage{{amsmath}}

\\shorttitle{{Dual-Regime 1,100$\\times$1,100 Radio-SETI Survey (v2)}}
\\shortauthors{{Andersen}}

\\begin{{document}}

\\title{{A Symmetric Dual-Regime $1{{,}}100 \\times 1{{,}}100$ All-Sky Radio Technosignature Survey: 1,401 Unique Stars Across 40 Prospectively Locked Campaigns (1.1--11.1 GHz, $349.5~\\mu$s, and $2.79$--$3.81$~Hz)}}

\\author{{Martin Andersen}}
\\affiliation{{Independent Researcher (setisearch)}}

\\begin{{abstract}}
We present the second-edition (v2) master synthesis of a 100\\% radio-only, prospectively blind-locked, RAM-streamed technosignature survey executed across 40 campaigns (N11A--N62) with the Green Bank Telescope (GBT 100~m) and Parkes/Murriyang Telescope (64~m, including the Ultra-Wideband Low receiver). The survey achieves exact $1{{,}}100 \\times 1{{,}}100$ regime symmetry: 1,100 unique stars in high-resolution fine-channel spectroscopy ($2.79$--$3.81$~Hz, {fs['blocks_clean_total']:,} clean blocks, {fs['bw_clean_mhz_total']:.1f}~MHz) and 1,100 unique stars in wideband sub-millisecond time-domain search ($349.525~\\mu$s, {ss['raw_pixels_total']:,} raw pixels), totaling 2,240 cadences and 13,440 scans. Exact physical deduplication (stripping \\texttt{{\\_S}}/\\texttt{{\\_R}} suffixes and matching coordinates within $60''$) yields \\textbf{{{um['union_unique_total']:,} unique stars}} (+74 beyond Price et al. 2020's 1,327 stars), including \\textbf{{{um['dual_regime_total']:,} dual-regime stars}} (57.0\\% overlap) and {um['union_exo_hosts']} exoplanet host stars. Across 60,600 real-sky injection trials (32,600 fine-channel, weighted mean recall {fs['weighted_mean_recall_pct']:.2f}\\%; 28,000 sub-ms, weighted mean recall {ss['weighted_mean_recall_pct']:.2f}\\%; 0.00\\% null FPR vs. 0.00\\% classical baselines), all 162/162 Stage 2 triggers (82 fine-channel + 80 sub-ms) are objectively resolved as terrestrial RFI or instrumental artifacts with \\texttt{{zero\\_forced\\_negatives: true}} ($k = 0$). We establish Jeffreys 95\\% credible upper limits of {co['UNION_ALLSKY_UNIQUE_1401_EFF']['jeffreys_f95_pct']:.5f}\\% (EFF) across 1,401 unique stars, {co['SUBMS_ALLSKY_1100_EFF']['jeffreys_f95_pct']:.5f}\\% across 1,100 sub-ms stars, {co['FINE_ALLSKY_1100_EFF']['jeffreys_f95_pct']:.5f}\\% across 1,100 fine-channel stars, {co['DUAL_REGIME_799_EFF']['jeffreys_f95_pct']:.5f}\\% across 799 dual-regime stars, and {co['SOUTH_PARKES_FINE_211_EFF']['jeffreys_f95_pct']:.5f}\\% across 211 Southern Hemisphere Parkes fine-channel stars (first single-hemisphere Southern limit below 1.00\\%).
\\end{{abstract}}

\\keywords{{Technosignatures (2128) --- Search for extraterrestrial intelligence (2127) --- Radio astronomy (1338) --- Exoplanets (498)}}

\\section{{Introduction and v2 Expansion}}
This v2 synthesis integrates three major milestones completed after the $1{{,}}000 \\times 1{{,}}000$ v1 release (Spor N59): (1) Spor N60, the first Southern Hemisphere Parkes UWL HI 1420.4~MHz and $2\\times$HI 2840.8~MHz waterhole survey of 100 untouched stars (Sigproc \\texttt{{.fil}}, 3.8147~Hz); (2) Spor N61, a prospectively locked six-pillar deep radio forensics resolution of \\texttt{{HIP117542}} across 93 sky-separated PKSUWL peers (93/93 at 1420.000000~MHz $\\ge 10\\sigma$, 1,000 F6 calibration trials with 0.00\\% false exclusion), closing the Southern Parkes fine-channel sample below 1.00\\%; and (3) Spor N62, a hybrid dual-regime sub-ms extension of 100 GBT C/X/S stars (49 C, 36 X, 15 S; 2,000 trials at 97.69\\% recall, 3/3 triggers refuted via \\texttt{{.0002.h5}} OFF-scan carriers), restoring exact $1{{,}}100 \\times 1{{,}}100$ symmetry.

\\section{{Exact Physical Deduplication and Reconciliation}}
While N59--N62 tracked an unstripped union tally of 1,403 (797 dual-regime), exact canonical deduplication in N63 strips \\texttt{{\\_S}}/\\texttt{{\\_R}} suffixes on non-HIP designations in addition to $60''$ astrometric matching. This identifies two previously unmerged spelling aliases: \\texttt{{ALPHACEN\\_S}} == \\texttt{{ALPHACEN}} and \\texttt{{PROXCEN\\_S}} == \\texttt{{PROXCEN}}, alongside the known $0.87''$ match \\texttt{{HIP43587}} == \\texttt{{TIC332064670}}. Consequently, the exact physical totals are {um['union_unique_total']:,} unique stars and {um['dual_regime_total']:,} dual-regime stars (301 fine-only, 301 sub-ms-only; {um['union_north']} North, {um['union_south']} South). Sealed prior campaigns N59--N62 remain completely unmodified.

\\section{{Methods and Objective Zero-Forced-Negatives Vetting}}
All 40 campaigns operated strictly on raw radio time-frequency products streamed directly into RAM via HTTP Range requests (zero \\texttt{{.h5}}/\\texttt{{.fil}} files written to disk). Every campaign used pre-registered SHA-256 locks (\\texttt{{METHOD\\_LOCK.json}}, \\texttt{{IMPLEMENTATION\\_LOCK.json}}) before production execution. Fine-channel campaigns deployed the 4-channel Blind-Spot v3 kernel (G1 Gajjar plasma broadening, G2 parabolic orbital dechirp, G3 fine spectral comb v2, G4 OOK/packet bursts); sub-ms campaigns deployed the 4-channel wideband kernel (P1 harmonic-summed FFT, P2 Eatough zero-DM cleaned dispersed/anti-dispersed dedispersion, P3 localized digital packets, P4 aperiodic coded PPM trains).

\\section{{Bayesian Prevalence Constraints}}
Table~\\ref{{tab:constraints}} lists exact Jeffreys ($\\mathrm{{Beta}}(k+0.5, N_{{\\mathrm{{eff}}}}-k+0.5)$) and Uniform ($\\mathrm{{Beta}}(k+1, N_{{\\mathrm{{eff}}}}-k+1)$) 95\\% credible upper limits across headline cohorts.

\\begin{{deluxetable*}}{{lrrrrr}}
\\tablecaption{{Jeffreys and Uniform 95\\% Credible Upper Limits (N63 v2, $k=0$)\\label{{tab:constraints}}}}
\\tablehead{{\\colhead{{Cohort}} & \\colhead{{$N_{{\\mathrm{{raw}}}}$}} & \\colhead{{$N_{{\\mathrm{{eff}}}}$}} & \\colhead{{$k$}} & \\colhead{{Jeffreys $f_{{95}}$}} & \\colhead{{Uniform $f_{{95}}$}}}}
\\startdata
{table_body}
\\enddata
\\end{{deluxetable*}}

\\section{{Sensitivity Curves and Figures}}
Across 1,100 fine-channel stars, minimum detectable narrowband EIRP spans {syn['fine_eirp_min_gw']:.3f}~GW to a median of {syn['fine_eirp_median_gw']:.1f}~GW (90th percentile {syn['fine_eirp_p90_gw']:.1f}~GW). Across 1,100 sub-ms stars, minimum detectable isotropic pulse energy $E_{{\\mathrm{{iso}}}}$ spans {syn['subms_e_iso_min_tj']:.3f}~TJ to a median of {syn['subms_e_iso_median_tj']:.1f}~TJ (90th percentile {syn['subms_e_iso_p90_tj']:.1f}~TJ).

{figs_tex}

\\section{{Data Availability}}
Five machine-readable table trios (\\texttt{{table1--table5}} in CSV, FITS, and CDS/AAS MRT formats, 15 files total) plus \\texttt{{VizieR\\_ReadMe.txt}} accompany this manuscript. All 40 campaign SHA-256 locks and deterministic reproduction scripts are archived in the companion repository.

\\end{{document}}
"""


def build_html(syn: dict) -> str:
    co = syn["cohorts"]
    um = syn["union_meta"]
    fs = syn["fine_stats"]
    ss = syn["subms_stats"]
    rec = syn["reconciliation_from_n59_n62"]

    tbl_rows = []
    for key, label in [
        ("UNION_ALLSKY_UNIQUE_1401_EFF", "All-Sky Union Unique (EFF)"),
        ("UNION_ALLSKY_UNIQUE_1401_RAW", "All-Sky Union Unique (RAW)"),
        ("SUBMS_ALLSKY_1100_EFF", "Sub-ms All-Sky 1,100 (EFF)"),
        ("FINE_ALLSKY_1100_EFF", "Fine-Channel All-Sky 1,100 (EFF)"),
        ("SUBMS_CLEAN_LE80_1001_EFF", "Clean Sub-ms ≤80% RFI (EFF)"),
        ("NORTH_GBT_SUBMS_992_EFF", "North GBT Sub-ms (EFF)"),
        ("NORTH_GBT_FINE_889_EFF", "North GBT Fine-Channel (EFF)"),
        ("DUAL_REGIME_799_EFF", "Dual-Regime Intersection (EFF)"),
        ("UNION_EXOPLANET_HOSTS_EFF", "Union Exoplanet Hosts (EFF)"),
        ("DUAL_REGIME_EXO_HOSTS_EFF", "Dual-Regime Exo Hosts (EFF)"),
        ("SUBMS_CXBAND_539_EFF", "Sub-ms C+X 4–11 GHz (EFF)"),
        ("SOUTH_PARKES_FINE_211_EFF", "Parkes South Fine-Channel (EFF)"),
        ("SOUTH_PARKES_SUBMS_108_EFF", "Parkes South Sub-ms (EFF)"),
    ]:
        c = co[key]
        cls = ' class="hl"' if key in ("UNION_ALLSKY_UNIQUE_1401_EFF", "SOUTH_PARKES_FINE_211_EFF", "DUAL_REGIME_799_EFF", "SUBMS_ALLSKY_1100_EFF") else ""
        tbl_rows.append(
            f"<tr{cls}><td>{label}</td><td class='num'>{c['n_raw']:,}</td><td class='num'>{c['n_eff']:.3f}</td>"
            f"<td class='num'>{c['k_unresolved']}</td><td class='num'><b>{c['jeffreys_f95_pct']:.5f}%</b></td>"
            f"<td class='num'>{c['uniform_f95_pct']:.5f}%</td></tr>"
        )

    frc_rows = "".join(
        f"<tr><td>{r['threshold_label']}</td><td class='num'>{r['n_raw']:,}</td><td class='num'>{r['n_eff']:.2f}</td><td class='num'><b>{r['jeffreys_f95_pct']:.5f}%</b></td></tr>"
        for r in syn["fine_rate_curve"]
    )
    src_rows = "".join(
        f"<tr><td>{r['threshold_label']}</td><td class='num'>{r['n_raw']:,}</td><td class='num'>{r['n_eff']:.2f}</td><td class='num'><b>{r['jeffreys_f95_pct']:.5f}%</b></td></tr>"
        for r in syn["subms_rate_curve"]
    )

    fig_html = []
    for idx, (fn, cap) in enumerate(FIG_FILES, 1):
        uri = img_data_uri(FIG / fn)
        fig_html.append(
            f'<div class="fig-box"><img src="{uri}" alt="Figure {idx}">'
            f'<p class="fig-cap"><b>Figure {idx}.</b> {cap}</p></div>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Andersen (2026) — Dual-Regime 1,100×1,100 Radio-SETI v2</title>
<style>
  @page {{ size: letter; margin: 0.58in 0.58in 0.62in 0.58in; }}
  body {{ font-family: Georgia, 'Times New Roman', serif; color: #111827; font-size: 9.2pt; line-height: 1.38; margin: 0; }}
  .title-block {{ text-align: center; border-bottom: 2px solid #0f172a; padding-bottom: 10px; margin-bottom: 12px; }}
  .kicker {{ font-family: system-ui, sans-serif; font-size: 7.4pt; letter-spacing: 0.12em; text-transform: uppercase; color: #0369a1; font-weight: 700; margin-bottom: 4px; }}
  h1 {{ font-size: 15.2pt; line-height: 1.22; margin: 4px 0 6px 0; color: #0f172a; }}
  .authors {{ font-size: 10pt; font-weight: 600; color: #1e293b; }}
  .affil {{ font-size: 8.2pt; color: #475569; margin-top: 2px; }}
  .abstract {{ background: #f8fafc; border-left: 3.5px solid #0284c7; padding: 8px 12px; margin: 10px 0 12px 0; font-size: 8.6pt; }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 10px 0 14px 0; }}
  .kpi {{ border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px 8px; text-align: center; background: #ffffff; }}
  .kpi .val {{ font-family: system-ui, sans-serif; font-size: 13pt; font-weight: 800; color: #0f172a; }}
  .kpi .lbl {{ font-family: system-ui, sans-serif; font-size: 6.8pt; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; margin-top: 1px; }}
  h2 {{ font-family: system-ui, sans-serif; font-size: 10.6pt; color: #0c4a6e; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px; margin: 14px 0 6px 0; page-break-after: avoid; }}
  p {{ margin: 0 0 7px 0; text-align: justify; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 6px 0 10px 0; font-family: system-ui, sans-serif; font-size: 7.7pt; page-break-inside: avoid; }}
  th, td {{ border-bottom: 1px solid #cbd5e1; padding: 3.5px 5px; text-align: left; }}
  th {{ background: #0f172a; color: #ffffff; font-weight: 600; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr.hl {{ background: #f0f9ff; }}
  .note-box {{ background: #fefce8; border: 1px solid #eab308; border-radius: 4px; padding: 7px 10px; font-size: 8.2pt; margin: 8px 0 10px 0; page-break-inside: avoid; }}
  .fig-box {{ margin: 7px 0 8px 0; text-align: center; page-break-inside: avoid; border: 1px solid #e2e8f0; border-radius: 4px; padding: 5px 7px; background: #fff; }}
  .fig-box img {{ max-width: 100%; max-height: 2.18in; width: auto; height: auto; display: block; margin: 0 auto; }}
  .fig-cap {{ font-family: system-ui, sans-serif; font-size: 7.5pt; color: #334155; text-align: left; margin: 5px 2px 0 2px; line-height: 1.3; }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>
  <div class="title-block">
    <div class="kicker">Spor N63 · Second-Edition (v2) Master Synthesis &amp; Preprint · 2026 December 24</div>
    <h1>A Symmetric Dual-Regime 1,100 × 1,100 All-Sky Radio Technosignature Survey:<br>1,401 Unique Stars Across 40 Prospectively Locked Campaigns</h1>
    <div class="authors">Martin Andersen</div>
    <div class="affil">Independent Researcher (<code>setisearch</code>) · 100% Radio-Only · GBT 100m + Parkes/Murriyang 64m (1.1–11.1 GHz, 349.5 µs &amp; 2.79–3.81 Hz)</div>
  </div>

  <div class="abstract">
    <b>Abstract.</b> We present the v2 master synthesis of a 100% radio-only, prospectively blind-locked, RAM-streamed technosignature survey executed across 40 campaigns (N11A–N62) using the Green Bank Telescope (100 m) and Parkes/Murriyang Telescope (64 m, including Ultra-Wideband Low). We restore exact <b>1,100 × 1,100</b> regime symmetry: 1,100 fine-channel stars (2.79–3.81 Hz; {fs['blocks_clean_total']:,} clean blocks; {fs['bw_clean_mhz_total']:.1f} MHz) and 1,100 sub-millisecond stars (349.525 µs; {ss['raw_pixels_total']:,} raw pixels), totaling 2,240 cadences and 13,440 scans. Exact physical deduplication yields <b>{um['union_unique_total']:,} unique stars</b> (+{rec['surplus_over_price2020']} beyond Price et al. 2020's 1,327 stars), including <b>{um['dual_regime_total']:,} dual-regime stars</b> (57.0% overlap) and {um['union_exo_hosts']} exoplanet host stars. Across 60,600 real-sky injection trials (32,600 fine-channel at {fs['weighted_mean_recall_pct']:.2f}% weighted recall; 28,000 sub-ms at {ss['weighted_mean_recall_pct']:.2f}%; 0.00% null FPR vs. 0.00% classical baselines), all <b>162/162</b> Stage 2 triggers (82 fine + 80 sub-ms) are objectively resolved as RFI or instrumental artifacts with zero forced negatives (<i>k</i> = 0). Headline Jeffreys 95% credible upper limits (EFF) reach <b>{co['UNION_ALLSKY_UNIQUE_1401_EFF']['jeffreys_f95_pct']:.5f}%</b> (1,401 unique), <b>{co['SUBMS_ALLSKY_1100_EFF']['jeffreys_f95_pct']:.5f}%</b> (1,100 sub-ms), <b>{co['FINE_ALLSKY_1100_EFF']['jeffreys_f95_pct']:.5f}%</b> (1,100 fine), <b>{co['DUAL_REGIME_799_EFF']['jeffreys_f95_pct']:.5f}%</b> (799 dual-regime), and <b>{co['SOUTH_PARKES_FINE_211_EFF']['jeffreys_f95_pct']:.5f}%</b> (211 Parkes South fine-channel — first Southern Hemisphere limit below 1.00%).
  </div>

  <div class="kpi-row">
    <div class="kpi"><div class="val">1,401</div><div class="lbl">Unique Stars (+74 vs Price+2020)</div></div>
    <div class="kpi"><div class="val">1,100 × 1,100</div><div class="lbl">13,440 Scans · 0 ETI</div></div>
    <div class="kpi"><div class="val">0.14146%</div><div class="lbl">Union Jeffreys f<sub>95</sub> (EFF)</div></div>
    <div class="kpi"><div class="val">0.93266%</div><div class="lbl">Parkes South 211 (&lt;1.00%!)</div></div>
  </div>

  <div class="two-col">
    <div>
      <h2>1. Expansion from v1 (N59) to v2 (N63)</h2>
      <p>This v2 synthesis incorporates three completed post-N59 campaigns without altering any sealed prior artifacts: <b>Spor N60</b> added 100 untouched Southern Hemisphere Parkes/Murriyang PKSUWL stars (HI 1420.4 + 2×HI 2840.8 MHz, Sigproc <code>.fil</code>, 3.8147 Hz, 97.19% recall); <b>Spor N61</b> executed prospectively locked six-pillar deep radio forensics on N60's sole surviving trigger (<code>HIP117542</code>, 1420.00001144 MHz), proving a discrete Parkes UWL synthesizer birdie present in <b>93/93 (100%)</b> sky-separated peers (15.1–167.8σ, 1,000 F6 calibration trials with 0.00% false exclusion); and <b>Spor N62</b> added 100 hybrid dual-regime GBT C/X/S sub-ms stars (49 C, 36 X, 15 S; 97.69% recall; 3/3 triggers refuted via <code>.0002.h5</code> OFF-scan carriers), closing exact 1,100 × 1,100 symmetry.</p>
    </div>
    <div>
      <h2>2. Exact Physical Deduplication</h2>
      <div class="note-box">
        <b>Reconciliation Record (N59–N62 → N63 v2):</b> Prior unstripped summaries reported 1,403 union / 797 dual-regime stars because N59's normalizer did not strip <code>_S</code> suffixes on non-HIP names. Unifying <code>ALPHACEN_S == ALPHACEN</code> and <code>PROXCEN_S == PROXCEN</code> alongside the known 0.87" match <code>HIP43587 == TIC332064670</code> yields the exact physical totals of <b>{um['union_unique_total']:,} unique stars</b> and <b>{um['dual_regime_total']:,} dual-regime stars</b> (301 fine-only, 301 sub-ms-only; {um['union_north']} North, {um['union_south']} South). Sealed N59–N62 archives remain unmodified.
      </div>
      <p>Every campaign executed 100% RAM-streamed HTTP Range access with zero raw HDF5/filterbank files materialized on disk, pre-registered SHA-256 locks, and strict zero-forced-negatives vetting.</p>
    </div>
  </div>

  <h2>3. Headline Bayesian Prevalence Constraints (k = 0)</h2>
  <table>
    <thead><tr><th>Cohort</th><th class="num">N<sub>raw</sub></th><th class="num">N<sub>eff</sub></th><th class="num">k</th><th class="num">Jeffreys f<sub>95</sub></th><th class="num">Uniform f<sub>95</sub></th></tr></thead>
    <tbody>{''.join(tbl_rows)}</tbody>
  </table>

  <div class="two-col">
    <div>
      <h2>4a. Fine-Channel EIRP Rate Curve (1,100 Stars)</h2>
      <table>
        <thead><tr><th>EIRP Threshold</th><th class="num">n<sub>raw</sub></th><th class="num">n<sub>eff</sub></th><th class="num">Jeffreys f<sub>95</sub></th></tr></thead>
        <tbody>{frc_rows}</tbody>
      </table>
      <p style="font-size:7.6pt;color:#475569;">Min EIRP = {syn['fine_eirp_min_gw']:.3f} GW · Median = {syn['fine_eirp_median_gw']:.1f} GW · P90 = {syn['fine_eirp_p90_gw']:.1f} GW.</p>
    </div>
    <div>
      <h2>4b. Sub-ms E<sub>iso</sub> Rate Curve (1,100 Stars)</h2>
      <table>
        <thead><tr><th>E<sub>iso</sub> Threshold</th><th class="num">n<sub>raw</sub></th><th class="num">n<sub>eff</sub></th><th class="num">Jeffreys f<sub>95</sub></th></tr></thead>
        <tbody>{src_rows}</tbody>
      </table>
      <p style="font-size:7.6pt;color:#475569;">Min E<sub>iso</sub> = {syn['subms_e_iso_min_tj']:.3f} TJ · Median = {syn['subms_e_iso_median_tj']:.1f} TJ · P90 = {syn['subms_e_iso_p90_tj']:.1f} TJ.</p>
    </div>
  </div>

  <div class="page-break"></div>
  <h2>5. Figures — Sky Footprint, Milestones &amp; Sensitivity</h2>
  {fig_html[0]}
  {fig_html[1]}
  {fig_html[2]}

  <div class="page-break"></div>
  <h2>6. Figures — Trigger Audit, Calibration &amp; Literature Comparison</h2>
  {fig_html[3]}
  {fig_html[4]}
  {fig_html[5]}

  <h2>7. Data Availability &amp; Reproducibility</h2>
  <p>Five machine-readable table trios (<code>table1–table5</code> in CSV, FITS binary table, and CDS/AAS MRT formats; 15 files total) plus <code>VizieR_ReadMe.txt</code> accompany this preprint in <code>publication/tables/</code>. All 40 campaign SHA-256 locks, verification scripts, and deterministic arXiv source bundle are preserved immutably in the companion repository (<code>external_contacts = 0</code>).</p>
</body>
</html>
"""


def build_deterministic_tarball(tex_path: Path, out_tar: Path) -> None:
    members: list[tuple[str, bytes]] = [
        (TEX_NAME, tex_path.read_bytes()),
        ("VizieR_ReadMe.txt", (PUB / "tables/VizieR_ReadMe.txt").read_bytes()),
    ]
    for fn, _ in FIG_FILES:
        members.append((fn, (FIG / fn).read_bytes()))
    members.sort(key=lambda x: x[0])

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for arcname, data in members:
            ti = tarfile.TarInfo(name=arcname)
            ti.size = len(data)
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            ti.mode = 0o644
            tf.addfile(ti, io.BytesIO(data))
    with out_tar.open("wb") as f:
        with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as gz:
            gz.write(buf.getvalue())


def main() -> int:
    PUB.mkdir(parents=True, exist_ok=True)
    syn = json.loads((RES / "N63_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))

    tex_path = PUB / TEX_NAME
    tex_path.write_text(build_tex(syn), encoding="utf-8")

    pdf_path = PUB / PDF_NAME
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(build_html(syn))
        html_path = Path(tmp.name)
    try:
        cmd = [
            "chromium",
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            f"file://{html_path}",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not pdf_path.exists():
            raise RuntimeError(f"Chromium failed ({res.returncode}): {res.stderr}")
    finally:
        html_path.unlink(missing_ok=True)

    tar_path = PUB / TAR_NAME
    build_deterministic_tarball(tex_path, tar_path)
    print(f"[OK] Built {PDF_NAME} ({pdf_path.stat().st_size} B), {TEX_NAME} ({tex_path.stat().st_size} B), {TAR_NAME} ({tar_path.stat().st_size} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
