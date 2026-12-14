# EXECUTION LOG — Spor N54 (`SPOR_N54_1000STAR_SUB0P20PCT_LSCX_EXO_RADIO`)

- **Dato:** 2026-12-14
- **Stage 0 (`stage0_n54_build_manifest.py`):**
  - Varighed: `2.120,98 s`, exit code `0`, `0` fejl.
  - Verificeret mod Breakthrough Listen arkivet: `100` stråle-uafhængige nordlige GBT-stjerner (`47 GBT_C` + `53 GBT_X`), `600` unikke ABACAD `.0000.h5`-URL'er, `12.800` råblokke, `40` exoplanetværter (`300 -> 340`).
- **Pre-Production Dry-Run & Første Forsegling:**
  - `4`-stjerners dry-run bestået på `13 m 24 s` (`exit 0`, `recall = 98,75 %`, `null_fpr = 0,00 %`, `0` Stage-3 triggere); alle `dry_*`, `checkpoints/` og `__pycache__` ryddet og forseglet (`2026-12-14T11:31:06Z`).
- **Produktion, `HIP 49868` Datakvalitetskontrol & Genoptagelse:**
  - Første kørsel (`3 t 40 m 28 s`) gennemførte **`99/100` stjerner** med gemte checkpoints (`0` triggere), hvorefter den 97. opførte stjerne (`HIP 49868`, `GBT_C`, `AGBT23A_999_33_29`) afbrød i `g4_ook_bank_snr`, fordi dens `D1` OFF-scanning (`blc73_guppi_60161_47535_HIP50326_0034.rawspec.0000.h5`) var afkortet til `n_t = 1` (`shape = (1, 1, 67108864)`).
  - Udelukket `HIP 49868` som `TRUNCATED_D1_NT_1` (`skipped_count = 3`) og erstattet den med den HDF5-header-verificerede `n_t >= 16` `GBT_C`-stjerne **`HIP 59378`** (`AGBT17B_999_37`, `22,09 pc`, min. stråleafstand `340,30"` indbyrdes / `404,39"` mod alle `900` tidl.), genforseglet manifestlåsen (`2026-12-14T15:24:05Z`, kode-SHA256 uændret) og genoptaget direkte fra de 99 checkpoints (`12 m 37 s`, exit code `0`, **`74.423.804.545` B** / `0,351 %` af `21,23 TB` streamet i RAM, `0` checkpoints tilbage).
  - Kalibrering: `2.000` real-noise forsøg på `100` stille fliser (`97,6875 %` genfindelse, `0,00 %` Null FPR, `0,00 %` klassisk 1-bin).
  - Resultat: `12.736` rene blokke (`TIC 232612416` havde `64` blokke / `2,9292 MHz`), `582,9108 MHz` ren BW (`124.032` kumulative blokke / `5.683,81 MHz`), `0` Stage-2 triggere (`k = 0`), **`1.000`-stjerners `f95 = 0,19901 %` EFF (`0,19184 %` RAW)**, **alle 4 GBT-bånd `< 1,00 %`**, **`C+X (432) = 0,45602 %`**, **`Exo (340) = 0,58008 %`**.
- **Visuel Gennemgang & Release-Audit:**
  - `6/6` 300-DPI PNG'er inspiceret; justeret Aitoff titel-pad (`fig1`) og hvide etiketter (`fig2`, `fig5`) og re-inspiceret (`VISUAL_REVIEW_N54.json`: `6/6`, `all_passed: true`).
  - Audit: `/usr/bin/python3 -B -S scripts/audit_n54_release.py` -> `N54_1000STAR_LSCX_EXO_AUDIT: 12/12 PASSED`.
