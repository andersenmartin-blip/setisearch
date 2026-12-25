# Execution Log — Spor N64

- **Campaign:** `SPOR_N64_1200FINE_899DUAL_449EXO_GBT_CXS_RADIO`
- **Stage 0 (Manifest Builder):** `stage0_n64_build_manifest.py` ran live against `https://bldata.berkeley.edu` with IPv4-only shim and `OrderedDict LRU-1024` (512 KiB blocks).
  - Clean pools: `44 GBT_C`, `63 GBT_X`, `66 GBT_S` (excluded `69 GBT_L` PCS, `1 GBT_S < 2010 MHz`, `2` prior beam-sep `< 300"`).
  - Selected: `100/100` dual-regime exoplanet hosts (`30 GBT_C + 40 GBT_X + 30 GBT_S`, `142` exoplanets), `600` unique `.0000.h5` URLs, `min_sep_prior = 468.94"`, `min_sep_internal = 2472.13"`, `remote_tib_raw = 2.0743`.
  - Skipped: `1` (`TIC267574918`, `chunk_f = 67108864 > 2097152`).
  - Header bytes read: `362.84 MB` (`elapsed = 1766.87 s`, `errors = 0`).
- **Dry-run & Cleanup:** Ran `2` stars (`TIC318022259 GBT_C`, `TIC239332587 GBT_X`), `40`-trial mini-benchmark (`93.75%` recall, `0.00%` Null FPR, `0` triggers, `NPZ = 5.14 MB`). Deleted all `dry_*` and `checkpoints/`.
- **Prospective Blind Locks Sealed:** `2026-12-25T10:10:10.572752+00:00` (`4/4` files SHA-256 locked in `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json`).
- **Stage 2 Production:** `n64_1200fine_dual_exo_analyzer.py --workers 6` completed `2026-12-25T13:18:18.009024+00:00` (`elapsed = 11281.38 s`, `77,855,036,687 B` HTTP RAM-streamed = `3.414%`, `12,800` blocks, `585.8199 MHz` clean BW, `14` G4 triggers, `2,000`-trial recall `97.25%`, `Null FPR = 0.00%`, `NPZ = 4,561,751 B`).
- **Stage 3 Forensics:** `stage3_n64_forensic_vetting.py` completed `2026-12-25T14:00:33.035761+00:00` (`84` scans / `6,558,304,103 B` streamed in RAM; `14/14 PROVEN_RFI_R1_FIXED_OFF`, `unresolved = 0`).
- **Figures & Visual Review:** Generated 6 300-DPI PNGs, visually reviewed all 6, polished `fig01`, `fig02`, `fig04`, `fig05`, `fig06`, re-inspected, recorded `VISUAL_REVIEW_N64.json` (`all_passed: true`).
