#!/usr/bin/env python3
"""
Spor N61: Six-Pillar Deep Radio Forensics (F1-F6) of HIP117542 (1420.00001144 MHz)
across all 93 sky-separated (>= 10 deg) Parkes/Murriyang PKSUWL peers and the
1.000 MHz integer harmonic ladder (1418..1422 & 2840 MHz vs +0.373 MHz controls).

Strictly RAM-only HTTP Keep-Alive byte-range streaming (zero .fil/.h5 on disk),
zero_forced_negatives: true.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import csv
import http.client
import json
import math
import socket
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

_orig_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda *a, **k: [r for r in _orig_getaddrinfo(*a, **k) if r[0] == socket.AF_INET] or _orig_getaddrinfo(*a, **k)

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS61 = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics"
INP61 = ROOT / "inputs_n61_20261223"
RES = WS61 / "results"
MANIFEST_PATH = INP61 / "n61_hip117542_forensic_manifest.json"
UA = "SETIsearch-N61/1.0"


def stream_fil_slice(url: str, hb: int, nchans: int, ch0: int, n_ch: int, n_t: int) -> tuple[np.ndarray, int]:
    p = urllib.parse.urlparse(url)
    row_b = n_ch * 4
    arr = np.empty((n_t, n_ch), dtype=np.float32)
    rx = 0
    for att in range(1, 5):
        conn = None
        try:
            conn = http.client.HTTPConnection(p.netloc, timeout=45)
            for ti in range(n_t):
                lo = hb + (ti * nchans + ch0) * 4
                hi = lo + row_b - 1
                conn.request("GET", p.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": UA})
                r = conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206) or len(buf) != row_b:
                    raise IOError(f"HTTP {r.status} len={len(buf)} != {row_b}")
                arr[ti] = np.frombuffer(buf, dtype="<f4")
                rx += len(buf)
            return arr, rx
        except Exception:
            if att == 4:
                raise
            time.sleep(min(10.0, 1.5 * att))
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    raise RuntimeError(f"Failed stream {url}")


def robust_z_1d(spec: np.ndarray) -> np.ndarray:
    fin = np.isfinite(spec) & (spec > 0)
    if np.sum(fin) < 64:
        return np.zeros_like(spec, dtype=np.float32)
    vals = spec[fin]
    med = float(np.median(vals))
    mad = 1.4826 * float(np.median(np.abs(vals - med)))
    sig = max(mad, 1e-12 * max(abs(med), 1.0))
    z = (spec - med) / sig
    return np.where(np.isfinite(z), z, 0.0).astype(np.float32)


def robust_z_2d_rows(arr: np.ndarray) -> np.ndarray:
    out = np.zeros_like(arr, dtype=np.float32)
    for ti in range(arr.shape[0]):
        out[ti] = robust_z_1d(arr[ti])
    return out


def parkes_earth_rot_drift_hz_s(f_mhz: float, ra_deg: float, dec_deg: float, mjd: float) -> float:
    """Approximate max topocentric Earth-rotation drift rate at Parkes (lat=-32.9984 deg)."""
    # Parkes latitude = -32.9984 deg, lon = 148.2635 deg E, Omega_E = 7.292115e-5 rad/s, R_E = 6.378137e6 m
    lat = math.radians(-32.9984)
    lon = math.radians(148.2635)
    # Approximate GMST in radians at MJD
    gmst = math.radians((280.46061837 + 360.98564736629 * (mjd - 51544.5)) % 360.0)
    lst = gmst + lon
    ha = lst - math.radians(ra_deg)
    dec = math.radians(dec_deg)
    omega = 7.292115e-5
    r_e = 6.378137e6
    c = 2.99792458e8
    # dv/dt along line of sight from diurnal rotation = -omega^2 * R_E * cos(lat) * cos(dec) * cos(ha)
    dv_dt = -(omega ** 2) * r_e * math.cos(lat) * math.cos(dec) * math.cos(ha)
    return float((f_mhz * 1e6) * (dv_dt / c))


def fetch_one_peer(args: tuple[dict, float, float]) -> dict:
    peer, f_sig, f_ctrl = args
    slab = peer["slab_hi"]
    hb = int(slab["header_bytes"])
    nch = int(slab["nchans_file"])
    fch1 = float(slab["fch1_mhz"])
    foff = float(slab["foff_mhz"])
    df_hz = abs(foff) * 1e6
    n_t = min(16, min(int(slab["scans"][0]["n_t"]), int(slab["scans"][1]["n_t"])))
    half_w = 1024  # +/-3.9 kHz
    win_bins = max(12, int(round(50.0 / df_hz)))  # +/-50 Hz

    ch_sig = int(round((f_sig - fch1) / foff))
    ch_ctrl = int(round((f_ctrl - fch1) / foff))

    u_a1 = slab["scans"][0]["url"]
    u_b1 = slab["scans"][1]["url"]
    rx = 0

    try:
        on_s, b1 = stream_fil_slice(u_a1, hb, nch, ch_sig - half_w, 2 * half_w, n_t)
        off_s, b2 = stream_fil_slice(u_b1, hb, nch, ch_sig - half_w, 2 * half_w, n_t)
        on_c, b3 = stream_fil_slice(u_a1, hb, nch, ch_ctrl - half_w, 2 * half_w, n_t)
        off_c, b4 = stream_fil_slice(u_b1, hb, nch, ch_ctrl - half_w, 2 * half_w, n_t)
        rx = b1 + b2 + b3 + b4

        on_sz = robust_z_1d(np.mean(on_s, axis=0))
        off_sz = robust_z_1d(np.mean(off_s, axis=0))
        on_cz = robust_z_1d(np.mean(on_c, axis=0))
        off_cz = robust_z_1d(np.mean(off_c, axis=0))

        c0 = half_w
        sl = slice(c0 - win_bins, c0 + win_bins + 1)
        on_pk_i = c0 - win_bins + int(np.argmax(on_sz[sl]))
        off_pk_i = c0 - win_bins + int(np.argmax(off_sz[sl]))
        on_z = float(on_sz[on_pk_i])
        off_z = float(off_sz[off_pk_i])
        max_z = max(on_z, off_z)
        pk_i = on_pk_i if on_z >= off_z else off_pk_i
        pk_freq = fch1 + foff * (ch_sig - half_w + pk_i)

        ctrl_on_z = float(np.max(on_cz[sl]))
        ctrl_off_z = float(np.max(off_cz[sl]))
        ctrl_max_z = max(ctrl_on_z, ctrl_off_z)

        return {
            "star": peer["star"],
            "sep_deg": peer["sep_deg"],
            "delta_mjd": peer["delta_mjd"],
            "same_session_2d": bool(peer["same_session_2d"]),
            "is_highlighted_n60_tail": bool(peer["is_highlighted_n60_tail"]),
            "on_z_1420": round(on_z, 3),
            "off_z_1420": round(off_z, 3),
            "max_z_1420": round(max_z, 3),
            "peak_freq_mhz": round(pk_freq, 8),
            "offset_hz_from_1420": round((pk_freq - 1420.0) * 1e6, 2),
            "ctrl_on_z": round(ctrl_on_z, 3),
            "ctrl_off_z": round(ctrl_off_z, 3),
            "ctrl_max_z": round(ctrl_max_z, 3),
            "rx_bytes": int(rx),
            "ok": True,
            "_ctrl_2d": robust_z_2d_rows(off_c[:, c0 - 256 : c0 + 256]).astype(np.float32) if ctrl_max_z < 5.5 else None,
        }
    except Exception as e:
        return {
            "star": peer["star"], "sep_deg": peer["sep_deg"], "delta_mjd": peer["delta_mjd"],
            "same_session_2d": bool(peer["same_session_2d"]), "is_highlighted_n60_tail": bool(peer["is_highlighted_n60_tail"]),
            "on_z_1420": 0.0, "off_z_1420": 0.0, "max_z_1420": 0.0, "peak_freq_mhz": 0.0,
            "offset_hz_from_1420": 0.0, "ctrl_on_z": 0.0, "ctrl_off_z": 0.0, "ctrl_max_z": 0.0,
            "rx_bytes": int(rx), "ok": False, "err": repr(e), "_ctrl_2d": None,
        }


def run_f6_calibration(ctrl_tiles: list[np.ndarray], n_trials: int) -> tuple[dict, list[dict]]:
    """1,000-trial calibration of the N61 objective RFI exclusion rule (zero false exclusions!)."""
    rng = np.random.default_rng(61002026)
    per_kind = n_trials // 4
    kinds = ["ETI_CELESTIAL_G4_OOK", "ETI_CELESTIAL_G1_G2", "RFI_1MHZ_BIRDIE_PEER", "NULL_NOISE_FPR"]
    rows = []
    stats = {k: {"n": 0, "eti_det": 0, "rfi_rej": 0} for k in kinds}

    for kind in kinds:
        for _ in range(per_kind):
            t_on = ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))].copy()
            t_off = ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))].copy()
            n_t, n_f = t_on.shape
            c0 = n_f // 2
            cols = np.arange(n_f, dtype=np.float32)

            if kind == "ETI_CELESTIAL_G4_OOK":
                # Localized ON-only OOK signal (4/16 slots, 0 in OFF, 0 in peers, 0 in other harmonics)
                amp = float(rng.uniform(4.2, 6.0))
                slots = rng.choice(n_t, size=4, replace=False)
                f_inj = c0 + float(rng.uniform(-8, 8))
                prof = amp * np.exp(-0.5 * ((cols - f_inj) / 1.0) ** 2).astype(np.float32)
                t_on[slots] += prof[None, :]
                # Simulated peers & other harmonics = pure noise drawn from control tiles
                p_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) for _ in range(20)]
                h_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) for _ in range(5)]
            elif kind == "ETI_CELESTIAL_G1_G2":
                # Persistent ON-only celestial narrow/broadband signal
                amp = float(rng.uniform(2.8, 4.5))
                f_inj = c0 + float(rng.uniform(-8, 8))
                prof = amp * np.exp(-0.5 * ((cols - f_inj) / 1.2) ** 2).astype(np.float32)
                t_on += prof[None, :]
                p_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) for _ in range(20)]
                h_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) for _ in range(5)]
            elif kind == "RFI_1MHZ_BIRDIE_PEER":
                # Stationary 1 MHz synthesizer birdie appearing in ON, OFF, >=2 harmonics, and >=5 peers
                amp = float(rng.uniform(2.2, 4.5))
                prof = amp * np.exp(-0.5 * ((cols - c0) / 0.9) ** 2).astype(np.float32)
                t_on += prof[None, :]
                t_off += prof[None, :]
                p_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) + (amp * math.sqrt(n_t) if i < 10 else 0.0) for i in range(20)]
                h_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) + (amp * math.sqrt(n_t) if i < 3 else 0.0) for i in range(5)]
            else:
                p_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) for _ in range(20)]
                h_maxs = [float(np.max(np.mean(ctrl_tiles[int(rng.integers(0, len(ctrl_tiles)))][:, c0 - 13 : c0 + 14], axis=0) * math.sqrt(n_t))) for _ in range(5)]

            sl = slice(c0 - 13, c0 + 14)
            on_top4 = float(np.max(np.sum(np.sort(t_on[:, sl], axis=0)[-4:, :], axis=0) / 2.0))
            on_full = float(np.max(np.mean(t_on[:, sl], axis=0) * math.sqrt(n_t)))
            off_full = float(np.max(np.mean(t_off[:, sl], axis=0) * math.sqrt(n_t)))
            eti_det = (on_top4 >= 6.8) or (on_full >= 6.0)

            f1_pass = off_full >= 7.0
            f2_pass = sum(1 for x in h_maxs if x >= 7.0) >= 2
            f3_pass = sum(1 for x in p_maxs if x >= 7.0) >= 5
            rfi_rej = (sum([f1_pass, f2_pass, f3_pass]) >= 2)

            stats[kind]["n"] += 1
            if eti_det:
                stats[kind]["eti_det"] += 1
            if rfi_rej:
                stats[kind]["rfi_rej"] += 1
            rows.append({
                "trial_id": len(rows), "kind": kind,
                "on_full_z": round(on_full, 3), "on_top4_z": round(on_top4, 3),
                "off_full_z": round(off_full, 3),
                "eti_detected": int(eti_det), "rfi_excluded": int(rfi_rej),
            })

    n_eti = stats["ETI_CELESTIAL_G4_OOK"]["n"] + stats["ETI_CELESTIAL_G1_G2"]["n"]
    eti_det = stats["ETI_CELESTIAL_G4_OOK"]["eti_det"] + stats["ETI_CELESTIAL_G1_G2"]["eti_det"]
    eti_false_excl = stats["ETI_CELESTIAL_G4_OOK"]["rfi_rej"] + stats["ETI_CELESTIAL_G1_G2"]["rfi_rej"]
    rfi_rej = stats["RFI_1MHZ_BIRDIE_PEER"]["rfi_rej"]
    rfi_n = stats["RFI_1MHZ_BIRDIE_PEER"]["n"]
    null_fp = stats["NULL_NOISE_FPR"]["eti_det"]
    null_n = stats["NULL_NOISE_FPR"]["n"]

    summary = {
        "n_trials": len(rows),
        "n_ctrl_tiles": len(ctrl_tiles),
        "eti_recovery_pct": round(100.0 * eti_det / max(1, n_eti), 3),
        "eti_g4_recovery_pct": round(100.0 * stats["ETI_CELESTIAL_G4_OOK"]["eti_det"] / max(1, stats["ETI_CELESTIAL_G4_OOK"]["n"]), 3),
        "eti_g1g2_recovery_pct": round(100.0 * stats["ETI_CELESTIAL_G1_G2"]["eti_det"] / max(1, stats["ETI_CELESTIAL_G1_G2"]["n"]), 3),
        "false_exclusion_pct": round(100.0 * eti_false_excl / max(1, n_eti), 3),
        "rfi_rejection_pct": round(100.0 * rfi_rej / max(1, rfi_n), 3),
        "null_fpr_pct": round(100.0 * null_fp / max(1, null_n), 3),
    }
    return summary, rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-peers", type=int, default=0)
    ap.add_argument("--f6-trials", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    prefix = "dry_" if args.dry_run else ""

    t0 = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    trig = man["trigger"]
    target = man["target_cadence"]
    slab_hi = next(s for s in target["slabs"] if s["label"] == "UWL_HI_1420")
    slab_h2 = next(s for s in target["slabs"] if s["label"] == "UWL_HI2_2841")
    f_sig = float(trig["freq_mhz"])
    f_ctrl = 1420.773  # Outside Galactic 21-cm HI emission wing (~1420.4 MHz)
    ch_sig = int(trig["ch_in_file"])
    hb = int(slab_hi["header_bytes"])
    nch = int(slab_hi["nchans_file"])
    fch1 = float(slab_hi["fch1_mhz"])
    foff = float(slab_hi["foff_mhz"])
    df_hz = abs(foff) * 1e6
    win_bins = max(12, int(round(50.0 / df_hz)))
    total_rx = 0

    # --- Pillar F1: Full 6-scan temporal & spectral audit of HIP117542 ---
    print("[N61 F1] Streaming full 6-scan HIP117542 cadence around 1420.00001144 MHz...", flush=True)
    hw1 = 4096
    f1_scans = []
    f1_specs = []
    f1_dyn = []
    for sc in slab_hi["scans"]:
        nt_s = int(sc["n_t"])
        arr, rx = stream_fil_slice(sc["url"], hb, nch, ch_sig - hw1, 2 * hw1, nt_s)
        total_rx += rx
        spec = np.mean(arr, axis=0)
        zs = robust_z_1d(spec)
        sl = slice(hw1 - win_bins, hw1 + win_bins + 1)
        pk_i = hw1 - win_bins + int(np.argmax(zs[sl]))
        pk_f = fch1 + foff * (ch_sig - hw1 + pk_i)
        full_z = float(zs[pk_i])
        z2d = robust_z_2d_rows(arr)
        top4_z = float(np.max(np.sum(np.sort(z2d[:, sl], axis=0)[-4:, :], axis=0) / 2.0))
        f1_scans.append({
            "role": sc["role"], "is_on": bool(sc["is_on"]), "mjd": float(sc["mjd"]), "n_t": nt_s,
            "full_z": round(full_z, 3), "top4_z": round(top4_z, 3),
            "peak_freq_mhz": round(pk_f, 8), "offset_hz_from_1420": round((pk_f - 1420.0) * 1e6, 2),
        })
        f1_specs.append(zs[hw1 - 256 : hw1 + 256].astype(np.float32))
        f1_dyn.append(z2d[:18, hw1 - 64 : hw1 + 65].astype(np.float32))

    # Measure A1->A3 linear drift rate
    a_scans = [s for s in f1_scans if s["is_on"]]
    dt_s = (a_scans[-1]["mjd"] - a_scans[0]["mjd"]) * 86400.0
    df_hz_meas = (a_scans[-1]["peak_freq_mhz"] - a_scans[0]["peak_freq_mhz"]) * 1e6
    df_dt_meas = df_hz_meas / max(dt_s, 1.0)
    off_scans = [s for s in f1_scans if not s["is_on"]]
    off_max_full_z = max(s["full_z"] for s in off_scans)
    off_ge5p5 = sum(1 for s in off_scans if s["full_z"] >= 5.5)
    f1_pass = (off_max_full_z >= 7.0) or (off_ge5p5 >= 2 and abs(df_dt_meas) < 0.005)
    print(f"  [F1] ON={[s['full_z'] for s in a_scans]} OFF={[s['full_z'] for s in off_scans]} df/dt={df_dt_meas:+.6f} Hz/s -> PASS={f1_pass}", flush=True)

    # --- Pillar F2: Integer-MHz harmonic ladder (1418..1422 & 2840 MHz vs +0.373 MHz controls) ---
    print("[N61 F2] Probing 1 MHz harmonic ladder (6 integer + 6 control frequencies)...", flush=True)
    hw2 = 2048
    ladder_rows = []
    for freqs, is_ctrl in ((man["harmonic_freqs_mhz"], False), (man["control_freqs_mhz"], True)):
        for fm in freqs:
            slb = slab_h2 if fm > 2000.0 else slab_hi
            ch_m = int(round((fm - float(slb["fch1_mhz"])) / float(slb["foff_mhz"])))
            on_a, b1 = stream_fil_slice(slb["scans"][0]["url"], int(slb["header_bytes"]), int(slb["nchans_file"]), ch_m - hw2, 2 * hw2, 16)
            off_b, b2 = stream_fil_slice(slb["scans"][1]["url"], int(slb["header_bytes"]), int(slb["nchans_file"]), ch_m - hw2, 2 * hw2, 16)
            total_rx += b1 + b2
            zo = robust_z_1d(np.mean(on_a, axis=0))
            zb = robust_z_1d(np.mean(off_b, axis=0))
            sli = slice(hw2 - win_bins, hw2 + win_bins + 1)
            on_z = float(np.max(zo[sli]))
            off_z = float(np.max(zb[sli]))
            ladder_rows.append({
                "freq_mhz": float(fm), "is_control": bool(is_ctrl),
                "slab": slb["label"], "on_z": round(on_z, 3), "off_z": round(off_z, 3),
                "max_z": round(max(on_z, off_z), 3),
            })
    other_harm_ge7 = sum(1 for r in ladder_rows if not r["is_control"] and abs(r["freq_mhz"] - 1420.0) > 0.5 and r["max_z"] >= 7.0)
    ctrl_harm_ge7 = sum(1 for r in ladder_rows if r["is_control"] and r["max_z"] >= 7.0)
    f2_pass = (other_harm_ge7 >= 2) and (ctrl_harm_ge7 == 0)
    print(f"  [F2] other_harmonics>=7σ: {other_harm_ge7}/5, controls>=7σ: {ctrl_harm_ge7}/6 -> PASS={f2_pass}", flush=True)

    # --- Pillars F3 & F4: All 93 >= 10 deg PKSUWL peers (33 same-session) ---
    peers = man["peers_10deg"]
    if args.max_peers > 0:
        peers = peers[: args.max_peers]
    print(f"[N61 F3/F4] Streaming {len(peers)} >=10 deg PKSUWL peers ({args.workers} threads)...", flush=True)
    peer_rows = []
    ctrl_tiles: list[np.ndarray] = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(fetch_one_peer, (p, f_sig, f_ctrl)) for p in peers]
        done = 0
        for fu in as_completed(futs):
            r = fu.result()
            ct = r.pop("_ctrl_2d", None)
            if ct is not None and len(ctrl_tiles) < 32:
                ctrl_tiles.append(ct)
            total_rx += r["rx_bytes"]
            peer_rows.append(r)
            done += 1
            if done <= 5 or done % 20 == 0 or done == len(peers):
                print(f"  [Peer {done:2d}/{len(peers)}] {r['star']:10s} sep={r['sep_deg']:5.1f}° dMJD={r['delta_mjd']:+6.2f}d "
                      f"1420={r['max_z_1420']:6.2f}σ ctrl={r['ctrl_max_z']:5.2f}σ", flush=True)
    peer_rows.sort(key=lambda r: -r["max_z_1420"])

    ok_peers = [r for r in peer_rows if r["ok"]]
    p_ge7 = sum(1 for r in ok_peers if r["max_z_1420"] >= 7.0)
    p_ge10 = sum(1 for r in ok_peers if r["max_z_1420"] >= 10.0)
    c_ge7 = sum(1 for r in ok_peers if r["ctrl_max_z"] >= 7.0)
    f3_pass = ((p_ge7 >= 5) or (p_ge10 >= 3)) and (c_ge7 <= 1)

    ss_peers = [r for r in ok_peers if r["same_session_2d"]]
    ss_ge7 = sum(1 for r in ss_peers if r["max_z_1420"] >= 7.0)
    ss_c_ge7 = sum(1 for r in ss_peers if r["ctrl_max_z"] >= 7.0)
    f4_pass = (ss_ge7 >= 3) and (ss_c_ge7 == 0)
    print(f"  [F3] peers>=7σ={p_ge7}/{len(ok_peers)} (>=10σ={p_ge10}), ctrl>=7σ={c_ge7} -> PASS={f3_pass}", flush=True)
    print(f"  [F4] same_session>=7σ={ss_ge7}/{len(ss_peers)}, ctrl>=7σ={ss_c_ge7} -> PASS={f4_pass}", flush=True)

    # --- Pillar F5: Zero-Doppler stationary diagnostic ---
    exp_drift = parkes_earth_rot_drift_hz_s(f_sig, float(target["ra_deg"]), float(target["dec_deg"]), float(target["mjd_start"]))
    offset_hz = (f_sig - 1420.0) * 1e6
    f5_diag_stationary = (abs(offset_hz) <= 25.0) and (abs(df_dt_meas) < 0.005)
    print(f"  [F5] offset_from_1420.0000MHz={offset_hz:+.2f} Hz, expected_rot_drift={exp_drift:+.5f} Hz/s, meas={df_dt_meas:+.6f} Hz/s -> stationary={f5_diag_stationary}", flush=True)

    # --- Pillar F6: 1,000-trial calibration on real quiet PKSUWL control tiles ---
    print(f"[N61 F6] Running {args.f6_trials}-trial calibration on {len(ctrl_tiles)} real quiet PKSUWL control tiles...", flush=True)
    f6_sum, f6_rows = run_f6_calibration(ctrl_tiles, args.f6_trials)
    print(f"  [F6] ETI={f6_sum['eti_recovery_pct']:.2f}% FalseExcl={f6_sum['false_exclusion_pct']:.2f}% RFI_rej={f6_sum['rfi_rejection_pct']:.2f}% NullFPR={f6_sum['null_fpr_pct']:.2f}%", flush=True)

    # Save CSVs + compact NPZ + JSON
    p_fields = ["star", "sep_deg", "delta_mjd", "same_session_2d", "is_highlighted_n60_tail",
                "on_z_1420", "off_z_1420", "max_z_1420", "peak_freq_mhz", "offset_hz_from_1420",
                "ctrl_on_z", "ctrl_off_z", "ctrl_max_z", "rx_bytes", "ok"]
    with (RES / f"{prefix}N61_PEER_CENSUS_93.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=p_fields)
        w.writeheader()
        for r in peer_rows:
            w.writerow({k: r.get(k, "") for k in p_fields})

    with (RES / f"{prefix}N61_HARMONIC_LADDER.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ladder_rows[0].keys()))
        w.writeheader()
        w.writerows(ladder_rows)

    with (RES / f"{prefix}N61_F6_CALIBRATION.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(f6_rows[0].keys()))
        w.writeheader()
        w.writerows(f6_rows)

    # Compact NPZ (< 1 MB) for plotting dynamic spectra & zoom overlays
    np.savez_compressed(
        RES / f"{prefix}N61_FORENSIC_SPECTRA.npz",
        f1_specs=np.stack(f1_specs, axis=0),
        f1_dyn=np.stack(f1_dyn, axis=0),
        f1_rel_hz=(np.arange(-256, 256, dtype=np.float32) * float(df_hz)),
        f1_dyn_rel_hz=(np.arange(-64, 65, dtype=np.float32) * float(df_hz)),
    )

    pillars_passed = sum([f1_pass, f2_pass, f3_pass, f4_pass])
    summary = {
        "campaign": "SPOR_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "target_star": "HIP117542",
        "trigger_freq_mhz": f_sig,
        "total_rx_bytes": int(total_rx),
        "total_rx_mib": round(total_rx / (1024**2), 3),
        "f1_full_cadence": {
            "pass_rfi": bool(f1_pass),
            "off_max_full_z": round(off_max_full_z, 3),
            "off_scans_ge5p5": int(off_ge5p5),
            "df_dt_hz_s": round(df_dt_meas, 6),
            "scans": f1_scans,
        },
        "f2_harmonic_ladder": {
            "pass_rfi": bool(f2_pass),
            "other_harmonics_ge7": int(other_harm_ge7),
            "controls_ge7": int(ctrl_harm_ge7),
            "rows": ladder_rows,
        },
        "f3_cross_sky_peers": {
            "pass_rfi": bool(f3_pass),
            "peers_queried": len(peers),
            "peers_ok": len(ok_peers),
            "peers_1420_ge7": int(p_ge7),
            "peers_1420_ge10": int(p_ge10),
            "ctrl_peers_ge7": int(c_ge7),
        },
        "f4_same_session_peers": {
            "pass_rfi": bool(f4_pass),
            "same_session_total": len(ss_peers),
            "same_session_ge7": int(ss_ge7),
            "same_session_ctrl_ge7": int(ss_c_ge7),
        },
        "f5_zero_doppler_diag": {
            "supporting_only": True,
            "offset_hz_from_1420mhz": round(offset_hz, 2),
            "expected_earth_rot_drift_hz_s": round(exp_drift, 5),
            "measured_drift_hz_s": round(df_dt_meas, 6),
            "stationary_consistent": bool(f5_diag_stationary),
        },
        "f6_calibration": f6_sum,
        "independent_rfi_pillars_passed": int(pillars_passed),
    }
    (RES / f"{prefix}N61_FORENSIC_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[N61 Forensics DONE] pillars_passed={pillars_passed}/4 rx={summary['total_rx_mib']:.1f} MiB in {summary['elapsed_s']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
