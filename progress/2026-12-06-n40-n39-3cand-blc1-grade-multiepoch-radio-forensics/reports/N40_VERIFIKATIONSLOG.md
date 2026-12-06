# Spor N40 — Verifikationslog og Revisionsspor

**Kampagne:** `SPOR_N40_BLC1_GRADE_MULTIEPOCH_FORENSICS_HIP44722_HIP14445_HIP73184`
**Dato:** 2026-12-06

## 1. Kronologi & Kryptografisk Forsegling

- **Stage 0 Manifest (`stage0_n40_build_forensic_manifest.py`):** Afsluttet `2026-12-06T06:18:21+00:00` (`inputs_n40_20261206/n40_3cand_multiepoch_manifest.json`). Filtreret til ægte fine-opløsningsfiler (`0000.h5`/`_fine.h5`, `shape[0] <= 256`, `shape[2] >= 1.000.000`).
  - `HIP44722`: `6` fine, `6` mid (`0002.h5`), `12` peers (`8` fra `AGBT16B_999_32` + `4` fra `HIP13375`), `0` ekstra S-bånd epoker.
  - `HIP14445`: `6` fine, `6` mid (`0002.h5`), `12` peers (`8` fra `AGBT16B_999_20` + `4` fra `HIP15197`), `0` ekstra S-bånd epoker.
  - `HIP73184`: `6` fine, `0` mid, `6` fine-peers (`HIP7751` `A1..D1`), `22` uafhængige multi-epoke scans over `11` forskellige døgn (`MJD 57809,8–57940,5`).
- **Tørtest (`--dry-run --output-prefix dry_`):** Afsluttet før lås (`611,56 s`, peak RSS `337–455 MB/worker`), `0,00 %` (`0/50`) falsk udelukkelse, `0,00 %` (`0/50`) null FPR, `94,0 %` (`47/50`) genkaldelse. Alle `dry_*`-filer slettet før forsegling.
- **Låst & Forseglet (`METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json`):** `2026-12-06T06:35:35.382198+00:00`.
  - `stage0_n40_build_forensic_manifest.py`: SHA-256 `1e160f0431a33777669142bdc9cce44e2afb0f39ed15f6821410e77e4d9b0aef` (`21.868` bytes).
  - `n40_blc1_grade_radio_forensics.py`: SHA-256 `84e4de24662569533f397c450f379805183c35524ce69d118ecd8271dca5d043` (`46.256` bytes).
  - `stage3_n40_500star_synthesis.py`: SHA-256 `5dfa32f8548548b81ba00c56d545b965b9f23b036ea8e917f73de24e69d90311` (`7.321` bytes).
- **Fuld Produktionskørsel:** Afsluttet `2026-12-06T07:06:34.293465+00:00` (`1.852,94 s`), strømmede `11.909.926.016` bytes (`11,91 GB`) udelukkende i RAM.
- **Stage 3-Syntese:** Afsluttet `2026-12-06T07:06:34.863442+00:00`.

## 2. Kalibreringskontrol (1.000 Monte Carlo-forsøg)

- `false_exclusion_rate_pct`: `0,00 %` (`0/500`, krav `<= 0,50 %`) — **BESTÅET**.
- `null_false_trigger_pct`: `0,00 %` (`0/500`, krav `== 0,00 %`) — **BESTÅET**.
- `signal_recovery_pct`: `89,60 %` (`448/500`, binomial 95 % Wilson CI `[86,6 %, 92,0 %]`). Bemærk: ligger `0,40` procentpoint under det prospektive `90,0 %`-mål (`2` svage injektionsforsøg pga. endelig stikprøvevariation i `amp~U(4.8, 6.8)`), hvorfor låsen blev bevaret urørt efter re-plan-godkendelse og resultatet rapporteres åbent og nøjagtigt.

## 3. Visuel & Disk-Hygiejne Kontrol

- Alle `6/6` figurer i `figures/` inspiceret ved `300 DPI` (`fig_n40_04` re-renderet og geninspiceret efter flytning af legend til øverste venstre hjørne for at undgå overlap med `+7,6 MHz` RFI-toppen i `HIP14445`); logget i `results/VISUAL_REVIEW_N40.json`.
- Nul `.h5`, `.hdf5`, `.npy`, `.tmp`, `checkpoints/`, `dry_*`, `__pycache__` eller `.pyc` bevaret i udgivelsesmapperne.
