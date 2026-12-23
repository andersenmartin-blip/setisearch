# Method Notes — Spor N58 (`R1–R6` Deep Radio Forensics)

- **Streaming architecture:** 100% RAM-only HTTP/HTTPS byte-range streaming via `KeepAliveRangeFile` (`block_sz=32768`, `max_cache=8192` hot B-tree cache for `.0001.h5`; `block_sz=524288`, `max_cache=1024` for `.0002.h5`). Zero HDF5 files written to disk.
- **R1 (`R1_FULLSCAN_OFF`):** Single-open extraction of `5` time windows (`t0 = 0, 60, 120, 180, 240 s`) across all `6` scans (`30` windows/star). Gate: `(off_scans_ge7 >= 2) or (off_wins_ge7 >= 3) or (off_win_max >= 10.0 and ((on_win_max / max(off_win_max, 1.0)) < 2.0 or off_scans_ge8 >= 2))`.
- **R2 (`R2_ZERODM_BANDLOSS`):** L-band `19`-DM bowtie (`-600..+600` plus `±DM_cand`), boxcars `(1, 4, 16)`, evaluated on `t0 = 0.0` windows plus any ON window with `P2 >= 8.0`.
- **R3 (`R3_PEER_COINCIDENCE`):** `10` same-session + `10` independent cross-sky (`>= 10°`, different session prefix, `GBT_L` covering `1876.6479 MHz`) peers per candidate (`40` total), plus co-incident peak-window `P1` comb matching (`p1_z >= 15.0`, `|df0| <= 0.35 Hz`).
- **R4 (`R4_0002_CARRIER`):** Full `299.6 s` `.0002.h5` (`2.86 kHz`) across all `12` scans (`24` node files): `local_chunks` around `f_cand` plus `16` evenly spaced broadband chunks per node.
- **R5 (`R5_ITU_CORROBORATED`):** Raw `366.2 kHz` channel/node-edge test + ITU-R Region 2 L/S/C/X/Ku bands (incl. `1675–2110 MHz`), strictly requiring empirical corroboration (`raw_off_same_ch_z >= 7.0`, `on_dm0_max >= 25.0 & raw_pk_z >= 10.0`, or node-edge + peer/OFF match).
- **R6 (`1,000`-trial calibration):** `500` ETI / `250` RFI / `250` NULL (`seed = 2026122358`) across `3` clean N57 OFF templates (`GBT_L`, `GBT_S`, `GBT_C`).
