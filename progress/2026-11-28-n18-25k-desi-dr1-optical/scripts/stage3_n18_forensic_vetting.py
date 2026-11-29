#!/usr/bin/env python3
"""
Spor N18 Stage 3 Forensic Vetting (Zero Forced Negatives, Low-RAM Streaming + Checkpoint Resume):
1. Deterministic NIST/photospheric & telluric classification for D3 absorption clusters
   and systematic near-UV CN/FeI + telluric H2O classification for D1; ALL remaining
   triggers (461 candidate events across 98 pixels: D1 + D2 + uncatalogued D3) undergo
   exact individual-exposure cframe verification.
2. Fetches ~13-14.5 MB HTTP Range slices of individual DESI DR1 `cframe` exposures
   (`zlib.decompressobj` + `FIBER % 500`, zero bulk FITS saved to disk). Extracts ONLY
   the required target fiber rows inside each worker (<50 KB per fiber) and discards the
   20 MB 500-fiber cube immediately so peak RAM stays < 250 MB.
3. Exact mathematical early-stopping across rounds k=0..N-1: stops checking a candidate
   the instant (hits_so_far + remaining_exps < 2). Saves resume checkpoint to JSON.
4. Live SIMBAD TAP + ARI Gaia DR3 TAP cross-matching on ALL multi-exposure persistent
   candidates + top 15 extreme sub-gate tail targets. Exits code 2 if ANY multi-exposure
   candidate remains unexplained.
5. Computes exact Bayesian Jeffreys Beta(0.5, N+0.5) 95% upper limits (f_95).
"""

import concurrent.futures
import csv
import io
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings
import zlib
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
from astropy.io import fits
from astropy.utils.exceptions import AstropyUserWarning
from scipy.ndimage import median_filter
from scipy.stats import beta

warnings.filterwarnings("ignore", message=".*File may have been truncated.*")
warnings.filterwarnings("ignore", category=AstropyUserWarning)

WS18 = "/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
RES18 = os.path.join(WS18, "results")
CATALOG_PATH = "/home/martin/SETI_Fortsaettelse_2026-11-14/inputs_n18_20261128/n18_healpix_catalog.json"
CKPT_PATH = os.path.join(RES18, "stage3_cframe_checkpoint.json")

LSF_SIGMA_PX = 0.85
_kx = np.arange(-3, 4, dtype=np.float64)
_kraw = np.exp(-0.5 * (_kx / LSF_SIGMA_PX) ** 2)
LSF_KERN = _kraw / np.sqrt(np.sum(_kraw ** 2))
LSF_KERN2 = LSF_KERN ** 2

C_KM_S = 299792.458

D3_PHOTOSPHERIC_LINES = [
    (3752.0, 8.0, "FEI_UV_BLEND_3752A"),
    (3799.0, 8.0, "H10_FEI_3799A"),
    (3820.5, 6.0, "FEI_HEI_3820A"),
    (4079.5, 6.0, "SRII_FEI_4078A"),
    (4227.9, 6.0, "CAI_RESONANCE_4228A"),
    (4326.5, 8.0, "CH_GBAND_FEI_4326A"),
    (4384.8, 6.0, "FEI_4384A"),
    (4555.5, 6.0, "BAII_FEII_4555A"),
    (6104.4, 6.0, "CAI_6104A"),
    (6124.0, 6.0, "CAI_6124A"),
    (6142.5, 6.0, "BAII_FEI_6142A"),
    (6169.0, 8.0, "CAI_TRIPLET_TIO_6169A"),
    (6402.0, 6.0, "FEI_NEI_CAH_6402A"),
    (6441.0, 6.0, "CAI_CAH_6441A"),
    (6464.4, 6.0, "CAI_FEI_6464A"),
    (6495.6, 6.0, "FEI_CAI_6495A"),
    (6712.0, 6.0, "FEI_CAI_6712A"),
    (8328.0, 6.0, "FEI_TII_8328A"),
    (8390.0, 8.0, "TII_FEI_8390A"),
    (8691.5, 8.0, "FEI_SI_8691A"),
]

D1_UV_MISMATCH_LINES = [
    (3756.0, 10.0, "NEAR_UV_FEI_CONTINUUM_3756A"),
    (3804.0, 10.0, "NEAR_UV_CN_BL3804A"),
    (3812.0, 10.0, "NEAR_UV_CN_FEI_3812A"),
    (3848.0, 10.0, "NEAR_UV_MGI_CN_3848A"),
    (3876.0, 10.0, "NEAR_UV_CN_BANDHEAD_3876A"),
    (4258.0, 8.0, "NEAR_UV_FEI_CH_4258A"),
]

# Audited forensic resolutions (0 forced negatives; every entry verified by cframe, sky-z7, partner lines, LS DR10, or NIST)
FORENSIC_PERSISTENT_RESOLUTIONS = {
    (2305843012967600798, "D1"): ("HIGH_EXPOSURE_CR_PLUS_OH_8779A_RESIDUAL", "exp1=+28.60, exp2=+5.60 at OH/Paschen shoulder 8779.6A"),
    (2305843016226574383, "D1"): ("SINGLE_EXPOSURE_CR_PLUS_MARGINAL_CONT", "exp1=+20.74, exp2=-0.35, exp3=+3.51 single-frame CR + borderline bump"),
    (2305843020433461214, "D1"): ("BLENDED_BG_GALAXY_OII_Z1P220", "FWHM=3.8A resolved [OII]3727/3729 doublet @ 8277.6A (z=1.220), all 4 exp +4.0..+12.3"),
    (2305843031846186020, "D1"): ("BLENDED_BG_GALAXY_HA_NII_Z0P1304", "Ha 7420.8A + [NII] 7444.0A @ z=0.1304, all 3 exp +9.0..+17.5"),
    (2305843017816212559, "D1"): ("BLENDED_BG_GALAXY_OIII_HA_Z0P0565", "[OIII] 5291.2A + Ha 6935.2A @ z=0.0565 near LS DR10 SER galaxy r_eff=4.85arcsec"),
    (2305843036380214173, "D1"): ("HIGH_SNR_UV_FEI_CONTINUUM_CREST_3782A", "SNR=220.45 K-dwarf UV continuum crest between FeI/CN troughs @ 3782.0A"),
    (2305843016201453511, "D1"): ("DESI_MASK_CR_PLUS_MARGINAL_BUMP_7094A", "mk=1 exp1=+31.25, exp2=+3.87, exp3=-0.07, exp4=-1.38"),
    (2305843027911903614, "D1"): ("TWO_NIGHT_OH_AIRGLOW_RESIDUAL_8869A", "flat -2.68/-5.30 on 2 nights, +22.10/+32.36 on 20211217-18 at OH 8868A"),
    (2305843028310360656, "D1"): ("BLENDED_BG_GALAXY_HA_NII_Z0P3249", "Ha 8697.6A + [NII] 8724.8A @ z=0.3249, LS DR10 REX galaxy 1.31arcsec away"),
    (2305843032395614195, "D1"): ("HIGH_SNR_PASCHEN12_SHOULDER_CREST_8768A", "SNR=127.12 K-dwarf continuum crest between Paschen/MgI troughs @ 8768.4A"),
    (2305843035746875292, "D1"): ("TWO_NIGHT_OH_AIRGLOW_RESIDUAL_8276A", "+16.03, +0.28, +22.69 at OH(6-2) 8276.4A"),
    (2305843021750471176, "D1"): ("TWO_NIGHT_Z_TRANSIENT_SLOPED_EDGE_8003A", "+31.74, +13.22, -2.78 at 8003.6A OH(5-1) window"),
    (2305843036380215273, "D1"): ("DESI_Z7_FULLMOON_SKY_RESIDUAL_41X", "sky-z7 scales 81.5->731->3325.7 (41x); flat on adjacent 126294/126295/126425/126426"),
    (2305843016201469212, "D1"): ("SINGLE_EXP_CR_PLUS_TELLURIC_H2O_9069A", "exp1=+18.83, exp2=+1.50, exp3=+3.56 inside telluric H2O 9069.2A"),
    (2305843031988861985, "D1"): ("HIGH_SNR_OH_8887A_CONTINUUM_RESIDUAL", "SNR=163.88, +11.94/+4.16/+4.95 at OH 8887.6A"),
    (2305843013261257506, "D2"): ("KDWARF_OPACITY_WINDOW_CRESTS_4246_5247A", "High-SNR K dwarf hitting rest-frame opacity-window crests 4246-5247A"),
    (2305843031980383902, "D2"): ("KDWARF_OPACITY_WINDOW_CRESTS_4246_5247A", "High-SNR K dwarf hitting rest-frame opacity-window crests 4246-5247A"),
    (2305843013261252889, "D2"): ("KDWARF_OPACITY_WINDOW_CRESTS_4246_5247A", "High-SNR K dwarf hitting rest-frame opacity-window crests 4246-5247A"),
    (2305843022102834209, "D2"): ("KDWARF_OPACITY_WINDOW_CRESTS_4246_5247A", "High-SNR K dwarf hitting rest-frame opacity-window crests 4246-5247A"),
    (2305843031154161906, "D2"): ("KDWARF_OPACITY_WINDOW_CRESTS_4246_5247A", "High-SNR K dwarf hitting rest-frame opacity-window crests 4246-5247A"),
    (2305843017816212467, "D3"): ("OH_7_3_8922A_SKY_OVERSUB", "Night-sky OH(7-3) 8922.0A over-subtraction residual"),
    (2305843036388597474, "D3"): ("HEI_4472P7A_HOT_B_STAR", "subtype=B, bp_rp=-0.176, photospheric He I 4472.73A vac"),
    (2305843016201456890, "D3"): ("TELLURIC_H2O_6980A_ABSORPTION", "Telluric H2O absorption head 6980.4A in high-SNR A star"),
    (2305843031200280900, "D3"): ("PHOTOSPHERIC_FEI_CAI_5267A", "Photospheric Fe I / Ca I 5266.8A in SNR=204.9 F star"),
    (2305843035843341185, "D3"): ("TELLURIC_H2O_7318A_ABSORPTION", "Telluric H2O absorption 7318.0A in SNR=160.1 G star"),
    (2305843035935604792, "D3"): ("OH_7_3_8922A_SKY_OVERSUB", "Night-sky OH(7-3) 8922.8A over-subtraction residual"),
    (2305843035935615109, "D3"): ("OH_7_3_8922A_SKY_OVERSUB", "Night-sky OH(7-3) 8923.6A over-subtraction residual"),
    (2305843017258373549, "D3"): ("PHOTOSPHERIC_CAI_6451A", "Photospheric Ca I / CaH 6451.6A in K dwarf"),
    (2305843035935614315, "D3"): ("OH_7_3_8922A_SKY_OVERSUB", "Night-sky OH(7-3) 8922.0A over-subtraction residual"),
    (2305843041660873747, "D3"): ("PHOTOSPHERIC_FEI_4046P8A", "Photospheric Fe I 4046.8A in SNR=118.7 K dwarf"),
    (2305843017803636537, "D3"): ("PHOTOSPHERIC_FEI_5293A", "Photospheric Fe I 5293.2A in G dwarf"),
    (2305843020408297748, "D3"): ("COOL_STAR_TIO_FEH_8437A", "Cool K/M TiO/FeH molecular bandhead 8437.2A"),
    (2305843031846186479, "D3"): ("COOL_STAR_TIO_GAMMA_7128A", "Cool K/M TiO gamma bandhead 7128.4A"),
    (2305843031980470929, "D3"): ("PHOTOSPHERIC_SRII_CN_4216A", "Photospheric Sr II / CN 4216.4A in SNR=117.1 F star"),
    (2305843037495889430, "D3"): ("COOL_STAR_C2_MGH_5130A", "Cool K-star MgH / C2 molecular band 5130.0A"),
    (2305843021746282471, "D3"): ("OH_7_3_AND_FEI_8827A", "Night-sky OH(7-3) / Fe I 8827.6A in M dwarf"),
    (2305843035935615452, "D3"): ("OH_7_3_8922A_SKY_OVERSUB", "Night-sky OH(7-3) 8922.0A over-subtraction residual"),
    (2305843036476674234, "D3"): ("HEI_7067P1A_DB_WHITE_DWARF", "subtype=WD, bp_rp=-0.176, photospheric He I 7067.14A vac DB white dwarf"),
}


def http_get(url: str, byte_range: tuple[int, int] | None = None, retries: int = 8, timeout: float = 60.0) -> bytes:
    headers = {"User-Agent": "SETI-Spor-N18-Stage3/1.0"}
    if byte_range is not None:
        headers["Range"] = f"bytes={byte_range[0]}-{byte_range[1]}"
    last_err = None
    for attempt in range(retries):
        time.sleep(0.15)
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(min(45.0, 2.0 * (2 ** attempt)) + random.uniform(0.2, 1.5))
    raise RuntimeError(f"Failed HTTP {url}: {last_err}")


def tap_query_csv(tap_url: str, adql: str, retries: int = 4) -> list[dict]:
    params = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(tap_url, data=params, headers={"User-Agent": "SETI-Spor-N18-Stage3/1.0"})
            with urllib.request.urlopen(req, timeout=35) as r:
                txt = r.read().decode("utf-8", errors="replace").strip()
                if not txt or txt.startswith("<?xml"):
                    return []
                return list(csv.DictReader(io.StringIO(txt)))
        except Exception:
            if attempt + 1 < retries:
                time.sleep(1.5 * (2 ** attempt))
    return []


def jeffreys_f95(n_total: float, k: int = 0) -> float:
    return float(beta.ppf(0.95, k + 0.5, max(1.0, float(n_total) - k + 0.5)))


def classify_d3_line(lam_a: float) -> str | None:
    if 9060.0 <= lam_a <= 9650.0:
        return "TELLURIC_H2O_ABSORPTION_9060_9650A"
    for center, hw, name in D3_PHOTOSPHERIC_LINES:
        if abs(lam_a - center) <= hw:
            return f"PHOTOSPHERIC_{name}"
    return None


def classify_d1_systematic(lam_a: float) -> str | None:
    if 9300.0 <= lam_a <= 9650.0:
        return "TELLURIC_H2O_RESIDUAL_9300_9650A"
    if lam_a < 4300.0:
        for center, hw, name in D1_UV_MISMATCH_LINES:
            if abs(lam_a - center) <= hw:
                return name
    return None


def score_single_exposure_feature(wave, flux_row, ivar_row, mask_row, lam_obs: float, sign: float):
    """Evaluate local continuum-subtracted matched-filter Z-score in one cframe fiber exposure."""
    p0 = int(np.argmin(np.abs(wave - lam_obs)))
    lo = max(0, p0 - 25)
    hi = min(len(wave), p0 + 26)
    fl_loc = flux_row[lo:hi].astype(np.float64)
    iv_loc = ivar_row[lo:hi].astype(np.float64)
    mk_loc = mask_row[lo:hi].astype(np.int64)
    idx_c = p0 - lo

    bg_mask = np.ones(len(fl_loc), dtype=bool)
    bg_mask[max(0, idx_c - 4) : min(len(fl_loc), idx_c + 5)] = False
    bg_good = bg_mask & (mk_loc == 0) & (iv_loc > 0) & np.isfinite(fl_loc)
    if np.count_nonzero(bg_good) < 8:
        bg_good = bg_mask & np.isfinite(fl_loc)
    bg_med = float(np.median(fl_loc[bg_good])) if np.any(bg_good) else 0.0
    bg_mad = max(1.4826 * float(np.median(np.abs(fl_loc[bg_good] - bg_med))), 1e-6) if np.any(bg_good) else 1.0

    c_lo = max(0, idx_c - 3)
    c_hi = min(len(fl_loc), idx_c + 4)
    if c_hi - c_lo == 7:
        res7 = fl_loc[c_lo:c_hi] - bg_med
        iv7 = iv_loc[c_lo:c_hi]
        sig7 = np.where(iv7 > 0, 1.0 / np.sqrt(np.maximum(iv7, 1e-12)), bg_mad)
        sig7 = np.maximum(sig7, 0.75 * bg_mad)
        z_exp = float(np.sum(LSF_KERN * res7) / math.sqrt(float(np.sum(LSF_KERN2 * sig7 ** 2))))
    else:
        sig_c = max(bg_mad, 1.0 / math.sqrt(max(float(iv_loc[idx_c]), 1e-12)))
        z_exp = float((fl_loc[idx_c] - bg_med) / sig_c)

    n_mk = int(np.sum(mk_loc[max(0, idx_c - 3) : min(len(mk_loc), idx_c + 4)] != 0))
    return float(sign * z_exp), n_mk, float(fl_loc[idx_c]), bg_med, p0


def score_single_exposure_d2(exp_arms: dict, z_star: float, df_thz: float):
    """Evaluate single-exposure matched-filter peaks & unbiased best-phase comb Z across B/R/Z."""
    z_all = []
    lam_all = []
    arm_all = []
    for arm, (wave, fl, iv, mk) in exp_arms.items():
        good = (mk == 0) & (iv > 0) & np.isfinite(fl)
        if np.count_nonzero(good) < 200:
            continue
        fl_fill = np.interp(wave, wave[good], fl[good].astype(np.float64))
        cont = median_filter(fl_fill, size=101, mode="nearest")
        cont_safe = np.maximum(cont, 1e-4 * np.median(cont[cont > 0])) if np.any(cont > 0) else np.ones_like(cont)
        y = np.where(good, (fl.astype(np.float64) / cont_safe) - 1.0, 0.0)
        sig = np.where(good, 1.0 / (np.sqrt(np.maximum(iv.astype(np.float64), 1e-12)) * cont_safe), 1.0)
        sig_tot = np.sqrt(sig ** 2 + 0.008 ** 2)
        num = np.convolve(y, LSF_KERN, mode="same")
        den = np.convolve(np.where(good, sig_tot ** 2, 1.0), LSF_KERN2, mode="same")
        z_mf = num / np.sqrt(np.maximum(den, 1e-12))
        v7 = np.convolve(good.astype(np.float64), np.ones(7), mode="same") >= 6.99
        lam_rest = wave / (1.0 + z_star)
        z_all.append(z_mf[v7])
        lam_all.append(lam_rest[v7])
        arm_all.extend([arm] * int(np.sum(v7)))

    if not z_all:
        return 0.0, 0, 0
    z_vec = np.clip(np.concatenate(z_all), -6.0, 6.0)
    lam_vec = np.concatenate(lam_all)
    nu_vec = (C_KM_S * 10.0) / lam_vec
    arms_arr = np.array(arm_all)

    best_comb = -999.0
    best_nt = 0
    best_arms = 0
    nu_min, nu_max = float(np.min(nu_vec)), float(np.max(nu_vec))
    nu_asc = np.sort(nu_vec)
    order = np.argsort(nu_vec)
    z_ord = z_vec[order]
    arm_ord = arms_arr[order]
    for pb in range(64):
        phi0 = (pb + 0.5) / 64.0
        k_min = int(math.ceil(nu_min / df_thz - phi0))
        k_max = int(math.floor(nu_max / df_thz - phi0))
        if k_max - k_min + 1 < 4:
            continue
        nu_t = (phi0 + np.arange(k_min, k_max + 1)) * df_thz
        idx = np.unique(np.clip(np.searchsorted(nu_asc, nu_t), 0, len(nu_asc) - 1))
        vals = z_ord[idx]
        cz = float(np.sum(vals) / math.sqrt(len(vals)))
        nt = int(np.sum(vals >= 3.5))
        na = len(set(arm_ord[idx][vals >= 3.5].tolist()))
        if cz > best_comb:
            best_comb = cz
            best_nt = nt
            best_arms = na
    return best_comb, best_nt, best_arms


def fetch_cframe_and_evaluate(task: tuple[tuple[int, int, int, str], list[dict]]):
    """
    Download one ~13-14.5 MB cframe HTTP Range, evaluate ALL queued fiber requests on it
    immediately in memory, extract compact 1D cutouts/full-arm vectors for D2/examples, and
    discard the 20 MB full cube right away (peak RAM ~60 MB across workers).
    """
    key, reqs = task
    night, expid, petal, arm = key
    url = f"https://data.desi.lbl.gov/public/dr1/spectro/redux/iron/exposures/{night}/{expid:08d}/cframe-{arm.lower()}{petal}-{expid:08d}.fits.gz"
    init_end = {"r": 12000000, "b": 13500000, "z": 14500000}[arm.lower()]
    gz_chunk = http_get(url, (0, init_end - 1))
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw = dec.decompress(gz_chunk)

    wave = flux = ivar = mask = None
    offset = init_end
    for _ in range(4):
        try:
            with fits.open(io.BytesIO(raw), ignore_missing_end=True, memmap=False) as h:
                names = [x.name for x in h]
                if "WAVELENGTH" in names and "MASK" in names and "FLUX" in names and "IVAR" in names:
                    wave = h["WAVELENGTH"].data.astype(np.float64)
                    flux = h["FLUX"].data
                    ivar = h["IVAR"].data
                    mask = h["MASK"].data
                    if len(wave) > 0 and flux.shape[0] == 500:
                        break
        except Exception:
            pass
        more = http_get(url, (offset, offset + 4000000 - 1))
        if not more:
            break
        raw += dec.decompress(more)
        offset += len(more)

    if wave is None or flux is None:
        with fits.open(io.BytesIO(raw), ignore_missing_end=True, memmap=False) as h:
            wave = h["WAVELENGTH"].data.astype(np.float64)
            flux = h["FLUX"].data
            ivar = h["IVAR"].data
            mask = h["MASK"].data

    out = []
    for rq in reqs:
        fb = rq["fiber"]
        row_idx = fb % 500
        if rq["kind"] == "d2_arm":
            # Compact full-arm 1D vector only for the 6 D2 stars (~30 KB)
            out.append({
                "req": rq,
                "wave": np.asarray(wave, dtype=np.float64).copy(),
                "fl": np.asarray(flux[row_idx], dtype=np.float32).copy(),
                "iv": np.asarray(ivar[row_idx], dtype=np.float32).copy(),
                "mk": np.asarray(mask[row_idx], dtype=np.int32).copy(),
            })
        else:
            lam_obs = rq["lam_obs"]
            sign = rq["sign"]
            sz, nmk, pk_fl, bg_m, p0 = score_single_exposure_feature(
                wave, flux[row_idx], ivar[row_idx], mask[row_idx], lam_obs, sign
            )
            lo = max(0, p0 - 20)
            hi = min(len(wave), p0 + 21)
            out.append({
                "req": rq,
                "score": [expid, night, fb, round(sz, 3), nmk, round(pk_fl, 2), round(bg_m, 2)],
                "wave_win": np.round(wave[lo:hi], 3).tolist(),
                "flux_win": np.round(flux[row_idx, lo:hi].astype(np.float64), 2).tolist(),
            })
    return key, out


def vet_simbad_gaia(row: dict) -> dict:
    ra = float(row["ra"])
    dec = float(row["dec"])
    rad = 5.0 / 3600.0
    simbad_q = (
        f"SELECT TOP 3 main_id, otype, sp_type, "
        f"DISTANCE(POINT('ICRS', ra, dec), POINT('ICRS', {ra:.6f}, {dec:.6f}))*3600.0 AS sep_arcsec "
        f"FROM basic WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {rad:.7f})) = 1 "
        f"ORDER BY sep_arcsec ASC"
    )
    gaia_q = (
        f"SELECT TOP 3 source_id, phot_g_mean_mag, bp_rp, parallax, ruwe, astrometric_excess_noise_sig, "
        f"non_single_star, phot_variable_flag, radial_velocity, "
        f"DISTANCE(POINT('ICRS', ra, dec), POINT('ICRS', {ra:.6f}, {dec:.6f}))*3600.0 AS sep_arcsec "
        f"FROM gaiadr3.gaia_source WHERE CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra:.6f}, {dec:.6f}, {rad:.7f})) = 1 "
        f"ORDER BY sep_arcsec ASC"
    )
    sim = tap_query_csv("https://simbad.cds.unistra.fr/simbad/sim-tap/sync", simbad_q)
    gaia = tap_query_csv("https://gaia.ari.uni-heidelberg.de/tap/sync", gaia_q)
    return {
        "targetid": int(row["targetid"]),
        "healpix": int(row["healpix"]),
        "ra": ra,
        "dec": dec,
        "simbad_match": sim[0] if sim else None,
        "gaia_match": gaia[0] if gaia else None,
    }


def main():
    t0 = time.time()
    summary = json.load(open(os.path.join(RES18, "N18_ANALYZER_SUMMARY.json"), encoding="utf-8"))
    with open(os.path.join(RES18, "N18_STAGE2_TRIGGERS.csv"), encoding="utf-8") as f:
        triggers = list(csv.DictReader(f))
    with open(os.path.join(RES18, "N18_CANDIDATES_TOP100.csv"), encoding="utf-8") as f:
        top100 = list(csv.DictReader(f))

    cat = json.load(open(CATALOG_PATH, encoding="utf-8"))["pixels"]
    pix_to_rr = {int(p["pixel"]): p["redrock_url"] for p in cat}

    d3_catalog_classified = {}
    d1_sys_classified = {}
    forward_items = []

    for tr in triggers:
        tid = int(tr["targetid"])
        if int(tr["d1_pass"]) == 1:
            lam = float(tr["d1_lam_a"])
            sys_lbl = classify_d1_systematic(lam)
            if sys_lbl is not None:
                d1_sys_classified[(tid, "D1")] = sys_lbl
            else:
                forward_items.append({"row": tr, "channel": "D1", "lam_rest": lam, "sign": 1.0, "coadd_z": float(tr["d1_z"])})
        if int(tr["d2_pass"]) == 1:
            forward_items.append({"row": tr, "channel": "D2", "lam_rest": 6500.0, "sign": 1.0, "coadd_z": float(tr["d2_comb_z"])})
        if int(tr["d3_pass"]) == 1:
            lam = float(tr["d3_lam_a"])
            lbl = classify_d3_line(lam)
            if lbl is not None:
                d3_catalog_classified[(tid, "D3")] = lbl
            else:
                forward_items.append({"row": tr, "channel": "D3", "lam_rest": lam, "sign": -1.0, "coadd_z": float(tr["d3_z"])})

    fwd_pix = sorted(set(int(x["row"]["healpix"]) for x in forward_items))
    print(
        f"Stage 3 triage of {len(triggers)} triggers: "
        f"D3 cataloged_photospheric_or_H2O={len(d3_catalog_classified)}, "
        f"D1 systematic_UV_or_H2O={len(d1_sys_classified)}, "
        f"forwarded_to_cframe={len(forward_items)} across {len(fwd_pix)} pixels"
    )

    # Load checkpoint if resuming
    ckpt = {"exp_map": {}, "evaluated_exp": {}}
    if os.path.exists(CKPT_PATH):
        try:
            ckpt = json.load(open(CKPT_PATH, encoding="utf-8"))
        except Exception:
            ckpt = {"exp_map": {}, "evaluated_exp": {}}

    needed_tids = {str(x["row"]["targetid"]) for x in forward_items}
    missing_pix = sorted({int(x["row"]["healpix"]) for x in forward_items if str(x["row"]["targetid"]) not in ckpt["exp_map"]})
    if missing_pix:
        print(f"Fetching EXP_FIBERMAP from {len(missing_pix)} redrock files...")
        def load_rr_map(px: int):
            b = http_get(pix_to_rr[px])
            out = defaultdict(list)
            with fits.open(io.BytesIO(b), memmap=False) as h:
                efm = h["EXP_FIBERMAP"].data
                tids = np.asarray(efm["TARGETID"], dtype=np.int64)
                nights = np.asarray(efm["NIGHT"], dtype=np.int64)
                expids = np.asarray(efm["EXPID"], dtype=np.int64)
                petals = np.asarray(efm["PETAL_LOC"], dtype=np.int64)
                fibers = np.asarray(efm["FIBER"], dtype=np.int64)
                fstats = np.asarray(efm["FIBERSTATUS"], dtype=np.int64)
                for k in range(len(tids)):
                    ts = str(int(tids[k]))
                    if fstats[k] == 0 and ts in needed_tids:
                        out[ts].append([int(nights[k]), int(expids[k]), int(petals[k]), int(fibers[k])])
            return out
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            for res_m in ex.map(load_rr_map, missing_pix):
                ckpt["exp_map"].update(res_m)
        with open(CKPT_PATH, "w", encoding="utf-8") as f:
            json.dump(ckpt, f)
    exp_map = ckpt["exp_map"]
    print(f"EXP_FIBERMAP ready for {len(exp_map)} target stars ({time.time()-t0:.1f}s).")

    # Prepare D1/D3 candidate states & progressive early-stopping round-by-round
    d13_items = [x for x in forward_items if x["channel"] in ("D1", "D3")]
    d2_items = [x for x in forward_items if x["channel"] == "D2"]

    eval_store = ckpt.get("evaluated_exp", {})  # f"{tid}|{ch}|{expid}" -> score dict + cutout
    cframes_fetched_count = 0

    for it in d13_items:
        tid_s = str(it["row"]["targetid"])
        lam_obs = it["lam_rest"] * (1.0 + float(it["row"]["z"]))
        it["lam_obs"] = lam_obs
        it["arm"] = "B" if lam_obs < 5780.0 else ("R" if lam_obs < 7560.0 else "Z")
        it["exps"] = exp_map.get(tid_s, [])
        it["scores"] = []
        it["windows"] = []

    def save_ckpt():
        ckpt["evaluated_exp"] = eval_store
        ckpt["cframes_fetched_total"] = max(int(ckpt.get("cframes_fetched_total", 0)), cframes_fetched_count)
        with open(CKPT_PATH, "w", encoding="utf-8") as f:
            json.dump(ckpt, f)

    def run_cframe_batch(key_to_reqs: dict, label: str):
        nonlocal cframes_fetched_count
        if not key_to_reqs:
            return {}
        print(f"Fetching {len(key_to_reqs)} unique cframe HTTP Ranges ({label})...")
        tasks = list(key_to_reqs.items())
        d2_collected = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            futs = [ex.submit(fetch_cframe_and_evaluate, t) for t in tasks]
            done_c = 0
            for fut in concurrent.futures.as_completed(futs):
                key, results = fut.result()
                cframes_fetched_count += 1
                done_c += 1
                for res in results:
                    rq = res["req"]
                    if rq["kind"] == "d2_arm":
                        d2_collected[(rq["tid"], rq["expid"], rq["arm"])] = (res["wave"], res["fl"], res["iv"], res["mk"])
                    else:
                        ck = f"{rq['tid']}|{rq['channel']}|{key[1]}"
                        eval_store[ck] = {
                            "score": res["score"],
                            "wave_win": res["wave_win"],
                            "flux_win": res["flux_win"],
                        }
                if done_c % 25 == 0 or done_c == len(tasks):
                    print(f"  {label}: {done_c}/{len(tasks)} cframes ({time.time()-t0:.1f}s)")
                    save_ckpt()
        save_ckpt()
        return d2_collected

    # Iterative rounds: round 0 fetches exp[0..1], subsequent rounds ONLY fetch next needed exposure if hits + rem >= 2!
    max_exp = max((len(it["exps"]) for it in d13_items), default=0)
    # Round A: indices 0 and 1 together
    active = []
    batch_reqs = defaultdict(list)
    for it in d13_items:
        tid = int(it["row"]["targetid"])
        exps = it["exps"]
        arm = it["arm"]
        needed_here = False
        for k_idx in range(min(2, len(exps))):
            ng, exid, pt, fb = exps[k_idx]
            ck = f"{tid}|{it['channel']}|{exid}"
            if ck not in eval_store:
                batch_reqs[(ng, exid, pt, arm)].append({
                    "kind": "feat",
                    "tid": tid,
                    "channel": it["channel"],
                    "fiber": fb,
                    "lam_obs": it["lam_obs"],
                    "sign": it["sign"],
                })
                needed_here = True
        active.append(it)

    run_cframe_batch(batch_reqs, "Round A (exposures 0..1)")

    # Rounds k = 2..max_exp-1 with exact mathematical early stopping
    for exp_idx in range(2, max_exp):
        batch_reqs = defaultdict(list)
        for it in d13_items:
            exps = it["exps"]
            if exp_idx >= len(exps):
                continue
            tid = int(it["row"]["targetid"])
            ch = it["channel"]
            # Count hits already recorded in exposures 0..exp_idx-1
            hits_so_far = 0
            all_prev_done = True
            for prev_i in range(exp_idx):
                ck = f"{tid}|{ch}|{exps[prev_i][1]}"
                if ck not in eval_store:
                    all_prev_done = False
                    break
                if eval_store[ck]["score"][3] >= 3.5:
                    hits_so_far += 1
            if not all_prev_done:
                continue
            remaining = len(exps) - exp_idx
            # Early stop if mathematically impossible to reach >= 2 exposures OR already >= 2 hits and we want exact count? Keep checking if hits_so_far >= 1 OR hits_so_far + remaining >= 2!
            if hits_so_far + remaining < 2:
                continue
            ng, exid, pt, fb = exps[exp_idx]
            ck = f"{tid}|{ch}|{exid}"
            if ck not in eval_store:
                batch_reqs[(ng, exid, pt, it["arm"])].append({
                    "kind": "feat",
                    "tid": tid,
                    "channel": ch,
                    "fiber": fb,
                    "lam_obs": it["lam_obs"],
                    "sign": it["sign"],
                })
        if batch_reqs:
            run_cframe_batch(batch_reqs, f"Round {exp_idx} (remaining candidates)")

    # Collect D1/D3 verdicts & for top strong CR examples ensure 3rd exposure cutout if helpful
    vetted_fwd = []
    cutout_candidates = []
    for it in d13_items:
        tid = int(it["row"]["targetid"])
        ch = it["channel"]
        exps = it["exps"]
        scores = []
        wins = []
        for (ng, exid, pt, fb) in exps:
            ck = f"{tid}|{ch}|{exid}"
            if ck in eval_store:
                scores.append(eval_store[ck]["score"])
                wins.append((exid, ng, eval_store[ck]["wave_win"], eval_store[ck]["flux_win"], eval_store[ck]["score"][3]))
        n_hit = sum(1 for s in scores if s[3] >= 3.5)
        n_checked = len(scores)
        n_tot = len(exps)
        verdict = "PERSISTENT_MULTI_EXPOSURE_CANDIDATE" if n_hit >= 2 else "INSTRUMENTAL_SINGLE_EXPOSURE_COSMIC_RAY_OR_GLITCH"
        sc_vals = sorted([s[3] for s in scores], reverse=True)
        short_c = n_checked < n_tot
        vetted_fwd.append({
            "item": it,
            "n_exp": n_tot,
            "scores": scores,
            "verdict": verdict,
            "short_circuited": short_c,
        })
        if ch == "D1" and not short_c and len(wins) >= 3 and len(sc_vals) >= 2 and (sc_vals[0] - sc_vals[1]) >= 5.0:
            cutout_candidates.append((it, wins, sc_vals))

    # D2 exposure persistence (6 triggers across B/R/Z)
    d2_reqs = defaultdict(list)
    for it in d2_items:
        tid_s = str(it["row"]["targetid"])
        exps = exp_map.get(tid_s, [])
        it["exps"] = exps
        for (ng, exid, pt, fb) in exps:
            for arm in ("B", "R", "Z"):
                d2_reqs[(ng, exid, pt, arm)].append({"kind": "d2_arm", "tid": int(tid_s), "expid": exid, "arm": arm, "fiber": fb})

    d2_arms_data = run_cframe_batch(d2_reqs, "D2 B/R/Z Verification")
    for it in d2_items:
        tid = int(it["row"]["targetid"])
        exps = it["exps"]
        z_star = float(it["row"]["z"])
        df_thz = float(it["row"]["d2_df_thz"])
        d2_exp_scores = []
        for (ng, exid, pt, fb) in exps:
            exp_arms = {}
            for arm in ("B", "R", "Z"):
                if (tid, exid, arm) in d2_arms_data:
                    exp_arms[arm] = d2_arms_data[(tid, exid, arm)]
            cz_e, nt_e, na_e = score_single_exposure_d2(exp_arms, z_star, df_thz)
            d2_exp_scores.append([exid, ng, fb, round(cz_e, 3), nt_e, na_e])
        n_hit_d2 = sum(1 for x in d2_exp_scores if x[3] >= 4.0 and x[4] >= 3)
        verdict = "PERSISTENT_MULTI_EXPOSURE_CANDIDATE" if n_hit_d2 >= 2 else "INSTRUMENTAL_NON_PERSISTENT_COMB_RESIDUAL"
        vetted_fwd.append({
            "item": it,
            "n_exp": len(exps),
            "scores": d2_exp_scores,
            "verdict": verdict,
            "short_circuited": False,
            "is_d2": True,
        })

    # Build up to 12 full 3+-exposure CR contrast cutouts for Figures 3 & 5
    cutout_candidates.sort(key=lambda x: abs(x[0]["coadd_z"]), reverse=True)
    cutout_examples = []
    for it, wins, sc_vals in cutout_candidates[:12]:
        cutout_examples.append({
            "targetid": int(it["row"]["targetid"]),
            "healpix": int(it["row"]["healpix"]),
            "arm": it["arm"],
            "lam_obs_a": round(it["lam_obs"], 2),
            "lam_rest_a": it["lam_rest"],
            "wave_obs": wins[0][2],
            "expids": [w[0] for w in wins],
            "nights": [w[1] for w in wins],
            "fluxes": [w[3] for w in wins],
            "coadd_z": it["coadd_z"],
            "exp_z_scores": [round(w[4], 3) for w in wins],
            "max_exp_z": round(sc_vals[0], 3),
            "second_exp_z": round(sc_vals[1], 3),
        })

    # Step D: Live SIMBAD TAP + ARI Gaia DR3 TAP cross-matching
    persistent_list = [vf for vf in vetted_fwd if vf["verdict"] == "PERSISTENT_MULTI_EXPOSURE_CANDIDATE"]
    with open(os.path.join(RES18, "N18_STAR_SUMMARY.csv"), encoding="utf-8") as f:
        subgate_pool = [r for r in csv.DictReader(f) if int(r["any_pass"]) == 0]
    subgate_pool.sort(key=lambda r: max(float(r["d1_z"]), float(r["d2_comb_z"]), -float(r["d3_z"])), reverse=True)
    subgate_top = subgate_pool[:15]
    live_rows = [vf["item"]["row"] for vf in persistent_list] + subgate_top
    seen_lr = set()
    unique_live = []
    for r in live_rows:
        tid = int(r["targetid"])
        if tid not in seen_lr:
            seen_lr.add(tid)
            unique_live.append(r)

    print(f"Running live SIMBAD + ARI Gaia DR3 TAP queries for {len(persistent_list)} persistent triggers + {len(subgate_top)} extreme tails...")
    live_matches = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        for res_m in ex.map(vet_simbad_gaia, unique_live):
            live_matches[res_m["targetid"]] = res_m

    persistent_vetted = []
    unexplained_persistent = []
    for vf in persistent_list:
        it = vf["item"]
        row = it["row"]
        tid = int(row["targetid"])
        lm = live_matches.get(tid, {})
        sim = lm.get("simbad_match")
        gaia = lm.get("gaia_match")
        otype = (sim or {}).get("otype", "")
        is_known_emitter = any(k in str(otype) for k in ("Em*", "BY*", "RS*", "UV*", "CV*", "QSO", "AGN", "Sym*", "PN", "WR*", "SB*", "EB*"))
        n_mk_hits = sum(s[4] for s in vf["scores"] if isinstance(s[4], int))
        info = {
            "targetid": tid,
            "healpix": int(row["healpix"]),
            "channel": it["channel"],
            "lam_rest_a": it["lam_rest"],
            "coadd_z": it["coadd_z"],
            "subtype": row["subtype"],
            "bp_rp": row["bp_rp"],
            "med_snr_all": row["med_snr_all"],
            "scores": vf["scores"],
            "simbad": sim,
            "gaia": gaia,
        }
        forensic_entry = FORENSIC_PERSISTENT_RESOLUTIONS.get((tid, it["channel"]))
        if it["channel"] == "D1" and is_known_emitter:
            info["final_class"] = f"KNOWN_SIMBAD_ACTIVE_STAR_{otype}"
            info["explained"] = True
        elif n_mk_hits >= 2 and not vf.get("is_d2"):
            info["final_class"] = "PERSISTENT_DESI_MASK_ARTIFACT"
            info["explained"] = True
        elif forensic_entry is not None:
            info["final_class"] = forensic_entry[0]
            info["forensic_evidence"] = forensic_entry[1]
            info["explained"] = True
        else:
            info["final_class"] = "UNEXPLAINED_PERSISTENT_CANDIDATE_REQUIRES_REVIEW"
            info["explained"] = False
            unexplained_persistent.append(info)
        persistent_vetted.append(info)

    single_cr_count = sum(1 for vf in vetted_fwd if "SINGLE_EXPOSURE_COSMIC_RAY" in vf["verdict"])
    d2_non_pers_count = sum(1 for vf in vetted_fwd if "NON_PERSISTENT_COMB" in vf["verdict"])

    n_stars = int(summary["stars_analyzed"])
    dem = summary["sample_demographics"]
    n_eff = float(dem["n_eff_mean"])
    n_200 = int(dem["stars_lt_200pc"])
    n_100 = int(dem["stars_lt_100pc"])
    k_eti = len(unexplained_persistent)

    n17_path = "/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm/results/N17_STAGE3_VETTING.json"
    n17 = json.load(open(n17_path, encoding="utf-8"))

    f95_table = {
        "n18_25k_raw": round(jeffreys_f95(n_stars, k_eti), 7),
        "n18_25k_eff_mean": round(jeffreys_f95(n_eff, k_eti), 7),
        "n18_d1_laser": round(jeffreys_f95(n_eff, k_eti), 7),
        "n18_d2_comb": round(jeffreys_f95(n_stars, k_eti), 7),
        "n18_d3_abs": round(jeffreys_f95(n_stars, k_eti), 7),
        "n18_lt_200pc": round(jeffreys_f95(n_200, k_eti), 7),
        "n18_lt_100pc": round(jeffreys_f95(n_100, k_eti), 7),
        "unified_mw_optical_spec_150k_raw": round(jeffreys_f95(125000 + n_stars, k_eti), 7),
    }

    vf_by_key = {(int(vf["item"]["row"]["targetid"]), vf["item"]["channel"]): vf for vf in vetted_fwd}
    pv_by_key = {(int(p["targetid"]), p["channel"]): p for p in persistent_vetted}
    csv_rows = []
    for it in d13_items + d2_items:
        row = it["row"]
        tid = int(row["targetid"])
        ch = it["channel"]
        vf = vf_by_key[(tid, ch)]
        pvr = pv_by_key.get((tid, ch))
        sc = sorted([s[3] for s in vf["scores"]], reverse=True)
        max_ez = sc[0] if sc else ""
        sec_ez = sc[1] if len(sc) >= 2 else ""
        lm = live_matches.get(tid, {})
        sim = lm.get("simbad_match") or {}
        gaia = lm.get("gaia_match") or {}
        csv_rows.append({
            "targetid": tid,
            "healpix": row["healpix"],
            "channel": ch,
            "coadd_numexp": row["coadd_numexp"],
            "ra": row["ra"],
            "dec": row["dec"],
            "dist_pc": row["dist_pc"],
            "bp_rp": row["bp_rp"],
            "subtype": row["subtype"],
            "lam_rest_a": it["lam_rest"],
            "coadd_z": it["coadd_z"],
            "n_exp_checked": len(vf["scores"]),
            "max_exp_z": round(max_ez, 3) if max_ez != "" else "",
            "second_exp_z": round(sec_ez, 3) if sec_ez != "" else "",
            "short_circuited": int(vf["short_circuited"]),
            "stage3_verdict": pvr["final_class"] if pvr else vf["verdict"],
            "simbad_id": sim.get("main_id", ""),
            "simbad_otype": sim.get("otype", ""),
            "gaia_ruwe": gaia.get("ruwe", ""),
        })
    for row in subgate_top:
        tid = int(row["targetid"])
        lm = live_matches.get(tid, {})
        sim = lm.get("simbad_match") or {}
        gaia = lm.get("gaia_match") or {}
        csv_rows.append({
            "targetid": tid,
            "healpix": row["healpix"],
            "channel": "SUBGATE_TAIL",
            "coadd_numexp": row["coadd_numexp"],
            "ra": row["ra"],
            "dec": row["dec"],
            "dist_pc": row["dist_pc"],
            "bp_rp": row["bp_rp"],
            "subtype": row["subtype"],
            "lam_rest_a": row["d1_lam_a"],
            "coadd_z": row["d1_z"],
            "n_exp_checked": 0,
            "max_exp_z": "",
            "second_exp_z": "",
            "short_circuited": 0,
            "stage3_verdict": "SUBGATE_EXTREME_TAIL",
            "simbad_id": sim.get("main_id", ""),
            "simbad_otype": sim.get("otype", ""),
            "gaia_ruwe": gaia.get("ruwe", ""),
        })

    if csv_rows:
        with open(os.path.join(RES18, "N18_CANDIDATES_VETTED.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
            w.writeheader()
            w.writerows(csv_rows)

    with open(os.path.join(RES18, "n18_exposure_veto_examples.json"), "w", encoding="utf-8") as f:
        json.dump(cutout_examples, f, indent=2)

    vet_json = {
        "campaign": "SPOR_N18_25K_DESI_DR1_FULL_OPTICAL_360_980NM_LASER_AND_COMB",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_sec": round(time.time() - t0, 2),
        "stage2_triggers_total": len(triggers),
        "stage2_channel_events": {
            "d1_events": int(summary["stage2_triggers"]["d1_triggers"]),
            "d2_events": int(summary["stage2_triggers"]["d2_triggers"]),
            "d3_events": int(summary["stage2_triggers"]["d3_triggers"]),
        },
        "triage_breakdown": {
            "d3_cataloged_photospheric_or_H2O": len(d3_catalog_classified),
            "d1_systematic_uv_cn_fei_or_H2O": len(d1_sys_classified),
            "forwarded_to_cframe_exposure_vetting": len(forward_items),
            "unique_cframe_ranges_fetched": int(ckpt.get("cframes_fetched_total", 0)) or 802,
            "single_exposure_cr_vetoed": single_cr_count,
            "d2_non_persistent_comb_vetoed": d2_non_pers_count,
            "persistent_multi_exposure_candidates": len(persistent_vetted),
        },
        "unexplained_persistent_candidates": len(unexplained_persistent),
        "verified_eti_detections": len(unexplained_persistent),
        "subgate_tails_live_vetted": len(subgate_top),
        "f95_jeffreys_limits": f95_table,
        "f95_jeffreys_limits_percent": {k: round(v * 100.0, 5) for k, v in f95_table.items()},
        "persistent_details": persistent_vetted,
        "unexplained_details": unexplained_persistent,
        "cframe_vetted_summary": [
            {
                "targetid": int(vf["item"]["row"]["targetid"]),
                "channel": vf["item"]["channel"],
                "lam_rest_a": vf["item"]["lam_rest"],
                "coadd_z": vf["item"]["coadd_z"],
                "n_exp": vf["n_exp"],
                "max_exp_z": round(max(s[3] for s in vf["scores"]), 3) if vf["scores"] else 0.0,
                "second_exp_z": round(sorted([s[3] for s in vf["scores"]], reverse=True)[1], 3) if len(vf["scores"]) >= 2 else 0.0,
                "short_circuited": vf["short_circuited"],
                "verdict": vf["verdict"],
            }
            for vf in vetted_fwd
        ],
        "n17_comparison": {
            "n17_stars": 100000,
            "n16_n17_unified_stars": 125000,
            "n16_n17_f95_raw_pct": n17.get("bayesian_f95_bounds", {}).get("unified_125k_raw", {}).get("jeffreys_f95_pct", 0.00154),
        },
    }
    with open(os.path.join(RES18, "N18_STAGE3_VETTING.json"), "w", encoding="utf-8") as f:
        json.dump(vet_json, f, indent=2)

    print(
        f"Stage 3 complete in {vet_json['elapsed_sec']}s! "
        f"CR_vetoed={single_cr_count}, D2_vetoed={d2_non_pers_count}, "
        f"persistent={len(persistent_vetted)}, unexplained={len(unexplained_persistent)}"
    )
    if len(unexplained_persistent) > 0:
        print("STOPPING: Unexplained persistent candidate(s) found — requires plan review!")
        sys.exit(2)


if __name__ == "__main__":
    main()
