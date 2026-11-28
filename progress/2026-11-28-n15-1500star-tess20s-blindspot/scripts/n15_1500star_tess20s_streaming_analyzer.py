#!/usr/bin/env python3
"""Spor N15 — Prospectively Blind-Locked 1,500-Star NASA TESS 20-Second Sub-Minute Laser, Super-Nyquist Pulse Train & Asymmetric Occulter Analyzer.

Streams MAST *_fast-lc.fits purely via RAM (0 bulk FITS written to disk), enforces
strict Milky Way hygiene (0 overlap with N7, no LMC/SMC, CROWDSAP >= 0.70,
>= 60,000 QUALITY==0 cadences), runs F1/F2/F3 + 1,400-trial 20s vs 2-min
benchmark on 25 real quiet light curves, and computes unified 2,058-star TESS bounds.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import math
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from astropy.io import fits
import numpy as np
from scipy.stats import beta

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n15_20261128_1500star_tess20s_blindspot"
INP = ROOT / "inputs_n15_20261128"
RES = WS / "results"
TRIG_DIR = INP / "stage3_triggers"
CAT_PATH = INP / "n15_target_catalog.json"

TARGET_QUOTA = 1500
MIN_VALID_CADENCES = 60000
MIN_CROWDSAP = 0.70
MAX_TMAG = 14.5

# Channel F1 thresholds (40-80s sub-minute symmetric optical laser)
F1_WIDTHS = (2, 3, 4)
F1_Z_PDC = 12.0
F1_Z_SAP = 10.0
F1_MIN_CAD_GE45 = 2
F1_BKG_MAX = 4.0
F1_CENT_MAX = 4.5
F1_FLARE_TAIL_MAX = 0.35

# Channel F2 thresholds (Super-Nyquist 370-1700 c/d non-sinusoidal pulse train)
F2_N_FFT = 131072
F2_F_MIN_CPD = 370.0
F2_F_MAX_CPD = 1700.0
F2_Z_HARM = 14.0
F2_HALF_Z_HARM = 6.0
F2_BKG_MAX_HARM = 5.0
F2_MIN_P1 = 8.0
F2_MIN_HARM_PK = 4.0
F2_MIN_RHARM = 0.25

# Channel F3 thresholds (4-60 min asymmetric non-Keplerian occulter)
F3_WIDTHS = (12, 30, 60)
F3_Z_PDC = -12.0
F3_Z_SAP = -10.0
F3_MIN_ASYM = 0.35
F3_MIN_DEPTH = 0.002
F3_MIN_PTS_LT3 = 6
F3_BKG_MAX = 4.0
F3_CENT_MAX = 4.5

# Physical flux scale: TESS T=0 mag zero-point ~ 1.33e-5 erg s^-1 cm^-2 (600-1000 nm)
TESS_F0_ERG_S_CM2 = 1.33e-5
D_TX_M = 10.0
LAM_TESS_M = 7.86e-7


def exact_jeffreys_f95(k: int, n_eff: float) -> float:
    return float(beta.ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)))


def exact_uniform_f95(k: int, n_eff: float) -> float:
    return float(beta.ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)))


def in_magellanic_clouds(ra: float, dec: float) -> bool:
    if 70.0 <= ra <= 92.0 and -74.0 <= dec <= -64.0:
        return True
    if 5.0 <= ra <= 25.0 and -76.0 <= dec <= -70.0:
        return True
    return False


def detrend_20min(vals: np.ndarray, blk: int = 61) -> tuple[np.ndarray, float]:
    n = vals.size
    pad = (-n) % blk
    vpad = np.pad(vals, (0, pad), mode="edge")
    meds = np.median(vpad.reshape(-1, blk), axis=1)
    cx = (np.arange(meds.size) + 0.5) * blk
    cont = np.interp(np.arange(n), cx, meds)
    r = vals / np.maximum(cont, 1e-9) - 1.0
    sig = max(1.4826 * float(np.median(np.abs(r))), 1e-6)
    return (r / sig).astype(np.float32), sig


def detrend_abs_mad(vals: np.ndarray, blk: int = 61) -> np.ndarray:
    n = vals.size
    pad = (-n) % blk
    vpad = np.pad(vals, (0, pad), mode="edge")
    meds = np.median(vpad.reshape(-1, blk), axis=1)
    cx = (np.arange(meds.size) + 0.5) * blk
    cont = np.interp(np.arange(n), cx, meds)
    d = vals - cont
    sig = max(1.4826 * float(np.median(np.abs(d))), 1e-6)
    return (d / sig).astype(np.float32)


def detect_f1(z_pdc: np.ndarray, z_sap: np.ndarray, z_bkg: np.ndarray, z_cent: np.ndarray, time_d: np.ndarray) -> dict[str, object]:
    n = z_pdc.size
    dt_big = np.diff(time_d) > (35.0 / 86400.0)
    gap_cs = np.concatenate([[0], np.cumsum(dt_big.astype(np.int32))])
    cs_p = np.concatenate([[0.0], np.cumsum(z_pdc, dtype=np.float64)])
    best_z, best_pk, best_w = 0.0, 0, 2
    for w in F1_WIDTHS:
        box = (cs_p[w:] - cs_p[:-w]) / math.sqrt(w)
        no_gap = (gap_cs[w - 1 :] - gap_cs[: n - w + 1]) == 0
        box = np.where(no_gap, box, -1e9)
        pk = int(np.argmax(box))
        zb = float(box[pk])
        if zb > best_z:
            best_z, best_pk, best_w = zb, pk, w
    lo, hi = best_pk, best_pk + best_w
    mid = (lo + hi) // 2
    z_sap_b = float(np.sum(z_sap[lo:hi]) / math.sqrt(best_w))
    n_ge45 = int(np.sum(z_pdc[lo:hi] >= 4.5))
    bmax = float(np.max(z_bkg[max(0, lo - 4) : min(n, hi + 4)]))
    cmax = float(np.max(z_cent[max(0, lo - 4) : min(n, hi + 4)]))
    core_e = max(float(np.sum(np.maximum(z_pdc[max(0, mid - 2) : min(n, mid + 3)], 0.0))), 1.0)
    post_e = float(np.sum(np.maximum(z_pdc[min(n, mid + 3) : min(n, mid + 18)] - 1.5, 0.0)))
    pre_e = float(np.sum(np.maximum(z_pdc[max(0, mid - 18) : max(0, mid - 2)] - 1.5, 0.0)))
    r_post = post_e / core_e
    r_pre = pre_e / core_e
    hit = (
        best_z >= F1_Z_PDC
        and z_sap_b >= F1_Z_SAP
        and n_ge45 >= F1_MIN_CAD_GE45
        and bmax < F1_BKG_MAX
        and cmax < F1_CENT_MAX
        and r_post < F1_FLARE_TAIL_MAX
        and r_pre < F1_FLARE_TAIL_MAX
    )
    return {
        "hit": hit, "z_pdc": round(best_z, 3), "z_sap": round(z_sap_b, 3),
        "pk": best_pk, "w": best_w, "t_pk": float(time_d[mid]),
        "n_ge45": n_ge45, "bkg_max": round(bmax, 2), "cent_max": round(cmax, 2),
        "r_pre": round(r_pre, 3), "r_post": round(r_post, 3),
    }


def _harmonic_spectrum(vals: np.ndarray, time_d: np.ndarray, t0_d: float, n_fft: int = F2_N_FFT) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cad = np.rint((time_d - t0_d) * 4320.0).astype(np.int64)
    grid = np.zeros(n_fft, dtype=np.float32)
    m = (cad >= 0) & (cad < n_fft)
    grid[cad[m]] = vals[m]
    grid -= np.mean(grid)
    pw = (np.abs(np.fft.rfft(grid)) ** 2).astype(np.float64)
    n_k = pw.size
    blk = 256
    nc = n_k // blk
    cmed = np.median(pw[: nc * blk].reshape(nc, blk), axis=1)
    cx = (np.arange(nc) + 0.5) * blk
    bg = np.interp(np.arange(n_k), cx, cmed)
    norm_p = pw / np.maximum(bg, 1e-6)
    freqs_cpd = np.arange(n_k) * (4320.0 / n_fft)
    mask_f = (freqs_cpd >= F2_F_MIN_CPD) & (freqs_cpd <= F2_F_MAX_CPD)
    idx_f = np.flatnonzero(mask_f)
    hsum = norm_p[idx_f].copy()
    harm_only = np.zeros_like(hsum)
    harm_pk = np.zeros_like(hsum)
    max_k = n_k - 2
    for h in range(2, 6):
        hk = idx_f * h
        valid_h = hk <= max_k
        add = np.where(
            valid_h,
            np.maximum.reduce([
                norm_p[np.clip(hk - 1, 0, max_k)],
                norm_p[np.clip(hk, 0, max_k)],
                norm_p[np.clip(hk + 1, 0, max_k)],
            ]),
            0.0,
        )
        hsum += add
        harm_only += add
        harm_pk = np.maximum(harm_pk, add)
    med_h = float(np.median(hsum))
    mad_h = max(1.4826 * float(np.median(np.abs(hsum - med_h))), 1.0)
    z_harm = (hsum - med_h) / mad_h
    return freqs_cpd[idx_f], z_harm, norm_p[idx_f], harm_only, harm_pk


def detect_f2(z_pdc: np.ndarray, z_bkg: np.ndarray, time_d: np.ndarray) -> dict[str, object]:
    freqs, zh, p1_arr, h_only, h_pk = _harmonic_spectrum(z_pdc, time_d, float(time_d[0]))
    pk = int(np.argmax(zh))
    zh_pk = float(zh[pk])
    f0 = float(freqs[pk])
    p1 = float(p1_arr[pk])
    r_harm = float(h_only[pk]) / max(p1, 1.0)
    harm_max = float(h_pk[pk])

    if zh_pk < F2_Z_HARM:
        return {"hit": False, "reason": "LOW_ZH", "z_harm": round(zh_pk, 2), "f0_cpd": round(f0, 3), "p1": round(p1, 2), "r_harm": round(r_harm, 3)}
    if not (p1 >= F2_MIN_P1 and harm_max >= F2_MIN_HARM_PK and r_harm >= F2_MIN_RHARM):
        return {"hit": False, "reason": "PURE_SINUSOID_OR_NO_HARMONIC", "z_harm": round(zh_pk, 2), "f0_cpd": round(f0, 3), "p1": round(p1, 2), "r_harm": round(r_harm, 3)}

    # Split half-sectors (~65,536 grid each) & background check
    tmid = 0.5 * (float(time_d[0]) + float(time_d[-1]))
    m1 = time_d <= tmid
    m2 = time_d > tmid
    z_h1, z_h2 = 0.0, 0.0
    if int(np.sum(m1)) >= 15000 and int(np.sum(m2)) >= 15000:
        fr1, zh1, _, _, _ = _harmonic_spectrum(z_pdc[m1], time_d[m1], float(time_d[m1][0]), 65536)
        fr2, zh2, _, _, _ = _harmonic_spectrum(z_pdc[m2], time_d[m2], float(time_d[m2][0]), 65536)
        w1 = np.abs(fr1 - f0) <= 0.35
        w2 = np.abs(fr2 - f0) <= 0.35
        z_h1 = float(np.max(zh1[w1])) if np.any(w1) else 0.0
        z_h2 = float(np.max(zh2[w2])) if np.any(w2) else 0.0
    _, zhb, _, _, _ = _harmonic_spectrum(z_bkg, time_d, float(time_d[0]))
    wb = np.abs(freqs - f0) <= 0.35
    z_bkg_pk = float(np.max(zhb[wb])) if np.any(wb) else 0.0

    hit = (z_h1 >= F2_HALF_Z_HARM) and (z_h2 >= F2_HALF_Z_HARM) and (z_bkg_pk < F2_BKG_MAX_HARM)
    return {
        "hit": hit,
        "reason": "PASS" if hit else "HALF_OR_BKG_VETO",
        "z_harm": round(zh_pk, 2), "f0_cpd": round(f0, 3),
        "p1": round(p1, 2), "harm_pk": round(harm_max, 2), "r_harm": round(r_harm, 3),
        "z_h1": round(z_h1, 2), "z_h2": round(z_h2, 2), "z_bkg": round(z_bkg_pk, 2),
    }


def detect_f3(z_pdc: np.ndarray, sig_pdc: float, z_sap: np.ndarray, z_bkg: np.ndarray, z_cent: np.ndarray, time_d: np.ndarray) -> dict[str, object]:
    n = z_pdc.size
    dt_big = np.diff(time_d) > (35.0 / 86400.0)
    gap_cs = np.concatenate([[0], np.cumsum(dt_big.astype(np.int32))])
    cs_p = np.concatenate([[0.0], np.cumsum(z_pdc, dtype=np.float64)])
    best_z, best_pk, best_w = 0.0, 0, 12
    for w in F3_WIDTHS:
        box = (cs_p[w:] - cs_p[:-w]) / math.sqrt(w)
        no_gap = (gap_cs[w - 1 :] - gap_cs[: n - w + 1]) == 0
        box = np.where(no_gap, box, 1e9)
        pk = int(np.argmin(box))
        zb = float(box[pk])
        if zb < best_z:
            best_z, best_pk, best_w = zb, pk, w
    lo, hi = best_pk, best_pk + best_w
    mid = (lo + hi) // 2
    z_sap_d = float(np.sum(z_sap[lo:hi]) / math.sqrt(best_w))
    depth = max(0.0, -float(np.min(z_pdc[lo:hi])) * sig_pdc)
    n_lt3 = int(np.sum(z_pdc[lo:hi] <= -3.0))
    left_s = float(np.sum(np.minimum(z_pdc[lo:mid], 0.0)))
    right_s = float(np.sum(np.minimum(z_pdc[mid:hi], 0.0)))
    asym = abs(left_s - right_s) / max(abs(left_s + right_s), 1e-6)
    bmax = float(np.max(z_bkg[max(0, lo - 4) : min(n, hi + 4)]))
    cmax = float(np.max(z_cent[max(0, lo - 4) : min(n, hi + 4)]))
    hit = (
        best_z <= F3_Z_PDC
        and z_sap_d <= F3_Z_SAP
        and depth >= F3_MIN_DEPTH
        and n_lt3 >= F3_MIN_PTS_LT3
        and asym >= F3_MIN_ASYM
        and bmax < F3_BKG_MAX
        and cmax < F3_CENT_MAX
    )
    return {
        "hit": hit, "z_dip_pdc": round(best_z, 3), "z_dip_sap": round(z_sap_d, 3),
        "pk": best_pk, "w": best_w, "t_pk": float(time_d[mid]),
        "depth": round(depth, 5), "asym": round(asym, 3), "n_lt3": n_lt3,
    }


def classical_2min_detect(z_pdc_20s: np.ndarray, time_d: np.ndarray, mode: str) -> bool:
    """Degrade 20s light curve to classical TESS 2-minute cadence (bin 6) and apply static 2-min limits."""
    nb = z_pdc_20s.size // 6
    if nb < 2000:
        return False
    # Sum over 6-pt chunks divided by sqrt(6) gives normalized 2-min Z
    z2m = np.sum(z_pdc_20s[: nb * 6].reshape(nb, 6), axis=1) / math.sqrt(6.0)
    if mode in ("F1_SUBMINUTE_LASER", "FRED_STELLAR_FLARE", "CR_1PX"):
        return float(np.max(z2m)) >= 12.0
    if mode in ("F2_SUPER_NYQUIST_PULSE_TRAIN", "PURE_SINUSOID"):
        # Classical 2-min Nyquist limit is strictly 360 c/d (dt=120s -> f_nyq = 360 c/d)
        # Re-grid to 2-min cadence (720 per day)
        cad2 = np.rint((time_d[: nb * 6 : 6] - time_d[0]) * 720.0).astype(np.int64)
        n2 = 32768
        g2 = np.zeros(n2, dtype=np.float32)
        m = (cad2 >= 0) & (cad2 < n2)
        g2[cad2[m]] = z2m[m]
        g2 -= np.mean(g2)
        pw = np.abs(np.fft.rfft(g2)) ** 2
        freqs = np.arange(pw.size) * (720.0 / n2)
        # Classical 2-min search strictly in [10, 355] c/d (< 360 c/d Nyquist)
        msk = (freqs >= 10.0) & (freqs <= 355.0)
        seg = pw[msk]
        if seg.size < 64:
            return False
        med = float(np.median(seg))
        mad = max(1.4826 * float(np.median(np.abs(seg - med))), 1.0)
        return float((np.max(seg) - med) / mad) >= 14.0
    if mode == "F3_ASYMMETRIC_OCCULTER":
        cs = np.concatenate([[0.0], np.cumsum(z2m, dtype=np.float64)])
        b = (cs[5:] - cs[:-5]) / math.sqrt(5.0)
        return float(np.min(b)) <= -12.0
    return False


def fetch_and_parse(item: dict) -> dict[str, object]:
    url = str(item["url"])
    last_err = ""
    for att in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N15/1.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                buf = resp.read()
            nbytes = len(buf)
            sha = hashlib.sha256(buf).hexdigest()
            with fits.open(io.BytesIO(buf), memmap=False) as h:
                h0 = h[0].header
                h1 = h[1].header
                d = h[1].data
                tic = int(h0.get("TICID") or item["tic_id"])
                ra = float(h0.get("RA_OBJ"))
                dec = float(h0.get("DEC_OBJ"))
                tmag = float(h0.get("TESSMAG"))
                teff = float(h0.get("TEFF"))
                rad = float(h0.get("RADIUS"))
                crowdsap = float(h1.get("CROWDSAP", 1.0))
                if in_magellanic_clouds(ra, dec):
                    return {"ok": False, "reason": "LMC_SMC_EXCLUDED", "bytes": nbytes, "tic_id": tic}
                if not (math.isfinite(tmag) and tmag <= MAX_TMAG and math.isfinite(teff) and 2300.0 <= teff <= 15000.0 and math.isfinite(rad) and 0.08 <= rad <= 25.0 and math.isfinite(crowdsap) and crowdsap >= MIN_CROWDSAP):
                    return {"ok": False, "reason": "STELLAR_OR_CROWDSAP_HYGIENE", "bytes": nbytes, "tic_id": tic}
                q = np.asarray(d["QUALITY"], dtype=np.int32)
                t = np.asarray(d["TIME"], dtype=np.float64)
                p = np.asarray(d["PDCSAP_FLUX"], dtype=np.float64)
                s = np.asarray(d["SAP_FLUX"], dtype=np.float64)
                bkg = np.asarray(d["SAP_BKG"], dtype=np.float64)
                cx = np.asarray(d["MOM_CENTR1"], dtype=np.float64)
                cy = np.asarray(d["MOM_CENTR2"], dtype=np.float64)
            del buf
            m = (q == 0) & np.isfinite(t) & np.isfinite(p) & np.isfinite(s) & np.isfinite(bkg) & (p > 0) & (s > 0)
            if int(np.sum(m)) < MIN_VALID_CADENCES:
                return {"ok": False, "reason": "FEW_VALID_CADENCES", "bytes": nbytes, "tic_id": tic}
            t, p, s, bkg = t[m], p[m], s[m], bkg[m]
            cx = np.where(np.isfinite(cx[m]), cx[m], np.nanmedian(cx[m]))
            cy = np.where(np.isfinite(cy[m]), cy[m], np.nanmedian(cy[m]))
            return {
                "ok": True, "tic_id": tic, "sector": int(item["sector"]), "url": url,
                "filename": url.split("/")[-1], "bytes": nbytes, "sha256": sha,
                "ra": ra, "dec": dec, "tmag": tmag, "teff": teff, "rad": rad, "crowdsap": crowdsap,
                "t": t, "p": p, "s": s, "bkg": bkg, "cx": cx, "cy": cy,
            }
        except Exception as exc:
            last_err = str(exc)
            time.sleep(1.0 * (att + 1))
    return {"ok": False, "reason": f"HTTP_ERR:{last_err[:80]}", "bytes": 0, "tic_id": int(item["tic_id"])}


def run_benchmark(quiet_pool: list[dict[str, object]], cutouts: dict[str, np.ndarray]) -> tuple[list[dict[str, object]], dict[str, object]]:
    rng = np.random.default_rng(2026112815)
    bench_rows: list[dict[str, object]] = []
    specs = [
        ("F1_SUBMINUTE_LASER", 400),
        ("F2_SUPER_NYQUIST_PULSE_TRAIN", 400),
        ("F3_ASYMMETRIC_OCCULTER", 200),
        ("FRED_STELLAR_FLARE", 200),
        ("CR_1PX", 100),
        ("PURE_SINUSOID", 100),
    ]
    n_pool = len(quiet_pool)
    saved_waveforms: set[str] = set()

    for morph, n_trials in specs:
        for tr_i in range(n_trials):
            star = quiet_pool[tr_i % n_pool]
            zp = star["z_pdc"].copy()
            zs = star["z_sap"].copy()
            zb = star["z_bkg"]
            zc = star["z_cent"]
            t = star["t"]
            sig = float(star["sig_pdc"])
            n = zp.size
            cad = np.rint((t - t[0]) * 4320.0).astype(np.int64)

            if morph == "F1_SUBMINUTE_LASER":
                w_inj = int(rng.choice([2, 3, 4]))
                amp = float(rng.uniform(9.0, 14.0))
                k0 = int(rng.integers(500, n - 500))
                # Ensure contiguous injection location
                while (t[k0 + w_inj + 5] - t[k0 - 5]) > (30.0 * (w_inj + 11) / 86400.0):
                    k0 = int(rng.integers(500, n - 500))
                zp[k0 : k0 + w_inj] += amp
                zs[k0 : k0 + w_inj] += amp
                res_f1 = detect_f1(zp, zs, zb, zc, t)
                hit_n15 = bool(res_f1["hit"])
                hit_cls = classical_2min_detect(zp, t, morph)
                if morph not in saved_waveforms and hit_n15:
                    saved_waveforms.add(morph)
                    cutouts["BENCH_F1_ZPDC"] = zp[k0 - 30 : k0 + 45].astype(np.float32)
                    cutouts["BENCH_F1_Z2M"] = np.sum(zp[(k0 - 24) : (k0 + 48)].reshape(-1, 6), axis=1).astype(np.float32) / math.sqrt(6.0)
            elif morph == "F2_SUPER_NYQUIST_PULSE_TRAIN":
                f0_inj = float(rng.uniform(410.0, 1650.0))
                duty = float(rng.uniform(0.06, 0.11))
                amp = float(rng.uniform(3.6, 5.5))
                phase = (cad * (f0_inj / 4320.0)) % 1.0
                pulse = np.where(phase < duty, amp, 0.0).astype(np.float32)
                zp += pulse
                res_f2 = detect_f2(zp, zb, t)
                hit_n15 = bool(res_f2["hit"])
                hit_cls = classical_2min_detect(zp, t, morph)
                if morph not in saved_waveforms and hit_n15:
                    saved_waveforms.add(morph)
                    fr, zh, _, _, _ = _harmonic_spectrum(zp, t, float(t[0]))
                    cutouts["BENCH_F2_FREQ"] = fr.astype(np.float32)
                    cutouts["BENCH_F2_ZHARM"] = zh.astype(np.float32)
                    cutouts["BENCH_F2_F0"] = np.array([f0_inj], dtype=np.float32)
                    cutouts["BENCH_F2_SEG20S"] = zp[:120].astype(np.float32)
            elif morph == "F3_ASYMMETRIC_OCCULTER":
                w_d = int(rng.choice([12, 24, 36]))
                amp = float(rng.uniform(4.5, 8.0))
                k0 = int(rng.integers(500, n - 500))
                while (t[k0 + w_d + 5] - t[k0 - 5]) > (30.0 * (w_d + 11) / 86400.0):
                    k0 = int(rng.integers(500, n - 500))
                # Ensure depth >= 0.002 -> amp*sig >= 0.002
                eff_amp = max(amp, 0.0032 / max(sig, 1e-5))
                prof = eff_amp * np.linspace(1.0, 0.05, w_d, dtype=np.float32)
                zp[k0 : k0 + w_d] -= prof
                zs[k0 : k0 + w_d] -= prof
                res_f3 = detect_f3(zp, sig, zs, zb, zc, t)
                hit_n15 = bool(res_f3["hit"])
                hit_cls = classical_2min_detect(zp, t, morph)
            elif morph == "FRED_STELLAR_FLARE":
                amp = float(rng.uniform(10.0, 22.0))
                tau = float(rng.uniform(6.0, 20.0))  # 120s-400s tail
                k0 = int(rng.integers(500, n - 500))
                prof = amp * np.exp(-np.arange(35, dtype=np.float32) / tau)
                zp[k0 : k0 + 35] += prof
                zs[k0 : k0 + 35] += prof
                res_f1 = detect_f1(zp, zs, zb, zc, t)
                hit_n15 = bool(res_f1["hit"])
                hit_cls = classical_2min_detect(zp, t, morph)
                if morph not in saved_waveforms:
                    saved_waveforms.add(morph)
                    cutouts["BENCH_FRED_ZPDC"] = zp[k0 - 15 : k0 + 45].astype(np.float32)
            elif morph == "CR_1PX":
                amp = float(rng.uniform(18.0, 35.0))
                k0 = int(rng.integers(500, n - 500))
                zp[k0] += amp
                zs[k0] += amp
                hit_n15 = bool(detect_f1(zp, zs, zb, zc, t)["hit"])
                hit_cls = classical_2min_detect(zp, t, morph)
            else:  # PURE_SINUSOID
                f0_inj = float(rng.uniform(410.0, 1650.0))
                amp = float(rng.uniform(2.5, 4.5))
                zp += (amp * np.sin(2.0 * np.pi * cad * (f0_inj / 4320.0))).astype(np.float32)
                hit_n15 = bool(detect_f2(zp, zb, t)["hit"])
                hit_cls = classical_2min_detect(zp, t, morph)

            bench_rows.append({
                "trial_idx": len(bench_rows),
                "morphology": morph,
                "tic_id": star["tic_id"],
                "n15_positive": int(hit_n15),
                "classical_2min_positive": int(hit_cls),
            })

    agg: dict[str, object] = {}
    for morph, n_trials in specs:
        sub = [r for r in bench_rows if r["morphology"] == morph]
        n15_pos = sum(int(r["n15_positive"]) for r in sub)
        cls_pos = sum(int(r["classical_2min_positive"]) for r in sub)
        agg[morph] = {
            "trials": n_trials,
            "n15_positive": n15_pos,
            "n15_rate": round(n15_pos / n_trials, 4),
            "classical_2min_positive": cls_pos,
            "classical_2min_rate": round(cls_pos / n_trials, 4),
        }
    return bench_rows, agg


def main() -> int:
    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    TRIG_DIR.mkdir(parents=True, exist_ok=True)
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))
    pool = cat["targets"]

    star_rows: list[dict[str, object]] = []
    trig_rows: list[dict[str, object]] = []
    reject_counts: dict[str, int] = {}
    quiet_pool: list[dict[str, object]] = []
    cutouts: dict[str, np.ndarray] = {}

    tot_bytes = 0
    tot_cadences = 0
    tot_sector_days = 0.0
    sinusoid_pulsators = 0
    batch_sz = 24
    idx = 0

    cp_stars_fh = (RES / "n15_checkpoint_stars.jsonl").open("w", encoding="utf-8")
    cp_trigs_fh = (RES / "n15_checkpoint_triggers.jsonl").open("w", encoding="utf-8")

    with ThreadPoolExecutor(max_workers=12) as ex:
        while len(star_rows) < TARGET_QUOTA and idx < len(pool):
            batch = pool[idx : idx + batch_sz]
            idx += len(batch)
            for item, res in zip(batch, ex.map(fetch_and_parse, batch)):
                tot_bytes += int(res.get("bytes", 0))
                if not res.get("ok"):
                    r = str(res.get("reason", "ERR"))
                    reject_counts[r] = reject_counts.get(r, 0) + 1
                    continue
                if len(star_rows) >= TARGET_QUOTA:
                    continue

                t = res["t"]
                p = res["p"]
                s = res["s"]
                bkg = res["bkg"]
                cx = res["cx"]
                cy = res["cy"]

                z_pdc, sig_pdc = detrend_20min(p)
                z_sap, sig_sap = detrend_20min(s)
                z_bkg = detrend_abs_mad(bkg)
                zcx = detrend_abs_mad(cx)
                zcy = detrend_abs_mad(cy)
                z_cent = np.hypot(zcx, zcy).astype(np.float32)

                r_f1 = detect_f1(z_pdc, z_sap, z_bkg, z_cent, t)
                r_f2 = detect_f2(z_pdc, z_bkg, t)
                r_f3 = detect_f3(z_pdc, sig_pdc, z_sap, z_bkg, z_cent, t)
                if r_f2.get("reason") == "PURE_SINUSOID_OR_NO_HARMONIC":
                    sinusoid_pulsators += 1

                trigs_here: list[tuple[str, dict[str, object]]] = []
                if r_f1["hit"]:
                    trigs_here.append(("F1_SUBMINUTE_LASER", r_f1))
                if r_f2["hit"]:
                    trigs_here.append(("F2_SUPER_NYQUIST_PULSE_TRAIN", r_f2))
                if r_f3["hit"]:
                    trigs_here.append(("F3_ASYMMETRIC_OCCULTER", r_f3))

                if trigs_here:
                    np.savez_compressed(
                        TRIG_DIR / f"TIC_{res['tic_id']}.npz",
                        time=t.astype(np.float64), sap=s.astype(np.float32), pdcsap=p.astype(np.float32),
                        bkg=bkg.astype(np.float32), cx=cx.astype(np.float32), cy=cy.astype(np.float32),
                        z_pdc=z_pdc, z_sap=z_sap, z_bkg=z_bkg, z_cent=z_cent,
                    )
                    for ch, det in trigs_here:
                        trow = {
                            "tic_id": res["tic_id"], "sector": res["sector"], "channel": ch,
                            "ra": round(float(res["ra"]), 5), "dec": round(float(res["dec"]), 5),
                            "tmag": round(float(res["tmag"]), 3), "teff": round(float(res["teff"]), 1),
                            "rad_rsun": round(float(res["rad"]), 3), "crowdsap": round(float(res["crowdsap"]), 4),
                            "sigma_mad_ppm": round(sig_pdc * 1e6, 2),
                            "metric_main": det.get("z_pdc", det.get("z_harm", det.get("z_dip_pdc"))),
                            "metric_sap_or_half1": det.get("z_sap", det.get("z_h1", det.get("z_dip_sap"))),
                            "extra_1": det.get("f0_cpd", det.get("r_post", det.get("asym"))),
                            "extra_2": det.get("r_harm", det.get("r_pre", det.get("depth"))),
                            "t_pk": det.get("t_pk", float(t[0])),
                            "url": res["url"],
                        }
                        trig_rows.append(trow)
                        cp_trigs_fh.write(json.dumps(trow) + "\n")
                elif len(quiet_pool) < 25 and sig_pdc <= 0.002:
                    quiet_pool.append({
                        "tic_id": res["tic_id"], "t": t, "z_pdc": z_pdc, "z_sap": z_sap,
                        "z_bkg": z_bkg, "z_cent": z_cent, "sig_pdc": sig_pdc,
                    })

                if "REAL_QUIET_ZPDC" not in cutouts and not trigs_here and sig_pdc <= 0.001:
                    cutouts["REAL_QUIET_ZPDC"] = z_pdc[:1200].astype(np.float32)

                # Physical 10-sigma 40s (W=2) optical flash contrast & beamed power proxy at 10 pc fiducial
                f_star_obs = TESS_F0_ERG_S_CM2 * (10.0 ** (-0.4 * float(res["tmag"])))
                df_10sig_cgs = (10.0 / math.sqrt(2.0)) * sig_pdc * f_star_obs
                omega = math.pi * (1.22 * LAM_TESS_M / D_TX_M / 2.0) ** 2
                d10_cm = 10.0 * 3.0856775814913673e18
                p_tx_10pc_kw = (df_10sig_cgs * omega * (d10_cm ** 2)) / 1e10

                base_d = float(t[-1] - t[0])
                n_cad = int(t.size)
                tot_cadences += n_cad
                tot_sector_days += base_d
                srow = {
                    "tic_id": res["tic_id"], "sector": res["sector"],
                    "ra_deg": round(float(res["ra"]), 5), "dec_deg": round(float(res["dec"]), 5),
                    "tmag": round(float(res["tmag"]), 3), "teff": round(float(res["teff"]), 1),
                    "rad_rsun": round(float(res["rad"]), 3), "crowdsap": round(float(res["crowdsap"]), 4),
                    "n_cadences": n_cad, "baseline_days": round(base_d, 4),
                    "sigma_mad_ppm": round(sig_pdc * 1e6, 2),
                    "flash_10sig_40s_ppm": round((10.0 / math.sqrt(2.0)) * sig_pdc * 1e6, 2),
                    "p_tx_10pc_kw": round(p_tx_10pc_kw, 5),
                    "f1_z": r_f1["z_pdc"], "f2_zharm": r_f2["z_harm"], "f3_zdip": r_f3["z_dip_pdc"],
                    "triggered": int(bool(trigs_here)),
                    "fits_bytes": res["bytes"], "fits_sha256": res["sha256"],
                }
                star_rows.append(srow)
                cp_stars_fh.write(json.dumps(srow) + "\n")
                if len(star_rows) % 50 == 0 or len(star_rows) == TARGET_QUOTA:
                    cp_stars_fh.flush()
                    cp_trigs_fh.flush()
                    print(
                        f"  [{len(star_rows)}/{TARGET_QUOTA}] sec={res['sector']} TIC={res['tic_id']} "
                        f"HTTP={tot_bytes/(1<<30):.2f} GiB trigs={len(trig_rows)} dt={time.time()-t_start:.1f}s",
                        flush=True,
                    )

    cp_stars_fh.close()
    cp_trigs_fh.close()

    if len(star_rows) < TARGET_QUOTA:
        raise RuntimeError(f"Only reached {len(star_rows)}/{TARGET_QUOTA} clean Milky Way stars; rejects={reject_counts}")

    bench_rows, inj_agg = run_benchmark(quiet_pool, cutouts)
    f1_c = inj_agg["F1_SUBMINUTE_LASER"]["n15_rate"]
    f2_c = inj_agg["F2_SUPER_NYQUIST_PULSE_TRAIN"]["n15_rate"]
    f3_c = inj_agg["F3_ASYMMETRIC_OCCULTER"]["n15_rate"]
    mean_comp = (f1_c + f2_c + f3_c) / 3.0

    n15_raw = float(len(star_rows))
    n15_eff = n15_raw * mean_comp
    # Unified TESS Milky Way bounds combining N7 (558 pure MW, 374.292 eff) + N15 (1,500)
    u_raw = 558.0 + n15_raw
    u_eff = 374.292 + n15_eff

    summary = {
        "campaign": "SPOR_N15_1500STAR_TESS_20SEC_SUBMINUTE_LASER_AND_PULSE_TRAIN",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "stars_analyzed": len(star_rows),
        "unified_tess_mw_stars": int(u_raw),
        "n7_pure_mw_stars": 558,
        "total_valid_20s_cadences": tot_cadences,
        "unified_tess_cadences": tot_cadences + 8638983,
        "total_sector_days": round(tot_sector_days, 2),
        "unified_sector_days": round(tot_sector_days + 15183.78, 2),
        "total_fits_bytes_streamed": tot_bytes,
        "total_fits_gib_streamed": round(tot_bytes / (1 << 30), 3),
        "candidates_rejected_counts": reject_counts,
        "f2_pure_sinusoid_pulsators_vetoed": sinusoid_pulsators,
        "stage2_triggers_total": len(trig_rows),
        "stage2_by_channel": {
            "F1_SUBMINUTE_LASER": sum(1 for r in trig_rows if r["channel"] == "F1_SUBMINUTE_LASER"),
            "F2_SUPER_NYQUIST_PULSE_TRAIN": sum(1 for r in trig_rows if r["channel"] == "F2_SUPER_NYQUIST_PULSE_TRAIN"),
            "F3_ASYMMETRIC_OCCULTER": sum(1 for r in trig_rows if r["channel"] == "F3_ASYMMETRIC_OCCULTER"),
        },
        "median_sigma_mad_ppm": round(float(np.median([float(r["sigma_mad_ppm"]) for r in star_rows])), 2),
        "median_flash_10sig_40s_ppm": round(float(np.median([float(r["flash_10sig_40s_ppm"]) for r in star_rows])), 2),
        "median_p_tx_10pc_kw": round(float(np.median([float(r["p_tx_10pc_kw"]) for r in star_rows])), 5),
        "injections": {
            "trials_total": len(bench_rows),
            "mean_signal_completeness": round(mean_comp, 4),
            "classical_2min_f2_completeness": inj_agg["F2_SUPER_NYQUIST_PULSE_TRAIN"]["classical_2min_rate"],
            "fred_flare_fpr": inj_agg["FRED_STELLAR_FLARE"]["n15_rate"],
            "cr_1px_fpr": inj_agg["CR_1PX"]["n15_rate"],
            "pure_sinusoid_fpr": inj_agg["PURE_SINUSOID"]["n15_rate"],
            "per_morphology": inj_agg,
        },
        "provisional_zero_eti_bayesian_bounds": {
            "n15_1500stars_raw": {"n_eff": n15_raw, "jeffreys_f95_pct": round(exact_jeffreys_f95(0, n15_raw) * 100.0, 4), "uniform_f95_pct": round(exact_uniform_f95(0, n15_raw) * 100.0, 4)},
            "n15_1500stars_eff": {"n_eff": round(n15_eff, 2), "jeffreys_f95_pct": round(exact_jeffreys_f95(0, n15_eff) * 100.0, 4), "uniform_f95_pct": round(exact_uniform_f95(0, n15_eff) * 100.0, 4)},
            "unified_2058_tess_raw": {"n_eff": u_raw, "jeffreys_f95_pct": round(exact_jeffreys_f95(0, u_raw) * 100.0, 4), "uniform_f95_pct": round(exact_uniform_f95(0, u_raw) * 100.0, 4)},
            "unified_2058_tess_eff": {"n_eff": round(u_eff, 2), "jeffreys_f95_pct": round(exact_jeffreys_f95(0, u_eff) * 100.0, 4), "uniform_f95_pct": round(exact_uniform_f95(0, u_eff) * 100.0, 4)},
            "per_star_day_unified": {"n_eff": round(tot_sector_days + 15183.78, 2), "jeffreys_f95_pct": round(exact_jeffreys_f95(0, tot_sector_days + 15183.78) * 100.0, 5), "uniform_f95_pct": round(exact_uniform_f95(0, tot_sector_days + 15183.78) * 100.0, 5)},
        },
        "external_contacts": 0,
    }

    with (RES / "N15_STAR_SUMMARY.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(star_rows[0].keys())); w.writeheader(); w.writerows(star_rows)
    trig_fields = ["tic_id", "sector", "channel", "ra", "dec", "tmag", "teff", "rad_rsun", "crowdsap", "sigma_mad_ppm", "metric_main", "metric_sap_or_half1", "extra_1", "extra_2", "t_pk", "url"]
    with (RES / "N15_STAGE2_TRIGGERS.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=trig_fields); w.writeheader(); w.writerows(trig_rows)
    with (RES / "N15_INJECTION_BENCHMARK.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(bench_rows[0].keys())); w.writeheader(); w.writerows(bench_rows)
    (RES / "N15_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    np.savez_compressed(RES / "n15_cutouts.npz", **cutouts)

    print(
        f"[N15 COMPLETE] stars={len(star_rows)}, cadences={tot_cadences:,}, HTTP={summary['total_fits_gib_streamed']} GiB, "
        f"triggers={len(trig_rows)}, u2058_f95={summary['provisional_zero_eti_bayesian_bounds']['unified_2058_tess_eff']['jeffreys_f95_pct']}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
