# EXECUTION_LOG_N63

- **Campaign:** `SPOR_N63_DUAL_REGIME_1100X1100_RADIO_SETI_SYNTHESIS_PUBLICATION_V2`
- **Stage 0 (`stage0_n63_build_lineage_manifest.py`):** Locked 40 radio campaigns (`N11A–N62`) and 14 direct SHA-256 immutable input files (`errors = 0`).
- **Pre-Lock Reconciliation Catch:** Exact canonical deduplication stripping `_S`/`_R` suffixes caught `ALPHACEN_S == ALPHACEN` and `PROXCEN_S == PROXCEN` (alongside known `0.87"` `HIP43587 == TIC332064670`), refining unstripped `1,403 / 797` to exact physical **`1,401` unique Union / `799` Dual-Regime** without touching sealed `N59–N62`.
- **Dry-Run & Locks:** Dry-run passed cleanly (`Union=1,401`, `Dual=799`, `15` table sources verified). Purged `dry_*`/`__pycache__`. Sealed `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` at `2026-12-24T11:29:10.033868+00:00`.
- **Production Synthesis & Tables:** Completed `2026-12-24T11:29:14.279119+00:00`. Built 5 CSV/FITS/MRT table trios (`15/15` files, every FITS binary table read-back verified) + `VizieR_ReadMe.txt`.
- **Figures & v2 Preprint:** Generated 6 300-DPI PNGs (nudged `fig03` labels cleanly off slopes), built `ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.pdf` (`4` balanced headerless letter pages, `1,584,475 B`), `.tex` (`8,587 B`), and deterministic arXiv `.tar.gz` (`1,431,811 B`). Visually inspected all 6 PNGs and all 4 rendered PDF pages (`VISUAL_REVIEW_N63.json`).
