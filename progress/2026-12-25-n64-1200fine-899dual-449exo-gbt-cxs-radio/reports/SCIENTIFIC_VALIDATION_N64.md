# Scientific Validation — Spor N64

1. **Beam Independence & Zero Overlap:** Zero normalized-name overlap with the `1,100` prior Fine-Channel stars (`N63_FINE_1100_CATALOG.csv`, stripping `_S`/`_R`). Minimum angular separation `468.94"` from all prior Fine stars and `2472.13"` pairwise inside N64 (both far above the `300.0"` GBT beam-exclusion gate).
2. **Prospective Blind Locking:** `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` were sealed at `2026-12-25T10:10:10.572752+00:00`, strictly before Stage 2 (`13:18:18 UTC`) and Stage 3 (`14:00:33 UTC`). No locked file was modified after sealing.
3. **2,000-Trial Real-Noise Benchmark (100 Stratified Tiles):**
   - `G1` Gajjar plasma (`10–350 Hz`): `374/400 = 93.50%` (Classical 1-bin: `0.00%`).
   - `G2` Parabolic orbital dechirp: `398/400 = 99.50%` (Classical 1-bin: `0.00%`).
   - `G3` Fine harmonic comb v2: `393/400 = 98.25%` (Classical 1-bin: `36/400 = 9.00%`).
   - `G4` Temporal OOK/packet burst: `391/400 = 97.75%` (Classical 1-bin: `0.00%`).
   - `NULL_NOISE_FPR`: `0/400 = 0.00%`.
   - Weighted mean 4-channel recall: `97.25%` (`classical_1bin = 2.25%`).
4. **Objective Multi-Pillar Vetting (`zero_forced_negatives: true`):** All `14/14` Stage 2 triggers (exclusively `G4` bursts in `GBT_C` `8110–8392 MHz` and `GBT_S` `2202–2203 MHz`) were independently confirmed present in OFF scans (`R1_FIXED_OFF = 11.31–95,980.59σ`) AND along drift-projected OFF trajectories (`F1_DRIFT_OFF = 9.42–72,453.84σ`), with `9/14` additionally corroborated by co-drifting sideband correlation (`K1 r = 0.88–1.00`, `2–47` peaks).
5. **Exact General-k Bayesian Bounds:** All `31` cohorts in `N64_STAGE3_SUMMARY.json` are independently recomputed to `< 5e-4%` tolerance via 90-iteration Beta PPF in `audit_n64_release.py` (`N64_06`), propagating the exact reconciled `N63` Union partition (`899 Dual + 301 Fine-only + 201 Sub-ms-only = 1,401 unique stars`).
