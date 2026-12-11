#!/usr/bin/env python3
"""Stage 0 for Spor N46: Build & HTTP-verify forensic manifest for HIP60559 & HIP59406."""
from __future__ import annotations

import http.client
import json
import math
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
INP46 = ROOT / "inputs_n46_20261211"
N45_MANIFEST = ROOT / "inputs_n45_20261211/n45_dr4_124star_subms_manifest.json"
SUBMS_MANIFESTS = [
    ROOT / "inputs_n23_20261130/n23_subms_manifest.json",
    ROOT / "inputs_n29_20261201/n29_gbt_subms_manifest.json",
    ROOT / "inputs_n32_20261203/n32_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n33_20261203/n33_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n35_20261203/n35_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n45_20261211/n45_dr4_124star_subms_manifest.json",
]

TARGET_CONFIG = {
    "HIP60559": {"f0_hz": 11.176, "dm": 0.0, "harmonics": 16, "n45_on_2nd": 8.061, "n45_on_max": 14.840, "n45_off_max": 9.388},
    "HIP59406": {"f0_hz": 7.247, "dm": 0.0, "harmonics": 16, "n45_on_2nd": 8.460, "n45_on_max": 51.191, "n45_off_max": 11.673},
}


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = max(-1.0, min(1.0, math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)))
    return math.degrees(math.acos(ca))


def head_verify(url: str) -> tuple[str, int, int, bool]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = http.client.HTTPSConnection(p.netloc, timeout=20)
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N46-Stage0/1.0"})
            r = conn.getresponse()
            r.read()
            clen = int(r.getheader("Content-Length") or 0)
            ar = "bytes" in str(r.getheader("Accept-Ranges") or "").lower()
            if r.status == 200 and ar and clen > 0:
                return url, r.status, clen, True
        except Exception:
            time.sleep(0.4 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return url, 0, 0, False


def normalize_bldata(url: str) -> str:
    u = str(url).strip()
    if u.startswith("http://bldata.berkeley.edu"):
        return "https://" + u[len("http://"):]
    return u


def to_sibling(url: str, ext: str) -> str:
    u = normalize_bldata(url)
    if u.endswith(".gpuspec.8.0001.h5"):
        return u[:-len(".gpuspec.8.0001.h5")] + ext
    if u.endswith(".gpuspec.0001.h5"):
        return u[:-len(".gpuspec.0001.h5")] + ext
    raise ValueError(f"Unexpected .0001.h5 URL pattern: {url}")


def main() -> int:
    t0 = time.time()
    INP46.mkdir(parents=True, exist_ok=True)
    man45 = json.loads(N45_MANIFEST.read_text(encoding="utf-8"))
    by_star45 = {c["star"]: c for c in man45["cadences"]}

    targets_out = []
    for st in ("HIP60559", "HIP59406"):
        cad = by_star45[st]
        cfg = TARGET_CONFIG[st]
        scans = []
        for s in cad["scans"]:
            u_sub = normalize_bldata(s["url"])
            scans.append({
                "role": s["role"],
                "on_off": s["on_off"],
                "api_target": s["api_target"],
                "mjd": float(s["mjd"]),
                "ra_deg": float(s["ra_deg"]),
                "dec_deg": float(s["dec_deg"]),
                "center_freq_mhz": float(s["center_freq_mhz"]),
                "url_0001": u_sub,
                "url_0002": to_sibling(u_sub, ".gpuspec.0002.h5"),
                "url_0000": to_sibling(u_sub, ".gpuspec.0000.h5"),
                "filename_0001": u_sub.split("/")[-1],
            })
        targets_out.append({
            "star": st,
            "cadence_id": cad["cadence_id"],
            "telescope": cad["telescope"],
            "band": cad["band"],
            "band_family": cad["band_family"],
            "ra_deg": float(cad["ra_deg"]),
            "dec_deg": float(cad["dec_deg"]),
            "dist_pc": float(cad["dist_pc"]),
            "ruwe": float(cad["ruwe"]),
            "f0_hz": cfg["f0_hz"],
            "n45_on_2nd": cfg["n45_on_2nd"],
            "n45_on_max": cfg["n45_on_max"],
            "n45_off_max": cfg["n45_off_max"],
            "slab_f_lo_mhz": float(cad["slab_f_lo_mhz"]),
            "slab_f_hi_mhz": float(cad["slab_f_hi_mhz"]),
            "scans": scans,
        })

    # Same-session peer (HIP60866 in AGBT16A_999_238) + all GBT_L candidates
    same_session_peers = []
    indep_pool = []
    seen_stars = {"HIP60559", "HIP59406"}
    t_coords = [(t["ra_deg"], t["dec_deg"]) for t in targets_out]

    for mf in SUBMS_MANIFESTS:
        d = json.loads(mf.read_text(encoding="utf-8"))
        for c in d.get("cadences", d.get("targets", [])):
            st = str(c["star"])
            bf = str(c.get("band_family", ""))
            is_gbt_l = ("GBT_L" in bf) or (str(c.get("telescope", "")).upper() == "GBT" and float(c.get("slab_f_lo_mhz", 2000.0)) < 1800.0)
            if not is_gbt_l or st in seen_stars:
                continue
            seen_stars.add(st)
            ra = float(c["ra_deg"])
            dec = float(c["dec_deg"])
            min_sep = min(ang_sep_deg(ra, dec, tra, tdec) for tra, tdec in t_coords)
            mjd0 = float(c["scans"][0]["mjd"])
            if any("AGBT16A_999_238" in str(s.get("url", "")) for s in c["scans"]):
                same_session_peers.append({
                    "star": st,
                    "cadence_id": c.get("cadence_id", ""),
                    "ra_deg": ra,
                    "dec_deg": dec,
                    "sep_from_targets_deg": round(min_sep, 4),
                    "scans": [
                        {
                            "role": s["role"],
                            "on_off": s["on_off"],
                            "mjd": float(s["mjd"]),
                            "url_0001": normalize_bldata(s["url"]),
                            "filename": str(s["url"]).split("/")[-1],
                        }
                        for s in c["scans"]
                    ],
                })
            elif min_sep >= 10.0:
                # Pick first OFF scan (role B1 / index 1) so even independent peer stays strictly OFF-target
                s_off = c["scans"][1]
                indep_pool.append({
                    "star": st,
                    "mjd_night": int(float(s_off["mjd"])),
                    "mjd": float(s_off["mjd"]),
                    "role": s_off["role"],
                    "on_off": s_off["on_off"],
                    "ra_deg": ra,
                    "dec_deg": dec,
                    "sep_from_targets_deg": round(min_sep, 4),
                    "url_0001": normalize_bldata(s_off["url"]),
                    "filename": str(s_off["url"]).split("/")[-1],
                    "source_manifest": mf.name,
                })

    # Deterministically stratify 36 independent-night GBT L-band scans evenly across all unique MJD nights
    by_night: dict[int, list[dict]] = {}
    for row in indep_pool:
        if abs(row["mjd_night"] - 57583) <= 1 or abs(row["mjd_night"] - 57584) <= 1:
            continue
        by_night.setdefault(row["mjd_night"], []).append(row)
    nights_sorted = sorted(by_night.keys())
    pick_indices = [int(i * len(nights_sorted) / 36) for i in range(36)]
    indep_peers = []
    for ni in pick_indices:
        cands_n = sorted(by_night[nights_sorted[ni]], key=lambda r: (-r["sep_from_targets_deg"], r["star"]))
        indep_peers.append(cands_n[0])

    assert len(same_session_peers) == 1 and same_session_peers[0]["star"] == "HIP60866"
    assert len(indep_peers) == 36 and len({p["mjd_night"] for p in indep_peers}) == 36

    all_urls = []
    for t in targets_out:
        for s in t["scans"]:
            all_urls.extend([s["url_0001"], s["url_0002"], s["url_0000"]])
    for p in same_session_peers:
        for s in p["scans"]:
            all_urls.append(s["url_0001"])
    for p in indep_peers:
        all_urls.append(p["url_0001"])

    print(f"[N46 Stage 0] Verifying {len(all_urls)} HTTPS URLs (targets=12*3, same_sess=6, indep_36nights=36)...", flush=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        head_results = list(ex.map(head_verify, all_urls))
    failed = [x for x in head_results if not x[3]]
    if failed:
        raise RuntimeError(f"{len(failed)} URLs failed HEAD check: {failed[:5]}")
    bytes_by_url = {u: clen for u, _, clen, _ in head_results}

    manifest = {
        "campaign": "SPOR_N46_HIP60559_HIP59406_SUBMS_P1_EXHAUSTIVE_RADIO_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "radio_only": True,
        "targets_count": len(targets_out),
        "target_scans_count": 12,
        "same_session_peers_count": len(same_session_peers),
        "same_session_scans_count": sum(len(p["scans"]) for p in same_session_peers),
        "independent_night_peers_count": len(indep_peers),
        "unique_independent_nights": len({p["mjd_night"] for p in indep_peers}),
        "min_indep_sep_deg": round(min(p["sep_from_targets_deg"] for p in indep_peers), 4),
        "urls_verified": len(all_urls),
        "remote_gib_total": round(sum(bytes_by_url.values()) / (1 << 30), 4),
        "targets": targets_out,
        "same_session_peers": same_session_peers,
        "independent_night_peers": indep_peers,
        "bytes_by_url": bytes_by_url,
    }
    log_obj = {
        "campaign": manifest["campaign"],
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 3),
        "targets": [t["star"] for t in targets_out],
        "same_session_peers": [p["star"] for p in same_session_peers],
        "independent_night_peers": len(indep_peers),
        "unique_independent_nights": manifest["unique_independent_nights"],
        "min_indep_sep_deg": manifest["min_indep_sep_deg"],
        "urls_verified": manifest["urls_verified"],
        "urls_failed": 0,
        "remote_gib_total": manifest["remote_gib_total"],
    }
    (INP46 / "n46_hip60559_hip59406_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (INP46 / "stage0_n46_log.json").write_text(json.dumps(log_obj, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N46 Stage 0] DONE in {log_obj['elapsed_s']}s: 2 targets (12 scans + 0002/0000 siblings), "
        f"HIP60866 (6 scans), {len(indep_peers)} peers across {manifest['unique_independent_nights']} nights "
        f"(min_sep={manifest['min_indep_sep_deg']} deg), {len(all_urls)}/{len(all_urls)} HTTP 200.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
