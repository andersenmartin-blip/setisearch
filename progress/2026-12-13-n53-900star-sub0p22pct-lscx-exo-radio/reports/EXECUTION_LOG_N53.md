# EXECUTION LOG — Spor N53 (`SPOR_N53_900STAR_SUB0P22PCT_LSCX_EXO_RADIO`)

- **Dato:** 2026-12-13
- **Stage 0 (`stage0_n53_build_manifest.py`):**
  - Varighed: `1.527,16 s`, exit code `0`, `0` fejl.
  - Verificeret mod Breakthrough Listen arkivet: `100` stråle-uafhængige nordlige GBT-stjerner (`56 GBT_C` + `44 GBT_X`), `600` unikke ABACAD `.0000.h5`-URL'er, `12.800` spektralblokke (`18,9363 TiB` / `20.820.703.599.056` bytes katalogiseret), `46` nye exoplanetværter (`254 -> 300`), `24` kryds-regime sub-ms stjerner, mindste indbyrdes stråleafstand `2.482,53"` og mindste afstand til alle `800` tidligere fin-kanal stjerner `1.033,27"` (`2` nærliggende mål `HIP83020` og `TIC332064670` automatisk kasseret under `BEAM_PRIOR_800_LT_300`).
- **Pre-Production Dry-Run, Oprydning & Forsegling:**
  - `4`-stjerners dry-run bestået på `8 m 59 s` (`exit 0`, `recall = 93,75 %`, `null_fpr = 0,00 %`, `0` Stage-3 triggere).
  - Ryddet alle `dry_*`, `checkpoints/` og `__pycache__` og forseglet `METHOD_LOCK.json` + `IMPLEMENTATION_LOCK.json` (`locked_utc = 2026-12-13T16:05:10.258659+00:00`).
- **Fuld Produktion (`n53_900star_lscx_exo_analyzer.py --workers 4` + `stage3_n53_forensic_vetting.py`):**
  - Varighed: `16.081,25 s` (`4 t 28 m 01 s`, samlet med Stage 3 `4 t 28 m 03 s`), exit code `0`, `0` fejl, **`74.998.807.907` bytes** (`0,36 %`) streamet rent i RAM (`0` disk-HDF5-filer, `0` checkpoints efterladt).
  - Kalibrering: `2.000` real-noise forsøg på `100` stille fliser (`96,8125 %` genfindelse, `0,00 %` Null FPR, `0,00 %` klassisk 1-bin).
  - Resultat: `0` Stage-2 triggere (`G1–G4 = 0`), `external_contacts_900 = 0`, `k = 0`, `900`-stjerners fin-kanal `f95 = 0,22142 %` EFF (`300` exo = `0,65769 %`, `332` C/X = `0,59372 %`).
- **Visuel Gennemgang & Release-Audit:**
  - `6/6` 300-DPI PNG'er inspiceret individuelt; justeret `#10 TIC262715204 (G3)` etiket i `fig3_n53_on_off_channel_diagnostics.png` væk fra `6,0σ`-linjen og re-inspiceret (`VISUAL_REVIEW_N53.json`: `6/6`, `all_passed: true`).
  - Audit: `/usr/bin/python3 -B -S scripts/audit_n53_release.py` -> `12/12 PASSED`.
