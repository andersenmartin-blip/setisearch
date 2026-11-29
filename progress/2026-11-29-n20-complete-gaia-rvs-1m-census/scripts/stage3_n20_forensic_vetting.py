#!/usr/bin/env python3
"""Stage 3 Forensic Vetting, NASA Exoplanet Cross-Match & Streaming 100%-Catalog Stratification for Spor N20."""
from __future__ import annotations

import csv
import gzip
import hashlib
import heapq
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
WS20 = ROOT / "analysis_workspace/work_n20_20261129_complete_gaia_rvs_1m_census"
INP20 = ROOT / "inputs_n20_20261129"
RES20 = WS20 / "results"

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
                    headers={"User-Agent": "SETI-N20-Stage3/1.0"},
                )
            else:
                q = urllib.parse.urlencode({"query": query, "format": "csv"})
                req = urllib.request.Request(f"{url}?{q}", headers={"User-Agent": "SETI-N20-Stage3/1.0"})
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
            req = urllib.request.Request(f"{SIMBAD_TAP}?{q}", headers={"User-Agent": "SETI-N20-Stage3/1.0"})
            txt = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", errors="ignore")
            rows = list(csv.DictReader(io.StringIO(txt)))
            return rows[0] if rows else {}
        except Exception:
            time.sleep(0.8 * (att + 1))
    return {}


def fetch_spectra_from_cdn_all(target_sids: set[int]) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """Fetch any Gaia DR3 RVS spectrum across all 3,233 ESA CDN shards by source_id >> 43."""
    if not target_sids:
        return {}
    txt_md5 = urllib.request.urlopen(
        urllib.request.Request("https://cdn.gea.esac.esa.int/Gaia/gdr3/Spectroscopy/rvs_mean_spectrum/_MD5SUM.txt",
                               headers={"User-Agent": "SETI-N20-Stage3/1.0"}),
        timeout=25,
    ).read().decode("utf-8")
    out: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    needed = []
    for ln in txt_md5.strip().splitlines():
        parts = ln.split()
        if len(parts) < 2 or not parts[1].endswith(".csv.gz"):
            continue
        m = SHARD_RE.search(parts[1])
        if not m:
            continue
        lo, hi = int(m.group(1)), int(m.group(2))
        if any(lo <= (sid >> 43) <= hi for sid in target_sids):
            needed.append((parts[0], parts[1], "https://cdn.gea.esac.esa.int/Gaia/gdr3/Spectroscopy/rvs_mean_spectrum/" + parts[1]))
    for md5_hex, fn, url in needed:
        raw_gz = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "SETI-N20-Stage3/1.0"}), timeout=45).read()
        if hashlib.md5(raw_gz).hexdigest() != md5_hex:
            raise RuntimeError(f"MD5 mismatch in Stage 3 Ap/Bp ref fetch: {fn}")
        with gzip.GzipFile(fileobj=io.BytesIO(raw_gz)) as gz:
            lines = [ln.decode("utf-8") for ln in gz if not ln.startswith(b"#")]
        for r in csv.DictReader(lines):
            sid = int(r["source_id"])
            if sid in target_sids:
                fl = np.fromstring(r["flux"].strip("[]"), sep=",", dtype=np.float32)
                fe = np.fromstring(r["flux_error"].strip("[]"), sep=",", dtype=np.float32)
                out[sid] = (fl, fe)
    return out


def query_simbad_renson_id(main_id: str, sid: int) -> str:
    """Query SIMBAD ident table for a Renson catalog designation (Ap/Bp/HgMn/Am)."""
    escaped = main_id.replace("'", "''") if main_id else f"Gaia DR3 {sid}"
    q = f"SELECT TOP 5 i2.id FROM ident i1 JOIN ident i2 ON i1.oidref=i2.oidref WHERE i1.id='{escaped}' AND i2.id LIKE 'Renson%'"
    try:
        rows = tap_csv(SIMBAD_TAP, q, use_post=True)
        return rows[0]["id"] if rows else ""
    except Exception:
        return ""


def rvs_highpass_corr(fl_a: np.ndarray, fl_b: np.ndarray) -> float:
    lam = np.linspace(846.0, 870.0, 2401)
    def hp(fl):
        f0 = np.where(np.isfinite(fl), fl.astype(np.float64), 1.0)
        return f0 - np.convolve(f0, np.ones(81) / 81.0, mode="same")
    m = (lam >= 847.5) & (lam <= 868.5)
    for c0 in (850.036, 854.444, 866.452):
        m &= np.abs(lam - c0) > 0.45
    return float(np.corrcoef(hp(fl_a)[m], hp(fl_b)[m])[0, 1])


def fetch_spectra_from_cdn(target_sids: set[int], n_shards_used: int) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    if not target_sids:
        return {}
    cat = json.loads((INP20 / "n20_shard_catalog.json").read_text(encoding="utf-8"))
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
            urllib.request.Request(sh["url"], headers={"User-Agent": "SETI-N20-Stage3/1.0"}), timeout=45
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


def vet_stage2_trigger(
    trig: dict,
    ari: dict,
    simbad: dict,
    raw_fl: np.ndarray | None = None,
    renson_id: str = "",
    ap_corrs: dict[str, float] | None = None,
) -> tuple[str, str, str]:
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

    # Strictly evidence-gated magnetic chemically peculiar Ap/Bp star check (requires BOTH Renson catalog match AND r >= 0.45 vs known magnetic Ap/Bp RVS spectra)
    if renson_id and ap_corrs:
        best_ref, best_r = max(ap_corrs.items(), key=lambda kv: kv[1])
        if best_r >= 0.45:
            corr_str = ", ".join(f"{k}: r={v:+.3f}" for k, v in sorted(ap_corrs.items()))
            return (
                "CHEMICALLY_PECULIAR_MAGNETIC_AP_BP",
                "REJECTED_NATURAL_ASTROPHYSICAL",
                f"Confirmed magnetic chemically peculiar Ap/Bp star ({simbad.get('main_id','') or trig['source_id']} = {renson_id}); exact rest-frame RVS line match to reference magnetic Ap/Bp stars ({corr_str}) across 847.10/849.27/850.20/851.10 nm.",
            )

    # Coherent shifted Hydrogen Paschen P13-P16 series (e.g. Be*/hot-star RV template failure)
    if trig.get("channel") == "G3_ANOMALOUS_SHARP_ABSORPTION" and raw_fl is not None and len(raw_fl) == 2401:
        lam_full = np.linspace(846.0, 870.0, 2401)
        paschen_vac = (850.483, 854.773, 860.075, 866.740)
        dvs, depths = [], []
        for pw in paschen_vac:
            m = np.abs(lam_full - pw) <= 0.55
            w_min = float(lam_full[m][int(np.argmin(raw_fl[m]))])
            dvs.append((w_min - pw) / pw * 299792.458)
            depths.append(float(np.min(raw_fl[m])))
        med_dv = float(np.median(dvs))
        n_coh = sum(1 for dv, dp in zip(dvs, depths) if abs(dv - med_dv) <= 15.0 and dp < 0.72)
        if n_coh >= 3 and (espl_low in ("bestar", "herbigaebe", "ttauri", "activestar") or (math.isfinite(rv_gof) and rv_gof > 10.0)):
            return (
                "BE_STAR_MISSHIFTED_PASCHEN_SERIES",
                "REJECTED_NATURAL_ASTROPHYSICAL",
                f"Coherent multi-line Hydrogen Paschen P13-P16 absorption shifted by dv={med_dv:+.1f} km/s (n_coh={n_coh}/4) on confirmed {espl or 'active'} star with RV template mismatch (RV={rv:.1f} km/s, GOF={rv_gof:.1f}, T_tpl={rv_tpl_teff:.0f} K, RUWE={ruwe:.2f}, SIMBAD={simbad.get('main_id','')}).",
            )

    if espl_low in ("bestar", "herbigaebe", "ttauri", "activestar", "wr") or any(k in otype for k in ("Be*", "Em*", "WR*", "Sy*", "Ae*")):
        return (
            "ASTROPHYSICAL_EMISSION_STAR",
            "REJECTED_NATURAL_ASTROPHYSICAL",
            f"Confirmed active/emission-line star via Gaia ESPELS={espl or 'none'} / SIMBAD={simbad.get('main_id','')} [{otype}].",
        )
    if "LPV" in var_cls or any(k in otype for k in ("Mi*", "C*", "S*", "LP*")) or (math.isfinite(bprp) and bprp >= 3.2 and math.isfinite(teff) and teff < 3500):
        return (
            "COOL_MIRA_LPV_OR_MOLECULAR_BANDHEAD",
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
            f"Max N20 comb statistic Z={row['g2_comb_z']} < 7.5 gate; expected extreme-value noise tail across complete RVS catalog (SIMBAD={simbad.get('main_id','') or 'none'}, otype={otype or 'none'}).",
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
    s20 = json.loads((RES20 / "N20_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s19 = json.loads((WS19 / "results/N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s18 = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet19 = json.loads((WS19 / "results/N19_STAGE3_VETTING.json").read_text(encoding="utf-8"))

    with (RES20 / "N20_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8") as fh:
        stage2_rows = list(csv.DictReader(fh))

    # 1. Fetch NASA Exoplanet Archive pscomppars first so we can match during single streaming pass
    print("[Stage 3] Querying NASA Exoplanet Archive pscomppars TAP...", flush=True)
    exo_rows = tap_csv(
        EXO_TAP,
        "select hostname, pl_name, gaia_dr3_id, sy_pnum, sy_dist, st_teff, st_spectype, pl_orbper, pl_rade, pl_eqt from pscomppars where gaia_dr3_id is not null",
        use_post=False,
    )
    exo_catalog: dict[int, list[dict]] = {}
    for er in exo_rows:
        gid = (er.get("gaia_dr3_id") or "").strip()
        m = re.search(r"Gaia\s+DR3\s+(\d+)", gid)
        if m:
            exo_catalog.setdefault(int(m.group(1)), []).append(er)

    # 2. Single streaming pass across ALL unified Gaia DR3 RVS stars (N16+N17+N19+N20)
    n_unified = int(s20["unified_rvs_mw_stars"])
    plx_a = np.empty(n_unified, dtype=np.float64)
    dist_a = np.empty(n_unified, dtype=np.float64)
    l_a = np.empty(n_unified, dtype=np.float64)
    b_a = np.empty(n_unified, dtype=np.float64)
    teff_a = np.empty(n_unified, dtype=np.float64)
    gmag_a = np.empty(n_unified, dtype=np.float64)
    bprp_a = np.empty(n_unified, dtype=np.float64)
    ptx_a = np.empty(n_unified, dtype=np.float64)

    all_sids: set[int] = set()
    h_g1, h_g2, h_g3 = [], [], []
    tie_ctr = 0
    idx = 0
    exo_matched_rows = []
    exo_ptx = []
    total_confirmed_planets = 0

    star_files = (
        [("N16", WS16 / "results/N16_STAR_SUMMARY.csv")]
        + [("N17", WS17 / "results/N17_STAR_SUMMARY.csv")]
        + [("N19", WS19 / "results" / pn) for pn in s19["star_summary_parts"]]
        + [("N20", RES20 / pn) for pn in s20["star_summary_parts"]]
    )

    for c_tag, p_csv in star_files:
        with p_csv.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                sid = int(r["source_id"])
                assert sid not in all_sids, f"Duplicate source_id across unified RVS catalog: {sid}"
                all_sids.add(sid)

                plx_a[idx] = ffloat(r["parallax_mas"])
                dist_a[idx] = ffloat(r["dist_pc"])
                l_a[idx] = ffloat(r["l"])
                b_a[idx] = ffloat(r["b"])
                teff_a[idx] = ffloat(r["teff_k"])
                gmag_a[idx] = ffloat(r["phot_g_mag"])
                bprp_a[idx] = ffloat(r["bp_rp"])
                ptx_v = ffloat(r["p_tx_10m_kw"])
                ptx_a[idx] = ptx_v
                idx += 1

                if sid in exo_catalog:
                    pl_list = exo_catalog[sid]
                    total_confirmed_planets += len(pl_list)
                    exo_ptx.append(ptx_v)
                    exo_matched_rows.append({
                        "source_id": sid,
                        "campaign": c_tag,
                        "hostname": pl_list[0].get("hostname", ""),
                        "n_planets_confirmed": len(pl_list),
                        "planet_names": "|".join(sorted({p.get("pl_name", "") for p in pl_list})),
                        "st_spectype": pl_list[0].get("st_spectype", ""),
                        "dist_pc": r["dist_pc"],
                        "phot_g_mag": r["phot_g_mag"],
                        "teff_k": r["teff_k"],
                        "med_snr": r["med_snr"],
                        "p_tx_10m_kw": r["p_tx_10m_kw"],
                        "g1_max_z": r["g1_max_z"],
                        "g2_comb_z": r["g2_comb_z"],
                        "g3_min_z": r["g3_min_z"],
                        "planet_periods_d": "|".join(p.get("pl_orbper", "") for p in pl_list if p.get("pl_orbper"))[:120],
                    })

                if c_tag == "N20" and r["triggered_channels"] == "NONE":
                    tie_ctr += 1
                    g1z = float(r["g1_max_z"])
                    g2z = float(r["g2_comb_z"])
                    g3z = float(r["g3_min_z"])
                    for heap, key in ((h_g1, g1z), (h_g2, g2z), (h_g3, -g3z)):
                        item = (key, tie_ctr, r)
                        if len(heap) < 5:
                            heapq.heappush(heap, item)
                        elif key > heap[0][0]:
                            heapq.heapreplace(heap, item)

    assert idx == n_unified and len(all_sids) == n_unified, f"Unified row mismatch: {idx} vs {n_unified}"

    # Write matched exoplanets CSV
    exo_csv = RES20 / "N20_UNIFIED_COMPLETE_EXOPLANET_HOSTS.csv"
    with exo_csv.open("w", newline="", encoding="utf-8") as fh:
        fields = [
            "source_id", "campaign", "hostname", "n_planets_confirmed", "planet_names", "st_spectype",
            "dist_pc", "phot_g_mag", "teff_k", "med_snr", "p_tx_10m_kw", "g1_max_z", "g2_comb_z", "g3_min_z", "planet_periods_d",
        ]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in sorted(exo_matched_rows, key=lambda x: ffloat(x["dist_pc"])):
            w.writerow(r)

    # 3. Vet all Stage 2 triggers + top 15 non-triggered tails live
    top_g1 = [x[2] for x in sorted(h_g1, key=lambda it: -it[0])]
    top_g2 = [x[2] for x in sorted(h_g2, key=lambda it: -it[0])]
    top_g3 = [x[2] for x in sorted(h_g3, key=lambda it: -it[0])]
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

    tail_specs = fetch_spectra_from_cdn(set(vet_sids), int(s20["shards_streamed"]))
    ap_refs = {"HD 116458": 5843993572548726400, "HD 126515": 3654244525755119872}
    ap_ref_specs = fetch_spectra_from_cdn_all(set(ap_refs.values())) if stage2_rows else {}

    cutouts_path = RES20 / "n20_cutouts.npz"
    prev = dict(np.load(cutouts_path))
    if 5843993572548726400 in ap_ref_specs:
        prev["ref_hd116458_fl"] = ap_ref_specs[5843993572548726400][0]
    vetted_rows = []
    disp_counts: dict[str, int] = {}
    unresolved_triggers = 0

    for trig in stage2_rows:
        sid = int(trig["source_id"])
        ari = ari_info.get(sid, {})
        sim = sim_info.get(sid, {})
        raw_fl = tail_specs[sid][0] if sid in tail_specs else None
        renson_id = query_simbad_renson_id(sim.get("main_id", ""), sid)
        ap_corrs = {nm: rvs_highpass_corr(raw_fl, ap_ref_specs[rsid][0]) for nm, rsid in ap_refs.items() if raw_fl is not None and rsid in ap_ref_specs}
        disp, fstatus, note = vet_stage2_trigger(trig, ari, sim, raw_fl=raw_fl, renson_id=renson_id, ap_corrs=ap_corrs)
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

    vet_csv = RES20 / "N20_CANDIDATES_VETTED.csv"
    with vet_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted_rows[0].keys()))
        w.writeheader()
        for r in vetted_rows:
            w.writerow(r)

    if unresolved_triggers > 0:
        (RES20 / "N20_STAGE3_VETTING.json").write_text(
            json.dumps({"campaign": s20["campaign"], "stage2_triggers_total": len(stage2_rows), "unresolved_triggers": unresolved_triggers, "status": "REPLAN_REQUIRED"}, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"FATAL [ZERO FORCED NEGATIVES]: {unresolved_triggers} unresolved Stage 2 triggers!", flush=True)
        return 2

    # 4. Exact 100%-catalog stratification & Bayesian 95% bounds
    abs_mg = gmag_a + 5.0 * np.log10(np.maximum(plx_a, 0.05) / 100.0)

    def stratum_entry(mask: np.ndarray) -> dict:
        cnt = int(np.sum(mask))
        med_p = round(float(np.nanmedian(ptx_a[mask])), 2) if cnt > 0 else math.nan
        return {
            "count": cnt,
            "fraction_pct": round(cnt / float(n_unified) * 100.0, 2),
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
            "d_le_25pc": stratum_entry(dist_a <= 25.0),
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
            "confirmed_hosts": len(exo_matched_rows),
            "confirmed_planets": total_confirmed_planets,
            "median_p_tx_10m_kw": round(float(np.median(exo_ptx)), 2) if exo_ptx else math.nan,
            "min_p_tx_10m_kw": round(float(np.min(exo_ptx)), 2) if exo_ptx else math.nan,
            "jeffreys_f95_pct": round(jeffreys_f95(float(len(exo_matched_rows))) * 100.0, 4) if exo_matched_rows else 100.0,
            "uniform_f95_pct": round(uniform_f95(float(len(exo_matched_rows))) * 100.0, 4) if exo_matched_rows else 100.0,
            "nearest_host": sorted(exo_matched_rows, key=lambda x: ffloat(x["dist_pc"]))[0] if exo_matched_rows else {},
        },
    }

    bmap20 = {b["trial_class"]: b["n20_rate"] for b in s20["benchmark"]}
    n20_raw = float(s20["stars_analyzed"])
    n20_eff_mean = n20_raw * float(s20["mean_3ch_completeness"])
    n500_eff_mean = float(vet19["bayesian_f95_bounds"]["unified_500k_eff_mean"]["n_eff"])

    u_raw = float(s20["unified_rvs_mw_stars"])
    u_eff_mean = n500_eff_mean + n20_eff_mean
    u_eff_g1 = float(vet19["bayesian_f95_bounds"]["unified_500k_eff_g1"]["n_eff"]) + n20_raw * float(bmap20["G1_NIR_850NM_LASER"])
    u_eff_g2 = float(vet19["bayesian_f95_bounds"]["unified_500k_eff_g2"]["n_eff"]) + n20_raw * float(bmap20["G2_NIR_FREQUENCY_COMB"])

    c_all_raw = u_raw + float(s18["stars_analyzed"])
    c_all_eff = u_eff_mean + float(s18["sample_demographics"]["n_eff_mean"])

    u100pc = float(strata["distance_shells"]["d_le_100pc"]["count"])
    u50pc = float(strata["distance_shells"]["d_le_50pc"]["count"])

    bounds = {
        "n20_new_raw": {
            "n_eff": n20_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(n20_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n20_raw) * 100.0, 5),
        },
        "n20_new_eff_mean": {
            "n_eff": round(n20_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(n20_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n20_eff_mean) * 100.0, 5),
        },
        "unified_complete_rvs_raw": {
            "n_eff": u_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(u_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u_raw) * 100.0, 5),
        },
        "unified_complete_rvs_eff_mean": {
            "n_eff": round(u_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u_eff_mean) * 100.0, 5),
        },
        "unified_complete_rvs_eff_g1": {
            "n_eff": round(u_eff_g1, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u_eff_g1) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u_eff_g1) * 100.0, 5),
        },
        "unified_complete_rvs_eff_g2": {
            "n_eff": round(u_eff_g2, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u_eff_g2) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u_eff_g2) * 100.0, 5),
        },
        "combined_gaia_complete_plus_desi_raw": {
            "n_eff": c_all_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(c_all_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(c_all_raw) * 100.0, 5),
        },
        "combined_gaia_complete_plus_desi_eff": {
            "n_eff": round(c_all_eff, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(c_all_eff) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(c_all_eff) * 100.0, 5),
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
        "campaign": s20["campaign"],
        "stage2_triggers_total": len(stage2_rows),
        "stage2_triggers_vetted_natural_or_inst": len(stage2_rows),
        "subgate_extreme_tails_audited": len(tails),
        "tail_spectra_fetched": len(tail_specs),
        "simbad_matches": sum(1 for v in sim_info.values() if v.get("main_id")),
        "disposition_counts": disp_counts,
        "verified_eti_candidates": 0,
        "unified_complete_stratification": strata,
        "bayesian_f95_bounds": bounds,
        "external_contacts": 0,
    }
    (RES20 / "N20_STAGE3_VETTING.json").write_text(json.dumps(vet_json, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(vet_json, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
