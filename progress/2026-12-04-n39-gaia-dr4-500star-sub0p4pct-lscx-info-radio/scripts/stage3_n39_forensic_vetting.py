#!/usr/bin/env python3
"""Spor N39 Stage 3: Honest Zero-Forced-Negatives Forensics (with Live Raw HDF5
OFF-Scan Streaming), Sub-Gate Tail Audit, & 500-Star L+S+C+X Synthesis.
"""
from __future__ import annotations

import csv
import http.client
import io
import json
import math
import os
import sys
import time
import urllib.parse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if PYDEPS.exists():
    sys.path.insert(0, str(PYDEPS))

import h5py
import hdf5plugin  # noqa: F401
import numpy as np

WS39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio"
RES = WS39 / "results"
MANIFEST_PATH = ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json"
N36_STAGE3_PATH = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/results/N36_STAGE3_SUMMARY.json"
N34_STAGE3_PATH = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_STAGE3_SUMMARY.json"
N31_STAGE3_PATH = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_STAGE3_SUMMARY.json"
N26_STAGE3_PATH = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_STAGE3_SUMMARY.json"

COARSE_CENTER_BIN = 524288
BLOCK_CHANS = 16384


def _beta_cf(x: float, a: float, b: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 250):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        h *= d * (c if abs(c) > 1e-30 else 1e-30)
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        dl = d * (c if abs(c) > 1e-30 else 1e-30)
        h *= dl
        if abs(dl - 1.0) < 1e-12:
            break
    return h


def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_cf(x, a, b) / a
    return 1.0 - bt * _beta_cf(1.0 - x, b, a) / b


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def bounds_dict(k: int, n_eff: float, n_raw: int) -> dict:
    jf = exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)) if n_eff > 0 else 1.0
    uf = exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)) if n_eff > 0 else 1.0
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def is_true(v: object) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes")


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader for zero-disk live HDF5 OFF-scan forensics."""

    def __init__(self, url: str) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N39-S3B/1.0"})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=45)
        return http.client.HTTPSConnection(self.host, timeout=45)

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.size + offset
        return self.pos

    def _get(self, lo: int, hi: int) -> bytes:
        for att in range(1, 4):
            try:
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N39-S3B/1.0"})
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                self.bytes_read += len(buf)
                return buf
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = self._make_conn()
                time.sleep(att)
        raise IOError(f"Failed Range {lo}-{hi} on {self.path}")

    def readinto(self, b) -> int:
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        if n >= self.block_sz:
            buf = self._get(self.pos, self.pos + n - 1)
            take = min(n, len(buf))
            b[:take] = buf[:take]
            self.pos += take
            return take
        out_pos = 0
        while out_pos < n:
            bidx = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            if bidx not in self._cache:
                lo = bidx * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) > 48:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[bidx] = self._get(lo, hi)
            blk = self._cache[bidx]
            take = min(n - out_pos, len(blk) - boff)
            b[out_pos : out_pos + take] = blk[boff : boff + take]
            self.pos += take
            out_pos += take
        return n

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def stream_raw_slice(url: str, c0: int, c1: int) -> np.ndarray:
    rf = KeepAliveRangeFile(url)
    try:
        with h5py.File(rf, "r") as hf:
            ds = hf["data"]
            if ds.ndim == 3:
                return np.asarray(ds[:, 0, c0:c1], dtype=np.float32)
            return np.asarray(ds[:, c0:c1], dtype=np.float32)
    finally:
        rf.close()


def raw_spec_zscore(arr: np.ndarray) -> np.ndarray:
    spec = np.mean(arr, axis=0)
    med = float(np.median(spec))
    mad = 1.4826 * float(np.median(np.abs(spec - med))) + 1e-6
    return (spec - med) / mad


def live_hdf5_vet_trigger(tr: dict, cad: dict, peer_cads: list[dict]) -> dict:
    """Stream raw HDF5 ABACAD block + neighbor bins purely in RAM for unbiased Stage 3B vetting."""
    slab = tr["slab"]
    is_a = slab == cad["slab_a_name"]
    slab_c0 = int(cad["slab_a_c0"] if is_a else cad["slab_b_c0"])
    blk = int(tr["block"])
    gch = int(tr["global_ch"])
    w = max(8, int(float(tr["width_bins"])))
    c0 = slab_c0 + blk * BLOCK_CHANS
    c1 = c0 + BLOCK_CHANS
    local_bin = max(0, min(BLOCK_CHANS - 1, gch - blk * BLOCK_CHANS))
    lo = max(0, local_bin - max(w, 16))
    hi = min(BLOCK_CHANS, local_bin + max(w, 16) + 1)

    scan_rows = []
    off_local_peaks: list[float] = []
    off_blk_peaks: list[float] = []
    on_local_peaks: list[float] = []
    for s in cad["scans"]:
        arr = stream_raw_slice(s["url"], c0, c1)
        zspec = raw_spec_zscore(arr)
        loc_max = round(float(np.max(zspec[lo:hi])), 3)
        blk_max = round(float(np.max(zspec)), 3)
        is_off = s["on_off"] == "OFF"
        if is_off:
            off_local_peaks.append(loc_max)
            off_blk_peaks.append(blk_max)
        else:
            on_local_peaks.append(loc_max)
        scan_rows.append({"role": s["role"], "on_off": s["on_off"], "mjd": round(float(s["mjd"]), 6), "loc_max_sig": loc_max, "blk_max_sig": blk_max})

    # Optional contemporaneous peer check if zero-drift/low-drift
    peer_checks = []
    if abs(int(float(tr["d1_bins"]))) <= 3 and len(peer_cads) > 0:
        for pc in peer_cads[:2]:
            p_is_a = (slab == pc["slab_a_name"])
            if (not p_is_a) and (slab != pc["slab_b_name"]):
                continue
            pc0 = int(pc["slab_a_c0"] if p_is_a else pc["slab_b_c0"]) + blk * BLOCK_CHANS
            for ps in pc["scans"]:
                if ps["on_off"] == "OFF":
                    parr = stream_raw_slice(ps["url"], pc0, pc0 + BLOCK_CHANS)
                    pz = raw_spec_zscore(parr)
                    peer_checks.append({
                        "peer_star": pc["star"], "role": ps["role"],
                        "peer_loc_max_sig": round(float(np.max(pz[lo:hi])), 3),
                        "peer_blk_max_sig": round(float(np.max(pz)), 3),
                    })
                    break

    off_loc_max = max(off_local_peaks) if off_local_peaks else 0.0
    n_off_ge10 = sum(1 for v in off_local_peaks if v >= 10.0)
    peer_loc_max = max((p["peer_loc_max_sig"] for p in peer_checks), default=0.0)

    if abs(gch - COARSE_CENTER_BIN) <= 200 and off_loc_max >= 50.0:
        verdict = "INSTRUMENTAL_PFB_DC_SATURATION_RINGING"
        unresolved = 0
        evidence = f"Raw HDF5 OFF DC bin/ringing {off_loc_max:.2f} sigma at gch={gch} across {n_off_ge10}/3 OFF scans."
    elif n_off_ge10 >= 1 and peer_loc_max >= 10.0:
        verdict = "CROSS_STAR_ZERO_DRIFT_OFF_BIRDIE"
        unresolved = 0
        evidence = f"Raw HDF5 OFF peak {off_loc_max:.2f} sigma ({n_off_ge10}/3 OFF scans) + peer star OFF peak {peer_loc_max:.2f} sigma at {tr['freq_mhz']} MHz."
    elif off_loc_max >= 10.0:
        verdict = "RAW_HDF5_OFF_SCAN_RFI_CONFIRMED"
        unresolved = 0
        evidence = f"Live raw HDF5 OFF-scan stream shows {off_loc_max:.2f} sigma emission ({n_off_ge10}/3 OFF scans >=10 sigma) at +/-{max(w,16)} bins."
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1
        evidence = f"ZERO_FORCED_NEGATIVES: ON 2nd={tr['snr_on_2nd']} sigma, live raw OFF max={off_loc_max:.2f} sigma (<10 sigma), no valid OFF/PFB exclusion."

    return {
        "verdict": verdict,
        "unresolved_eti": unresolved,
        "raw_hdf5_streamed": True,
        "scans_streamed": len(scan_rows) + len(peer_checks),
        "raw_off_loc_max": round(off_loc_max, 3),
        "raw_off_blk_max": round(max(off_blk_peaks) if off_blk_peaks else 0.0, 3),
        "peer_off_loc_max": round(peer_loc_max, 3),
        "scan_details": scan_rows,
        "peer_details": peer_checks,
        "evidence": evidence,
    }


def vet_trigger(
    tr: dict,
    cutouts: dict[str, np.ndarray],
    blk_diags: dict[tuple[str, str, int], dict],
    cad_by_star: dict[str, dict],
    manifest_cads: list[dict],
) -> tuple[dict, dict | None]:
    star = tr["star"]
    slab = tr["slab"]
    blk = int(tr["block"])
    gch = int(tr["global_ch"])
    ch = tr["channel"]
    freq = float(tr["freq_mhz"])
    snr_on2 = float(tr["snr_on_2nd"])
    snr_off_max = float(tr["snr_off_max"])
    d1 = int(float(tr["d1_bins"]))
    ck = str(tr.get("cutout_key") or "")

    off_pix_max = 0.0
    on_pix_max = 0.0
    off_spec_max = 0.0
    if ck and ck in cutouts:
        arr = cutouts[ck]
        on_s = np.concatenate([arr[0], arr[2], arr[4]], axis=0)
        off_s = np.concatenate([arr[1], arr[3], arr[5]], axis=0)
        on_pix_max = float(np.max(on_s))
        off_pix_max = float(np.max(off_s))
        off_spec_max = max(float(np.max(np.mean(arr[s], axis=0))) for s in (1, 3, 5))

    bd = blk_diags.get((star, slab, blk), {})
    off_comb = float(bd.get("comb_off_max", 0.0))
    blk_rfi = float(bd.get("rfi_5sig_pct", 0.0))

    # First check unambiguous cutout / block-level PFB DC & >=10 sigma OFF RFI;
    # otherwise ALWAYS escalate to live raw HDF5 streaming (zero forced negatives!)
    if abs(gch - COARSE_CENTER_BIN) <= 200 and off_spec_max >= 50.0:
        verdict = "INSTRUMENTAL_PFB_DC_SATURATION_RINGING"
        unresolved = 0
        evidence = f"Cutout PFB coarse-center DC artifact gch={gch}, off_spec_max={off_spec_max:.2f} sigma, off_pix={off_pix_max:.2f} sigma."
        raw_forensic = None
    elif off_spec_max >= 10.0 and off_pix_max >= 10.0:
        verdict = "CUTOUT_OFF_SCAN_RFI_CONFIRMED"
        unresolved = 0
        evidence = f"Cutout OFF spectrum peak {off_spec_max:.2f} sigma and pixel {off_pix_max:.2f} sigma (>=10 sigma OFF RFI)."
        raw_forensic = None
    elif ch == "G3_FINE_SPECTRAL_COMB_V2" and (off_comb >= 10.0 or blk_rfi >= 2.0):
        verdict = "WIDE_BAND_COMB_OFF_RFI"
        unresolved = 0
        evidence = f"Block comb off_max={off_comb:.2f} sigma or blk_rfi={blk_rfi:.3f}% RFI comb spillover."
        raw_forensic = None
    else:
        cad = cad_by_star[star]
        peers = [c for c in manifest_cads if c["star"] != star and c["band_family"] == cad["band_family"]]
        raw_forensic = live_hdf5_vet_trigger(tr, cad, peers)
        verdict = raw_forensic["verdict"]
        unresolved = int(raw_forensic["unresolved_eti"])
        evidence = raw_forensic["evidence"]
        if raw_forensic["raw_hdf5_streamed"]:
            raw_forensic = {"star": star, "band_family": tr["band_family"], "slab": slab, "block": blk, "channel": ch, "freq_mhz": freq, **raw_forensic}

    row = {
        "star": star,
        "band_family": tr["band_family"],
        "slab": slab,
        "block": blk,
        "channel": ch,
        "global_ch": gch,
        "freq_mhz": freq,
        "d1_bins": d1,
        "snr_on_2nd": snr_on2,
        "snr_off_max": snr_off_max,
        "blk_rfi_5sig_pct": blk_rfi,
        "cutout_on_pix_max": round(on_pix_max, 3),
        "cutout_off_pix_max": round(off_pix_max, 3),
        "cutout_off_spec_max": round(off_spec_max, 3),
        "raw_off_loc_max": raw_forensic["raw_off_loc_max"] if raw_forensic else "",
        "forensic_verdict": verdict,
        "unresolved_eti": unresolved,
        "evidence_summary": evidence,
    }
    return row, raw_forensic


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    cols = fieldnames or (list(rows[0].keys()) if rows else [])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    s2 = json.loads((RES / "N39_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    n36 = json.loads(N36_STAGE3_PATH.read_text(encoding="utf-8"))
    n34 = json.loads(N34_STAGE3_PATH.read_text(encoding="utf-8"))
    n31 = json.loads(N31_STAGE3_PATH.read_text(encoding="utf-8"))
    n26 = json.loads(N26_STAGE3_PATH.read_text(encoding="utf-8"))

    cad_rows = list(csv.DictReader((RES / "N39_CADENCE_SUMMARY.csv").open("r", encoding="utf-8", newline="")))
    diags = list(csv.DictReader((RES / "N39_BLOCK_DIAGNOSTICS.csv").open("r", encoding="utf-8", newline="")))
    triggers = list(csv.DictReader((RES / "N39_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="")))
    bench_rows = list(csv.DictReader((RES / "N39_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))
    cutouts_npz = np.load(RES / "n39_cutouts.npz")
    cutouts = {k: cutouts_npz[k] for k in cutouts_npz.files}

    cad_by_star = {c["star"]: c for c in manifest["cadences"]}
    blk_diags = {(d["star"], d["slab"], int(d["block"])): d for d in diags}

    vet_rows: list[dict] = []
    raw_forensic_cases: list[dict] = []
    for tr in triggers:
        vrow, rcase = vet_trigger(tr, cutouts, blk_diags, cad_by_star, manifest["cadences"])
        vet_rows.append(vrow)
        if rcase is not None:
            raw_forensic_cases.append(rcase)

    vet_cols = [
        "star", "band_family", "slab", "block", "channel", "global_ch", "freq_mhz", "d1_bins",
        "snr_on_2nd", "snr_off_max", "blk_rfi_5sig_pct", "cutout_on_pix_max", "cutout_off_pix_max",
        "cutout_off_spec_max", "raw_off_loc_max", "forensic_verdict", "unresolved_eti", "evidence_summary",
    ]
    write_csv(RES / "N39_STAGE3_FORENSIC_VETTING.csv", vet_rows, fieldnames=vet_cols)

    stage3b_payload = {
        "campaign": "SPOR_N39_STAGE3B_LIVE_RAW_HDF5_FORENSICS",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stage2_triggers_evaluated": len(triggers),
        "raw_hdf5_cases_streamed": len(raw_forensic_cases),
        "scans_streamed_in_ram": sum(int(c.get("scans_streamed", 0)) for c in raw_forensic_cases),
        "cases": raw_forensic_cases,
    }
    (RES / "N39_STAGE3B_RAW_FORENSICS.json").write_text(json.dumps(stage3b_payload, indent=2) + "\n", encoding="utf-8")

    # Top 16 sub-gate tails (4 per channel: G1..G4)
    tail_rows: list[dict] = []
    specs = [
        ("G1_GAJJAR_PLASMA_BROADENED", "g1_on2", "g1_off", 10.0, 14.0),
        ("G2_PARABOLIC_DECHIRP", "g2_on2", "g2_off", 10.0, 14.0),
        ("G3_FINE_SPECTRAL_COMB_V2", "comb_on2", "comb_off_max", 14.0, 14.0),
        ("G4_TEMPORAL_OOK_PACKET_BURST", "g4_on2", "g4_off", 6.8, 6.8),
    ]
    for ch_lbl, col_on, col_off, gate_m3, gate_2 in specs:
        srt = sorted(diags, key=lambda d: float(d[col_on]), reverse=True)[:4]
        for rk, d in enumerate(srt, 1):
            sc = float(d[col_on])
            ofv = float(d[col_off])
            tail_rows.append({
                "channel": ch_lbl, "rank": rk, "star": d["star"], "band_family": d["band_family"],
                "slab": d["slab"], "block": int(d["block"]), "freq_center_mhz": float(d["freq_center_mhz"]),
                "peak_on2_score": sc, "matched_off_max": ofv,
                "gate_min3_or_on2": gate_m3, "gate_2of3": gate_2,
                "margin_below_2of3": round(gate_2 - sc, 3), "blk_rfi_5sig_pct": float(d["rfi_5sig_pct"]),
            })
    write_csv(RES / "N39_SUBGATE_TAIL_AUDIT.csv", tail_rows)

    unresolved_triggers = [v for v in vet_rows if int(v["unresolved_eti"]) > 0]
    unresolved_stars = {v["star"] for v in unresolved_triggers}
    unresolved_blocks = {(v["star"], v["slab"], int(v["block"])) for v in unresolved_triggers}

    def ch_k(prefix: str) -> int:
        return len({v["star"] for v in unresolved_triggers if v["channel"].startswith(prefix)})

    def rate_of(morph: str) -> float:
        sub = [r for r in bench_rows if r["morphology"] == morph]
        return sum(int(r["n39_detected"]) for r in sub) / float(len(sub)) if sub else 0.0

    mean_comp = float(s2["benchmark"]["mean_4ch_recall"])
    rate_g1 = rate_of("GAJJAR_PLASMA_10_350HZ")
    rate_g2 = rate_of("FINE_CURVED_ORBITAL")
    rate_g3 = rate_of("FINE_HARMONIC_COMB")
    rate_g4 = rate_of("TEMPORAL_OOK_PACKET_BURST")

    catalog_rows: list[dict] = []
    for c in cad_rows:
        st = c["star"]
        tr_s = [v for v in vet_rows if v["star"] == st]
        unr_s = sum(int(v["unresolved_eti"]) for v in tr_s)
        catalog_rows.append({**c, "stage3_vetted_triggers": len(tr_s), "unresolved_eti_count": unr_s, "unresolved_star": int(unr_s > 0)})
    write_csv(RES / "N39_69STAR_DR4_CATALOG.csv", catalog_rows)

    n_stars = len(catalog_rows)
    k_all_stars = len(unresolved_stars)
    k_all_blocks = len(unresolved_blocks)
    k_gbtl = len({v["star"] for v in unresolved_triggers if v["band_family"] == "GBT_L"})
    k_gbts = len({v["star"] for v in unresolved_triggers if v["band_family"] == "GBT_S"})
    k_pks = len({v["star"] for v in unresolved_triggers if v["band_family"] == "PARKES_S"})
    k_exo = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r["is_exoplanet_host"]) for r in catalog_rows)})

    n_exo = sum(1 for r in catalog_rows if is_true(r["is_exoplanet_host"]))
    n_gbtl = sum(1 for r in catalog_rows if r["band_family"] == "GBT_L")
    n_gbts = sum(1 for r in catalog_rows if r["band_family"] == "GBT_S")
    n_pks = sum(1 for r in catalog_rows if r["band_family"] == "PARKES_S")
    n_blk_all = int(s2["blocks_clean_total"])

    # Exact prior combined baseline (431 prior fine-channel stars across N11A..N36)
    all431_c = n36["cohorts"]["COMBINED_ALLSKY_LSCX_431STAR_EFF"]
    blk51264_c = n36["cohorts"]["COMBINED_ALLSKY_51264BLOCKS_EFF"]
    exo163_c = n36["cohorts"]["COMBINED_ALLSKY_EXO_FINE_EFF"]
    lb149_c = n34["cohorts"]["COMBINED_ALLSKY_LBAND_EFF"]
    sb256_c = n34["cohorts"]["COMBINED_ALLSKY_SBAND_EFF"]

    pks_n26 = n26["cohorts"]["N26_ALL_25_EFF"]
    pks_n31 = n31["cohorts"]["N31_PARKES_S_EFF"]
    pks_n34 = n34["cohorts"]["N34_PARKES_S_EFF"]

    prior_south_raw = int(pks_n26["n_raw"]) + int(pks_n31["n_raw"]) + int(pks_n34["n_raw"])
    prior_south_eff = float(pks_n26["n_eff"]) + float(pks_n31["n_eff"]) + float(pks_n34["n_eff"])
    prior_south_k = int(pks_n26["k_unresolved"]) + int(pks_n31["k_unresolved"]) + int(pks_n34["k_unresolved"])

    prior_north_raw = int(all431_c["n_raw"]) - prior_south_raw
    prior_north_eff = float(all431_c["n_eff"]) - prior_south_eff
    prior_north_k = int(all431_c["k_unresolved"]) - prior_south_k

    n_north_n39 = n_gbtl + n_gbts
    k_north_n39 = k_gbtl + k_gbts
    comb_north_raw = prior_north_raw + n_north_n39
    comb_north_eff = prior_north_eff + float(n_north_n39) * mean_comp
    comb_south_raw = prior_south_raw + n_pks
    comb_south_eff = prior_south_eff + float(n_pks) * mean_comp

    comb_lb_raw = int(lb149_c["n_raw"]) + n_gbtl
    comb_lb_eff = float(lb149_c["n_eff"]) + float(n_gbtl) * mean_comp
    comb_sb_raw = int(sb256_c["n_raw"]) + n_gbts + n_pks
    comb_sb_eff = float(sb256_c["n_eff"]) + float(n_gbts + n_pks) * mean_comp
    comb_exo_raw = int(exo163_c["n_raw"]) + n_exo
    comb_exo_eff = float(exo163_c["n_eff"]) + float(n_exo) * mean_comp
    comb_all_raw = int(all431_c["n_raw"]) + n_stars
    comb_all_eff = float(all431_c["n_eff"]) + float(n_stars) * mean_comp
    comb_blk_raw = int(blk51264_c["n_raw"]) + n_blk_all
    comb_blk_eff = float(blk51264_c["n_eff"]) + float(n_blk_all) * mean_comp

    cohorts = {
        "N39_ALL_69_RAW": bounds_dict(k_all_stars, float(n_stars), n_stars),
        "N39_ALL_69_EFF": bounds_dict(k_all_stars, float(n_stars) * mean_comp, n_stars),
        "N39_GBT_L_EFF": bounds_dict(k_gbtl, float(n_gbtl) * mean_comp, n_gbtl),
        "N39_GBT_S_EFF": bounds_dict(k_gbts, float(n_gbts) * mean_comp, n_gbts),
        "N39_PARKES_S_28_EFF": bounds_dict(k_pks, float(n_pks) * mean_comp, n_pks),
        "N39_EXO_HOSTS_EFF": bounds_dict(k_exo, float(n_exo) * mean_comp, n_exo),
        "N39_BLOCKS_8832_EFF": bounds_dict(k_all_blocks, float(n_blk_all) * mean_comp, n_blk_all),
        "CH_G1_GAJJAR": bounds_dict(ch_k("G1"), float(n_stars) * rate_g1, n_stars),
        "CH_G2_DECHIRP": bounds_dict(ch_k("G2"), float(n_stars) * rate_g2, n_stars),
        "CH_G3_COMB": bounds_dict(ch_k("G3"), float(n_stars) * rate_g3, n_stars),
        "CH_G4_OOK_PACKET": bounds_dict(ch_k("G4"), float(n_stars) * rate_g4, n_stars),
        "COMBINED_NORTH_GBT_400STAR_EFF": bounds_dict(prior_north_k + k_north_n39, comb_north_eff, comb_north_raw),
        "COMBINED_SOUTH_PARKES_100STAR_EFF": bounds_dict(prior_south_k + k_pks, comb_south_eff, comb_south_raw),
        "COMBINED_ALLSKY_LBAND_EFF": bounds_dict(int(lb149_c["k_unresolved"]) + k_gbtl, comb_lb_eff, comb_lb_raw),
        "COMBINED_ALLSKY_SBAND_EFF": bounds_dict(int(sb256_c["k_unresolved"]) + k_gbts + k_pks, comb_sb_eff, comb_sb_raw),
        "COMBINED_ALLSKY_EXO_FINE_EFF": bounds_dict(int(exo163_c["k_unresolved"]) + k_exo, comb_exo_eff, comb_exo_raw),
        "COMBINED_ALLSKY_LSCX_500STAR_RAW": bounds_dict(int(all431_c["k_unresolved"]) + k_all_stars, float(comb_all_raw), comb_all_raw),
        "COMBINED_ALLSKY_LSCX_500STAR_EFF": bounds_dict(int(all431_c["k_unresolved"]) + k_all_stars, comb_all_eff, comb_all_raw),
        "COMBINED_ALLSKY_60096BLOCKS_EFF": bounds_dict(int(blk51264_c["k_unresolved"]) + k_all_blocks, comb_blk_eff, comb_blk_raw),
    }

    cohort_rows = [{"cohort": k, **v} for k, v in cohorts.items()]
    write_csv(RES / "N39_PREVALENCE_COHORTS.csv", cohort_rows)

    s3_sum = {
        "campaign": "SPOR_N39_GAIA_DR4_500STAR_SUB0P4PCT_LSCX_INFO_RADIO_SETI",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stage2_triggers_total": len(triggers),
        "subgate_tails_audited": len(tail_rows),
        "unresolved_eti_count": len(unresolved_triggers),
        "unresolved_eti_stars": len(unresolved_stars),
        "external_contacts": int(len(unresolved_triggers)),
        "stage3b_raw_forensics_applied": len(raw_forensic_cases) > 0,
        "stage3b_raw_forensics_summary": {
            "raw_cases": len(raw_forensic_cases),
            "scans_streamed_in_ram": stage3b_payload["scans_streamed_in_ram"],
        },
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in vet_rows)),
        "stars_analyzed_n39": n_stars,
        "band_counts_n39": {"GBT_L": n_gbtl, "GBT_S": n_gbts, "PARKES_S": n_pks},
        "exoplanet_hosts_n39": n_exo,
        "mean_signal_recall_pct": s2["benchmark"]["mean_4ch_recall_pct"],
        "null_noise_fpr_pct": s2["benchmark"]["null_noise_fpr_pct"],
        "classical_1bin_completeness_pct": s2["benchmark"]["classical_1bin_completeness_pct"],
        "combined_exoplanet_hosts_total": comb_exo_raw,
        "combined_lband_stars_total": comb_lb_raw,
        "combined_sband_stars_total": comb_sb_raw,
        "combined_north_gbt_stars_total": comb_north_raw,
        "combined_south_parkes_stars_total": comb_south_raw,
        "combined_allsky_lscx_stars_total": comb_all_raw,
        "combined_allsky_lscx_scans_total": int(s2["combined_allsky_lscx_scans_total"]),
        "combined_allsky_lscx_blocks_total": comb_blk_raw,
        "combined_allsky_clean_bw_mhz": float(s2["combined_allsky_lscx_clean_bw_mhz"]),
        "cohorts": cohorts,
    }
    (RES / "N39_STAGE3_SUMMARY.json").write_text(json.dumps(s3_sum, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N39 Stage 3 DONE] {len(triggers)} triggers -> {len(unresolved_triggers)} UNRESOLVED | "
        f"{len(tail_rows)}/16 tails audited | 500-star L+S+C+X Jeffreys f95={cohorts['COMBINED_ALLSKY_LSCX_500STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw={cohorts['COMBINED_ALLSKY_LSCX_500STAR_RAW']['jeffreys_f95_pct']:.5f}%), "
        f"North400={cohorts['COMBINED_NORTH_GBT_400STAR_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"South100={cohorts['COMBINED_SOUTH_PARKES_100STAR_EFF']['jeffreys_f95_pct']:.5f}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
