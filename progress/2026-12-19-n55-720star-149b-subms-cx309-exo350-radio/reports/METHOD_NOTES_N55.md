# METHOD_NOTES_N55 — Spor N55

**Campaign:** `SPOR_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO`

## Architecture & Signal Kernel
- **Time/frequency resolution:** GBT `midres`/`high-time` `.0001.h5` products (`dt = 349.525333 µs`, `df = -0.3662109375 MHz`, `32,768 x 1,024` channels across `375.0 MHz` per cadence slice, `64`-subband aggregation).
- **Streaming hygiene:** 100% RAM-only HDF5 range reads via `OrderedDict LRU-1024` cache; zero `.h5/.hdf5/.fil/.npy` files written to disk; `79.517 GiB` streamed during Stage 2 + `4.56 GB` during Stage 3.
- **Four locked pulse channels (`P1..P4`) + classical control:**
  - `P1_PERIODIC_BEACON_FFT` (gate `7.0σ`, 2nd-brightest ON vs max OFF)
  - `P2_DISPERSED_ANTIDISPERSED_PULSE` (gate `8.4σ`, ON max vs OFF max)
  - `P3_SUBBAND_DIGITAL_PACKET` (gate `8.8σ`, ON max vs OFF max)
  - `P4_NONPERIODIC_CODED_PPM_TRAIN` (gate `6.5σ`, 2nd-brightest ON vs max OFF)
  - `CLASSICAL_18S` (18-second boxcar integration baseline verifying sub-ms orthogonality)
- **Deterministic RNG:** `base_seed = 2026121955`.

## Stage 3 Objective Forensics (`S1–S7`)
- Upgrades prior `S5_R1_FULLSCAN_5WIN` to N52 single-open `LRU-8192` (`block_sz = 32,768`).
- Integrates N52's calibrated **`S6_R4_0002_CARRIER`** (`.0002.h5` `2.86 kHz` / `299.6 s` mid-res carrier check) and **`S7_R5_RAW_OFF_ITU`** (raw `366.2 kHz` OFF + ITU band check), executed only when a Stage-2 trigger survives `S1–S5_R1`.
- Zero forced negatives: if no objective pillar reaches its pre-locked threshold, the trigger remains `UNRESOLVED_ETI_CANDIDATE` (`k += 1`). In Spor N55, `TIC417948359` objectively satisfied `S6_R4` (`3/3` OFF `>= 7σ`, `OFF = 8.36σ`, `exOFF = 2.18σ`, `ON = 7.92σ`), avoiding a separate follow-up campaign.

## Chaining & Audit Rules
- Chains strictly from `N52_STAGE3_SUMMARY.json` (`610` stars, `k = 0`) and reports `N54_STAGE3_SUMMARY.json` (`1,000` fine-channel stars, `k = 0`) as read-only Dual-Regime references.
- Release audit (`audit_n55_release.py`) runs purely under `/usr/bin/python3 -B -S` (zero third-party imports) and executes non-recursive `importlib` checks (`check_01..08, 10`) on `N54..N45` plus `N37` JSON integrity.
- Sealed report copies exist at 5 byte-identical locations (`WS55/reports/`, `WS55/`, `ROOT/reports/`, `GIT55/reports/`, `GIT55/`). `$ROOT/setisearch/reports/` is never created.
