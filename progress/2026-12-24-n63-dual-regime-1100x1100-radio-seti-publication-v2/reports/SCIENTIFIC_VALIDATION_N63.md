# SCIENTIFIC_VALIDATION_N63

- **Reconciliation vs. Sealed `N59–N62`:**
  - Stripping `_S`/`_R` suffixes on non-HIP names merges two spelling aliases left unmerged in N59: `ALPHACEN_S` (Fine, N47) == `ALPHACEN` (Sub-ms, N23), and `PROXCEN_S` (Fine, N47) == `PROXCEN` (Sub-ms, N23).
  - Together with the known `0.87"` coordinate match `HIP43587 == TIC332064670`, true physical deduplication across `1,100` Fine × `1,100` Sub-ms yields **`1,401` unique stars** (`+74` beyond *Price et al. 2020*'s `1,327` stars!) and **`799` dual-regime stars** (`57.0%` coverage).
  - Fine-Channel `1,100` (`0.18080%` EFF), Sub-ms `1,100` (`0.17944%` EFF), Parkes South Fine `211` (`0.93266%` EFF `< 1.00%`), Clean Sub-ms `1,001` (`0.19706%` EFF), and North GBT Sub-ms `992` (`0.19899%` EFF) are completely unaffected.
- **Complete Trigger Lineage:** `162/162` Stage 2 triggers (`82` fine-channel + `80` sub-ms) across `40` campaigns objectively resolved with `zero_forced_negatives: true` (`k = 0`).
- **Independent Beta PPF Verification:** `audit_n63_release.py` (`N63_06`) independently recomputes every cohort Jeffreys & Uniform 95% credible upper limit via 90-iteration bisection Beta PPF over the exact `N_eff ±0.0005` rounding band.
