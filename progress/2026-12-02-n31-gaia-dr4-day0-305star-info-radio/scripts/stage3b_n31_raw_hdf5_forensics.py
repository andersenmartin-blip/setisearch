#!/usr/bin/env python3
"""Stage 3B for Spor N31: Reproducible Raw HDF5 HTTP-Range Forensics.

Streams strictly in RAM (zero .h5/.npy files on disk) the targeted raw HDF5 blocks for:
1. HIP87558 and peer HIP7078 (GBT_L HI_1420 block 14, gch 229376..245760 around 1420.8984375 MHz / gch=232960).
2. HIP84051 and peer HIP91438 (PARKES_S CH_3264 blocks 31-32, gch 507904..540672 around PFB DC gch=524288 / 3263.9765625 MHz),
   plus cross-reference to Spor N26 HIP56998 blocks 31-32 in N26_BLOCK_DIAGNOSTICS.csv.
"""
from __future__ import annotations

import csv
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch"
WS26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio"
INP31 = ROOT / "inputs_n31_20261202"
RES = WS31 / "results"
SCRIPTS_DIR = WS31 / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from n31_dr4_info_radio_analyzer import KeepAliveRangeFile  # noqa: E402
import h5py  # noqa: E402


def angular_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cos_ang = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    cos_ang = max(-1.0, min(1.0, cos_ang))
    return math.degrees(math.acos(cos_ang))


def stream_raw_slice(url: str, c0: int, c1: int) -> tuple[np.ndarray, dict]:
    """Stream [:, c0:c1] strictly in RAM via HTTP/HTTPS Range with retries."""
    for att in range(1, 5):
        rf = KeepAliveRangeFile(url)
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                arr = np.asarray(ds[:, 0, c0:c1] if ds.ndim == 3 else ds[:, c0:c1], dtype=np.float32)
            return arr, at
        except Exception as exc:
            if att == 4:
                raise RuntimeError(f"Failed streaming {url} [{c0}:{c1}]: {exc}") from exc
            time.sleep(2 * att)
        finally:
            rf.close()
    raise RuntimeError(f"Unreachable streaming error for {url}")


def inspect_star_blocks(cad: dict, slab_key: str, blk0: int, blk1: int, target_gch: int, include_profile: bool = False) -> list[dict]:
    c0_slab = int(cad[f"{slab_key}_c0"])
    c0 = c0_slab + blk0 * 16384
    c1 = c0_slab + blk1 * 16384
    target_rel = target_gch - blk0 * 16384
    rows: list[dict] = []
    for sc in cad["scans"]:
        arr, at = stream_raw_slice(sc["url"], c0, c1)
        fch1 = float(at["fch1"])
        foff = float(at["foff"])
        tstart = float(at.get("tstart", sc.get("mjd", 0.0)))
        src = at.get("source_name", b"")
        if isinstance(src, bytes):
            src = src.decode("utf-8", "ignore").strip()

        med = np.median(arr, axis=1, keepdims=True)
        mad = np.median(np.abs(arr - med), axis=1, keepdims=True) * 1.4826 + 1e-12
        z = (arr - med) / mad
        spec = np.mean(z, axis=0) * math.sqrt(float(z.shape[0]))

        pk = int(np.argmax(spec))
        pk_pix = np.unravel_index(int(np.argmax(z)), z.shape)
        peak_gch = blk0 * 16384 + pk
        peak_freq = fch1 + (c0 + pk) * foff
        target_freq = fch1 + (c0 + target_rel) * foff
        target_spec_z = float(spec[target_rel])
        target_pix_max = float(np.max(z[:, target_rel]))

        rec = {
            "role": sc["role"],
            "is_off": sc["role"] in ("B1", "C1", "D1"),
            "source_name": src,
            "tstart": round(tstart, 6),
            "fch1_mhz": round(fch1, 7),
            "foff_mhz": foff,
            "n_time": int(z.shape[0]),
            "spec_max": round(float(spec[pk]), 4),
            "pix_max": round(float(z[pk_pix]), 4),
            "peak_gch": int(peak_gch),
            "peak_freq_mhz": round(float(peak_freq), 7),
            "target_gch": int(target_gch),
            "target_freq_mhz": round(float(target_freq), 7),
            "target_spec_z": round(target_spec_z, 4),
            "target_pix_max": round(target_pix_max, 4),
        }
        if include_profile:
            rec["target_time_profile_z"] = [round(float(v), 3) for v in z[:, target_rel]]
        rows.append(rec)
    return rows


def main() -> int:
    man = json.loads((INP31 / "n31_dr4_50star_fine_manifest.json").read_text(encoding="utf-8"))
    cmap = {c["star"]: c for c in man["cadences"]}

    # 1. Birdie case: HIP87558 vs HIP7078 at HI_1420 block 14, gch=232960
    c_87558 = cmap["HIP87558"]
    c_7078 = cmap["HIP7078"]
    scans_87558 = inspect_star_blocks(c_87558, "slab_a", 14, 15, 232960, include_profile=True)
    scans_7078 = inspect_star_blocks(c_7078, "slab_a", 14, 15, 232960, include_profile=True)

    off_87558 = [s for s in scans_87558 if s["is_off"]]
    off_7078 = [s for s in scans_7078 if s["is_off"]]
    on_87558 = [s for s in scans_87558 if not s["is_off"]]
    sep_birdie = angular_sep_deg(float(c_87558["ra_deg"]), float(c_87558["dec_deg"]), float(c_7078["ra_deg"]), float(c_7078["dec_deg"]))
    delta_days_birdie = abs(float(scans_7078[0]["tstart"]) - float(scans_87558[0]["tstart"]))

    birdie_case = {
        "star": "HIP87558",
        "slab": "HI_1420",
        "block": 14,
        "birdie_gch": 232960,
        "birdie_freq_mhz": round(float(scans_87558[0]["target_freq_mhz"]), 7),
        "n_raw_off_scans_ge10sig": sum(1 for s in off_87558 if s["target_spec_z"] >= 10.0),
        "raw_on_spec_max": max(s["target_spec_z"] for s in on_87558),
        "raw_off_spec_min": min(s["target_spec_z"] for s in off_87558),
        "raw_off_spec_max": max(s["target_spec_z"] for s in off_87558),
        "peer_star": "HIP7078",
        "peer_angular_sep_deg": round(sep_birdie, 3),
        "delta_days": round(delta_days_birdie, 4),
        "peer_on_spec_max": max(s["target_spec_z"] for s in scans_7078 if not s["is_off"]),
        "peer_off_spec_max": max(s["target_spec_z"] for s in off_7078),
        "target_scans": scans_87558,
        "peer_scans": scans_7078,
    }

    # 2. PFB DC saturation ringing case: HIP84051 vs HIP91438 at CH_3264 blocks 31-32, gch=524288
    c_84051 = cmap["HIP84051"]
    c_91438 = cmap["HIP91438"]
    scans_84051 = inspect_star_blocks(c_84051, "slab_b", 31, 33, 524288, include_profile=False)
    scans_91438 = inspect_star_blocks(c_91438, "slab_b", 31, 33, 524288, include_profile=False)

    on_84051 = [s for s in scans_84051 if not s["is_off"]]
    off_84051 = [s for s in scans_84051 if s["is_off"]]
    off_91438 = [s for s in scans_91438 if s["is_off"]]
    sep_dc = angular_sep_deg(float(c_84051["ra_deg"]), float(c_84051["dec_deg"]), float(c_91438["ra_deg"]), float(c_91438["dec_deg"]))
    delta_min_dc = abs(float(scans_91438[0]["tstart"]) - float(scans_84051[0]["tstart"])) * 1440.0

    n26_crossref: list[dict] = []
    n26_diag = WS26 / "results/N26_BLOCK_DIAGNOSTICS.csv"
    if n26_diag.exists():
        with n26_diag.open("r", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r.get("star") == "HIP56998" and r.get("slab") == "CH_3264" and int(r.get("block", -1)) in (31, 32):
                    n26_crossref.append({
                        "star": r["star"],
                        "slab": r["slab"],
                        "block": int(r["block"]),
                        "freq_center_mhz": float(r["freq_center_mhz"]),
                        "comb_on2": float(r["comb_on2"]),
                        "comb_off_max": float(r["comb_off_max"]),
                    })

    pfb_dc_case = {
        "star": "HIP84051",
        "slab": "CH_3264",
        "adjacent_blocks": [31, 32],
        "dc_gch": 524288,
        "dc_freq_mhz": round(float(scans_84051[0]["target_freq_mhz"]), 7),
        "dc_on_spec_max": max(s["target_spec_z"] for s in on_84051),
        "n_raw_off_dc_ge10000sig": sum(1 for s in off_84051 if s["target_spec_z"] >= 10000.0),
        "dc_off_spec_min": min(s["target_spec_z"] for s in off_84051),
        "dc_off_spec_max": max(s["target_spec_z"] for s in off_84051),
        "peer_star": "HIP91438",
        "peer_angular_sep_deg": round(sep_dc, 3),
        "delta_minutes": round(delta_min_dc, 2),
        "peer_dc_on_spec_max": max(s["target_spec_z"] for s in scans_91438 if not s["is_off"]),
        "peer_dc_off_spec_max": max(s["target_spec_z"] for s in off_91438),
        "target_scans": scans_84051,
        "peer_scans": scans_91438,
        "n26_hip56998_crossref": n26_crossref,
    }

    out = {
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "scans_streamed_in_ram": 24,
        "raw_birdie_cases": [birdie_case],
        "raw_pfb_dc_cases": [pfb_dc_case],
    }
    out_path = RES / "N31_STAGE3B_RAW_FORENSICS.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[STAGE3B] Wrote {out_path}")
    print(
        f"[STAGE3B] HIP87558 gch={birdie_case['birdie_gch']} ({birdie_case['birdie_freq_mhz']} MHz): "
        f"OFF spec={birdie_case['raw_off_spec_min']:.2f}..{birdie_case['raw_off_spec_max']:.2f}sig "
        f"({birdie_case['n_raw_off_scans_ge10sig']}/3 >=10sig); HIP7078 ({birdie_case['peer_angular_sep_deg']}deg, +{birdie_case['delta_days']}d) "
        f"OFF_max={birdie_case['peer_off_spec_max']:.2f}sig",
        flush=True,
    )
    print(
        f"[STAGE3B] HIP84051 gch={pfb_dc_case['dc_gch']} ({pfb_dc_case['dc_freq_mhz']} MHz): "
        f"ON_max={pfb_dc_case['dc_on_spec_max']:.1f}sig, OFF={pfb_dc_case['dc_off_spec_min']:.1f}..{pfb_dc_case['dc_off_spec_max']:.1f}sig; "
        f"HIP91438 ({pfb_dc_case['peer_angular_sep_deg']}deg, +{pfb_dc_case['delta_minutes']}m) "
        f"OFF_max={pfb_dc_case['peer_dc_off_spec_max']:.1f}sig",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
