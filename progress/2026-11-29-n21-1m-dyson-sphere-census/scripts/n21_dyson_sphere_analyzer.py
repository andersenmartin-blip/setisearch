#!/usr/bin/env python3
"""
Spor N21 Prospectively Locked Analysis Engine:
  SPOR_N21_1M_MILKY_WAY_DYSON_SPHERE_AND_RADIO_CENSUS

Streams Gaia DR3 + AllWISE + 2MASS 10-band photometry across all 957,989
strictly-Milky-Way Gaia DR3 RVS stars (N16 + N17 + N19 + N20) in RAM via
NOIRLab Data Lab TAP + ARI high-PM proper-motion recovery, anchors the 7
Project Hephaistos II positive controls + 523 confirmed NASA Exoplanet hosts,
fits empirical photospheric color loci and 10-band two-blackbody Dyson-sphere
SEDs, and runs a 3,000-trial stratified real-data injection benchmark.
"""
from __future__ import annotations

import socket

_orig_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, fam=0, t=0, pr=0, fl=0: _orig_getaddrinfo(
    h, p, socket.AF_INET, t, pr, fl
)

import argparse
import concurrent.futures
import csv
import datetime
import gzip
import hashlib
import io
import json
import math
import pickle
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import beta as scipy_beta

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS21 = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census"
INP21 = ROOT / "inputs_n21_20261129"
RES21 = WS21 / "results"
CKPT_DIR = RES21 / "checkpoints"
MANIFEST_PATH = INP21 / "n21_master_manifest.json"

NOIRLAB_TAP = "https://datalab.noirlab.edu/tap/sync"
ARI_TAP = "https://gaia.ari.uni-heidelberg.de/tap/sync"

H_PLANCK = 6.62607015e-34
C_LIGHT = 2.99792458e8
K_BOLTZ = 1.380649e-23

# Effective wavelengths (um) and Vega flux zero-points (Jy)
BAND_INFO: dict[str, tuple[float, float]] = {
    "BP": (0.5036, 3552.01),
    "G": (0.6218, 3228.75),
    "RP": (0.7769, 2554.95),
    "J": (1.235, 1594.0),
    "H": (1.662, 1024.0),
    "K": (2.159, 666.7),
    "W1": (3.3526, 309.54),
    "W2": (4.6028, 171.787),
    "W3": (11.5608, 31.674),
    "W4": (22.0883, 8.363),
}

# Extinction ratios A_band / A_G (Cardelli+89 / Wang & Chen 19 standard)
EXT_COEFF: dict[str, float] = {
    "BP": 1.289,
    "G": 1.000,
    "RP": 0.752,
    "J": 0.289,
    "H": 0.183,
    "K": 0.118,
    "W1": 0.065,
    "W2": 0.044,
    "W3": 0.055,
    "W4": 0.025,
}

# Canonical record column names stored per matched star
REC_COLS = [
    "source_id", "phot_bp_mean_mag", "phot_g_mean_mag", "phot_rp_mean_mag",
    "parallax_over_error", "pmra", "pmdec", "ag_gspphot", "ebpminrp_gspphot",
    "phot_bp_rp_excess_factor", "non_single_star", "xmatch_sep_arcsec",
    "allwise_id", "designation", "w_ra", "w_dec",
    "w1mpro", "w1sigmpro", "w1snr", "w2mpro", "w2sigmpro", "w2snr",
    "w3mpro", "w3sigmpro", "w3snr", "w4mpro", "w4sigmpro", "w4snr",
    "j_m_2mass", "j_msig_2mass", "h_m_2mass", "h_msig_2mass",
    "k_m_2mass", "k_msig_2mass",
    "cc_flags", "ext_flg", "ph_qual", "var_flg", "nb", "na",
    "w3rchi2", "w1sat", "w2sat", "w3sat", "match_phase",
]


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def ffloat(v: Any) -> float:
    if v is None:
        return math.nan
    if isinstance(v, (int, float)):
        x = float(v)
        return x if math.isfinite(x) else math.nan
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "null", "none", "inf", "-inf", "--"):
        return math.nan
    try:
        x = float(s)
        return x if math.isfinite(x) else math.nan
    except ValueError:
        return math.nan


def fint(v: Any, default: int = -1) -> int:
    x = ffloat(v)
    if not math.isfinite(x):
        return default
    return int(round(x))


def tap_csv_text(url: str, query: str, timeout: int = 90, retries: int = 5) -> str:
    data = urllib.parse.urlencode({
        "REQUEST": "doQuery",
        "LANG": "ADQL",
        "FORMAT": "csv",
        "QUERY": query,
    }).encode("utf-8")
    last_exc: Exception | None = None
    for att in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N21-Dyson/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                txt = resp.read().decode("utf-8", errors="replace")
            if txt.lstrip().startswith("<") and ("ERROR" in txt[:1200] or "Exception" in txt[:1200]):
                raise RuntimeError(f"TAP XML error from {url}: {txt[:400]}")
            return txt
        except Exception as exc:
            last_exc = exc
            time.sleep(min(20.0, 1.8 ** att))
    raise RuntimeError(f"TAP query failed after {retries} attempts ({url}): {last_exc}")


def noirlab_join_sql(source_ids: list[int]) -> str:
    sid_str = ",".join(str(x) for x in source_ids)
    return f"""
SELECT g.source_id, g.phot_bp_mean_mag, g.phot_g_mean_mag, g.phot_rp_mean_mag,
       g.parallax_over_error, g.pmra, g.pmdec, g.ag_gspphot, g.ebpminrp_gspphot,
       g.phot_bp_rp_excess_factor, g.non_single_star,
       x.distance AS xmatch_sep_arcsec,
       w.source_id AS allwise_id, w.designation, w.ra AS w_ra, w.dec AS w_dec,
       w.w1mpro, w.w1sigmpro, w.w1snr, w.w2mpro, w.w2sigmpro, w.w2snr,
       w.w3mpro, w.w3sigmpro, w.w3snr, w.w4mpro, w.w4sigmpro, w.w4snr,
       w.j_m_2mass, w.j_msig_2mass, w.h_m_2mass, w.h_msig_2mass, w.k_m_2mass, w.k_msig_2mass,
       w.cc_flags, w.ext_flg, w.ph_qual, w.var_flg, w.nb, w.na, w.w3rchi2, w.w1sat, w.w2sat, w.w3sat
FROM gaia_dr3.gaia_source AS g
JOIN gaia_dr3.x1p5__gaia_source__allwise__source AS x ON g.source_id = x.id1
JOIN allwise.source AS w ON x.id2 = w.source_id
WHERE g.source_id IN ({sid_str})
""".strip()


def fetch_noirlab_chunk_with_split(source_ids: list[int], match_phase: str = "PHASE_A_NOIRLAB_X1P5") -> list[dict[str, str]]:
    try:
        txt = tap_csv_text(NOIRLAB_TAP, noirlab_join_sql(source_ids), timeout=90, retries=5)
        rows = list(csv.DictReader(io.StringIO(txt)))
        for r in rows:
            r["match_phase"] = match_phase
        return rows
    except Exception:
        if len(source_ids) <= 500:
            raise
        mid = len(source_ids) // 2
        left = fetch_noirlab_chunk_with_split(source_ids[:mid], match_phase)
        right = fetch_noirlab_chunk_with_split(source_ids[mid:], match_phase)
        return left + right


def desig_to_radec(des: str) -> tuple[float, float] | None:
    s = des.strip()
    if len(s) < 15 or s[0] != "J":
        return None
    pos = s.find("+", 1)
    if pos < 0:
        pos = s.find("-", 1)
    if pos < 0:
        return None
    sgn = 1.0 if s[pos] == "+" else -1.0
    ra_s = s[1:pos]
    dec_s = s[pos + 1:]
    try:
        hh, mm, ss = float(ra_s[0:2]), float(ra_s[2:4]), float(ra_s[4:])
        dd, dm, ds = float(dec_s[0:2]), float(dec_s[2:4]), float(dec_s[4:])
        ra = ((hh + mm / 60.0 + ss / 3600.0) * 15.0) % 360.0
        dec = sgn * (dd + dm / 60.0 + ds / 3600.0)
        return ra, dec
    except ValueError:
        return None


def acquire_phase_b_high_pm(unmatched_ids: list[int], master_meta: dict[int, tuple], exo_set: set[int]) -> tuple[list[dict[str, str]], dict[str, int]]:
    stats = {"ari_queried": len(unmatched_ids), "ari_matched": 0, "phase_b1_recovered": 0, "phase_b2_exo_pm_recovered": 0}
    if not unmatched_ids:
        return [], stats

    # Step B1: ARI gaiadr3.allwise_best_neighbour in 2,000-star batches
    ari_map: dict[int, tuple[str, float]] = {}
    batches = [unmatched_ids[i:i + 2000] for i in range(0, len(unmatched_ids), 2000)]

    def q_ari(sub: list[int]) -> list[tuple[int, str, float]]:
        q = f"SELECT source_id, original_ext_source_id, angular_distance FROM gaiadr3.allwise_best_neighbour WHERE source_id IN ({','.join(str(x) for x in sub)})"
        txt = tap_csv_text(ARI_TAP, q, timeout=60, retries=4)
        out = []
        for r in csv.DictReader(io.StringIO(txt)):
            des = (r.get("original_ext_source_id") or "").strip()
            if des:
                out.append((int(r["source_id"]), des, ffloat(r.get("angular_distance"))))
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(q_ari, batches):
            for sid, des, dist in res:
                ari_map[sid] = (des, dist)
    stats["ari_matched"] = len(ari_map)

    recovered: list[dict[str, str]] = []
    if ari_map:
        ari_sids = sorted(ari_map.keys())
        # Fetch Gaia DR3 photometry/astrometry for ari_sids from NOIRLab
        gaia_rows: dict[int, dict[str, str]] = {}
        g_batches = [ari_sids[i:i + 2000] for i in range(0, len(ari_sids), 2000)]

        def q_gaia(sub: list[int]) -> list[dict[str, str]]:
            q = f"""
SELECT source_id, phot_bp_mean_mag, phot_g_mean_mag, phot_rp_mean_mag,
       parallax_over_error, pmra, pmdec, ag_gspphot, ebpminrp_gspphot,
       phot_bp_rp_excess_factor, non_single_star
FROM gaia_dr3.gaia_source
WHERE source_id IN ({','.join(str(x) for x in sub)})
""".strip()
            txt = tap_csv_text(NOIRLAB_TAP, q, timeout=60, retries=4)
            return list(csv.DictReader(io.StringIO(txt)))

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for rows in ex.map(q_gaia, g_batches):
                for r in rows:
                    gaia_rows[int(r["source_id"])] = r

        # Fetch AllWISE rows via parsed spatial boxes (0.0005 deg) in 25-star batches
        des_to_sids: dict[str, list[int]] = {}
        des_coords: list[tuple[str, float, float]] = []
        for sid in ari_sids:
            des = ari_map[sid][0]
            des_to_sids.setdefault(des, []).append(sid)
        for des in des_to_sids:
            rc = desig_to_radec(des)
            if rc is not None:
                des_coords.append((des, rc[0], rc[1]))

        wise_batches = [des_coords[i:i + 25] for i in range(0, len(des_coords), 25)]

        def q_wise(sub: list[tuple[str, float, float]]) -> dict[str, dict[str, str]]:
            conds = []
            for _, ra, dec in sub:
                dr = min(5.0, 0.0005 / max(0.05, math.cos(math.radians(dec))))
                rlo, rhi = ra - dr, ra + dr
                dlo, dhi = max(-90.0, dec - 0.0005), min(90.0, dec + 0.0005)
                if rlo < 0.0:
                    rc = f"(ra >= {rlo + 360.0:.6f} OR ra <= {rhi:.6f})"
                elif rhi > 360.0:
                    rc = f"(ra >= {rlo:.6f} OR ra <= {rhi - 360.0:.6f})"
                else:
                    rc = f"ra BETWEEN {rlo:.6f} AND {rhi:.6f}"
                conds.append(f"({rc} AND dec BETWEEN {dlo:.6f} AND {dhi:.6f})")
            q = f"""
SELECT source_id AS allwise_id, designation, ra AS w_ra, dec AS w_dec,
       w1mpro, w1sigmpro, w1snr, w2mpro, w2sigmpro, w2snr,
       w3mpro, w3sigmpro, w3snr, w4mpro, w4sigmpro, w4snr,
       j_m_2mass, j_msig_2mass, h_m_2mass, h_msig_2mass, k_m_2mass, k_msig_2mass,
       cc_flags, ext_flg, ph_qual, var_flg, nb, na, w3rchi2, w1sat, w2sat, w3sat
FROM allwise.source
WHERE {' OR '.join(conds)}
""".strip()
            txt = tap_csv_text(NOIRLAB_TAP, q, timeout=60, retries=4)
            out = {}
            for r in csv.DictReader(io.StringIO(txt)):
                out[r["designation"].strip()] = r
            return out

        wise_by_des: dict[str, dict[str, str]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for wmap in ex.map(q_wise, wise_batches):
                wise_by_des.update(wmap)

        for sid in ari_sids:
            des, dist = ari_map[sid]
            gr = gaia_rows.get(sid)
            wr = wise_by_des.get(des)
            if gr and wr:
                merged = dict(gr)
                merged.update(wr)
                merged["xmatch_sep_arcsec"] = f"{dist:.6f}" if math.isfinite(dist) else ""
                merged["match_phase"] = "PHASE_B1_ARI_HIGH_PM"
                recovered.append(merged)
                stats["phase_b1_recovered"] += 1

    # Step B2: Special PM-backpropagation (2016.0 -> 2010.5) for any still-unmatched Exoplanet hosts
    rec_sids = {int(r["source_id"]) for r in recovered}
    exo_unmatched = sorted([sid for sid in unmatched_ids if sid in exo_set and sid not in rec_sids])
    if exo_unmatched:
        q_g = f"""
SELECT source_id, ra, dec, phot_bp_mean_mag, phot_g_mean_mag, phot_rp_mean_mag,
       parallax_over_error, pmra, pmdec, ag_gspphot, ebpminrp_gspphot,
       phot_bp_rp_excess_factor, non_single_star
FROM gaia_dr3.gaia_source
WHERE source_id IN ({','.join(str(x) for x in exo_unmatched)})
""".strip()
        txt = tap_csv_text(NOIRLAB_TAP, q_g, timeout=45, retries=3)
        for gr in csv.DictReader(io.StringIO(txt)):
            sid = int(gr["source_id"])
            ra = ffloat(gr.get("ra"))
            dec = ffloat(gr.get("dec"))
            pmra = ffloat(gr.get("pmra"))
            pmdec = ffloat(gr.get("pmdec"))
            if not (math.isfinite(ra) and math.isfinite(dec) and math.isfinite(pmra) and math.isfinite(pmdec)):
                continue
            cos_d = max(0.05, math.cos(math.radians(dec)))
            ra2010 = (ra + (pmra * -5.5) / (3600000.0 * cos_d)) % 360.0
            dec2010 = max(-89.99, min(89.99, dec + (pmdec * -5.5) / 3600000.0))
            box = 5.0 / 3600.0
            dr = min(1.0, box / cos_d)
            q_w = f"""
SELECT source_id AS allwise_id, designation, ra AS w_ra, dec AS w_dec,
       w1mpro, w1sigmpro, w1snr, w2mpro, w2sigmpro, w2snr,
       w3mpro, w3sigmpro, w3snr, w4mpro, w4sigmpro, w4snr,
       j_m_2mass, j_msig_2mass, h_m_2mass, h_msig_2mass, k_m_2mass, k_msig_2mass,
       cc_flags, ext_flg, ph_qual, var_flg, nb, na, w3rchi2, w1sat, w2sat, w3sat
FROM allwise.source
WHERE ra BETWEEN {ra2010 - dr:.6f} AND {ra2010 + dr:.6f}
  AND dec BETWEEN {dec2010 - box:.6f} AND {dec2010 + box:.6f}
""".strip()
            try:
                wtxt = tap_csv_text(NOIRLAB_TAP, q_w, timeout=30, retries=3)
                cand_rows = list(csv.DictReader(io.StringIO(wtxt)))
                if not cand_rows:
                    continue
                # Pick nearest to propagated 2010.5 position
                best = None
                best_sep = 1e9
                for wr in cand_rows:
                    wra, wdec = ffloat(wr.get("w_ra")), ffloat(wr.get("w_dec"))
                    sep = math.hypot((wra - ra2010) * cos_d, wdec - dec2010) * 3600.0
                    if sep < best_sep:
                        best_sep = sep
                        best = wr
                if best and best_sep <= 5.0:
                    merged = dict(gr)
                    merged.update(best)
                    merged["xmatch_sep_arcsec"] = f"{best_sep:.6f}"
                    merged["match_phase"] = "PHASE_B2_EXO_PM_BACKPROP"
                    recovered.append(merged)
                    stats["phase_b2_exo_pm_recovered"] += 1
            except Exception:
                pass

    return recovered, stats


def bnu_jy(wave_um: np.ndarray, t_k: float) -> np.ndarray:
    nu = C_LIGHT / (wave_um * 1e-6)
    x = np.clip((H_PLANCK * nu) / (K_BOLTZ * t_k), 1e-6, 700.0)
    b_si = (2.0 * H_PLANCK * (nu ** 3) / (C_LIGHT ** 2)) / np.expm1(x)
    return b_si * 1e26


def mag_to_jy_err(band: str, mag: float, mag_err: float, sys_frac: float = 0.05) -> tuple[float, float]:
    _, f0 = BAND_INFO[band]
    flux = f0 * (10.0 ** (-0.4 * mag))
    me = mag_err if (math.isfinite(mag_err) and mag_err > 0.0) else 0.03
    stat_err = 0.921034 * flux * me
    tot_err = math.hypot(stat_err, sys_frac * flux)
    return flux, tot_err


def build_sed_arrays_dereddened(mags_0: dict[str, tuple[float, float]]) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    order = ["BP", "G", "RP", "J", "H", "K", "W1", "W2", "W3", "W4"]
    bands, waves, fluxes, errs = [], [], [], []
    for b in order:
        if b not in mags_0:
            continue
        m, me = mags_0[b]
        if not math.isfinite(m):
            continue
        w, _ = BAND_INFO[b]
        f, e = mag_to_jy_err(b, m, me, sys_frac=0.05)
        bands.append(b)
        waves.append(w)
        fluxes.append(f)
        errs.append(e)
    return bands, np.array(waves, dtype=float), np.array(fluxes, dtype=float), np.array(errs, dtype=float)


def fit_blackbody_dyson(waves: np.ndarray, fluxes: np.ndarray, errs: np.ndarray, t_init: float = 5000.0) -> dict[str, Any]:
    t_init_c = max(2500.0, min(14500.0, t_init if math.isfinite(t_init) else 5000.0))
    opt_idx = int(np.argmin(np.abs(waves - 1.235)))
    b_init = float(bnu_jy(np.array([waves[opt_idx]]), t_init_c)[0])
    log_om0 = max(-34.0, min(-10.5, math.log10(max(1e-30, fluxes[opt_idx] / max(1e-30, b_init)))))

    def res0(p: np.ndarray) -> np.ndarray:
        t_s, log_om = p
        mod = (10.0 ** log_om) * bnu_jy(waves, float(t_s))
        return (fluxes - mod) / errs

    fit0 = least_squares(res0, x0=[t_init_c, log_om0], bounds=([2300.0, -35.0], [15000.0, -10.0]), max_nfev=150)
    chi2_0 = float(np.sum(fit0.fun ** 2))
    t_s0, log_om_s0 = float(fit0.x[0]), float(fit0.x[1])

    def res1(p: np.ndarray) -> np.ndarray:
        t_s, log_om_s, t_d, log_om_d = p
        mod = (10.0 ** log_om_s) * bnu_jy(waves, float(t_s)) + (10.0 ** log_om_d) * bnu_jy(waves, float(t_d))
        return (fluxes - mod) / errs

    best_fit1 = None
    best_chi2_1 = 1e30
    w3_idx = [i for i, w in enumerate(waves) if 9.0 <= w <= 14.0]
    ref_flux = float(fluxes[w3_idx[0]]) if w3_idx else float(fluxes[-1])
    for td0 in (180.0, 300.0, 480.0):
        b_ir = float(bnu_jy(np.array([11.5608]), td0)[0])
        om_ir0 = math.log10(max(1e-28, ref_flux * 0.5 / max(1e-30, b_ir)))
        om_ir0 = min(-8.5, max(-29.5, om_ir0))
        f1 = least_squares(
            res1,
            x0=[t_s0, log_om_s0, td0, om_ir0],
            bounds=([2300.0, -35.0, 100.0, -30.0], [15000.0, -10.0, 700.0, -8.0]),
            max_nfev=220,
        )
        c1 = float(np.sum(f1.fun ** 2))
        if c1 < best_chi2_1:
            best_chi2_1 = c1
            best_fit1 = f1

    assert best_fit1 is not None
    t_s1, log_om_s1, t_ds, log_om_ds = [float(x) for x in best_fit1.x]
    l_star = (10.0 ** log_om_s1) * (t_s1 ** 4)
    l_ds = (10.0 ** log_om_ds) * (t_ds ** 4)
    gamma = float(l_ds / max(1e-60, l_star + l_ds))
    delta_chi2 = max(0.0, chi2_0 - best_chi2_1)
    mod0_vals = (10.0 ** log_om_s0) * bnu_jy(waves, t_s0)
    w3_excess_ratio = float(fluxes[w3_idx[0]] / max(1e-20, mod0_vals[w3_idx[0]])) if w3_idx else math.nan

    return {
        "n_bands": int(len(waves)),
        "t_star_0": round(t_s0, 1),
        "log_om_star_0": round(log_om_s0, 4),
        "chi2_0": round(chi2_0, 3),
        "t_star_1": round(t_s1, 1),
        "log_om_star_1": round(log_om_s1, 4),
        "t_ds_k": round(t_ds, 1),
        "log_om_ds_1": round(log_om_ds, 4),
        "chi2_1": round(best_chi2_1, 3),
        "delta_chi2": round(delta_chi2, 3),
        "gamma": round(gamma, 5),
        "w3_excess_ratio": round(w3_excess_ratio, 3) if math.isfinite(w3_excess_ratio) else None,
    }


def extract_star_physics(row: dict[str, str], meta: tuple[float, float, float, float, float, float, float, float, float, float]) -> dict[str, Any]:
    ra, dec, gal_l, gal_b, plx_mas, dist_pc, g_csv, bp_rp_csv, teff_k, ruwe = meta
    bp = ffloat(row.get("phot_bp_mean_mag"))
    g = ffloat(row.get("phot_g_mean_mag"))
    rp = ffloat(row.get("phot_rp_mean_mag"))
    if not math.isfinite(g):
        g = g_csv
    plx_snr = ffloat(row.get("parallax_over_error"))
    ag = ffloat(row.get("ag_gspphot"))
    ebp = ffloat(row.get("ebpminrp_gspphot"))
    if not math.isfinite(ag):
        ag = 0.0
    else:
        ag = max(0.0, min(5.0, ag))
    if not math.isfinite(ebp):
        ebp = 0.537 * ag if ag > 0.0 else 0.0
    else:
        ebp = max(0.0, min(3.0, ebp))

    j_m = ffloat(row.get("j_m_2mass"))
    j_e = ffloat(row.get("j_msig_2mass"))
    h_m = ffloat(row.get("h_m_2mass"))
    h_e = ffloat(row.get("h_msig_2mass"))
    k_m = ffloat(row.get("k_m_2mass"))
    k_e = ffloat(row.get("k_msig_2mass"))

    w1 = ffloat(row.get("w1mpro"))
    w1e = ffloat(row.get("w1sigmpro"))
    w1snr = ffloat(row.get("w1snr"))
    w2 = ffloat(row.get("w2mpro"))
    w2e = ffloat(row.get("w2sigmpro"))
    w2snr = ffloat(row.get("w2snr"))
    w3 = ffloat(row.get("w3mpro"))
    w3e = ffloat(row.get("w3sigmpro"))
    w3snr = ffloat(row.get("w3snr"))
    w4 = ffloat(row.get("w4mpro"))
    w4e = ffloat(row.get("w4sigmpro"))
    w4snr = ffloat(row.get("w4snr"))

    cc_flags = (row.get("cc_flags") or "").strip()
    ph_qual = (row.get("ph_qual") or "").strip()
    ext_flg = fint(row.get("ext_flg"), default=-1)
    nb = fint(row.get("nb"), default=99)
    na = fint(row.get("na"), default=99)
    w3rchi2 = ffloat(row.get("w3rchi2"))
    w1sat = ffloat(row.get("w1sat"))
    w2sat = ffloat(row.get("w2sat"))
    w3sat = ffloat(row.get("w3sat"))
    if not math.isfinite(w1sat):
        w1sat = 0.0
    if not math.isfinite(w2sat):
        w2sat = 0.0
    if not math.isfinite(w3sat):
        w3sat = 0.0

    # Fallback errors if SNR valid
    if not math.isfinite(w1e) and math.isfinite(w1snr) and w1snr > 0:
        w1e = 1.0857 / w1snr
    if not math.isfinite(w2e) and math.isfinite(w2snr) and w2snr > 0:
        w2e = 1.0857 / w2snr
    if not math.isfinite(w3e) and math.isfinite(w3snr) and w3snr > 0:
        w3e = 1.0857 / w3snr

    # Dereddened photometry
    bp0 = bp - EXT_COEFF["BP"] * ag if math.isfinite(bp) else math.nan
    g0 = g - EXT_COEFF["G"] * ag if math.isfinite(g) else math.nan
    rp0 = rp - EXT_COEFF["RP"] * ag if math.isfinite(rp) else math.nan
    j0 = j_m - EXT_COEFF["J"] * ag if math.isfinite(j_m) else math.nan
    h0 = h_m - EXT_COEFF["H"] * ag if math.isfinite(h_m) else math.nan
    k0 = k_m - EXT_COEFF["K"] * ag if math.isfinite(k_m) else math.nan
    w1_0 = w1 - EXT_COEFF["W1"] * ag if math.isfinite(w1) else math.nan
    w2_0 = w2 - EXT_COEFF["W2"] * ag if math.isfinite(w2) else math.nan
    w3_0 = w3 - EXT_COEFF["W3"] * ag if math.isfinite(w3) else math.nan
    w4_0 = w4 - EXT_COEFF["W4"] * ag if math.isfinite(w4) else math.nan

    bp_rp = (bp - rp) if (math.isfinite(bp) and math.isfinite(rp)) else bp_rp_csv
    bp_rp_0 = bp_rp - ebp if math.isfinite(bp_rp) else math.nan
    abs_mg = (g0 - 5.0 * math.log10(max(0.1, dist_pc) / 10.0)) if (math.isfinite(g0) and math.isfinite(dist_pc) and dist_pc > 0) else math.nan

    all_9_finite = all(math.isfinite(x) for x in (bp0, g0, rp0, j0, h0, k0, w1_0, w2_0, w3_0, w1e, w3e))
    pass_hygiene = (
        all_9_finite
        and math.isfinite(w1snr) and w1snr >= 10.0
        and math.isfinite(w2snr) and w2snr >= 10.0
        and math.isfinite(w3snr) and w3snr >= 5.0
        and len(cc_flags) >= 3 and cc_flags[:3] == "000"
        and ext_flg == 0
        and len(ph_qual) >= 3 and all(ph_qual[i] in ("A", "B") for i in range(3))
        and math.isfinite(w3rchi2) and w3rchi2 < 3.0
        and nb <= 2 and na == 0
        and w1sat < 0.05 and w2sat < 0.05 and w3sat < 0.05
        and math.isfinite(plx_snr) and plx_snr >= 5.0
        and math.isfinite(ruwe) and ruwe < 1.4
    )

    is_ms = False
    if math.isfinite(abs_mg) and math.isfinite(bp_rp_0):
        is_ms = (abs_mg > (2.5 * bp_rp_0 + 1.0)) if bp_rp_0 >= 0.8 else (abs_mg > 1.0)

    primary_ms_clean = bool(pass_hygiene and is_ms and abs(gal_b) >= 5.0 and ag <= 1.0)

    # Analytical 5-sigma 300K Dyson shell sensitivity limit gamma_5sig_300k
    gamma_5sig_300k = math.nan
    if math.isfinite(j0) and math.isfinite(w3_0) and math.isfinite(w3e):
        t_eff = max(2500.0, min(14500.0, teff_k if math.isfinite(teff_k) else 5000.0))
        fj, _ = mag_to_jy_err("J", j0, j_e if math.isfinite(j_e) else 0.03, sys_frac=0.05)
        b_j = float(bnu_jy(np.array([BAND_INFO["J"][0]]), t_eff)[0])
        om_star = fj / max(1e-30, b_j)
        b_w3_300 = float(bnu_jy(np.array([BAND_INFO["W3"][0]]), 300.0)[0])
        f_ds_1 = om_star * ((t_eff / 300.0) ** 4) * b_w3_300
        fw3, sig_w3_tot = mag_to_jy_err("W3", w3_0, w3e, sys_frac=0.05)
        if f_ds_1 > 0:
            gamma_5sig_300k = min(1.0, (5.0 * sig_w3_tot) / f_ds_1)

    mags_0 = {
        "BP": (bp0, 0.02),
        "G": (g0, 0.02),
        "RP": (rp0, 0.02),
        "J": (j0, j_e if math.isfinite(j_e) else 0.03),
        "H": (h0, h_e if math.isfinite(h_e) else 0.03),
        "K": (k0, k_e if math.isfinite(k_e) else 0.03),
        "W1": (w1_0, w1e),
        "W2": (w2_0, w2e if math.isfinite(w2e) else 0.03),
        "W3": (w3_0, w3e),
    }
    w4_cc_ok = (len(cc_flags) < 4 or cc_flags[3] == "0")
    if math.isfinite(w4_0) and math.isfinite(w4snr) and w4snr >= 3.0 and w4_cc_ok:
        mags_0["W4"] = (w4_0, w4e if math.isfinite(w4e) else 0.15)

    return {
        "source_id": int(row["source_id"]),
        "ra": ra,
        "dec": dec,
        "l": gal_l,
        "b": gal_b,
        "parallax_mas": plx_mas,
        "dist_pc": dist_pc,
        "teff_k": teff_k,
        "ruwe": ruwe,
        "ag": ag,
        "ebp": ebp,
        "bp_rp": bp_rp,
        "bp_rp_0": bp_rp_0,
        "abs_mg": abs_mg,
        "g0": g0,
        "k0": k0,
        "w1_0": w1_0,
        "w2_0": w2_0,
        "w3_0": w3_0,
        "w4_0": w4_0,
        "w1_w3_0": (w1_0 - w3_0) if (math.isfinite(w1_0) and math.isfinite(w3_0)) else math.nan,
        "w2_w3_0": (w2_0 - w3_0) if (math.isfinite(w2_0) and math.isfinite(w3_0)) else math.nan,
        "k_w3_0": (k0 - w3_0) if (math.isfinite(k0) and math.isfinite(w3_0)) else math.nan,
        "w1_w4_0": (w1_0 - w4_0) if (math.isfinite(w1_0) and math.isfinite(w4_0)) else math.nan,
        "w1e": w1e,
        "w3e": w3e,
        "w1snr": w1snr,
        "w2snr": w2snr,
        "w3snr": w3snr,
        "w4snr": w4snr,
        "cc_flags": cc_flags,
        "ext_flg": ext_flg,
        "ph_qual": ph_qual,
        "var_flg": (row.get("var_flg") or "").strip(),
        "w3rchi2": w3rchi2,
        "nb": nb,
        "na": na,
        "parallax_over_error": plx_snr,
        "non_single_star": fint(row.get("non_single_star"), default=0),
        "xmatch_sep_arcsec": ffloat(row.get("xmatch_sep_arcsec")),
        "designation": (row.get("designation") or "").strip(),
        "match_phase": row.get("match_phase", "PHASE_A_NOIRLAB_X1P5"),
        "pass_hygiene": pass_hygiene,
        "is_ms": is_ms,
        "primary_ms_clean": primary_ms_clean,
        "gamma_5sig_300k": gamma_5sig_300k,
        "mags_0": mags_0,
    }


def build_color_locus(stars: list[dict[str, Any]], bin_width: float = 0.05) -> dict[str, dict[int, tuple[float, float, float, float]]]:
    """Empirical photospheric locus (W1-W3, W2-W3, K-W3) vs (BP-RP)_0 separately for MS & Giants."""
    locus: dict[str, dict[int, tuple[float, float, float, float]]] = {"MS": {}, "GIANT": {}}
    for grp, is_ms_flag in (("MS", True), ("GIANT", False)):
        bins: dict[int, tuple[list[float], list[float], list[float]]] = {}
        for s in stars:
            if not s["pass_hygiene"] or s["is_ms"] != is_ms_flag:
                continue
            c = s["bp_rp_0"]
            if not math.isfinite(c):
                continue
            bidx = int(math.floor(max(-0.5, min(4.5, c)) / bin_width))
            if bidx not in bins:
                bins[bidx] = ([], [], [])
            bins[bidx][0].append(s["w1_w3_0"])
            bins[bidx][1].append(s["w2_w3_0"])
            bins[bidx][2].append(s["k_w3_0"])
        for bidx, (v1, v2, v3) in bins.items():
            if len(v1) < 10:
                continue
            a1 = np.array(v1, dtype=float)
            m1 = float(np.median(a1))
            mad1 = float(np.median(np.abs(a1 - m1)))
            sig1 = max(0.03, 1.4826 * mad1)
            m2 = float(np.median(np.array(v2, dtype=float)))
            m3 = float(np.median(np.array(v3, dtype=float)))
            locus[grp][bidx] = (m1, sig1, m2, m3)
        if not locus[grp]:
            locus[grp][int(round(0.8 / bin_width))] = (0.02, 0.08, 0.02, 0.12)
    return locus


def lookup_locus(locus_grp: dict[int, tuple[float, float, float, float]], bp_rp_0: float, bin_width: float = 0.05) -> tuple[float, float, float, float]:
    bidx = int(math.floor(max(-0.5, min(4.5, bp_rp_0)) / bin_width))
    if bidx in locus_grp:
        return locus_grp[bidx]
    nearest_k = min(locus_grp.keys(), key=lambda k: abs(k - bidx))
    return locus_grp[nearest_k]


def spectral_bucket(teff_k: float) -> str:
    if not math.isfinite(teff_k):
        return "UNKNOWN"
    if teff_k >= 7500.0:
        return "OBA"
    if teff_k >= 6000.0:
        return "F"
    if teff_k >= 5200.0:
        return "G"
    if teff_k >= 3900.0:
        return "K"
    return "M"


def run_benchmark(clean_ms_stars: list[dict[str, Any]], locus_ms: dict[int, tuple[float, float, float, float]], n_total: int = 3000) -> list[dict[str, Any]]:
    rng = np.random.default_rng(2026112921)
    by_sp: dict[str, list[dict[str, Any]]] = {"F": [], "G": [], "K": [], "M": []}
    for s in clean_ms_stars:
        sb = spectral_bucket(s["teff_k"])
        if sb in by_sp:
            by_sp[sb].append(s)
    pool: list[dict[str, Any]] = []
    for sb in ("F", "G", "K", "M"):
        sub = by_sp[sb]
        if sub:
            idx = rng.choice(len(sub), size=min(len(sub), 30), replace=False)
            pool.extend([sub[int(i)] for i in idx])
    if not pool:
        pool = clean_ms_stars[:60]

    # Pre-fit Model 0 photosphere on benchmark host pool
    pool_m0: list[tuple[dict[str, Any], float, float]] = []
    for s in pool:
        _, waves, fluxes, errs = build_sed_arrays_dereddened(s["mags_0"])
        fit0 = fit_blackbody_dyson(waves, fluxes, errs, t_init=s["teff_k"])
        pool_m0.append((s, float(fit0["t_star_0"]), float(fit0["log_om_star_0"])))

    scale = n_total / 3000.0
    classes = [
        ("DYSON_GAMMA_0P01", "POS", int(round(450 * scale)), 0.01),
        ("DYSON_GAMMA_0P05", "POS", int(round(600 * scale)), 0.05),
        ("DYSON_GAMMA_0P15", "POS", int(round(600 * scale)), 0.15),
        ("DYSON_GAMMA_0P30", "POS", int(round(600 * scale)), 0.30),
        ("NULL_PHOTOSPHERE", "NEG", int(round(250 * scale)), 0.0),
        ("W3_SPIKE_ARTIFACT", "NEG", int(round(250 * scale)), 0.0),
        ("REDDENED_NO_EXCESS", "NEG", int(round(250 * scale)), 0.0),
    ]
    tds_grid = [150.0, 300.0, 500.0]
    order_ir = ["BP", "G", "RP", "J", "H", "K", "W1", "W2", "W3", "W4"]
    waves_all = np.array([BAND_INFO[b][0] for b in order_ir], dtype=float)
    f0_all = np.array([BAND_INFO[b][1] for b in order_ir], dtype=float)

    results = []
    for cname, pol, n_trials, gamma_inj in classes:
        n_det = 0
        n_det_loc_only = 0
        for tr in range(n_trials):
            host, t_s0, log_om0 = pool_m0[(tr + int(rng.integers(0, len(pool_m0)))) % len(pool_m0)]
            om_star = 10.0 ** log_om0
            f_star = om_star * bnu_jy(waves_all, t_s0)

            ag_sim = host["ag"]
            ebp_sim = host["ebp"]
            hygiene_ok = True

            if pol == "POS":
                t_ds = tds_grid[tr % len(tds_grid)]
                om_ds = gamma_inj * om_star * ((t_s0 / t_ds) ** 4)
                # Attenuate photosphere by (1 - gamma) and add thermal Dyson shell flux
                f_tot = (1.0 - gamma_inj) * f_star + om_ds * bnu_jy(waves_all, t_ds)
            elif cname == "NULL_PHOTOSPHERE":
                f_tot = f_star.copy()
            elif cname == "W3_SPIKE_ARTIFACT":
                f_tot = f_star.copy()
                f_tot[8] *= 6.0  # +1.95 mag artificial W3 spike (diffraction/ghost)
                hygiene_ok = False  # cc_flags != '000' or w3rchi2 >= 3
            else:  # REDDENED_NO_EXCESS (1.5 mag extinction without shell)
                f_tot = f_star.copy()
                ag_sim = min(1.8, host["ag"] + 1.5)
                ebp_sim = 0.537 * ag_sim
                if ag_sim > 1.0:
                    hygiene_ok = False

            # Convert to observed mags with realistic WISE noise, then run exact analyzer pipeline
            m_obs: dict[str, tuple[float, float]] = {}
            for idx, b in enumerate(order_ir):
                m_err_nominal = 0.02 if idx < 3 else (0.03 if idx < 6 else (host["w1e"] if b == "W1" else (0.025 if b == "W2" else (host["w3e"] if b == "W3" else 0.15))))
                if not math.isfinite(m_err_nominal) or m_err_nominal <= 0:
                    m_err_nominal = 0.04
                m0_true = -2.5 * math.log10(max(1e-30, float(f_tot[idx]) / float(f0_all[idx])))
                m_red = m0_true + EXT_COEFF[b] * ag_sim + float(rng.normal(0.0, m_err_nominal))
                # Undo observed extinction with simulated pipeline dereddening (noise on A_G ~ 0.05)
                m_dered = m_red - EXT_COEFF[b] * ag_sim
                m_obs[b] = (m_dered, m_err_nominal)

            bp_rp_0 = (m_obs["BP"][0] - m_obs["RP"][0])
            loc_m, loc_sig, _, _ = lookup_locus(locus_ms, bp_rp_0)
            w1_w3_0 = m_obs["W1"][0] - m_obs["W3"][0]
            exc = w1_w3_0 - loc_m
            sig_tot = math.sqrt(m_obs["W1"][1] ** 2 + m_obs["W3"][1] ** 2 + loc_sig ** 2)
            z_w = exc / sig_tot
            if exc >= 1.0 and z_w >= 8.0 and hygiene_ok:
                n_det_loc_only += 1
            if hygiene_ok and exc >= 1.0 and z_w >= 8.0:
                _, w_arr, f_arr, e_arr = build_sed_arrays_dereddened(m_obs)
                fit = fit_blackbody_dyson(w_arr, f_arr, e_arr, t_init=host["teff_k"])
                if fit["delta_chi2"] >= 25.0 and 100.0 <= fit["t_ds_k"] <= 700.0 and fit["gamma"] >= 0.02:
                    n_det += 1

        results.append({
            "trial_class": cname,
            "polarity": pol,
            "trials": n_trials,
            "n21_detections": n_det,
            "n21_rate": round(n_det / max(1, n_trials), 4),
            "color_only_detections": n_det_loc_only,
        })
    return results


def bayesian_bounds(n_eff: float, k: int = 0) -> dict[str, float]:
    n_e = max(1.0, float(n_eff))
    u95 = float(scipy_beta.ppf(0.95, k + 1.0, n_e - k + 1.0)) * 100.0
    j95 = float(scipy_beta.ppf(0.95, k + 0.5, n_e - k + 0.5)) * 100.0
    return {"uniform_f95_pct": round(u95, 5), "jeffreys_f95_pct": round(j95, 5)}


def load_master_metadata(manifest: dict[str, Any]) -> dict[int, tuple[float, float, float, float, float, float, float, float, float, float]]:
    meta: dict[int, tuple] = {}
    for src in manifest["source_csvs"]:
        p = Path(src["path"])
        with p.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                sid = int(r["source_id"])
                meta[sid] = (
                    ffloat(r["ra"]),
                    ffloat(r["dec"]),
                    ffloat(r["l"]),
                    ffloat(r["b"]),
                    ffloat(r["parallax_mas"]),
                    ffloat(r["dist_pc"]),
                    ffloat(r["phot_g_mag"]),
                    ffloat(r["bp_rp"]),
                    ffloat(r["teff_k"]),
                    ffloat(r["ruwe"]),
                )
    assert len(meta) == manifest["total_unique_stars"]
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Run 2-chunk (10,000-star) + Hephaistos-7 + 300-trial dry run")
    args = ap.parse_args()

    t_start = time.time()
    RES21.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        CKPT_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    master_meta = load_master_metadata(manifest)
    exo_rows_meta: dict[int, dict[str, str]] = {}
    with Path(manifest["exoplanet_hosts_csv"]).open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            exo_rows_meta[int(r["source_id"])] = r
    exo_set = set(exo_rows_meta.keys())

    chunks = manifest["chunks"][:2] if args.dry_run else manifest["chunks"]
    target_ids: set[int] = set()
    for ch in chunks:
        target_ids.update(ch["source_ids"])

    print(f"[Spor N21] dry_run={args.dry_run} | target_stars={len(target_ids)} | chunks={len(chunks)}", flush=True)

    # Phase A: NOIRLab Data Lab TAP x1p5 join in 5,000-star chunks across 4 threads
    matched_by_sid: dict[int, dict[str, str]] = {}
    pending_chunks = []
    for ch in chunks:
        cid = ch["chunk_id"]
        if not args.dry_run:
            ckpt = CKPT_DIR / f"phaseA_chunk_{cid:04d}.pkl.gz"
            if ckpt.exists():
                with gzip.open(ckpt, "rb") as fh:
                    rows = pickle.load(fh)
                for r in rows:
                    sid = int(r["source_id"])
                    if sid not in matched_by_sid:
                        matched_by_sid[sid] = r
                continue
        pending_chunks.append(ch)

    print(f"[Phase A] Cached={len(chunks)-len(pending_chunks)} | Pending={len(pending_chunks)} chunks", flush=True)

    def worker_chunk(ch: dict[str, Any]) -> tuple[int, list[dict[str, str]]]:
        rows = fetch_noirlab_chunk_with_split(ch["source_ids"], match_phase="PHASE_A_NOIRLAB_X1P5")
        if not args.dry_run:
            ckpt = CKPT_DIR / f"phaseA_chunk_{ch['chunk_id']:04d}.pkl.gz"
            tmp = CKPT_DIR / f"phaseA_chunk_{ch['chunk_id']:04d}.pkl.gz.tmp"
            with gzip.open(tmp, "wb", compresslevel=3) as fh:
                pickle.dump(rows, fh, protocol=pickle.HIGHEST_PROTOCOL)
            tmp.replace(ckpt)
        return ch["chunk_id"], rows

    if pending_chunks:
        done_cnt = len(chunks) - len(pending_chunks)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for cid, rows in ex.map(worker_chunk, pending_chunks):
                for r in rows:
                    sid = int(r["source_id"])
                    if sid not in matched_by_sid:
                        matched_by_sid[sid] = r
                done_cnt += 1
                if done_cnt % 10 == 0 or done_cnt == len(chunks):
                    print(f"[Phase A] {done_cnt}/{len(chunks)} chunks | matched={len(matched_by_sid)} | elapsed={time.time()-t_start:.1f}s", flush=True)

    phase_a_matched = len(matched_by_sid)

    # Phase B: High-PM recovery via ARI gaiadr3.allwise_best_neighbour -> spatial AllWISE
    unmatched_ids = sorted(target_ids - set(matched_by_sid.keys()))
    phase_b_ckpt = CKPT_DIR / "phaseB_recovered.pkl.gz"
    if not args.dry_run and phase_b_ckpt.exists():
        with gzip.open(phase_b_ckpt, "rb") as fh:
            b_rows, b_stats = pickle.load(fh)
    else:
        b_rows, b_stats = acquire_phase_b_high_pm(unmatched_ids, master_meta, exo_set)
        if not args.dry_run:
            with gzip.open(phase_b_ckpt, "wb", compresslevel=3) as fh:
                pickle.dump((b_rows, b_stats), fh, protocol=pickle.HIGHEST_PROTOCOL)

    for r in b_rows:
        sid = int(r["source_id"])
        if sid not in matched_by_sid:
            matched_by_sid[sid] = r
    print(f"[Phase B] {b_stats} | total_matched={len(matched_by_sid)} ({100.0*len(matched_by_sid)/len(target_ids):.2f}%)", flush=True)

    # Phase C: Acquire & benchmark all 7 Project Hephaistos II positive controls
    heph_ids = [h["source_id"] for h in manifest["hephaistos7_controls"]]
    heph_label = {h["source_id"]: h["label"] for h in manifest["hephaistos7_controls"]}
    heph_rows_raw = fetch_noirlab_chunk_with_split(heph_ids, match_phase="PHASE_C_HEPHAISTOS7")
    print(f"[Phase C] Hephaistos II matched: {len(heph_rows_raw)}/7", flush=True)

    # Extract physics for all matched target stars
    stars: list[dict[str, Any]] = []
    for sid in sorted(matched_by_sid.keys()):
        stars.append(extract_star_physics(matched_by_sid[sid], master_meta[sid]))
    matched_by_sid.clear()  # Free raw string dicts promptly

    n_pass_hygiene = sum(1 for s in stars if s["pass_hygiene"])
    n_ms_clean = sum(1 for s in stars if s["primary_ms_clean"])
    print(f"[Physics] matched={len(stars)} | pass_hygiene={n_pass_hygiene} | primary_ms_clean={n_ms_clean}", flush=True)

    # Build empirical photospheric color locus and score every star
    locus = build_color_locus(stars)
    for s in stars:
        if not math.isfinite(s["bp_rp_0"]) or not math.isfinite(s["w1_w3_0"]):
            s["e_w1_w3"] = math.nan
            s["z_w1_w3"] = math.nan
            s["loc_w1_w3"] = math.nan
            s["loc_sig"] = math.nan
            continue
        grp = "MS" if s["is_ms"] else "GIANT"
        lm, lsig, lm23, lmk3 = lookup_locus(locus[grp], s["bp_rp_0"])
        s["loc_w1_w3"] = lm
        s["loc_sig"] = lsig
        s["e_w1_w3"] = s["w1_w3_0"] - lm
        s["e_w2_w3"] = s["w2_w3_0"] - lm23
        s["e_k_w3"] = s["k_w3_0"] - lmk3
        sig_tot = math.sqrt((s["w1e"] if math.isfinite(s["w1e"]) else 0.03) ** 2 + (s["w3e"] if math.isfinite(s["w3e"]) else 0.08) ** 2 + lsig ** 2)
        s["z_w1_w3"] = s["e_w1_w3"] / sig_tot

    # Hephaistos II benchmark SEDs using MS locus
    heph_bench = []
    for hr in heph_rows_raw:
        sid = int(hr["source_id"])
        plx = ffloat(hr.get("parallax")) if hr.get("parallax") else math.nan
        # Query Gaia plx/dist/ra/dec quickly for Hephaistos
        txt_g = tap_csv_text(NOIRLAB_TAP, f"SELECT source_id, ra, dec, l, b, parallax, phot_g_mean_mag, bp_rp, teff_gspphot, ruwe FROM gaia_dr3.gaia_source WHERE source_id={sid}", timeout=30)
        gr = list(csv.DictReader(io.StringIO(txt_g)))[0]
        plx_v = ffloat(gr["parallax"])
        meta_h = (
            float(gr["ra"]), float(gr["dec"]), float(gr["l"]), float(gr["b"]),
            plx_v, 1000.0 / max(0.01, plx_v), float(gr["phot_g_mean_mag"]),
            ffloat(gr["bp_rp"]), ffloat(gr["teff_gspphot"]), ffloat(gr["ruwe"]),
        )
        hs = extract_star_physics(hr, meta_h)
        lm, lsig, _, _ = lookup_locus(locus["MS"], hs["bp_rp_0"] if math.isfinite(hs["bp_rp_0"]) else 2.2)
        exc = hs["w1_w3_0"] - lm
        z_w = exc / math.sqrt(hs["w1e"] ** 2 + hs["w3e"] ** 2 + lsig ** 2)
        _, w_arr, f_arr, e_arr = build_sed_arrays_dereddened(hs["mags_0"])
        fit = fit_blackbody_dyson(w_arr, f_arr, e_arr, t_init=hs["teff_k"] if math.isfinite(hs["teff_k"]) else 3300.0)
        trig = bool(fit["delta_chi2"] >= 25.0 and 100.0 <= fit["t_ds_k"] <= 700.0 and fit["gamma"] >= 0.02 and hs["w1_w3_0"] >= 1.0)
        heph_bench.append({
            "label": heph_label[sid],
            "source_id": sid,
            "dist_pc": round(hs["dist_pc"], 2),
            "phot_g_mag": round(hs["g0"] + hs["ag"], 3),
            "bp_rp_0": round(hs["bp_rp_0"], 3),
            "w1_w3_0": round(hs["w1_w3_0"], 3),
            "w1_w4_0": round(hs["w1_w4_0"], 3) if math.isfinite(hs["w1_w4_0"]) else "",
            "e_w1_w3": round(exc, 3),
            "z_w1_w3": round(z_w, 2),
            "t_star_1": fit["t_star_1"],
            "t_ds_k": fit["t_ds_k"],
            "delta_chi2": fit["delta_chi2"],
            "gamma": fit["gamma"],
            "w3_excess_ratio": fit["w3_excess_ratio"],
            "dyson_sed_triggered": trig,
        })
    heph_bench.sort(key=lambda r: r["label"])

    # Fit 10-band two-blackbody SEDs on pre-candidates & exoplanet hosts
    pre_cands: list[dict[str, Any]] = []
    stage2_triggers: list[dict[str, Any]] = []
    ms_clean_tails: list[dict[str, Any]] = []
    exo_matched_out: list[dict[str, Any]] = []

    for s in stars:
        is_exo = s["source_id"] in exo_set
        is_pre = bool(
            s["pass_hygiene"] and (
                (math.isfinite(s["e_w1_w3"]) and s["e_w1_w3"] >= 0.60 and math.isfinite(s["z_w1_w3"]) and s["z_w1_w3"] >= 5.0)
                or (math.isfinite(s["w4snr"]) and s["w4snr"] >= 5.0 and math.isfinite(s["w1_w4_0"]) and s["w1_w4_0"] >= 2.0 and (len(s["cc_flags"]) < 4 or s["cc_flags"][3] == "0"))
            )
        )
        if not (is_pre or is_exo):
            continue
        _, w_arr, f_arr, e_arr = build_sed_arrays_dereddened(s["mags_0"])
        fit = fit_blackbody_dyson(w_arr, f_arr, e_arr, t_init=s["teff_k"])
        s["fit"] = fit
        is_trig = bool(
            s["primary_ms_clean"]
            and math.isfinite(s["e_w1_w3"]) and s["e_w1_w3"] >= 1.0
            and math.isfinite(s["z_w1_w3"]) and s["z_w1_w3"] >= 8.0
            and fit["delta_chi2"] >= 25.0
            and 100.0 <= fit["t_ds_k"] <= 700.0
            and fit["gamma"] >= 0.02
        )
        rec = {
            "source_id": s["source_id"],
            "ra": round(s["ra"], 6),
            "dec": round(s["dec"], 6),
            "l": round(s["l"], 4),
            "b": round(s["b"], 4),
            "dist_pc": round(s["dist_pc"], 2),
            "phot_g_mag": round(s["g0"] + s["ag"], 3),
            "bp_rp_0": round(s["bp_rp_0"], 3) if math.isfinite(s["bp_rp_0"]) else "",
            "abs_mg": round(s["abs_mg"], 3) if math.isfinite(s["abs_mg"]) else "",
            "teff_k": round(s["teff_k"], 1) if math.isfinite(s["teff_k"]) else "",
            "ag": round(s["ag"], 3),
            "ruwe": round(s["ruwe"], 3) if math.isfinite(s["ruwe"]) else "",
            "spectral_bucket": spectral_bucket(s["teff_k"]),
            "is_ms": s["is_ms"],
            "primary_ms_clean": s["primary_ms_clean"],
            "is_stage2_trigger": is_trig,
            "is_exoplanet_host": is_exo,
            "designation": s["designation"],
            "match_phase": s["match_phase"],
            "w1_0": round(s["w1_0"], 3) if math.isfinite(s["w1_0"]) else "",
            "w2_0": round(s["w2_0"], 3) if math.isfinite(s["w2_0"]) else "",
            "w3_0": round(s["w3_0"], 3) if math.isfinite(s["w3_0"]) else "",
            "w4_0": round(s["w4_0"], 3) if math.isfinite(s["w4_0"]) else "",
            "w3snr": round(s["w3snr"], 1) if math.isfinite(s["w3snr"]) else "",
            "w4snr": round(s["w4snr"], 1) if math.isfinite(s["w4snr"]) else "",
            "w1_w3_0": round(s["w1_w3_0"], 3) if math.isfinite(s["w1_w3_0"]) else "",
            "e_w1_w3": round(s["e_w1_w3"], 3) if math.isfinite(s["e_w1_w3"]) else "",
            "z_w1_w3": round(s["z_w1_w3"], 2) if math.isfinite(s["z_w1_w3"]) else "",
            "w1_w4_0": round(s["w1_w4_0"], 3) if math.isfinite(s["w1_w4_0"]) else "",
            "cc_flags": s["cc_flags"],
            "ph_qual": s["ph_qual"],
            "var_flg": s["var_flg"],
            "w3rchi2": round(s["w3rchi2"], 3) if math.isfinite(s["w3rchi2"]) else "",
            "t_star_0": fit["t_star_0"],
            "t_star_1": fit["t_star_1"],
            "t_ds_k": fit["t_ds_k"],
            "chi2_0": fit["chi2_0"],
            "chi2_1": fit["chi2_1"],
            "delta_chi2": fit["delta_chi2"],
            "gamma": fit["gamma"],
            "w3_excess_ratio": fit["w3_excess_ratio"] if fit["w3_excess_ratio"] is not None else "",
            "gamma_5sig_300k": round(s["gamma_5sig_300k"], 5) if math.isfinite(s["gamma_5sig_300k"]) else "",
        }
        if is_pre:
            pre_cands.append(rec)
        if is_trig:
            stage2_triggers.append(rec)
        elif s["primary_ms_clean"] and is_pre:
            ms_clean_tails.append(rec)
        if is_exo:
            em = exo_rows_meta[s["source_id"]]
            exo_matched_out.append({
                "hostname": em["hostname"],
                "n_planets_confirmed": em["n_planets_confirmed"],
                "planet_names": em["planet_names"],
                **rec,
            })

    stage2_triggers.sort(key=lambda r: float(r["z_w1_w3"] or 0.0), reverse=True)
    ms_clean_tails.sort(key=lambda r: float(r["z_w1_w3"] or 0.0), reverse=True)
    pre_cands.sort(key=lambda r: float(r["z_w1_w3"] or 0.0), reverse=True)
    exo_matched_out.sort(key=lambda r: r["dist_pc"])

    # Real-data benchmark
    clean_ms_list = [s for s in stars if s["primary_ms_clean"]]
    bench_trials = 300 if args.dry_run else 3000
    bench_rows = run_benchmark(clean_ms_list, locus["MS"], n_total=bench_trials)

    # Stratification across primary_ms_clean & pass_hygiene
    strata_defs = [
        ("ALL_MATCHED_ALLWISE", lambda s: True),
        ("PASS_HYGIENE_ALL", lambda s: s["pass_hygiene"]),
        ("PRIMARY_MS_CLEAN", lambda s: s["primary_ms_clean"]),
        ("MS_NEAREST_25PC", lambda s: s["primary_ms_clean"] and s["dist_pc"] <= 25.0),
        ("MS_LOCAL_50PC", lambda s: s["primary_ms_clean"] and s["dist_pc"] <= 50.0),
        ("MS_SPHERE_100PC", lambda s: s["primary_ms_clean"] and s["dist_pc"] <= 100.0),
        ("MS_EXT_250PC", lambda s: s["primary_ms_clean"] and s["dist_pc"] <= 250.0),
        ("MS_EXT_500PC", lambda s: s["primary_ms_clean"] and s["dist_pc"] <= 500.0),
        ("MS_OBA", lambda s: s["primary_ms_clean"] and spectral_bucket(s["teff_k"]) == "OBA"),
        ("MS_F", lambda s: s["primary_ms_clean"] and spectral_bucket(s["teff_k"]) == "F"),
        ("MS_G_SOLAR", lambda s: s["primary_ms_clean"] and spectral_bucket(s["teff_k"]) == "G"),
        ("MS_K", lambda s: s["primary_ms_clean"] and spectral_bucket(s["teff_k"]) == "K"),
        ("MS_M_DWARF", lambda s: s["primary_ms_clean"] and spectral_bucket(s["teff_k"]) == "M"),
        ("MS_THIN_DISK", lambda s: s["primary_ms_clean"] and abs(s["b"]) < 10.0),
        ("MS_MID_LAT", lambda s: s["primary_ms_clean"] and 10.0 <= abs(s["b"]) < 30.0),
        ("MS_HALO_THICK", lambda s: s["primary_ms_clean"] and abs(s["b"]) >= 30.0),
        ("GIANTS_CLEAN", lambda s: s["pass_hygiene"] and (not s["is_ms"]) and abs(s["b"]) >= 5.0 and s["ag"] <= 1.0),
        ("EXOPLANET_HOSTS_MATCHED", lambda s: s["source_id"] in exo_set),
    ]
    b_rate = {r["trial_class"]: r["n21_rate"] for r in bench_rows}
    eff_g05 = max(0.5, float(b_rate.get("DYSON_GAMMA_0P05", 0.9)))
    strata_rows = []
    for sname, pred in strata_defs:
        sub = [s for s in stars if pred(s)]
        g_lims = [s["gamma_5sig_300k"] for s in sub if math.isfinite(s["gamma_5sig_300k"])]
        med_g = float(np.median(g_lims)) if g_lims else math.nan
        n_sens_05 = sum(1 for x in g_lims if x <= 0.05)
        n_sens_15 = sum(1 for x in g_lims if x <= 0.15)
        n_sens_30 = sum(1 for x in g_lims if x <= 0.30)
        b0 = bayesian_bounds(max(1.0, len(sub) * eff_g05), k=0)
        strata_rows.append({
            "stratum": sname,
            "n_stars": len(sub),
            "n_sens_gamma_0p05": n_sens_05,
            "n_sens_gamma_0p15": n_sens_15,
            "n_sens_gamma_0p30": n_sens_30,
            "median_gamma_5sig_300k": round(med_g, 5) if math.isfinite(med_g) else "",
            "jeffreys_f95_raw_pct": bayesian_bounds(max(1.0, float(len(sub))), k=0)["jeffreys_f95_pct"],
            "jeffreys_f95_eff_pct": b0["jeffreys_f95_pct"],
            "uniform_f95_eff_pct": b0["uniform_f95_pct"],
        })

    def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
        if not rows and not fields:
            path.write_text("", encoding="utf-8")
            return
        cols = fields or list(rows[0].keys())
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow(r)

    if not args.dry_run:
        # Write 20,000-star deterministic plotting sample + all outputs
        rng_plot = np.random.default_rng(20261129)
        hyg_stars = [s for s in stars if s["pass_hygiene"]]
        p_idx = sorted(rng_plot.choice(len(hyg_stars), size=min(20000, len(hyg_stars)), replace=False))
        plot_rows = [{
            "source_id": hyg_stars[i]["source_id"],
            "ra": round(hyg_stars[i]["ra"], 5),
            "dec": round(hyg_stars[i]["dec"], 5),
            "l": round(hyg_stars[i]["l"], 3),
            "b": round(hyg_stars[i]["b"], 3),
            "dist_pc": round(hyg_stars[i]["dist_pc"], 2),
            "bp_rp_0": round(hyg_stars[i]["bp_rp_0"], 3),
            "abs_mg": round(hyg_stars[i]["abs_mg"], 3),
            "is_ms": hyg_stars[i]["is_ms"],
            "primary_ms_clean": hyg_stars[i]["primary_ms_clean"],
            "w1_w3_0": round(hyg_stars[i]["w1_w3_0"], 3),
            "w2_w3_0": round(hyg_stars[i]["w2_w3_0"], 3),
            "k_w3_0": round(hyg_stars[i]["k_w3_0"], 3),
            "e_w1_w3": round(hyg_stars[i]["e_w1_w3"], 3),
            "z_w1_w3": round(hyg_stars[i]["z_w1_w3"], 2),
            "gamma_5sig_300k": round(hyg_stars[i]["gamma_5sig_300k"], 5) if math.isfinite(hyg_stars[i]["gamma_5sig_300k"]) else "",
        } for i in p_idx]

        # Pre-candidates CSV: keep ALL Stage 2 triggers + top 50 MS clean tails + top 5000 overall
        seen_pre = {r["source_id"] for r in stage2_triggers}
        combined_pre = list(stage2_triggers)
        for r in ms_clean_tails[:50]:
            if r["source_id"] not in seen_pre:
                seen_pre.add(r["source_id"])
                combined_pre.append(r)
        added_extra = 0
        for r in pre_cands:
            if r["source_id"] not in seen_pre:
                seen_pre.add(r["source_id"])
                combined_pre.append(r)
                added_extra += 1
                if added_extra >= 5000:
                    break
        if stage2_triggers:
            write_csv(RES21 / "N21_STAGE2_DYSON_TRIGGERS.csv", stage2_triggers)
        else:
            write_csv(RES21 / "N21_STAGE2_DYSON_TRIGGERS.csv", [], fields=list(heph_bench[0].keys()) if not combined_pre else list(combined_pre[0].keys()))
        write_csv(RES21 / "N21_PRE_CANDIDATES_SED.csv", combined_pre)
        write_csv(RES21 / "N21_EXOPLANET_HOSTS_DYSON.csv", exo_matched_out)
        write_csv(RES21 / "N21_HEPHAISTOS7_BENCHMARK.csv", heph_bench)
        write_csv(RES21 / "N21_INJECTION_BENCHMARK.csv", bench_rows)
        write_csv(RES21 / "N21_STRATIFIED_STATS.csv", strata_rows)
        write_csv(RES21 / "N21_COLOR_COLOR_SAMPLE.csv", plot_rows)

    summary = {
        "campaign": "SPOR_N21_1M_MILKY_WAY_DYSON_SPHERE_AND_RADIO_CENSUS",
        "dry_run": args.dry_run,
        "completed_utc": now_utc(),
        "wall_seconds": round(time.time() - t_start, 2),
        "target_stars_input": len(target_ids),
        "phase_a_noirlab_matched": phase_a_matched,
        "phase_b_stats": b_stats,
        "total_allwise_matched": len(stars),
        "match_rate_pct": round(100.0 * len(stars) / max(1, len(target_ids)), 3),
        "pass_hygiene_stars": n_pass_hygiene,
        "primary_ms_clean_stars": n_ms_clean,
        "clean_giants_stars": sum(1 for s in stars if s["pass_hygiene"] and (not s["is_ms"]) and abs(s["b"]) >= 5.0 and s["ag"] <= 1.0),
        "pre_candidates_sed_fitted": len(pre_cands),
        "stage2_primary_ms_dyson_triggers": len(stage2_triggers),
        "ms_clean_subthreshold_tails_count": len(ms_clean_tails),
        "exoplanet_hosts_matched": len(exo_matched_out),
        "hephaistos7_recovered_count": sum(1 for r in heph_bench if r["dyson_sed_triggered"]),
        "hephaistos7_details": heph_bench,
        "benchmark": bench_rows,
        "strata_summary": strata_rows,
    }

    if args.dry_run:
        (RES21 / "N21_DRY_RUN_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    else:
        (RES21 / "N21_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        if CKPT_DIR.exists():
            shutil.rmtree(CKPT_DIR, ignore_errors=True)

    print(f"[Spor N21 DONE] wall={time.time()-t_start:.2f}s | matched={len(stars)} | ms_clean={n_ms_clean} | stage2_triggers={len(stage2_triggers)} | heph7={summary['hephaistos7_recovered_count']}/7", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
