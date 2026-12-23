# Execution Log — Spor N58 (`SPOR_N58_2CAND_1000STAR_SUBMS_DEEP_RADIO_FORENSICS`)

- **Date:** 2026-12-23
- **Workspace:** `/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics`
- **Inputs:** `/home/martin/SETI_Fortsaettelse_2026-11-14/inputs_n58_20261223`
- **Python (compute/plot):** `/home/martin/SETI_Fortsaettelse_2026-11-14/.venv/bin/python -B`
- **Python (Stage 0 / audit):** `/usr/bin/python3 -B -S`

## Timeline
1. **Initial Stage 0 (`stage0_n58_build_forensic_manifest.py`):** Exited `0` in `119.31s` (`2` candidates, `12` scans, `20` same-session + `20` cross-sky peers, `152` HTTP HEAD checks, `24` sibling sets, `0` errors).
2. **Initial Dry-Run (`2` templates `GBT_L + GBT_S`, `100` R6 trials):** Exited `0` in `919.26s`. `False_Excl = 0.00%`, `Null_FPR = 0.00%`, `RFI_recall = 92.00%`, `ETI_recall = 80.00%` (lower because 50% of trials used 54.49%-RFI `GBT_L`). Plan review added a 3rd clean N57 OFF template (`GBT_C` `TIC229747848 B1`, `0.00%` RFI) without altering any thresholds or injection amplitudes.
3. **Updated Stage 0 + 3-Template Dry-Run (`task-41263`):** Stage 0 exited `0` in `114.41s`; dry-run exited `0` in `904.47s`. `R6` (`100` trials): **`ETI_recall = 86.00%`, `False_Excl = 0.00%`, `RFI_recall = 96.00%`, `Null_FPR = 0.00%`**. Stage 3 dry-run exited `0`.
4. **Purge & Prospective Lock Seal (`2026-12-23T12:59:01.656760+00:00`):** Purged `7` `dry_*` files. Sealed `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json`:
   - `n58_2cand_forensic_manifest.json`: `51124` B, `sha256=8c41ba12f7f81b52fa9a91b9f3fa54b43f73085b3deed5ddb8c522841a0f9b4b`
   - `stage0_n58_build_forensic_manifest.py`: `13960` B, `sha256=ab228dd989d518efed70b74d681d8e6b21d62ea2e720abb81522b2ab990a81dc`
   - `n58_2cand_subms_deep_forensics.py`: `47576` B, `sha256=55a73893247789abc27065bea44777e563d6efeddc581e0d352f7de69f77d5ba`
   - `stage3_n58_verdict_and_1000star_synthesis.py`: `12885` B, `sha256=442cb9adedb153f375ba8e5795488654beb790f84735d5c5a2fd2e5d87f8582b`
5. **Production Forensics + Stage 3 (`task-41272`):** Exited `0` in `3605.53s` (`1h0m6s`), `completed_utc = 2026-12-23T13:59:13.036375+00:00`. `13.0173 GiB` RAM-streamed, `NPZ = 2.92 MB`, `0` disk HDF5/temp/pyc files.
   - `TIC199444169` (`TOI-1410`): `PROVEN_RFI_R4_0002_CARRIER` (`R4_0002_CARRIER; R5_ITU_CORROBORATED`).
   - `TIC441738827` (`TOI-2084`): `PROVEN_RFI_R2_ZERODM_BANDLOSS` (`R2_ZERODM_BANDLOSS; R5_ITU_CORROBORATED`).
   - `R6` (`1,000` trials): `ETI_recall=87.40%`, `False_Excl=0.00%`, `RFI_recall=96.00%`, `Null_FPR=0.00%` (`548.34s`).
6. **Figures & Visual Review:** Generated 6 300-DPI PNGs via `plot_n58_figures.py`. Visually inspected all 6 individually; polished `fig01` (legend -> upper right, xlim -> `1.2e6`), `fig05` (dynamic peak ON scan `A3`, ylim -> `(-15, 125)`, legend -> upper left), and `fig06` (ylim -> `(3.8, 25.5)`), regenerated and re-inspected. Recorded in `VISUAL_REVIEW_N58.json` (`all_passed: true`).
