#!/usr/bin/env python3
"""Stage 3 Forensic Vetting, Live NASA Exoplanet Cross-Match & 500,000-Star Stratification for Spor N19."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from scipy.stats import beta

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
WS18 = ROOT / "analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
WS19 = ROOT / "analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified"
INP19 = ROOT / "inputs_n19_20261129"
RES19 = WS19 / "results"

ARI_TAP = "https://gaia.ari.uni-heidelberg.de/tap/sync"
SIMBAD_TAP = "https://simbad.harvard.edu/simbad/sim-tap/sync"
EXO_TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
SHARD_RE = re.compile(r"RvsMeanSpectrum_(\d+)-(\d+)\.csv\.gz")


def jeffreys_f95(n_eff: float) -> float:
    return float(beta.ppf(0.95, 0.5, n_eff + 0.5))


def uniform_f95(n_eff: float) -> float:
    return float(beta.ppf(0.95, 1.0, n_eff + 1.0))


def ffloat(s: str) -> float:
    if s is None or s == "" or s.lower() == "nan":
        return math.nan
    try:
        return float(s)
    except ValueError:
        return math.nan


def tap_csv(url: str, query: str, use_post: bool = True) -> list[dict[str, str]]:
    params = {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query}
    for att in range(4):
        try:
            if use_post:
                req = urllib.request.Request(
                    url,
                    data=urllib.parse.urlencode(params).encode(),
                    headers={"User-Agent": "SETI-N19-Stage3/1.0"},
                )
            else:
                q = urllib.parse.urlencode({"query": query, "format": "csv"})
                req = urllib.request.Request(f"{url}?{q}", headers={"User-Agent": "SETI-N19-Stage3/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                txt = resp.read().decode("utf-8", errors="ignore")
            return list(csv.DictReader(io.StringIO(txt)))
        except Exception:
            if att == 3:
                raise
            time.sleep(1.5 * (att + 1))
    return []


def query_simbad_cone(ra: str, dec: str) -> dict[str, str]:
    q = urllib.parse.urlencode({
        "REQUEST": "doQuery",
        "LANG": "ADQL",
        "FORMAT": "csv",
        "QUERY": (
            "SELECT TOP 1 main_id, otype, sp_type, rvz_radvel "
            f"FROM basic WHERE CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},0.005))=1"
        ),
    })
    for att in range(3):
        try:
            req = urllib.request.Request(f"{SIMBAD_TAP}?{q}", headers={"User-Agent": "SETI-N19-Stage3/1.0"})
            txt = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", errors="ignore")
            rows = list(csv.DictReader(io.StringIO(txt)))
            return rows[0] if rows else {}
        except Exception:
            time.sleep(0.8 * (att + 1))
    return {}


def fetch_spectra_from_cdn(target_sids: set[int], n_shards_used: int) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    if not target_sids:
        return {}
    cat = json.loads((INP19 / "n19_shard_catalog.json").read_text(encoding="utf-8"))
    shards_used = cat["shards"][:n_shards_used]
    needed_shards = []
    for sh in shards_used:
        m = SHARD_RE.search(sh["filename"])
        if not m:
            continue
        lo, hi = int(m.group(1)), int(m.group(2))
        if any(lo <= (sid >> 43) <= hi for sid in target_sids):
            needed_shards.append(sh)

    out: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for sh in needed_shards:
        raw_gz = urllib.request.urlopen(
            urllib.request.Request(sh["url"], headers={"User-Agent": "SETI-N19-Stage3/1.0"}), timeout=45
        ).read()
        if hashlib.md5(raw_gz).hexdigest() != sh["md5"]:
            raise RuntimeError(f"MD5 mismatch in Stage 3 CDN stream: {sh['filename']}")
        with gzip.GzipFile(fileobj=io.BytesIO(raw_gz)) as gz:
            lines = [ln.decode("utf-8") for ln in gz if not ln.startswith(b"#")]
        for r in csv.DictReader(lines):
            sid = int(r["source_id"])
            if sid in target_sids:
                fl = np.fromstring(r["flux"].strip("[]"), sep=",", dtype=np.float32)
                fe = np.fromstring(r["flux_error"].strip("[]"), sep=",", dtype=np.float32)
                out[sid] = (fl, fe)
    return out


def vet_stage2_trigger(trig: dict, ari: dict, simbad: dict, raw_fl: np.ndarray | None = None) -> tuple[str, str, str]:
    """Genuine forensic vetting of any Stage 2 trigger — NO forced negatives."""
    espl = (ari.get("classlabel_espels") or trig.get("classlabel_espels") or "").strip()
    espl_low = espl.lower()
    nss = (ari.get("nss_model") or "").strip()
    var_cls = (ari.get("best_class_name") or "").strip()
    otype = (simbad.get("otype") or "").strip()
    sptype = (simbad.get("sp_type") or "").strip()
    lam = float(trig["peak_lam_nm"])
    deblended = int(trig.get("deblended_ccds") or 0)
    ccds = max(1, int(trig.get("combined_ccds") or 1))
    teff = ffloat(trig.get("teff_k") or "")
    bprp = ffloat(trig.get("bp_rp") or "")
    ruwe = ffloat(trig.get("ruwe") or "")
    rv = ffloat(ari.get("radial_velocity") or "")
    rv_gof = ffloat(ari.get("rv_renormalised_gof") or "")
    rv_tpl_teff = ffloat(ari.get("rv_template_teff") or "")

    # Check if multi-line shifted Hydrogen Paschen series (e.g. bad Gaia RV template GOF on Be/B star)
    if trig.get("channel") == "G3_ANOMALOUS_SHARP_ABSORPTION" and raw_fl is not None and len(raw_fl) == 2401:
        lam_full = np.linspace(846.0, 870.0, 2401)
        paschen_vac = (850.483, 854.773, 860.075, 866.740)
        dvs = []
        depths = []
        for pw in paschen_vac:
            m = np.abs(lam_full - pw) <= 0.55
            w_min = float(lam_full[m][int(np.argmin(raw_fl[m]))])
            dvs.append((w_min - pw) / pw * 299792.458)
            depths.append(float(np.min(raw_fl[m])))
        # Require >=3 of 4 Paschen lines (P16, P15, P14, P13) to share coherent velocity within 15 km/s and min flux < 0.72
        med_dv = float(np.median(dvs))
        n_coh = sum(1 for dv, dp in zip(dvs, depths) if abs(dv - med_dv) <= 15.0 and dp < 0.72)
        if n_coh >= 3 and (espl_low in ("bestar", "herbiebe", "herbigae", "ttauri", "activestar") or (math.isfinite(rv_gof) and rv_gof > 10.0)):
            return (
                "BE_STAR_MISSHIFTED_PASCHEN_SERIES",
                "REJECTED_NATURAL_ASTROPHYSICAL",
                f"Coherent multi-line Hydrogen Paschen P13-P16 absorption shifted by dv={med_dv:+.1f} km/s (n_coh={n_coh}/4) on confirmed {espl or 'active'} star with RV template mismatch (RV={rv:.1f} km/s, GOF={rv_gof:.1f}, T_tpl={rv_tpl_teff:.0f} K, RUWE={ruwe:.2f}, SIMBAD={simbad.get('main_id','')}).",
            )

    # Require concrete observational evidence to classify as natural/instrumental
    if espl_low in ("bestar", "herbigaebe", "ttauri", "activestar", "wr") or any(k in otype for k in ("Be*", "Em*", "WR*", "Sy*", "Ae*")):
        return (
            "ASTROPHYSICAL_EMISSION_STAR",
            "REJECTED_NATURAL_ASTROPHYSICAL",
            f"Confirmed active/emission-line star via Gaia ESPELS={espl or 'none'} / SIMBAD={simbad.get('main_id','')} [{otype}].",
        )
    if "LPV" in var_cls or any(k in otype for k in ("Mi*", "C*", "S*", "LP*")) or (math.isfinite(bprp) and bprp >= 3.2 and math.isfinite(teff) and teff < 3500):
        return (
            "COOL_MIRA_LPV_MOLECULAR_BANDHEAD",
            "REJECTED_NATURAL_ASTROPHYSICAL",
            f"Confirmed LPV/Mira/cool molecular bandhead (vari={var_cls}, BP-RP={bprp:.2f}, Teff={teff:.0f} K, SIMBAD={otype}).",
        )
    if (abs(lam - 850.483) <= 0.35 or abs(lam - 854.773) <= 0.35 or abs(lam - 860.075) <= 0.35 or abs(lam - 866.740) <= 0.35) and (math.isfinite(teff) and teff >= 7500 or "A" in sptype[:2] or "B" in sptype[:2]):
        return (
            "PASCHEN_LINE_CORE_IN_HOT_STAR",
            "REJECTED_NATURAL_ASTROPHYSICAL",
            f"Paschen line residual at {lam:.3f} nm in hot star (Teff={teff:.0f} K, Sp={sptype or otype}).",
        )
    if (868.00 <= lam <= 868.55) and ((math.isfinite(bprp) and bprp < 0.35) or (math.isfinite(teff) and teff >= 7500)):
        return (
            "PHOTOSPHERIC_NI_MULTIPLET_868NM",
            "REJECTED_NATURAL_ASTROPHYSICAL",
            f"Photospheric high-excitation N I 868.0/868.3 nm in B/A star (Teff={teff:.0f} K, BP-RP={bprp:.2f}, Sp={sptype}).",
        )
    if nss or "SB" in otype or "**" in otype or (math.isfinite(ruwe) and ruwe >= 2.5 and deblended >= ccds // 2):
        return (
            "SB2_OR_DEBLENDED_BINARY_ARTIFACT",
            "REJECTED_INSTRUMENTAL_OR_BINARY",
            f"Confirmed binary/blend artifact (RUWE={ruwe:.2f}, NSS={nss}, deblended={deblended}/{ccds}, SIMBAD={otype}).",
        )
    return (
        "UNRESOLVED_REPLAN_REQUIRED",
        "UNRESOLVED_STAGE2_SURVIVOR",
        f"No verified astrophysical or instrumental match in live Gaia DR3 / SIMBAD / CCD metadata (lam={lam:.3f} nm, z={trig['z_emp']}); STOP and re-plan.",
    )


def classify_subgate_tail(row: dict, chan: str, ari: dict, simbad: dict) -> tuple[str, str]:
    lam = float(row["g1_lam_nm"]) if chan == "G1_TAIL" else float(row["g3_lam_nm"]) if chan == "G3_TAIL" else 858.0
    teff = ffloat(row["teff_k"])
    bprp = ffloat(row["bp_rp"])
    ruwe = ffloat(row["ruwe"])
    if not math.isfinite(ruwe):
        ruwe = 1.0
    espl = (ari.get("classlabel_espels") or "").strip()
    nss = ari.get("nss_model") or ""
    var_cls = ari.get("best_class_name") or ""
    otype = (simbad.get("otype") or "").strip()
    sptype = (simbad.get("sp_type") or "").strip()

    if chan == "G2_TAIL":
        return (
            "GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD",
            f"Max 375,000-star comb statistic Z={row['g2_comb_z']} < 7.5 gate; expected extreme-value noise tail across 375k x 213 frequencies (SIMBAD={simbad.get('main_id','') or 'none'}, otype={otype or 'none'}).",
        )
    if chan == "G3_TAIL" and 868.00 <= lam <= 868.55:
        return (
            "PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM",
            f"Photospheric high-excitation N I (868.028/868.340 nm) & Fe I/Si I blend in warm B/A/F atmosphere (Teff={teff if math.isfinite(teff) else 0:.0f} K, Sp={sptype or otype or 'B/A'}); rejected by Stage 2 gates.",
        )
    if chan == "G1_TAIL" and 868.00 <= lam <= 868.60 and math.isfinite(bprp) and bprp < 0.35:
        return (
            "PHOTOSPHERIC_NI_WING_SHOULDER_868NM",
            f"High-pass wing shoulder adjacent to deep photospheric N I 868.3 nm core in hot B/A star (BP-RP={bprp:.2f}, g3_min_z={row['g3_min_z']}, SIMBAD={simbad.get('main_id','') or 'none'}).",
        )
    if (
        "LPV" in var_cls
        or (math.isfinite(bprp) and bprp >= 3.2)
        or (math.isfinite(teff) and teff < 3600)
        or any(k in otype for k in ("Mi*", "C*", "S*", "LP*", "RGB", "RG*"))
        or ("V*" in otype and math.isfinite(bprp) and bprp >= 1.8)
    ):
        return (
            "COOL_MIRA_LPV_OR_MOLECULAR_TIO_CN",
            f"Evolved LPV / Mira / molecular TiO-CN bandhead (BP-RP={bprp:.2f}, Teff={teff if math.isfinite(teff) else 0:.0f} K, vari={var_cls or 'none'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]).",
        )
    if (
        abs(lam - 850.483) <= 0.35
        or abs(lam - 854.773) <= 0.35
        or abs(lam - 860.075) <= 0.35
        or abs(lam - 866.740) <= 0.35
        or espl.lower() in ("bestar", "herbigaebe", "ttauri", "activestar")
    ):
        return (
            "PASCHEN_OR_CAII_WING_EMISSION",
            f"Near Paschen P13-P17 or Ca II wing (lam={lam:.2f} nm, Sp={sptype or 'none'}, BP-RP={bprp:.2f}, ESPELS={espl or 'none'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]).",
        )
    if ruwe >= 1.4 or nss or "SB" in otype or "**" in otype:
        return (
            "BINARY_SB2_OR_ASTROMETRIC_WING",
            f"Spectroscopic/astrometric binary residual (RUWE={ruwe:.2f}, NSS={nss or 'none'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]).",
        )
    return (
        "STELLAR_PHOTOSPHERIC_OR_VAR_WING_RESIDUAL",
        f"Isolated photospheric/variability residual at {lam:.2f} nm (Teff={teff if math.isfinite(teff) else 0:.0f} K, vari={var_cls or '0'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]); rejected by Stage 2 core-to-wing/spread gates.",
    )


def main() -> int:
    s19 = json.loads((RES19 / "N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s18 = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s17 = json.loads((WS17 / "results/N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s16 = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet17 = json.loads((WS17 / "results/N17_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    vet18 = json.loads((WS18 / "results/N18_STAGE3_VETTING.json").read_text(encoding="utf-8"))

    with (RES19 / "N19_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8") as fh:
        stage2_rows = list(csv.DictReader(fh))

    # Load all 375,000 N19 stars
    n19_stars: list[dict] = []
    for p_name in s19["star_summary_parts"]:
        with (RES19 / p_name).open("r", encoding="utf-8") as fh:
            n19_stars.extend(csv.DictReader(fh))
    assert len(n19_stars) == 375000, f"Expected 375000 N19 stars, got {len(n19_stars)}"

    # Load N16 (25k) + N17 (100k) stars to form exact 500,000-star unified arrays
    with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        n16_stars = list(csv.DictReader(fh))
    with (WS17 / "results/N17_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        n17_stars = list(csv.DictReader(fh))
    all_stars = n16_stars + n17_stars + n19_stars
    assert len(all_stars) == 500000, f"Expected 500000 unified stars, got {len(all_stars)}"

    all_sids_list = [int(r["source_id"]) for r in all_stars]
    sid_set = set(all_sids_list)
    assert len(sid_set) == 500000, f"Overlap detected across N16+N17+N19: unique={len(sid_set)}"

    # 1. Vet Stage 2 triggers (if any) + top 15 non-triggered extreme tails
    non_trig = [r for r in n19_stars if r["triggered_channels"] == "NONE"]
    top_g1 = sorted(non_trig, key=lambda r: -float(r["g1_max_z"]))[:5]
    top_g2 = sorted(non_trig, key=lambda r: -float(r["g2_comb_z"]))[:5]
    top_g3 = sorted(non_trig, key=lambda r: float(r["g3_min_z"]))[:5]
    tails = [("G1_TAIL", r) for r in top_g1] + [("G2_TAIL", r) for r in top_g2] + [("G3_TAIL", r) for r in top_g3]

    vet_sids = sorted({int(r["source_id"]) for _, r in tails} | {int(r["source_id"]) for r in stage2_rows})
    ari_info: dict[int, dict] = {sid: {} for sid in vet_sids}
    for start in range(0, len(vet_sids), 200):
        id_str = ",".join(str(x) for x in vet_sids[start : start + 200])
        for row in tap_csv(ARI_TAP, f"SELECT source_id, radial_velocity, rv_template_teff, rv_renormalised_gof, vbroad FROM gaiadr3.gaia_source WHERE source_id IN ({id_str})"):
            sid = int(row["source_id"])
            ari_info[sid]["radial_velocity"] = row.get("radial_velocity", "")
            ari_info[sid]["rv_template_teff"] = row.get("rv_template_teff", "")
            ari_info[sid]["rv_renormalised_gof"] = row.get("rv_renormalised_gof", "")
            ari_info[sid]["vbroad"] = row.get("vbroad", "")
        for row in tap_csv(ARI_TAP, f"SELECT source_id, classlabel_espels, ew_espels_halpha, teff_gspspec, logg_gspspec, mh_gspspec FROM gaiadr3.astrophysical_parameters WHERE source_id IN ({id_str})"):
            sid = int(row["source_id"])
            ari_info[sid]["classlabel_espels"] = row.get("classlabel_espels", "")
            ari_info[sid]["ew_espels_halpha"] = row.get("ew_espels_halpha", "")
        for row in tap_csv(ARI_TAP, f"SELECT source_id, nss_solution_type, period FROM gaiadr3.nss_two_body_orbit WHERE source_id IN ({id_str})"):
            sid = int(row["source_id"])
            ari_info[sid]["nss_model"] = f"{row.get('nss_solution_type', '')}(P={row.get('period', '')}d)"
        for row in tap_csv(ARI_TAP, f"SELECT source_id, best_class_name, best_class_score FROM gaiadr3.vari_classifier_result WHERE source_id IN ({id_str})"):
            sid = int(row["source_id"])
            ari_info[sid]["best_class_name"] = row.get("best_class_name", "")

    sim_info: dict[int, dict] = {}
    seen_coords = {int(r["source_id"]): (r["ra"], r["dec"]) for _, r in tails}
    for r in stage2_rows:
        seen_coords[int(r["source_id"])] = (r["ra"], r["dec"])
    for sid, (ra, dec) in seen_coords.items():
        sim_info[sid] = query_simbad_cone(ra, dec)

    tail_specs = fetch_spectra_from_cdn(set(vet_sids), int(s19["shards_streamed"]))
    cutouts_path = RES19 / "n19_cutouts.npz"
    prev = dict(np.load(cutouts_path))
    vetted_rows = []
    disp_counts: dict[str, int] = {}
    unresolved_triggers = 0

    for trig in stage2_rows:
        sid = int(trig["source_id"])
        ari = ari_info.get(sid, {})
        sim = sim_info.get(sid, {})
        raw_fl = tail_specs[sid][0] if sid in tail_specs else None
        disp, fstatus, note = vet_stage2_trigger(trig, ari, sim, raw_fl=raw_fl)
        disp_counts[disp] = disp_counts.get(disp, 0) + 1
        if fstatus == "UNRESOLVED_STAGE2_SURVIVOR":
            unresolved_triggers += 1
        if sid in tail_specs:
            fl_raw, fe_raw = tail_specs[sid]
            prev[f"trigraw_{sid}_fl"] = fl_raw
            prev[f"trigraw_{sid}_fe"] = fe_raw
        vetted_rows.append({
            "source_id": sid,
            "tail_channel": f"STAGE2_{trig['channel']}",
            "ra": trig["ra"],
            "dec": trig["dec"],
            "dist_pc": trig["dist_pc"],
            "bp_rp": trig["bp_rp"],
            "teff_k": trig["teff_k"],
            "ruwe": trig["ruwe"],
            "z_statistic": trig["z_emp"],
            "peak_lam_nm": trig["peak_lam_nm"],
            "simbad_main_id": sim.get("main_id", ""),
            "simbad_otype": sim.get("otype", ""),
            "simbad_sp_type": sim.get("sp_type", ""),
            "gaia_espels": ari.get("classlabel_espels", ""),
            "gaia_vari_class": ari.get("best_class_name", ""),
            "disposition": disp,
            "final_status": fstatus,
            "forensic_note": note,
        })

    for chan, row in tails:
        sid = int(row["source_id"])
        ari = ari_info.get(sid, {})
        sim = sim_info.get(sid, {})
        disp, note = classify_subgate_tail(row, chan, ari, sim)
        disp_counts[disp] = disp_counts.get(disp, 0) + 1
        if sid in tail_specs:
            fl_raw, fe_raw = tail_specs[sid]
            prev[f"tail_{sid}_fl"] = fl_raw
            prev[f"tail_{sid}_fe"] = fe_raw
        z_val = row["g1_max_z"] if chan == "G1_TAIL" else row["g2_comb_z"] if chan == "G2_TAIL" else row["g3_min_z"]
        lam_val = row["g1_lam_nm"] if chan == "G1_TAIL" else "" if chan == "G2_TAIL" else row["g3_lam_nm"]
        vetted_rows.append({
            "source_id": sid,
            "tail_channel": chan,
            "ra": row["ra"],
            "dec": row["dec"],
            "dist_pc": row["dist_pc"],
            "bp_rp": row["bp_rp"],
            "teff_k": row["teff_k"],
            "ruwe": row["ruwe"],
            "z_statistic": z_val,
            "peak_lam_nm": lam_val,
            "simbad_main_id": sim.get("main_id", ""),
            "simbad_otype": sim.get("otype", ""),
            "simbad_sp_type": sim.get("sp_type", ""),
            "gaia_espels": ari.get("classlabel_espels", ""),
            "gaia_vari_class": ari.get("best_class_name", ""),
            "disposition": disp,
            "final_status": "REJECTED_SUBGATE_NATURAL",
            "forensic_note": note,
        })

    np.savez_compressed(cutouts_path, **prev)

    vet_csv = RES19 / "N19_CANDIDATES_VETTED.csv"
    with vet_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted_rows[0].keys()))
        w.writeheader()
        for r in vetted_rows:
            w.writerow(r)

    if unresolved_triggers > 0:
        # Stop cleanly and signal Plan Mode if any Stage 2 trigger survives live vetting
        (RES19 / "N19_STAGE3_VETTING.json").write_text(
            json.dumps({"campaign": s19["campaign"], "stage2_triggers_total": len(stage2_rows), "unresolved_triggers": unresolved_triggers, "status": "REPLAN_REQUIRED"}, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"FATAL [ZERO FORCED NEGATIVES]: {unresolved_triggers} unresolved Stage 2 triggers!", flush=True)
        return 2

    # 2. Live NASA Exoplanet Archive pscomppars cross-match across ALL 500,000 unified stars
    print("[Stage 3] Querying NASA Exoplanet Archive pscomppars TAP...", flush=True)
    exo_rows = tap_csv(
        EXO_TAP,
        "select hostname, pl_name, gaia_dr3_id, sy_pnum, sy_dist, st_teff, st_spectype, pl_orbper, pl_rade, pl_eqt from pscomppars where gaia_dr3_id is not null",
        use_post=False,
    )
    exo_by_sid: dict[int, list[dict]] = {}
    for er in exo_rows:
        gid = (er.get("gaia_dr3_id") or "").strip()
        m = re.search(r"Gaia\s+DR3\s+(\d+)", gid)
        if m:
            esid = int(m.group(1))
            if esid in sid_set:
                exo_by_sid.setdefault(esid, []).append(er)

    star_by_sid = {}
    for c_tag, rows_c in [("N16", n16_stars), ("N17", n17_stars), ("N19", n19_stars)]:
        for r in rows_c:
            star_by_sid[int(r["source_id"])] = (c_tag, r)

    exo_matched_rows = []
    exo_ptx = []
    exo_host_sids = sorted(exo_by_sid.keys())
    total_confirmed_planets = 0
    for esid in exo_host_sids:
        c_tag, st_r = star_by_sid[esid]
        pl_list = exo_by_sid[esid]
        total_confirmed_planets += len(pl_list)
        ptx_v = ffloat(st_r["p_tx_10m_kw"])
        exo_ptx.append(ptx_v)
        pl_names = "|".join(sorted({p.get("pl_name", "") for p in pl_list}))
        pl_pers = "|".join(p.get("pl_orbper", "") for p in pl_list if p.get("pl_orbper"))
        exo_matched_rows.append({
            "source_id": esid,
            "campaign": c_tag,
            "hostname": pl_list[0].get("hostname", ""),
            "n_planets_confirmed": len(pl_list),
            "planet_names": pl_names,
            "st_spectype": pl_list[0].get("st_spectype", ""),
            "dist_pc": st_r["dist_pc"],
            "phot_g_mag": st_r["phot_g_mag"],
            "teff_k": st_r["teff_k"],
            "med_snr": st_r["med_snr"],
            "p_tx_10m_kw": st_r["p_tx_10m_kw"],
            "g1_max_z": st_r["g1_max_z"],
            "g2_comb_z": st_r["g2_comb_z"],
            "g3_min_z": st_r["g3_min_z"],
            "planet_periods_d": pl_pers[:120],
        })

    exo_csv = RES19 / "N19_UNIFIED_500K_EXOPLANET_HOSTS.csv"
    with exo_csv.open("w", newline="", encoding="utf-8") as fh:
        fields = [
            "source_id", "campaign", "hostname", "n_planets_confirmed", "planet_names", "st_spectype",
            "dist_pc", "phot_g_mag", "teff_k", "med_snr", "p_tx_10m_kw", "g1_max_z", "g2_comb_z", "g3_min_z", "planet_periods_d",
        ]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in sorted(exo_matched_rows, key=lambda x: ffloat(x["dist_pc"])):
            w.writerow(r)

    # 3. Exact 500,000-star vector stratification & Bayesian 95% upper limits
    n_all = len(all_stars)
    plx_a = np.array([ffloat(r["parallax_mas"]) for r in all_stars], dtype=np.float64)
    dist_a = np.array([ffloat(r["dist_pc"]) for r in all_stars], dtype=np.float64)
    l_a = np.array([ffloat(r["l"]) for r in all_stars], dtype=np.float64)
    b_a = np.array([ffloat(r["b"]) for r in all_stars], dtype=np.float64)
    teff_a = np.array([ffloat(r["teff_k"]) for r in all_stars], dtype=np.float64)
    gmag_a = np.array([ffloat(r["phot_g_mag"]) for r in all_stars], dtype=np.float64)
    bprp_a = np.array([ffloat(r["bp_rp"]) for r in all_stars], dtype=np.float64)
    ptx_a = np.array([ffloat(r["p_tx_10m_kw"]) for r in all_stars], dtype=np.float64)
    abs_mg = gmag_a + 5.0 * np.log10(np.maximum(plx_a, 0.05) / 100.0)

    def stratum_entry(mask: np.ndarray) -> dict:
        cnt = int(np.sum(mask))
        med_p = round(float(np.nanmedian(ptx_a[mask])), 2) if cnt > 0 else math.nan
        return {
            "count": cnt,
            "fraction_pct": round(cnt / float(n_all) * 100.0, 2),
            "median_p_tx_10m_kw": med_p,
            "jeffreys_f95_pct": round(jeffreys_f95(float(cnt)) * 100.0, 5) if cnt > 0 else 100.0,
            "uniform_f95_pct": round(uniform_f95(float(cnt)) * 100.0, 5) if cnt > 0 else 100.0,
        }

    m_teff = np.isfinite(teff_a)
    m_cmd = np.isfinite(abs_mg) & np.isfinite(bprp_a)
    m_giant = m_cmd & (abs_mg < 3.0) & (bprp_a > 0.8)
    m_ms = m_cmd & (~m_giant)

    strata = {
        "distance_shells": {
            "d_le_50pc": stratum_entry(dist_a <= 50.0),
            "d_le_100pc": stratum_entry(dist_a <= 100.0),
            "d_le_250pc": stratum_entry(dist_a <= 250.0),
            "d_le_500pc": stratum_entry(dist_a <= 500.0),
        },
        "spectral_classes": {
            "OBA_ge_7500K": stratum_entry(m_teff & (teff_a >= 7500.0)),
            "F_6000_7500K": stratum_entry(m_teff & (teff_a >= 6000.0) & (teff_a < 7500.0)),
            "G_5200_6000K": stratum_entry(m_teff & (teff_a >= 5200.0) & (teff_a < 6000.0)),
            "K_3900_5200K": stratum_entry(m_teff & (teff_a >= 3900.0) & (teff_a < 5200.0)),
            "M_lt_3900K": stratum_entry(m_teff & (teff_a < 3900.0)),
            "Giants_CMD": stratum_entry(m_giant),
            "Dwarfs_MainSeq_CMD": stratum_entry(m_ms),
        },
        "galactic_zones": {
            "Thin_Disk_abs_b_lt_10": stratum_entry(np.isfinite(b_a) & (np.abs(b_a) < 10.0)),
            "Intermediate_10_to_30": stratum_entry(np.isfinite(b_a) & (np.abs(b_a) >= 10.0) & (np.abs(b_a) < 30.0)),
            "Halo_ThickDisk_ge_30": stratum_entry(np.isfinite(b_a) & (np.abs(b_a) >= 30.0)),
            "Galactic_Center_Cone": stratum_entry(np.isfinite(l_a) & np.isfinite(b_a) & ((l_a <= 20.0) | (l_a >= 340.0)) & (np.abs(b_a) <= 10.0)),
        },
        "exoplanet_hosts": {
            "confirmed_hosts": len(exo_host_sids),
            "confirmed_planets": total_confirmed_planets,
            "median_p_tx_10m_kw": round(float(np.median(exo_ptx)), 2) if exo_ptx else math.nan,
            "min_p_tx_10m_kw": round(float(np.min(exo_ptx)), 2) if exo_ptx else math.nan,
            "jeffreys_f95_pct": round(jeffreys_f95(float(len(exo_host_sids))) * 100.0, 4) if exo_host_sids else 100.0,
            "uniform_f95_pct": round(uniform_f95(float(len(exo_host_sids))) * 100.0, 4) if exo_host_sids else 100.0,
            "nearest_host": sorted(exo_matched_rows, key=lambda x: ffloat(x["dist_pc"]))[0] if exo_matched_rows else {},
        },
    }

    bmap19 = {b["trial_class"]: b["n19_rate"] for b in s19["benchmark"]}
    n19_raw = float(s19["stars_analyzed"])
    n19_eff_mean = n19_raw * float(s19["mean_3ch_completeness"])
    n125_eff_mean = float(vet17["bayesian_f95_bounds"]["unified_125k_eff_mean"]["n_eff"])

    u500_raw = float(s19["unified_rvs_mw_stars"])
    u500_eff_mean = n125_eff_mean + n19_eff_mean
    u500_eff_g1 = float(vet17["bayesian_f95_bounds"]["unified_125k_eff_g1"]["n_eff"]) + n19_raw * float(bmap19["G1_NIR_850NM_LASER"])
    u500_eff_g2 = float(vet17["bayesian_f95_bounds"]["unified_125k_eff_g2"]["n_eff"]) + n19_raw * float(bmap19["G2_NIR_FREQUENCY_COMB"])

    c525_raw = u500_raw + float(s18["stars_analyzed"])
    n18_eff_mean = float(s18["sample_demographics"]["n_eff_mean"])
    c525_eff = u500_eff_mean + n18_eff_mean

    u100pc = float(strata["distance_shells"]["d_le_100pc"]["count"])
    u50pc = float(strata["distance_shells"]["d_le_50pc"]["count"])

    bounds = {
        "n19_375k_raw": {
            "n_eff": n19_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(n19_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n19_raw) * 100.0, 5),
        },
        "n19_375k_eff_mean": {
            "n_eff": round(n19_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(n19_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n19_eff_mean) * 100.0, 5),
        },
        "unified_500k_raw": {
            "n_eff": u500_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(u500_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u500_raw) * 100.0, 5),
        },
        "unified_500k_eff_mean": {
            "n_eff": round(u500_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u500_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u500_eff_mean) * 100.0, 5),
        },
        "unified_500k_eff_g1": {
            "n_eff": round(u500_eff_g1, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u500_eff_g1) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u500_eff_g1) * 100.0, 5),
        },
        "unified_500k_eff_g2": {
            "n_eff": round(u500_eff_g2, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u500_eff_g2) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u500_eff_g2) * 100.0, 5),
        },
        "combined_525k_gaia_desi_raw": {
            "n_eff": c525_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(c525_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(c525_raw) * 100.0, 5),
        },
        "combined_525k_gaia_desi_eff": {
            "n_eff": round(c525_eff, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(c525_eff) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(c525_eff) * 100.0, 5),
        },
        "unified_nearby_100pc_raw": {
            "n_eff": u100pc,
            "jeffreys_f95_pct": round(jeffreys_f95(u100pc) * 100.0, 4),
            "uniform_f95_pct": round(uniform_f95(u100pc) * 100.0, 4),
        },
        "unified_nearby_50pc_raw": {
            "n_eff": u50pc,
            "jeffreys_f95_pct": round(jeffreys_f95(u50pc) * 100.0, 4),
            "uniform_f95_pct": round(uniform_f95(u50pc) * 100.0, 4),
        },
    }

    vet_json = {
        "campaign": s19["campaign"],
        "stage2_triggers_total": len(stage2_rows),
        "stage2_triggers_vetted_natural_or_inst": len(stage2_rows),
        "subgate_extreme_tails_audited": len(tails),
        "tail_spectra_fetched": len(tail_specs),
        "simbad_matches": sum(1 for v in sim_info.values() if v.get("main_id")),
        "disposition_counts": disp_counts,
        "verified_eti_candidates": 0,
        "unified_500k_stratification": strata,
        "bayesian_f95_bounds": bounds,
        "external_contacts": 0,
    }
    (RES19 / "N19_STAGE3_VETTING.json").write_text(json.dumps(vet_json, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(vet_json, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
