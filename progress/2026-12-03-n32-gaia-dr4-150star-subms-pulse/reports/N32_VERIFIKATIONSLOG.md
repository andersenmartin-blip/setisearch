# Verifikationslog — Spor N32 (`Gaia DR4` `150`-Stjerners Sub-Millisekund Census)

**Kampagne:** `SPOR_N32_GAIA_DR4_150STAR_SUB1P35PCT_ALLSKY_SUBMS_INFO_PULSE_SETI`  
**Audit-script:** `scripts/audit_n32_release.py` (ren Python stdlib under `/usr/bin/python3 -S`, `12/12` checks)

## Kronologisk Verifikationsspor

1. **Stage 0 Target & Manifest (`stage0_n32_build_dr4_subms_manifest.py`):**
   - Afsluttet på `621,27 s` (`exit 0`).
   - Accepterede **`50`** stråle-uafhængige *Gaia DR4*-stjerner (`300` skanninger, `624,3856 GiB` fjernarkiver): `GBT_L = 15`, `GBT_S = 23`, `PARKES_S = 12`.
   - Verificeret `0` overlap med de `100` forudgående sub-ms stjerner (`N23+N27+N29`): `min_beam_separation_arcsec = 1369,34"`, `min_sep_from_prior_100_arcsec = 1544,45"`.
   - `50/50` båndkonsistens bekræftet mod HDF5-header `slab_f_lo_mhz < 1800,0`.
2. **Dry-Run Benchmark (`--dry-run --star-workers 3`):**
   - Kørt på `3` repræsentative stjerner (`HIP24284` GBT_L, `HIP34017` GBT_S, `HIP11964` PARKES_S) + `400`-forsøgs benchmark: `P1=97,50 %, P2=96,25 %, P3=97,50 %, P4=92,50 %` (`mean = 95,94 %`, `NULL_FPR = 0,00 % (0/80)`).
   - Alle `dry_*` og midlertidige checkpoints slettet før forsegling.
3. **Prospektiv kryptografisk forsegling (`METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json`):**
   - Forseglet kl. `2026-12-03T08:36:43.001445+00:00` (før fuldproduktionen afsluttede `2026-12-03T10:07:29.341245+00:00`):
     - `stage0_n32_build_dr4_subms_manifest.py`: `sha256 c3c1da7ad5a0bf7aabc2a37a30785972b82a26a6d655ae65651ee0aa8f3377b9` (`34.875 B`)
     - `n32_dr4_subms_info_pulse_analyzer.py`: `sha256 9956d93303c66c8ee463a7cd64dc741358033d3ddd403ef0682161270d3d5c95` (`59.643 B`)
     - `n32_dr4_50star_subms_manifest.json`: `sha256 670b85b47de7b46c1f2bf9e56010becef322be848df0b89a81b9aeeee91fb819` (`240.672 B`)
4. **Fuldproduktion (`--star-workers 6`):**
   - Afsluttet `exit 0` på `5.433,72 s` (`50` stjerner, `300` skanninger, `10.066.329.600` rå sub-ms pixels, `11,577 GiB` overført via HTTP Range i RAM, `0` `.h5`/`.npy` filer på disk).
   - Stratificeret `2.000`-forsøgs benchmark: `P1=97,50 %`, `P2=98,00 %`, `P3=99,50 %`, `P4=98,50 %`, **`mean_signal_recall_pct = 98,375 %`**, **`NULL_NOISE_FPR = 0,00 % (0/400)`**, `Classical_18s = 0,00 %`.
   - Alle midlertidige `results/checkpoints/` slettet straks efter afslutning.
5. **Stage 3 Zero-Forced-Negatives Rå HDF5 Forensik (`stage3_n32_forensic_vetting.py`):**
   - Streamede alle `48` rå HDF5-skanningsskiver for de `8` Stage 2-triggere (`N32_TRIGGER_RAW_FORENSICS.json`).
   - Plan-stop udløst ved de første `3` uafklarede (`HIP114189`, `HIP105090`, `HIP90656`); `stage3_n32_forensic_vetting.py` udbygget efter plangodkendelse med eksakt Iridium `11,089 Hz` krydsstjerne+OFF TDMA-tjek, isoleret `DM=0` gnist-bowtie-reglen (`W=1 >= 100σ` & `>5×`) og Wi-Fi `2,4 GHz` blackout-tjek.
   - Endeligt Stage 3-udfald: **`8/8` triggere afklaret -> `0` ETI (`unresolved_eti_count = 0`)**.
6. **Visuel QA af Alle 6 Figurer (`VISUAL_REVIEW_N32.json`):**
   - Alle `6` 300-DPI PNG-figurer genereret i `.venv/bin/python3`, inspiceret direkte som billeder og justeret for overlaps/skala (`E_iso` `1e-29 Jy·ms` enhedskorrektion bekræftet præcis mod kataloget), `all_passed = true`.
7. **Post-Push Release Audit (`12/12 PASSED`):**
   - Kontrollerer låste hashes, disk-hygiejne, Stage 0/2/3 tal-konsistens, eksakt Beta-PPF af alle kohorter (`tol = max(5e-4, 0.16/((ne+1)**2))`), alle `6` figurer, rapporter+spejlinger (uden `setisearch/reports/`), ZIP-integritet, ren Git status + `origin/main` push, og ikke-rekursiv Spor N31 regressionsaudit (`N31_01..N31_09 + N31_11..N31_12`).
