#!/usr/bin/env python3
"""Stage 3B for Spor N34: Reproducible Raw HDF5 HTTP-Range Forensics.

Streams strictly in RAM (zero .h5/.npy files on disk) the targeted raw HDF5 blocks for
all Stage 2 triggers that persisted beyond cutout-window vetting:
1. HIP8070 and far-field GBT_L peer HIP57802 (HI_1420 block 14, gch 229376..245760 around 1420.8984 MHz).
2. HIP59406, HIP71181, and peer HIP60559 (HI_1420 block 51, gch 835584..851968 around 1420.000-1420.020 MHz).
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS34 = ROOT / "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio"
INP34 = ROOT / "inputs_n34_20261203"
RES = WS34 / "results"
SCRIPTS_DIR = WS34 / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from n34_dr4_info_radio_analyzer import KeepAliveRangeFile  # noqa: E402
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


def inspect_block_neighborhood(cad: dict, slab_key: str, blk: int, target_gchs: list[int], half_win: int = 64) -> list[dict]:
    c0_slab = int(cad[f"{slab_key}_c0"])
    c0 = c0_slab + blk * 16384
    c1 = c0 + 16384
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

        wins = {}
        for tg in target_gchs:
            rel = tg - blk * 16384
            lo = max(0, rel - half_win)
            hi = min(16384, rel + half_win + 1)
            win_spec = spec[lo:hi]
            win_z = z[:, lo:hi]
            wpk = int(np.argmax(win_spec))
            wins[str(tg)] = {
                "target_freq_mhz": round(fch1 + (c0 + rel) * foff, 7),
                "win_spec_max": round(float(win_spec[wpk]), 4),
                "win_spec_peak_gch": int(blk * 16384 + lo + wpk),
                "win_spec_peak_freq_mhz": round(fch1 + (c0 + lo + wpk) * foff, 7),
                "win_pix_max": round(float(np.max(win_z)), 4),
                "exact_spec_z": round(float(spec[rel]), 4),
            }

        rows.append({
            "role": sc["role"],
            "is_off": sc["role"] in ("B1", "C1", "D1"),
            "source_name": src,
            "tstart": round(tstart, 6),
            "blk_spec_max": round(float(spec[pk]), 4),
            "blk_pix_max": round(float(z[pk_pix]), 4),
            "blk_peak_gch": int(blk * 16384 + pk),
            "blk_peak_freq_mhz": round(fch1 + (c0 + pk) * foff, 7),
            "windows": wins,
        })
    return rows


def main() -> int:
    man = json.loads((INP34 / "n34_dr4_100star_fine_manifest.json").read_text(encoding="utf-8"))
    cmap = {c["star"]: c for c in man["cadences"]}

    # 1. HIP8070 vs peer HIP57802 at HI_1420 block 14 (1420.8968-1420.9000 MHz, birdie gch=232960)
    c_8070 = cmap["HIP8070"]
    c_57802 = cmap["HIP57802"]
    gchs_8070 = [232435, 232445, 232474, 232960, 233450, 233476]
    sc_8070 = inspect_block_neighborhood(c_8070, "slab_a", 14, gchs_8070, half_win=640)
    sc_57802_b14 = inspect_block_neighborhood(c_57802, "slab_a", 14, [232960], half_win=640)
    sep_8070_peer = angular_sep_deg(float(c_8070["ra_deg"]), float(c_8070["dec_deg"]), float(c_57802["ra_deg"]), float(c_57802["dec_deg"]))
    dt_8070_peer = abs(float(sc_57802_b14[0]["tstart"]) - float(sc_8070[0]["tstart"]))

    # 2. HIP59406 & HIP71181 vs peer HIP60559 at HI_1420 block 51 (1420.000-1420.025 MHz)
    c_59406 = cmap["HIP59406"]
    c_71181 = cmap["HIP71181"]
    c_60559 = cmap["HIP60559"]
    sc_59406 = inspect_block_neighborhood(c_59406, "slab_a", 51, [844030, 845824], half_win=256)
    sc_71181 = inspect_block_neighborhood(c_71181, "slab_a", 51, [839443, 839723, 845824], half_win=256)
    sc_60559 = inspect_block_neighborhood(c_60559, "slab_a", 51, [839443, 839723, 844030, 845824], half_win=256)

    sep_59406_peer = angular_sep_deg(float(c_59406["ra_deg"]), float(c_59406["dec_deg"]), float(c_60559["ra_deg"]), float(c_60559["dec_deg"]))
    sep_71181_peer = angular_sep_deg(float(c_71181["ra_deg"]), float(c_71181["dec_deg"]), float(c_60559["ra_deg"]), float(c_60559["dec_deg"]))

    out = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scans_streamed_in_ram": 30,
        "hip8070_blk14_case": {
            "star": "HIP8070",
            "slab": "HI_1420",
            "block": 14,
            "peer_star": "HIP57802",
            "peer_angular_sep_deg": round(sep_8070_peer, 3),
            "delta_days": round(dt_8070_peer, 4),
            "target_off_blk_spec_max": [s["blk_spec_max"] for s in sc_8070 if s["is_off"]],
            "target_off_blk_pix_max": [s["blk_pix_max"] for s in sc_8070 if s["is_off"]],
            "target_off_birdie_232960_spec": [s["windows"]["232960"]["exact_spec_z"] for s in sc_8070 if s["is_off"]],
            "peer_off_birdie_232960_spec": [s["windows"]["232960"]["exact_spec_z"] for s in sc_57802_b14 if s["is_off"]],
            "target_scans": sc_8070,
            "peer_scans": sc_57802_b14,
        },
        "blk51_1420mhz_rfi_cases": {
            "HIP59406": {
                "star": "HIP59406",
                "slab": "HI_1420",
                "block": 51,
                "trigger_gch": 844030,
                "peer_star": "HIP60559",
                "peer_angular_sep_deg": round(sep_59406_peer, 3),
                "target_scans": sc_59406,
            },
            "HIP71181": {
                "star": "HIP71181",
                "slab": "HI_1420",
                "block": 51,
                "trigger_gch": 839443,
                "peer_star": "HIP60559",
                "peer_angular_sep_deg": round(sep_71181_peer, 3),
                "target_scans": sc_71181,
            },
            "peer_HIP60559_scans": sc_60559,
        },
    }
    (RES / "N34_STAGE3B_RAW_FORENSICS.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("HIP8070 blk14 OFF blk_spec_max:", out["hip8070_blk14_case"]["target_off_blk_spec_max"])
    print("HIP8070 blk14 OFF blk_pix_max:", out["hip8070_blk14_case"]["target_off_blk_pix_max"])
    print("HIP8070 blk14 OFF birdie_232960_spec:", out["hip8070_blk14_case"]["target_off_birdie_232960_spec"])
    print("HIP57802 peer blk14 OFF birdie_232960_spec:", out["hip8070_blk14_case"]["peer_off_birdie_232960_spec"])
    print("\nHIP59406 blk51 OFF blk_spec_max / pix:", [(s["role"], s["blk_spec_max"], s["blk_pix_max"], s["blk_peak_freq_mhz"], s["windows"]["844030"]["win_pix_max"]) for s in sc_59406 if s["is_off"]])
    print("HIP71181 blk51 OFF blk_spec_max / pix:", [(s["role"], s["blk_spec_max"], s["blk_pix_max"], s["blk_peak_freq_mhz"], s["windows"]["839443"]["win_pix_max"]) for s in sc_71181 if s["is_off"]])
    print("Peer HIP60559 blk51 OFF:", [(s["role"], s["blk_spec_max"], s["blk_pix_max"], s["blk_peak_freq_mhz"]) for s in sc_60559 if s["is_off"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
