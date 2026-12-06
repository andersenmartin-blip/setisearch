# Spor N41 — Verifikationslog og Revisionsspor

**Kampagne:** `SPOR_N41_HIP44722_EXHAUSTIVE_ARCHIVE_FULLSESSION_SUBMS_EPHEMERIS_FORENSICS`
**Dato:** 2026-12-06

## 1. Kronologi & Kryptografisk Forsegling

- **Stage 0 Manifest (`stage0_n41_build_hip44722_manifest.py`):** Afsluttet `2026-12-06T14:16:13.397873+00:00` (`inputs_n41_20261206/n41_hip44722_exhaustive_manifest.json`): `6` discovery fine, `6` discovery mid, **`53` non-HIP44722 session-peers**, **`6/6` sub-ms `.8.0001.h5`**, `16` wideband chunks (`46,875 MHz`), `24` harmoniske punkter, `1` L-bånd-scan (`MJD 57515,97`).
- **Tørtest (`--dry-run --output-prefix dry_`):** Afsluttet `2026-12-06T14:41:16+00:00` (`710,57 s`, `< 140 MB`/worker) efter fejlrettelse af heltal-kvantiseret `MAD=0` i `H2` til blokvis middel+std: `98,00 %` genkaldelse, `0,00 %` (`0/50`) falsk udelukkelse, `0,00 %` null FPR. Alle `dry_*`-filer slettet før forsegling.
- **Låst & Forseglet (`METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json`):** `2026-12-06T14:41:32.138691+00:00`.
  - `stage0_n41_build_hip44722_manifest.py`: SHA-256 `0712f9f1cdfbc7e7a1195319efce0058aa778cb8a97a79c6f2ed601cf4cd144f` (`14.188` bytes).
  - `n41_hip44722_exhaustive_forensics.py`: SHA-256 `b211593ed833357310770feca24a06f96804ce2716f1c6b1f213057fccfd97b1` (`55.104` bytes).
  - `stage3_n41_500star_synthesis.py`: SHA-256 `0c1c79425d0b08eff89d16ccc50ed436d9cc0cb763d6f57f3cb2f985aefd3594` (`7.001` bytes).
- **Fuld Produktionskørsel:** Afsluttet `2026-12-06T15:27:10.785305+00:00` (`2.729,74 s`), `19.082.133.591` bytes (`19,08 GB`) strømmet udelukkende i RAM.
- **Stage 3-Syntese:** Afsluttet `2026-12-06T15:27:11.524222+00:00`.

## 2. Kalibreringskontrol (`H6`, `1.000` forsøg)

- `signal_recovery_pct`: `94,80 %` (`474/500`, krav `>= 90,0 %`) — **BESTÅET**.
- `false_exclusion_rate_pct`: `0,00 %` (`0/500`, krav `<= 0,50 %`) — **BESTÅET**.
- `null_false_trigger_pct`: `0,00 %` (`0/500`, krav `== 0,00 %`) — **BESTÅET**.

## 3. Visuel Kontrol

- Alle `6/6` figurer inspiceret individuelt ved `300 DPI` (`fig_n41_03` og `fig_n41_05` re-renderet og geninspiceret efter legend-/tekstjustering); logget i `results/VISUAL_REVIEW_N41.json` (`PASSED`).
- Nul `.h5/.hdf5/.npy/.tmp/checkpoints/dry_*/__pycache__/.pyc` på disk.
