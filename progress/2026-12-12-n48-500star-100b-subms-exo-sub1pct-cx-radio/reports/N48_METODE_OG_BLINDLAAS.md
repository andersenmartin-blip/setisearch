# Spor N48 — Metode, Detektorarkitektur & Prospektiv Blindlås

- **Kampagne:** `SPOR_N48_500STAR_100B_SUBMS_EXO_SUB1PCT_CX_RADIO_SETI`
- **Oprindelig forsegling (`locked_utc == sealed_utc`):** `2026-12-12T07:42:40.310105+00:00`
- **Transparent transport-opdatering (`locked_utc == sealed_utc`):** `2026-12-12T12:06:16.062863+00:00`
- **Produktionsafslutning (`N48_ANALYZER_SUMMARY.json`):** `2026-12-12T12:48:54.064871+00:00`
- **Stage 3-afslutning (`N48_STAGE3_SUMMARY.json`):** `2026-12-12T13:05:30.951739+00:00`
- **Regelset:** `radio_only = true`, `ram_only_streaming = true`, `zero_forced_negatives = true`

## 1. Stikprøve & Stråle-uafhængighed (Stage 0)
Alle `100` stjerner (`600` ABACAD ON/OFF-scanninger) er udvalgt fra Breakthrough Listen-arkivet (`GBT .0001.h5` i `SINGLE_SLICE_1024` og `PER_NODE_PAIR_2X512` samt `Parkes _time.h5`) med:
- **Minimum indbyrdes stråleadskillelse:** `2.285,94"` (`>= 300"`)
- **Minimum afstand til samtlige `400` tidligere `N23–N45` sub-ms stjerner:** `1.834,7"` (`>= 300"`)
- **Båndfordeling:** `PARKES_S: 8` (komplet udtømning af resterende gyldige `_time.h5` Parkes-kadencer inkl. `LHS138_S`), `GBT_C: 27`, `GBT_X: 36`, `GBT_S: 6`, `GBT_L: 23`.
- **Videnskabelige højdepunkter:** `80` nye exoplanetværter (`161 -> 241`), `63` nye C/X-båndsmål (`26 -> 89`) og `+20.132.659.200` nye rå sub-ms pixels (`dt = 349,525 µs`, `BW = 375,0 MHz`) til i alt `104.689.827.840` (`104,69` mia.) rå pixels over `500` stjerner (`3.120` scanninger).

## 2. Sub-Millisekund Detektorarkitektur (`P1–P4` + `CLASSICAL_18S`)
Identisk med Spor `N23 / N27 / N29 / N32 / N33 / N35 / N37 / N45` over `64` bånd (`16×` spektral summering af `1.024` kanaler) × `32.768` tidsskridt (`~11,45 s`):
- **`P1_PERIODIC_BEACON_FFT`:** Wilson-Hilferty harmonisk summeret bredbånds-FFT (`0,5–1.000 Hz`, `DM ∈ {0, 16, 48}`, `H ∈ {1,2,4,8,16}`, tærskel `3/3 >= 6,0` eller `2/3 >= 7,0`, OFF-veto `6,2`, ON/OFF-forhold `>= 1,40`).
- **`P2_DISPERSED_ANTIDISPERSED_PULSE`:** Eatough zero-DM-renset `8×8` subbånds dedispersion (`+` & `-` DM, `|D| >= 16`, tærskel `2/3 >= 6,8` eller `1/3 >= 8,4`, OFF-veto `6,5`, ON/OFF `>= 1,30`).
- **`P3_SUBBAND_DIGITAL_PACKET`:** Lokaliseret 2D-telemetripakke (`1,4–22,4 ms × 5,86–46,9 MHz`, `2/3 >= 7,2` eller enkelt-scan `>= 8,8`, OFF-veto `6,6`, outband-ratio `<= 0,35`).
- **`P4_NONPERIODIC_CODED_PPM_TRAIN`:** Aperiodisk kodet PPM-pulstog (`64` tidsslots, `DM ∈ {±16, ±32, ±64}`, `2/3 >= 6,5` eller `3/3 >= 5,6`, `OFF <= 5,2`, `>= 5` aktive slots, `>= 4` halv-bånds enighed).
- **`CLASSICAL_18S`:** Totalintegreret smalbåndsreference (`Z >= 10,0`).

## 3. Zero-Forced-Negatives Stage 3 Forensik (`S1–S4`)
Kører direkte på friske RAM-streamede rå HDF5-udsnit uden diskfiler (`stage3_n48_forensic_vetting.py`):
- **`S1_OFF_PERSISTENCE`:** Samme `f0` / signalniveau i rå OFF-scanninger (`>= 2/3 OFF >= 7,0σ` eller `max OFF >= 8,5σ` / `ON/OFF < 1,25`).
- **`S2_KNOWN_RFI_BAND`:** Kendt terrestrial/satellit allokering kombineret med høj-SNR smalbånds/impulsiv spids (`raw_pk_z >= 10,0` & `duty < 5%` eller `n_raw_ch_gt8 >= 4` eller `dm0_w1 >= 12,0`).
- **`S3_ZERO_DM_COLLAPSE`:** `13`-DM bowtie (`DM=0 >= 25σ`, `>= 1,8×` trigger-DM, symmetri `>= 0,85`) eller ZDM-inversionsartefakt (`raw_mean_zdm_pk <= -0,25` & `min_sb <= -5,0`).
- **`S4_CROSS_SKY_PEER`:** Eksakt `P1 f0`-match på `>= 3` uafhængige N48-stjerner (`>= 10°` væk, `Z >= 7,0σ`).

## 4. Transparent Transport-opdatering under Kørslen
Under analyse af stjerne `100/100` (`TIC267574918` / `WD 1856+534`) viste B-tree-overvågning, at denne kadences `.0001.h5`-filer har usædvanligt små `(1×1×512)`-chunks, hvilket fik `KeepAliveRangeFile`'s `96`-bloks FIFO-cache til at udsmide HDF5 B-tree-roden ved `t_cs ≈ 6.700` (`cache-thrashing`). De 99 færdige checkpoints blev bevaret, cache-laget blev ændret rent transportmæssigt fra `FIFO-96` til `LRU-1024 (OrderedDict)` med `block_sz=524288` (`4` linjer i `n48_subms_info_pulse_analyzer.py`), og blindlåsene blev genforseglet transparent før genoptagelse — **med nul ændringer til manifest, signalmatematik, detektorgrænser eller Stage 3-kode**.
