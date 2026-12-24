#!/usr/bin/env python3
"""
Spor N63 Stage 0: Build 40-Campaign (N11A-N62) Immutable SHA-256 Lineage Manifest
for the v2 1,100 x 1,100 Symmetric Dual-Regime Radio-SETI Publication Package.

Strictly offline, read-only over prior workspaces N11A-N62.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
INP59 = ROOT / "inputs_n59_20261223"
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
WS60 = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio"
WS61 = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics"
WS62 = ROOT / "analysis_workspace/work_n62_20261223_1100star_225b_subms_dual_regime_cx_radio"

INP63 = ROOT / "inputs_n63_20261224"
OUT_MAN = INP63 / "n63_40campaign_lineage_manifest.json"
OUT_LOG = INP63 / "stage0_n63_log.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def file_entry(p: Path) -> dict:
    assert p.exists(), f"Missing immutable input: {p}"
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)}


def main() -> int:
    INP63.mkdir(parents=True, exist_ok=True)
    m59_path = INP59 / "n59_dual_regime_lineage_manifest.json"
    m59 = json.loads(m59_path.read_text(encoding="utf-8"))
    assert int(m59.get("campaigns_total", 37)) == 37 or len(m59.get("campaigns") or []) == 37

    # Append N60, N61, N62 as campaigns 38, 39, 40
    extra_campaigns = [
        {
            "campaign": "N60",
            "regime": "FINE_CHANNEL",
            "label": "Parkes UWL 100-Star Southern HI 1420.4 + 2xHI 2840.8 MHz",
            "workspace": str(WS60),
            "key_files": {
                "cadences_csv": str(WS60 / "results/N60_CADENCE_SUMMARY.csv"),
                "analyzer_json": str(WS60 / "results/N60_ANALYZER_SUMMARY.json"),
                "stage3_json": str(WS60 / "results/N60_STAGE3_SUMMARY.json"),
            },
        },
        {
            "campaign": "N61",
            "regime": "FINE_FORENSICS",
            "label": "HIP117542 Six-Pillar Deep Radio Forensics (93 Peers, 1,000 F6 Trials)",
            "workspace": str(WS61),
            "key_files": {
                "forensic_json": str(WS61 / "results/N61_FORENSIC_SUMMARY.json"),
                "stage3_json": str(WS61 / "results/N61_STAGE3_SUMMARY.json"),
                "peers_csv": str(WS61 / "results/N61_PEER_CENSUS_93.csv"),
            },
        },
        {
            "campaign": "N62",
            "regime": "SUBMS",
            "label": "100-Star Hybrid Dual-Regime GBT C/X/S Sub-ms (1,100 x 1,100 Closure)",
            "workspace": str(WS62),
            "key_files": {
                "per_star_csv": str(WS62 / "results/N62_PER_STAR_SUMMARY.csv"),
                "analyzer_json": str(WS62 / "results/N62_ANALYZER_SUMMARY.json"),
                "stage3_json": str(WS62 / "results/N62_STAGE3_SUMMARY.json"),
                "verdicts_csv": str(WS62 / "results/N62_STAGE3_FORENSIC_VERDICTS.csv"),
            },
        },
    ]

    # Collect SHA-256 of every immutable source file referenced directly by N63 synthesis
    direct_sources = {
        "n59_dual_regime_lineage_manifest.json": m59_path,
        "N59_SYNTHESIS_SUMMARY.json": WS59 / "results/N59_SYNTHESIS_SUMMARY.json",
        "N59_FINE_1000_CATALOG.csv": WS59 / "results/N59_FINE_1000_CATALOG.csv",
        "N59_SUBMS_1000_CATALOG.csv": WS59 / "results/N59_SUBMS_1000_CATALOG.csv",
        "N59_CAMPAIGN_LINEAGE_37.csv": WS59 / "results/N59_CAMPAIGN_LINEAGE_37.csv",
        "N60_CADENCE_SUMMARY.csv": WS60 / "results/N60_CADENCE_SUMMARY.csv",
        "N60_ANALYZER_SUMMARY.json": WS60 / "results/N60_ANALYZER_SUMMARY.json",
        "N60_STAGE3_SUMMARY.json": WS60 / "results/N60_STAGE3_SUMMARY.json",
        "N61_FORENSIC_SUMMARY.json": WS61 / "results/N61_FORENSIC_SUMMARY.json",
        "N61_STAGE3_SUMMARY.json": WS61 / "results/N61_STAGE3_SUMMARY.json",
        "N62_PER_STAR_SUMMARY.csv": WS62 / "results/N62_PER_STAR_SUMMARY.csv",
        "N62_ANALYZER_SUMMARY.json": WS62 / "results/N62_ANALYZER_SUMMARY.json",
        "N62_STAGE3_SUMMARY.json": WS62 / "results/N62_STAGE3_SUMMARY.json",
        "N62_STAGE3_FORENSIC_VERDICTS.csv": WS62 / "results/N62_STAGE3_FORENSIC_VERDICTS.csv",
    }
    hashed_sources = {k: file_entry(v) for k, v in direct_sources.items()}
    prior_file_count = len(m59.get("source_files") or m59.get("locked_files") or {})

    now_utc = datetime.now(timezone.utc).isoformat()
    man = {
        "schema": "SPOR_N63_40CAMPAIGN_LINEAGE_MANIFEST_V1",
        "campaign": "SPOR_N63_DUAL_REGIME_1100X1100_RADIO_SETI_SYNTHESIS_PUBLICATION_V2",
        "created_utc": now_utc,
        "offline_only": True,
        "radio_only": True,
        "zero_forced_negatives": True,
        "prior_campaigns_n59": 37,
        "added_campaigns": ["N60", "N61", "N62"],
        "campaigns_total": 40,
        "prior_n59_locked_file_count": prior_file_count,
        "direct_source_files_count": len(hashed_sources),
        "direct_source_files": hashed_sources,
        "campaigns_added_meta": extra_campaigns,
        "reconciliation_policy": {
            "strip_suffixes": ["_S", "_R"],
            "coord_match_arcsec": 60.0,
            "known_physical_aliases": [
                {"fine": "ALPHACEN_S", "subms": "ALPHACEN", "type": "SUFFIX_ALIAS"},
                {"fine": "PROXCEN_S", "subms": "PROXCEN", "type": "SUFFIX_ALIAS"},
                {"fine": "HIP43587", "subms": "TIC332064670", "type": "COORD_MATCH_0.87ARCSEC"},
            ],
            "sealed_prior_campaigns_modified": False,
        },
    }
    OUT_MAN.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    log = {
        "campaign": man["campaign"],
        "created_utc": now_utc,
        "campaigns_total": 40,
        "direct_source_files_count": len(hashed_sources),
        "prior_n59_locked_file_count": prior_file_count,
        "errors": 0,
    }
    OUT_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(f"[N63 Stage 0 DONE] 40 campaigns locked, {len(hashed_sources)} direct SHA-256 source files verified, errors=0", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
