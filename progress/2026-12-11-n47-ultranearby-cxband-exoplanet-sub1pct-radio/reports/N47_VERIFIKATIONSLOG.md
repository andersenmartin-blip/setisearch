# Spor N47 — Verifikations- og Kørselslog

**Kampagne:** `SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_SUB1PCT_RADIO_SETI`  
**Afsluttet:** `2026-12-11`

---

## Tidslinje og verifikation

1. **Manifestbygning (`stage0_n47_build_manifest.py`):**
   - Kørt `2026-12-11T11:31:30Z` (`2.412,81 s`), byggede `100` stjerner / `600` skanninger / `12.800` blokke tværs over `PARKES_S (11)`, `GBT_C (39)`, `GBT_X (48)`, `GBT_S (2)` inkl. `5` Cohort A ultra-nære naboer (`1,302–4,832 pc`) og `44` exoplanetværter.
   - Dokumenteret frasortering i `stage0_n47_log.json`: `LHS1140` (`LEGACY_FILTERBANK_NOT_H5`), `TIC267574918` (`UNCHUNKED_FULLROW_67M`, erstattet af `TIC259168516`), samt `6` strålekonflikter `< 300"` mod de `600` tidligere stjerner.
2. **Dry-runs og forsegling:**
   - 4-bånds dry-run (`PROXCEN_S = 5,61 GW`, `LHS292 = 17,18 GW`, `TIC35009898 = 4.140,45 GW`, `TIC396562848 = 329,92 GW`) + smoke-test efter retry-sikring bestået med `0` triggere og `0,00 %` Null FPR.
   - Alle `dry_*`, midlertidige checkpoints og `__pycache__` ryddet; `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` forseglet `2026-12-11T13:25:00.288484+00:00`.
3. **Produktion (`n47_ultranearby_cx_exo_analyzer.py`):**
   - Startet `13:25:04 UTC`, afsluttet `17:18:52 UTC` (`14.023,68 s` / `3t 53m 45s`), exit `0`.
   - Analyserede `100/100` stjerner, `600/600` skanninger, `12.800/12.800` blokke (`585,84 MHz`), streamet `69,39 GB` (`0,359 %`), `4` Stage 2-triggere (`3 G1 + 1 G2`), `2.000` stratificerede forsøg (`97,75 %` genkaldelse, `0,00 %` Null FPR, `0,00 %` klassisk `1`-bin). `checkpoints/` automatisk slettet.
4. **Stage 3-forensik (`stage3_n47_forensic_vetting.py`):**
   - Kørte `7m 58s` til `17:26:59 UTC`, exit `0`, hentede `24` friske OFF-skanninger (`1,33 GiB` RAM).
   - Alle `4/4` Stage 2-triggere (`HIP75722 b32`, `HIP63894 b30/b31/b32`) objektivt bevist som `PROVEN_RFI_R1_FIXED_OFF` (`unresolved = 0`); `16/16` top sub-tærskel-haler redegjort for.
5. **Visuel gennemgang (`VISUAL_REVIEW_N47.json`):**
   - Alle `6` `300`-DPI figurer inspiceret enkeltvis i `read_file`; tekst- og legendoverlap i figur `01, 02, 03, 05, 06` rettet og geninspiceret til `6/6 PASSED`.
6. **Uafhængig frigivelsesaudit (`audit_n47_release.py`):**
   - Køres rent under `/usr/bin/python3 -B -S` med fuld stdlib Beta-PPF-genberegning, SHA-256-manifesttjek, Git-mirror-tjek, ZIP-tjek og ikke-rekursive `N46/N45/N44/N36`-regressionstjek (`12/12 PASSED`).
