#!/usr/bin/env python3
"""Spor N17: 100,000-Star Zero-Overlap ESA Gaia DR3 RVS (846-870 nm) RAM-Streamed Analyzer."""
from __future__ import annotations

import csv
import gc
import gzip
import hashlib
import io
import json
import math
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
INP17 = ROOT / "inputs_n17_20261128"
RES17 = WS17 / "results"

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
    ml_path = RES17 / "METHOD_LOCK.json"
    il_path = RES17 / "IMPLEMENTATION_LOCK.json"
    cat_path = INP17 / "n17_shard_catalog.json"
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


def fetch_url_bytes(url: str, data: bytes | None = None, timeout: int = 60, retries: int = 4) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N17-RVS/1.0"})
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
        txt = fetch_url_bytes(ARI_TAP_URL, data=post, timeout=60, retries=4).decode("utf-8")
        for row in csv.DictReader(io.StringIO(txt)):
            out[int(row["source_id"])] = row
    return out


def fetch_and_prefilter_shard(shard: dict, n16_sids: set[int], hyg: dict) -> dict:
    """Download one CDN shard in RAM, check MD5, pre-filter, and query ARI TAP."""
    raw_gz = fetch_url_bytes(shard["url"], timeout=60, retries=4)
    md5_obs = hashlib.md5(raw_gz).hexdigest()
    if md5_obs != shard["md5"]:
        raise RuntimeError(f"MD5 mismatch for {shard['filename']}: {md5_obs} != {shard['md5']}")

    with gzip.GzipFile(fileobj=io.BytesIO(raw_gz)) as gz:
        uncomp = gz.read()

    text_lines = [ln for ln in uncomp.decode("utf-8").splitlines() if not ln.startswith("#")]
    local_stats = {
        "gz_bytes": len(raw_gz),
        "uncomp_bytes": len(uncomp),
        "rows_scanned": 0,
        "rej_n16_overlap": 0,
        "rej_lmc_smc": 0,
        "rej_hygiene": 0,
        "rej_extra_plx": 0,
    }
    cands = []
    for row in csv.DictReader(text_lines):
        local_stats["rows_scanned"] += 1
        sid = int(row["source_id"])
        if sid in n16_sids:
            local_stats["rej_n16_overlap"] += 1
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

        cands.append((sid, row, fl, fe, med_snr, n_val))

    accepted = []
    if cands:
        tap_map = query_ari_tap([c[0] for c in cands])
        for sid, row, fl, fe, med_snr, n_val in cands:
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


class N17Detector:
    """Exact Spor N16 detector methodology with fast float32 G2 comb stacking."""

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

        # Precompute frequency-grid interpolation indices & weights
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
        """Fast float32 G2 comb scan over a batch of stars without inside-loop nanmax overhead."""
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


def main() -> int:
    t0 = time.time()
    ml, il, cat = verify_prospective_locks()
    block_size = int(ml["block_stars"])
    n_blocks = int(ml["num_blocks"])
    target_total = block_size * n_blocks
    hyg = ml["hygiene"]
    n_px = len(LAM_IN)

    # Load all N16 source_ids to guarantee strict 0 overlap
    with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        n16_sids = {int(r["source_id"]) for r in csv.DictReader(fh)}
    n16_sum = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))

    seen_sids: set[int] = set(n16_sids)
    pending: list[tuple[dict, np.ndarray, np.ndarray]] = []
    shard_cursor = 0
    shards_list = cat["shards"]

    tot_stats = {
        "shards_streamed": 0,
        "total_compressed_bytes_streamed": 0,
        "total_uncompressed_bytes_streamed": 0,
        "total_rows_scanned": 0,
        "rejected_n16_overlap": 0,
        "rejected_lmc_smc": 0,
        "rejected_hygiene": 0,
        "rejected_extragalactic_or_no_plx": 0,
    }

    star_csv_path = RES17 / "N17_STAR_SUMMARY.csv"
    star_fields = [
        "source_id", "block_id", "ra", "dec", "l", "b", "parallax_mas", "dist_pc",
        "phot_g_mag", "bp_rp", "teff_k", "ruwe", "combined_transits", "med_snr",
        "p_tx_10m_kw", "g1_max_z", "g1_lam_nm", "g2_comb_z", "g3_min_z", "g3_lam_nm",
        "triggered_channels",
    ]
    star_fh = star_csv_path.open("w", newline="", encoding="utf-8")
    star_writer = csv.writer(star_fh)
    star_writer.writerow(star_fields)

    det = N17Detector(ml)
    triggers: list[dict] = []
    cutout_dict: dict[str, np.ndarray] = {"lam_in": LAM_IN, "lam_search": LAM_SEARCH}
    bench_stars: list[tuple[dict, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = []

    all_teff, all_gmag, all_bprp, all_plx, all_snr, all_tr, all_ptx = [], [], [], [], [], [], []
    block_summaries = []
    trig_counts = {"G1_NIR_850NM_LASER": 0, "G2_NIR_OPTICAL_FREQUENCY_COMB": 0, "G3_ANOMALOUS_SHARP_ABSORPTION": 0}
    total_acc = 0

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for b_id in range(n_blocks):
                tb0 = time.time()
                X = np.empty((block_size, n_px), dtype=np.float32)
                E = np.empty((block_size, n_px), dtype=np.float32)
                stars_meta: list[dict] = []

                # Consume leftover stars from previous chunk first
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

                while len(stars_meta) < block_size:
                    if shard_cursor >= len(shards_list):
                        raise RuntimeError(f"Exhausted {len(shards_list)} shards at block {b_id} ({len(stars_meta)}/{block_size})")
                    batch_shards = shards_list[shard_cursor : min(shard_cursor + 8, len(shards_list))]
                    shard_cursor += len(batch_shards)
                    results_chunk = list(pool.map(lambda sh: fetch_and_prefilter_shard(sh, n16_sids, hyg), batch_shards))

                    for res_sh in results_chunk:
                        st_l = res_sh["stats"]
                        tot_stats["shards_streamed"] += 1
                        tot_stats["total_compressed_bytes_streamed"] += st_l["gz_bytes"]
                        tot_stats["total_uncompressed_bytes_streamed"] += st_l["uncomp_bytes"]
                        tot_stats["total_rows_scanned"] += st_l["rows_scanned"]
                        tot_stats["rejected_n16_overlap"] += st_l["rej_n16_overlap"]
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

                    if tot_stats["shards_streamed"] % 16 == 0 or len(stars_meta) >= block_size:
                        print(
                            f"  [Block {b_id+1}/{n_blocks}] streamed={tot_stats['shards_streamed']:3d} shards | "
                            f"block={len(stars_meta):5d}/{block_size} | total={total_acc + len(stars_meta):6d}/{target_total} | "
                            f"{tot_stats['total_compressed_bytes_streamed']/1e9:.3f} GB gz",
                            flush=True,
                        )

                # Phase B for this 25,000-star megablock
                Xw = np.where(np.isfinite(X) & (X > -0.5) & (X < 5.0), X, 1.0).astype(np.float32)
                mu = np.median(Xw, axis=0).astype(np.float64)
                cov = np.zeros((n_px, n_px), dtype=np.float64)
                for c0 in range(0, block_size, 1000):
                    xc = Xw[c0 : c0 + 1000].astype(np.float64) - mu
                    cov += xc.T @ xc
                _, evecs = np.linalg.eigh(cov)
                n_modes = int(ml["manifold"]["svd_modes"])
                Vt = evecs[:, -n_modes:][:, ::-1].T
                coords = ((Xw.astype(np.float64) - mu) @ Vt.T).astype(np.float32)
                k_twins = int(ml["manifold"]["knn_twins"])
                _, nn_all = cKDTree(coords).query(coords, k=k_twins + 1, workers=-1)
                nn_idx = nn_all[:, 1:]

                # Phase C for this 25,000-star megablock
                b_trig_set: set[int] = set()
                b_g1_vals = []
                b_g2_vals = []
                b_g3_vals = []
                b_trig_count = 0

                for s0 in range(0, block_size, 500):
                    s1 = min(block_size, s0 + 500)
                    bsz = s1 - s0
                    nbrs = Xw[nn_idx[s0:s1]]
                    twin_med_b = np.median(nbrs, axis=1)
                    q75, q25 = np.percentile(nbrs, [75, 25], axis=1)
                    twin_iqr_b = (0.7413 * (q75 - q25)).astype(np.float32)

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

                    for j in range(bsz):
                        i = s0 + j
                        st = stars_meta[i]
                        ro = resps[j]
                        g1_ok, g1_info, g3_ok, g3_info = det.evaluate_g1_g3(ro)
                        g2_info = g2_b[j]
                        g2_ok = g2_info["ok"]

                        _, p_tx_kw, _, d_pc = compute_laser_sensitivity(st, ro["sigma_flux_emp"])
                        all_teff.append(st["teff"])
                        all_gmag.append(st["phot_g_mean_mag"])
                        all_bprp.append(st["bp_rp"])
                        all_plx.append(st["parallax"])
                        all_snr.append(st["med_snr"])
                        all_tr.append(st["combined_transits"])
                        all_ptx.append(p_tx_kw)

                        b_g1_vals.append(g1_info["z_emp"])
                        b_g2_vals.append(g2_info["z_comb_emp"])
                        b_g3_vals.append(g3_info["z_emp"])

                        chans = []
                        if g1_ok:
                            chans.append("G1_NIR_850NM_LASER")
                        if g2_ok:
                            chans.append("G2_NIR_OPTICAL_FREQUENCY_COMB")
                        if g3_ok:
                            chans.append("G3_ANOMALOUS_SHARP_ABSORPTION")

                        if chans:
                            b_trig_set.add(i)
                            sid = st["source_id"]
                            cutout_dict[f"trig_{sid}_fl"] = X[i].copy()
                            cutout_dict[f"trig_{sid}_fe"] = E[i].copy()
                            cutout_dict[f"trig_{sid}_twin"] = twin_med_b[j].astype(np.float32)
                            cutout_dict[f"trig_{sid}_iqr"] = twin_iqr_b[j].copy()
                            cutout_dict[f"trig_{sid}_zemp"] = ro["z_emp"].astype(np.float32)

                            for ch_name in chans:
                                b_trig_count += 1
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
                                    "trigger_id": f"N17_{sid}_{ch_name[:2]}",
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

                        star_writer.writerow([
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

                # Save 10 stratified clean benchmark stars from this megablock
                clean_b = [idx for idx in range(block_size) if idx not in b_trig_set]
                clean_b.sort(key=lambda idx: stars_meta[idx]["med_snr"])
                step_b = len(clean_b) // 10
                pick_idx = [clean_b[k * step_b + step_b // 2] for k in range(10)]
                nbr_pick = Xw[nn_idx[pick_idx]]
                tm_pick = np.median(nbr_pick, axis=1)
                pq75, pq25 = np.percentile(nbr_pick, [75, 25], axis=1)
                tq_pick = (0.7413 * (pq75 - pq25)).astype(np.float32)
                for k, si in enumerate(pick_idx):
                    bench_stars.append((stars_meta[si], X[si].copy(), E[si].copy(), tm_pick[k].copy(), tq_pick[k].copy()))

                total_acc += block_size
                block_summaries.append({
                    "block_id": b_id,
                    "stars": block_size,
                    "triggers": b_trig_count,
                    "med_g1_max_z": round(float(np.median(b_g1_vals)), 3),
                    "med_g2_comb_z": round(float(np.median(b_g2_vals)), 3),
                    "med_g3_min_z": round(float(np.median(b_g3_vals)), 3),
                    "elapsed_sec": round(time.time() - tb0, 2),
                })
                print(
                    f"  [Block {b_id+1}/{n_blocks} DONE in {block_summaries[-1]['elapsed_sec']:.1f}s] "
                    f"triggers={b_trig_count} | cum={total_acc:,}/{target_total:,}",
                    flush=True,
                )

                del X, E, Xw, nn_idx, nn_all, coords, cov
                gc.collect()
    finally:
        star_fh.close()

    # Write Stage 2 triggers CSV
    trig_csv_path = RES17 / "N17_STAGE2_TRIGGERS.csv"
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

    # Phase D: 1,600-Trial Real-Data Head-to-Head Benchmark across 40 diverse stars from all 4 blocks
    print("[Phase D] Running 1,600-trial real-data head-to-head benchmark (40 stars across all 4 blocks)...", flush=True)
    rng = np.random.default_rng(1720261128)
    trials_spec = [
        ("G1_NIR_850NM_LASER", 400, "positive"),
        ("G2_NIR_FREQUENCY_COMB", 400, "positive"),
        ("G3_SHARP_ABSORPTION", 200, "positive"),
        ("SINGLE_TRANSIT_COSMIC_RAY", 200, "negative"),
        ("CAII_CHROMOSPHERIC_EMISSION", 200, "negative"),
        ("BROAD_PASCHEN_OR_DIB", 200, "negative"),
    ]
    bench_summary = []
    px_idx_in = np.arange(n_px, dtype=np.float64)
    lsf_sig = float(ml["manifold"]["lsf_sigma_px"])
    showcase_saved = {"g1": False, "g2": False, "cr": False}

    for kind, n_trials, polarity in trials_spec:
        n17_hits = 0
        cls_hits = 0
        batch_z_g2 = []
        batch_m_g2 = []

        for t_i in range(n_trials):
            st_b, fl0, fe0, tm, tq = bench_stars[t_i % len(bench_stars)]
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
                    n17_hits += 1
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
                    n17_hits += 1
                if cls_ab:
                    cls_hits += 1
            else:
                if g1_ok or g3_ok:
                    n17_hits += 1
                if cls_em or cls_ab:
                    cls_hits += 1

        if kind == "G2_NIR_FREQUENCY_COMB":
            g2_res = det.batch_comb_g2(np.vstack(batch_z_g2), np.vstack(batch_m_g2))
            n17_hits = sum(1 for r in g2_res if r["ok"])

        bench_summary.append({
            "trial_class": kind,
            "polarity": polarity,
            "n_trials": n_trials,
            "n17_detections": n17_hits,
            "n17_rate": round(n17_hits / float(n_trials), 4),
            "classical_detections": cls_hits,
            "classical_rate": round(cls_hits / float(n_trials), 4),
        })
        print(
            f"  Benchmark {kind:28s}: N17={n17_hits:3d}/{n_trials} ({n17_hits/n_trials*100:5.2f}%) vs "
            f"Classical={cls_hits:3d}/{n_trials} ({cls_hits/n_trials*100:5.2f}%)",
            flush=True,
        )

    bench_csv = RES17 / "N17_INJECTION_BENCHMARK.csv"
    with bench_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["trial_class", "polarity", "n_trials", "n17_detections", "n17_rate", "classical_detections", "classical_rate"])
        w.writeheader()
        for b in bench_summary:
            w.writerow(b)

    np.savez_compressed(RES17 / "n17_cutouts.npz", **cutout_dict)

    plx_arr = np.array(all_plx, dtype=float)
    teff_arr = np.array(all_teff, dtype=float)
    gmag_arr = np.array(all_gmag, dtype=float)
    bprp_arr = np.array(all_bprp, dtype=float)
    snr_arr = np.array(all_snr, dtype=float)
    tr_arr = np.array(all_tr, dtype=float)
    ptx_arr = np.array(all_ptx, dtype=float)

    n_100pc = int(np.sum(plx_arr >= 10.0))
    n_50pc = int(np.sum(plx_arr >= 20.0))
    bmap = {b["trial_class"]: b for b in bench_summary}
    mean_3ch_comp = float((bmap["G1_NIR_850NM_LASER"]["n17_rate"] + bmap["G2_NIR_FREQUENCY_COMB"]["n17_rate"] + bmap["G3_SHARP_ABSORPTION"]["n17_rate"]) / 3.0)

    summary = {
        "campaign": ml["campaign"],
        "strictly_milky_way": True,
        "zero_overlap_with_n16": True,
        "stars_analyzed": total_acc,
        "unified_rvs_mw_stars": int(n16_sum["stars_analyzed"]) + total_acc,
        "spectral_pixels_total_raw": total_acc * 2401,
        "unified_spectral_pixels_raw": int(n16_sum["spectral_pixels_total_raw"]) + total_acc * 2401,
        "inner_spectral_pixels_analyzed": total_acc * len(LAM_IN),
        "unified_inner_pixels": int(n16_sum["inner_spectral_pixels_analyzed"]) + total_acc * len(LAM_IN),
        "wavelength_range_vacuum_nm": [846.0, 870.0],
        "shards_streamed": tot_stats["shards_streamed"],
        "unified_shards_streamed": int(n16_sum["shards_streamed"]) + tot_stats["shards_streamed"],
        "total_compressed_bytes_streamed": tot_stats["total_compressed_bytes_streamed"],
        "total_uncompressed_bytes_streamed": tot_stats["total_uncompressed_bytes_streamed"],
        "total_compressed_gib_streamed": round(tot_stats["total_compressed_bytes_streamed"] / (1024 ** 3), 4),
        "total_uncompressed_gib_streamed": round(tot_stats["total_uncompressed_bytes_streamed"] / (1024 ** 3), 4),
        "unified_compressed_gib_streamed": round((int(n16_sum["total_compressed_bytes_streamed"]) + tot_stats["total_compressed_bytes_streamed"]) / (1024 ** 3), 4),
        "total_rows_scanned": tot_stats["total_rows_scanned"],
        "rejected_n16_overlap": tot_stats["rejected_n16_overlap"],
        "rejected_lmc_smc": tot_stats["rejected_lmc_smc"],
        "rejected_hygiene": tot_stats["rejected_hygiene"],
        "rejected_extragalactic_or_no_plx": tot_stats["rejected_extragalactic_or_no_plx"],
        "stars_within_100pc": n_100pc,
        "unified_stars_within_100pc": int(n16_sum["stars_within_100pc"]) + n_100pc,
        "stars_within_50pc": n_50pc,
        "unified_stars_within_50pc": int(n16_sum["stars_within_50pc"]) + n_50pc,
        "teff_k_quantiles": [round(float(x), 1) for x in np.nanquantile(teff_arr, [0.05, 0.5, 0.95])],
        "gmag_quantiles": [round(float(x), 3) for x in np.nanquantile(gmag_arr, [0.05, 0.5, 0.95])],
        "bprp_quantiles": [round(float(x), 3) for x in np.nanquantile(bprp_arr, [0.05, 0.5, 0.95])],
        "dist_pc_quantiles": [round(float(x), 2) for x in np.quantile(1000.0 / plx_arr, [0.05, 0.5, 0.95])],
        "med_snr_quantiles": [round(float(x), 2) for x in np.quantile(snr_arr, [0.05, 0.5, 0.95])],
        "combined_transits_median": float(np.median(tr_arr)),
        "total_rvs_transits_sum": int(np.sum(tr_arr)),
        "unified_rvs_transits_sum": int(n16_sum["total_rvs_transits_sum"]) + int(np.sum(tr_arr)),
        "median_p_tx_10m_kw": round(float(np.median(ptx_arr)), 4),
        "p_tx_10m_kw_quantiles": [round(float(x), 4) for x in np.quantile(ptx_arr, [0.01, 0.05, 0.5, 0.95, 0.99])],
        "megablocks": block_summaries,
        "stage2_triggers_total": len(triggers),
        "stage2_triggers_by_channel": trig_counts,
        "head_to_head_trials": 1600,
        "benchmark": bench_summary,
        "mean_3ch_completeness": round(mean_3ch_comp, 4),
        "elapsed_sec": round(time.time() - t0, 2),
        "external_contacts": 0,
    }
    (RES17 / "N17_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Spor N17 ({total_acc:,} new / {summary['unified_rvs_mw_stars']:,} unified) completed in {summary['elapsed_sec']:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
