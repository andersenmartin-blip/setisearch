# EXECUTION_LOG_N66A

- Campaign: `SPOR_N66A_1300SUBMS_422SOUTH_1000DUAL_SUB0P50PCT_RADIO`
- Stage 0 manifest build: `stage0_n66a_build_manifest.py` -> `100/100` Southern (`dec < 0°`) stars, `600` scans, `792` unique URLs, `1,361.1 s`, exit 0. Manifest SHA-256: `591499c7d7271a4379366b59d68626cbdfb82712d25538ff9cb6bc82be0eb14a`.
- Dry-run: `4` stars (`HIP18280 GBT_L`, `HIP49809 GBT_L`, `LHS288_S PARKES_S`, `TIC176685457 GBT_L PER_NODE_PAIR_2X512`) + `100`-trial mini-benchmark (`recall=97.50%`, `NULL_FPR=0.00%`, `Classical_18s=0.00%`, `NPZ=0.23 MB`) + Stage 3 dry-run (`triggers=0`), `605.2 s`, all `dry_*` and `checkpoints/` removed.
- Blind locks sealed: `2026-12-26T08:41:32.738391+00:00` (`METHOD_LOCK.json`, `IMPLEMENTATION_LOCK.json`, 4/4 files SHA-256 locked).
- Production & 2,000-trial benchmark (`--workers 6`): completed `2026-12-26T11:06:18.653362+00:00` (`8,677.19 s`), `100` stars, `600` scans, `33.492 GiB` RAM streamed, `0` disk HDF5, `NPZ=3.795 MB`, `mean_recall=97.562%`, `null_fpr_pct=1.25%` (`5/400`, all `GBT_L` `HIP49809 OFF` `P1`), `9` Stage 2 triggers.
- Stage 3 forensic vetting (`S1-S7`): completed `2026-12-26T11:51:43.308537+00:00` (`43m 1s`), `7,114,581,784 B` (`6.626 GiB`) streamed in RAM, `9/9` triggers objectively proven RFI (`5 S2`, `2 S4`, `1 S3`, `1 S6_R4`), `k = 0`.
- Figures: `6/6` 300-DPI PNGs generated via `plot_n66a_figures.py`, visually reviewed and polished (`fig02`, `fig04`), logged in `VISUAL_REVIEW_N66A.json` (`all_passed: true`).
