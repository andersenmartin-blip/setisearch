# Spor N46 — Seks-Søjlers Radioforensik af `HIP 60559` (`11,176 Hz`) og `HIP 59406` (`7,247 Hz`) & Fuld `400`-Stjerners All-Sky Sub-Millisekund Lukning (`k = 0`, `< 0,50 %`)

**Dato:** 2026-12-11  
**Kampagne:** `SPOR_N46_HIP60559_HIP59406_SUBMS_P1_EXHAUSTIVE_RADIO_FORENSICS`  
**Mål:** `HIP 60559` (`d = 8,88 pc`, `GBT L-bånd`, `11,176 Hz`) og `HIP 59406` (`d = 12,76 pc`, `GBT L-bånd`, `7,247 Hz`) — begge fra samme observationsnat **`AGBT16A_999_238` (`MJD 57583,95–57584,00`)**  
**Prospektiv blindlås:** [`METHOD_LOCK.json`](../METHOD_LOCK.json) & [`IMPLEMENTATION_LOCK.json`](../IMPLEMENTATION_LOCK.json) forseglet **`2026-12-11T07:19:20.129553+00:00`** (`100 % radio`, `zero_forced_negatives: true`, `ram_only_no_h5_on_disk: true`)

---

## 1. Resumé i almindeligt dansk

I **Spor N45** opfyldte `HIP 60559` og `HIP 59406` vores prospektivt fastlåste Stage 2-tærskler i `P1` (`8,061σ / 14,840σ @ 11,176 Hz` og `8,460σ / 51,191σ @ 7,247 Hz`) og overlevede den låste automatiske Stage 3-regel, så de ærligt blev holdt åbne (`k = 2`). I **Spor N46** har vi gennemført en uafhængigt forseglet, fuldstændig objektiv **seks-søjlers radioforensik (`Q1–Q6`)** direkte i rådataene (`3,4452 GiB` strømmet direkte i RAM uden HDF5-filer på disk):

- **`1.000`-forsøgs `Q6`-kalibrering på ægte GBT L-båndsstøj (`HIP 25110`, RFI `1,66 %`):** **`100,00 %` (`500/500`) genfinding** af ægte spredte ON-only periodiske signaler (`DM ∈ [3, 18] pc cm^-3`), **`0,00 %` (`0/500`) falsk udelukkelse**, og **`0,00 %` (`0/500`) Null FPR** på ren støj.
- **`HIP 60559` (`11,176 Hz`) er objektivt bevist jordbunden/satellit-RFI (`PROVEN_RFI`) på `Q1 + Q4` (samt bekræftet i `Q2` og `Q5`):**
  - **`Q1` (`3/3` OFF-scanninger `>= 7,0σ`):** Når hele den `293,5 s` lange scanning undersøges i `5` vinduer, rammer `HIP 60559`'s egne OFF-scanninger **`B1 = 20,296σ`**, **`C1 = 14,379σ`** og **`D1 = 11,124σ`** ved præcis `11,176 Hz` (stærkere end `A1` på `8,061σ`!).
  - **`Q4` (`12/36` uafhængige nætter + `4/6` `HIP 60866` samme nat):** Genfundet i **`12` ud af `36` uafhængige MJD-nætter** (`21,1°–161,6°` væk på himlen, op til **`14,285σ`** på `HIP 31635`) samt **`4/6`** scanninger på nabostjernen **`HIP 60866`** lige bagefter (op til `14,3σ`).
  - **`Q2` + `Q5` (Iridium `1624,7 MHz`):** `Q2` lokaliserer toppen til **`1624,695 MHz`** lige midt i Iridium/Globalstars `1610–1626,5 MHz` `90 ms` TDMA-bånd (`ON = 34,2σ`, `OFF = 14,7σ`), og `Q5` viser i `.0002.h5` (`1,0 s`), at samtlige `6/6` ON- og OFF-scanninger er mættet af `831–1617σ` udbrud ved `1624,7 MHz` (`burst_frac = 0,96–1,00`).
- **`HIP 59406` (`7,247 Hz`) er objektivt bevist jordbunden/instrumentel RFI (`PROVEN_RFI`) på `Q3 + Q4` (samt `50,959σ` `B1 OFF` i `Q1`):**
  - **`Q3` (`8,71×` kollaps fra `DM = 0,0`):** Signalet topper skarpt på **`51,191σ` ved `DM = 0,0 pc cm^-3`**, falder over otte gange til **`5,874σ`** ved alle `|DM| >= 5` og har symmetrisk `±46,45` sløjfe (`sym = 0,932`) — en klassisk u-spredt lokal impulsrække (dobbeltimpulser med `137,7 ms` periode på tværs af hele båndet `1450–1900 MHz`).
  - **`Q4` (`7/36` uafhængige nætter + `1/6` `HIP 60866` samme nat):** Genfundet i **`7` ud af `36` uafhængige MJD-nætter** (`43,9°–152,9°` væk), bl.a. med **`52,340σ`** i den rene `OFF`-scanning på **`GJ 1002`** (`152,9°` væk!), **`18,151σ`** på `HIP 114456` og **`15,800σ`** på `HIP 82860`.
  - **`Q1` støttefund (`50,959σ` i `B1 OFF`):** Selvom `Q1` krævede `>= 2` OFF-scanninger, viste `HIP 59406`'s egen **`B1` OFF-scanning** hele **`50,959σ`** midt i scanningen — identisk amplitude som `A1` (`51,191σ`)!
- **Komplet `400`-stjerners All-Sky Sub-ms Lukning (`k = 0`, `< 0,50 %`-tærsklen brudt!):**
  - **`external_contacts_400 = 0` (`k = 0`)** på tværs af alle **`400` unikke stjerner (`300` GBT Nord + `100` Parkes Syd, `2.520` scanninger, `84.557.168.640` rå pixels)**.
  - **Samlet `400`-stjerners Jeffreys 95 %-grænse:** **$f_{95} = \mathbf{0,49186\,\%}$ (`eff`, `n_eff = 389,290`)** og **`0,47873 %` (`rå`)** (Uniform `0,76463 %`) — **under `0,50 %`!**
  - **Nordlige GBT (`300` stjerner, `k = 0`):** **`0,65534 %`** · **Sydlige Parkes (`100` stjerner, `k = 0`):** **`1,94742 %` (`< 2,0 %`)** · **All-sky Exoplanetværter (`161` stjerner, `k = 0`):** **`1,21596 %`**.

---

## 2. Seks-søjlers forensik (`Q1–Q6`) — detaljerede resultater

| Søjle | Kriterium (låst prospektivt før kørsel) | `HIP 60559` (`11,176 Hz`) | `HIP 59406` (`7,247 Hz`) |
|---|---|---|---|
| **`Q1` (`5`-vinduers ON/OFF `293,5 s`)** | `>= 2/3` OFF-scanninger `>= 7,0σ` | **`TRUE` (`3/3`: `B1=20,30σ, C1=14,38σ, D1=11,12σ`)** | `False` (`1/3`, men **`B1=50,96σ`!**) |
| **`Q2` (`1024–1926 MHz` lokalisering)** | Top `>= 10σ` i kendt RFI-bånd + `>= 50%` overeffekt + OFF `>= 6,5σ` | `False` (top **`1624,695 MHz` Iridium**, `ON=34,2σ, OFF=14,7σ`, `frac=41,6 %`) | `False` (`1595,4 MHz` GPS + bredbånd `DM=0`, `frac=32,0 %`) |
| **`Q3` (`13`-DM sløjfe & bånd-udelukkelse)** | `DM=0` smal RFI-kollaps **eller** `DM=0 >= 2× |DM|>=5` + `sym >= 0,85` | `False` (`14,84σ` vs `7,54σ`; `1626,5` Iridium-sidelobe) | **`TRUE` (`51,191σ` @ `DM=0` vs `5,874σ`, `8,71×`, `sym=0,932`)** |
| **`Q4` (`36` uafhængige nætter + `HIP 60866`)** | `>= 3/36` uafhængige MJD-nætter (`> 10°` væk) `>= 7,0σ` | **`TRUE` (`12/36` nætter op til `14,29σ` + `4/6` `HIP60866`)** | **`TRUE` (`7/36` nætter op til `52,34σ` på `GJ 1002` + `1/6` `HIP60866`)** |
| **`Q5` (`.0002.h5` `1,0s` + `.0000.h5`)** | Diagnostisk krydstjek ved `Q2`-topfrekvens | **`6/6` scan `831–1617σ` (`burst=0,96–1,00`) @ `1624,7 MHz`** | `5,0–8,2σ` ved `1595,4 MHz` (bekræfter bredbånds-`DM=0`) |
| **`Q6` (`1.000` real-sky kalibrering)** | `recall >= 90 %`, `false_excl <= 1,0 %`, `null_fpr == 0 %` | **`recall = 100,0 % (500/500)`, `false_excl = 0,0 % (0/500)`, `null_fpr = 0,0 % (0/500)`** | Samme låste beståelse |
| **Endelig objektiv dom** | **`>= 2` søjler (`Q1–Q4`) + bestået `Q6`** | **`PROVEN_RFI` (`Q1 + Q4`)** | **`PROVEN_RFI` (`Q3 + Q4`)** |

---

## 3. Opdaterede `400`-Stjerners All-Sky Sub-ms Prævalensgrænser (`k = 0`)

Fra [`N46_STAGE3_SUMMARY.json`](results/N46_STAGE3_SUMMARY.json) og [`N46_UPDATED_400STAR_COHORTS.csv`](results/N46_UPDATED_400STAR_COHORTS.csv):

| Kohorte | `n_raw` | `n_eff` | `k` (uafkl.) | Jeffreys $f_{95}$ | Uniform $f_{95}$ |
|---|---:|---:|---:|---:|---:|
| **`COMBINED_ALLSKY_SUBMS_400STAR_EFF`** | **`400`** | `389,290` | **`0`** | **`0,49186 %`** | `0,76463 %` |
| **`COMBINED_ALLSKY_SUBMS_400STAR_RAW`** | **`400`** | `400,000` | **`0`** | **`0,47873 %`** | `0,74428 %` |
| `COMBINED_NORTH_GBT_300STAR_EFF` | `300` | `291,876` | `0` | `0,65534 %` | `1,01765 %` |
| `COMBINED_SOUTH_PARKES_100STAR_EFF` | `100` | `97,415` | `0` | **`1,94742 %`** | `2,99812 %` |
| `COMBINED_ALLSKY_SUBMS_EXO_EFF` | `161` | `156,747` | `0` | **`1,21596 %`** | `1,88116 %` |
| `COMBINED_CLEAN_RFI_LE80_EFF` | `385` | `374,637` | `0` | `0,51104 %` | `0,79434 %` |
| `N45_ALL_124_EFF` | `124` | `120,125` | `0` | `1,58295 %` | `2,44292 %` |
| `P1_PERIODIC_BEACON_FFT_N45` | `124` | `119,040` | `0` | `1,59723 %` | `2,46473 %` |

---

## 4. Visuelle figurer & udgivelseskontrol

Alle 6 figurer (`300 DPI`) er genereret af [`plot_n46_figures.py`](scripts/plot_n46_figures.py) og inspiceret individuelt ([`VISUAL_REVIEW_N46.json`](results/VISUAL_REVIEW_N46.json), `all_passed: true`, `6/6`):

1. [`fig_n46_01_q1_targeted_on_off_5window_persistence.png`](figures/fig_n46_01_q1_targeted_on_off_5window_persistence.png) — `Q1` `5`-vinduers ON/OFF-udholdenhed (`HIP 60559` `3/3` OFF + `HIP 59406` `B1 = 50,96σ`).
2. [`fig_n46_02_q2_lband_spectral_localization_rfi_bands.png`](figures/fig_n46_02_q2_lband_spectral_localization_rfi_bands.png) — Fuld `1024–1926 MHz` spektral lokalisering mod kendte ITU/FCC RFI-bånd.
3. [`fig_n46_03_q3_dm_bowtie_and_band_excision.png`](figures/fig_n46_03_q3_dm_bowtie_and_band_excision.png) — `13`-punkts `DM`-sløjfe og bånd-udelukkelse (`8,71×` zero-DM-kollaps på `HIP 59406`).
4. [`fig_n46_04_q4_36night_cross_sky_peer_repetition.png`](figures/fig_n46_04_q4_36night_cross_sky_peer_repetition.png) — `36`-nætters tværhimmelsk kontrol (`12/36` & `7/36` nætter `>= 7σ`) samt `HIP 60866`.
5. [`fig_n46_05_q5_multiproduct_and_q6_1000trial_calibration.png`](figures/fig_n46_05_q5_multiproduct_and_q6_1000trial_calibration.png) — `.0002.h5` Iridium-mætning og `1.000`-forsøgs `Q6`-kalibrering (`100 % / 0 % / 0 %`).
6. [`fig_n46_06_400star_sub0p5pct_closure_progression.png`](figures/fig_n46_06_400star_sub0p5pct_closure_progression.png) — `400`-stjerners sub-`0,50 %` lukning (`0,49186 %`) og alle `k = 0` kohorter.

Den uafhængige pure-stdlib release-audit [`audit_n46_release.py`](scripts/audit_n46_release.py) verificerer alle `12` porte (`N46_01..12` inkl. ikke-rekursiv regression af `N45`, `N44`, `N43`, `N37` og `N38`) med **`N46_HIP60559_HIP59406_FORENSICS_AUDIT: 12/12 PASSED`**.
