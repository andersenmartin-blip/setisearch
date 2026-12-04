#!/usr/bin/env python3
"""
Stage 3 Live Multi-Archive Forensic & All-Sky Radio Vetting for Spor N38:
  - Vets 100% of N38_STAGE2_DYSON_TRIGGERS.csv + all is_bh_priority_review stars
    + top 15 primary_dr4_clean sub-gate tails.
  - Queries ESA Gaia DR4 (10" all-sky neighbors + native DR4 emission/SB2/DSC/var),
    Harvard SIMBAD TAP (10" basic + otypes), NASA IRSA neowiser_p1bs_psd (10-yr IR
    variability), CSIRO CASDA RACS (888 & 1367.5 MHz), and Legacy Viewer FITS cutouts
    (ls-dr10, unwise-neo7, vlass1.2 3 GHz) packed into results/n38_cutouts.npz.
  - Also cross-matches all matched Gaia DR4 Black Hole hosts against RACS & VLASS.
  - Strict ZERO FORCED NEGATIVES policy with exact Bayesian Beta bounds across
    all N38 strata and deduplicated N21+N38 Exoplanet-Host census.
"""
from __future__ import annotations

import socket

_orig_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, fam=0, t=0, pr=0, fl=0: _orig_getaddrinfo(
    h, p, socket.AF_INET, t, pr, fl
)

import collections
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
from astropy.io import fits
from scipy.stats import beta as scipy_beta

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census"
RES38 = WS38 / "results"
N21_RES = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census/results"

ESA_TAP = "https://gea.esac.esa.int/tap-server/tap/sync"
NOIRLAB_TAP = "https://datalab.noirlab.edu/tap/sync"
SIMBAD_TAP = "https://simbad.harvard.edu/simbad/sim-tap/sync"
IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
CASDA_TAP = "https://casda.csiro.au/casda_vo_tools/tap/sync"


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def ffloat(v: Any) -> float:
    if v is None:
        return math.nan
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "null", "none", "inf", "-inf", "--"):
        return math.nan
    try:
        x = float(s)
        return x if math.isfinite(x) else math.nan
    except ValueError:
        return math.nan


def angsep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cos_a = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_a)))) * 3600.0


def http_bytes(url: str, form: dict[str, str] | None = None, timeout: int = 20, retries: int = 2) -> bytes:
    data = urllib.parse.urlencode(form).encode("utf-8") if form else None
    last_exc: Exception | None = None
    for att in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N38-Stage3/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:
            last_exc = exc
            time.sleep(min(6.0, 1.5 ** att))
    raise RuntimeError(f"HTTP failed ({url}): {last_exc}")


def tap_csv(url: str, query: str, timeout: int = 20, retries: int = 2) -> list[dict[str, str]]:
    raw = http_bytes(
        url,
        form={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query},
        timeout=timeout,
        retries=retries,
    )
    txt = raw.decode("utf-8", errors="replace")
    if txt.lstrip().startswith("<") and ("ERROR" in txt[:1000] or "Exception" in txt[:1000]):
        raise RuntimeError(f"TAP error {url}: {txt[:400]}")
    return list(csv.DictReader(io.StringIO(txt)))


def fetch_fits_img(ra: float, dec: float, layer: str, pixscale: float, size: int) -> np.ndarray | None:
    url = f"https://www.legacysurvey.org/viewer/fits-cutout?ra={ra:.6f}&dec={dec:.6f}&layer={layer}&pixscale={pixscale}&size={size}"
    try:
        raw = http_bytes(url, timeout=20, retries=2)
        if not raw.startswith(b"SIMPLE"):
            return None
        with fits.open(io.BytesIO(raw)) as hdul:
            for h in hdul:
                if h.data is not None and h.data.ndim >= 2:
                    return np.array(h.data, dtype=np.float32)
    except Exception:
        return None
    return None


def collapse_2d(img: np.ndarray | None) -> np.ndarray | None:
    if img is None:
        return None
    if img.ndim == 2:
        return img
    if img.ndim == 3:
        if img.shape[0] == 3:
            return img[1]
        return np.nanmean(img, axis=0)
    return np.nanmean(img.reshape((-1, img.shape[-2], img.shape[-1])), axis=0)


def measure_vlass(img: np.ndarray | None, dec: float) -> dict[str, Any]:
    if dec < -40.0 or img is None:
        return {"vlass_covered": False, "vlass_peak_snr": None, "vlass_peak_mjy": None}
    arr = collapse_2d(img).astype(float)
    fin = arr[np.isfinite(arr)]
    if len(fin) < 100:
        return {"vlass_covered": False, "vlass_peak_snr": None, "vlass_peak_mjy": None}
    med = float(np.median(fin))
    mad = max(1e-8, 1.4826 * float(np.median(np.abs(fin - med))))
    h, w = arr.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.ogrid[:h, :w]
    mask = ((yy - cy) ** 2 + (xx - cx) ** 2) <= 10.0 ** 2
    sub = arr[mask] - med
    fin_sub = sub[np.isfinite(sub)]
    if len(fin_sub) == 0:
        return {"vlass_covered": False, "vlass_peak_snr": None, "vlass_peak_mjy": None}
    peak_jy = float(np.max(fin_sub))
    return {
        "vlass_covered": True,
        "vlass_peak_snr": round(peak_jy / mad, 2),
        "vlass_peak_mjy": round(peak_jy * 1000.0, 3),
    }


def measure_unwise(img: np.ndarray | None, pixscale: float = 2.75) -> dict[str, Any]:
    if img is None:
        return {"unwise_valid": False, "unwise_offset_arcsec": None, "unwise_center_snr": None}
    arr = collapse_2d(img).astype(float)
    fin = arr[np.isfinite(arr)]
    if len(fin) < 64:
        return {"unwise_valid": False, "unwise_offset_arcsec": None, "unwise_center_snr": None}
    med = float(np.median(fin))
    mad = max(1e-8, 1.4826 * float(np.median(np.abs(fin - med))))
    h, w = arr.shape
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    yy, xx = np.mgrid[:h, :w]
    box = ((yy - cy) ** 2 + (xx - cx) ** 2) <= 3.2 ** 2
    sub = np.maximum(0.0, np.where(box & np.isfinite(arr), arr - med, 0.0))
    tot = float(np.sum(sub))
    if tot <= 0:
        return {"unwise_valid": True, "unwise_offset_arcsec": None, "unwise_center_snr": 0.0}
    y_c = float(np.sum(sub * yy) / tot)
    x_c = float(np.sum(sub * xx) / tot)
    off_arcsec = math.hypot(y_c - cy, x_c - cx) * pixscale
    peak = float(np.max(sub))
    return {
        "unwise_valid": True,
        "unwise_offset_arcsec": round(off_arcsec, 2),
        "unwise_center_snr": round(peak / mad, 1),
    }


def measure_ls_cutout(img: np.ndarray | None, pixscale: float = 0.262) -> dict[str, Any]:
    if img is None:
        return {"ls_cutout_valid": False, "ls_center_snr": None, "ls_offcenter_peak_snr": None, "ls_half_light_arcsec": None}
    arr = collapse_2d(img).astype(float)
    fin = arr[np.isfinite(arr)]
    if len(fin) < 100 or float(np.std(fin)) <= 0.0:
        return {"ls_cutout_valid": False, "ls_center_snr": None, "ls_offcenter_peak_snr": None, "ls_half_light_arcsec": None}
    med = float(np.median(fin))
    mad = max(1e-8, 1.4826 * float(np.median(np.abs(fin - med))))
    h, w = arr.shape
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    yy, xx = np.mgrid[:h, :w]
    rr_arc = np.hypot(yy - cy, xx - cx) * pixscale
    sub = arr - med
    cen_mask = rr_arc <= 1.5
    ann_mask = (rr_arc > 2.0) & (rr_arc <= 9.0)
    cen_peak = float(np.nanmax(sub[cen_mask])) if np.any(np.isfinite(sub[cen_mask])) else 0.0
    ann_peak = float(np.nanmax(sub[ann_mask])) if np.any(np.isfinite(sub[ann_mask])) else 0.0
    # Half-light radius within 5"
    r5 = rr_arc <= 5.0
    pos = np.maximum(0.0, np.where(r5 & np.isfinite(sub), sub, 0.0))
    tot = float(np.sum(pos))
    hl_arc = None
    if tot > 0:
        rad_vals = rr_arc[r5]
        flx_vals = pos[r5]
        order = np.argsort(rad_vals)
        csum = np.cumsum(flx_vals[order])
        idx = int(np.searchsorted(csum, 0.5 * tot))
        idx = min(idx, len(order) - 1)
        hl_arc = round(float(rad_vals[order[idx]]), 2)
    return {
        "ls_cutout_valid": True,
        "ls_center_snr": round(cen_peak / mad, 1),
        "ls_offcenter_peak_snr": round(ann_peak / mad, 1),
        "ls_half_light_arcsec": hl_arc,
    }


def batch_casda_racs(stars: list[dict[str, Any]], max_sep_arcsec: float = 15.0) -> dict[int, dict[str, Any]]:
    sub = [s for s in stars if float(s["dec"]) <= 49.0]
    out: dict[int, dict[str, Any]] = {}
    if not sub:
        return out
    specs = [("AS110.racs_low2_v02", "racs_low_888"), ("AS110.racs_mid_25arcsec_sources_v01", "racs_mid_1367")]
    for tbl, tag in specs:
        try:
            col_rows = tap_csv(CASDA_TAP, f"SELECT column_name, unit FROM tap_schema.columns WHERE table_name='{tbl}'", timeout=25)
            cmap = {r["column_name"]: (r.get("unit") or "").lower() for r in col_rows}
            c_name = next((c for c in ("source_name", "name", "id") if c in cmap), list(cmap)[0])
            c_tf = next(c for c in ("total_flux_source", "total_flux", "flux_int", "s_int") if c in cmap)
            c_pf = next((c for c in ("peak_flux", "flux_peak") if c in cmap), c_tf)
            mult = 1000.0 if cmap.get(c_tf, "") == "jy" else 1.0
            sel = f"{c_name}, ra, dec, {c_tf}, {c_pf}"
            bs = 35
            for i in range(0, len(sub), bs):
                chunk = sub[i:i + bs]
                conds = []
                rad = 0.005
                for s in chunk:
                    ra, dec = float(s["ra"]), float(s["dec"])
                    dr = min(5.0, rad / max(0.05, math.cos(math.radians(dec))))
                    rlo, rhi = ra - dr, ra + dr
                    dlo, dhi = max(-90.0, dec - rad), min(90.0, dec + rad)
                    rc = (
                        f"(ra >= {rlo + 360.0:.6f} OR ra <= {rhi:.6f})"
                        if rlo < 0
                        else (f"(ra >= {rlo:.6f} OR ra <= {rhi - 360.0:.6f})" if rhi > 360 else f"ra BETWEEN {rlo:.6f} AND {rhi:.6f}")
                    )
                    conds.append(f"({rc} AND dec BETWEEN {dlo:.6f} AND {dhi:.6f})")
                rows = tap_csv(CASDA_TAP, f"SELECT {sel} FROM {tbl} WHERE {' OR '.join(conds)}", timeout=45)
                for r in rows:
                    r_ra, r_dec = ffloat(r.get("ra")), ffloat(r.get("dec"))
                    if not (math.isfinite(r_ra) and math.isfinite(r_dec)):
                        continue
                    tf = ffloat(r.get(c_tf)) * mult if math.isfinite(ffloat(r.get(c_tf))) else math.nan
                    pf = ffloat(r.get(c_pf)) * mult if math.isfinite(ffloat(r.get(c_pf))) else math.nan
                    for s in chunk:
                        sep = angsep_arcsec(float(s["ra"]), float(s["dec"]), r_ra, r_dec)
                        if sep <= max_sep_arcsec:
                            sid = int(s["source_id"])
                            cur = out.get(sid)
                            if cur is None or (math.isfinite(tf) and tf > (cur.get("racs_flux_mjy") or 0.0)):
                                out[sid] = {
                                    "racs_band": tag,
                                    "racs_name": r.get(c_name, ""),
                                    "racs_flux_mjy": round(tf, 3) if math.isfinite(tf) else None,
                                    "racs_peak_mjy": round(pf, 3) if math.isfinite(pf) else None,
                                    "racs_sep_arcsec": round(sep, 2),
                                }
                time.sleep(0.05)
        except Exception as exc:
            print(f"[WARN] CASDA {tbl}: {exc}", flush=True)
    return out


def re_split_tokens(s: str) -> list[str]:
    out = []
    cur = []
    for ch in s:
        if ch in ("|", ",", ";", " ", "/"):
            if cur:
                out.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


def vet_one_forensic_star(row: dict[str, Any], racs_map: dict[int, dict[str, Any]]) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    sid = int(row["source_id"])
    ra, dec = float(row["ra"]), float(row["dec"])
    cos_d = max(0.05, math.cos(math.radians(dec)))
    cutouts: dict[str, np.ndarray] = {}

    # 1. Legacy Viewer FITS cutouts
    img_ls = fetch_fits_img(ra, dec, "ls-dr10", 0.262, 128)
    img_uw = fetch_fits_img(ra, dec, "unwise-neo7", 2.75, 32)
    img_vl = fetch_fits_img(ra, dec, "vlass1.2", 1.0, 64) if dec >= -40.0 else None

    if img_ls is not None:
        cutouts[f"ls_{sid}"] = collapse_2d(img_ls).astype(np.float32)
    if img_uw is not None:
        cutouts[f"uw_{sid}"] = collapse_2d(img_uw).astype(np.float32)
    if img_vl is not None:
        cutouts[f"vl_{sid}"] = collapse_2d(img_vl).astype(np.float32)

    ls_m = measure_ls_cutout(img_ls, pixscale=0.262)
    uw_m = measure_unwise(img_uw, pixscale=2.75)
    vl_m = measure_vlass(img_vl, dec=dec)
    rc_m = racs_map.get(sid, {})

    # 2. Optional quick NOIRLab ls_dr10.tractor check (graceful fallback if busy)
    dr10_covered = bool(ls_m.get("ls_cutout_valid"))
    dr10_nb_10 = 0
    dr10_ext_10 = 0
    dr10_min_ext_sep = None
    dr10_max_w3_ratio = 0.0
    if dr10_covered:
        try:
            box = 12.0 / 3600.0
            dr = min(1.0, box / cos_d)
            rlo, rhi = ra - dr, ra + dr
            rc = (
                f"(ra >= {rlo + 360.0:.6f} OR ra <= {rhi:.6f})"
                if rlo < 0
                else (f"(ra >= {rlo:.6f} OR ra <= {rhi - 360.0:.6f})" if rhi > 360 else f"ra BETWEEN {rlo:.6f} AND {rhi:.6f}")
            )
            q_dr10 = f"SELECT ra, dec, type, flux_r, flux_w3 FROM ls_dr10.tractor WHERE {rc} AND dec BETWEEN {dec - box:.6f} AND {dec + box:.6f}"
            trows = tap_csv(NOIRLAB_TAP, q_dr10, timeout=8, retries=1)
            if trows:
                self_w3 = 0.0
                nbs = []
                for tr in trows:
                    tra, tdec = ffloat(tr.get("ra")), ffloat(tr.get("dec"))
                    sep = angsep_arcsec(ra, dec, tra, tdec)
                    fw3 = abs(ffloat(tr.get("flux_w3"))) if math.isfinite(ffloat(tr.get("flux_w3"))) else 0.0
                    if sep <= 1.2:
                        self_w3 = max(self_w3, fw3)
                    elif sep <= 10.0:
                        nbs.append((sep, (tr.get("type") or "").strip(), fw3))
                dr10_nb_10 = len(nbs)
                ext_seps = [sp for sp, tp, _ in nbs if tp and tp != "PSF"]
                dr10_ext_10 = len(ext_seps)
                dr10_min_ext_sep = round(min(ext_seps), 2) if ext_seps else None
                if nbs and self_w3 > 0:
                    dr10_max_w3_ratio = round(max(fw for _, _, fw in nbs) / self_w3, 3)
        except Exception:
            pass

    # 3. ESA Gaia DR4 ALL-SKY 10" optical companion audit + native DR4 flags
    gaia_nb_10 = 0
    gaia_min_nb_sep = None
    gaia_min_delta_g = None
    dr4_f_em = ffloat(row.get("fraction_emission_lines"))
    dr4_f_sb2 = ffloat(row.get("fraction_double_lined"))
    dr4_var_class = str(row.get("phot_variable_best_class") or "").strip()
    dr4_dsc_gal = math.nan
    dr4_dsc_qso = math.nan
    self_g = ffloat(row.get("phot_g_mag"))
    try:
        q_g = (
            "SELECT source_id, ra, dec, phot_g_mean_mag, fraction_emission_lines, "
            "fraction_double_lined, classprob_dsc_combmod_galaxy, classprob_dsc_combmod_quasar, "
            "phot_variable_best_class "
            f"FROM gaiadr4.gaia_source WHERE 1=CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {11.0/3600.0:.6f}))"
        )
        grows = tap_csv(ESA_TAP, q_g, timeout=25, retries=2)
        gnbs = []
        for gr in grows:
            gsid = int(gr["source_id"])
            if gsid == sid:
                v_em = ffloat(gr.get("fraction_emission_lines"))
                if math.isfinite(v_em):
                    dr4_f_em = v_em
                v_sb2 = ffloat(gr.get("fraction_double_lined"))
                if math.isfinite(v_sb2):
                    dr4_f_sb2 = v_sb2
                v_gal = ffloat(gr.get("classprob_dsc_combmod_galaxy"))
                if math.isfinite(v_gal):
                    dr4_dsc_gal = v_gal
                v_qso = ffloat(gr.get("classprob_dsc_combmod_quasar"))
                if math.isfinite(v_qso):
                    dr4_dsc_qso = v_qso
                vc = (gr.get("phot_variable_best_class") or "").strip()
                if vc:
                    dr4_var_class = vc
                continue
            sep = angsep_arcsec(ra, dec, float(gr["ra"]), float(gr["dec"]))
            if 0.4 < sep <= 10.0:
                gg = ffloat(gr.get("phot_g_mean_mag"))
                dg = (gg - self_g) if (math.isfinite(gg) and math.isfinite(self_g)) else 99.0
                gnbs.append((sep, dg))
        gaia_nb_10 = len(gnbs)
        if gnbs:
            gaia_min_nb_sep = round(min(sp for sp, _ in gnbs), 2)
            gaia_min_delta_g = round(min(dg for _, dg in gnbs), 2)
    except Exception:
        pass

    # 4. Harvard SIMBAD TAP (10" cone)
    sim_id, sim_otype, sim_otypes_all = "", "", ""
    sim_sep = None
    try:
        q_sim = (
            "SELECT oid, main_id, otype, DISTANCE(POINT('ICRS', ra, dec), "
            f"POINT('ICRS', {ra:.6f}, {dec:.6f}))*3600.0 AS sep_arcsec "
            "FROM basic WHERE CONTAINS(POINT('ICRS', ra, dec), "
            f"CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {10.0/3600.0:.6f}))=1 ORDER BY sep_arcsec ASC"
        )
        srows = tap_csv(SIMBAD_TAP, q_sim, timeout=20, retries=2)
        if srows:
            sim_id = (srows[0].get("main_id") or "").strip()
            sim_otype = (srows[0].get("otype") or "").strip()
            sp = ffloat(srows[0].get("sep_arcsec"))
            sim_sep = round(sp, 2) if math.isfinite(sp) else None
            toks = {(x.get("otype") or "").strip() for x in srows if x.get("otype")}
            oid0 = (srows[0].get("oid") or "").strip()
            if oid0:
                try:
                    otrows = tap_csv(SIMBAD_TAP, f"SELECT otype FROM otypes WHERE oidref={oid0}", timeout=15, retries=2)
                    toks.update((o.get("otype") or "").strip() for o in otrows if o.get("otype"))
                except Exception:
                    pass
            sim_otypes_all = "|".join(sorted(toks))
    except Exception:
        pass

    # 5. IRSA NEOWISE-R 10-year IR variability
    nw_epochs, nw_span_yr, nw_w1_std, nw_w1_ptp = 0, math.nan, math.nan, math.nan
    try:
        q_nw = (
            "SELECT mjd, w1mpro, w2mpro, qual_frame FROM neowiser_p1bs_psd "
            f"WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0014))=1"
        )
        nrows = tap_csv(IRSA_TAP, q_nw, timeout=20, retries=2)
        w1s, mjds = [], []
        for nr in nrows:
            qf = ffloat(nr.get("qual_frame"))
            w1v = ffloat(nr.get("w1mpro"))
            mv = ffloat(nr.get("mjd"))
            if math.isfinite(w1v) and math.isfinite(mv) and (not math.isfinite(qf) or qf > 0):
                w1s.append(w1v)
                mjds.append(mv)
        if w1s:
            nw_epochs = len(w1s)
            nw_span_yr = round((max(mjds) - min(mjds)) / 365.25, 2)
            a1 = np.array(w1s, dtype=float)
            nw_w1_std = round(float(np.std(a1)), 3)
            nw_w1_ptp = (
                round(float(np.percentile(a1, 95) - np.percentile(a1, 5)), 3)
                if len(a1) >= 10
                else round(float(np.max(a1) - np.min(a1)), 3)
            )
    except Exception:
        pass

    # 6. Zero-Forced-Negatives Disposition Hierarchy
    is_trig = str(row.get("is_stage2_trigger", "")).lower() == "true"
    is_exo = str(row.get("is_dr4_exo", "")).lower() == "true"
    is_bh = str(row.get("is_dr4_bh", "")).lower() == "true"

    sim_tokens = set(re_split_tokens(sim_otype + "|" + sim_otypes_all))
    yso_tokens = {
        "YSO", "Y*O", "Y*?", "TT*", "TT?", "pr*", "pr?", "Ae*", "Ae?",
        "Be*", "Be?", "Em*", "LP*", "LP?", "Mi*", "AGB", "AB*", "pA*",
        "pA?", "PN", "PN?", "HII", "C*", "Or*", "FU*", "EX*", "HH", "Sy*", "RS*"
    }
    gal_tokens = {"G", "GiG", "GiC", "AGN", "QSO", "Sy1", "Sy2", "SyG", "EmG", "IG", "rG", "BLL", "Bz*", "LeG"}

    radio_hit = (vl_m.get("vlass_peak_snr") is not None and vl_m["vlass_peak_snr"] >= 5.0) or (
        rc_m.get("racs_flux_mjy") is not None and rc_m["racs_flux_mjy"] >= 1.0
    )
    yso_simbad = bool(sim_tokens & yso_tokens)
    dr4_emission = (math.isfinite(dr4_f_em) and dr4_f_em >= 0.2) or (dr4_var_class in ("YSO", "LPV", "BE", "SYST", "ACV"))
    yso_ir_var = nw_epochs >= 20 and math.isfinite(nw_w1_ptp) and nw_w1_ptp >= 0.25

    ls_ext_flag = (
        ls_m.get("ls_cutout_valid")
        and ls_m.get("ls_half_light_arcsec") is not None
        and ls_m["ls_half_light_arcsec"] >= 1.4
        and (uw_m.get("unwise_offset_arcsec") or 0.0) >= 1.8
    )
    ext_blend = (
        (dr10_ext_10 >= 1 and ((dr10_min_ext_sep is not None and dr10_min_ext_sep <= 8.5) or dr10_max_w3_ratio >= 0.30 or (uw_m.get("unwise_offset_arcsec") or 0.0) >= 1.8))
        or (math.isfinite(dr4_dsc_gal) and dr4_dsc_gal >= 0.5)
        or (math.isfinite(dr4_dsc_qso) and dr4_dsc_qso >= 0.5)
        or bool(sim_tokens & gal_tokens)
        or bool(ls_ext_flag)
    )
    opt_blend = (
        (dr10_nb_10 >= 1 and dr10_max_w3_ratio >= 0.30)
        or (gaia_nb_10 >= 1 and (uw_m.get("unwise_offset_arcsec") or 0.0) >= 1.5)
        or (gaia_nb_10 >= 1 and gaia_min_delta_g is not None and gaia_min_delta_g <= 2.5 and gaia_min_nb_sep is not None and gaia_min_nb_sep <= 8.0)
        or (ls_m.get("ls_offcenter_peak_snr") is not None and ls_m["ls_offcenter_peak_snr"] >= 15.0 and (uw_m.get("unwise_offset_arcsec") or 0.0) >= 1.5)
    )

    if radio_hit:
        disp = "RADIO_AGN_OR_ACTIVE_STAR_CONTAMINANT"
    elif is_bh and (yso_simbad or dr4_emission or yso_ir_var):
        disp = "BH_ACCRETION_OR_BINARY_DUST_EXCESS"
    elif is_exo and (yso_simbad or dr4_emission or yso_ir_var):
        disp = "KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST"
    elif yso_simbad or dr4_emission or yso_ir_var:
        disp = "KNOWN_YSO_EMISSION_OR_YOUNG_STAR"
    elif ext_blend:
        disp = "EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF"
    elif opt_blend:
        disp = "NEARBY_OPTICAL_BLEND_IN_WISE_PSF"
    elif not is_trig:
        disp = "SUB_GATE_DEBRIS_OR_PHOTOSPHERIC_TAIL"
    else:
        disp = "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA"

    unres_flag = 1 if disp == "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA" else 0

    vet_row = {
        **row,
        "simbad_main_id": sim_id,
        "simbad_otype": sim_otype,
        "simbad_otypes_all": sim_otypes_all,
        "simbad_sep_arcsec": sim_sep if sim_sep is not None else "",
        "dr4_fraction_emission_lines": round(dr4_f_em, 3) if math.isfinite(dr4_f_em) else "",
        "dr4_fraction_double_lined": round(dr4_f_sb2, 3) if math.isfinite(dr4_f_sb2) else "",
        "dr4_var_class": dr4_var_class,
        "dr4_dsc_galaxy": round(dr4_dsc_gal, 3) if math.isfinite(dr4_dsc_gal) else "",
        "dr4_dsc_quasar": round(dr4_dsc_qso, 3) if math.isfinite(dr4_dsc_qso) else "",
        "dr10_covered": dr10_covered,
        "dr10_neighbors_10arcsec": dr10_nb_10,
        "dr10_extended_10arcsec": dr10_ext_10,
        "dr10_ext_min_sep_arcsec": dr10_min_ext_sep if dr10_min_ext_sep is not None else "",
        "dr10_max_neighbor_w3_ratio": dr10_max_w3_ratio,
        "ls_center_snr": ls_m.get("ls_center_snr") if ls_m.get("ls_center_snr") is not None else "",
        "ls_offcenter_peak_snr": ls_m.get("ls_offcenter_peak_snr") if ls_m.get("ls_offcenter_peak_snr") is not None else "",
        "ls_half_light_arcsec": ls_m.get("ls_half_light_arcsec") if ls_m.get("ls_half_light_arcsec") is not None else "",
        "gaia_neighbors_10arcsec": gaia_nb_10,
        "gaia_min_nb_sep_arcsec": gaia_min_nb_sep if gaia_min_nb_sep is not None else "",
        "gaia_min_delta_g": gaia_min_delta_g if gaia_min_delta_g is not None else "",
        "neowise_epochs": nw_epochs,
        "neowise_span_yr": nw_span_yr if math.isfinite(nw_span_yr) else "",
        "neowise_w1_std": nw_w1_std if math.isfinite(nw_w1_std) else "",
        "neowise_w1_ptp": nw_w1_ptp if math.isfinite(nw_w1_ptp) else "",
        "unwise_offset_arcsec": uw_m.get("unwise_offset_arcsec") if uw_m.get("unwise_offset_arcsec") is not None else "",
        "vlass_covered": vl_m.get("vlass_covered"),
        "vlass_peak_snr": vl_m.get("vlass_peak_snr") if vl_m.get("vlass_peak_snr") is not None else "",
        "vlass_peak_mjy": vl_m.get("vlass_peak_mjy") if vl_m.get("vlass_peak_mjy") is not None else "",
        "racs_band": rc_m.get("racs_band", ""),
        "racs_flux_mjy": rc_m.get("racs_flux_mjy") if rc_m.get("racs_flux_mjy") is not None else "",
        "racs_sep_arcsec": rc_m.get("racs_sep_arcsec") if rc_m.get("racs_sep_arcsec") is not None else "",
        "final_disposition": disp,
        "unresolved_eti": unres_flag,
    }
    return vet_row, cutouts


def bayesian_bounds(n_eff: float, k: int) -> dict[str, float]:
    n_e = max(float(k) + 1.0, float(n_eff))
    u95 = float(scipy_beta.ppf(0.95, k + 1.0, n_e - k + 1.0)) * 100.0
    j95 = float(scipy_beta.ppf(0.95, k + 0.5, n_e - k + 0.5)) * 100.0
    return {"uniform_f95_pct": round(u95, 5), "jeffreys_f95_pct": round(j95, 5)}


def main() -> int:
    t0 = time.time()
    summary = json.loads((RES38 / "N38_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    trig_rows = list(csv.DictReader((RES38 / "N38_STAGE2_DYSON_TRIGGERS.csv").open(encoding="utf-8")))
    pre_rows = list(csv.DictReader((RES38 / "N38_PRE_CANDIDATES_SED.csv").open(encoding="utf-8")))
    bh_rows = list(csv.DictReader((RES38 / "N38_BH_126_DYSON_CATALOG.csv").open(encoding="utf-8")))
    sample_rows = list(csv.DictReader((RES38 / "N38_COLOR_COLOR_SAMPLE.csv").open(encoding="utf-8")))

    n21_exo_rows = list(csv.DictReader((N21_RES / "N21_EXOPLANET_HOSTS_DYSON.csv").open(encoding="utf-8")))
    n21_summary = json.loads((N21_RES / "N21_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n21_vet = json.loads((N21_RES / "N21_STAGE3_VETTING.json").read_text(encoding="utf-8"))

    # Select forensic targets: 100% triggers + all BH priority reviews + top 15 clean sub-gate tails
    seen_ft: set[int] = set()
    forensic_targets: list[dict[str, Any]] = []
    for r in trig_rows:
        sid = int(r["source_id"])
        if sid not in seen_ft:
            seen_ft.add(sid)
            forensic_targets.append(r)
    bh_rev_rows = [r for r in bh_rows if str(r.get("is_bh_priority_review", "")).lower() == "true"]
    for r in bh_rev_rows:
        sid = int(r["source_id"])
        if sid not in seen_ft:
            seen_ft.add(sid)
            forensic_targets.append(r)
    sub_tails = [
        r for r in pre_rows
        if str(r.get("is_stage2_trigger", "")).lower() != "true"
        and int(r["source_id"]) not in seen_ft
    ][:15]
    forensic_targets.extend(sub_tails)
    print(
        f"[Stage 3] Forensic targets: {len(trig_rows)} Stage 2 triggers + "
        f"{len(bh_rev_rows)} BH reviews (union overlap dedup) + {len(sub_tails)} clean tails = {len(forensic_targets)}",
        flush=True,
    )

    # Query CASDA RACS across forensic targets AND all matched BH-126 hosts
    all_radio: list[dict[str, Any]] = []
    seen_rt: set[int] = set()
    for r in forensic_targets + bh_rows:
        sid = int(r["source_id"])
        if sid not in seen_rt:
            seen_rt.add(sid)
            all_radio.append(r)
    racs_map = batch_casda_racs(all_radio, max_sep_arcsec=15.0)
    print(f"[Stage 3] CASDA RACS matches (<15\") across {len(all_radio)} targets: {len(racs_map)}", flush=True)

    # Vet all forensic targets in parallel (4 workers)
    vetted_rows: list[dict[str, Any]] = []
    all_cutouts: dict[str, np.ndarray] = {}
    if forensic_targets:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(vet_one_forensic_star, r, racs_map) for r in forensic_targets]
            for idx, fut in enumerate(futs, 1):
                vr, co = fut.result()
                vetted_rows.append(vr)
                all_cutouts.update(co)
                print(
                    f"[Stage 3] {idx}/{len(forensic_targets)} sid={vr['source_id']} "
                    f"simbad={vr['simbad_main_id']}({vr['simbad_otype']}) "
                    f"gaia_nb={vr['gaia_neighbors_10arcsec']} vlass={vr['vlass_peak_snr']} disp={vr['final_disposition']}",
                    flush=True,
                )

    np.savez_compressed(RES38 / "n38_cutouts.npz", **all_cutouts)

    # Also query VLASS 3 GHz cutouts across ALL matched BH-126 systems (dec >= -40)
    bh_vlass_cands = [r for r in bh_rows if float(r["dec"]) >= -40.0]
    print(f"[Stage 3] Querying VLASS 3 GHz cutouts for {len(bh_vlass_cands)}/{len(bh_rows)} Gaia-BH systems...", flush=True)
    bh_vlass_map: dict[int, dict[str, Any]] = {}

    def v_bh(r: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        sid = int(r["source_id"])
        img = fetch_fits_img(float(r["ra"]), float(r["dec"]), "vlass1.2", 1.0, 64)
        return sid, measure_vlass(img, float(r["dec"]))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for sid, vm in ex.map(v_bh, bh_vlass_cands):
            bh_vlass_map[sid] = vm

    bh_enriched = []
    for r in bh_rows:
        sid = int(r["source_id"])
        rc = racs_map.get(sid, {})
        vm = bh_vlass_map.get(sid, {})
        bh_enriched.append({
            **r,
            "racs_band": rc.get("racs_band", ""),
            "racs_flux_mjy": rc.get("racs_flux_mjy") if rc.get("racs_flux_mjy") is not None else "",
            "racs_sep_arcsec": rc.get("racs_sep_arcsec") if rc.get("racs_sep_arcsec") is not None else "",
            "vlass_covered": vm.get("vlass_covered", False),
            "vlass_peak_snr": vm.get("vlass_peak_snr") if vm.get("vlass_peak_snr") is not None else "",
            "vlass_peak_mjy": vm.get("vlass_peak_mjy") if vm.get("vlass_peak_mjy") is not None else "",
        })

    vet_fields = list(vetted_rows[0].keys()) if vetted_rows else list(bh_rows[0].keys())
    with (RES38 / "N38_STAGE2_TRIGGERS_VETTED.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_fields)
        w.writeheader()
        w.writerows(vetted_rows)

    trig_vetted = [r for r in vetted_rows if str(r.get("is_stage2_trigger", "")).lower() == "true"]
    unresolved = [r for r in trig_vetted if int(r["unresolved_eti"]) == 1]

    with (RES38 / "N38_UNRESOLVED_CANDIDATES.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_fields)
        w.writeheader()
        w.writerows(unresolved)

    with (RES38 / "N38_BH_126_RADIO_DYSON.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(bh_enriched[0].keys()))
        w.writeheader()
        w.writerows(bh_enriched)

    # Exact Bayesian bounds across N38 strata + deduplicated N21+N38 Exoplanet-Host Census
    bench_map = {b["trial_class"]: b["n38_rate"] for b in summary["benchmark"]}
    eff_n38 = max(0.5, float(bench_map.get("DYSON_GAMMA_0P05", 0.99)))
    n21_bench_map = {b["trial_class"]: b["n21_rate"] for b in n21_summary["benchmark"]}
    eff_n21 = max(0.5, float(n21_bench_map.get("DYSON_GAMMA_0P05", 0.9917)))
    eff_comb = min(eff_n21, eff_n38)

    unresolved_sids = {int(u["source_id"]) for u in unresolved}

    # Build cohort membership on N38 matched stars
    cohort_preds = [
        ("ALL_MATCHED_ALLWISE", lambda r: True),
        ("PASS_PHOT_HYGIENE_ALL", lambda r: r["pass_phot_hygiene"].lower() == "true"),
        ("PRIMARY_DR4_CLEAN", lambda r: r["primary_dr4_clean"].lower() == "true"),
        ("PRIMARY_MS_CLEAN_RUWE_LT1P4", lambda r: r["primary_ms_clean_ruwe_lt1p4"].lower() == "true"),
        ("DR4_EXO_ALL_MATCHED", lambda r: r["is_dr4_exo"].lower() == "true"),
        ("DR4_EXO_CLEAN", lambda r: r["is_dr4_exo"].lower() == "true" and r["primary_dr4_clean"].lower() == "true"),
        ("DR4_EXO_BRAND_NEW_VS_N21_MATCHED", lambda r: r["is_dr4_exo"].lower() == "true" and r["in_n21_master"].lower() != "true"),
        ("DR4_EXO_BRAND_NEW_VS_N21_CLEAN", lambda r: r["is_dr4_exo"].lower() == "true" and r["in_n21_master"].lower() != "true" and r["primary_dr4_clean"].lower() == "true"),
        ("DR4_TRANSIT_ALL_MATCHED", lambda r: r["is_dr4_transit"].lower() == "true"),
        ("DR4_TRANSIT_CLEAN", lambda r: r["is_dr4_transit"].lower() == "true" and r["primary_dr4_clean"].lower() == "true"),
        ("DR4_BH_ALL_MATCHED", lambda r: r["is_dr4_bh"].lower() == "true"),
        ("DR4_BH_CLEAN", lambda r: r["is_dr4_bh"].lower() == "true" and r["primary_dr4_clean"].lower() == "true"),
        ("CLEAN_DIST_LE_100PC", lambda r: r["primary_dr4_clean"].lower() == "true" and r["dist_pc"] != "" and float(r["dist_pc"]) <= 100.0),
        ("CLEAN_DIST_LE_500PC", lambda r: r["primary_dr4_clean"].lower() == "true" and r["dist_pc"] != "" and float(r["dist_pc"]) <= 500.0),
        ("CLEAN_MS_G_SOLAR", lambda r: r["primary_dr4_clean"].lower() == "true" and r["is_ms"].lower() == "true" and r["spectral_bucket"] == "G"),
        ("DR4_ALL_CLEAN_SENS_G05", lambda r: r["clean_w1w2_sens_g05"].lower() == "true"),
        ("DR4_EXO_CLEAN_SENS_G05", lambda r: r["is_dr4_exo"].lower() == "true" and r["clean_w1w2_sens_g05"].lower() == "true"),
        ("DR4_BH_CLEAN_SENS_G05", lambda r: r["is_dr4_bh"].lower() == "true" and r["clean_w1w2_sens_g05"].lower() == "true"),
    ]

    bayesian_out: dict[str, dict[str, Any]] = {}
    cohort_csv_rows: list[dict[str, Any]] = []

    for cname, pred in cohort_preds:
        sub = [r for r in sample_rows if pred(r)]
        n_raw = len(sub)
        n_eff = n_raw * eff_n38
        k_in = sum(1 for r in sub if int(r["source_id"]) in unresolved_sids)
        b_raw = bayesian_bounds(float(n_raw), k=k_in)
        b_eff = bayesian_bounds(n_eff, k=k_in)
        entry = {
            "cohort": cname,
            "n_stars": n_raw,
            "efficiency": round(eff_n38, 4),
            "n_eff": round(n_eff, 3),
            "k_unresolved": k_in,
            "jeffreys_f95_raw_pct": b_raw["jeffreys_f95_pct"],
            "jeffreys_f95_eff_pct": b_eff["jeffreys_f95_pct"],
            "uniform_f95_eff_pct": b_eff["uniform_f95_pct"],
        }
        bayesian_out[cname] = entry
        cohort_csv_rows.append(entry)

    # Deduplicated N21 + N38 Exoplanet Host Census
    n21_exo_all = {int(r["source_id"]) for r in n21_exo_rows}
    n21_exo_clean = {int(r["source_id"]) for r in n21_exo_rows if str(r.get("primary_ms_clean", "")).lower() == "true"}
    n38_exo_all = {int(r["source_id"]) for r in sample_rows if r["is_dr4_exo"].lower() == "true"}
    n38_exo_clean = {int(r["source_id"]) for r in sample_rows if r["is_dr4_exo"].lower() == "true" and r["primary_dr4_clean"].lower() == "true"}
    k_n21_exo = int(n21_vet["bayesian_bounds"]["EXOPLANET_HOSTS_MATCHED"]["k_unresolved"])

    for cname, s_n21, s_n38 in (
        ("COMBINED_N21_N38_EXOPLANET_MATCHED", n21_exo_all, n38_exo_all),
        ("COMBINED_N21_N38_EXOPLANET_CLEAN", n21_exo_clean, n38_exo_clean),
    ):
        union_exo = s_n21 | s_n38
        n_raw = len(union_exo)
        n_eff = n_raw * eff_comb
        k_in = k_n21_exo + sum(1 for sid in (s_n38 - s_n21) if sid in unresolved_sids)
        b_raw = bayesian_bounds(float(n_raw), k=k_in)
        b_eff = bayesian_bounds(n_eff, k=k_in)
        entry = {
            "cohort": cname,
            "n_stars": n_raw,
            "efficiency": round(eff_comb, 4),
            "n_eff": round(n_eff, 3),
            "k_unresolved": k_in,
            "jeffreys_f95_raw_pct": b_raw["jeffreys_f95_pct"],
            "jeffreys_f95_eff_pct": b_eff["jeffreys_f95_pct"],
            "uniform_f95_eff_pct": b_eff["uniform_f95_pct"],
        }
        bayesian_out[cname] = entry
        cohort_csv_rows.append(entry)

    with (RES38 / "N38_PREVALENCE_COHORTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cohort_csv_rows[0].keys()))
        w.writeheader()
        w.writerows(cohort_csv_rows)

    vet_json = {
        "schema": "SPOR_N38_STAGE3_VETTING_V1",
        "completed_utc": now_utc(),
        "wall_seconds": round(time.time() - t0, 2),
        "stage2_triggers_vetted": len(trig_vetted),
        "bh_priority_reviews_total": len(bh_rev_rows),
        "subgate_tails_vetted": len(sub_tails),
        "forensic_targets_total": len(forensic_targets),
        "stage2_dispositions": dict(collections.Counter(r["final_disposition"] for r in trig_vetted)),
        "all_forensic_dispositions": dict(collections.Counter(r["final_disposition"] for r in vetted_rows)),
        "unresolved_isolated_candidates": len(unresolved),
        "verified_eti_candidates": 0,
        "external_contacts": 0,
        "cutouts_npz_entries": len(all_cutouts),
        "racs_matches_all_radio_targets": len(racs_map),
        "bh_racs_matches": sum(1 for r in bh_enriched if r["racs_flux_mjy"] != ""),
        "bh_vlass_checked": len(bh_vlass_map),
        "bh_vlass_snr_ge_5": sum(1 for v in bh_vlass_map.values() if v.get("vlass_peak_snr") is not None and v["vlass_peak_snr"] >= 5.0),
        "n21_exo_overlap_matched": len(n21_exo_all & n38_exo_all),
        "bayesian_bounds": bayesian_out,
    }
    (RES38 / "N38_STAGE3_VETTING.json").write_text(json.dumps(vet_json, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(vet_json, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
