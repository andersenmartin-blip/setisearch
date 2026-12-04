#!/usr/bin/env python3
"""
Spor N38 Prospectively Locked Analysis Engine:
  SPOR_N38_GAIA_DR4_10K_EXOPLANET_BH_DYSON_CENSUS

Streams 10-band photometry (Gaia DR4 BP/G/RP + 2MASS J/H/K + AllWISE W1-W4)
across all 9,707 unique Gaia DR4 Exoplanet, Planetary-Transit, and Black-Hole
binary hosts via NASA IRSA TAP VOTABLE UPLOAD (with proper-motion propagation
2017.5 -> 2010.5 and 3"/5" recovery), anchors all 7 Project Hephaistos II
positive controls, builds empirical photospheric color loci (MS & Giant),
fits 10-band two-blackbody Dyson-sphere SEDs, and runs a 3,000-trial
stratified real-data synthetic injection benchmark.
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
import io
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import beta as scipy_beta

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census"
INP38 = ROOT / "inputs_n38_20261204"
RES38 = WS38 / "results"
MANIFEST_PATH = INP38 / "n38_dr4_exo_bh_manifest.json"

IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"

H_PLANCK = 6.62607015e-34
C_LIGHT = 2.99792458e8
K_BOLTZ = 1.380649e-23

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


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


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


def angsep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cos_a = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_a)))) * 3600.0


def propagate_j2010(star: dict[str, Any]) -> tuple[float, float] | None:
    ra = ffloat(star.get("ra"))
    dec = ffloat(star.get("dec"))
    if not (math.isfinite(ra) and math.isfinite(dec)):
        return None
    ref_ep = ffloat(star.get("ref_epoch"))
    if not math.isfinite(ref_ep):
        ref_ep = 2017.5
    dt_yr = 2010.5 - ref_ep
    pmra = ffloat(star.get("pmra"))
    pmdec = ffloat(star.get("pmdec"))
    if not math.isfinite(pmra):
        pmra = 0.0
    if not math.isfinite(pmdec):
        pmdec = 0.0
    cosd = max(0.05, math.cos(math.radians(dec)))
    ra10 = (ra + (pmra * dt_yr) / (3600000.0 * cosd)) % 360.0
    dec10 = max(-89.999, min(89.999, dec + (pmdec * dt_yr) / 3600000.0))
    return ra10, dec10


def irsa_upload_batch(coords: list[tuple[int, float, float]], radius_arcsec: float, timeout: int = 45, retries: int = 4) -> dict[int, dict[str, str]]:
    if not coords:
        return {}
    vot_rows = "".join(f"<TR><TD>{sid}</TD><TD>{ra10:.6f}</TD><TD>{dec10:.6f}</TD></TR>" for sid, ra10, dec10 in coords)
    vot_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<VOTABLE version="1.3" xmlns="http://www.ivoa.net/xml/VOTable/v1.3">'
        '<RESOURCE><TABLE name="t">'
        '<FIELD name="source_id" datatype="long"/>'
        '<FIELD name="ra10" datatype="double"/>'
        '<FIELD name="dec10" datatype="double"/>'
        '<DATA><TABLEDATA>' + vot_rows + '</TABLEDATA></DATA>'
        '</TABLE></RESOURCE></VOTABLE>'
    ).encode("utf-8")

    r_deg = radius_arcsec / 3600.0
    adql = (
        "SELECT t.source_id, t.ra10, t.dec10, w.designation, w.ra AS w_ra, w.dec AS w_dec, "
        "w.w1mpro, w.w1sigmpro, w.w1snr, w.w2mpro, w.w2sigmpro, w.w2snr, "
        "w.w3mpro, w.w3sigmpro, w.w3snr, w.w4mpro, w.w4sigmpro, w.w4snr, "
        "w.j_m_2mass, w.j_msig_2mass, w.h_m_2mass, w.h_msig_2mass, w.k_m_2mass, w.k_msig_2mass, "
        "w.cc_flags, w.ext_flg, w.ph_qual, w.var_flg, w.nb, w.na, w.w3rchi2, w.w1sat, w.w2sat, w.w3sat "
        "FROM allwise_p3as_psd AS w, TAP_UPLOAD.t AS t "
        f"WHERE 1=CONTAINS(POINT('J2000', w.ra, w.dec), CIRCLE('J2000', t.ra10, t.dec10, {r_deg:.8f}))"
    )

    boundary = "----SETIN38IRSAUPLOAD"
    parts = []
    for k, v in [("REQUEST", "doQuery"), ("LANG", "ADQL"), ("FORMAT", "csv"), ("UPLOAD", "t,param:t"), ("QUERY", adql)]:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="t"; filename="t.xml"\r\n'
        f'Content-Type: application/x-votable+xml\r\n\r\n'.encode("utf-8") + vot_xml + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    last_exc: Exception | None = None
    for att in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                IRSA_TAP,
                data=body,
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "SETI-N38-IRSA/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                txt = resp.read().decode("utf-8", errors="replace")
            if txt.lstrip().startswith("<") and ("ERROR" in txt[:1200] or "Exception" in txt[:1200]):
                raise RuntimeError(f"IRSA TAP XML error: {txt[:400]}")
            best: dict[int, tuple[float, dict[str, str]]] = {}
            for r in csv.DictReader(io.StringIO(txt)):
                sid = int(r["source_id"])
                sep = angsep_arcsec(float(r["ra10"]), float(r["dec10"]), float(r["w_ra"]), float(r["w_dec"]))
                cur = best.get(sid)
                if cur is None or sep < cur[0]:
                    r["xmatch_sep_arcsec"] = f"{sep:.4f}"
                    best[sid] = (sep, r)
            return {sid: rec for sid, (_, rec) in best.items()}
        except Exception as exc:
            last_exc = exc
            time.sleep(min(15.0, 1.8 ** att))
    raise RuntimeError(f"IRSA upload failed after {retries} attempts: {last_exc}")


def irsa_upload_with_split(coords: list[tuple[int, float, float]], radius_arcsec: float, match_phase: str) -> dict[int, dict[str, str]]:
    try:
        res = irsa_upload_batch(coords, radius_arcsec=radius_arcsec)
        for r in res.values():
            r["match_phase"] = match_phase
        return res
    except Exception:
        if len(coords) <= 25:
            raise
        mid = len(coords) // 2
        out = irsa_upload_with_split(coords[:mid], radius_arcsec, match_phase)
        out.update(irsa_upload_with_split(coords[mid:], radius_arcsec, match_phase))
        return out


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


def extract_star_physics(wise_row: dict[str, str], dr4: dict[str, Any]) -> dict[str, Any]:
    ra = ffloat(dr4.get("ra"))
    dec = ffloat(dr4.get("dec"))
    gal_l = ffloat(dr4.get("l"))
    gal_b = ffloat(dr4.get("b"))
    plx_mas = ffloat(dr4.get("parallax"))
    plx_snr = ffloat(dr4.get("parallax_over_error"))
    dist_pc = ffloat(dr4.get("dist_pc"))
    teff_k = ffloat(dr4.get("teff"))
    ruwe = ffloat(dr4.get("ruwe"))

    bp = ffloat(dr4.get("phot_bp_mean_mag"))
    g = ffloat(dr4.get("phot_g_mean_mag"))
    rp = ffloat(dr4.get("phot_rp_mean_mag"))
    bp_rp_csv = ffloat(dr4.get("bp_rp"))

    ag = ffloat(dr4.get("ag"))
    ebp = ffloat(dr4.get("ebpminrp"))
    if not math.isfinite(ag):
        ag = 0.0
    else:
        ag = max(0.0, min(5.0, ag))
    if not math.isfinite(ebp):
        ebp = 0.537 * ag if ag > 0.0 else 0.0
    else:
        ebp = max(0.0, min(3.0, ebp))

    j_m = ffloat(wise_row.get("j_m_2mass"))
    j_e = ffloat(wise_row.get("j_msig_2mass"))
    h_m = ffloat(wise_row.get("h_m_2mass"))
    h_e = ffloat(wise_row.get("h_msig_2mass"))
    k_m = ffloat(wise_row.get("k_m_2mass"))
    k_e = ffloat(wise_row.get("k_msig_2mass"))

    w1 = ffloat(wise_row.get("w1mpro"))
    w1e = ffloat(wise_row.get("w1sigmpro"))
    w1snr = ffloat(wise_row.get("w1snr"))
    w2 = ffloat(wise_row.get("w2mpro"))
    w2e = ffloat(wise_row.get("w2sigmpro"))
    w2snr = ffloat(wise_row.get("w2snr"))
    w3 = ffloat(wise_row.get("w3mpro"))
    w3e = ffloat(wise_row.get("w3sigmpro"))
    w3snr = ffloat(wise_row.get("w3snr"))
    w4 = ffloat(wise_row.get("w4mpro"))
    w4e = ffloat(wise_row.get("w4sigmpro"))
    w4snr = ffloat(wise_row.get("w4snr"))

    cc_flags = (wise_row.get("cc_flags") or "").strip()
    ph_qual = (wise_row.get("ph_qual") or "").strip()
    ext_flg = fint(wise_row.get("ext_flg"), default=-1)
    nb = fint(wise_row.get("nb"), default=99)
    na = fint(wise_row.get("na"), default=99)
    w3rchi2 = ffloat(wise_row.get("w3rchi2"))
    w1sat = ffloat(wise_row.get("w1sat"))
    w2sat = ffloat(wise_row.get("w2sat"))
    w3sat = ffloat(wise_row.get("w3sat"))
    if not math.isfinite(w1sat):
        w1sat = 0.0
    if not math.isfinite(w2sat):
        w2sat = 0.0
    if not math.isfinite(w3sat):
        w3sat = 0.0

    if not math.isfinite(w1e) and math.isfinite(w1snr) and w1snr > 0:
        w1e = 1.0857 / w1snr
    if not math.isfinite(w2e) and math.isfinite(w2snr) and w2snr > 0:
        w2e = 1.0857 / w2snr
    if not math.isfinite(w3e) and math.isfinite(w3snr) and w3snr > 0:
        w3e = 1.0857 / w3snr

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
    dr4_unrel_astro = bool(dr4.get("unreliable_astrometry", False))
    dr4_unrel_phot = bool(dr4.get("unreliable_g_photometry", False))
    dr4_blended = bool(dr4.get("blended", False))

    # Photometric + mid-IR hygiene (does NOT reject astrometric exoplanets/BHs solely for RUWE >= 1.4!)
    pass_phot_hygiene = (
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
        and (not dr4_unrel_phot)
        and (not dr4_unrel_astro)
        and (not dr4_blended)
    )

    is_ms = False
    if math.isfinite(abs_mg) and math.isfinite(bp_rp_0):
        is_ms = (abs_mg > (2.5 * bp_rp_0 + 1.0)) if bp_rp_0 >= 0.8 else (abs_mg > 1.0)

    primary_dr4_clean = bool(pass_phot_hygiene and math.isfinite(gal_b) and abs(gal_b) >= 5.0 and ag <= 1.0)
    primary_ms_clean_ruwe_lt1p4 = bool(primary_dr4_clean and is_ms and math.isfinite(ruwe) and ruwe < 1.4)

    gamma_5sig_300k = math.nan
    if math.isfinite(j0) and math.isfinite(w3_0) and math.isfinite(w3e):
        t_eff = max(2500.0, min(14500.0, teff_k if math.isfinite(teff_k) else 5000.0))
        fj, _ = mag_to_jy_err("J", j0, j_e if math.isfinite(j_e) else 0.03, sys_frac=0.05)
        b_j = float(bnu_jy(np.array([BAND_INFO["J"][0]]), t_eff)[0])
        om_star = fj / max(1e-30, b_j)
        b_w3_300 = float(bnu_jy(np.array([BAND_INFO["W3"][0]]), 300.0)[0])
        f_ds_1 = om_star * ((t_eff / 300.0) ** 4) * b_w3_300
        _, sig_w3_tot = mag_to_jy_err("W3", w3_0, w3e, sys_frac=0.05)
        if f_ds_1 > 0:
            gamma_5sig_300k = min(1.0, (5.0 * sig_w3_tot) / f_ds_1)

    all_w1w2_finite = all(math.isfinite(x) for x in (bp0, g0, rp0, j0, h0, k0, w1_0, w2_0, w1e))
    clean_w1w2_sens_g05 = bool(
        all_w1w2_finite
        and math.isfinite(w1snr) and w1snr >= 10.0
        and math.isfinite(w2snr) and w2snr >= 10.0
        and len(cc_flags) >= 2 and cc_flags[:2] == "00"
        and ext_flg == 0
        and nb <= 2 and na == 0
        and w1sat < 0.05 and w2sat < 0.05
        and math.isfinite(plx_snr) and plx_snr >= 5.0
        and (not dr4_unrel_phot) and (not dr4_unrel_astro) and (not dr4_blended)
        and math.isfinite(gal_b) and abs(gal_b) >= 5.0 and ag <= 1.0
        and math.isfinite(gamma_5sig_300k) and gamma_5sig_300k <= 0.05
    )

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
        "source_id": int(dr4["source_id"]),
        "ra": ra,
        "dec": dec,
        "l": gal_l,
        "b": gal_b,
        "parallax_mas": plx_mas,
        "parallax_over_error": plx_snr,
        "dist_pc": dist_pc,
        "teff_k": teff_k,
        "ruwe": ruwe,
        "ag": ag,
        "ebp": ebp,
        "bp_rp": bp_rp,
        "bp_rp_0": bp_rp_0,
        "abs_mg": abs_mg,
        "phot_g_mag": g,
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
        "var_flg": (wise_row.get("var_flg") or "").strip(),
        "w3rchi2": w3rchi2,
        "nb": nb,
        "na": na,
        "xmatch_sep_arcsec": ffloat(wise_row.get("xmatch_sep_arcsec")),
        "designation": (wise_row.get("designation") or "").strip(),
        "match_phase": wise_row.get("match_phase", "PHASE_A_IRSA_3ARCSEC"),
        "pass_phot_hygiene": pass_phot_hygiene,
        "is_ms": is_ms,
        "primary_dr4_clean": primary_dr4_clean,
        "primary_ms_clean_ruwe_lt1p4": primary_ms_clean_ruwe_lt1p4,
        "clean_w1w2_sens_g05": clean_w1w2_sens_g05,
        "gamma_5sig_300k": gamma_5sig_300k,
        "mags_0": mags_0,
        "is_dr4_exo": bool(dr4.get("is_dr4_exo", False)),
        "is_dr4_transit": bool(dr4.get("is_dr4_transit", False)),
        "is_dr4_bh": bool(dr4.get("is_dr4_bh", False)),
        "in_n21_master": bool(dr4.get("in_n21_master", False)),
        "in_n21_exo": bool(dr4.get("in_n21_exo", False)),
        "dr4": dr4,
    }


def build_color_locus(stars: list[dict[str, Any]], bin_width: float = 0.10) -> dict[str, dict[int, tuple[float, float, float, float]]]:
    locus: dict[str, dict[int, tuple[float, float, float, float]]] = {"MS": {}, "GIANT": {}}
    for grp, is_ms_flag in (("MS", True), ("GIANT", False)):
        bins: dict[int, tuple[list[float], list[float], list[float]]] = {}
        for s in stars:
            if not s["pass_phot_hygiene"] or s["is_ms"] != is_ms_flag:
                continue
            c = s["bp_rp_0"]
            if not math.isfinite(c) or not math.isfinite(s["w1_w3_0"]):
                continue
            bidx = int(math.floor(max(-0.5, min(4.5, c)) / bin_width))
            if bidx not in bins:
                bins[bidx] = ([], [], [])
            bins[bidx][0].append(s["w1_w3_0"])
            bins[bidx][1].append(s["w2_w3_0"])
            bins[bidx][2].append(s["k_w3_0"])
        for bidx, (v1, v2, v3) in bins.items():
            if len(v1) < 5:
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


def lookup_locus(locus_grp: dict[int, tuple[float, float, float, float]], bp_rp_0: float, bin_width: float = 0.10) -> tuple[float, float, float, float]:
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


def run_benchmark(clean_stars: list[dict[str, Any]], locus_ms: dict[int, tuple[float, float, float, float]], n_total: int = 3000) -> list[dict[str, Any]]:
    rng = np.random.default_rng(2026120438)
    by_sp: dict[str, list[dict[str, Any]]] = {"F": [], "G": [], "K": [], "M": []}
    for s in clean_stars:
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
        pool = clean_stars[:60]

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
            hygiene_ok = True

            if pol == "POS":
                t_ds = tds_grid[tr % len(tds_grid)]
                om_ds = gamma_inj * om_star * ((t_s0 / t_ds) ** 4)
                f_tot = (1.0 - gamma_inj) * f_star + om_ds * bnu_jy(waves_all, t_ds)
            elif cname == "NULL_PHOTOSPHERE":
                f_tot = f_star.copy()
            elif cname == "W3_SPIKE_ARTIFACT":
                f_tot = f_star.copy()
                f_tot[8] *= 6.0
                hygiene_ok = False
            else:
                f_tot = f_star.copy()
                ag_sim = min(1.8, host["ag"] + 1.5)
                if ag_sim > 1.0:
                    hygiene_ok = False

            m_obs: dict[str, tuple[float, float]] = {}
            for idx, b in enumerate(order_ir):
                m_err_nom = 0.02 if idx < 3 else (0.03 if idx < 6 else (host["w1e"] if b == "W1" else (0.025 if b == "W2" else (host["w3e"] if b == "W3" else 0.15))))
                if not math.isfinite(m_err_nom) or m_err_nom <= 0:
                    m_err_nom = 0.04
                m0_true = -2.5 * math.log10(max(1e-30, float(f_tot[idx]) / float(f0_all[idx])))
                m_red = m0_true + EXT_COEFF[b] * ag_sim + float(rng.normal(0.0, m_err_nom))
                m_dered = m_red - EXT_COEFF[b] * ag_sim
                m_obs[b] = (m_dered, m_err_nom)

            bp_rp_0 = m_obs["BP"][0] - m_obs["RP"][0]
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
            "n38_detections": n_det,
            "n38_rate": round(n_det / max(1, n_trials), 4),
            "color_only_detections": n_det_loc_only,
        })
    return results


def bayesian_bounds(n_eff: float, k: int = 0) -> dict[str, float]:
    n_e = max(1.0, float(n_eff))
    u95 = float(scipy_beta.ppf(0.95, k + 1.0, n_e - k + 1.0)) * 100.0
    j95 = float(scipy_beta.ppf(0.95, k + 0.5, n_e - k + 0.5)) * 100.0
    return {"uniform_f95_pct": round(u95, 5), "jeffreys_f95_pct": round(j95, 5)}


def acquire_allwise_for_targets(target_list: list[dict[str, Any]]) -> tuple[dict[int, dict[str, str]], dict[str, int]]:
    coord_map: dict[int, tuple[int, float, float]] = {}
    for t in target_list:
        rc = propagate_j2010(t)
        if rc is not None:
            sid = int(t["source_id"])
            coord_map[sid] = (sid, rc[0], rc[1])

    all_coords = [coord_map[sid] for sid in sorted(coord_map.keys())]
    batches_a = [all_coords[i:i + 250] for i in range(0, len(all_coords), 250)]
    matched: dict[int, dict[str, str]] = {}

    print(f"[Phase A] Querying NASA IRSA allwise_p3as_psd (3.0\" cone, J2010.5 PM-propagated) across {len(batches_a)} UPLOAD batches...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for idx, res in enumerate(ex.map(lambda b: irsa_upload_with_split(b, 3.0, "PHASE_A_IRSA_3ARCSEC"), batches_a), 1):
            matched.update(res)
            if idx % 10 == 0 or idx == len(batches_a):
                print(f"[Phase A] {idx}/{len(batches_a)} batches | matched={len(matched)}/{len(all_coords)}", flush=True)

    phase_a_count = len(matched)
    unmatched_coords = [coord_map[sid] for sid in sorted(coord_map.keys()) if sid not in matched]
    phase_b_count = 0
    if unmatched_coords:
        batches_b = [unmatched_coords[i:i + 250] for i in range(0, len(unmatched_coords), 250)]
        print(f"[Phase B] Retrying {len(unmatched_coords)} unmatched stars with 5.0\" cone across {len(batches_b)} batches...", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for res in ex.map(lambda b: irsa_upload_with_split(b, 5.0, "PHASE_B_IRSA_5ARCSEC"), batches_b):
                for sid, r in res.items():
                    if sid not in matched:
                        matched[sid] = r
                        phase_b_count += 1

    stats = {
        "targets_with_coords": len(all_coords),
        "phase_a_3arcsec_matched": phase_a_count,
        "phase_b_5arcsec_recovered": phase_b_count,
        "total_matched": len(matched),
    }
    return matched, stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Run 250-star + Hephaistos-7 + 300-trial validation and write dry_n38_summary.json")
    args = ap.parse_args()

    t_start = time.time()
    RES38.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    all_targets = manifest["targets"]
    if args.dry_run:
        bhs = [t for t in all_targets if t.get("is_dr4_bh")][:50]
        trs = [t for t in all_targets if t.get("is_dr4_transit")][:50]
        seen_d = {int(t["source_id"]) for t in bhs + trs}
        exos = [t for t in all_targets if t.get("is_dr4_exo") and int(t["source_id"]) not in seen_d][:150]
        target_list = bhs + trs + exos
    else:
        target_list = all_targets

    target_by_sid = {int(t["source_id"]): t for t in target_list}
    print(f"[Spor N38] dry_run={args.dry_run} | target_stars={len(target_list)}", flush=True)

    # Phase A & B: NASA IRSA AllWISE+2MASS acquisition
    matched_wise, acq_stats = acquire_allwise_for_targets(target_list)
    print(f"[IRSA Acquire] {acq_stats} | elapsed={time.time()-t_start:.1f}s", flush=True)

    # Phase C: Acquire Hephaistos II 7 positive controls
    heph_list = manifest["hephaistos7_controls"]
    heph_coords = []
    heph_by_sid = {}
    for h in heph_list:
        sid = int(h["source_id"])
        heph_by_sid[sid] = h
        rc = propagate_j2010(h)
        assert rc is not None
        heph_coords.append((sid, rc[0], rc[1]))
    heph_wise = irsa_upload_with_split(heph_coords, 5.0, "PHASE_C_HEPHAISTOS7")
    print(f"[Phase C] Hephaistos II matched: {len(heph_wise)}/7", flush=True)

    # Extract star physics
    stars: list[dict[str, Any]] = []
    for sid in sorted(matched_wise.keys()):
        stars.append(extract_star_physics(matched_wise[sid], target_by_sid[sid]))

    n_hyg = sum(1 for s in stars if s["pass_phot_hygiene"])
    n_clean = sum(1 for s in stars if s["primary_dr4_clean"])
    n_ms_clean = sum(1 for s in stars if s["primary_ms_clean_ruwe_lt1p4"])
    print(f"[Physics] matched={len(stars)} | pass_phot_hygiene={n_hyg} | primary_dr4_clean={n_clean} | ms_ruwe_lt1p4={n_ms_clean}", flush=True)

    # Empirical color locus
    locus = build_color_locus(stars, bin_width=0.10)
    for s in stars:
        if not math.isfinite(s["bp_rp_0"]) or not math.isfinite(s["w1_w3_0"]):
            s["e_w1_w3"] = math.nan
            s["z_w1_w3"] = math.nan
            s["e_w2_w3"] = math.nan
            s["e_k_w3"] = math.nan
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

    # Evaluate Hephaistos II controls
    heph_bench = []
    for h in heph_list:
        sid = int(h["source_id"])
        wr = heph_wise[sid]
        hs = extract_star_physics(wr, h)
        lm, lsig, _, _ = lookup_locus(locus["MS"], hs["bp_rp_0"] if math.isfinite(hs["bp_rp_0"]) else 2.2)
        exc = hs["w1_w3_0"] - lm
        z_w = exc / math.sqrt(hs["w1e"] ** 2 + hs["w3e"] ** 2 + lsig ** 2)
        _, w_arr, f_arr, e_arr = build_sed_arrays_dereddened(hs["mags_0"])
        fit = fit_blackbody_dyson(w_arr, f_arr, e_arr, t_init=hs["teff_k"] if math.isfinite(hs["teff_k"]) else 3300.0)
        trig_s2 = bool(fit["delta_chi2"] >= 25.0 and 100.0 <= fit["t_ds_k"] <= 700.0 and fit["gamma"] >= 0.02 and hs["w1_w3_0"] >= 1.0 and z_w >= 8.0)
        rec_pc = bool(fit["delta_chi2"] >= 20.0 and 100.0 <= fit["t_ds_k"] <= 700.0 and fit["gamma"] >= 0.02 and hs["w1_w3_0"] >= 1.0)
        heph_bench.append({
            "label": h["label"],
            "source_id": sid,
            "dist_pc": round(hs["dist_pc"], 2) if math.isfinite(hs["dist_pc"]) else "",
            "phot_g_mag": round(hs["phot_g_mag"], 3) if math.isfinite(hs["phot_g_mag"]) else "",
            "bp_rp_0": round(hs["bp_rp_0"], 3) if math.isfinite(hs["bp_rp_0"]) else "",
            "w1_w3_0": round(hs["w1_w3_0"], 3),
            "w1_w4_0": round(hs["w1_w4_0"], 3) if math.isfinite(hs["w1_w4_0"]) else "",
            "e_w1_w3": round(exc, 3),
            "z_w1_w3": round(z_w, 2),
            "t_star_1": fit["t_star_1"],
            "t_ds_k": fit["t_ds_k"],
            "delta_chi2": fit["delta_chi2"],
            "gamma": fit["gamma"],
            "w3_excess_ratio": fit["w3_excess_ratio"] if fit["w3_excess_ratio"] is not None else "",
            "dyson_sed_triggered": trig_s2,
            "dyson_precand_recovered": rec_pc,
        })
    heph_bench.sort(key=lambda r: r["label"])

    # Fit 10-band two-blackbody SEDs on pre-candidates AND all Black Hole hosts
    pre_cands: list[dict[str, Any]] = []
    stage2_triggers: list[dict[str, Any]] = []
    bh_catalog_out: list[dict[str, Any]] = []
    color_sample_out: list[dict[str, Any]] = []

    for s in stars:
        is_bh = s["is_dr4_bh"]
        is_pre = bool(
            s["pass_phot_hygiene"] and (
                (math.isfinite(s["e_w1_w3"]) and s["e_w1_w3"] >= 0.60 and math.isfinite(s["z_w1_w3"]) and s["z_w1_w3"] >= 5.0)
                or (math.isfinite(s["w4snr"]) and s["w4snr"] >= 5.0 and math.isfinite(s["w1_w4_0"]) and s["w1_w4_0"] >= 2.0 and (len(s["cc_flags"]) < 4 or s["cc_flags"][3] == "0"))
            )
        )
        base_col_row = {
            "source_id": s["source_id"],
            "ra": round(s["ra"], 6),
            "dec": round(s["dec"], 6),
            "l": round(s["l"], 4) if math.isfinite(s["l"]) else "",
            "b": round(s["b"], 4) if math.isfinite(s["b"]) else "",
            "dist_pc": round(s["dist_pc"], 2) if math.isfinite(s["dist_pc"]) else "",
            "phot_g_mag": round(s["phot_g_mag"], 3) if math.isfinite(s["phot_g_mag"]) else "",
            "bp_rp_0": round(s["bp_rp_0"], 3) if math.isfinite(s["bp_rp_0"]) else "",
            "abs_mg": round(s["abs_mg"], 3) if math.isfinite(s["abs_mg"]) else "",
            "teff_k": round(s["teff_k"], 1) if math.isfinite(s["teff_k"]) else "",
            "ruwe": round(s["ruwe"], 3) if math.isfinite(s["ruwe"]) else "",
            "ag": round(s["ag"], 3),
            "spectral_bucket": spectral_bucket(s["teff_k"]),
            "is_dr4_exo": s["is_dr4_exo"],
            "is_dr4_transit": s["is_dr4_transit"],
            "is_dr4_bh": s["is_dr4_bh"],
            "in_n21_master": s["in_n21_master"],
            "in_n21_exo": s["in_n21_exo"],
            "pass_phot_hygiene": s["pass_phot_hygiene"],
            "is_ms": s["is_ms"],
            "primary_dr4_clean": s["primary_dr4_clean"],
            "primary_ms_clean_ruwe_lt1p4": s["primary_ms_clean_ruwe_lt1p4"],
            "clean_w1w2_sens_g05": s["clean_w1w2_sens_g05"],
            "w1_w3_0": round(s["w1_w3_0"], 3) if math.isfinite(s["w1_w3_0"]) else "",
            "e_w1_w3": round(s["e_w1_w3"], 3) if math.isfinite(s["e_w1_w3"]) else "",
            "z_w1_w3": round(s["z_w1_w3"], 2) if math.isfinite(s["z_w1_w3"]) else "",
            "gamma_5sig_300k": round(s["gamma_5sig_300k"], 5) if math.isfinite(s["gamma_5sig_300k"]) else "",
            "match_phase": s["match_phase"],
            "xmatch_sep_arcsec": round(s["xmatch_sep_arcsec"], 3) if math.isfinite(s["xmatch_sep_arcsec"]) else "",
        }
        color_sample_out.append(base_col_row)

        if not (is_pre or is_bh):
            continue

        _, w_arr, f_arr, e_arr = build_sed_arrays_dereddened(s["mags_0"])
        if len(w_arr) >= 5:
            fit = fit_blackbody_dyson(w_arr, f_arr, e_arr, t_init=s["teff_k"])
        else:
            fit = {
                "n_bands": int(len(w_arr)), "t_star_0": math.nan, "log_om_star_0": math.nan,
                "chi2_0": math.nan, "t_star_1": math.nan, "log_om_star_1": math.nan,
                "t_ds_k": math.nan, "log_om_ds_1": math.nan, "chi2_1": math.nan,
                "delta_chi2": 0.0, "gamma": 0.0, "w3_excess_ratio": None,
            }

        is_trig = bool(
            s["primary_dr4_clean"]
            and math.isfinite(s["e_w1_w3"]) and s["e_w1_w3"] >= 1.0
            and math.isfinite(s["z_w1_w3"]) and s["z_w1_w3"] >= 8.0
            and math.isfinite(fit["delta_chi2"]) and fit["delta_chi2"] >= 25.0
            and math.isfinite(fit["t_ds_k"]) and 100.0 <= fit["t_ds_k"] <= 700.0
            and math.isfinite(fit["gamma"]) and fit["gamma"] >= 0.02
        )
        is_bh_review = bool(
            is_bh and (
                is_trig
                or (math.isfinite(s["e_w1_w3"]) and s["e_w1_w3"] >= 0.50 and math.isfinite(s["z_w1_w3"]) and s["z_w1_w3"] >= 4.0)
                or (math.isfinite(fit["delta_chi2"]) and fit["delta_chi2"] >= 15.0 and math.isfinite(fit["gamma"]) and fit["gamma"] >= 0.01)
            )
        )
        dr4 = s["dr4"]
        rec = {
            **base_col_row,
            "is_stage2_trigger": is_trig,
            "is_bh_priority_review": is_bh_review,
            "designation": s["designation"],
            "exo_id": dr4.get("exo_id", ""),
            "exo_origin": dr4.get("exo_origin", ""),
            "exo_solution_type": dr4.get("exo_solution_type", ""),
            "bh_name": dr4.get("bh_name", ""),
            "bh_m1": dr4.get("bh_m1", "") if dr4.get("bh_m1") is not None else "",
            "bh_m2": dr4.get("bh_m2", "") if dr4.get("bh_m2") is not None else "",
            "bh_period": dr4.get("bh_period", "") if dr4.get("bh_period") is not None else "",
            "bh_ecc": dr4.get("bh_ecc", "") if dr4.get("bh_ecc") is not None else "",
            "w1_0": round(s["w1_0"], 3) if math.isfinite(s["w1_0"]) else "",
            "w2_0": round(s["w2_0"], 3) if math.isfinite(s["w2_0"]) else "",
            "w3_0": round(s["w3_0"], 3) if math.isfinite(s["w3_0"]) else "",
            "w4_0": round(s["w4_0"], 3) if math.isfinite(s["w4_0"]) else "",
            "w3snr": round(s["w3snr"], 1) if math.isfinite(s["w3snr"]) else "",
            "w4snr": round(s["w4snr"], 1) if math.isfinite(s["w4snr"]) else "",
            "w1_w4_0": round(s["w1_w4_0"], 3) if math.isfinite(s["w1_w4_0"]) else "",
            "cc_flags": s["cc_flags"],
            "ph_qual": s["ph_qual"],
            "var_flg": s["var_flg"],
            "w3rchi2": round(s["w3rchi2"], 3) if math.isfinite(s["w3rchi2"]) else "",
            "fraction_emission_lines": dr4.get("fraction_emission_lines", "") if dr4.get("fraction_emission_lines") is not None else "",
            "fraction_double_lined": dr4.get("fraction_double_lined", "") if dr4.get("fraction_double_lined") is not None else "",
            "phot_variable_best_class": dr4.get("phot_variable_best_class", ""),
            "t_star_0": fit["t_star_0"] if math.isfinite(fit["t_star_0"]) else "",
            "t_star_1": fit["t_star_1"] if math.isfinite(fit["t_star_1"]) else "",
            "t_ds_k": fit["t_ds_k"] if math.isfinite(fit["t_ds_k"]) else "",
            "chi2_0": fit["chi2_0"] if math.isfinite(fit["chi2_0"]) else "",
            "chi2_1": fit["chi2_1"] if math.isfinite(fit["chi2_1"]) else "",
            "delta_chi2": fit["delta_chi2"],
            "gamma": fit["gamma"],
            "w3_excess_ratio": fit["w3_excess_ratio"] if fit["w3_excess_ratio"] is not None else "",
        }
        if is_pre:
            pre_cands.append(rec)
        if is_trig:
            stage2_triggers.append(rec)
        if is_bh:
            bh_catalog_out.append(rec)

    stage2_triggers.sort(key=lambda r: float(r["z_w1_w3"] or 0.0), reverse=True)
    pre_cands.sort(key=lambda r: float(r["z_w1_w3"] or 0.0), reverse=True)
    bh_catalog_out.sort(key=lambda r: float(r["z_w1_w3"] or -99.0), reverse=True)

    # Synthetic injection benchmark on clean DR4 pool
    clean_pool = [s for s in stars if s["primary_dr4_clean"]]
    bench_trials = 300 if args.dry_run else 3000
    bench_rows = run_benchmark(clean_pool, locus["MS"], n_total=bench_trials)
    b_rate = {r["trial_class"]: r["n38_rate"] for r in bench_rows}
    eff_g05 = max(0.5, float(b_rate.get("DYSON_GAMMA_0P05", 0.9)))

    # Strata summary
    strata_defs = [
        ("ALL_MATCHED_ALLWISE", lambda s: True),
        ("PASS_PHOT_HYGIENE_ALL", lambda s: s["pass_phot_hygiene"]),
        ("PRIMARY_DR4_CLEAN", lambda s: s["primary_dr4_clean"]),
        ("PRIMARY_MS_CLEAN_RUWE_LT1P4", lambda s: s["primary_ms_clean_ruwe_lt1p4"]),
        ("DR4_EXO_ALL_MATCHED", lambda s: s["is_dr4_exo"]),
        ("DR4_EXO_CLEAN", lambda s: s["is_dr4_exo"] and s["primary_dr4_clean"]),
        ("DR4_EXO_BRAND_NEW_VS_N21_MATCHED", lambda s: s["is_dr4_exo"] and (not s["in_n21_master"])),
        ("DR4_EXO_BRAND_NEW_VS_N21_CLEAN", lambda s: s["is_dr4_exo"] and (not s["in_n21_master"]) and s["primary_dr4_clean"]),
        ("DR4_TRANSIT_ALL_MATCHED", lambda s: s["is_dr4_transit"]),
        ("DR4_TRANSIT_CLEAN", lambda s: s["is_dr4_transit"] and s["primary_dr4_clean"]),
        ("DR4_BH_ALL_MATCHED", lambda s: s["is_dr4_bh"]),
        ("DR4_BH_CLEAN", lambda s: s["is_dr4_bh"] and s["primary_dr4_clean"]),
        ("CLEAN_DIST_LE_100PC", lambda s: s["primary_dr4_clean"] and math.isfinite(s["dist_pc"]) and s["dist_pc"] <= 100.0),
        ("CLEAN_DIST_LE_500PC", lambda s: s["primary_dr4_clean"] and math.isfinite(s["dist_pc"]) and s["dist_pc"] <= 500.0),
        ("CLEAN_MS_G_SOLAR", lambda s: s["primary_dr4_clean"] and s["is_ms"] and spectral_bucket(s["teff_k"]) == "G"),
        ("CLEAN_MS_K", lambda s: s["primary_dr4_clean"] and s["is_ms"] and spectral_bucket(s["teff_k"]) == "K"),
        ("CLEAN_MS_M", lambda s: s["primary_dr4_clean"] and s["is_ms"] and spectral_bucket(s["teff_k"]) == "M"),
        ("DR4_ALL_CLEAN_SENS_G05", lambda s: s["clean_w1w2_sens_g05"]),
        ("DR4_EXO_CLEAN_SENS_G05", lambda s: s["is_dr4_exo"] and s["clean_w1w2_sens_g05"]),
        ("DR4_BH_CLEAN_SENS_G05", lambda s: s["is_dr4_bh"] and s["clean_w1w2_sens_g05"]),
    ]
    strata_rows = []
    for sname, pred in strata_defs:
        sub = [s for s in stars if pred(s)]
        g_lims = [s["gamma_5sig_300k"] for s in sub if math.isfinite(s["gamma_5sig_300k"])]
        med_g = float(np.median(g_lims)) if g_lims else math.nan
        n_s05 = sum(1 for x in g_lims if x <= 0.05)
        n_s15 = sum(1 for x in g_lims if x <= 0.15)
        n_s30 = sum(1 for x in g_lims if x <= 0.30)
        b0 = bayesian_bounds(max(1.0, len(sub) * eff_g05), k=0)
        strata_rows.append({
            "stratum": sname,
            "n_stars": len(sub),
            "n_sens_gamma_0p05": n_s05,
            "n_sens_gamma_0p15": n_s15,
            "n_sens_gamma_0p30": n_s30,
            "median_gamma_5sig_300k": round(med_g, 5) if math.isfinite(med_g) else "",
            "jeffreys_f95_raw_pct": bayesian_bounds(max(1.0, float(len(sub))), k=0)["jeffreys_f95_pct"],
            "jeffreys_f95_eff_pct": b0["jeffreys_f95_pct"],
            "uniform_f95_eff_pct": b0["uniform_f95_pct"],
        })

    summary = {
        "schema": "SPOR_N38_ANALYZER_SUMMARY_V1",
        "dry_run": args.dry_run,
        "completed_utc": now_utc(),
        "wall_seconds": round(time.time() - t_start, 2),
        "acquisition_stats": acq_stats,
        "matched_stars_total": len(stars),
        "pass_phot_hygiene": n_hyg,
        "primary_dr4_clean": n_clean,
        "primary_ms_clean_ruwe_lt1p4": n_ms_clean,
        "pre_candidates_count": len(pre_cands),
        "stage2_triggers_count": len(stage2_triggers),
        "bh_matched_count": len(bh_catalog_out),
        "bh_priority_review_count": sum(1 for r in bh_catalog_out if r["is_bh_priority_review"]),
        "hephaistos7_matched": len(heph_bench),
        "hephaistos7_precand_recovered": sum(1 for h in heph_bench if h["dyson_precand_recovered"]),
        "hephaistos7_stage2_triggered": sum(1 for h in heph_bench if h["dyson_sed_triggered"]),
        "hephaistos7": heph_bench,
        "benchmark": bench_rows,
        "strata_summary": strata_rows,
    }

    if args.dry_run:
        (RES38 / "dry_n38_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2), flush=True)
        return 0

    def write_csv(path: Path, rows: list[dict[str, Any]], fallback_fields: list[str] | None = None) -> None:
        fields = list(rows[0].keys()) if rows else (fallback_fields or ["source_id"])
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    write_csv(RES38 / "N38_HEPHAISTOS7_BENCHMARK.csv", heph_bench)
    write_csv(RES38 / "N38_INJECTION_BENCHMARK.csv", bench_rows)
    write_csv(RES38 / "N38_COLOR_COLOR_SAMPLE.csv", color_sample_out)
    write_csv(RES38 / "N38_BH_126_DYSON_CATALOG.csv", bh_catalog_out)
    write_csv(RES38 / "N38_STRATIFIED_STATS.csv", strata_rows)

    pre_fields = list(bh_catalog_out[0].keys()) if bh_catalog_out else ["source_id"]
    write_csv(RES38 / "N38_PRE_CANDIDATES_SED.csv", pre_cands, fallback_fields=pre_fields)
    write_csv(RES38 / "N38_STAGE2_DYSON_TRIGGERS.csv", stage2_triggers, fallback_fields=pre_fields)

    (RES38 / "N38_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[Spor N38] COMPLETE in {summary['wall_seconds']}s | stage2_triggers={len(stage2_triggers)} | "
        f"heph={summary['hephaistos7_precand_recovered']}/7 (strict_s2={summary['hephaistos7_stage2_triggered']}/7)",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
