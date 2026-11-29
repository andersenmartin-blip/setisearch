#!/usr/bin/env python3
"""
Spor N18: 25,000-Star Full-Optical (360-980 nm, DESI DR1 B+R+Z) SETI Laser & Comb Search.
Streams [B, R, Z]_[WAVELENGTH, FLUX, IVAR, MASK] via 4-call deterministic HTTP Range FITS reader,
applies per-healpix observer-frame co-observed sky-coincidence veto, rest-frame stellar masks,
5 x 5,000 all-sky Gram-SVD (16 modes) + cKDTree (k=25) stellar twin manifold, D1/D2/D3 channels,
and 1,500-trial real-data injection benchmark.
"""

import argparse
import concurrent.futures
import csv
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import numpy as np
from astropy.io import fits
from scipy.ndimage import median_filter
from scipy.spatial import cKDTree

WS18 = "/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
CATALOG_PATH = "/home/martin/SETI_Fortsaettelse_2026-11-14/inputs_n18_20261128/n18_healpix_catalog.json"

RESULTS_DIR = os.path.join(WS18, "results")
METHOD_LOCK_PATH = os.path.join(RESULTS_DIR, "METHOD_LOCK.json")
IMPL_LOCK_PATH = os.path.join(RESULTS_DIR, "IMPLEMENTATION_LOCK.json")

# Locked spectral grid: 3650.0 to 9750.0 A (vacuum) in 0.8 A steps -> 7,626 px
LAM_START = 3650.0
LAM_END = 9750.0
LAM_STEP = 0.8
LAM_GRID = np.round(np.arange(LAM_START, LAM_END + 0.01, LAM_STEP), 4)  # 7626 px
N_PIX = len(LAM_GRID)
C_KM_S = 299792.458
NU_GRID_THZ = (C_KM_S * 10.0) / LAM_GRID  # c [A/s] * 1e-12 = 2.99792458e6 / lam_A

# Locked manifold & campaign constants
TARGET_STARS = 25000
BLOCK_STARS = 5000
NUM_BLOCKS = 5
SVD_MODES = 16
KNN_TWINS = 25
BENCHMARK_TRIALS = 1500
MAX_WORKERS = 2

# DESI optical LSF matched filter (~0.68 A sigma = 0.85 px) over 7-px kernel
LSF_SIGMA_PX = 0.85
_kx = np.arange(-3, 4, dtype=np.float64)
_kern_raw = np.exp(-0.5 * (_kx / LSF_SIGMA_PX) ** 2)
LSF_KERN = (_kern_raw / np.sqrt(np.sum(_kern_raw ** 2))).astype(np.float32)
LSF_KERN2 = (LSF_KERN ** 2).astype(np.float32)

# Locked detection gates
GATES = {
    "D1_z_min": 14.0,
    "D1_twin_spread_min": 6.0,
    "D1_excess_min": 0.08,
    "D1_core_to_wing_min": 2.0,
    "D1_wing_z_frac_max": 0.40,
    "D2_comb_z_min": 7.5,
    "D2_min_teeth_ge_3p5": 4,
    "D2_second_tooth_min": 4.0,
    "D2_min_arms": 2,
    "D2_single_clip_z": 6.0,
    "D2_df_thz": [10.0, 50.0, 0.25],
    "D3_z_max": -11.0,
    "D3_twin_spread_max": -6.0,
    "D3_depth_min": 0.10,
}

# Fixed observer-frame airglow / telluric / dichroic splice masks (vacuum A)
OBS_FIXED_WINDOWS_A = [
    (4355.0, 4363.0),   # Hg I 4358 sky
    (5458.0, 5466.0),   # Hg I 5461 sky
    (5572.0, 5586.0),   # [O I] 5577 airglow
    (5755.0, 5805.0),   # B/R dichroic crossover splice
    (5886.0, 5903.0),   # Na I D night-sky emission
    (6296.0, 6308.0),   # [O I] 6300 airglow
    (6360.0, 6372.0),   # [O I] 6364 airglow
    (6864.0, 6912.0),   # O2 B-band telluric head
    (7515.0, 7710.0),   # R/Z dichroic crossover + O2 A-band telluric head
]

# Rest-frame stellar & nebular vacuum line masks (A, halfwidth)
REST_LINE_MASKS_D1 = [
    (3728.5, 9.0),   # [O II] 3727/3729
    (3836.5, 9.0),   # H_eta
    (3890.2, 9.0),   # H_zeta / He I
    (3934.8, 10.0),  # Ca II K
    (3970.2, 11.0),  # Ca II H + H_eps
    (4102.9, 10.0),  # H_delta
    (4341.7, 10.0),  # H_gamma
    (4862.7, 10.0),  # H_beta
    (4960.3, 8.0),   # [O III] 4959
    (5008.2, 8.0),   # [O III] 5007
    (5877.3, 8.0),   # He I 5876
    (6302.0, 8.0),   # [O I] 6300
    (6365.5, 8.0),   # [O I] 6364
    (6564.6, 15.0),  # H_alpha + [N II] 6549/6585 blended
    (6680.0, 8.0),   # He I 6678
    (6725.5, 11.0),  # [S II] 6716/6731
    (8500.4, 10.0),  # Ca II IRT 1
    (8544.4, 10.0),  # Ca II IRT 2
    (8664.5, 10.0),  # Ca II IRT 3
]

REST_LINE_MASKS_D3_EXTRA = [
    (4429.0, 18.0),  # DIB 4428
    (5176.0, 16.0),  # Mg I b triplet
    (5780.5, 12.0),  # DIB 5780
    (5797.0, 8.0),   # DIB 5797
    (5894.5, 11.0),  # Na I D1/D2
    (6284.0, 14.0),  # DIB 6284
    (6614.0, 8.0),   # DIB 6614
    (8195.0, 12.0),  # Na I 8183/8195 doublet in cool stars
    (8469.6, 10.0),  # Paschen 17
    (8504.8, 10.0),  # Paschen 16
    (8547.7, 10.0),  # Paschen 15
    (8600.8, 10.0),  # Paschen 14
    (8622.0, 12.0),  # DIB 8621
    (8667.4, 10.0),  # Paschen 13
    (8752.9, 10.0),  # Paschen 12
    (8809.2, 10.0),  # Mg I 8809 stellar IR line
    (8865.2, 10.0),  # Paschen 11
    (9017.4, 10.0),  # Paschen 10
    (9231.5, 10.0),  # Paschen 9
    (9548.6, 10.0),  # Paschen 8
]


def build_rest_mask(extra: bool = False) -> np.ndarray:
    """Boolean mask True=masked on LAM_GRID for rest-frame astrophysical features."""
    m = np.zeros(N_PIX, dtype=bool)
    m[:10] = True
    m[-10:] = True
    for c, hw in REST_LINE_MASKS_D1:
        m |= np.abs(LAM_GRID - c) <= hw
    if extra:
        for c, hw in REST_LINE_MASKS_D3_EXTRA:
            m |= np.abs(LAM_GRID - c) <= hw
    return m


REST_MASK_D1 = build_rest_mask(extra=False)
REST_MASK_D3 = build_rest_mask(extra=True)
ARM_MASK_B = (LAM_GRID >= 3650.0) & (LAM_GRID <= 5755.0)
ARM_MASK_R = (LAM_GRID >= 5805.0) & (LAM_GRID <= 7515.0)
ARM_MASK_Z = (LAM_GRID >= 7690.0) & (LAM_GRID <= 9750.0)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cs = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cs))))


def http_get_bytes(url: str, byte_range: tuple[int, int] | None = None, retries: int = 8, timeout: float = 45.0):
    """Fetch full file or exact HTTP byte range with polite pacing, retries, and jittered backoff."""
    headers = {"User-Agent": "SETI-Spor-N18/1.0 (+https://github.com/martin)"}
    if byte_range is not None:
        headers["Range"] = f"bytes={byte_range[0]}-{byte_range[1]}"
    last_err = None
    for attempt in range(retries):
        time.sleep(0.15)
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                cr = resp.headers.get("Content-Range")
                total_len = None
                if cr and "/" in cr:
                    tail = cr.split("/")[-1].strip()
                    if tail.isdigit():
                        total_len = int(tail)
                elif byte_range is None:
                    cl = resp.headers.get("Content-Length")
                    if cl and cl.isdigit():
                        total_len = int(cl)
                return data, total_len
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
                time.sleep(min(45.0, 2.0 * (2 ** attempt)) + random.uniform(0.2, 1.5))
                continue
            raise
        except Exception as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(min(45.0, 2.0 * (2 ** attempt)) + random.uniform(0.2, 1.5))
                continue
            raise
    raise RuntimeError(f"HTTP failed for {url}: {last_err}")


def parse_fits_header_from_buf(buf: bytes, offset: int) -> dict:
    """Parse one FITS header starting at offset in buf; return exact header_bytes and data_bytes."""
    pos = offset
    n_buf = len(buf)
    cards = []
    found_end = False
    while pos + 2880 <= n_buf:
        blk = buf[pos : pos + 2880]
        pos += 2880
        for j in range(0, 2880, 80):
            card = blk[j : j + 80]
            kw = card[:8].decode("ascii", errors="replace").strip()
            cards.append((kw, card.decode("ascii", errors="replace")))
            if kw == "END":
                found_end = True
                break
        if found_end:
            break
    if not found_end:
        raise BufferError(f"Incomplete FITS header at offset={offset} (buf_len={n_buf})")

    meta = {"BITPIX": 8, "NAXIS": 0, "PCOUNT": 0, "GCOUNT": 1, "EXTNAME": "", "BSCALE": 1.0, "BZERO": 0.0}
    naxes = {}
    for kw, card in cards:
        if "=" not in card[8:12]:
            continue
        val_part = card[10:].split("/")[0].strip()
        if kw in ("BITPIX", "NAXIS", "PCOUNT", "GCOUNT"):
            meta[kw] = int(val_part)
        elif kw.startswith("NAXIS") and kw[5:].isdigit():
            naxes[int(kw[5:])] = int(val_part)
        elif kw == "EXTNAME":
            meta["EXTNAME"] = val_part.strip().strip("'").strip()
        elif kw in ("BSCALE", "BZERO"):
            meta[kw] = float(val_part)

    naxis = meta["NAXIS"]
    dims_c = [naxes.get(k, 0) for k in range(1, naxis + 1)]
    if naxis == 0 or any(d == 0 for d in dims_c):
        raw_data_bytes = 0
    else:
        prod = 1
        for d in dims_c:
            prod *= d
        raw_data_bytes = (abs(meta["BITPIX"]) // 8) * meta["GCOUNT"] * (meta["PCOUNT"] + prod)
    data_bytes = ((raw_data_bytes + 2879) // 2880) * 2880
    hdr_bytes = pos - offset
    return {
        "extname": meta["EXTNAME"],
        "bitpix": meta["BITPIX"],
        "dims_fits": dims_c,  # FITS order (NAXIS1, NAXIS2, ...) -> numpy shape is reversed!
        "hdr_bytes": hdr_bytes,
        "data_bytes": data_bytes,
        "raw_data_bytes": raw_data_bytes,
        "bscale": meta["BSCALE"],
        "bzero": meta["BZERO"],
        "end_offset": offset + hdr_bytes + data_bytes,
    }


def _bitpix_to_dtype(bitpix: int) -> np.dtype:
    if bitpix == -32:
        return np.dtype(">f4")
    if bitpix == -64:
        return np.dtype(">f8")
    if bitpix == 32:
        return np.dtype(">i4")
    if bitpix == 16:
        return np.dtype(">i2")
    if bitpix == 8:
        return np.dtype("u1")
    raise ValueError(f"Unsupported BITPIX={bitpix}")


def fast_fetch_brz(coadd_url: str, clean_idx: np.ndarray, n_tot_expected: int):
    """
    Deterministic 4-call HTTP Range FITS reader for DESI coadd files.
    Skips all B/R/Z_RESOLUTION data payloads (~4.67x bandwidth reduction).
    Returns: dict arm -> (wave_1d, flux_2d, ivar_2d, mask_2d), bytes_downloaded, full_file_bytes, http_calls
    """
    bytes_dl = 0
    http_calls = 0
    full_file_bytes = None

    # Call 1: 1.5 MiB head covers PRIMARY, FIBERMAP, EXP_FIBERMAP headers (and usually into B_WAVELENGTH)
    head_end = 1572863
    buf_head, tot_len = http_get_bytes(coadd_url, (0, head_end))
    bytes_dl += len(buf_head)
    http_calls += 1
    if tot_len is not None:
        full_file_bytes = tot_len

    off = 0
    n_tot = n_tot_expected
    # Walk headers until we find B_WAVELENGTH start offset
    while True:
        while off + 5760 > len(buf_head):
            # Edge case for unusually huge FIBERMAP+EXP_FIBERMAP (>1.5 MiB): top up cleanly
            more_start = len(buf_head)
            more, tot2 = http_get_bytes(coadd_url, (more_start, more_start + 524287))
            bytes_dl += len(more)
            http_calls += 1
            if tot2 and not full_file_bytes:
                full_file_bytes = tot2
            buf_head += more
        hinfo = parse_fits_header_from_buf(buf_head, off)
        if hinfo["extname"] == "FIBERMAP" and len(hinfo["dims_fits"]) >= 2:
            n_tot = hinfo["dims_fits"][1]
        if hinfo["extname"] == "B_WAVELENGTH":
            off_next_arm = off
            break
        off = hinfo["end_offset"]
        if off > 15_000_000:
            raise RuntimeError(f"Did not locate B_WAVELENGTH within 15 MB in {coadd_url}")

    arm_lmax = {"B": 2800, "R": 2400, "Z": 2950}
    arms_out = {}

    for arm in ("B", "R", "Z"):
        lmax = arm_lmax[arm]
        # Generous upper bound covering WAVE + FLUX + IVAR + MASK + RESOLUTION header
        est_len = (
            5 * 5760
            + ((8 * lmax + 2879) // 2880) * 2880
            + 3 * (((4 * lmax * n_tot + 2879) // 2880) * 2880)
            + 16384
        )
        req_end = off_next_arm + est_len - 1
        if full_file_bytes is not None:
            req_end = min(req_end, full_file_bytes - 1)
        arm_buf, tot_arm = http_get_bytes(coadd_url, (off_next_arm, req_end))
        bytes_dl += len(arm_buf)
        http_calls += 1
        if tot_arm and not full_file_bytes:
            full_file_bytes = tot_arm

        # Parse sequential HDUs inside arm_buf: {arm}_WAVELENGTH, _FLUX, _IVAR, _MASK, _RESOLUTION
        loc = 0
        expected_names = [f"{arm}_WAVELENGTH", f"{arm}_FLUX", f"{arm}_IVAR", f"{arm}_MASK", f"{arm}_RESOLUTION"]
        parsed_arm = {}
        for exp_name in expected_names:
            # Ensure header + data (for first 4) fits; for RESOLUTION we only need header!
            while True:
                try:
                    if loc + 2880 > len(arm_buf):
                        raise BufferError("need more header bytes")
                    hi = parse_fits_header_from_buf(arm_buf, loc)
                    break
                except BufferError:
                    add_start = off_next_arm + len(arm_buf)
                    add_bytes, _ = http_get_bytes(coadd_url, (add_start, add_start + 65535))
                    bytes_dl += len(add_bytes)
                    http_calls += 1
                    arm_buf += add_bytes
            if hi["extname"] != exp_name:
                raise RuntimeError(f"Expected {exp_name} in {coadd_url}, got {hi['extname']}")
            if exp_name.endswith("_RESOLUTION"):
                # Jump straight past RESOLUTION data payload to the next arm!
                off_next_arm = off_next_arm + hi["end_offset"]
                break
            data_start = loc + hi["hdr_bytes"]
            data_end = data_start + hi["raw_data_bytes"]
            while data_end > len(arm_buf):
                add_start = off_next_arm + len(arm_buf)
                need = data_end - len(arm_buf) + 16384
                add_bytes, _ = http_get_bytes(coadd_url, (add_start, add_start + need - 1))
                bytes_dl += len(add_bytes)
                http_calls += 1
                arm_buf += add_bytes
            dt = _bitpix_to_dtype(hi["bitpix"])
            shape_np = tuple(reversed(hi["dims_fits"]))
            arr = np.frombuffer(arm_buf[data_start:data_end], dtype=dt).reshape(shape_np)
            if hi["bscale"] != 1.0 or hi["bzero"] != 0.0:
                arr = arr.astype(np.float64) * hi["bscale"] + hi["bzero"]
            if exp_name.endswith("_WAVELENGTH"):
                parsed_arm["wave"] = np.asarray(arr, dtype=np.float64).copy()
            elif exp_name.endswith("_FLUX"):
                parsed_arm["flux"] = np.asarray(arr[clean_idx], dtype=np.float32)
            elif exp_name.endswith("_IVAR"):
                parsed_arm["ivar"] = np.asarray(arr[clean_idx], dtype=np.float32)
            elif exp_name.endswith("_MASK"):
                parsed_arm["mask"] = np.asarray(arr[clean_idx], dtype=np.int32)
            loc = hi["end_offset"]

        arms_out[arm] = (
            parsed_arm["wave"],
            parsed_arm["flux"],
            parsed_arm["ivar"],
            parsed_arm["mask"],
        )

    return arms_out, bytes_dl, full_file_bytes or bytes_dl, http_calls


def apply_obs_sky_veto(arms_out: dict, n_clean: int) -> dict:
    """
    Compute observer-frame co-observed sky-coincidence veto per HEALPix pixel + fixed airglow/telluric masks.
    Uses narrow 11-px high-pass residual so broad stellar absorption/TiO bands never self-veto,
    flagging co-observed emission residuals (z_obs >= +4.0) or severe sharp over-subtractions (z_obs <= -6.0)
    simultaneously present in >= max(3, ceil(0.08 * n_clean)) fibers.
    """
    out = {}
    min_coinc = max(3, int(math.ceil(0.08 * n_clean)))
    for arm, (wave, flux, ivar, mask) in arms_out.items():
        fixed_1d = np.zeros(len(wave), dtype=bool)
        for lo, hi in OBS_FIXED_WINDOWS_A:
            fixed_1d |= (wave >= lo) & (wave <= hi)

        valid_obs = (mask == 0) & (ivar > 0) & np.isfinite(flux) & (~fixed_1d[None, :])
        n_w = len(wave)
        z_obs = np.zeros((n_clean, n_w), dtype=np.float32)
        for i in range(n_clean):
            vi = valid_obs[i]
            if np.count_nonzero(vi) < 100:
                continue
            fl = flux[i].astype(np.float64)
            if not np.all(vi):
                fl_fill = np.interp(wave, wave[vi], fl[vi])
            else:
                fl_fill = fl
            cont = median_filter(fl_fill, size=11, mode="nearest")
            resid = fl - cont
            sig = np.where(ivar[i] > 0, 1.0 / np.sqrt(np.maximum(ivar[i], 1e-12)), np.inf)
            mad_floor = max(float(1.4826 * np.median(np.abs(resid[vi]))), 1e-6)
            sig_eff = np.maximum(sig, mad_floor)
            zi = np.zeros(n_w, dtype=np.float32)
            zi[vi] = (resid[vi] / sig_eff[vi]).astype(np.float32)
            z_obs[i] = zi

        coinc_pos = np.sum(z_obs >= 4.0, axis=0) >= min_coinc
        coinc_neg = np.sum(z_obs <= -6.0, axis=0) >= max(min_coinc, int(math.ceil(0.15 * n_clean)))
        coinc_1d = coinc_pos | coinc_neg
        # Dilate coincidence mask by +-1 pixel (+-0.8 A)
        coinc_dil = coinc_1d | np.roll(coinc_1d, 1) | np.roll(coinc_1d, -1)
        coinc_dil[0] = coinc_1d[0] | coinc_1d[1]
        coinc_dil[-1] = coinc_1d[-1] | coinc_1d[-2]

        combined_1d = fixed_1d | coinc_dil
        bad_obs = (~valid_obs) | combined_1d[None, :]
        out[arm] = (bad_obs, fixed_1d, coinc_dil)
    return out


def fetch_and_extract_pixel(pix_rec: dict):
    """Fetch redrock + 4-call coadd for one HEALPix pixel and produce stitched rest-frame spectra."""
    rr_url = pix_rec["redrock_url"]
    coadd_url = pix_rec["coadd_url"]
    try:
        rr_bytes, rr_tot = http_get_bytes(rr_url, None)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {
                "pixel": pix_rec["pixel"],
                "n_tot": 0,
                "n_clean_rr": 0,
                "skipped": True,
                "bytes_dl": 0,
                "coadd_full_bytes": 0,
                "coadd_dl_bytes": 0,
                "http_calls": 1,
                "stars": [],
            }
        raise
    bytes_total = len(rr_bytes)
    http_calls = 1

    with fits.open(io.BytesIO(rr_bytes), memmap=False) as hdul:
        rs = hdul["REDSHIFTS"].data
        fm = hdul["FIBERMAP"].data
        # Ensure aligned row-for-row
        if not np.array_equal(rs["TARGETID"], fm["TARGETID"]):
            idx_map = {int(tid): k for k, tid in enumerate(fm["TARGETID"])}
            fm_idx = np.array([idx_map[int(tid)] for tid in rs["TARGETID"]], dtype=np.int64)
            fm = fm[fm_idx]

        n_tot = len(rs)
        spectype = np.array([str(x).strip().upper() for x in rs["SPECTYPE"]])
        objtype = np.array([str(x).strip().upper() for x in fm["OBJTYPE"]])
        z = np.asarray(rs["Z"], dtype=np.float64)
        zwarn = np.asarray(rs["ZWARN"], dtype=np.int64)
        deltachi2 = np.asarray(rs["DELTACHI2"], dtype=np.float64)
        fibstat = np.asarray(fm["COADD_FIBERSTATUS"], dtype=np.int64)
        nexp = np.asarray(fm["COADD_NUMEXP"], dtype=np.int64)
        plx = np.asarray(fm["PARALLAX"], dtype=np.float64)
        ra = np.asarray(fm["TARGET_RA"], dtype=np.float64)
        dec = np.asarray(fm["TARGET_DEC"], dtype=np.float64)
        gmag = np.asarray(fm["GAIA_PHOT_G_MEAN_MAG"], dtype=np.float64)
        bpmag = np.asarray(fm["GAIA_PHOT_BP_MEAN_MAG"], dtype=np.float64)
        rpmag = np.asarray(fm["GAIA_PHOT_RP_MEAN_MAG"], dtype=np.float64)
        ebv = np.asarray(fm["EBV"], dtype=np.float64)
        tids = np.asarray(rs["TARGETID"], dtype=np.int64)
        subtype = np.array([str(x).strip() for x in rs["SUBTYPE"]])

        clean_mask = (
            (spectype == "STAR")
            & (objtype == "TGT")
            & (zwarn == 0)
            & (fibstat == 0)
            & (nexp >= 3)
            & (deltachi2 >= 40.0)
            & np.isfinite(z)
            & (np.abs(z) <= 0.0020)
            & np.isfinite(plx)
            & (plx > 0.0)
            & np.isfinite(ra)
            & np.isfinite(dec)
        )
        # Strict LMC / SMC exclusion
        for k in np.where(clean_mask)[0]:
            if ang_sep_deg(ra[k], dec[k], 80.894, -69.756) < 9.0 or ang_sep_deg(ra[k], dec[k], 13.158, -72.800) < 5.0:
                clean_mask[k] = False

        clean_idx = np.where(clean_mask)[0]

    if len(clean_idx) < 15:
        return {
            "pixel": pix_rec["pixel"],
            "n_tot": int(n_tot),
            "n_clean_rr": int(len(clean_idx)),
            "skipped": True,
            "bytes_dl": bytes_total,
            "coadd_full_bytes": 0,
            "coadd_dl_bytes": 0,
            "http_calls": http_calls,
            "stars": [],
        }

    try:
        arms_out, coadd_dl, coadd_full, calls_coadd = fast_fetch_brz(coadd_url, clean_idx, n_tot)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {
                "pixel": pix_rec["pixel"],
                "n_tot": int(n_tot),
                "n_clean_rr": int(len(clean_idx)),
                "skipped": True,
                "bytes_dl": bytes_total,
                "coadd_full_bytes": 0,
                "coadd_dl_bytes": 0,
                "http_calls": http_calls,
                "stars": [],
            }
        raise
    bytes_total += coadd_dl
    http_calls += calls_coadd

    # Dilate DESI MASK!=0 and IVAR<=0 by +-3 pixels to suppress unmasked CR neighbor halos
    for arm_k in ("B", "R", "Z"):
        w_a, fl_a, iv_a, mk_a = arms_out[arm_k]
        bad_a = (mk_a != 0) | (iv_a <= 0)
        dil_a = bad_a.copy()
        for sh in (-3, -2, -1, 1, 2, 3):
            dil_a |= np.roll(bad_a, sh, axis=1)
        dil_a[:, :3] |= bad_a[:, :3]
        dil_a[:, -3:] |= bad_a[:, -3:]
        arms_out[arm_k] = (w_a, fl_a, iv_a, np.where(dil_a, 1, 0).astype(np.int32))

    n_clean = len(clean_idx)
    sky_veto = apply_obs_sky_veto(arms_out, n_clean)

    # Assemble per-star rest-frame spectra on LAM_GRID (3650..9750 A, 0.8 A step)
    stars = []
    coinc_fracs = [float(np.mean(sky_veto[a][2])) for a in ("B", "R", "Z")]
    for pos, k in enumerate(clean_idx):
        zi = float(z[k])
        inv_zp1 = 1.0 / (1.0 + zi)
        sum_w = np.zeros(N_PIX, dtype=np.float64)
        sum_wf = np.zeros(N_PIX, dtype=np.float64)
        arm_med_snr = {}

        for arm in ("B", "R", "Z"):
            wave_obs, flux_a, ivar_a, _ = arms_out[arm]
            bad_obs = sky_veto[arm][0][pos]
            good_obs = (~bad_obs) & (ivar_a[pos] > 0) & np.isfinite(flux_a[pos])
            if np.count_nonzero(good_obs) < 100:
                arm_med_snr[arm] = 0.0
                continue
            snr_vals = flux_a[pos][good_obs] * np.sqrt(ivar_a[pos][good_obs])
            arm_med_snr[arm] = float(np.median(np.abs(snr_vals)))

            lam_rest = wave_obs * inv_zp1
            fl_g = np.where(good_obs, flux_a[pos].astype(np.float64), 0.0)
            iv_g = np.where(good_obs, ivar_a[pos].astype(np.float64), 0.0)
            g_num = good_obs.astype(np.float64)

            in_grid = (LAM_GRID >= lam_rest[0]) & (LAM_GRID <= lam_rest[-1])
            g_interp = np.interp(LAM_GRID, lam_rest, g_num, left=0.0, right=0.0)
            fl_interp = np.interp(LAM_GRID, lam_rest, fl_g, left=0.0, right=0.0)
            iv_interp = np.interp(LAM_GRID, lam_rest, iv_g, left=0.0, right=0.0)

            ok = in_grid & (g_interp > 0.85) & (iv_interp > 0.0)
            sum_wf[ok] += fl_interp[ok] * iv_interp[ok]
            sum_w[ok] += iv_interp[ok]

        valid = sum_w > 0
        n_valid = int(np.count_nonzero(valid))
        if n_valid < 5500:  # >=72% valid after telluric/sky/splice masking
            continue
        if arm_med_snr.get("B", 0.0) < 2.0 or arm_med_snr.get("R", 0.0) < 8.0 or arm_med_snr.get("Z", 0.0) < 8.0:
            continue

        flux_stitched = np.zeros(N_PIX, dtype=np.float64)
        flux_stitched[valid] = sum_wf[valid] / sum_w[valid]
        snr_all = flux_stitched[valid] * np.sqrt(sum_w[valid])
        med_snr_all = float(np.median(snr_all))
        if med_snr_all < 8.0:
            continue

        # Smooth pseudo-continuum across filled spectrum
        fl_fill = np.interp(LAM_GRID, LAM_GRID[valid], flux_stitched[valid])
        cont = median_filter(fl_fill, size=101, mode="nearest")
        if np.median(cont) <= 0.0:
            continue
        cont_safe = np.maximum(cont, 1e-4 * np.median(cont[cont > 0]))
        y_norm = np.zeros(N_PIX, dtype=np.float32)
        sigma_norm = np.full(N_PIX, 1.0, dtype=np.float32)
        y_norm[valid] = np.clip((flux_stitched[valid] / cont_safe[valid]) - 1.0, -0.95, 50.0).astype(np.float32)
        sigma_norm[valid] = (1.0 / (np.sqrt(sum_w[valid]) * cont_safe[valid])).astype(np.float32)

        # R-band continuum flux [1e-17 erg s^-1 cm^-2 A^-1] around 6000-7000 A for 650 nm laser power calibration
        r_win = valid & (LAM_GRID >= 6000.0) & (LAM_GRID <= 7000.0)
        f_cont_r = float(np.median(cont_safe[r_win])) if np.any(r_win) else float(np.median(cont_safe))

        stars.append({
            "targetid": int(tids[k]),
            "healpix": int(pix_rec["pixel"]),
            "coadd_numexp": int(nexp[k]),
            "ra": float(ra[k]),
            "dec": float(dec[k]),
            "z": zi,
            "deltachi2": float(deltachi2[k]),
            "parallax_mas": float(plx[k]),
            "dist_pc": float(1000.0 / plx[k]),
            "g_mag": float(gmag[k]) if np.isfinite(gmag[k]) else float("nan"),
            "bp_rp": float(bpmag[k] - rpmag[k]) if np.isfinite(bpmag[k]) and np.isfinite(rpmag[k]) else float("nan"),
            "ebv": float(ebv[k]) if np.isfinite(ebv[k]) else 0.0,
            "subtype": subtype[k],
            "med_snr_b": arm_med_snr.get("B", 0.0),
            "med_snr_r": arm_med_snr.get("R", 0.0),
            "med_snr_z": arm_med_snr.get("Z", 0.0),
            "med_snr_all": med_snr_all,
            "n_valid_px": n_valid,
            "f_cont_r": f_cont_r,
            "y_norm": y_norm,
            "sigma_norm": sigma_norm,
            "valid_mask": valid,
        })

    return {
        "pixel": pix_rec["pixel"],
        "n_tot": int(n_tot),
        "n_clean_rr": int(n_clean),
        "n_kept": len(stars),
        "skipped": False,
        "bytes_dl": bytes_total,
        "coadd_full_bytes": int(coadd_full),
        "coadd_dl_bytes": int(coadd_dl),
        "http_calls": http_calls,
        "sky_coinc_mean_frac": float(np.mean(coinc_fracs)),
        "stars": stars,
    }


def score_d2_comb(z_mf_row: np.ndarray, valid_d2_row: np.ndarray):
    """
    Unbiased zero-mean Hough-phase optical comb detector across B/R/Z arms (10-50 THz step 0.25 THz).
    Evaluates exact predicted single pixels without positive-only selection bias.
    Returns: (best_comb_z, best_df_thz, best_phi, n_teeth_3p5, second_tooth_z, n_arms)
    """
    z_clean = np.where(valid_d2_row, np.clip(z_mf_row, -GATES["D2_single_clip_z"], GATES["D2_single_clip_z"]), 0.0)
    cand_idx = np.where(valid_d2_row & (z_clean > 1.5))[0]
    if len(cand_idx) < 4:
        return 0.0, 0.0, 0.0, 0, 0.0, 0

    nu_cand = NU_GRID_THZ[cand_idx]
    z_cand = z_clean[cand_idx]
    n_bins = 64
    df_grid = np.arange(GATES["D2_df_thz"][0], GATES["D2_df_thz"][1] + 1e-9, GATES["D2_df_thz"][2])
    span_thz = float(NU_GRID_THZ[0] - NU_GRID_THZ[-1])

    # Collect top 5 candidate (score, df, phi_bin) from Hough fold
    top_cands = []
    for df in df_grid:
        phases = (nu_cand % df) / df * n_bins
        b0 = phases.astype(np.int32) % n_bins
        hist = np.bincount(b0, weights=z_cand, minlength=n_bins).astype(np.float32)
        h_smooth = hist + np.roll(hist, 1) + np.roll(hist, -1)
        n_exp = max(4.0, span_thz / df * 0.72)
        bmax = int(np.argmax(h_smooth))
        sc = float(h_smooth[bmax] / math.sqrt(n_exp))
        top_cands.append((sc, float(df), bmax))

    top_cands.sort(key=lambda x: -x[0])
    top_cands = top_cands[:5]

    nu_asc = -NU_GRID_THZ  # ascending for searchsorted
    nu_min = float(NU_GRID_THZ[-1])
    nu_max = float(NU_GRID_THZ[0])

    best_out = (-999.0, 0.0, 0.0, 0, 0.0, 0)
    for _, df, pb in top_cands:
        base_phi = (pb + 0.5) / n_bins
        for delta in (-0.25 / n_bins, 0.0, 0.25 / n_bins):
            phi0 = (base_phi + delta) % 1.0
            k_min = int(math.ceil(nu_min / df - phi0))
            k_max = int(math.floor(nu_max / df - phi0))
            if k_max - k_min + 1 < 4:
                continue
            ks = np.arange(k_min, k_max + 1, dtype=np.float64)
            nu_teeth = (phi0 + ks) * df
            # Single nearest pixel per predicted tooth (unbiased zero-mean sampling)
            idx_hi = np.clip(np.searchsorted(nu_asc, -nu_teeth), 0, N_PIX - 1)
            idx_lo = np.clip(idx_hi - 1, 0, N_PIX - 1)
            choose_lo = np.abs(NU_GRID_THZ[idx_lo] - nu_teeth) < np.abs(NU_GRID_THZ[idx_hi] - nu_teeth)
            p_teeth = np.unique(np.where(choose_lo, idx_lo, idx_hi))
            p_valid = p_teeth[valid_d2_row[p_teeth]]
            if len(p_valid) < 4:
                continue
            vals = z_clean[p_valid]
            comb_z = float(np.sum(vals) / math.sqrt(len(vals)))
            n_teeth_3p5 = int(np.sum(vals >= 3.5))
            vals_sorted = np.sort(vals)[::-1]
            sec_tooth = float(vals_sorted[1]) if len(vals_sorted) >= 2 else 0.0
            arms_hit = 0
            sig_p = p_valid[vals >= 3.5]
            if len(sig_p) > 0:
                if np.any(ARM_MASK_B[sig_p]):
                    arms_hit += 1
                if np.any(ARM_MASK_R[sig_p]):
                    arms_hit += 1
                if np.any(ARM_MASK_Z[sig_p]):
                    arms_hit += 1
            if comb_z > best_out[0]:
                best_out = (comb_z, df, phi0, n_teeth_3p5, sec_tooth, arms_hit)

    if best_out[0] < -900.0:
        return 0.0, 0.0, 0.0, 0, 0.0, 0
    return best_out


def run_block_manifold_and_score(block_stars: list[dict], block_id: int, run_bench: bool = False, rng: np.random.Generator | None = None):
    """Run exact 16-mode Gram SVD + cKDTree k=25 twin residual + D1/D2/D3 scoring on a block."""
    n = len(block_stars)
    X = np.empty((n, N_PIX), dtype=np.float32)
    S = np.empty((n, N_PIX), dtype=np.float32)
    V = np.empty((n, N_PIX), dtype=bool)
    for i, st in enumerate(block_stars):
        X[i] = np.where(st["valid_mask"], np.clip(st["y_norm"], -0.8, 0.8), 0.0)
        S[i] = st["sigma_norm"]
        V[i] = st["valid_mask"]

    # Exact 16-mode Gram SVD
    mu = X.mean(axis=0, dtype=np.float64)
    Xc = (X.astype(np.float64) - mu[None, :])
    G = Xc @ Xc.T  # (n, n)
    eigvals, eigvecs = np.linalg.eigh(G)
    k_eff = min(SVD_MODES, n - 1)
    top_vals = np.maximum(eigvals[-k_eff:][::-1], 0.0)
    top_vecs = eigvecs[:, -k_eff:][:, ::-1]
    coords = top_vecs * np.sqrt(top_vals)[None, :]

    tree = cKDTree(coords)
    k_q = min(KNN_TWINS + 1, n)
    _, nbr_all = tree.query(coords, k=k_q)
    nbrs = nbr_all[:, 1:]  # leave-one-out twins

    # Matched filter variance & residual in chunks of 250 stars
    rows_out = []
    # Keep intermediate arrays for optional injection benchmark reuse
    twin_med_all = np.empty((n, N_PIX), dtype=np.float32)
    twin_mad_all = np.empty((n, N_PIX), dtype=np.float32)

    chunk = 250
    for start in range(0, n, chunk):
        end = min(n, start + chunk)
        nb = nbrs[start:end]  # (b, k_twins)
        tw_spec = X[nb]       # (b, k_twins, N_PIX)
        tw_med = np.median(tw_spec, axis=1)
        tw_mad = 1.4826 * np.median(np.abs(tw_spec - tw_med[:, None, :]), axis=1)
        twin_med_all[start:end] = tw_med
        twin_mad_all[start:end] = tw_mad

    # Score every star cleanly
    sigma_floor = np.float32(0.005)
    valid_d1_mask = ~REST_MASK_D1
    valid_d3_mask = ~REST_MASK_D3
    # For D2 comb allow all unmasked except H_alpha core / Ca II IRT / [O II] / [O III] + edges (already in REST_MASK_D1)

    for i in range(n):
        st = block_stars[i]
        vi = V[i]
        res = np.where(vi, st["y_norm"] - twin_med_all[i], 0.0).astype(np.float32)
        sig_tot = np.sqrt(S[i] ** 2 + twin_mad_all[i] ** 2 + sigma_floor ** 2).astype(np.float32)
        # Matched filter via convolution (mode='same')
        num = np.convolve(np.where(vi, res, 0.0), LSF_KERN, mode="same")
        den_v = np.convolve(np.where(vi, sig_tot ** 2, 1.0), LSF_KERN2, mode="same")
        z_mf = (num / np.sqrt(np.maximum(den_v, 1e-12))).astype(np.float32)

        # Require ALL 7 kernel pixels valid (zero mask-edge discontinuities)
        v_cnt = np.convolve(vi.astype(np.float32), np.ones(7, dtype=np.float32), mode="same") >= 6.99

        # D1: Laser emission
        m1 = v_cnt & valid_d1_mask & vi
        if np.any(m1):
            z1_arr = np.where(m1, z_mf, -1e9)
            p1 = int(np.argmax(z1_arr))
            z_d1 = float(z_mf[p1])
            lam_d1 = float(LAM_GRID[p1])
            ex_d1 = float(res[p1])
            ts_d1 = float(res[p1] / max(float(twin_mad_all[i, p1]), 1e-4))
            core = res[max(0, p1 - 1) : min(N_PIX, p1 + 2)]
            w_l = res[max(0, p1 - 6) : max(0, p1 - 3)]
            w_r = res[min(N_PIX, p1 + 4) : min(N_PIX, p1 + 7)]
            wings = np.concatenate([w_l, w_r]) if (len(w_l) + len(w_r)) > 0 else np.array([0.0], dtype=np.float32)
            wing_z_l = z_mf[max(0, p1 - 6) : max(0, p1 - 3)]
            wing_z_r = z_mf[min(N_PIX, p1 + 4) : min(N_PIX, p1 + 7)]
            wings_z = np.concatenate([wing_z_l, wing_z_r]) if (len(wing_z_l) + len(wing_z_r)) > 0 else np.array([0.0], dtype=np.float32)
            c2w_d1 = float(np.mean(core) / max(float(np.mean(np.abs(wings))), 0.005))
            wing_z_frac = float(np.mean(wings_z) / max(z_d1, 1e-6))
        else:
            z_d1, lam_d1, ex_d1, ts_d1, c2w_d1, wing_z_frac = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

        d1_pass = (
            z_d1 >= GATES["D1_z_min"]
            and ts_d1 >= GATES["D1_twin_spread_min"]
            and ex_d1 >= GATES["D1_excess_min"]
            and c2w_d1 >= GATES["D1_core_to_wing_min"]
            and wing_z_frac < GATES["D1_wing_z_frac_max"]
        )

        # D2: Optical comb
        comb_z, df_best, phi_best, n_teeth, sec_tooth, n_arms = score_d2_comb(z_mf, m1)
        d2_pass = (
            comb_z >= GATES["D2_comb_z_min"]
            and n_teeth >= GATES["D2_min_teeth_ge_3p5"]
            and sec_tooth >= GATES["D2_second_tooth_min"]
            and n_arms >= GATES["D2_min_arms"]
        )

        # D3: Sharp absorption
        m3 = v_cnt & valid_d3_mask & vi
        if np.any(m3):
            z3_arr = np.where(m3, z_mf, 1e9)
            p3 = int(np.argmin(z3_arr))
            z_d3 = float(z_mf[p3])
            lam_d3 = float(LAM_GRID[p3])
            dep_d3 = float(-res[p3])
            ts_d3 = float(res[p3] / max(float(twin_mad_all[i, p3]), 1e-4))
        else:
            z_d3, lam_d3, dep_d3, ts_d3 = 0.0, 0.0, 0.0, 0.0

        d3_pass = (
            z_d3 <= GATES["D3_z_max"]
            and ts_d3 <= GATES["D3_twin_spread_max"]
            and dep_d3 >= GATES["D3_depth_min"]
        )

        # Compute min detectable 10m beamed laser power at 650 nm for this star:
        p650 = np.argmin(np.abs(LAM_GRID - 6500.0))
        sig_650 = float(sig_tot[p650])
        min_frac_peak = max(GATES["D1_excess_min"], GATES["D1_z_min"] * sig_650 / 1.8)
        ew_min_A = min_frac_peak * (LSF_SIGMA_PX * LAM_STEP * math.sqrt(2.0 * math.pi))
        f_laser_cgs = (st["f_cont_r"] * 1e-17) * ew_min_A
        d_cm = st["dist_pc"] * 3.085677581e18
        theta_rad = 1.22 * 650e-9 / 10.0
        omega_beam = math.pi * (0.5 * theta_rad) ** 2
        p_tx_watts = (f_laser_cgs * 1e-3) * (d_cm * 1e-2) ** 2 * omega_beam
        p_tx_kw = p_tx_watts / 1e3

        rows_out.append({
            "targetid": st["targetid"],
            "healpix": st["healpix"],
            "coadd_numexp": st["coadd_numexp"],
            "block_id": block_id,
            "ra": round(st["ra"], 6),
            "dec": round(st["dec"], 6),
            "z": round(st["z"], 7),
            "parallax_mas": round(st["parallax_mas"], 4),
            "dist_pc": round(st["dist_pc"], 2),
            "g_mag": round(st["g_mag"], 3) if math.isfinite(st["g_mag"]) else "",
            "bp_rp": round(st["bp_rp"], 3) if math.isfinite(st["bp_rp"]) else "",
            "subtype": st["subtype"],
            "med_snr_b": round(st["med_snr_b"], 2),
            "med_snr_r": round(st["med_snr_r"], 2),
            "med_snr_z": round(st["med_snr_z"], 2),
            "med_snr_all": round(st["med_snr_all"], 2),
            "n_valid_px": st["n_valid_px"],
            "f_cont_r_e17": round(st["f_cont_r"], 3),
            "p_tx_min_kw": round(p_tx_kw, 4),
            "d1_z": round(z_d1, 3),
            "d1_lam_a": round(lam_d1, 2),
            "d1_excess": round(ex_d1, 4),
            "d1_twin_z": round(ts_d1, 3),
            "d1_c2w": round(c2w_d1, 3),
            "d1_pass": int(d1_pass),
            "d2_comb_z": round(comb_z, 3),
            "d2_df_thz": round(df_best, 3),
            "d2_teeth_3p5": int(n_teeth),
            "d2_sec_tooth": round(sec_tooth, 3),
            "d2_n_arms": int(n_arms),
            "d2_pass": int(d2_pass),
            "d3_z": round(z_d3, 3),
            "d3_lam_a": round(lam_d3, 2),
            "d3_depth": round(dep_d3, 4),
            "d3_twin_z": round(ts_d3, 3),
            "d3_pass": int(d3_pass),
            "any_pass": int(d1_pass or d2_pass or d3_pass),
            "_local_idx": i,
        })

    # Optional real-data injection benchmark inside this block (300 trials/block -> 1500 total)
    bench_rows = []
    if run_bench and rng is not None:
        n_per_chan = BENCHMARK_TRIALS // (2 * NUM_BLOCKS)  # 150 D1 + 150 D2 per block = 300/block
        pick_indices = rng.choice(n, size=n_per_chan * 2, replace=(n < n_per_chan * 2))
        d1_amps = np.array([0.08, 0.12, 0.18, 0.28, 0.45, 0.70], dtype=np.float32)
        d2_amps = np.array([0.06, 0.10, 0.16, 0.25, 0.40], dtype=np.float32)

        for t_idx in range(n_per_chan):
            # --- D1 Laser Injection into real star residual + real sig_tot ---
            si = int(pick_indices[t_idx])
            st = block_stars[si]
            vi = V[si]
            m1 = (np.convolve(vi.astype(np.float32), np.ones(7, dtype=np.float32), mode="same") >= 6.99) & (~REST_MASK_D1) & vi
            valid_pos = np.where(m1)[0]
            if len(valid_pos) == 0:
                continue
            p_inj = int(rng.choice(valid_pos))
            amp = float(d1_amps[t_idx % len(d1_amps)])
            prof = amp * np.exp(-0.5 * ((np.arange(N_PIX) - p_inj) / LSF_SIGMA_PX) ** 2).astype(np.float32)

            res_inj = np.where(vi, (st["y_norm"] + prof) - twin_med_all[si], 0.0).astype(np.float32)
            sig_tot = np.sqrt(S[si] ** 2 + twin_mad_all[si] ** 2 + sigma_floor ** 2).astype(np.float32)
            num = np.convolve(np.where(vi, res_inj, 0.0), LSF_KERN, mode="same")
            den_v = np.convolve(np.where(vi, sig_tot ** 2, 1.0), LSF_KERN2, mode="same")
            z_mf_i = (num / np.sqrt(np.maximum(den_v, 1e-12))).astype(np.float32)

            p1 = int(np.argmax(np.where(m1, z_mf_i, -1e9)))
            z1 = float(z_mf_i[p1])
            ex1 = float(res_inj[p1])
            ts1 = float(res_inj[p1] / max(float(twin_mad_all[si, p1]), 1e-4))
            core = res_inj[max(0, p1 - 1) : min(N_PIX, p1 + 2)]
            w_l = res_inj[max(0, p1 - 6) : max(0, p1 - 3)]
            w_r = res_inj[min(N_PIX, p1 + 4) : min(N_PIX, p1 + 7)]
            wings = np.concatenate([w_l, w_r]) if (len(w_l) + len(w_r)) > 0 else np.array([0.0], dtype=np.float32)
            wz = np.concatenate([z_mf_i[max(0, p1 - 6) : max(0, p1 - 3)], z_mf_i[min(N_PIX, p1 + 4) : min(N_PIX, p1 + 7)]])
            c2w1 = float(np.mean(core) / max(float(np.mean(np.abs(wings))), 0.005))
            wzf = float(np.mean(wz) / max(z1, 1e-6)) if len(wz) > 0 else 0.0
            det1 = (
                z1 >= GATES["D1_z_min"]
                and ts1 >= GATES["D1_twin_spread_min"]
                and ex1 >= GATES["D1_excess_min"]
                and c2w1 >= GATES["D1_core_to_wing_min"]
                and wzf < GATES["D1_wing_z_frac_max"]
                and abs(p1 - p_inj) <= 2
            )
            inj_snr = float(amp / max(float(sig_tot[p_inj]), 1e-4) * math.sqrt(np.sum(np.exp(-((np.arange(-3, 4)) / LSF_SIGMA_PX) ** 2))))
            bench_rows.append({
                "block_id": block_id,
                "channel": "D1_LASER",
                "targetid": st["targetid"],
                "amp": round(amp, 4),
                "inj_snr": round(inj_snr, 2),
                "recovered_z": round(z1, 3),
                "detected": int(det1),
                "lam_inj_a": round(float(LAM_GRID[p_inj]), 2),
            })

            # --- D2 Optical Comb Injection across B+R+Z ---
            sj = int(pick_indices[n_per_chan + t_idx])
            st2 = block_stars[sj]
            vi2 = V[sj]
            m2 = (np.convolve(vi2.astype(np.float32), np.ones(7, dtype=np.float32), mode="same") >= 6.99) & (~REST_MASK_D1) & vi2
            df_inj = float(rng.uniform(12.0, 45.0))
            nu0_inj = float(rng.uniform(0.0, df_inj))
            amp2 = float(d2_amps[t_idx % len(d2_amps)])
            comb_prof = np.zeros(N_PIX, dtype=np.float32)
            k_min = int(math.ceil((NU_GRID_THZ[-1] - nu0_inj) / df_inj))
            k_max = int(math.floor((NU_GRID_THZ[0] - nu0_inj) / df_inj))
            for kt in range(k_min, k_max + 1):
                nu_t = nu0_inj + kt * df_inj
                pt = int(np.argmin(np.abs(NU_GRID_THZ - nu_t)))
                if m2[pt]:
                    comb_prof += amp2 * np.exp(-0.5 * ((np.arange(N_PIX) - pt) / LSF_SIGMA_PX) ** 2).astype(np.float32)

            res2 = np.where(vi2, (st2["y_norm"] + comb_prof) - twin_med_all[sj], 0.0).astype(np.float32)
            sig2 = np.sqrt(S[sj] ** 2 + twin_mad_all[sj] ** 2 + sigma_floor ** 2).astype(np.float32)
            num2 = np.convolve(np.where(vi2, res2, 0.0), LSF_KERN, mode="same")
            den2 = np.convolve(np.where(vi2, sig2 ** 2, 1.0), LSF_KERN2, mode="same")
            z_mf2 = (num2 / np.sqrt(np.maximum(den2, 1e-12))).astype(np.float32)
            cz2, _, _, nt2, sec2, na2 = score_d2_comb(z_mf2, m2)
            det2 = (
                cz2 >= GATES["D2_comb_z_min"]
                and nt2 >= GATES["D2_min_teeth_ge_3p5"]
                and sec2 >= GATES["D2_second_tooth_min"]
                and na2 >= GATES["D2_min_arms"]
            )
            bench_rows.append({
                "block_id": block_id,
                "channel": "D2_COMB",
                "targetid": st2["targetid"],
                "amp": round(amp2, 4),
                "inj_snr": round(float(amp2 / max(float(np.median(sig2[vi2])), 1e-4)), 2),
                "recovered_z": round(cz2, 3),
                "detected": int(det2),
                "lam_inj_a": round(df_inj, 2),  # df in THz stored here
            })

    return rows_out, bench_rows, twin_med_all, twin_mad_all


def seal_locks() -> None:
    """Seal pre-acquisition METHOD_LOCK.json and IMPLEMENTATION_LOCK.json identically."""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()
    method_lock = {
        "campaign": "SPOR_N18_25K_DESI_DR1_FULL_OPTICAL_360_980NM_LASER_AND_COMB",
        "locked_utc": ts,
        "survey": "DESI DR1 (iron) main/backup all-sky Milky Way stellar program",
        "target_stars": TARGET_STARS,
        "block_stars": BLOCK_STARS,
        "num_blocks": NUM_BLOCKS,
        "strictly_milky_way": True,
        "lmc_exclusion": {"ra": 80.894, "dec": -69.756, "radius_deg": 9.0},
        "smc_exclusion": {"ra": 13.158, "dec": -72.800, "radius_deg": 5.0},
        "wavelength_grid_vacuum_a": [LAM_START, LAM_END, LAM_STEP],
        "n_grid_pixels": N_PIX,
        "arms": {"B": [3650.0, 5755.0], "R": [5805.0, 7515.0], "Z": [7710.0, 9750.0]},
        "http_range_4call_skip_resolution": True,
        "observer_frame_sky_coincidence_veto": {
            "min_pixel_clean_stars": 15,
            "coincidence_pos_frac_min": 0.08,
            "coincidence_neg_frac_min": 0.15,
            "coincidence_count_min": 3,
            "z_obs_pos_thresh": 4.0,
            "z_obs_neg_thresh": -6.0,
            "highpass_median_px": 11,
            "dilation_px": 1,
            "mask_dilation_px": 3,
        },
        "hygiene": {
            "spectype": "STAR",
            "objtype": "TGT",
            "zwarn": 0,
            "coadd_fiberstatus": 0,
            "min_coadd_numexp": 3,
            "min_deltachi2": 40.0,
            "max_abs_z": 0.0020,
            "min_parallax_mas": 0.0,
            "min_valid_px": 5500,
            "min_med_snr_b": 2.0,
            "min_med_snr_r": 8.0,
            "min_med_snr_z": 8.0,
            "min_med_snr_all": 8.0,
        },
        "manifold": {
            "svd_modes": SVD_MODES,
            "knn_twins": KNN_TWINS,
            "continuum_median_px": 101,
            "lsf_sigma_px": LSF_SIGMA_PX,
            "kernel_all_valid_px": 7,
            "sigma_floor": 0.005,
        },
        "channels": GATES,
        "benchmark_trials": BENCHMARK_TRIALS,
    }
    with open(METHOD_LOCK_PATH, "w", encoding="utf-8") as f:
        json.dump(method_lock, f, indent=2)

    impl_lock = {
        "pre_acquisition_blind_lock": True,
        "sealed_utc": ts,
        "analyzer_path": os.path.abspath(__file__),
        "analyzer_sha256": sha256_file(os.path.abspath(__file__)),
        "method_lock_sha256": sha256_file(METHOD_LOCK_PATH),
        "healpix_catalog_sha256": sha256_file(CATALOG_PATH),
    }
    with open(IMPL_LOCK_PATH, "w", encoding="utf-8") as f:
        json.dump(impl_lock, f, indent=2)
    print(f"Sealed locks at {ts}\n  analyzer_sha256={impl_lock['analyzer_sha256']}")


def verify_locks() -> None:
    """Assert blind locks exist and SHA-256 matches unmodified analyzer, method lock, and catalog."""
    with open(IMPL_LOCK_PATH, "r", encoding="utf-8") as f:
        impl = json.load(f)
    with open(METHOD_LOCK_PATH, "r", encoding="utf-8") as f:
        meth = json.load(f)
    assert impl["sealed_utc"] == meth["locked_utc"], "Lock timestamp mismatch!"
    assert impl["analyzer_sha256"] == sha256_file(os.path.abspath(__file__)), "Analyzer modified after lock!"
    assert impl["method_lock_sha256"] == sha256_file(METHOD_LOCK_PATH), "METHOD_LOCK modified!"
    assert impl["healpix_catalog_sha256"] == sha256_file(CATALOG_PATH), "Catalog modified!"


def run_dry_run(pixel_id: int = 5015) -> None:
    """1-pixel dry run verifying 4-call HTTP Range, sky veto, twin scoring, and 0 bugs."""
    t0 = time.time()
    pix_str = str(pixel_id)
    grp = pix_str[:-2] if len(pix_str) > 2 else "0"
    base = "https://data.desi.lbl.gov/public/dr1/spectro/redux/iron/healpix/main/backup"
    rec = {
        "group": grp,
        "pixel": pixel_id,
        "redrock_url": f"{base}/{grp}/{pix_str}/redrock-main-backup-{pix_str}.fits",
        "coadd_url": f"{base}/{grp}/{pix_str}/coadd-main-backup-{pix_str}.fits",
    }
    res = fetch_and_extract_pixel(rec)
    stars = res["stars"]
    print(
        f"Dry-run pixel {pixel_id}: n_tot={res['n_tot']}, clean_rr={res['n_clean_rr']}, "
        f"kept={res['n_kept']}, coadd_dl={res['coadd_dl_bytes']/1e6:.2f}MB / "
        f"full={res['coadd_full_bytes']/1e6:.2f}MB "
        f"({res['coadd_full_bytes']/max(res['coadd_dl_bytes'],1):.2f}x savings), "
        f"http_calls={res['http_calls']}, sky_coinc={res['sky_coinc_mean_frac']*100:.2f}%"
    )
    rows, bench, _, _ = run_block_manifold_and_score(stars, 0, run_bench=False)
    d1_max = max(r["d1_z"] for r in rows)
    d2_max = max(r["d2_comb_z"] for r in rows)
    d3_min = min(r["d3_z"] for r in rows)
    n_trig = sum(r["any_pass"] for r in rows)
    dry_summary = {
        "pixel": pixel_id,
        "n_tot": res["n_tot"],
        "n_clean_rr": res["n_clean_rr"],
        "n_kept": res["n_kept"],
        "coadd_dl_bytes": res["coadd_dl_bytes"],
        "coadd_full_bytes": res["coadd_full_bytes"],
        "range_savings_factor": round(res["coadd_full_bytes"] / max(res["coadd_dl_bytes"], 1), 3),
        "sky_coinc_mean_frac": round(res["sky_coinc_mean_frac"], 5),
        "d1_z_max": d1_max,
        "d2_comb_z_max": d2_max,
        "d3_z_min": d3_min,
        "n_triggers": n_trig,
        "elapsed_sec": round(time.time() - t0, 2),
        "top_5_d1": sorted(rows, key=lambda r: -r["d1_z"])[:5],
    }
    for r in dry_summary["top_5_d1"]:
        r.pop("_local_idx", None)
    dry_path = os.path.join(RESULTS_DIR, f"N18_DRY_RUN_{pixel_id}.json")
    with open(dry_path, "w", encoding="utf-8") as f:
        json.dump(dry_summary, f, indent=2)
    print(f"Dry-run scoring complete in {dry_summary['elapsed_sec']}s: d1_max={d1_max:.2f}, d2_max={d2_max:.2f}, d3_min={d3_min:.2f}, triggers={n_trig}")
    print(f"Saved dry-run report to {dry_path}")


def run_production() -> None:
    verify_locks()
    t0 = time.time()
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        cat = json.load(f)
    pixels = cat["pixels"]

    # Stream DESI pixels politely (max_workers=3) until we reach TARGET_STARS clean stars
    collected_stars: list[dict] = []
    seen_targetids: set[int] = set()
    total_raw_pixels = 0
    total_bytes_dl = 0
    total_coadd_dl = 0
    total_coadd_full = 0
    total_http_calls = 0
    pixels_processed = 0
    pixels_skipped = 0
    sky_coinc_fracs = []

    print(f"Starting Spor N18 streaming acquisition: target={TARGET_STARS} stars across DESI DR1 main/backup...")
    idx_cursor = 0
    batch_sz = 6  # 2 workers x 3 items per round for tight overshoot & rate-limit control
    http_errors = 0
    while len(collected_stars) < TARGET_STARS and idx_cursor < len(pixels):
        batch = pixels[idx_cursor : idx_cursor + batch_sz]
        idx_cursor += len(batch)
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futs = {ex.submit(fetch_and_extract_pixel, p): p for p in batch}
            for fut in concurrent.futures.as_completed(futs):
                pix_meta = futs[fut]
                try:
                    res = fut.result()
                except Exception as exc:
                    pixels_processed += 1
                    pixels_skipped += 1
                    http_errors += 1
                    print(f"  WARN: skipping pixel {pix_meta['pixel']} after exhausted retries: {exc}")
                    if http_errors > 25:
                        raise RuntimeError(f"Exceeded 25 unexpected pixel HTTP errors ({http_errors})")
                    continue
                pixels_processed += 1
                total_bytes_dl += res["bytes_dl"]
                total_coadd_dl += res["coadd_dl_bytes"]
                total_coadd_full += res["coadd_full_bytes"]
                total_http_calls += res["http_calls"]
                if res["skipped"]:
                    pixels_skipped += 1
                    continue
                sky_coinc_fracs.append(res["sky_coinc_mean_frac"])
                for st in res["stars"]:
                    tid = st["targetid"]
                    if tid in seen_targetids:
                        continue
                    seen_targetids.add(tid)
                    total_raw_pixels += st["n_valid_px"]
                    collected_stars.append(st)

        if pixels_processed % 18 == 0 or len(collected_stars) >= TARGET_STARS:
            sav = total_coadd_full / max(total_coadd_dl, 1)
            print(
                f"  progress: pixels={pixels_processed}/{len(pixels)} (skip={pixels_skipped}), "
                f"clean_stars={len(collected_stars)}/{TARGET_STARS}, "
                f"coadd_dl={total_coadd_dl/1e9:.3f}GB / full={total_coadd_full/1e9:.3f}GB ({sav:.2f}x), "
                f"elapsed={time.time()-t0:.1f}s"
            )

    if len(collected_stars) < TARGET_STARS:
        raise RuntimeError(f"Only collected {len(collected_stars)} < {TARGET_STARS} clean Milky Way stars!")

    # Trim strictly to 25,000 stars in stable all-sky interleaved order (or deterministic slice of interleaved pixels)
    collected_stars = collected_stars[:TARGET_STARS]
    n_stars = len(collected_stars)
    n_raw_pix_total = sum(int(st["n_valid_px"]) for st in collected_stars)
    # 7958 raw B+R+Z spectral pixels per star (2751 + 2326 + 2881 = 7958)
    raw_sensor_pixels_analyzed = n_stars * 7958

    # Interleave into 5 all-sky blocks of 5,000 stars (round-robin across sky-strided stars)
    blocks: list[list[dict]] = [[] for _ in range(NUM_BLOCKS)]
    for idx_s, st in enumerate(collected_stars):
        blocks[idx_s % NUM_BLOCKS].append(st)

    print(f"Acquisition complete ({n_stars} stars, {raw_sensor_pixels_analyzed/1e6:.2f}M raw arm px). Running 5 x 5,000 SVD twin manifold + 1,500-trial benchmark...")
    rng = np.random.default_rng(2026112818)

    all_rows = []
    all_bench = []
    # Also keep residuals/twins temporarily only for top interesting candidates cutouts
    cutouts_meta = []
    cutout_waves = LAM_GRID
    cutout_fluxes = []
    cutout_twins = []
    cutout_mads = []
    cutout_scores = []

    top_buffer = []  # store candidates per block for spectral cutout saving

    for b_id, blk in enumerate(blocks):
        t_b = time.time()
        rows_b, bench_b, tw_med_b, tw_mad_b = run_block_manifold_and_score(blk, b_id, run_bench=True, rng=rng)
        all_rows.extend(rows_b)
        all_bench.extend(bench_b)

        # Pick any Stage 2 triggers + block top-10 by max(|d1_z|, d2_comb_z, -d3_z) to save real spectral cutouts
        scored_rank = sorted(
            rows_b,
            key=lambda r: (r["any_pass"], max(r["d1_z"], r["d2_comb_z"], -r["d3_z"])),
            reverse=True,
        )
        for cand in scored_rank[:12]:
            li = cand["_local_idx"]
            st_c = blk[li]
            top_buffer.append((cand, st_c["y_norm"].copy(), tw_med_b[li].copy(), tw_mad_b[li].copy()))

        print(f"  block {b_id+1}/{NUM_BLOCKS}: n={len(blk)}, triggers={sum(r['any_pass'] for r in rows_b)}, d1_max={max(r['d1_z'] for r in rows_b):.2f}, time={time.time()-t_b:.1f}s")

    # Sort top_buffer globally and retain ALL triggers + top 40 extreme sub-gate spectra
    top_buffer.sort(key=lambda x: (x[0]["any_pass"], max(x[0]["d1_z"], x[0]["d2_comb_z"], -x[0]["d3_z"])), reverse=True)
    keep_cut = [x for x in top_buffer if x[0]["any_pass"] == 1]
    seen_cut_tids = {x[0]["targetid"] for x in keep_cut}
    for x in top_buffer:
        if len(keep_cut) >= 40 and x[0]["any_pass"] == 0:
            break
        if x[0]["targetid"] not in seen_cut_tids:
            keep_cut.append(x)
            seen_cut_tids.add(x[0]["targetid"])

    cut_tids = np.array([x[0]["targetid"] for x in keep_cut], dtype=np.int64)
    cut_y = np.stack([x[1] for x in keep_cut], axis=0)
    cut_tw = np.stack([x[2] for x in keep_cut], axis=0)
    cut_mad = np.stack([x[3] for x in keep_cut], axis=0)
    np.savez_compressed(
        os.path.join(RESULTS_DIR, "n18_cutouts.npz"),
        lam_grid=LAM_GRID,
        targetids=cut_tids,
        y_norm=cut_y,
        twin_med=cut_tw,
        twin_mad=cut_mad,
    )

    # Drop private _local_idx
    for r in all_rows:
        r.pop("_local_idx", None)

    # Benchmark completeness calibration & per-star effective efficiency
    d1_trials = [b for b in all_bench if b["channel"] == "D1_LASER"]
    d2_trials = [b for b in all_bench if b["channel"] == "D2_COMB"]

    def summarize_bench(trials):
        by_amp = {}
        for t in trials:
            by_amp.setdefault(t["amp"], []).append(t)
        out = []
        for amp in sorted(by_amp):
            sub = by_amp[amp]
            out.append({
                "amp": amp,
                "n_trials": len(sub),
                "detected": sum(x["detected"] for x in sub),
                "completeness": round(sum(x["detected"] for x in sub) / max(len(sub), 1), 4),
                "med_inj_snr": round(float(np.median([x["inj_snr"] for x in sub])), 2),
            })
        return out

    d1_curve = summarize_bench(d1_trials)
    d2_curve = summarize_bench(d2_trials)

    # Interpolate D1 completeness vs fractional amplitude at the star's sensitivity scale
    # Notice amp in D1 is relative excess (sigma ~ 1 / SNR_all). Threshold amp_need = max(0.05, 8.5 / (SNR_all * 1.8)):
    amps_x = np.array([c["amp"] for c in d1_curve], dtype=np.float64)
    comp_y = np.array([c["completeness"] for c in d1_curve], dtype=np.float64)
    eff_list = []
    # Average over realistic laser amplitude distribution weighted by reference excess 0.25 (or star SNR coverage * D1 high-SNR plateau):
    unmasked_frac_d1 = float(np.mean(~REST_MASK_D1))
    for r in all_rows:
        # Reference fiducial signal amp=0.25 adjusted by (star valid px / 7626) & empirical completeness
        eff_amp = min(0.70, 0.25 * (r["med_snr_all"] / 25.0))
        eff_star = min(1.0, (r["n_valid_px"] / float(N_PIX)) / 0.88) * float(np.interp(eff_amp, amps_x, comp_y))
        eff_list.append(min(1.0, max(0.0, eff_star)))

    n_eff_mean = float(sum(eff_list))

    # Write CSV outputs
    star_fields = list(all_rows[0].keys())
    with open(os.path.join(RESULTS_DIR, "N18_STAR_SUMMARY.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=star_fields)
        w.writeheader()
        w.writerows(all_rows)

    triggers = [r for r in all_rows if r["any_pass"] == 1]
    with open(os.path.join(RESULTS_DIR, "N18_STAGE2_TRIGGERS.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=star_fields)
        w.writeheader()
        w.writerows(triggers)

    bench_fields = list(all_bench[0].keys())
    with open(os.path.join(RESULTS_DIR, "N18_INJECTION_BENCHMARK.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=bench_fields)
        w.writeheader()
        w.writerows(all_bench)

    top_rows = sorted(all_rows, key=lambda r: max(r["d1_z"], r["d2_comb_z"], -r["d3_z"]), reverse=True)[:100]
    with open(os.path.join(RESULTS_DIR, "N18_CANDIDATES_TOP100.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=star_fields)
        w.writeheader()
        w.writerows(top_rows)

    # Summary JSON
    d1_max_row = max(all_rows, key=lambda r: r["d1_z"])
    d2_max_row = max(all_rows, key=lambda r: r["d2_comb_z"])
    d3_min_row = min(all_rows, key=lambda r: r["d3_z"])
    dist_arr = np.array([r["dist_pc"] for r in all_rows], dtype=np.float64)
    p_kw_arr = np.array([r["p_tx_min_kw"] for r in all_rows], dtype=np.float64)
    snr_arr = np.array([r["med_snr_all"] for r in all_rows], dtype=np.float64)

    summary = {
        "campaign": "SPOR_N18_25K_DESI_DR1_FULL_OPTICAL_360_980NM_LASER_AND_COMB",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_sec": round(time.time() - t0, 2),
        "stars_analyzed": n_stars,
        "num_blocks": NUM_BLOCKS,
        "block_size": BLOCK_STARS,
        "unique_healpix_pixels_scanned": pixels_processed,
        "unique_healpix_pixels_used": pixels_processed - pixels_skipped,
        "unique_healpix_pixels_skipped_low_count": pixels_skipped,
        "raw_sensor_pixels_analyzed": int(raw_sensor_pixels_analyzed),
        "rest_grid_pixels_total": int(n_stars * N_PIX),
        "rest_grid_valid_pixels_total": int(n_raw_pix_total),
        "wavelength_range_nm": [365.0, 975.04],
        "full_desi_brz_range_nm": [360.0, 982.4],
        "range_telemetry": {
            "total_http_calls": total_http_calls,
            "total_bytes_downloaded": int(total_bytes_dl),
            "coadd_bytes_downloaded": int(total_coadd_dl),
            "coadd_bytes_full_equivalent": int(total_coadd_full),
            "coadd_range_savings_factor": round(total_coadd_full / max(total_coadd_dl, 1), 3),
            "sky_coincidence_mean_masked_frac": round(float(np.mean(sky_coinc_fracs)), 5),
        },
        "sample_demographics": {
            "dist_pc_quantiles": [round(float(x), 2) for x in np.quantile(dist_arr, [0.05, 0.50, 0.95])],
            "med_snr_quantiles": [round(float(x), 2) for x in np.quantile(snr_arr, [0.05, 0.50, 0.95])],
            "p_tx_min_kw_quantiles": [round(float(x), 4) for x in np.quantile(p_kw_arr, [0.05, 0.50, 0.95])],
            "stars_lt_100pc": int(np.sum(dist_arr < 100.0)),
            "stars_lt_200pc": int(np.sum(dist_arr < 200.0)),
            "stars_lt_500pc": int(np.sum(dist_arr < 500.0)),
            "n_eff_mean": round(n_eff_mean, 2),
        },
        "stage2_triggers": {
            "total_any": len(triggers),
            "d1_triggers": sum(r["d1_pass"] for r in all_rows),
            "d2_triggers": sum(r["d2_pass"] for r in all_rows),
            "d3_triggers": sum(r["d3_pass"] for r in all_rows),
        },
        "extremes": {
            "d1_max_z": d1_max_row["d1_z"],
            "d1_max_targetid": d1_max_row["targetid"],
            "d2_max_comb_z": d2_max_row["d2_comb_z"],
            "d2_max_targetid": d2_max_row["targetid"],
            "d3_min_z": d3_min_row["d3_z"],
            "d3_min_targetid": d3_min_row["targetid"],
        },
        "benchmark": {
            "total_trials": len(all_bench),
            "d1_curve": d1_curve,
            "d2_curve": d2_curve,
        },
    }
    with open(os.path.join(RESULTS_DIR, "N18_ANALYZER_SUMMARY.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"DONE Spor N18 in {summary['elapsed_sec']}s! triggers={summary['stage2_triggers']}, N_eff={n_eff_mean:.1f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", type=int, default=None, help="Run 1-pixel dry run (e.g., 5015)")
    ap.add_argument("--seal-locks", action="store_true", help="Seal METHOD_LOCK.json and IMPLEMENTATION_LOCK.json")
    ap.add_argument("--run", action="store_true", help="Execute locked 25,000-star production run")
    args = ap.parse_args()

    if args.dry_run is not None:
        run_dry_run(args.dry_run)
    elif args.seal_locks:
        seal_locks()
    elif args.run:
        run_production()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
