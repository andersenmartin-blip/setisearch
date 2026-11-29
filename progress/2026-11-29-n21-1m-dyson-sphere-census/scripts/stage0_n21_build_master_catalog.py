#!/usr/bin/env python3
"""
Stage 0: Build the deterministic, zero-duplicate 957,989-star master manifest
for Spor N21 (100% Complete ESA Gaia DR3 RVS Milky Way Dyson-Sphere & Radio Census).

Reads all 9 star summary CSVs across N16 + N17 + N19 + N20, verifies exact
count (957,989) and zero duplicates, cross-checks prior N1B (260 blind Dyson)
and N20 NASA Exoplanet Archive (523 hosts / 750 planets), locks the 7 Project
Hephaistos II positive controls, and partitions sorted source_ids into 192
5,000-star query chunks in inputs_n21_20261129/n21_master_manifest.json.
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
REPO = ROOT / "setisearch"
INP21 = ROOT / "inputs_n21_20261129"
OUT_MANIFEST = INP21 / "n21_master_manifest.json"

SOURCE_CSVS = [
    ("N16", REPO / "progress/2026-11-28-n16-25000star-gaia-rvs-850nm/results/N16_STAR_SUMMARY.csv"),
    ("N17", REPO / "progress/2026-11-28-n17-100k-gaia-rvs-850nm/results/N17_STAR_SUMMARY.csv"),
    ("N19_P1", REPO / "progress/2026-11-29-n19-375k-gaia-rvs-500k-unified/results/N19_STAR_SUMMARY_PART1.csv"),
    ("N19_P2", REPO / "progress/2026-11-29-n19-375k-gaia-rvs-500k-unified/results/N19_STAR_SUMMARY_PART2.csv"),
    ("N19_P3", REPO / "progress/2026-11-29-n19-375k-gaia-rvs-500k-unified/results/N19_STAR_SUMMARY_PART3.csv"),
    ("N20_P1", REPO / "progress/2026-11-29-n20-complete-gaia-rvs-1m-census/results/N20_STAR_SUMMARY_PART1.csv"),
    ("N20_P2", REPO / "progress/2026-11-29-n20-complete-gaia-rvs-1m-census/results/N20_STAR_SUMMARY_PART2.csv"),
    ("N20_P3", REPO / "progress/2026-11-29-n20-complete-gaia-rvs-1m-census/results/N20_STAR_SUMMARY_PART3.csv"),
    ("N20_P4", REPO / "progress/2026-11-29-n20-complete-gaia-rvs-1m-census/results/N20_STAR_SUMMARY_PART4.csv"),
]

EXO_CSV = ROOT / "analysis_workspace/work_n20_20261129_complete_gaia_rvs_1m_census/results/N20_UNIFIED_COMPLETE_EXOPLANET_HOSTS.csv"
N1B_CSV = REPO / "progress/2026-11-26-n1-dyson-hephaistos-and-vasco/results/N1B_BLIND_ALL_STARS.csv"

HEPHAISTOS_7 = [
    {"label": "A", "source_id": 3496509309189181184},
    {"label": "B", "source_id": 4843191593270342656},
    {"label": "C", "source_id": 4649396037451459712},
    {"label": "D", "source_id": 2660349163149053824},
    {"label": "E", "source_id": 3190232820489766656},
    {"label": "F", "source_id": 2956570141274256512},
    {"label": "G", "source_id": 2644370304260053376},
]

CHUNK_SIZE = 5000


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main() -> int:
    INP21.mkdir(parents=True, exist_ok=True)
    seen: set[int] = set()
    campaign_counts: dict[str, int] = {}
    source_records = []

    for tag, p in SOURCE_CSVS:
        assert p.exists(), f"Missing source CSV: {p}"
        cnt = 0
        with p.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                sid = int(r["source_id"])
                if sid in seen:
                    raise RuntimeError(f"Duplicate source_id {sid} found in {tag}")
                seen.add(sid)
                cnt += 1
        camp = tag.split("_")[0]
        campaign_counts[camp] = campaign_counts.get(camp, 0) + cnt
        source_records.append({
            "tag": tag,
            "path": str(p),
            "rows": cnt,
            "sha256": sha256_file(p),
        })

    assert len(seen) == 957989, f"Expected 957989 unique stars, got {len(seen)}"
    sorted_ids = sorted(seen)

    assert EXO_CSV.exists(), f"Missing {EXO_CSV}"
    exo_ids = []
    with EXO_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            exo_ids.append(int(r["source_id"]))
    assert len(exo_ids) == 523, f"Expected 523 exoplanet hosts, got {len(exo_ids)}"
    assert set(exo_ids).issubset(seen), "All 523 exoplanet hosts must belong to the 957,989 master set"

    n1b_ids: set[int] = set()
    if N1B_CSV.exists():
        with N1B_CSV.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("gaia_source_id"):
                    n1b_ids.add(int(r["gaia_source_id"]))
    n1b_overlap_ids = sorted(n1b_ids & seen)

    heph_ids = {h["source_id"] for h in HEPHAISTOS_7}
    heph_in_master = sorted(heph_ids & seen)

    chunks = []
    for idx in range(0, len(sorted_ids), CHUNK_SIZE):
        sub = sorted_ids[idx:idx + CHUNK_SIZE]
        chunks.append({
            "chunk_id": idx // CHUNK_SIZE,
            "count": len(sub),
            "min_source_id": sub[0],
            "max_source_id": sub[-1],
            "source_ids": sub,
        })

    manifest = {
        "schema": "SPOR_N21_MASTER_CATALOG_MANIFEST_V1",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "total_unique_stars": len(sorted_ids),
        "chunk_size": CHUNK_SIZE,
        "total_chunks": len(chunks),
        "campaign_counts": campaign_counts,
        "source_csvs": source_records,
        "exoplanet_hosts_csv": str(EXO_CSV),
        "exoplanet_hosts_sha256": sha256_file(EXO_CSV),
        "exoplanet_hosts_count": len(exo_ids),
        "prior_n1b_blind_stars": len(n1b_ids),
        "prior_n1b_overlap_count": len(n1b_overlap_ids),
        "prior_n1b_overlap_ids": n1b_overlap_ids,
        "hephaistos7_controls": HEPHAISTOS_7,
        "hephaistos7_in_master": heph_in_master,
        "chunks": chunks,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest), encoding="utf-8")
    m_sha = sha256_file(OUT_MANIFEST)
    print(json.dumps({
        "manifest_path": str(OUT_MANIFEST),
        "manifest_sha256": m_sha,
        "bytes": OUT_MANIFEST.stat().st_size,
        "total_unique_stars": len(sorted_ids),
        "total_chunks": len(chunks),
        "campaign_counts": campaign_counts,
        "exoplanet_hosts_count": len(exo_ids),
        "prior_n1b_stars": len(n1b_ids),
        "prior_n1b_overlap_count": len(n1b_overlap_ids),
        "hephaistos7_in_master": heph_in_master,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
