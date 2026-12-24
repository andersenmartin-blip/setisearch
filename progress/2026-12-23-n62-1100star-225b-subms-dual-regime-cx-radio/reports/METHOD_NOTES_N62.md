# METHOD_NOTES_N62

- **Architecture:** Identical prospectively locked 4-channel sub-ms kernel (`P1` FFT, `P2` Dispersed/Anti-dispersed, `P3` Digital Packet, `P4` Coded PPM + `CLASSICAL_18S`) and `S1–S7` raw HDF5 forensic suite ported directly from Spor N56 (`zero_forced_negatives: true`, `OrderedDict LRU-1024` RAM-only transport).
- **Hybrid Sourcing & File Suffix Mapping:**
  - Pool 1 (`85` stars: `49 GBT_C + 36 GBT_X`) sourced from verified `N36/N47/N50/N53/N54` manifests using `.gpuspec.8.0001.h5` (with companion `.gpuspec.0002.h5` in `S6_R4`).
  - Pool 2 (`15` stars: `GBT_S`) sourced from BL OpenData API using `center_freq` (`1950–3100 MHz`), `cadence_url`, and `.0001.h5` filtering, centered at `2200.0 MHz` (`[2012.5–2387.5 MHz]`) to avoid `2.4 GHz` Wi-Fi ISM and `2.7–3.1 GHz` ASR radar.
- **Cumulative Anchoring:** Sub-ms baselines anchored strictly to `N58_STAGE3_SUMMARY.json` (`1,000` stars, `6,120` scans, `205,353,123,840` raw pixels, `k = 0`). Fine-channel, Union, and Dual-Regime baselines anchored strictly to `N61_STAGE3_SUMMARY.json` (`1,100` Fine, `1,403` Union, `697` Dual-Regime, `k = 0`).
- **Immutability:** Prior workspaces `N11A–N61`, sealed `N62` lock targets, `paper_journal/`, and `zenodo_package/` remain untouched.
