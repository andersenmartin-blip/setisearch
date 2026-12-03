# Spor N32: Første *Gaia DR4* Dag-Nul Sub-Millisekund `150`-Stjerners (`< 1,35 %`) Informationsbærende Radio-SETI-Census tværs over *GBT* `L+S` & *Parkes* `S`

**Kampagne-ID:** `SPOR_N32_GAIA_DR4_150STAR_SUB1P35PCT_ALLSKY_SUBMS_INFO_PULSE_SETI`  
**Afsluttet (UTC):** `2026-12-03T10:43:48Z`  
**Forbindelse til tidligere spor:** Bygger oven på de 100 stråle-uafhængige stjerner i **`N23` (50)** + **`N27` (25)** + **`N29` (25)** og udvider nu med **`50` helt urørte *Gaia DR4*-prioritetsstjerner** til en samlet **`150`-stjerners all-sky sub-millisekund-census (`900` skanninger, `30.198.988.800` rå sub-ms-pixels)**.  
**Hovedresultat:** **`0` uafklarede ETI-signaler (`k = 0`)** på tværs af alle **`8/8`** rå Stage 2-triggere (`16/16` sub-gate-haler) ved **`98,375 %` gennemsnitlig signal-recall** (`0,00 %` Null-FPR på `400` forsøg; `0,00 %` klassisk `18,25 s` recall). Den forenede `150`-stjerners grænse bryder **SUB-`1,35 %`** med **Jeffreys $f_{95} = \mathbf{1,30197\,\%}$** (`n_eff = 146,311`, `Uniform = 2,01307 %`; rå `N = 150`: Jeffreys `1,27022 %`), og **`107` sub-ms exoplanetværter** når **SUB-`2,0 %`** (`1,82342 %` Jeffreys).

---

## 1. Resumé og Videnskabeligt Gennembrud

Klassiske radio-SETI-rørledninger (`turboSETI`, 18,25 s tidsmidling) er blinde over for bredbåndede, sub-millisekund informationsbærende pulser, spredte/antispredte fyrtårne og hurtige digitale pakketog (`dt = 349,525 µs`, `BW = 375,0 MHz`). Samtidig udgav *ESA* **Gaia DR4** den 2. december 2026 med nye ikke-enkeltstjerne-baner (`NSS`), opdaterede exoplanetkandidater og fornyede astrometriske parametre til **Earth Transit Zone (`ETZ ±5 kyr`)**.

I **Spor N32** kombineres *Gaia DR4* Dag-Nul-målene direkte med *Breakthrough Listen*s højtidsopløste `.0001.h5` (*GBT*) og `_time.h5` (*Parkes 64m / Murriyang*) arkivkadencer:

| Metrik | Spor N32 (Nye *Gaia DR4* mål) | Tidligere Basis (`N23+N27+N29`) | Forenet All-Sky Sub-ms Census |
| --- | --- | --- | --- |
| **Unikke stjerner (`N_raw`)** | **`50`** (`GBT_L=15, GBT_S=23, PARKES_S=12`) | `100` (`72` GBT, `28` Parkes) | **`150`** (`110` GBT Nord, `40` Parkes Syd) |
| **Effektiv vægt (`N_eff`)** | **`49,188`** (`mean_recall = 98,375 %`) | `97,124` | **`146,311`** |
| **HDF5-skanninger (`ABACAD/ON-OFF`)** | **`300`** (`624,39 GiB` fjernarkiver) | `600` | **`900`** |
| **Rå sub-ms pixels (`2048 × 32768 × 300`)** | **`10.066.329.600`** | `20.132.659.200` | **`30.198.988.800` (`> 30,20 mia.`)** |
| **Exoplanetværter** | **`14`** (`10` nye vs. NASA EA i N32) | `93` | **`107`** |
| **ETZ `±5 kyr` & Nye *Gaia DR4* `NSS`** | **`9` ETZ + `28` Nye `NSS` vs. DR3** | — | — |
| **Uafklarede ETI-triggere (`k`)** | **`0`** (`8/8` Stage 2-triggere afklaret) | `0` | **`0`** |
| **Jeffreys 95 % øvre grænse (`f_95`)** | **`3,81055 %`** (`Uniform 5,79442 %`) | `1,95318 %` | **`1,30197 %` (`rå 1,27022 %`)** |

---

## 2. Prospektiv Forsegling & Måludvælgelse (Stage 0)

Før fuldproduktionen af de 50 stjerner blev alle `3` centrale filer prospektivt låst med identiske tidsstempler i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` (`locked_utc == sealed_utc = 2026-12-03T08:36:43.001445+00:00`, efter bestået `3`-stjerners `--dry-run` benchmark):

- `stage0_n32_build_dr4_subms_manifest.py` (`sha256: c3c1da7ad5a0bf7aabc2a37a30785972b82a26a6d655ae65651ee0aa8f3377b9`, `34.875 B`)
- `n32_dr4_subms_info_pulse_analyzer.py` (`sha256: 9956d93303c66c8ee463a7cd64dc741358033d3ddd403ef0682161270d3d5c95`, `59.643 B`)
- `n32_dr4_50star_subms_manifest.json` (`sha256: 670b85b47de7b46c1f2bf9e56010becef322be848df0b89a81b9aeeee91fb819`, `240.672 B`)

Alle 50 stjerner har mindst `1.369,34"` indbyrdes vinkelafstand og mindst `1.544,45"` til alle 100 tidligere sub-ms-stjerner (`0` overlap):
- **`TIER1_DR4_EXOPLANET` (14 stjerner):** Heraf `10` *Gaia DR4* exoplanetkandidater uden for tidligere NASA Exoplanet Archive-sammenligning samt nære værter som `GJ 876` (`4,6745 pc`).
- **`TIER2_DR4_ETZ_5KYR` (9 stjerner):** Sol- og nære systemer i eller inden for `±5 kyr` af Jordens Transit Zone.
- **`TIER3_DR4_NEW_NSS` (19 stjerner):** *Gaia DR4* `NSS`-banestjerner (`28` total i N32 har nye `NSS`-flag mod *DR3*).
- **`TIER4_DR4_NEARBY` (8 stjerner):** Sydlige *Parkes 64m* `S`-bånds M-dværge inden for `< 7,6 pc` (`HIP92403` `2,9759 pc`, `HIP105090` `3,9700 pc` m.fl.).

![Spor N32 All-Sky & DR4 Fordeling](../figures/fig_n32_03_dr4_tier_and_band_coverage.png)

---

## 3. 2.000-Forsøgs Stratificeret Injektions-Benchmark

Analysen indlæser `64` subbånd à `5,859375 MHz` (`375,0 MHz` total BW, `dt = 349,525 µs`) direkte via HTTP `Range` i RAM (`11,577 GiB` overført ud af `624,39 GiB` fjernfiler; **`53,93×` datareduktion**, **`0` `.h5`/`.npy` filer på disk**) og evaluerer fire uafhængige detektorkanaler over `2.000` stratificerede syntetiske injektioner på ægte baggrundsskabeloner (`GBT_L: HIP43726 OFF`, `GBT_S: HIP6917 OFF`, `PARKES_S: HIP11964 OFF`):

| Kanal / Suite | Forsøg (`N`) | N32 Recall / FPR (`%`) | Klassisk `18,25 s` (`%`) | Beskrivelse |
| --- | --- | --- | --- | --- |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`97,50 %`** | `0,00 %` | Harmonisk-summeret FFT periodisk fyrtårn (`H=8`) |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`98,00 %`** | `0,00 %` | Bredbåndet spredt og negativ-`DM` enkeltpuls |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`99,50 %`** | `0,00 %` | Sub-bånds digital pakke (`wt × wf` boxcar) |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`98,50 %`** | `0,00 %` | Ikke-periodisk kodet puls-positions-tog (`PPM`) |
| **Gennemsnitlig signal-recall** | `1.600` | **`98,375 %`** | `0,00 %` | Vægtet grundlag for effektivt stjernetal $N_{\mathrm{eff}}$ |
| `NULL_NOISE_FPR` | `400` | **`0,00 %` (`0/400`)** | `0,00 %` | Falsk-positiv-rate på ren ægte støj |

![Spor N32 Benchmark](../figures/fig_n32_01_dr4_subms_4ch_benchmark.png)

---

## 4. Stage 2 & Stage 3 Zero-Forced-Negatives Rå HDF5-Forensik (`8/8 -> 0 ETI`)

Under streng overholdelse af **Zero Forced Negatives**-princippet blev alle `8` Stage 2-triggere og `16` sub-gate-haler streamet live igen direkte fra de rå HDF5-filer (`48` skannings-skiver i `N32_TRIGGER_RAW_FORENSICS.json`). Ved første Stage 3-gennemløb blev `5` S/L-bånds radar- og Wi-Fi-triggere afklaret automatisk, mens `3` uafklarede triggere (`HIP114189`, `HIP105090`, `HIP90656`) udløste et plan-stop til dybdegående fysisk forensik. Alle tre viste sig at have uomtvisteligt rå-data-bevis for jord-/satellitbaseret RFI:

| Stjerne | Bånd | Kanal | Gate Score (`ON` / `OFF`) | Endelig Stage 3 Dom | Rå HDF5 Forensisk Bevisførelse |
| --- | --- | --- | --- | --- | --- |
| `HIP28267` | `GBT_S` | `P3` | `188,05` / `0,00` | `KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ` | `f=2448,5 MHz` i `A1` (`1/3 ON`, `DM=0 ON=29,1σ / OFF=19,1σ`, `duty=13,62 %`, `FFT=68,36 Hz @ 30,9×`) |
| `HIP69357` | `GBT_S` | `P3` | `176,88` / `0,00` | `KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ` | `f=2442,7 MHz` i `A1` (`1/3 ON`, `DM=0 ON=23,0σ / OFF=105,5σ`, `duty=38,05 %`, `FFT=19,56 Hz @ 127,4×`) |
| `HIP92200` | `GBT_S` | `P3` | `246,57` / `0,00` | `KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ` | `f=2413,4 MHz` i `A1` (`1/3 ON`, `DM=0 ON=36,0σ / OFF=41,7σ`, `duty=28,43 %`, `FFT=136,73 Hz @ 8,4×`) |
| `HIP99701` | `PARKES_S` | `P3` | `18,25` / `5,76` | `KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ` | `f=2822,9 MHz` i `S1` (`1/3 ON`, `n_ch>8=3`, `DM=0 OFF=7,5σ`, luftrumsradar-bånd `2700–2900 MHz`) |
| `HIP5938` | `GBT_L` | `P3` | `561,93` / `0,00` | `KNOWN_LBAND_IRIDIUM_GLOBALSTAR_MSS_1610_1626MHZ` | `f=1624,7 MHz` i `A1` (`1/3 ON`, `DM=0 ON=55,0σ / OFF=50,5σ`, `FFT=33,35 Hz @ 22,1×`, Iridium downlink) |
| **`HIP114189`** | `GBT_L` | `P1` | `8,61` (`max 29,52`) / `10,68` | **`CROSS_STAR_AND_OFF_SATELLITE_TDMA_CLOCK`** | **`f0=11,089 Hz` (90 ms Iridium TDMA-ramme) genfindes på tværs af `10` uafhængige GBT_L-stjerner (`p1 >= 8,0`) samt alle `3/3` OFF-skanninger (`B1=48,2×`, `C1=115,0× @ p1=7,57`, `D1=84,2× @ p1=10,68`) lokaliseret i `1618,8–1624,7 MHz`.** |
| **`HIP105090`** | `PARKES_S` | `P2` | `8,70` / `5,75` | **`ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK`** | **Enkelt isoleret `DM=0` bredbåndsimpuls i `S3` ved `t=7,1859 s` tværs over `64/64` kanaler: `DM=0 W=1 = 2.249,4σ` (`2.388,3σ` subbånd) er `6,38×` stærkere end `DM=+46,45` (`352,4σ`) og symmetrisk om `0` (`DM=-46,45 = 369,9σ`, `sym = 0,953`).** |
| **`HIP90656`** | `GBT_S` | `P2` | `13,44` / `0,00` | **`RFI_BLACKOUT_FLAT_BOWTIE_KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ`** | **Ekstrem `2,4 GHz` Wi-Fi-mætning (`A3`: `89,75 %` maskeret, kun `6/64` bånd gyldige; `C1/D1` OFF har `0/64` bånd -> `off_max = 0,0` blackout). Rå peak er `2,48×10^8 σ @ 2431,13 MHz` (ON) og `7,20×10^7 σ` (OFF) med helt flad `DM`-bowtie (`DM=0: 46,3σ` vs. `DM=+523,9: 44,7σ`, `sym = 0,947`).** |

![Spor N32 ON/OFF Diagnostik](../figures/fig_n32_02_on_off_diagnostic_4ch.png)

![Spor N32 Stage 3 Raw Forensics](../figures/fig_n32_05_stage3_raw_forensics.png)

---

## 5. Statistiske Prævalensgrænser & RFI-Følsomhedsanalyse

Med **`k = 0` uafklarede ETI-kandidater** opnås de skarpeste all-sky sub-millisekund-grænser til dato:

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| --- | --- | --- | --- | --- | --- |
| **`COMBINED_ALLSKY_SUBMS_150STAR_RAW`** | `150` | `150,000` | `0` | **`1,27022 %`** | `1,96438 %` |
| **`COMBINED_ALLSKY_SUBMS_150STAR_EFF`** | `150` | `146,311` | `0` | **`1,30197 %`** | `2,01307 %` |
| **`COMBINED_NORTH_GBT_110STAR_EFF`** | `110` | `107,260` | `0` | **`1,77069 %`** | `2,72924 %` |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** | `107` | `104,123` | `0` | **`1,82342 %`** | `2,80953 %` |
| **`COMBINED_SOUTH_PARKES_40STAR_EFF`** | `40` | `39,052` | `0` | **`4,76939 %`** | `7,20673 %` |
| `N32_ALL_50_EFF` | `50` | `49,188` | `0` | `3,81055 %` | `5,79442 %` |
| `N32_DR4_NEW_NSS` | `28` | `27,545` | `0` | `6,67639 %` | `9,96284 %` |
| `N32_DR4_EXOPLANETS` | `14` | `13,773` | `0` | `12,79646 %` | `18,35513 %` |
| `N32_DR4_ETZ_5KYR` | `9` | `8,854` | `0` | `19,00651 %` | `26,21535 %` |

> [!NOTE]
> **Gennemsigtig RFI-følsomhedsnote (`> 80 %` maskerede GBT-stjerner):** `7` GBT-stjerner i N32 (`HIP92200`, `HIP112774`, `HIP90656`, `HIP113421`, `HIP69357`, `HIP28267`, `HIP5938`) udviser stærk båndspecifik RFI-maskering (`84,60–92,68 %`). Mens alle `12` *Parkes S*-stjerner har **`0,000 %`** maskering (`mean_rfi_pct`), har hele `N32` gennemsnitligt `36,593 %` (`GBT_L`) og `35,403 %` (`GBT_S`). Ekskluderes de `7` kraftigst maskerede GBT-stjerner konservativt fra effektivt stjernetal, bliver `N32_clean = 43` stjerner (`n_eff = 42,303`, Jeffreys `4,41317 %`) og den samlede all-sky grænse over **`143` rene stjerner** **`1,36570 %` Jeffreys** (`n_eff = 139,427`, `Uniform = 2,11070 %`). Begge opgørelser (`1,30197 %` over alle `150` og `1,36570 %` ekskl. `> 80 %` RFI) udelukker ETI-prævalens omkring `~1,3–1,4 %`.

![Spor N32 Prævalens](../figures/fig_n32_04_150star_sub1p35pct_prevalence.png)

---

## 6. Fysiske Følsomhedsgrænser (`Jy·ms`, `EIRP` & `E_iso`)

Tværs over de `50` *Gaia DR4*-stjerner (`2,9759–49,5063 pc`, median `18,8273 pc`) opnår rørledningen følgende `8,5σ` detektionsgulve over `BW = 375,0 MHz`, `dt = 349,525 µs`:
- **Fluence-gulv:** **`0,05803 Jy·ms`** for *GBT 100m* (`SEFD = 10 Jy`) og **`0,23211 Jy·ms`** for *Parkes 64m* (`SEFD = 40 Jy`).
- **Laveste isotrope pulsenergi (`E_iso`) og spids-`EIRP`:** **`56,89 TJ`** (`5,689×10^13 J`) og **`1,628×10^8 GW`** (`162,77 PW`) hos **`GJ 876`** (`4,6745 pc`, *GBT S-band*), fulgt af **`92,23 TJ`** hos **`HIP92403`** (`2,9759 pc`, *Parkes S-band*). Median på tværs af N32 ligger på **`970,25 TJ`** (`EIRP_peak = 2,776×10^9 GW`).

![Spor N32 Cutouts & E_iso](../figures/fig_n32_06_pulse_cutouts_and_eiso.png)
