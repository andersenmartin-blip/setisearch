# Spor N39 — Verifikationslog (Prospektiv Blind-Lås, Stage 3B/3C & Audit)

- **Kampagne:** `SPOR_N39_GAIA_DR4_500STAR_SUB0P4PCT_LSCX_INFO_RADIO_SETI`
- **Dato:** `2026-12-04`
- **Prospektiv blind-lås (`METHOD_LOCK.json` + `IMPLEMENTATION_LOCK.json`):** Forseglet `2026-12-04T17:40:01.153788+00:00` (`locked_utc == sealed_utc`) med SHA-256 over præcis 3 scripts (`stage0_n39_build_dr4_69star_fine_manifest.py`, `n39_dr4_500star_info_radio_analyzer.py`, `stage3_n39_forensic_vetting.py`). Alle 3 filer forblev urørte efter forsegling.
- **Stage 0 (`stage0_n39_log.json`):** `69` nye stråle-uafhængige *Gaia DR4*-stjerner (`28 PARKES_S`, `15 GBT_L`, `26 GBT_S`), `414` scans, `8.832` rene `2,794 Hz`-blokke, min. indbyrdes afstand `707,22"`, min. afstand til alle 431 tidligere fine-channel stjerner `309,11"`.
- **Dry-run (før forsegling, slettet efter tjek):** `3` bånd (`PARKES_S`, `GBT_L`, `GBT_S`), `200` forsøg, `94,38 %` 4-kanals genkendelse, `0,00 %` Null FPR (`0/40`), `0,00 %` klassisk 1-bin.
- **Produktion (`N39_ANALYZER_SUMMARY.json`):** Færdig `2026-12-04T21:07:56.556727+00:00` (`45.298.660.045` bytes = `45,30 GB` streamet rent i RAM af `6,155 TB` rå HDF5 = `0,736 %`; `0` `.h5/.hdf5/.npy/.tmp/checkpoints/dry_*`), `2.000`-forsøgs benchmark: `96,9375 %` (`G1=91,75 %, G2=99,50 %, G3=98,75 %, G4=97,75 %`), `0,00 %` Null FPR (`0/400`), `0,00 %` klassisk (`0/1600`).
- **Stage 3 + Live Stage 3B + Stage 3C (`N39_STAGE3_SUMMARY.json`):** Færdig `2026-12-04T21:33:34.387937+00:00`. Alle `4` Stage 2-triggere (`G4`) gennemgået uden tvungne negativer (`zero_forced_negatives: true`, `26` rå HDF5-scans streamet i RAM) samt `16/16` sub-gate haler:
  - `HIP103388` (`GBT_L`, `HI_1420`, `1420,0318 MHz`): Afvist (`RAW_HDF5_OFF_SCAN_RFI_CONFIRMED`, `D1=10,422σ` lokalt / `19,518σ` blok).
  - `HIP44722` (`GBT_S`, `DSN_2295`, `2293,5640 MHz`): Bevaret som `UNRESOLVED_ETI_CANDIDATE` (`ON A1=23,97σ` top4 / `17,25σ` px, drift `+3 bins / 2 scans`, rå OFF maks `3,40σ`).
  - `HIP14445` (`GBT_S`, `DSN_2295`, `2295,5002 MHz`): Bevaret som `UNRESOLVED_ETI_CANDIDATE` (`16,111σ` 2nd-ON, driftende modstykke i `C1` OFF `7,859σ < 10σ`).
  - `HIP73184` (`PARKES_S`, `CH_3264`, `3263,0004 MHz`): Bevaret som `UNRESOLVED_ETI_CANDIDATE` (`7,76σ` 2nd-ON, `B1` OFF `7,87σ` px / `D1` blok `12,44σ`, rå lokal OFF `5,719σ < 10σ`).
- **Visuel inspektion (`VISUAL_REVIEW_N39.json`):** Alle `6/6` `300 DPI` PNG-figurer inspiceret individuelt via `read_file`; fundne overlappende etiketter i `fig04`, `fig05` og `fig06` rettet og geninspiceret til fuld godkendelse.
- **Uafhængig ren-stdlib audit (`/usr/bin/python3 -S audit_n39_release.py`):** Kørt efter `git push origin main` -> **`N39_500STAR_LSCX_AUDIT: 12/12 PASSED`** (inkl. ikke-rekursiv regression af Spor N38 og Spor N37).
