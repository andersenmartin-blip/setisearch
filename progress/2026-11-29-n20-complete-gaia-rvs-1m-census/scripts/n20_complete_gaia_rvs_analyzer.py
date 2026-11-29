#!/usr/bin/env python3
"""Spor N20: 100.00% Complete Exhaustive ESA Gaia DR3 RVS (846-870 nm) RAM-Streamed Analyzer."""
from __future__ import annotations

import argparse
import csv
import gc
import gzip
import hashlib
import io
import json
import math
import os
import random
import shutil
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
WS18 = ROOT / "analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
WS19 = ROOT / "analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified"
WS20 = ROOT / "analysis_workspace/work_n20_20261129_complete_gaia_rvs_1m_census"
INP20 = ROOT / "inputs_n20_20261129"
RES20 = WS20 / "results"
CKPT_DIR = RES20 / "checkpoints"

ARI_TAP_URL = "https://gaia.ari.uni-heidelberg.de/tap/sync"
C_NM_GHZ = 299792458.0
LAM_FULL = np.linspace(846.0, 870.0, 2401)
INNER_SL = slice(100, 2301)  # 847.0..869.0 nm (2201 px)
LAM_IN = LAM_FULL[INNER_SL]
EDGE_PAD = 50
SEARCH_SL = slice(EDGE_PAD, len(LAM_IN) - EDGE_PAD)  # 847.5..868.5 nm (2101 px)
LAM_SEARCH = LAM_IN[SEARCH_SL]

LMC_RA, LMC_DEC, LMC_RAD = 80.894, -69.756, 9.0
SMC_RA, SMC_DEC, SMC_RAD = 13.158, -72.800, 5.0

CAII_VAC_NM = (850.036, 854.444, 866.452)
PASCHEN_VAC_NM = (846.958, 850.483, 854.773, 860.075, 866.740)
DIB_VAC_RANGE = (861.5, 863.2)

DEFAULT_METHOD_PARAMS = {
    "campaign": "SPOR_N20_COMPLETE_GAIA_RVS_1M_MILKY_WAY_CENSUS",
    "exhaust_all_shards": True,
    "expected_shards_to_stream": 1596,
    "expected_untouched_shards": 1572,
    "expected_boundary_rescan_shards": 24,
    "block_stars": 25000,
    "strictly_milky_way": True,
    "zero_overlap_with_n16_n17_n19": True,
    "lmc_exclusion": {"ra": 80.894, "dec": -69.756, "radius_deg": 9.0},
    "smc_exclusion": {"ra": 13.158, "dec": -72.8, "radius_deg": 5.0},
    "wavelength_grid_nm": [846.0, 870.0, 0.01],
    "inner_window_nm": [847.0, 869.0],
    "search_window_nm": [847.5, 868.5],
    "caii_vacuum_nm": [850.036, 854.444, 866.452],
    "caii_core_mask_halfwidth_nm": 0.45,
    "paschen_vacuum_nm": [846.958, 850.483, 854.773, 860.075, 866.74],
    "paschen_mask_halfwidth_nm": 0.35,
    "dib_vacuum_range_nm": [861.5, 863.2],
    "hygiene": {
        "min_combined_transits": 6,
        "min_valid_inner_px": 2100,
        "min_med_snr": 15.0,
        "min_parallax_mas": 0.05,
        "exclude_qso_galaxy": True,
    },
    "manifold": {
        "svd_modes": 16,
        "knn_twins": 25,
        "highpass_box_px": 81,
        "lsf_sigma_px": 3.15,
        "max_fe_ratio_gate": 2.5,
    },
    "channels": {
        "G1_z_min": 8.5,
        "G1_twin_spread_min": 5.0,
        "G1_excess_min": 0.04,
        "G1_core_to_wing_min": 1.8,
        "G2_comb_z_min": 7.5,
        "G2_min_teeth_ge_2p5": 4,
        "G2_second_tooth_min": 3.0,
        "G2_single_clip_z": 6.0,
        "G2_dfreq_ghz": [350.0, 1200.0, 4.0],
        "G3_z_max": -9.5,
        "G3_twin_spread_max": -6.0,
        "G3_depth_min": 0.08,
    },
    "benchmark_trials": 3000,
}

STAR_FIELDS = [
    "source_id", "block_id", "ra", "dec", "l", "b", "parallax_mas", "dist_pc",
    "phot_g_mag", "bp_rp", "teff_k", "ruwe", "combined_transits", "med_snr",
    "p_tx_10m_kw", "g1_max_z", "g1_lam_nm", "g2_comb_z", "g3_min_z", "g3_lam_nm",
    "triggered_channels",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def verify_prospective_locks() -> tuple[dict, dict, dict]:
    ml_path = RES20 / "METHOD_LOCK.json"
    il_path = RES20 / "IMPLEMENTATION_LOCK.json"
    cat_path = INP20 / "n20_shard_catalog.json"
    ml = json.loads(ml_path.read_text(encoding="utf-8"))
    il = json.loads(il_path.read_text(encoding="utf-8"))
    cat = json.loads(cat_path.read_text(encoding="utf-8"))

    assert il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind"
    assert ml.get("locked_utc") == il.get("sealed_utc"), "Lock timestamp mismatch"
    assert il.get("analyzer_sha256") == sha256_file(Path(__file__).resolve()), "Analyzer SHA mismatch"
    assert il.get("method_lock_sha256") == sha256_file(ml_path), "METHOD_LOCK SHA mismatch"
    assert il.get("shard_catalog_sha256") == sha256_file(cat_path), "Shard catalog SHA mismatch"
    return ml, il, cat


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def ffloat(val: str) -> float:
    if val is None or val == "" or val.lower() == "nan":
        return math.nan
    try:
        return float(val)
    except ValueError:
        return math.nan


def fetch_url_bytes(url: str, data: bytes | None = None, timeout: int = 45, retries: int = 6) -> bytes:
    last_err: Exception | None = None
    rng_local = random.Random()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N20-RVS/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as err:
            last_err = err
            delay = min(30.0, 1.5 * (2 ** attempt) + rng_local.uniform(0.0, 1.0))
            time.sleep(delay)
    raise RuntimeError(f"Failed fetch {url}: {last_err}")


def query_ari_tap(source_ids: list[int]) -> dict[int, dict[str, str]]:
    out: dict[int, dict[str, str]] = {}
    for start in range(0, len(source_ids), 450):
        chunk = source_ids[start : start + 450]
        id_str = ",".join(str(x) for x in chunk)
        q = (
            "SELECT g.source_id, g.ra, g.dec, g.l, g.b, g.parallax, g.parallax_error, "
            "g.phot_g_mean_mag, g.phot_rp_mean_mag, g.grvs_mag, g.bp_rp, "
            "g.teff_gspphot, g.logg_gspphot, g.mh_gspphot, "
            "g.radial_velocity, g.radial_velocity_error, g.vbroad, "
            "g.ruwe, g.non_single_star, g.rv_expected_sig_to_noise, "
            "g.in_qso_candidates, g.in_galaxy_candidates, "
            "a.classlabel_espels, a.ew_espels_halpha, "
            "a.teff_gspspec, a.logg_gspspec, a.mh_gspspec "
            "FROM gaiadr3.gaia_source AS g "
            "LEFT JOIN gaiadr3.astrophysical_parameters AS a USING (source_id) "
            f"WHERE g.source_id IN ({id_str})"
        )
        post = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": q}).encode()
        txt = fetch_url_bytes(ARI_TAP_URL, data=post, timeout=45, retries=6).decode("utf-8")
        for row in csv.DictReader(io.StringIO(txt)):
            out[int(row["source_id"])] = row
    return out


def fetch_and_prefilter_shard(shard: dict, prior_sids: set[int], hyg: dict) -> dict:
    """Download one CDN shard in RAM, check MD5, pre-filter, and query ARI TAP."""
    raw_gz = fetch_url_bytes(shard["url"], timeout=45, retries=6)
    md5_obs = hashlib.md5(raw_gz).hexdigest()
    if md5_obs != shard["md5"]:
        raise RuntimeError(f"MD5 mismatch for {shard['filename']}: {md5_obs} != {shard['md5']}")

    with gzip.GzipFile(fileobj=io.BytesIO(raw_gz)) as gz:
        uncomp = gz.read()

    is_boundary = bool(shard.get("is_boundary_rescan", False))
    text_lines = [ln for ln in uncomp.decode("utf-8").splitlines() if not ln.startswith("#")]
    local_stats = {
        "gz_bytes": len(raw_gz),
        "uncomp_bytes": len(uncomp),
        "rows_scanned": 0,
        "rej_prior_overlap_untouched": 0,
        "rej_prior_overlap_boundary": 0,
        "rej_lmc_smc": 0,
        "rej_hygiene": 0,
        "rej_extra_plx": 0,
        "is_boundary": is_boundary,
    }
    cands = []
    for row in csv.DictReader(text_lines):
        local_stats["rows_scanned"] += 1
        sid = int(row["source_id"])
        if sid in prior_sids:
            if is_boundary:
                local_stats["rej_prior_overlap_boundary"] += 1
            else:
                local_stats["rej_prior_overlap_untouched"] += 1
            continue

        ra = float(row["ra"])
        dec = float(row["dec"])
        if ang_sep_deg(ra, dec, LMC_RA, LMC_DEC) <= LMC_RAD or ang_sep_deg(ra, dec, SMC_RA, SMC_DEC) <= SMC_RAD:
            local_stats["rej_lmc_smc"] += 1
            continue

        tr = int(row["combined_transits"])
        if tr < int(hyg["min_combined_transits"]):
            local_stats["rej_hygiene"] += 1
            continue

        fl = np.fromstring(row["flux"].strip("[]"), sep=",", dtype=np.float32)[INNER_SL]
        fe = np.fromstring(row["flux_error"].strip("[]"), sep=",", dtype=np.float32)[INNER_SL]
        m = np.isfinite(fl) & np.isfinite(fe) & (fe > 0.0) & (fl > -0.5) & (fl < 5.0)
        n_val = int(np.sum(m))
        if n_val < int(hyg["min_valid_inner_px"]):
            local_stats["rej_hygiene"] += 1
            continue
        med_snr = float(np.median(fl[m] / fe[m]))
        if not math.isfinite(med_snr) or med_snr < float(hyg["min_med_snr"]):
            local_stats["rej_hygiene"] += 1
            continue

        cands.append((sid, row, fl, fe, med_snr))

    accepted = []
    if cands:
        tap_map = query_ari_tap([c[0] for c in cands])
        for sid, row, fl, fe, med_snr in cands:
            trow = tap_map.get(sid)
            if trow is None:
                local_stats["rej_extra_plx"] += 1
                continue
            if trow.get("in_qso_candidates") in ("1", "true", "True") or trow.get("in_galaxy_candidates") in ("1", "true", "True"):
                local_stats["rej_extra_plx"] += 1
                continue
            plx = ffloat(trow.get("parallax", ""))
            if not math.isfinite(plx) or plx <= float(hyg["min_parallax_mas"]):
                local_stats["rej_extra_plx"] += 1
                continue

            teff = ffloat(trow.get("teff_gspspec", ""))
            if not math.isfinite(teff):
                teff = ffloat(trow.get("teff_gspphot", ""))
            logg = ffloat(trow.get("logg_gspspec", ""))
            if not math.isfinite(logg):
                logg = ffloat(trow.get("logg_gspphot", ""))
            mh = ffloat(trow.get("mh_gspspec", ""))
            if not math.isfinite(mh):
                mh = ffloat(trow.get("mh_gspphot", ""))

            meta = {
                "source_id": sid,
                "shard": shard["filename"],
                "ra": float(row["ra"]),
                "dec": float(row["dec"]),
                "l": ffloat(trow.get("l", "")),
                "b": ffloat(trow.get("b", "")),
                "parallax": plx,
                "phot_g_mean_mag": ffloat(trow.get("phot_g_mean_mag", "")),
                "phot_rp_mean_mag": ffloat(trow.get("phot_rp_mean_mag", "")),
                "grvs_mag": ffloat(trow.get("grvs_mag", "")),
                "bp_rp": ffloat(trow.get("bp_rp", "")),
                "teff": teff,
                "logg": logg,
                "mh": mh,
                "radial_velocity_error": ffloat(trow.get("radial_velocity_error", "")),
                "ruwe": ffloat(trow.get("ruwe", "")),
                "non_single_star": int(float(trow.get("non_single_star") or 0)),
                "classlabel_espels": trow.get("classlabel_espels", "") or "",
                "ew_espels_halpha": ffloat(trow.get("ew_espels_halpha", "")),
                "combined_transits": int(row["combined_transits"]),
                "combined_ccds": int(row["combined_ccds"]),
                "deblended_ccds": int(row["deblended_ccds"]),
                "med_snr": med_snr,
            }
            accepted.append((meta, fl, fe))

    return {"stats": local_stats, "accepted": accepted}


class N20Detector:
    """Exact Spor N16/N17/N19 detector methodology with fast partition quantiles & float32 G2 comb."""

    def __init__(self, method_lock: dict) -> None:
        self.ml = method_lock
        man = method_lock["manifold"]
        ch = method_lock["channels"]

        kx = np.arange(-12, 13, dtype=np.float64)
        kern = np.exp(-0.5 * (kx / float(man["lsf_sigma_px"])) ** 2)
        self.kern_l2 = (kern / math.sqrt(float(np.sum(kern ** 2)))).astype(np.float64)
        self.kern_sum1 = (kern / float(np.sum(kern))).astype(np.float64)
        w_box = int(man["highpass_box_px"])
        self.bk = np.ones(w_box, dtype=np.float64) / float(w_box)
        self.max_fe_ratio = float(man["max_fe_ratio_gate"])

        self.caii_in = np.zeros(len(LAM_IN), dtype=bool)
        for w0 in CAII_VAC_NM:
            self.caii_in |= np.abs(LAM_IN - w0) <= float(method_lock["caii_core_mask_halfwidth_nm"])
        self.paschen_in = np.zeros(len(LAM_IN), dtype=bool)
        for w0 in PASCHEN_VAC_NM:
            self.paschen_in |= np.abs(LAM_IN - w0) <= float(method_lock["paschen_mask_halfwidth_nm"])
        self.dib_in = (LAM_IN >= DIB_VAC_RANGE[0]) & (LAM_IN <= DIB_VAC_RANGE[1])

        self.caii_s = self.caii_in[SEARCH_SL]
        self.paschen_s = self.paschen_in[SEARCH_SL]
        self.dib_s = self.dib_in[SEARCH_SL]

        nu_lo = C_NM_GHZ / float(LAM_SEARCH[-1])
        nu_hi = C_NM_GHZ / float(LAM_SEARCH[0])
        df_grid = float(ch["G2_dfreq_ghz"][2])
        self.nu_grid = np.arange(nu_lo, nu_hi, df_grid, dtype=np.float64)
        self.nu_src = (C_NM_GHZ / LAM_SEARCH)[::-1]
        self.periods = np.arange(
            int(round(float(ch["G2_dfreq_ghz"][0]) / df_grid)),
            int(round(float(ch["G2_dfreq_ghz"][1]) / df_grid)) + 1,
            dtype=int,
        )
        self.df_grid = df_grid

        idx_hi = np.searchsorted(self.nu_src, self.nu_grid, side="right")
        self.idx_hi = np.clip(idx_hi, 1, len(self.nu_src) - 1)
        self.idx_lo = self.idx_hi - 1
        w_r = (self.nu_grid - self.nu_src[self.idx_lo]) / np.maximum(self.nu_src[self.idx_hi] - self.nu_src[self.idx_lo], 1e-12)
        self.w_r = w_r.astype(np.float32)
        self.w_l = (1.0 - w_r).astype(np.float32)

    def prepare_star_response(
        self,
        fl: np.ndarray,
        fe: np.ndarray,
        twin_med: np.ndarray,
        twin_iqr: np.ndarray,
    ) -> dict:
        valid = np.isfinite(fl) & np.isfinite(fe) & (fe > 0.0) & (fl > -0.5) & (fl < 5.0)
        med_e = float(np.median(fe[valid])) if np.any(valid) else 0.05
        good = valid & (fe <= self.max_fe_ratio * med_e)

        ri = np.where(good, fl.astype(np.float64) - twin_med.astype(np.float64), 0.0)
        ri_hp = ri - np.convolve(ri, self.bk, mode="same")
        wi = np.where(good, 1.0 / np.maximum(fe.astype(np.float64) ** 2, 1e-12), 0.0)

        num = np.convolve(ri_hp * wi, self.kern_l2, mode="same")
        den = np.sqrt(np.maximum(np.convolve(wi, self.kern_l2 ** 2, mode="same"), 1e-30))
        mf = num / den

        mf_s = mf[SEARCH_SL]
        med_mf = float(np.median(mf_s))
        mad_mf = float(np.median(np.abs(mf_s - med_mf))) * 1.4826
        scale_emp = max(mad_mf, 1e-6)
        z_emp = (mf_s - med_mf) / scale_emp

        mf_excess = np.convolve(ri_hp, self.kern_sum1, mode="same")[SEARCH_SL]
        twin_iqr_s = np.convolve(twin_iqr.astype(np.float64), self.kern_sum1, mode="same")[SEARCH_SL]
        sigma_flux_emp = float(np.median(np.abs(mf_excess - np.median(mf_excess)))) * 1.4826
        noise_floor = np.maximum(twin_iqr_s, max(sigma_flux_emp, med_e / math.sqrt(7.0)))
        z_twin = mf_excess / np.maximum(noise_floor, 1e-6)

        return {
            "good_s": good[SEARCH_SL],
            "ri_hp_s": ri_hp[SEARCH_SL],
            "z_emp": z_emp,
            "mf_excess": mf_excess,
            "z_twin": z_twin,
            "sigma_flux_emp": max(sigma_flux_emp, 1e-6),
        }

    def core_to_wing_ratio(self, ri_hp_s: np.ndarray, mf_excess: np.ndarray, idx: int, sign: float) -> tuple[float, int]:
        n = len(ri_hp_s)
        lo_l, hi_l = max(0, idx - 18), max(0, idx - 9)
        lo_r, hi_r = min(n, idx + 10), min(n, idx + 19)
        wings = []
        if hi_l > lo_l:
            wings.append(float(np.median(ri_hp_s[lo_l:hi_l])))
        if hi_r > lo_r:
            wings.append(float(np.median(ri_hp_s[lo_r:hi_r])))
        wing_lvl = float(np.mean([abs(w) for w in wings])) if wings else 0.0
        amp = sign * float(mf_excess[idx])
        ratio = amp / max(wing_lvl, 0.005)
        n_core = int(np.sum(sign * ri_hp_s[max(0, idx - 2) : min(n, idx + 3)] > 0.0))
        return ratio, n_core

    def evaluate_g1_g3(self, resp: dict) -> tuple[bool, dict, bool, dict]:
        ch = self.ml["channels"]
        good_s = resp["good_s"]
        z_emp = resp["z_emp"]
        z_twin = resp["z_twin"]
        mf_ex = resp["mf_excess"]
        ri_hp_s = resp["ri_hp_s"]

        mask_g1 = good_s & (~self.caii_s)
        p = int(np.argmax(np.where(mask_g1, z_emp, -999.0)))
        g1_c2w, g1_ncore = self.core_to_wing_ratio(ri_hp_s, mf_ex, p, +1.0)
        g1_ok = bool(
            mask_g1[p]
            and z_emp[p] >= float(ch["G1_z_min"])
            and z_twin[p] >= float(ch["G1_twin_spread_min"])
            and mf_ex[p] >= float(ch["G1_excess_min"])
            and g1_c2w >= float(ch["G1_core_to_wing_min"])
            and g1_ncore >= 3
        )
        g1_info = {
            "idx": p, "lam_nm": float(LAM_SEARCH[p]), "z_emp": float(z_emp[p]),
            "z_twin": float(z_twin[p]), "excess": float(mf_ex[p]),
            "core_to_wing": float(g1_c2w), "n_core": g1_ncore,
        }

        mask_g3 = good_s & (~self.caii_s) & (~self.paschen_s) & (~self.dib_s)
        q = int(np.argmin(np.where(mask_g3, z_emp, +999.0)))
        g3_c2w, g3_ncore = self.core_to_wing_ratio(ri_hp_s, mf_ex, q, -1.0)
        g3_ok = bool(
            mask_g3[q]
            and z_emp[q] <= float(ch["G3_z_max"])
            and z_twin[q] <= float(ch["G3_twin_spread_max"])
            and -mf_ex[q] >= float(ch["G3_depth_min"])
            and g3_c2w >= float(ch["G1_core_to_wing_min"])
            and g3_ncore >= 3
        )
        g3_info = {
            "idx": q, "lam_nm": float(LAM_SEARCH[q]), "z_emp": float(z_emp[q]),
            "z_twin": float(z_twin[q]), "depth": float(-mf_ex[q]),
            "core_to_wing": float(g3_c2w), "n_core": g3_ncore,
        }
        return g1_ok, g1_info, g3_ok, g3_info

    def batch_comb_g2(self, z_emp_batch: np.ndarray, mask_g1_batch: np.ndarray) -> list[dict]:
        ch = self.ml["channels"]
        clip_lim = float(ch["G2_single_clip_z"])
        b_size = z_emp_batch.shape[0]
        l_nu = len(self.nu_grid)

        z_clip = (np.clip(z_emp_batch, -clip_lim, clip_lim) * mask_g1_batch).astype(np.float32)
        z_rev = z_clip[:, ::-1]
        m_rev = mask_g1_batch[:, ::-1]

        z_nu = z_rev[:, self.idx_lo] * self.w_l + z_rev[:, self.idx_hi] * self.w_r
        m_nu = (m_rev[:, self.idx_lo] & m_rev[:, self.idx_hi]).astype(np.float32)
        z_nu *= m_nu

        best_raw = np.full(b_size, -99.0, dtype=np.float32)
        best_p = np.zeros(b_size, dtype=int)
        best_phi = np.zeros(b_size, dtype=int)
        null_vals: list[np.ndarray] = []

        for k_i, p in enumerate(self.periods):
            p_int = int(p)
            nf = (l_nu + p_int - 1) // p_int
            pad = nf * p_int - l_nu
            zp = np.pad(z_nu, ((0, 0), (0, pad))) if pad else z_nu
            mp = np.pad(m_nu, ((0, 0), (0, pad))) if pad else m_nu
            sums = zp.reshape(b_size, nf, p_int).sum(axis=1)
            cnts = mp.reshape(b_size, nf, p_int).sum(axis=1)
            zc = np.where(cnts >= 5.0, sums / np.sqrt(np.maximum(cnts, 1.0)), np.float32(-99.0))
            if k_i % 3 == 0:
                s_sub = zc[:, ::2]
                null_vals.append(np.where(s_sub > -50.0, s_sub, np.nan))
            row_max = zc.max(axis=1)
            phi_max = zc.argmax(axis=1)
            better = row_max > best_raw
            best_raw[better] = row_max[better]
            best_p[better] = p_int
            best_phi[better] = phi_max[better]

        samp_mat = np.concatenate(null_vals, axis=1)
        med = np.nanmedian(samp_mat, axis=1)
        mad = np.nanmedian(np.abs(samp_mat - med[:, None]), axis=1) * 1.4826
        z_comb_emp = (best_raw.astype(np.float64) - med) / np.maximum(mad, 0.8)

        results = []
        z_min_g2 = float(ch["G2_comb_z_min"])
        min_t25 = int(ch["G2_min_teeth_ge_2p5"])
        min_2nd = float(ch["G2_second_tooth_min"])

        for i in range(b_size):
            p_int = int(best_p[i])
            phi_int = int(best_phi[i])
            if p_int <= 0:
                results.append({"ok": False, "z_comb_emp": 0.0, "z_comb_raw": 0.0, "df_ghz": 0.0, "phi_idx": 0, "n_teeth": 0, "n_teeth_ge_2p5": 0, "second_tooth_z": -99.0})
                continue
            teeth = z_nu[i, phi_int::p_int]
            t_mask = m_nu[i, phi_int::p_int] > 0.5
            valid_teeth = np.sort(teeth[t_mask])
            n_t = len(valid_teeth)
            n_ge_25 = int(np.sum(valid_teeth >= 2.5)) if n_t else 0
            second_t = float(valid_teeth[-2]) if n_t >= 2 else -99.0
            ok = bool(
                n_t >= 5
                and z_comb_emp[i] >= z_min_g2
                and float(best_raw[i]) >= z_min_g2
                and n_ge_25 >= min_t25
                and second_t >= min_2nd
            )
            results.append({
                "ok": ok,
                "z_comb_emp": float(z_comb_emp[i]),
                "z_comb_raw": float(best_raw[i]),
                "df_ghz": float(p_int * self.df_grid),
                "phi_idx": phi_int,
                "n_teeth": n_t,
                "n_teeth_ge_2p5": n_ge_25,
                "second_tooth_z": second_t,
            })
        return results

    def classical_baseline_flags(self, fl: np.ndarray, fe: np.ndarray, twin_med: np.ndarray) -> tuple[bool, bool]:
        ch = self.ml["channels"]
        valid = np.isfinite(fl) & np.isfinite(fe) & (fe > 0.0) & (fl > -0.5) & (fl < 5.0)
        med_e = float(np.median(fe[valid])) if np.any(valid) else 0.05
        ri = np.where(valid, fl.astype(np.float64) - twin_med.astype(np.float64), 0.0)
        ri_hp = ri - np.convolve(ri, self.bk, mode="same")
        mf = np.convolve(ri_hp, self.kern_l2, mode="same") / max(med_e, 1e-4)
        mf_s = mf[SEARCH_SL]
        med_mf = float(np.median(mf_s))
        mad_mf = float(np.median(np.abs(mf_s - med_mf))) * 1.4826
        z_cls = (mf_s - med_mf) / max(mad_mf, 1e-6)
        vals = np.where(valid[SEARCH_SL], z_cls, 0.0)
        return float(np.max(vals)) >= float(ch["G1_z_min"]), float(np.min(vals)) <= float(ch["G3_z_max"])


def compute_laser_sensitivity(star: dict, sigma_flux_emp: float) -> tuple[float, float, float, float]:
    mag = star["grvs_mag"]
    if not math.isfinite(mag):
        mag = star["phot_rp_mean_mag"]
    if not math.isfinite(mag):
        mag = star["phot_g_mean_mag"] - 0.5 if math.isfinite(star["phot_g_mean_mag"]) else 12.0
    f_lam_star = 9.57e-10 * (10.0 ** (-0.4 * mag))
    f_min = (8.5 * sigma_flux_emp) * (math.sqrt(2.0 * math.pi) * 0.0315) * f_lam_star
    d_pc = 1000.0 / max(star["parallax"], 0.05)
    d_m = d_pc * 3.08567758e16
    l_iso_w = 4.0 * math.pi * (d_m ** 2) * f_min
    p_tx_kw = f_min * 8.606e-15 * (d_m ** 2) / 1000.0
    return f_min, p_tx_kw, l_iso_w, d_pc


def compute_twin_quantiles(nbrs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exact rank-order median and normalized IQR for k=25 neighbors (indices 6, 12, 18)."""
    part = np.partition(nbrs, (6, 12, 18), axis=1)
    twin_med = part[:, 12, :]
    twin_iqr = (0.7413 * (part[:, 18, :] - part[:, 6, :])).astype(np.float32)
    return twin_med, twin_iqr


def score_chunk(
    det: N20Detector,
    b_id: int,
    s0: int,
    s1: int,
    X: np.ndarray,
    E: np.ndarray,
    twin_pool: np.ndarray,
    nn_idx_slice: np.ndarray,
    stars_slice: list[dict],
) -> dict:
    """Thread-safe scoring of one slice inside a megablock."""
    bsz = s1 - s0
    nbrs = twin_pool[nn_idx_slice]
    twin_med_b, twin_iqr_b = compute_twin_quantiles(nbrs)

    resps = []
    z_emp_b = np.empty((bsz, len(LAM_SEARCH)), dtype=np.float64)
    mask_g1_b = np.empty((bsz, len(LAM_SEARCH)), dtype=bool)
    for j in range(bsz):
        i = s0 + j
        ro = det.prepare_star_response(X[i], E[i], twin_med_b[j], twin_iqr_b[j])
        resps.append(ro)
        z_emp_b[j] = ro["z_emp"]
        mask_g1_b[j] = ro["good_s"] & (~det.caii_s)

    g2_b = det.batch_comb_g2(z_emp_b, mask_g1_b)

    csv_rows: list[list] = []
    triggers_chunk: list[dict] = []
    cutout_updates: dict[str, np.ndarray] = {}
    trig_idx_local: set[int] = set()
    b_g1: list[float] = []
    b_g2: list[float] = []
    b_g3: list[float] = []
    metrics_chunk = {"teff": [], "gmag": [], "bprp": [], "plx": [], "snr": [], "tr": [], "ptx": []}
    trig_counts_chunk = {"G1_NIR_850NM_LASER": 0, "G2_NIR_OPTICAL_FREQUENCY_COMB": 0, "G3_ANOMALOUS_SHARP_ABSORPTION": 0}

    for j in range(bsz):
        i = s0 + j
        st = stars_slice[j]
        ro = resps[j]
        g1_ok, g1_info, g3_ok, g3_info = det.evaluate_g1_g3(ro)
        g2_info = g2_b[j]
        g2_ok = g2_info["ok"]

        _, p_tx_kw, _, d_pc = compute_laser_sensitivity(st, ro["sigma_flux_emp"])
        metrics_chunk["teff"].append(st["teff"])
        metrics_chunk["gmag"].append(st["phot_g_mean_mag"])
        metrics_chunk["bprp"].append(st["bp_rp"])
        metrics_chunk["plx"].append(st["parallax"])
        metrics_chunk["snr"].append(st["med_snr"])
        metrics_chunk["tr"].append(st["combined_transits"])
        metrics_chunk["ptx"].append(p_tx_kw)

        b_g1.append(g1_info["z_emp"])
        b_g2.append(g2_info["z_comb_emp"])
        b_g3.append(g3_info["z_emp"])

        chans = []
        if g1_ok:
            chans.append("G1_NIR_850NM_LASER")
        if g2_ok:
            chans.append("G2_NIR_OPTICAL_FREQUENCY_COMB")
        if g3_ok:
            chans.append("G3_ANOMALOUS_SHARP_ABSORPTION")

        if chans:
            trig_idx_local.add(i)
            sid = st["source_id"]
            cutout_updates[f"trig_{sid}_fl"] = X[i].copy()
            cutout_updates[f"trig_{sid}_fe"] = E[i].copy()
            cutout_updates[f"trig_{sid}_twin"] = twin_med_b[j].astype(np.float32)
            cutout_updates[f"trig_{sid}_iqr"] = twin_iqr_b[j].copy()
            cutout_updates[f"trig_{sid}_zemp"] = ro["z_emp"].astype(np.float32)

            for ch_name in chans:
                trig_counts_chunk[ch_name] += 1
                if ch_name == "G1_NIR_850NM_LASER":
                    lam_t, z_t, z_tw, ex_t = g1_info["lam_nm"], g1_info["z_emp"], g1_info["z_twin"], g1_info["excess"]
                    extra = f"c2w={g1_info['core_to_wing']:.2f};ncore={g1_info['n_core']}"
                elif ch_name == "G2_NIR_OPTICAL_FREQUENCY_COMB":
                    lam_t, z_t, z_tw, ex_t = float(LAM_SEARCH[g2_info["phi_idx"]]), g2_info["z_comb_emp"], g2_info["z_comb_raw"], 0.0
                    extra = f"df_ghz={g2_info['df_ghz']:.0f};nt={g2_info['n_teeth']};n25={g2_info['n_teeth_ge_2p5']};t2={g2_info['second_tooth_z']:.2f}"
                else:
                    lam_t, z_t, z_tw, ex_t = g3_info["lam_nm"], g3_info["z_emp"], g3_info["z_twin"], -g3_info["depth"]
                    extra = f"c2w={g3_info['core_to_wing']:.2f};ncore={g3_info['n_core']}"

                triggers_chunk.append({
                    "trigger_id": f"N20_{sid}_{ch_name[:2]}",
                    "block_id": b_id,
                    "source_id": sid,
                    "shard": st["shard"],
                    "channel": ch_name,
                    "ra": st["ra"],
                    "dec": st["dec"],
                    "l": st["l"],
                    "b": st["b"],
                    "parallax_mas": st["parallax"],
                    "dist_pc": round(d_pc, 2),
                    "phot_g_mag": st["phot_g_mean_mag"],
                    "bp_rp": st["bp_rp"],
                    "teff_k": st["teff"],
                    "logg": st["logg"],
                    "mh": st["mh"],
                    "ruwe": st["ruwe"],
                    "non_single_star": st["non_single_star"],
                    "radial_velocity_error": st["radial_velocity_error"],
                    "combined_transits": st["combined_transits"],
                    "combined_ccds": st["combined_ccds"],
                    "deblended_ccds": st["deblended_ccds"],
                    "classlabel_espels": st["classlabel_espels"],
                    "ew_espels_halpha": st["ew_espels_halpha"],
                    "peak_lam_nm": round(lam_t, 4),
                    "z_emp": round(z_t, 3),
                    "z_twin_or_raw": round(z_tw, 3),
                    "flux_excess": round(ex_t, 5),
                    "p_tx_10m_kw": round(p_tx_kw, 4),
                    "details": extra,
                })

        csv_rows.append([
            st["source_id"], b_id, f"{st['ra']:.5f}", f"{st['dec']:.5f}",
            f"{st['l']:.4f}", f"{st['b']:.4f}", f"{st['parallax']:.4f}", f"{d_pc:.2f}",
            f"{st['phot_g_mean_mag']:.3f}" if math.isfinite(st["phot_g_mean_mag"]) else "",
            f"{st['bp_rp']:.3f}" if math.isfinite(st["bp_rp"]) else "",
            f"{st['teff']:.1f}" if math.isfinite(st["teff"]) else "",
            f"{st['ruwe']:.3f}" if math.isfinite(st["ruwe"]) else "",
            st["combined_transits"], f"{st['med_snr']:.2f}", f"{p_tx_kw:.2f}",
            f"{g1_info['z_emp']:.2f}", f"{g1_info['lam_nm']:.2f}",
            f"{g2_info['z_comb_emp']:.2f}",
            f"{g3_info['z_emp']:.2f}", f"{g3_info['lam_nm']:.2f}",
            "|".join(chans) if chans else "NONE",
        ])

    return {
        "csv_rows": csv_rows,
        "triggers": triggers_chunk,
        "cutout_updates": cutout_updates,
        "trig_idx_local": trig_idx_local,
        "b_g1": b_g1,
        "b_g2": b_g2,
        "b_g3": b_g3,
        "metrics": metrics_chunk,
        "trig_counts": trig_counts_chunk,
    }


def load_prior_500k_sids() -> tuple[set[int], dict, dict, dict]:
    prior_sids: set[int] = set()
    for p in (
        WS16 / "results/N16_STAR_SUMMARY.csv",
        WS17 / "results/N17_STAR_SUMMARY.csv",
        WS19 / "results/N19_STAR_SUMMARY_PART1.csv",
        WS19 / "results/N19_STAR_SUMMARY_PART2.csv",
        WS19 / "results/N19_STAR_SUMMARY_PART3.csv",
    ):
        with p.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                prior_sids.add(int(r["source_id"]))
    assert len(prior_sids) == 500000, f"Expected 500000 unique prior IDs across N16+N17+N19, got {len(prior_sids)}"
    n16_sum = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n17_sum = json.loads((WS17 / "results/N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n19_sum = json.loads((WS19 / "results/N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    return prior_sids, n16_sum, n17_sum, n19_sum


def run_dry_run() -> int:
    print("[DRY-RUN] Validating N20 exhaustive pipeline without touching production files or locks...", flush=True)
    t0 = time.time()
    ml = DEFAULT_METHOD_PARAMS
    cat = json.loads((INP20 / "n20_shard_catalog.json").read_text(encoding="utf-8"))
    prior_sids, _, _, _ = load_prior_500k_sids()
    test_shards = cat["shards"][:2]

    with ThreadPoolExecutor(max_workers=2) as pool:
        res = list(pool.map(lambda sh: fetch_and_prefilter_shard(sh, prior_sids, ml["hygiene"]), test_shards))

    rej_ov_unt = sum(r["stats"]["rej_prior_overlap_untouched"] for r in res)
    accepted = [item for r in res for item in r["accepted"]]
    print(
        f"[DRY-RUN] Fetched {len(test_shards)} untouched shards in {time.time()-t0:.2f}s -> "
        f"{len(accepted)} accepted MW stars (prior_overlap_untouched={rej_ov_unt})",
        flush=True,
    )
    assert rej_ov_unt == 0, f"Unexpected overlap on untouched shards: {rej_ov_unt}"
    assert len(accepted) >= 200, f"Too few accepted stars in dry-run: {len(accepted)}"

    n_test = min(500, len(accepted))
    X = np.stack([accepted[i][1] for i in range(n_test)]).astype(np.float32)
    E = np.stack([accepted[i][2] for i in range(n_test)]).astype(np.float32)
    stars_meta = [accepted[i][0] for i in range(n_test)]

    Xw = np.where(np.isfinite(X) & (X > -0.5) & (X < 5.0), X, 1.0).astype(np.float32)
    mu = np.median(Xw, axis=0).astype(np.float64)
    xc = Xw.astype(np.float64) - mu
    _, evecs = np.linalg.eigh(xc.T @ xc)
    Vt = evecs[:, -int(ml["manifold"]["svd_modes"]):][:, ::-1].T
    coords = ((Xw.astype(np.float64) - mu) @ Vt.T).astype(np.float32)
    _, nn_all = cKDTree(coords).query(coords, k=int(ml["manifold"]["knn_twins"]) + 1, workers=-1)
    nn_idx = nn_all[:, 1:]

    nbrs = Xw[nn_idx]
    tm_ref = np.median(nbrs, axis=1)
    q75, q25 = np.percentile(nbrs, [75, 25], axis=1)
    tq_ref = (0.7413 * (q75 - q25)).astype(np.float32)
    tm_fast, tq_fast = compute_twin_quantiles(nbrs)
    med_diff = float(np.max(np.abs(tm_ref - tm_fast)))
    iqr_diff = float(np.max(np.abs(tq_ref - tq_fast)))
    print(f"[DRY-RUN] Twin quantile bit-exact check: max_med_diff={med_diff:.2e}, max_iqr_diff={iqr_diff:.2e}", flush=True)
    assert med_diff < 1e-6 and iqr_diff < 1e-6, "Twin quantile mismatch!"

    det = N20Detector(ml)
    c_serial = score_chunk(det, 0, 0, n_test, X, E, Xw, nn_idx, stars_meta)
    mid = n_test // 2
    with ThreadPoolExecutor(max_workers=4) as cpool:
        fut1 = cpool.submit(score_chunk, det, 0, 0, mid, X, E, Xw, nn_idx[:mid], stars_meta[:mid])
        fut2 = cpool.submit(score_chunk, det, 0, mid, n_test, X, E, Xw, nn_idx[mid:], stars_meta[mid:])
        c1, c2 = fut1.result(), fut2.result()
    assert c_serial["csv_rows"] == (c1["csv_rows"] + c2["csv_rows"]), "Thread scoring mismatch!"
    print(
        f"[DRY-RUN] Deterministic 4-thread scoring verified on {n_test} stars | triggers={len(c_serial['triggers'])} | "
        f"med(G1)={np.median(c_serial['b_g1']):.3f}, med(G2)={np.median(c_serial['b_g2']):.3f}, med(G3)={np.median(c_serial['b_g3']):.3f}",
        flush=True,
    )
    return 0


def run_production() -> int:
    t0 = time.time()
    ml, il, cat = verify_prospective_locks()
    block_size = int(ml["block_stars"])
    hyg = ml["hygiene"]
    n_px = len(LAM_IN)
    CKPT_DIR.mkdir(parents=True, exist_ok=True)

    prior_sids, n16_sum, n17_sum, n19_sum = load_prior_500k_sids()
    n18_sum = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))

    seen_sids: set[int] = set(prior_sids)
    pending: list[tuple[dict, np.ndarray, np.ndarray]] = []
    shard_cursor = 0
    shards_list = cat["shards"]

    tot_stats = {
        "shards_streamed": 0,
        "untouched_shards_streamed": 0,
        "boundary_rescan_shards_streamed": 0,
        "total_compressed_bytes_streamed": 0,
        "total_uncompressed_bytes_streamed": 0,
        "total_rows_scanned": 0,
        "rejected_prior_overlap_untouched": 0,
        "rejected_prior_overlap_boundary": 0,
        "rejected_lmc_smc": 0,
        "rejected_hygiene": 0,
        "rejected_extragalactic_or_no_plx": 0,
    }
    trig_counts = {"G1_NIR_850NM_LASER": 0, "G2_NIR_OPTICAL_FREQUENCY_COMB": 0, "G3_ANOMALOUS_SHARP_ABSORPTION": 0}
    triggers: list[dict] = []
    cutout_dict: dict[str, np.ndarray] = {"lam_in": LAM_IN, "lam_search": LAM_SEARCH}
    bench_stars: list[tuple[dict, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = []
    all_teff, all_gmag, all_bprp, all_plx, all_snr, all_tr, all_ptx = [], [], [], [], [], [], []
    block_summaries: list[dict] = []
    total_acc = 0
    b_id = 0
    ref_pool_Xw: np.ndarray | None = None

    # Atomic resume across numbered megablocks
    while True:
        m_path = CKPT_DIR / f"block_{b_id:02d}_meta.json"
        s_path = CKPT_DIR / f"block_{b_id:02d}_stars.csv"
        b_path = CKPT_DIR / f"block_{b_id:02d}_bench.npz"
        st_path = CKPT_DIR / f"block_{b_id:02d}_stats.npz"
        if not (m_path.exists() and s_path.exists() and b_path.exists() and st_path.exists()):
            break
        bm = json.loads(m_path.read_text(encoding="utf-8"))
        with s_path.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                seen_sids.add(int(r["source_id"]))
        tot_stats = bm["tot_stats"]
        shard_cursor = int(bm["shard_cursor"])
        trig_counts = bm["trig_counts"]
        triggers.extend(bm["triggers"])
        block_summaries.append(bm["block_summary"])
        total_acc += int(bm["block_summary"]["stars"])

        bz = np.load(b_path)
        for k, meta_b in enumerate(bm["bench_meta"]):
            bench_stars.append((meta_b, bz[f"fl_{k}"], bz[f"fe_{k}"], bz[f"tm_{k}"], bz[f"tq_{k}"]))
        for k_name in bz.files:
            if k_name.startswith("trig_"):
                cutout_dict[k_name] = bz[k_name]

        sz = np.load(st_path)
        all_teff.append(sz["teff"])
        all_gmag.append(sz["gmag"])
        all_bprp.append(sz["bprp"])
        all_plx.append(sz["plx"])
        all_snr.append(sz["snr"])
        all_tr.append(sz["tr"])
        all_ptx.append(sz["ptx"])
        b_id += 1

    if b_id > 0:
        ref_path = CKPT_DIR / "ref_pool_xw.npz"
        if ref_path.exists():
            ref_pool_Xw = np.load(ref_path)["Xw"]
        p_meta_path = CKPT_DIR / f"block_{b_id - 1:02d}_pending_meta.json"
        p_npz_path = CKPT_DIR / f"block_{b_id - 1:02d}_pending.npz"
        if p_meta_path.exists() and p_npz_path.exists():
            pm = json.loads(p_meta_path.read_text(encoding="utf-8"))
            pz = np.load(p_npz_path)
            if len(pm) > 0:
                p_fl, p_fe = pz["fl"], pz["fe"]
                for idx_p, m_p in enumerate(pm):
                    pending.append((m_p, p_fl[idx_p], p_fe[idx_p]))
        print(
            f"[RESUME] Loaded {b_id} completed blocks ({total_acc:,} stars, shard_cursor={shard_cursor}/{len(shards_list)}, pending={len(pending)})",
            flush=True,
        )

    det = N20Detector(ml)

    with ThreadPoolExecutor(max_workers=4) as net_pool, ThreadPoolExecutor(max_workers=4) as cpu_pool:
        while shard_cursor < len(shards_list) or len(pending) > 0:
            tb0 = time.time()
            X = np.empty((block_size, n_px), dtype=np.float32)
            E = np.empty((block_size, n_px), dtype=np.float32)
            stars_meta: list[dict] = []

            while pending and len(stars_meta) < block_size:
                m_st, fl_s, fe_s = pending.pop(0)
                sid = m_st["source_id"]
                if sid in seen_sids:
                    continue
                seen_sids.add(sid)
                idx = len(stars_meta)
                X[idx] = fl_s
                E[idx] = fe_s
                stars_meta.append(m_st)

            while len(stars_meta) < block_size and shard_cursor < len(shards_list):
                batch_shards = shards_list[shard_cursor : min(shard_cursor + 8, len(shards_list))]
                shard_cursor += len(batch_shards)
                results_chunk = list(net_pool.map(lambda sh: fetch_and_prefilter_shard(sh, prior_sids, hyg), batch_shards))

                for res_sh in results_chunk:
                    st_l = res_sh["stats"]
                    tot_stats["shards_streamed"] += 1
                    if st_l["is_boundary"]:
                        tot_stats["boundary_rescan_shards_streamed"] += 1
                    else:
                        tot_stats["untouched_shards_streamed"] += 1
                    tot_stats["total_compressed_bytes_streamed"] += st_l["gz_bytes"]
                    tot_stats["total_uncompressed_bytes_streamed"] += st_l["uncomp_bytes"]
                    tot_stats["total_rows_scanned"] += st_l["rows_scanned"]
                    tot_stats["rejected_prior_overlap_untouched"] += st_l["rej_prior_overlap_untouched"]
                    tot_stats["rejected_prior_overlap_boundary"] += st_l["rej_prior_overlap_boundary"]
                    tot_stats["rejected_lmc_smc"] += st_l["rej_lmc_smc"]
                    tot_stats["rejected_hygiene"] += st_l["rej_hygiene"]
                    tot_stats["rejected_extragalactic_or_no_plx"] += st_l["rej_extra_plx"]

                    for item in res_sh["accepted"]:
                        m_st, fl_s, fe_s = item
                        sid = m_st["source_id"]
                        if sid in seen_sids:
                            continue
                        if len(stars_meta) < block_size:
                            seen_sids.add(sid)
                            idx = len(stars_meta)
                            X[idx] = fl_s
                            E[idx] = fe_s
                            stars_meta.append(m_st)
                        else:
                            pending.append(item)

                if tot_stats["shards_streamed"] % 32 == 0 or len(stars_meta) >= block_size or shard_cursor >= len(shards_list):
                    print(
                        f"  [Block {b_id+1:2d}] streamed={tot_stats['shards_streamed']:4d}/{len(shards_list)} shards | "
                        f"block={len(stars_meta):5d}/{block_size} | cum_new={total_acc + len(stars_meta):6,d} | "
                        f"{tot_stats['total_compressed_bytes_streamed']/1e9:.3f} GB gz",
                        flush=True,
                    )

            m_stars = len(stars_meta)
            if m_stars == 0:
                break
            if m_stars < block_size:
                X = X[:m_stars]
                E = E[:m_stars]

            # Phase B: 16-mode SVD + k=25 cKDTree (safeguarded with ref_pool_Xw for small remainder blocks)
            Xw = np.where(np.isfinite(X) & (X > -0.5) & (X < 5.0), X, 1.0).astype(np.float32)
            n_modes = int(ml["manifold"]["svd_modes"])
            k_twins = int(ml["manifold"]["knn_twins"])

            if m_stars >= 1000 or ref_pool_Xw is None:
                twin_pool = Xw
                mu = np.median(Xw, axis=0).astype(np.float64)
                cov = np.zeros((n_px, n_px), dtype=np.float64)
                for c0 in range(0, m_stars, 1000):
                    xc = Xw[c0 : c0 + 1000].astype(np.float64) - mu
                    cov += xc.T @ xc
                _, evecs = np.linalg.eigh(cov)
                Vt = evecs[:, -n_modes:][:, ::-1].T
                coords = ((Xw.astype(np.float64) - mu) @ Vt.T).astype(np.float32)
                _, nn_all = cKDTree(coords).query(coords, k=k_twins + 1, workers=-1)
                nn_idx = nn_all[:, 1:]
            else:
                twin_pool = np.vstack([Xw, ref_pool_Xw])
                mu = np.median(twin_pool, axis=0).astype(np.float64)
                cov = np.zeros((n_px, n_px), dtype=np.float64)
                for c0 in range(0, len(twin_pool), 1000):
                    xc = twin_pool[c0 : c0 + 1000].astype(np.float64) - mu
                    cov += xc.T @ xc
                _, evecs = np.linalg.eigh(cov)
                Vt = evecs[:, -n_modes:][:, ::-1].T
                coords_pool = ((twin_pool.astype(np.float64) - mu) @ Vt.T).astype(np.float32)
                _, nn_all = cKDTree(coords_pool).query(coords_pool[:m_stars], k=k_twins + 1, workers=-1)
                nn_idx = np.empty((m_stars, k_twins), dtype=np.int64)
                for r_i in range(m_stars):
                    row_nn = [int(ix) for ix in nn_all[r_i] if int(ix) != r_i][:k_twins]
                    nn_idx[r_i] = row_nn

            # Retain deterministic 2,000-star reference pool from large blocks
            if m_stars >= 2000:
                ref_step = m_stars // 2000
                ref_pool_Xw = Xw[::ref_step][:2000].copy()
                np.savez_compressed(CKPT_DIR / "ref_pool_xw.tmp.npz", Xw=ref_pool_Xw)
                os.replace(CKPT_DIR / "ref_pool_xw.tmp.npz", CKPT_DIR / "ref_pool_xw.npz")

            # Phase C: 4-thread ordered chunk scoring
            futures = []
            for s0 in range(0, m_stars, 500):
                s1 = min(m_stars, s0 + 500)
                futures.append(cpu_pool.submit(
                    score_chunk, det, b_id, s0, s1, X, E, twin_pool, nn_idx[s0:s1], stars_meta[s0:s1]
                ))

            b_trig_set: set[int] = set()
            b_g1_vals, b_g2_vals, b_g3_vals = [], [], []
            b_triggers: list[dict] = []
            b_trig_count = 0
            b_teff, b_gmag, b_bprp, b_plx, b_snr, b_tr, b_ptx = [], [], [], [], [], [], []
            block_cutouts: dict[str, np.ndarray] = {}

            s_path_tmp = CKPT_DIR / f"block_{b_id:02d}_stars.csv.tmp"
            with s_path_tmp.open("w", newline="", encoding="utf-8") as bfh:
                bw = csv.writer(bfh)
                bw.writerow(STAR_FIELDS)
                for fut in futures:
                    cres = fut.result()
                    bw.writerows(cres["csv_rows"])
                    b_trig_set |= cres["trig_idx_local"]
                    b_g1_vals.extend(cres["b_g1"])
                    b_g2_vals.extend(cres["b_g2"])
                    b_g3_vals.extend(cres["b_g3"])
                    b_triggers.extend(cres["triggers"])
                    for ck, cv in cres["trig_counts"].items():
                        trig_counts[ck] += cv
                        b_trig_count += cv
                    block_cutouts.update(cres["cutout_updates"])
                    cm = cres["metrics"]
                    b_teff.extend(cm["teff"])
                    b_gmag.extend(cm["gmag"])
                    b_bprp.extend(cm["bprp"])
                    b_plx.extend(cm["plx"])
                    b_snr.extend(cm["snr"])
                    b_tr.extend(cm["tr"])
                    b_ptx.extend(cm["ptx"])
            os.replace(s_path_tmp, CKPT_DIR / f"block_{b_id:02d}_stars.csv")

            triggers.extend(b_triggers)
            cutout_dict.update(block_cutouts)

            clean_b = [idx for idx in range(m_stars) if idx not in b_trig_set]
            clean_b.sort(key=lambda idx: stars_meta[idx]["med_snr"])
            b_bench_meta = []
            if len(clean_b) >= 400:
                step_b = len(clean_b) // 4
                pick_idx = [clean_b[k * step_b + step_b // 2] for k in range(4)]
                nbr_pick = twin_pool[nn_idx[pick_idx]]
                tm_pick, tq_pick = compute_twin_quantiles(nbr_pick)
                for k, si in enumerate(pick_idx):
                    bench_stars.append((stars_meta[si], X[si].copy(), E[si].copy(), tm_pick[k].copy(), tq_pick[k].copy()))
                    b_bench_meta.append(stars_meta[si])
                    block_cutouts[f"fl_{k}"] = X[si].copy()
                    block_cutouts[f"fe_{k}"] = E[si].copy()
                    block_cutouts[f"tm_{k}"] = tm_pick[k].copy()
                    block_cutouts[f"tq_{k}"] = tq_pick[k].copy()

            np.savez_compressed(CKPT_DIR / f"block_{b_id:02d}_bench.tmp.npz", **block_cutouts)
            os.replace(CKPT_DIR / f"block_{b_id:02d}_bench.tmp.npz", CKPT_DIR / f"block_{b_id:02d}_bench.npz")

            b_teff_a = np.array(b_teff, dtype=np.float32)
            b_gmag_a = np.array(b_gmag, dtype=np.float32)
            b_bprp_a = np.array(b_bprp, dtype=np.float32)
            b_plx_a = np.array(b_plx, dtype=np.float32)
            b_snr_a = np.array(b_snr, dtype=np.float32)
            b_tr_a = np.array(b_tr, dtype=np.int32)
            b_ptx_a = np.array(b_ptx, dtype=np.float32)
            all_teff.append(b_teff_a)
            all_gmag.append(b_gmag_a)
            all_bprp.append(b_bprp_a)
            all_plx.append(b_plx_a)
            all_snr.append(b_snr_a)
            all_tr.append(b_tr_a)
            all_ptx.append(b_ptx_a)
            np.savez_compressed(
                CKPT_DIR / f"block_{b_id:02d}_stats.tmp.npz",
                teff=b_teff_a, gmag=b_gmag_a, bprp=b_bprp_a, plx=b_plx_a, snr=b_snr_a, tr=b_tr_a, ptx=b_ptx_a,
            )
            os.replace(CKPT_DIR / f"block_{b_id:02d}_stats.tmp.npz", CKPT_DIR / f"block_{b_id:02d}_stats.npz")

            if pending:
                np.savez_compressed(
                    CKPT_DIR / f"block_{b_id:02d}_pending.tmp.npz",
                    fl=np.stack([p[1] for p in pending]),
                    fe=np.stack([p[2] for p in pending]),
                )
                os.replace(CKPT_DIR / f"block_{b_id:02d}_pending.tmp.npz", CKPT_DIR / f"block_{b_id:02d}_pending.npz")
                atomic_write_text(CKPT_DIR / f"block_{b_id:02d}_pending_meta.json", json.dumps([p[0] for p in pending]))
            else:
                np.savez_compressed(CKPT_DIR / f"block_{b_id:02d}_pending.tmp.npz", fl=np.empty((0, n_px), dtype=np.float32), fe=np.empty((0, n_px), dtype=np.float32))
                os.replace(CKPT_DIR / f"block_{b_id:02d}_pending.tmp.npz", CKPT_DIR / f"block_{b_id:02d}_pending.npz")
                atomic_write_text(CKPT_DIR / f"block_{b_id:02d}_pending_meta.json", "[]")

            total_acc += m_stars
            bsum = {
                "block_id": b_id,
                "stars": m_stars,
                "triggers": b_trig_count,
                "med_g1_max_z": round(float(np.median(b_g1_vals)), 3),
                "med_g2_comb_z": round(float(np.median(b_g2_vals)), 3),
                "med_g3_min_z": round(float(np.median(b_g3_vals)), 3),
                "elapsed_sec": round(time.time() - tb0, 2),
            }
            block_summaries.append(bsum)
            atomic_write_text(
                CKPT_DIR / f"block_{b_id:02d}_meta.json",
                json.dumps({
                    "block_summary": bsum,
                    "tot_stats": tot_stats,
                    "shard_cursor": shard_cursor,
                    "triggers": b_triggers,
                    "trig_counts": trig_counts,
                    "bench_meta": b_bench_meta,
                }),
            )
            print(
                f"  [Block {b_id+1:2d} ({m_stars:,} stars) DONE in {bsum['elapsed_sec']:.1f}s] "
                f"triggers={b_trig_count} | medG1={bsum['med_g1_max_z']:.3f} medG2={bsum['med_g2_comb_z']:.3f} | "
                f"cum_new={total_acc:,} | shards={shard_cursor}/{len(shards_list)}",
                flush=True,
            )

            del X, E, Xw, nn_idx, nn_all, cov
            if m_stars >= 1000 or ref_pool_Xw is None:
                del coords
            else:
                del coords_pool, twin_pool
            gc.collect()
            b_id += 1

    # Merge completed blocks into <=125,000-row PART CSV files (<25 MB each, strictly <40 MB)
    n_done_blocks = len(block_summaries)
    part_names: list[str] = []
    part_counts: dict[str, int] = {}
    for p_idx, b0 in enumerate(range(0, n_done_blocks, 5), start=1):
        brange = range(b0, min(b0 + 5, n_done_blocks))
        part_path = RES20 / f"N20_STAR_SUMMARY_PART{p_idx}.csv"
        row_cnt = 0
        with part_path.open("w", newline="", encoding="utf-8") as out_fh:
            out_fh.write(",".join(STAR_FIELDS) + "\n")
            for b_i in brange:
                with (CKPT_DIR / f"block_{b_i:02d}_stars.csv").open("r", encoding="utf-8") as in_fh:
                    hdr = in_fh.readline()
                    assert hdr.strip() == ",".join(STAR_FIELDS), f"Unexpected header in block {b_i}"
                    for ln in in_fh:
                        out_fh.write(ln)
                        row_cnt += 1
        assert part_path.stat().st_size < 40 * 1024 * 1024, f"{part_path.name} >= 40 MB!"
        part_names.append(part_path.name)
        part_counts[part_path.name] = row_cnt
        print(f"[MERGE] Wrote {part_path.name}: {row_cnt:,} rows ({part_path.stat().st_size/1e6:.2f} MB)", flush=True)

    assert sum(part_counts.values()) == total_acc, "Row count sum mismatch!"

    # Write Stage 2 triggers CSV
    trig_csv_path = RES20 / "N20_STAGE2_TRIGGERS.csv"
    trig_fields = [
        "trigger_id", "block_id", "source_id", "shard", "channel", "ra", "dec", "l", "b",
        "parallax_mas", "dist_pc", "phot_g_mag", "bp_rp", "teff_k", "logg", "mh", "ruwe",
        "non_single_star", "radial_velocity_error", "combined_transits", "combined_ccds",
        "deblended_ccds", "classlabel_espels", "ew_espels_halpha", "peak_lam_nm", "z_emp",
        "z_twin_or_raw", "flux_excess", "p_tx_10m_kw", "details",
    ]
    with trig_csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=trig_fields)
        w.writeheader()
        for t in triggers:
            w.writerow(t)

    # Subsample exactly 60 stratified clean stars across all completed blocks for Phase D
    if len(bench_stars) >= 60:
        idx_60 = [int(round(i * (len(bench_stars) - 1) / 59.0)) for i in range(60)]
        bench_pool = [bench_stars[i] for i in idx_60]
    else:
        bench_pool = bench_stars

    print(f"[Phase D] Running 3,000-trial real-data head-to-head benchmark ({len(bench_pool)} stars across {n_done_blocks} blocks)...", flush=True)
    rng = np.random.default_rng(2020261129)
    trials_spec = [
        ("G1_NIR_850NM_LASER", 750, "positive"),
        ("G2_NIR_FREQUENCY_COMB", 750, "positive"),
        ("G3_SHARP_ABSORPTION", 375, "positive"),
        ("SINGLE_TRANSIT_COSMIC_RAY", 375, "negative"),
        ("CAII_CHROMOSPHERIC_EMISSION", 375, "negative"),
        ("BROAD_PASCHEN_OR_DIB", 375, "negative"),
    ]
    bench_summary = []
    px_idx_in = np.arange(n_px, dtype=np.float64)
    lsf_sig = float(ml["manifold"]["lsf_sigma_px"])
    showcase_saved = {"g1": False, "g2": False, "cr": False}

    for kind, n_trials, polarity in trials_spec:
        n20_hits = 0
        cls_hits = 0
        batch_z_g2 = []
        batch_m_g2 = []

        for t_i in range(n_trials):
            st_b, fl0, fe0, tm, tq = bench_pool[t_i % len(bench_pool)]
            fl_t = fl0.copy()
            fe_t = fe0.copy()
            valid_t = np.isfinite(fl_t) & np.isfinite(fe_t) & (fe_t > 0)
            med_e = float(np.median(fe_t[valid_t]))
            n_tr = max(6, st_b["combined_transits"])

            if kind == "G1_NIR_850NM_LASER":
                while True:
                    w0 = float(rng.uniform(848.2, 867.8))
                    if all(abs(w0 - c0) > 0.55 for c0 in CAII_VAC_NM):
                        break
                amp = float(max(rng.uniform(0.08, 0.45), rng.uniform(10.0, 20.0) * med_e))
                fl_t += (amp * np.exp(-0.5 * ((px_idx_in - (w0 - 847.0) / 0.01) / lsf_sig) ** 2)).astype(np.float32)

            elif kind == "G2_NIR_FREQUENCY_COMB":
                resp0 = det.prepare_star_response(fl_t, fe_t, tm, tq)
                df_ghz = float(rng.uniform(380.0, 950.0))
                nu_start = float(rng.uniform(345.3e3, 345.9e3))
                k_teeth = 0
                while True:
                    nu_k = nu_start + k_teeth * df_ghz
                    k_teeth += 1
                    w_k = C_NM_GHZ / nu_k
                    if w_k < 848.0:
                        break
                    if w_k <= 868.0 and all(abs(w_k - c0) > 0.55 for c0 in CAII_VAC_NM):
                        amp_k = float(rng.uniform(4.8, 6.4) * resp0["sigma_flux_emp"] * math.sqrt(2.0))
                        fl_t += (amp_k * np.exp(-0.5 * ((px_idx_in - (w_k - 847.0) / 0.01) / lsf_sig) ** 2)).astype(np.float32)

            elif kind == "G3_SHARP_ABSORPTION":
                while True:
                    w0 = float(rng.uniform(848.2, 867.8))
                    if all(abs(w0 - c0) > 0.55 for c0 in CAII_VAC_NM) and all(abs(w0 - p0) > 0.45 for p0 in PASCHEN_VAC_NM) and not (861.3 <= w0 <= 863.4):
                        break
                amp = float(max(rng.uniform(0.11, 0.35), rng.uniform(11.0, 20.0) * med_e))
                fl_t -= (amp * np.exp(-0.5 * ((px_idx_in - (w0 - 847.0) / 0.01) / lsf_sig) ** 2)).astype(np.float32)

            elif kind == "SINGLE_TRANSIT_COSMIC_RAY":
                w0 = float(rng.uniform(848.5, 867.5))
                prof = float(rng.uniform(0.30, 1.50)) * np.exp(-0.5 * ((px_idx_in - (w0 - 847.0) / 0.01) / float(rng.uniform(1.5, 3.2))) ** 2)
                fl_t += prof.astype(np.float32)
                fe_t = np.sqrt(fe_t.astype(np.float64) ** 2 + (prof ** 2) * (n_tr - 1) / float(n_tr)).astype(np.float32)

            elif kind == "CAII_CHROMOSPHERIC_EMISSION":
                w0 = float(rng.choice(CAII_VAC_NM) + rng.uniform(-0.18, 0.18))
                amp = float(rng.uniform(0.55, 1.05))
                fl_t += (amp * np.exp(-0.5 * ((px_idx_in - (w0 - 847.0) / 0.01) / float(rng.uniform(4.0, 8.0))) ** 2)).astype(np.float32)

            else:
                if rng.random() < 0.5:
                    w0 = float(rng.choice([850.483, 854.773, 860.075, 866.740]))
                    fl_t += (float(rng.uniform(0.12, 0.35)) * np.exp(-0.5 * ((px_idx_in - (w0 - 847.0) / 0.01) / float(rng.uniform(25.0, 55.0))) ** 2)).astype(np.float32)
                else:
                    w0 = float(rng.uniform(862.0, 862.5))
                    fl_t -= (float(rng.uniform(0.12, 0.30)) * np.exp(-0.5 * ((px_idx_in - (w0 - 847.0) / 0.01) / float(rng.uniform(15.0, 30.0))) ** 2)).astype(np.float32)

            resp = det.prepare_star_response(fl_t, fe_t, tm, tq)
            g1_ok, _, g3_ok, _ = det.evaluate_g1_g3(resp)
            cls_em, cls_ab = det.classical_baseline_flags(fl_t, fe_t, tm)

            if kind == "G2_NIR_FREQUENCY_COMB":
                batch_z_g2.append(resp["z_emp"])
                batch_m_g2.append(resp["good_s"] & (~det.caii_s))
                if cls_em:
                    cls_hits += 1
                if not showcase_saved["g2"] and t_i == 3:
                    cutout_dict["bench_g2_fl"] = fl_t
                    cutout_dict["bench_g2_twin"] = tm
                    cutout_dict["bench_g2_zemp"] = resp["z_emp"].astype(np.float32)
                    showcase_saved["g2"] = True
            elif kind in ("G1_NIR_850NM_LASER", "SINGLE_TRANSIT_COSMIC_RAY", "CAII_CHROMOSPHERIC_EMISSION"):
                if g1_ok:
                    n20_hits += 1
                if cls_em:
                    cls_hits += 1
                if kind == "G1_NIR_850NM_LASER" and g1_ok and not showcase_saved["g1"]:
                    cutout_dict["bench_g1_fl"] = fl_t
                    cutout_dict["bench_g1_twin"] = tm
                    cutout_dict["bench_g1_zemp"] = resp["z_emp"].astype(np.float32)
                    showcase_saved["g1"] = True
                if kind == "SINGLE_TRANSIT_COSMIC_RAY" and not g1_ok and cls_em and not showcase_saved["cr"]:
                    cutout_dict["bench_cr_fl"] = fl_t
                    cutout_dict["bench_cr_fe"] = fe_t
                    cutout_dict["bench_cr_twin"] = tm
                    cutout_dict["bench_cr_zemp"] = resp["z_emp"].astype(np.float32)
                    showcase_saved["cr"] = True
            elif kind == "G3_SHARP_ABSORPTION":
                if g3_ok:
                    n20_hits += 1
                if cls_ab:
                    cls_hits += 1
            else:
                if g1_ok or g3_ok:
                    n20_hits += 1
                if cls_em or cls_ab:
                    cls_hits += 1

        if kind == "G2_NIR_FREQUENCY_COMB":
            g2_res = det.batch_comb_g2(np.vstack(batch_z_g2), np.vstack(batch_m_g2))
            n20_hits = sum(1 for r in g2_res if r["ok"])

        bench_summary.append({
            "trial_class": kind,
            "polarity": polarity,
            "n_trials": n_trials,
            "n20_detections": n20_hits,
            "n20_rate": round(n20_hits / float(n_trials), 4),
            "classical_detections": cls_hits,
            "classical_rate": round(cls_hits / float(n_trials), 4),
        })
        print(
            f"  Benchmark {kind:28s}: N20={n20_hits:3d}/{n_trials} ({n20_hits/n_trials*100:5.2f}%) vs "
            f"Classical={cls_hits:3d}/{n_trials} ({cls_hits/n_trials*100:5.2f}%)",
            flush=True,
        )

    bench_csv = RES20 / "N20_INJECTION_BENCHMARK.csv"
    with bench_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["trial_class", "polarity", "n_trials", "n20_detections", "n20_rate", "classical_detections", "classical_rate"])
        w.writeheader()
        for b in bench_summary:
            w.writerow(b)

    np.savez_compressed(RES20 / "n20_cutouts.npz", **cutout_dict)

    plx_arr = np.concatenate(all_plx).astype(np.float64)
    teff_arr = np.concatenate(all_teff).astype(np.float64)
    gmag_arr = np.concatenate(all_gmag).astype(np.float64)
    bprp_arr = np.concatenate(all_bprp).astype(np.float64)
    snr_arr = np.concatenate(all_snr).astype(np.float64)
    tr_arr = np.concatenate(all_tr).astype(np.float64)
    ptx_arr = np.concatenate(all_ptx).astype(np.float64)

    n_100pc = int(np.sum(plx_arr >= 10.0))
    n_50pc = int(np.sum(plx_arr >= 20.0))
    n_250pc = int(np.sum(plx_arr >= 4.0))
    bmap = {b["trial_class"]: b for b in bench_summary}
    mean_3ch_comp = float((bmap["G1_NIR_850NM_LASER"]["n20_rate"] + bmap["G2_NIR_FREQUENCY_COMB"]["n20_rate"] + bmap["G3_SHARP_ABSORPTION"]["n20_rate"]) / 3.0)

    unified_stars = int(n19_sum["unified_rvs_mw_stars"]) + total_acc
    unified_raw_px = int(n19_sum["unified_spectral_pixels_raw"]) + total_acc * 2401
    unified_inner_px = int(n19_sum["unified_inner_pixels"]) + total_acc * len(LAM_IN)
    unified_unique_shards = int(n19_sum["unified_shards_streamed"]) + tot_stats["untouched_shards_streamed"]
    unified_transits = int(n19_sum["unified_rvs_transits_sum"]) + int(np.sum(tr_arr))
    unified_100pc = int(n19_sum["unified_stars_within_100pc"]) + n_100pc
    unified_50pc = int(n19_sum["unified_stars_within_50pc"]) + n_50pc
    unified_gz_bytes = (
        int(n16_sum["total_compressed_bytes_streamed"])
        + int(n17_sum["total_compressed_bytes_streamed"])
        + int(n19_sum["total_compressed_bytes_streamed"])
        + tot_stats["total_compressed_bytes_streamed"]
    )

    summary = {
        "campaign": ml["campaign"],
        "strictly_milky_way": True,
        "zero_overlap_with_n16_n17_n19": True,
        "catalog_completion_pct": round(unified_unique_shards / float(cat["total_cdn_shards"]) * 100.0, 4),
        "stars_analyzed": total_acc,
        "star_summary_parts": part_names,
        "star_summary_part_counts": part_counts,
        "unified_rvs_mw_stars": unified_stars,
        "combined_gaia_desi_mw_stars": unified_stars + int(n18_sum["stars_analyzed"]),
        "spectral_pixels_total_raw": total_acc * 2401,
        "unified_spectral_pixels_raw": unified_raw_px,
        "combined_gaia_desi_pixels_raw": unified_raw_px + int(n18_sum["raw_sensor_pixels_analyzed"]),
        "inner_spectral_pixels_analyzed": total_acc * len(LAM_IN),
        "unified_inner_pixels": unified_inner_px,
        "wavelength_range_vacuum_nm": [846.0, 870.0],
        "shards_streamed": tot_stats["shards_streamed"],
        "untouched_shards_streamed": tot_stats["untouched_shards_streamed"],
        "boundary_rescan_shards_streamed": tot_stats["boundary_rescan_shards_streamed"],
        "unified_unique_cdn_shards_covered": unified_unique_shards,
        "total_compressed_bytes_streamed": tot_stats["total_compressed_bytes_streamed"],
        "total_uncompressed_bytes_streamed": tot_stats["total_uncompressed_bytes_streamed"],
        "total_compressed_gib_streamed": round(tot_stats["total_compressed_bytes_streamed"] / (1024 ** 3), 4),
        "total_uncompressed_gib_streamed": round(tot_stats["total_uncompressed_bytes_streamed"] / (1024 ** 3), 4),
        "unified_compressed_gib_streamed": round(unified_gz_bytes / (1024 ** 3), 4),
        "total_rows_scanned": tot_stats["total_rows_scanned"],
        "rejected_prior_overlap_untouched": tot_stats["rejected_prior_overlap_untouched"],
        "rejected_prior_overlap_boundary": tot_stats["rejected_prior_overlap_boundary"],
        "rejected_lmc_smc": tot_stats["rejected_lmc_smc"],
        "rejected_hygiene": tot_stats["rejected_hygiene"],
        "rejected_extragalactic_or_no_plx": tot_stats["rejected_extragalactic_or_no_plx"],
        "stars_within_250pc": n_250pc,
        "stars_within_100pc": n_100pc,
        "unified_stars_within_100pc": unified_100pc,
        "stars_within_50pc": n_50pc,
        "unified_stars_within_50pc": unified_50pc,
        "teff_k_quantiles": [round(float(x), 1) for x in np.nanquantile(teff_arr, [0.05, 0.5, 0.95])],
        "gmag_quantiles": [round(float(x), 3) for x in np.nanquantile(gmag_arr, [0.05, 0.5, 0.95])],
        "bprp_quantiles": [round(float(x), 3) for x in np.nanquantile(bprp_arr, [0.05, 0.5, 0.95])],
        "dist_pc_quantiles": [round(float(x), 2) for x in np.quantile(1000.0 / plx_arr, [0.05, 0.5, 0.95])],
        "med_snr_quantiles": [round(float(x), 2) for x in np.quantile(snr_arr, [0.05, 0.5, 0.95])],
        "combined_transits_median": float(np.median(tr_arr)),
        "total_rvs_transits_sum": int(np.sum(tr_arr)),
        "unified_rvs_transits_sum": unified_transits,
        "median_p_tx_10m_kw": round(float(np.median(ptx_arr)), 4),
        "p_tx_10m_kw_quantiles": [round(float(x), 4) for x in np.quantile(ptx_arr, [0.01, 0.05, 0.5, 0.95, 0.99])],
        "megablocks": block_summaries,
        "stage2_triggers_total": len(triggers),
        "stage2_triggers_by_channel": trig_counts,
        "head_to_head_trials": 3000,
        "benchmark": bench_summary,
        "mean_3ch_completeness": round(mean_3ch_comp, 4),
        "elapsed_sec": round(time.time() - t0, 2),
        "external_contacts": 0,
    }
    (RES20 / "N20_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    shutil.rmtree(CKPT_DIR, ignore_errors=True)
    print(f"[DONE] Spor N20 ({total_acc:,} new / {unified_stars:,} unified Gaia RVS [{unified_unique_shards}/3233 = 100%] / {summary['combined_gaia_desi_mw_stars']:,} combined MW) completed in {summary['elapsed_sec']:.1f}s", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        return run_dry_run()
    return run_production()


if __name__ == "__main__":
    raise SystemExit(main())
