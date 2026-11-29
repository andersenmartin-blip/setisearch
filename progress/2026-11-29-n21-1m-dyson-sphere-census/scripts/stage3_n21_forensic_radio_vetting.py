#!/usr/bin/env python3
"""
Stage 3 Live Multi-Archive Forensic & All-Sky Radio Vetting for Spor N21:
  - Vets 100% of N21_STAGE2_DYSON_TRIGGERS.csv + top 15 MS clean sub-gate tails
  - Queries NOIRLab ls_dr10.tractor & gaia_dr3.gaia_source (10" neighbors),
    ARI gaiadr3.astrophysical_parameters (espels H-alpha, FLAME age, logg),
    Harvard SIMBAD TAP, IRSA neowiser_p1bs_psd (10-yr IR variability),
    CSIRO CASDA TAP (RACS-low 888 MHz & RACS-mid 1367.5 MHz), and
    Legacy Viewer FITS cutouts (ls-dr10, unwise-neo7, vlass1.2 3 GHz) packed into
    compact results/n21_cutouts.npz.
  - Also cross-matches all 522 matched NASA Exoplanet hosts against RACS + VLASS.
  - Strict ZERO FORCED NEGATIVES policy with exact Bayesian Beta(k+0.5, N_eff-k+0.5) bounds.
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
WS21 = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census"
RES21 = WS21 / "results"

NOIRLAB_TAP = "https://datalab.noirlab.edu/tap/sync"
ARI_TAP = "https://gaia.ari.uni-heidelberg.de/tap/sync"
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
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N21-Stage3/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:
            last_exc = exc
            time.sleep(min(6.0, 1.5 ** att))
    raise RuntimeError(f"HTTP failed ({url}): {last_exc}")


def tap_csv(url: str, query: str, timeout: int = 20, retries: int = 2) -> list[dict[str, str]]:
    raw = http_bytes(url, form={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query}, timeout=timeout, retries=retries)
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
        # ls-dr10 is (3, H, W) g, r, z -> take r-band (index 1) if 3 bands, else nanmean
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
    box = ((yy - cy) ** 2 + (xx - cx) ** 2) <= 3.2 ** 2  # ~8.8" radius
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


def measure_ls_center(img: np.ndarray | None) -> dict[str, Any]:
    if img is None:
        return {"ls_cutout_valid": False, "ls_center_snr": None}
    arr = collapse_2d(img).astype(float)
    fin = arr[np.isfinite(arr)]
    if len(fin) < 100:
        return {"ls_cutout_valid": False, "ls_center_snr": None}
    med = float(np.median(fin))
    mad = max(1e-8, 1.4826 * float(np.median(np.abs(fin - med))))
    h, w = arr.shape
    cy, cx = h // 2, w // 2
    box = arr[max(0, cy - 4):min(h, cy + 5), max(0, cx - 4):min(w, cx + 5)] - med
    peak = float(np.nanmax(box)) if np.any(np.isfinite(box)) else 0.0
    return {"ls_cutout_valid": True, "ls_center_snr": round(peak / mad, 1)}


def batch_casda_racs(stars: list[dict[str, Any]], max_sep_arcsec: float = 15.0) -> dict[int, dict[str, Any]]:
    sub = [s for s in stars if float(s["dec"]) <= 49.0]
    out: dict[int, dict[str, Any]] = {}
    if not sub:
        return out
    specs = [("AS110.racs_low2_v02", "racs_low_888"), ("AS110.racs_mid_25arcsec_sources_v01", "racs_mid_1367")]
    for tbl, tag in specs:
        try:
            col_rows = tap_csv(CASDA_TAP, f"SELECT column_name, unit FROM tap_schema.columns WHERE table_name='{tbl}'", timeout=30)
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
                    rc = f"(ra >= {rlo + 360.0:.6f} OR ra <= {rhi:.6f})" if rlo < 0 else (f"(ra >= {rlo:.6f} OR ra <= {rhi - 360.0:.6f})" if rhi > 360 else f"ra BETWEEN {rlo:.6f} AND {rhi:.6f}")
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


def vet_one_forensic_star(row: dict[str, Any], racs_map: dict[int, dict[str, Any]]) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    sid = int(row["source_id"])
    ra, dec = float(row["ra"]), float(row["dec"])
    cos_d = max(0.05, math.cos(math.radians(dec)))
    cutouts: dict[str, np.ndarray] = {}

    # 1. FITS Cutouts first (needed for fast ls-dr10 coverage check + measurements)
    img_ls = fetch_fits_img(ra, dec, "ls-dr10", 0.262, 128)
    img_uw = fetch_fits_img(ra, dec, "unwise-neo7", 2.75, 32)
    img_vl = fetch_fits_img(ra, dec, "vlass1.2", 1.0, 64) if dec >= -40.0 else None

    if img_ls is not None:
        cutouts[f"ls_{sid}"] = collapse_2d(img_ls).astype(np.float32)
    if img_uw is not None:
        cutouts[f"uw_{sid}"] = collapse_2d(img_uw).astype(np.float32)
    if img_vl is not None:
        cutouts[f"vl_{sid}"] = collapse_2d(img_vl).astype(np.float32)

    ls_m = measure_ls_center(img_ls)
    uw_m = measure_unwise(img_uw, pixscale=2.75)
    vl_m = measure_vlass(img_vl, dec=dec)
    rc_m = racs_map.get(sid, {})

    # 2. NOIRLab ls_dr10.tractor 10" neighbor audit (skip wide-box fallback)
    dr10_covered = bool(ls_m.get("ls_cutout_valid"))
    dr10_nb_10 = 0
    dr10_ext_10 = 0
    dr10_min_ext_sep = None
    dr10_max_w3_ratio = 0.0
    try:
        box = 12.0 / 3600.0
        dr = min(1.0, box / cos_d)
        rlo, rhi = ra - dr, ra + dr
        rc = f"(ra >= {rlo + 360.0:.6f} OR ra <= {rhi:.6f})" if rlo < 0 else (f"(ra >= {rlo:.6f} OR ra <= {rhi - 360.0:.6f})" if rhi > 360 else f"ra BETWEEN {rlo:.6f} AND {rhi:.6f}")
        q_dr10 = f"SELECT ra, dec, type, flux_r, flux_w3 FROM ls_dr10.tractor WHERE {rc} AND dec BETWEEN {dec - box:.6f} AND {dec + box:.6f}"
        trows = tap_csv(NOIRLAB_TAP, q_dr10, timeout=20, retries=2)
        if trows:
            dr10_covered = True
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

    # 3. ARI Gaia DR3 ALL-SKY 10" optical companion audit (sub-second!)
    gaia_nb_10 = 0
    gaia_min_nb_sep = None
    gaia_min_delta_g = None
    self_g = ffloat(row.get("phot_g_mag"))
    try:
        q_gaia_nb = f"SELECT source_id, ra, dec, phot_g_mean_mag FROM gaiadr3.gaia_source WHERE 1=CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {11.0/3600.0:.6f}))"
        grows = tap_csv(ARI_TAP, q_gaia_nb, timeout=20, retries=2)
        gnbs = []
        for gr in grows:
            gsid = int(gr["source_id"])
            if gsid == sid:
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

    # 4. ARI Gaia DR3 astrophysical_parameters (espels Halpha, FLAME age, gspspec)
    espels_lbl, ew_halpha, age_flame, logg_gsp, teff_gsp = "", math.nan, math.nan, math.nan, math.nan
    try:
        arows = tap_csv(ARI_TAP, f"SELECT source_id, classlabel_espels, ew_espels_halpha, age_flame, teff_gspspec, logg_gspspec FROM gaiadr3.astrophysical_parameters WHERE source_id={sid}", timeout=20, retries=2)
        if arows:
            ar = arows[0]
            espels_lbl = (ar.get("classlabel_espels") or "").strip()
            ew_halpha = ffloat(ar.get("ew_espels_halpha"))
            age_flame = ffloat(ar.get("age_flame"))
            teff_gsp = ffloat(ar.get("teff_gspspec"))
            logg_gsp = ffloat(ar.get("logg_gspspec"))
    except Exception:
        pass

    # 5. Harvard SIMBAD TAP (10" cone - basic.otype + otypes via oidref)
    sim_id, sim_otype, sim_otypes_all = "", "", ""
    sim_sep = None
    try:
        q_sim = f"SELECT oid, main_id, otype, DISTANCE(POINT('ICRS', ra, dec), POINT('ICRS', {ra:.6f}, {dec:.6f}))*3600.0 AS sep_arcsec FROM basic WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {10.0/3600.0:.6f}))=1 ORDER BY sep_arcsec ASC"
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

    # 6. IRSA NEOWISE-R 10-year variability
    nw_epochs, nw_span_yr, nw_w1_std, nw_w1_ptp = 0, math.nan, math.nan, math.nan
    try:
        q_nw = f"SELECT mjd, w1mpro, w2mpro, qual_frame FROM neowiser_p1bs_psd WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, 0.0014))=1"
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
            nw_w1_ptp = round(float(np.percentile(a1, 95) - np.percentile(a1, 5)), 3) if len(a1) >= 10 else round(float(np.max(a1) - np.min(a1)), 3)
    except Exception:
        pass

    # 7. Honest evidence-backed disposition hierarchy (ZERO FORCED NEGATIVES!)
    is_trig = str(row.get("is_stage2_trigger", "")).lower() == "true"
    is_exo = str(row.get("is_exoplanet_host", "")).lower() == "true"
    sim_tokens = set(re_split_tokens(sim_otype + "|" + sim_otypes_all))
    yso_tokens = {"YSO", "Y*O", "Y*?", "TT*", "TT?", "pr*", "pr?", "Ae*", "Ae?", "Be*", "Be?", "Em*", "LP*", "LP?", "Mi*", "AGB", "AB*", "pA*", "pA?", "PN", "PN?", "HII", "C*", "Or*", "FU*", "EX*", "HH"}

    radio_hit = (vl_m.get("vlass_peak_snr") is not None and vl_m["vlass_peak_snr"] >= 5.0) or (rc_m.get("racs_flux_mjy") is not None and rc_m["racs_flux_mjy"] >= 1.0)
    yso_simbad = bool(sim_tokens & yso_tokens)
    yso_espels = espels_lbl in ("Be", "HerbigHaro", "TTauri", "PNe", "WC", "WN") or (math.isfinite(ew_halpha) and ew_halpha < -0.5)
    yso_young_age = math.isfinite(age_flame) and age_flame < 0.03
    yso_ir_var = (nw_epochs >= 20 and math.isfinite(nw_w1_ptp) and nw_w1_ptp >= 0.25)

    ext_blend = (dr10_ext_10 >= 1 and ((dr10_min_ext_sep is not None and dr10_min_ext_sep <= 8.5) or dr10_max_w3_ratio >= 0.30 or (uw_m.get("unwise_offset_arcsec") or 0.0) >= 1.8))
    opt_blend = ((dr10_nb_10 >= 1 and dr10_max_w3_ratio >= 0.30) or (gaia_nb_10 >= 1 and (uw_m.get("unwise_offset_arcsec") or 0.0) >= 1.5) or (gaia_nb_10 >= 1 and gaia_min_delta_g is not None and gaia_min_delta_g <= 2.5 and gaia_min_nb_sep is not None and gaia_min_nb_sep <= 8.0))

    if radio_hit:
        disp = "RADIO_AGN_OR_ACTIVE_STAR_CONTAMINANT"
    elif is_exo and (yso_simbad or yso_espels or yso_young_age or yso_ir_var):
        disp = "KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST"
    elif yso_simbad or yso_espels or yso_young_age or yso_ir_var:
        disp = "KNOWN_YSO_EMISSION_OR_YOUNG_STAR"
    elif ext_blend:
        disp = "EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF"
    elif opt_blend:
        disp = "NEARBY_OPTICAL_BLEND_IN_WISE_PSF"
    elif not is_trig:
        disp = "SUB_GATE_DEBRIS_OR_PHOTOSPHERIC_TAIL"
    else:
        disp = "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA"

    vet_row = {
        **row,
        "simbad_main_id": sim_id,
        "simbad_otype": sim_otype,
        "simbad_otypes_all": sim_otypes_all,
        "simbad_sep_arcsec": sim_sep if sim_sep is not None else "",
        "espels_class": espels_lbl,
        "ew_espels_halpha": round(ew_halpha, 3) if math.isfinite(ew_halpha) else "",
        "age_flame_gyr": round(age_flame, 4) if math.isfinite(age_flame) else "",
        "logg_gspspec": round(logg_gsp, 2) if math.isfinite(logg_gsp) else "",
        "dr10_covered": dr10_covered,
        "dr10_neighbors_10arcsec": dr10_nb_10,
        "dr10_extended_10arcsec": dr10_ext_10,
        "dr10_ext_min_sep_arcsec": dr10_min_ext_sep if dr10_min_ext_sep is not None else "",
        "dr10_max_neighbor_w3_ratio": dr10_max_w3_ratio,
        "gaia_neighbors_10arcsec": gaia_nb_10,
        "gaia_min_nb_sep_arcsec": gaia_min_nb_sep if gaia_min_nb_sep is not None else "",
        "gaia_min_delta_g": gaia_min_delta_g if gaia_min_delta_g is not None else "",
        "neowise_epochs": nw_epochs,
        "neowise_span_yr": nw_span_yr if math.isfinite(nw_span_yr) else "",
        "neowise_w1_std": nw_w1_std if math.isfinite(nw_w1_std) else "",
        "neowise_w1_ptp": nw_w1_ptp if math.isfinite(nw_w1_ptp) else "",
        "ls_center_snr": ls_m.get("ls_center_snr") if ls_m.get("ls_center_snr") is not None else "",
        "unwise_offset_arcsec": uw_m.get("unwise_offset_arcsec") if uw_m.get("unwise_offset_arcsec") is not None else "",
        "vlass_covered": vl_m.get("vlass_covered"),
        "vlass_peak_snr": vl_m.get("vlass_peak_snr") if vl_m.get("vlass_peak_snr") is not None else "",
        "vlass_peak_mjy": vl_m.get("vlass_peak_mjy") if vl_m.get("vlass_peak_mjy") is not None else "",
        "racs_band": rc_m.get("racs_band", ""),
        "racs_flux_mjy": rc_m.get("racs_flux_mjy") if rc_m.get("racs_flux_mjy") is not None else "",
        "racs_sep_arcsec": rc_m.get("racs_sep_arcsec") if rc_m.get("racs_sep_arcsec") is not None else "",
        "final_disposition": disp,
    }
    return vet_row, cutouts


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


def bayesian_bounds(n_eff: float, k: int) -> dict[str, float]:
    n_e = max(float(k) + 1.0, float(n_eff))
    u95 = float(scipy_beta.ppf(0.95, k + 1.0, n_e - k + 1.0)) * 100.0
    j95 = float(scipy_beta.ppf(0.95, k + 0.5, n_e - k + 0.5)) * 100.0
    return {"uniform_f95_pct": round(u95, 5), "jeffreys_f95_pct": round(j95, 5)}


def main() -> int:
    t0 = time.time()
    summary = json.loads((RES21 / "N21_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    trig_rows = list(csv.DictReader((RES21 / "N21_STAGE2_DYSON_TRIGGERS.csv").open(encoding="utf-8")))
    pre_rows = list(csv.DictReader((RES21 / "N21_PRE_CANDIDATES_SED.csv").open(encoding="utf-8")))
    exo_rows = list(csv.DictReader((RES21 / "N21_EXOPLANET_HOSTS_DYSON.csv").open(encoding="utf-8")))

    # Top 15 MS clean sub-threshold tails
    sub_tails = [r for r in pre_rows if str(r.get("is_stage2_trigger", "")).lower() != "true" and str(r.get("primary_ms_clean", "")).lower() == "true"][:15]
    forensic_targets = trig_rows + sub_tails
    print(f"[Stage 3] Forensic targets: {len(trig_rows)} Stage 2 triggers + {len(sub_tails)} MS tails = {len(forensic_targets)}", flush=True)

    # Query CASDA RACS across BOTH forensic targets and all 522 Exoplanet hosts
    all_radio_targets = []
    seen_rt = set()
    for r in forensic_targets + exo_rows:
        sid = int(r["source_id"])
        if sid not in seen_rt:
            seen_rt.add(sid)
            all_radio_targets.append(r)
    racs_map = batch_casda_racs(all_radio_targets, max_sep_arcsec=15.0)
    print(f"[Stage 3] CASDA RACS matches (<15\") across {len(all_radio_targets)} targets: {len(racs_map)}", flush=True)

    # Vet all 29 forensic targets in parallel (4 workers) preserving order
    vetted_rows: list[dict[str, Any]] = []
    all_cutouts: dict[str, np.ndarray] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(vet_one_forensic_star, r, racs_map) for r in forensic_targets]
        for idx, fut in enumerate(futs):
            vr, co = fut.result()
            vetted_rows.append(vr)
            all_cutouts.update(co)
            print(
                f"[Stage 3] {idx+1}/{len(forensic_targets)} sid={vr['source_id']} "
                f"simbad={vr['simbad_main_id']}({vr['simbad_otype']}) "
                f"dr10_ext={vr['dr10_extended_10arcsec']} gaia_nb={vr['gaia_neighbors_10arcsec']} "
                f"vlass={vr['vlass_peak_snr']} disp={vr['final_disposition']}",
                flush=True,
            )

    np.savez_compressed(RES21 / "n21_cutouts.npz", **all_cutouts)

    # Check VLASS 1.2 (3 GHz) cutouts for Exoplanet hosts with E(W1-W3)>=0.4 or delta_chi2>=10 or dist<=25 pc
    exo_vlass_cands = [
        r for r in exo_rows
        if float(r["dec"]) >= -40.0 and (
            (ffloat(r.get("e_w1_w3")) >= 0.40) or (ffloat(r.get("delta_chi2")) >= 10.0) or (ffloat(r.get("dist_pc")) <= 25.0)
        )
    ]
    print(f"[Stage 3] Querying VLASS 3 GHz cutouts for {len(exo_vlass_cands)} priority Exoplanet hosts...", flush=True)
    exo_vlass_map: dict[int, dict[str, Any]] = {}

    def v_exo(r: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        sid = int(r["source_id"])
        img = fetch_fits_img(float(r["ra"]), float(r["dec"]), "vlass1.2", 1.0, 64)
        return sid, measure_vlass(img, float(r["dec"]))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for sid, vm in ex.map(v_exo, exo_vlass_cands):
            exo_vlass_map[sid] = vm

    exo_enriched = []
    for r in exo_rows:
        sid = int(r["source_id"])
        rc = racs_map.get(sid, {})
        vm = exo_vlass_map.get(sid, {})
        exo_enriched.append({
            **r,
            "racs_band": rc.get("racs_band", ""),
            "racs_flux_mjy": rc.get("racs_flux_mjy") if rc.get("racs_flux_mjy") is not None else "",
            "racs_sep_arcsec": rc.get("racs_sep_arcsec") if rc.get("racs_sep_arcsec") is not None else "",
            "vlass_covered": vm.get("vlass_covered", ""),
            "vlass_peak_snr": vm.get("vlass_peak_snr") if vm.get("vlass_peak_snr") is not None else "",
            "vlass_peak_mjy": vm.get("vlass_peak_mjy") if vm.get("vlass_peak_mjy") is not None else "",
        })

    # Write CSVs
    with (RES21 / "N21_STAGE2_TRIGGERS_VETTED.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted_rows[0].keys()))
        w.writeheader()
        w.writerows(vetted_rows)

    trig_vetted = [r for r in vetted_rows if str(r.get("is_stage2_trigger", "")).lower() == "true"]
    unresolved = [r for r in trig_vetted if r["final_disposition"] == "UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA"]

    with (RES21 / "N21_UNRESOLVED_CANDIDATES.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted_rows[0].keys()))
        w.writeheader()
        w.writerows(unresolved)

    with (RES21 / "N21_EXOPLANET_HOSTS_RADIO_DYSON.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(exo_enriched[0].keys()))
        w.writeheader()
        w.writerows(exo_enriched)

    # Recompute exact zero-ETI / k-unresolved Bayesian upper bounds across all key strata
    bench_map = {b["trial_class"]: b["n21_rate"] for b in summary["benchmark"]}
    eff_05 = max(0.5, float(bench_map.get("DYSON_GAMMA_0P05", 0.9917)))
    k_unres = len(unresolved)

    strata_by_name = {r["stratum"]: r for r in summary["strata_summary"]}
    bayesian_out = {}
    for key in ("ALL_MATCHED_ALLWISE", "PASS_HYGIENE_ALL", "PRIMARY_MS_CLEAN", "MS_NEAREST_25PC", "MS_LOCAL_50PC", "MS_SPHERE_100PC", "MS_EXT_250PC", "MS_EXT_500PC", "MS_OBA", "MS_F", "MS_G_SOLAR", "MS_K", "MS_M_DWARF", "GIANTS_CLEAN", "EXOPLANET_HOSTS_MATCHED"):
        st = strata_by_name[key]
        n_raw = int(st["n_stars"])
        n_eff = n_raw * eff_05
        # Unresolved candidates count k applies only to strata containing them; report both conservative k=k_unres on MS clean & k_stratum
        k_in = 0
        if key in ("ALL_MATCHED_ALLWISE", "PASS_HYGIENE_ALL", "PRIMARY_MS_CLEAN"):
            k_in = k_unres
        elif key == "EXOPLANET_HOSTS_MATCHED":
            k_in = sum(1 for u in unresolved if str(u.get("is_exoplanet_host", "")).lower() == "true")
        elif key == "MS_OBA":
            k_in = sum(1 for u in unresolved if u.get("spectral_bucket") == "OBA")
        elif key == "MS_F":
            k_in = sum(1 for u in unresolved if u.get("spectral_bucket") == "F")
        elif key == "MS_G_SOLAR":
            k_in = sum(1 for u in unresolved if u.get("spectral_bucket") == "G")
        elif key == "MS_K":
            k_in = sum(1 for u in unresolved if u.get("spectral_bucket") == "K")
        elif key == "MS_M_DWARF":
            k_in = sum(1 for u in unresolved if u.get("spectral_bucket") == "M")
        elif key == "MS_EXT_250PC":
            k_in = sum(1 for u in unresolved if ffloat(u.get("dist_pc")) <= 250.0)
        elif key == "MS_EXT_500PC":
            k_in = sum(1 for u in unresolved if ffloat(u.get("dist_pc")) <= 500.0)
        b_raw = bayesian_bounds(float(n_raw), k=k_in)
        b_eff = bayesian_bounds(n_eff, k=k_in)
        bayesian_out[key] = {
            "n_stars": n_raw,
            "n_eff_gamma_0p05": round(n_eff, 2),
            "k_unresolved": k_in,
            "jeffreys_f95_raw_pct": b_raw["jeffreys_f95_pct"],
            "jeffreys_f95_eff_pct": b_eff["jeffreys_f95_pct"],
            "uniform_f95_eff_pct": b_eff["uniform_f95_pct"],
        }

    vet_json = {
        "schema": "SPOR_N21_STAGE3_VETTING_V1",
        "completed_utc": now_utc(),
        "wall_seconds": round(time.time() - t0, 2),
        "stage2_triggers_vetted": len(trig_vetted),
        "subgate_tails_vetted": len(sub_tails),
        "stage2_dispositions": dict(collections.Counter(r["final_disposition"] for r in trig_vetted)),
        "subgate_tail_dispositions": dict(collections.Counter(r["final_disposition"] for r in vetted_rows if str(r.get("is_stage2_trigger", "")).lower() != "true")),
        "unresolved_isolated_candidates": len(unresolved),
        "verified_eti_candidates": 0,
        "external_contacts": 0,
        "cutouts_npz_entries": len(all_cutouts),
        "racs_matches_all_radio_targets": len(racs_map),
        "exoplanet_hosts_vlass_checked": len(exo_vlass_map),
        "exoplanet_hosts_vlass_snr_ge_4": sum(1 for v in exo_vlass_map.values() if v.get("vlass_peak_snr") is not None and v["vlass_peak_snr"] >= 4.0),
        "bayesian_bounds": bayesian_out,
    }
    (RES21 / "N21_STAGE3_VETTING.json").write_text(json.dumps(vet_json, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(vet_json, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
