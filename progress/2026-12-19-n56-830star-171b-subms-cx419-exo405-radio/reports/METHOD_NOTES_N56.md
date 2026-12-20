# METHOD_NOTES_N56 — Spor N56

**Campaign:** `SPOR_N56_830STAR_171B_SUBMS_CX419_EXO405_RADIO`

## Architecture & Changes vs. Spor N55
- Identical 64-subband `P1..P4` sub-ms kernel (`dt = 349.525333 µs`, `df = -0.3662109375 MHz`, `32,768 x 1,024`, `BW = 375.0 MHz`), `CLASSICAL_18S` control, thresholds (`7.0, 8.4, 8.8, 6.5`), and `OrderedDict LRU-1024` RAM-only streaming (`base_seed = 2026121956`).
- **Stage 0 improvements:** Added `N36` to `DUAL_SOURCE_FINE_MANIFESTS`, lifted `deferred_cx` / `_try_add_or_defer` above Phase 2 so high-priority exoplanet hosts are never dropped while balancing `GBT_C` / `GBT_X` quotas, and increased `_probe_pipe` `max_sess = 6`.
- **Stage 3 improvements:** Strictly chained from `N55_STAGE3_SUMMARY.json` (`720` stars, `k = 0`) and computes per-channel unresolved `k` (`P1..P4`) dynamically from `verdicts`. Retains N52 single-open `LRU-8192` `S5_R1`, `.0002.h5` `S6_R4_0002_CARRIER`, and `S7_R5_RAW_OFF_ITU`.
- **Frequency label note:** Four `11.814 GHz` X-band stars in the Top-16 tails (`TIC229671380`, `TIC219854519`, `TIC232608943`, `TIC307958020`) report `1615.9–1762.4 MHz` in `P3` `param_primary` due to a `10 GHz` LO offset in the subband frequency readout; all four sit far above OFF (`179.8–662.6σ`) as `SUB_GATE_CLEAN_TAIL`.
- **Audit:** `audit_n56_release.py` executes purely under `/usr/bin/python3 -B -S` and performs non-recursive `importlib` checks (`check_01..08, 10`) on `N55..N45` plus `N37` JSON integrity.
