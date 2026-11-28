#!/usr/bin/env python3
"""Spor N16: 25,000-Star ESA Gaia DR3 RVS (846-870 nm) RAM-Streamed Blind-Spot Analyzer."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
INP16 = ROOT / "inputs_n16_20261128"
RES16 = WS16 / "results"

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


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_prospective_locks() -> tuple[dict, dict, dict]:
    ml_path = RES16 / "METHOD_LOCK.json"
    il_path = RES16 / "IMPLEMENTATION_LOCK.json"
    cat_path = INP16 / "n16_shard_catalog.json"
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


def fetch_url_bytes(url: str, data: bytes | None = None, timeout: int = 45, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N16-RVS/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as err:
            last_err = err
            time.sleep(1.5 * (attempt + 1))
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
        txt = fetch_url_bytes(ARI_TAP_URL, data=post, timeout=45, retries=4).decode("utf-8")
        for row in csv.DictReader(io.StringIO(txt)):
            out[int(row["source_id"])] = row
    return out


class N16Detector:
    """Shared vectorized & per-star detector for real 25,000-star search and 1,400-trial benchmark."""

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

        # Uniform optical frequency grid in search window (decreasing lambda -> increasing nu)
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

        mf_excess_full = np.convolve(ri_hp, self.kern_sum1, mode="same")
        mf_excess = mf_excess_full[SEARCH_SL]
        twin_iqr_s = np.convolve(twin_iqr.astype(np.float64), self.kern_sum1, mode="same")[SEARCH_SL]
        sigma_flux_emp = float(np.median(np.abs(mf_excess - np.median(mf_excess)))) * 1.4826
        noise_floor = np.maximum(twin_iqr_s, max(sigma_flux_emp, med_e / math.sqrt(7.0)))
        z_twin = mf_excess / np.maximum(noise_floor, 1e-6)

        good_s = good[SEARCH_SL]
        return {
            "good": good,
            "good_s": good_s,
            "med_e": med_e,
            "ri_hp_s": ri_hp[SEARCH_SL],
            "z_emp": z_emp,
            "mf_excess": mf_excess,
            "z_twin": z_twin,
            "sigma_flux_emp": max(sigma_flux_emp, 1e-6),
        }

    def core_to_wing_ratio(self, ri_hp_s: np.ndarray, mf_excess: np.ndarray, idx: int, sign: float) -> tuple[float, int]:
        n = len(ri_hp_s)
        lo_l = max(0, idx - 18)
        hi_l = max(0, idx - 9)
        lo_r = min(n, idx + 10)
        hi_r = min(n, idx + 19)
        wings = []
        if hi_l > lo_l:
            wings.append(float(np.median(ri_hp_s[lo_l:hi_l])))
        if hi_r > lo_r:
            wings.append(float(np.median(ri_hp_s[lo_r:hi_r])))
        wing_lvl = float(np.mean([abs(w) for w in wings])) if wings else 0.0
        amp = sign * float(mf_excess[idx])
        ratio = amp / max(wing_lvl, 0.005)
        c_lo = max(0, idx - 2)
        c_hi = min(n, idx + 3)
        n_core_same_sign = int(np.sum(sign * ri_hp_s[c_lo:c_hi] > 0.0))
        return ratio, n_core_same_sign

    def evaluate_g1_g3(self, resp: dict) -> tuple[bool, dict, bool, dict]:
        ch = self.ml["channels"]
        good_s = resp["good_s"]
        z_emp = resp["z_emp"]
        z_twin = resp["z_twin"]
        mf_ex = resp["mf_excess"]
        ri_hp_s = resp["ri_hp_s"]

        # G1 emission outside Ca II cores
        mask_g1 = good_s & (~self.caii_s)
        z_g1_arr = np.where(mask_g1, z_emp, -999.0)
        p = int(np.argmax(z_g1_arr))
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
            "idx": p,
            "lam_nm": float(LAM_SEARCH[p]),
            "z_emp": float(z_emp[p]),
            "z_twin": float(z_twin[p]),
            "excess": float(mf_ex[p]),
            "core_to_wing": float(g1_c2w),
            "n_core": g1_ncore,
        }

        # G3 sharp absorption outside Ca II, Paschen, and 862.3 nm DIB
        mask_g3 = good_s & (~self.caii_s) & (~self.paschen_s) & (~self.dib_s)
        z_g3_arr = np.where(mask_g3, z_emp, +999.0)
        q = int(np.argmin(z_g3_arr))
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
            "idx": q,
            "lam_nm": float(LAM_SEARCH[q]),
            "z_emp": float(z_emp[q]),
            "z_twin": float(z_twin[q]),
            "depth": float(-mf_ex[q]),
            "core_to_wing": float(g3_c2w),
            "n_core": g3_ncore,
        }
        return g1_ok, g1_info, g3_ok, g3_info

    def batch_comb_g2(self, z_emp_batch: np.ndarray, mask_g1_batch: np.ndarray) -> list[dict]:
        """Vectorized G2 comb scan over a batch of stars (shape B x 2101)."""
        ch = self.ml["channels"]
        clip_lim = float(ch["G2_single_clip_z"])
        b_size = z_emp_batch.shape[0]
        l_nu = len(self.nu_grid)

        # Map each star onto uniform optical frequency grid
        z_clip = np.clip(z_emp_batch, -clip_lim, clip_lim) * mask_g1_batch.astype(np.float64)
        z_rev = z_clip[:, ::-1]
        m_rev = mask_g1_batch[:, ::-1].astype(np.float64)

        idx_hi = np.searchsorted(self.nu_src, self.nu_grid, side="right")
        idx_hi = np.clip(idx_hi, 1, len(self.nu_src) - 1)
        idx_lo = idx_hi - 1
        w_r = (self.nu_grid - self.nu_src[idx_lo]) / np.maximum(self.nu_src[idx_hi] - self.nu_src[idx_lo], 1e-12)
        w_l = 1.0 - w_r

        z_nu = (z_rev[:, idx_lo] * w_l + z_rev[:, idx_hi] * w_r).astype(np.float32)
        m_nu = ((m_rev[:, idx_lo] > 0.5) & (m_rev[:, idx_hi] > 0.5)).astype(np.float32)
        z_nu *= m_nu

        best_raw = np.full(b_size, -99.0, dtype=np.float64)
        best_p = np.zeros(b_size, dtype=int)
        best_phi = np.zeros(b_size, dtype=int)
        null_samples: list[np.ndarray] = []

        for k_i, p in enumerate(self.periods):
            p_int = int(p)
            nf = (l_nu + p_int - 1) // p_int
            pad = nf * p_int - l_nu
            zp = np.pad(z_nu, ((0, 0), (0, pad))) if pad else z_nu
            mp = np.pad(m_nu, ((0, 0), (0, pad))) if pad else m_nu
            sums = zp.reshape(b_size, nf, p_int).sum(axis=1)
            cnts = mp.reshape(b_size, nf, p_int).sum(axis=1)
            zc = np.where(cnts >= 5.0, sums / np.sqrt(np.maximum(cnts, 1.0)), np.nan)
            if k_i % 3 == 0:
                null_samples.append(zc[:, ::2])
            row_max = np.nanmax(np.where(np.isfinite(zc), zc, -99.0), axis=1)
            phi_max = np.nanargmax(np.where(np.isfinite(zc), zc, -99.0), axis=1)
            better = row_max > best_raw
            best_raw[better] = row_max[better]
            best_p[better] = p_int
            best_phi[better] = phi_max[better]

        samp_mat = np.concatenate(null_samples, axis=1)
        med = np.nanmedian(samp_mat, axis=1)
        mad = np.nanmedian(np.abs(samp_mat - med[:, None]), axis=1) * 1.4826
        z_comb_emp = (best_raw - med) / np.maximum(mad, 0.8)

        results = []
        z_min_g2 = float(ch["G2_comb_z_min"])
        min_t25 = int(ch["G2_min_teeth_ge_2p5"])
        min_2nd = float(ch["G2_second_tooth_min"])

        for i in range(b_size):
            p_int = int(best_p[i])
            phi_int = int(best_phi[i])
            teeth = z_nu[i, phi_int::p_int]
            t_mask = m_nu[i, phi_int::p_int] > 0.5
            valid_teeth = np.sort(teeth[t_mask])
            n_t = len(valid_teeth)
            n_ge_25 = int(np.sum(valid_teeth >= 2.5)) if n_t else 0
            second_t = float(valid_teeth[-2]) if n_t >= 2 else -99.0
            ok = bool(
                n_t >= 5
                and z_comb_emp[i] >= z_min_g2
                and best_raw[i] >= z_min_g2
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
        """Ablated single-line twin-subtracted baseline without fe-CR gate, CaII/Paschen/DIB masks, sharpness, or G2 comb."""
        ch = self.ml["channels"]
        valid = np.isfinite(fl) & np.isfinite(fe) & (fe > 0.0) & (fl > -0.5) & (fl < 5.0)
        med_e = float(np.median(fe[valid])) if np.any(valid) else 0.05
        ri = np.where(valid, fl.astype(np.float64) - twin_med.astype(np.float64), 0.0)
        ri_hp = ri - np.convolve(ri, self.bk, mode="same")
        mf = np.convolve(ri_hp, self.kern_l2, mode="same") / max(med_e, 1e-4)
        # Apply same empirical MAD normalization over interior so single-line threshold 8.5 / -9.5 is apples-to-apples
        mf_s = mf[SEARCH_SL]
        med_mf = float(np.median(mf_s))
        mad_mf = float(np.median(np.abs(mf_s - med_mf))) * 1.4826
        z_cls = (mf_s - med_mf) / max(mad_mf, 1e-6)
        valid_s = valid[SEARCH_SL]
        vals = np.where(valid_s, z_cls, 0.0)
        return float(np.max(vals)) >= float(ch["G1_z_min"]), float(np.min(vals)) <= float(ch["G3_z_max"])


def compute_laser_sensitivity(star: dict, sigma_flux_emp: float) -> tuple[float, float, float, float]:
    mag = star["grvs_mag"]
    if not math.isfinite(mag):
        mag = star["phot_rp_mean_mag"]
    if not math.isfinite(mag):
        mag = star["phot_g_mean_mag"] - 0.5 if math.isfinite(star["phot_g_mean_mag"]) else 12.0
    # Gaia RVS 858 nm continuum flux zero point: ~9.57e-10 W m^-2 nm^-1 at mag=0
    f_lam_star = 9.57e-10 * (10.0 ** (-0.4 * mag))
    f_min = (8.5 * sigma_flux_emp) * (math.sqrt(2.0 * math.pi) * 0.0315) * f_lam_star
    d_pc = 1000.0 / max(star["parallax"], 0.05)
    d_m = d_pc * 3.08567758e16
    l_iso_w = 4.0 * math.pi * (d_m ** 2) * f_min
    p_tx_kw = f_min * 8.606e-15 * (d_m ** 2) / 1000.0
    return f_min, p_tx_kw, l_iso_w, d_pc


def main() -> int:
    t_start = time.time()
    ml, il, cat = verify_prospective_locks()
    target_stars = int(ml["target_stars"])
    hyg = ml["hygiene"]
    n_px = len(LAM_IN)

    X = np.empty((target_stars, n_px), dtype=np.float32)
    E = np.empty((target_stars, n_px), dtype=np.float32)
    stars_meta: list[dict] = []
    seen_sids: set[int] = set()

    stats = {
        "shards_streamed": 0,
        "total_compressed_bytes_streamed": 0,
        "total_uncompressed_bytes_streamed": 0,
        "total_rows_scanned": 0,
        "rejected_lmc_smc": 0,
        "rejected_hygiene": 0,
        "rejected_extragalactic_or_no_plx": 0,
    }

    print(f"[Phase A] Streaming Gaia DR3 RVS shards purely in RAM until {target_stars} clean MW stars...", flush=True)
    for shard in cat["shards"]:
        if len(stars_meta) >= target_stars:
            break
        raw_gz = fetch_url_bytes(shard["url"], timeout=45, retries=3)
        md5_obs = hashlib.md5(raw_gz).hexdigest()
        if md5_obs != shard["md5"]:
            raise RuntimeError(f"MD5 mismatch for {shard['filename']}: {md5_obs} != {shard['md5']}")
        stats["shards_streamed"] += 1
        stats["total_compressed_bytes_streamed"] += len(raw_gz)

        with gzip.GzipFile(fileobj=io.BytesIO(raw_gz)) as gz:
            uncomp = gz.read()
        stats["total_uncompressed_bytes_streamed"] += len(uncomp)

        text_lines = [ln for ln in uncomp.decode("utf-8").splitlines() if not ln.startswith("#")]
        cands: list[tuple[int, dict, np.ndarray, np.ndarray, float, int]] = []
        for row in csv.DictReader(text_lines):
            stats["total_rows_scanned"] += 1
            sid = int(row["source_id"])
            if sid in seen_sids:
                continue
            seen_sids.add(sid)

            ra = float(row["ra"])
            dec = float(row["dec"])
            if ang_sep_deg(ra, dec, LMC_RA, LMC_DEC) <= LMC_RAD or ang_sep_deg(ra, dec, SMC_RA, SMC_DEC) <= SMC_RAD:
                stats["rejected_lmc_smc"] += 1
                continue

            tr = int(row["combined_transits"])
            if tr < int(hyg["min_combined_transits"]):
                stats["rejected_hygiene"] += 1
                continue

            fl = np.fromstring(row["flux"].strip("[]"), sep=",", dtype=np.float32)[INNER_SL]
            fe = np.fromstring(row["flux_error"].strip("[]"), sep=",", dtype=np.float32)[INNER_SL]
            m = np.isfinite(fl) & np.isfinite(fe) & (fe > 0.0) & (fl > -0.5) & (fl < 5.0)
            n_val = int(np.sum(m))
            if n_val < int(hyg["min_valid_inner_px"]):
                stats["rejected_hygiene"] += 1
                continue
            med_snr = float(np.median(fl[m] / fe[m]))
            if not math.isfinite(med_snr) or med_snr < float(hyg["min_med_snr"]):
                stats["rejected_hygiene"] += 1
                continue

            cands.append((sid, row, fl, fe, med_snr, n_val))

        if not cands:
            continue

        tap_map = query_ari_tap([c[0] for c in cands])
        for sid, row, fl, fe, med_snr, n_val in cands:
            if len(stars_meta) >= target_stars:
                break
            trow = tap_map.get(sid)
            if trow is None:
                stats["rejected_extragalactic_or_no_plx"] += 1
                continue
            if trow.get("in_qso_candidates") in ("1", "true", "True") or trow.get("in_galaxy_candidates") in ("1", "true", "True"):
                stats["rejected_extragalactic_or_no_plx"] += 1
                continue
            plx = ffloat(trow.get("parallax", ""))
            if not math.isfinite(plx) or plx <= float(hyg["min_parallax_mas"]):
                stats["rejected_extragalactic_or_no_plx"] += 1
                continue

            idx_acc = len(stars_meta)
            X[idx_acc] = fl
            E[idx_acc] = fe

            teff = ffloat(trow.get("teff_gspspec", ""))
            if not math.isfinite(teff):
                teff = ffloat(trow.get("teff_gspphot", ""))
            logg = ffloat(trow.get("logg_gspspec", ""))
            if not math.isfinite(logg):
                logg = ffloat(trow.get("logg_gspphot", ""))
            mh = ffloat(trow.get("mh_gspspec", ""))
            if not math.isfinite(mh):
                mh = ffloat(trow.get("mh_gspphot", ""))

            stars_meta.append({
                "idx": idx_acc,
                "source_id": sid,
                "shard": shard["filename"],
                "ra": float(row["ra"]),
                "dec": float(row["dec"]),
                "l": ffloat(trow.get("l", "")),
                "b": ffloat(trow.get("b", "")),
                "parallax": plx,
                "parallax_error": ffloat(trow.get("parallax_error", "")),
                "phot_g_mean_mag": ffloat(trow.get("phot_g_mean_mag", "")),
                "phot_rp_mean_mag": ffloat(trow.get("phot_rp_mean_mag", "")),
                "grvs_mag": ffloat(trow.get("grvs_mag", "")),
                "bp_rp": ffloat(trow.get("bp_rp", "")),
                "teff": teff,
                "logg": logg,
                "mh": mh,
                "radial_velocity": ffloat(trow.get("radial_velocity", "")),
                "radial_velocity_error": ffloat(trow.get("radial_velocity_error", "")),
                "vbroad": ffloat(trow.get("vbroad", "")),
                "ruwe": ffloat(trow.get("ruwe", "")),
                "non_single_star": int(float(trow.get("non_single_star") or 0)),
                "rv_expected_sig_to_noise": ffloat(trow.get("rv_expected_sig_to_noise", "")),
                "classlabel_espels": trow.get("classlabel_espels", "") or "",
                "ew_espels_halpha": ffloat(trow.get("ew_espels_halpha", "")),
                "combined_transits": int(row["combined_transits"]),
                "combined_ccds": int(row["combined_ccds"]),
                "deblended_ccds": int(row["deblended_ccds"]),
                "med_snr": med_snr,
                "n_valid_inner_px": n_val,
            })

        if stats["shards_streamed"] % 15 == 0 or len(stars_meta) >= target_stars:
            print(
                f"  Streamed {stats['shards_streamed']:3d} shards | {len(stars_meta):5d}/{target_stars} MW stars | "
                f"{stats['total_compressed_bytes_streamed']/1e6:7.1f} MB gz",
                flush=True,
            )

    if len(stars_meta) != target_stars:
        raise RuntimeError(f"Only acquired {len(stars_meta)}/{target_stars} stars across {stats['shards_streamed']} shards")

    # Phase B: Global 25,000-Star Spectral-Twin Manifold (16-mode SVD + cKDTree k=25)
    t_b = time.time()
    print("[Phase B] Building 25,000-star 16-mode spectral manifold & cKDTree(k=25)...", flush=True)
    Xw = np.where(np.isfinite(X) & (X > -0.5) & (X < 5.0), X, 1.0).astype(np.float32)
    mu = np.median(Xw, axis=0).astype(np.float64)
    cov = np.zeros((n_px, n_px), dtype=np.float64)
    for b0 in range(0, target_stars, 1000):
        xc = Xw[b0 : b0 + 1000].astype(np.float64) - mu
        cov += xc.T @ xc
    evals, evecs = np.linalg.eigh(cov)
    n_modes = int(ml["manifold"]["svd_modes"])
    Vt = evecs[:, -n_modes:][:, ::-1].T
    coords = ((Xw.astype(np.float64) - mu) @ Vt.T).astype(np.float32)
    k_twins = int(ml["manifold"]["knn_twins"])
    tree = cKDTree(coords)
    _, nn_all = tree.query(coords, k=k_twins + 1, workers=-1)
    nn_idx = nn_all[:, 1:]
    print(f"  Manifold & LOO kNN ready in {time.time()-t_b:.2f}s", flush=True)

    # Phase C: 3-Channel Search (G1, G2, G3) over all 25,000 stars
    t_c = time.time()
    print("[Phase C] Scanning all 25,000 MW stars across G1 (laser), G2 (comb), G3 (abs)...", flush=True)
    det = N16Detector(ml)
    triggers: list[dict] = []
    cutout_dict: dict[str, np.ndarray] = {"lam_in": LAM_IN, "lam_search": LAM_SEARCH}

    star_csv_path = RES16 / "N16_STAR_SUMMARY.csv"
    star_fields = [
        "source_id", "ra", "dec", "l", "b", "parallax_mas", "dist_pc", "phot_g_mag", "grvs_mag",
        "bp_rp", "teff_k", "logg", "mh", "ruwe", "combined_transits", "deblended_ccds",
        "med_snr", "sigma_flux_emp", "f_min_w_m2", "p_tx_10m_kw", "l_iso_w",
        "g1_max_z", "g1_lam_nm", "g2_comb_z", "g2_df_ghz", "g3_min_z", "g3_lam_nm", "triggered_channels",
    ]
    star_rows_out: list[list] = []

    p_tx_list, f_min_list, l_iso_list, sig_emp_list = [], [], [], []
    trig_counts = {"G1_NIR_850NM_LASER": 0, "G2_NIR_OPTICAL_FREQUENCY_COMB": 0, "G3_ANOMALOUS_SHARP_ABSORPTION": 0}
    trig_star_indices: set[int] = set()

    batch_size = 500
    for b0 in range(0, target_stars, batch_size):
        b1 = min(target_stars, b0 + batch_size)
        bsz = b1 - b0
        nbrs = Xw[nn_idx[b0:b1]]
        twin_med_b = np.median(nbrs, axis=1)
        q75, q25 = np.percentile(nbrs, [75, 25], axis=1)
        twin_iqr_b = (0.7413 * (q75 - q25)).astype(np.float32)

        resps = []
        z_emp_b = np.empty((bsz, len(LAM_SEARCH)), dtype=np.float64)
        mask_g1_b = np.empty((bsz, len(LAM_SEARCH)), dtype=bool)
        for j in range(bsz):
            i = b0 + j
            r_obj = det.prepare_star_response(X[i], E[i], twin_med_b[j], twin_iqr_b[j])
            resps.append(r_obj)
            z_emp_b[j] = r_obj["z_emp"]
            mask_g1_b[j] = r_obj["good_s"] & (~det.caii_s)

        g2_b = det.batch_comb_g2(z_emp_b, mask_g1_b)

        for j in range(bsz):
            i = b0 + j
            st = stars_meta[i]
            r_obj = resps[j]
            g1_ok, g1_info, g3_ok, g3_info = det.evaluate_g1_g3(r_obj)
            g2_info = g2_b[j]
            g2_ok = g2_info["ok"]

            f_min, p_tx_kw, l_iso_w, d_pc = compute_laser_sensitivity(st, r_obj["sigma_flux_emp"])
            p_tx_list.append(p_tx_kw)
            f_min_list.append(f_min)
            l_iso_list.append(l_iso_w)
            sig_emp_list.append(r_obj["sigma_flux_emp"])

            chans = []
            if g1_ok:
                chans.append("G1_NIR_850NM_LASER")
            if g2_ok:
                chans.append("G2_NIR_OPTICAL_FREQUENCY_COMB")
            if g3_ok:
                chans.append("G3_ANOMALOUS_SHARP_ABSORPTION")

            if chans:
                trig_star_indices.add(i)
                sid = st["source_id"]
                cutout_dict[f"trig_{sid}_fl"] = X[i]
                cutout_dict[f"trig_{sid}_fe"] = E[i]
                cutout_dict[f"trig_{sid}_twin"] = twin_med_b[j].astype(np.float32)
                cutout_dict[f"trig_{sid}_iqr"] = twin_iqr_b[j]
                cutout_dict[f"trig_{sid}_zemp"] = r_obj["z_emp"].astype(np.float32)

                for ch_name in chans:
                    trig_counts[ch_name] += 1
                    if ch_name == "G1_NIR_850NM_LASER":
                        lam_t, z_t, z_tw, ex_t = g1_info["lam_nm"], g1_info["z_emp"], g1_info["z_twin"], g1_info["excess"]
                        extra = f"c2w={g1_info['core_to_wing']:.2f};ncore={g1_info['n_core']}"
                    elif ch_name == "G2_NIR_OPTICAL_FREQUENCY_COMB":
                        lam_t, z_t, z_tw, ex_t = float(LAM_SEARCH[g2_info["phi_idx"]]), g2_info["z_comb_emp"], g2_info["z_comb_raw"], 0.0
                        extra = f"df_ghz={g2_info['df_ghz']:.0f};nt={g2_info['n_teeth']};n25={g2_info['n_teeth_ge_2p5']};t2={g2_info['second_tooth_z']:.2f}"
                    else:
                        lam_t, z_t, z_tw, ex_t = g3_info["lam_nm"], g3_info["z_emp"], g3_info["z_twin"], -g3_info["depth"]
                        extra = f"c2w={g3_info['core_to_wing']:.2f};ncore={g3_info['n_core']}"

                    triggers.append({
                        "trigger_id": f"N16_{sid}_{ch_name[:2]}",
                        "source_id": sid,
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

            star_rows_out.append([
                st["source_id"], f"{st['ra']:.5f}", f"{st['dec']:.5f}", f"{st['l']:.4f}", f"{st['b']:.4f}",
                f"{st['parallax']:.4f}", f"{d_pc:.2f}",
                f"{st['phot_g_mean_mag']:.3f}" if math.isfinite(st["phot_g_mean_mag"]) else "",
                f"{st['grvs_mag']:.3f}" if math.isfinite(st["grvs_mag"]) else "",
                f"{st['bp_rp']:.3f}" if math.isfinite(st["bp_rp"]) else "",
                f"{st['teff']:.1f}" if math.isfinite(st["teff"]) else "",
                f"{st['logg']:.2f}" if math.isfinite(st["logg"]) else "",
                f"{st['mh']:.2f}" if math.isfinite(st["mh"]) else "",
                f"{st['ruwe']:.3f}" if math.isfinite(st["ruwe"]) else "",
                st["combined_transits"], st["deblended_ccds"], f"{st['med_snr']:.2f}",
                f"{r_obj['sigma_flux_emp']:.5f}", f"{f_min:.3e}", f"{p_tx_kw:.3f}", f"{l_iso_w:.3e}",
                f"{g1_info['z_emp']:.2f}", f"{g1_info['lam_nm']:.2f}",
                f"{g2_info['z_comb_emp']:.2f}", f"{g2_info['df_ghz']:.0f}",
                f"{g3_info['z_emp']:.2f}", f"{g3_info['lam_nm']:.2f}",
                "|".join(chans) if chans else "NONE",
            ])

    with star_csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(star_fields)
        w.writerows(star_rows_out)

    trig_csv_path = RES16 / "N16_STAGE2_TRIGGERS.csv"
    trig_fields = [
        "trigger_id", "source_id", "channel", "ra", "dec", "l", "b", "parallax_mas", "dist_pc",
        "phot_g_mag", "bp_rp", "teff_k", "logg", "mh", "ruwe", "non_single_star",
        "radial_velocity_error", "combined_transits", "combined_ccds", "deblended_ccds",
        "classlabel_espels", "ew_espels_halpha", "peak_lam_nm", "z_emp", "z_twin_or_raw",
        "flux_excess", "p_tx_10m_kw", "details",
    ]
    with trig_csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=trig_fields)
        w.writeheader()
        for t in triggers:
            w.writerow(t)

    print(
        f"  Phase C finished in {time.time()-t_c:.2f}s: {len(triggers)} triggers "
        f"(G1={trig_counts['G1_NIR_850NM_LASER']}, G2={trig_counts['G2_NIR_OPTICAL_FREQUENCY_COMB']}, G3={trig_counts['G3_ANOMALOUS_SHARP_ABSORPTION']})",
        flush=True,
    )

    # Phase D: 1,400-Trial Real-Data Head-to-Head Benchmark across 25 diverse non-trigger stars
    t_d = time.time()
    print("[Phase D] Running 1,400-trial real-data head-to-head benchmark (N16 vs Classical)...", flush=True)
    rng = np.random.default_rng(1620261128)
    clean_pool = [i for i in range(target_stars) if i not in trig_star_indices]
    # Stratify by med_snr across clean stars
    clean_pool.sort(key=lambda idx: stars_meta[idx]["med_snr"])
    step_b = len(clean_pool) // 25
    bench_idx = [clean_pool[k * step_b + step_b // 2] for k in range(25)]

    # Precompute neighbor medians/IQRs for the 25 benchmark stars
    bench_nbr_fl = Xw[nn_idx[bench_idx]]
    bench_twin_med = np.median(bench_nbr_fl, axis=1)
    bq75, bq25 = np.percentile(bench_nbr_fl, [75, 25], axis=1)
    bench_twin_iqr = (0.7413 * (bq75 - bq25)).astype(np.float32)

    trials_spec = [
        ("G1_NIR_850NM_LASER", 400, "positive"),
        ("G2_NIR_FREQUENCY_COMB", 400, "positive"),
        ("G3_SHARP_ABSORPTION", 200, "positive"),
        ("SINGLE_TRANSIT_COSMIC_RAY", 150, "negative"),
        ("CAII_CHROMOSPHERIC_EMISSION", 150, "negative"),
        ("BROAD_PASCHEN_OR_DIB", 100, "negative"),
    ]

    bench_summary = []
    px_idx_in = np.arange(len(LAM_IN), dtype=np.float64)
    lsf_sig = float(ml["manifold"]["lsf_sigma_px"])
    showcase_saved = {"g1": False, "g2": False, "cr": False}

    for kind, n_trials, polarity in trials_spec:
        n16_hits = 0
        cls_hits = 0
        batch_z_g2 = []
        batch_m_g2 = []

        for t_i in range(n_trials):
            bi = t_i % 25
            si = bench_idx[bi]
            fl_t = X[si].copy()
            fe_t = E[si].copy()
            tm = bench_twin_med[bi]
            tq = bench_twin_iqr[bi]
            valid_t = np.isfinite(fl_t) & np.isfinite(fe_t) & (fe_t > 0)
            med_e = float(np.median(fe_t[valid_t]))
            n_tr = max(6, stars_meta[si]["combined_transits"])

            if kind == "G1_NIR_850NM_LASER":
                while True:
                    w0 = float(rng.uniform(848.2, 867.8))
                    if all(abs(w0 - c0) > 0.55 for c0 in CAII_VAC_NM):
                        break
                amp = float(max(rng.uniform(0.08, 0.45), rng.uniform(10.0, 20.0) * med_e))
                p0 = (w0 - 847.0) / 0.01
                fl_t += (amp * np.exp(-0.5 * ((px_idx_in - p0) / lsf_sig) ** 2)).astype(np.float32)

            elif kind == "G2_NIR_FREQUENCY_COMB":
                resp0 = det.prepare_star_response(fl_t, fe_t, tm, tq)
                df_ghz = float(rng.uniform(380.0, 950.0))
                nu_start = float(rng.uniform(345.3e3, 345.9e3))
                # Sub-threshold teeth (strictly < 8.5 single-line threshold; detectable only by G2 comb stack)
                k_teeth = 0
                while True:
                    nu_k = nu_start + k_teeth * df_ghz
                    k_teeth += 1
                    w_k = C_NM_GHZ / nu_k
                    if w_k < 848.0:
                        break
                    if w_k <= 868.0 and all(abs(w_k - c0) > 0.55 for c0 in CAII_VAC_NM):
                        amp_k = float(rng.uniform(4.8, 6.4) * resp0["sigma_flux_emp"] * math.sqrt(2.0))
                        p0 = (w_k - 847.0) / 0.01
                        fl_t += (amp_k * np.exp(-0.5 * ((px_idx_in - p0) / lsf_sig) ** 2)).astype(np.float32)

            elif kind == "G3_SHARP_ABSORPTION":
                while True:
                    w0 = float(rng.uniform(848.2, 867.8))
                    if all(abs(w0 - c0) > 0.55 for c0 in CAII_VAC_NM) and all(abs(w0 - p0) > 0.45 for p0 in PASCHEN_VAC_NM) and not (861.3 <= w0 <= 863.4):
                        break
                amp = float(max(rng.uniform(0.11, 0.35), rng.uniform(11.0, 20.0) * med_e))
                p0 = (w0 - 847.0) / 0.01
                fl_t -= (amp * np.exp(-0.5 * ((px_idx_in - p0) / lsf_sig) ** 2)).astype(np.float32)

            elif kind == "SINGLE_TRANSIT_COSMIC_RAY":
                w0 = float(rng.uniform(848.5, 867.5))
                p0 = (w0 - 847.0) / 0.01
                delta_mean = float(rng.uniform(0.30, 1.50))
                prof = delta_mean * np.exp(-0.5 * ((px_idx_in - p0) / float(rng.uniform(1.5, 3.2))) ** 2)
                fl_t += prof.astype(np.float32)
                # Real Gaia DR3 error inflation: single transit spike inflates flux_error by sqrt(N_tr - 1) * delta
                fe_t = np.sqrt(fe_t.astype(np.float64) ** 2 + (prof ** 2) * (n_tr - 1) / float(n_tr)).astype(np.float32)

            elif kind == "CAII_CHROMOSPHERIC_EMISSION":
                w0 = float(rng.choice(CAII_VAC_NM) + rng.uniform(-0.18, 0.18))
                p0 = (w0 - 847.0) / 0.01
                amp = float(rng.uniform(0.55, 1.05))
                sig_c = float(rng.uniform(4.0, 8.0))
                fl_t += (amp * np.exp(-0.5 * ((px_idx_in - p0) / sig_c) ** 2)).astype(np.float32)

            elif kind == "BROAD_PASCHEN_OR_DIB":
                if rng.random() < 0.5:
                    w0 = float(rng.choice([850.483, 854.773, 860.075, 866.740]))
                    p0 = (w0 - 847.0) / 0.01
                    amp = float(rng.uniform(0.12, 0.35))
                    sig_b = float(rng.uniform(25.0, 55.0))
                    fl_t += (amp * np.exp(-0.5 * ((px_idx_in - p0) / sig_b) ** 2)).astype(np.float32)
                else:
                    w0 = float(rng.uniform(862.0, 862.5))
                    p0 = (w0 - 847.0) / 0.01
                    amp = float(rng.uniform(0.12, 0.30))
                    sig_b = float(rng.uniform(15.0, 30.0))
                    fl_t -= (amp * np.exp(-0.5 * ((px_idx_in - p0) / sig_b) ** 2)).astype(np.float32)

            resp = det.prepare_star_response(fl_t, fe_t, tm, tq)
            g1_ok, _, g3_ok, _ = det.evaluate_g1_g3(resp)
            cls_em, cls_ab = det.classical_baseline_flags(fl_t, fe_t, tm)

            if kind == "G2_NIR_FREQUENCY_COMB":
                batch_z_g2.append(resp["z_emp"])
                batch_m_g2.append(resp["good_s"] & (~det.caii_s))
                if cls_em:
                    cls_hits += 1
                if not showcase_saved["g2"] and t_i == 2:
                    cutout_dict["bench_g2_fl"] = fl_t
                    cutout_dict["bench_g2_twin"] = tm
                    cutout_dict["bench_g2_zemp"] = resp["z_emp"].astype(np.float32)
                    showcase_saved["g2"] = True
            else:
                if kind in ("G1_NIR_850NM_LASER", "SINGLE_TRANSIT_COSMIC_RAY", "CAII_CHROMOSPHERIC_EMISSION"):
                    if g1_ok:
                        n16_hits += 1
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
                        n16_hits += 1
                    if cls_ab:
                        cls_hits += 1
                else:  # BROAD_PASCHEN_OR_DIB
                    if g1_ok or g3_ok:
                        n16_hits += 1
                    if cls_em or cls_ab:
                        cls_hits += 1

        if kind == "G2_NIR_FREQUENCY_COMB":
            g2_res = det.batch_comb_g2(np.vstack(batch_z_g2), np.vstack(batch_m_g2))
            n16_hits = sum(1 for r in g2_res if r["ok"])

        bench_summary.append({
            "trial_class": kind,
            "polarity": polarity,
            "n_trials": n_trials,
            "n16_detections": n16_hits,
            "n16_rate": round(n16_hits / float(n_trials), 4),
            "classical_detections": cls_hits,
            "classical_rate": round(cls_hits / float(n_trials), 4),
        })
        print(
            f"  Benchmark {kind:28s}: N16={n16_hits:3d}/{n_trials} ({n16_hits/n_trials*100:5.2f}%) vs "
            f"Classical={cls_hits:3d}/{n_trials} ({cls_hits/n_trials*100:5.2f}%)",
            flush=True,
        )

    bench_csv = RES16 / "N16_INJECTION_BENCHMARK.csv"
    with bench_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["trial_class", "polarity", "n_trials", "n16_detections", "n16_rate", "classical_detections", "classical_rate"])
        w.writeheader()
        for b in bench_summary:
            w.writerow(b)

    np.savez_compressed(RES16 / "n16_cutouts.npz", **cutout_dict)

    # Aggregate physical demographics
    teff_arr = np.array([s["teff"] for s in stars_meta], dtype=float)
    gmag_arr = np.array([s["phot_g_mean_mag"] for s in stars_meta], dtype=float)
    bprp_arr = np.array([s["bp_rp"] for s in stars_meta], dtype=float)
    plx_arr = np.array([s["parallax"] for s in stars_meta], dtype=float)
    snr_arr = np.array([s["med_snr"] for s in stars_meta], dtype=float)
    tr_arr = np.array([s["combined_transits"] for s in stars_meta], dtype=float)
    ptx_arr = np.array(p_tx_list, dtype=float)
    sig_arr = np.array(sig_emp_list, dtype=float)
    n_100pc = int(np.sum(plx_arr >= 10.0))
    n_50pc = int(np.sum(plx_arr >= 20.0))
    bmap = {b["trial_class"]: b for b in bench_summary}
    mean_3ch_comp = float((bmap["G1_NIR_850NM_LASER"]["n16_rate"] + bmap["G2_NIR_FREQUENCY_COMB"]["n16_rate"] + bmap["G3_SHARP_ABSORPTION"]["n16_rate"]) / 3.0)

    summary = {
        "campaign": ml["campaign"],
        "strictly_milky_way": True,
        "stars_analyzed": len(stars_meta),
        "spectral_pixels_per_star_raw": 2401,
        "spectral_pixels_total_raw": len(stars_meta) * 2401,
        "inner_spectral_pixels_analyzed": len(stars_meta) * len(LAM_IN),
        "wavelength_range_vacuum_nm": [846.0, 870.0],
        "shards_streamed": stats["shards_streamed"],
        "total_compressed_bytes_streamed": stats["total_compressed_bytes_streamed"],
        "total_uncompressed_bytes_streamed": stats["total_uncompressed_bytes_streamed"],
        "total_compressed_gib_streamed": round(stats["total_compressed_bytes_streamed"] / (1024 ** 3), 4),
        "total_uncompressed_gib_streamed": round(stats["total_uncompressed_bytes_streamed"] / (1024 ** 3), 4),
        "total_rows_scanned": stats["total_rows_scanned"],
        "rejected_lmc_smc": stats["rejected_lmc_smc"],
        "rejected_hygiene": stats["rejected_hygiene"],
        "rejected_extragalactic_or_no_plx": stats["rejected_extragalactic_or_no_plx"],
        "stars_within_100pc": n_100pc,
        "stars_within_50pc": n_50pc,
        "teff_k_quantiles": [round(float(x), 1) for x in np.nanquantile(teff_arr, [0.05, 0.5, 0.95])],
        "gmag_quantiles": [round(float(x), 3) for x in np.nanquantile(gmag_arr, [0.05, 0.5, 0.95])],
        "bprp_quantiles": [round(float(x), 3) for x in np.nanquantile(bprp_arr, [0.05, 0.5, 0.95])],
        "dist_pc_quantiles": [round(float(x), 2) for x in np.quantile(1000.0 / plx_arr, [0.05, 0.5, 0.95])],
        "med_snr_quantiles": [round(float(x), 2) for x in np.quantile(snr_arr, [0.05, 0.5, 0.95])],
        "combined_transits_median": float(np.median(tr_arr)),
        "total_rvs_transits_sum": int(np.sum(tr_arr)),
        "median_sigma_flux_emp": round(float(np.median(sig_arr)), 5),
        "median_p_tx_10m_kw": round(float(np.median(ptx_arr)), 4),
        "p_tx_10m_kw_quantiles": [round(float(x), 4) for x in np.quantile(ptx_arr, [0.01, 0.05, 0.5, 0.95, 0.99])],
        "stage2_triggers_total": len(triggers),
        "stage2_triggers_by_channel": trig_counts,
        "head_to_head_trials": 1400,
        "benchmark": bench_summary,
        "mean_3ch_completeness": round(mean_3ch_comp, 4),
        "elapsed_sec": round(time.time() - t_start, 2),
        "external_contacts": 0,
    }
    (RES16 / "N16_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Spor N16 Phase A-D completed in {summary['elapsed_sec']:.1f}s -> {RES16 / 'N16_ANALYZER_SUMMARY.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
