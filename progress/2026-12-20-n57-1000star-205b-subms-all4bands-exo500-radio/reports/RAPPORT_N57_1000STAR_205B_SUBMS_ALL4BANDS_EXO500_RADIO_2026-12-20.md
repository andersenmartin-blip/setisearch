# Spor N57 — 1.000-Stjerners (`205,35` Mia. Pixels) All-Sky Sub-Millisekund (`349,525 µs`), Alle `4` GBT-Bånd & `576` Exoplanetværter Radio-SETI

**Kampagne:** `SPOR_N57_1000STAR_205B_SUBMS_ALL4BANDS_EXO500_RADIO`  
**Dato:** `2026-12-20` (afsluttet `2026-12-21T07:39:28Z`)  
**Datagrundlag:** 100 % radio (`GBT L+S+C+X`), 100 % RAM-only streaming (`OrderedDict LRU-1024`, 0 disk-HDF5), prospektivt blindlåst (`zero_forced_negatives: true`)  
**Konklusion:** **`1.000` sub-ms-stjerner** (`6.120` scanninger, `205.353.123.840` rå pixels) nået — præcis symmetrisk med **`1.000` finkanal-stjerner** i Spor N54! **`19/21` Stage 2-triggere objektivt bevist RFI**, og **`2` nye `GBT_L` `P2`-kandidater (`TIC199444169` / `TOI-1410` og `TIC441738827` / `TOI-2084`) overlevede alle `S1–S7`-søjler og bevares ærligt i `k = 2`** til dedikeret dybradioforensik i **Spor N58**.

---

## 1. Hovedresultat i almindeligt sprog

Spor N57 markerer den største milepæl i vores hurtige radio-undersøgelse (`349,525 µs` opløsning): vi har tilføjet **`170` helt nye, urørte stjerner** på tværs af **alle fire GBT-bånd** (`70 GBT_L`, `65 GBT_S`, `20 GBT_C`, `15 GBT_X`, `1.020` scanninger, `2.040` unikke `.0001.h5`-filer). Dermed når projektet nu en historisk, helt symmetrisk dobbelt-dækning: **`1.000` finkanal-stjerner (`Spor N54`, `k = 0`)** OG **`1.000` sub-ms-stjerner (`Spor N57`, `6.120` scanninger, `205,35` mia. pixels)** — inklusive hele **`576` sub-ms exoplanetværter** (`+152` nye i N57!) og **`454` højfrekvente `GBT C+X`-stjerner**.

Af **`21` Stage 2-triggere** blev **`19`** objektivt bevist som jordbunden radioforstyrrelse på tværs af alle fem forensiske mekanismer (`2 × S2`, `3 × S3`, `5 × S4`, `4 × S5_R1`, `5 × S6_R4`). **To `GBT_L`-triggere overlevede hele `S1–S7`-rækken** uden et eneste bevis mod dem, og under vores strenge regel om *ingen tvungne negativer* (`zero_forced_negatives: true`) står de derfor ærligt opført som **`UNRESOLVED_ETI_CANDIDATE` (`k = 2`)**:

1. **`TIC199444169` (`TOI-1410`, `2` exoplaneter, `72,75 pc`, `GBT_L` `1.876,65 MHz`, `RFI = 89,86 %`):** `P2_DISPERSED_ANTIDISPERSED_PULSE`, **`ON = 11,835σ`**, **`OFF = 4,058σ`**, `DM = +248,53 pc cm^-3`, `W = 16`, `t = 8,641 s`.
2. **`TIC441738827` (`TOI-2084`, `1` exoplanet, `114,55 pc`, `GBT_L` `1.876,65 MHz`, `RFI = 89,52 %`):** `P2_DISPERSED_ANTIDISPERSED_PULSE`, **`ON = 19,197σ`**, **`OFF = 3,651σ`**, `DM = +65,09 pc cm^-3`, `W = 16`, `t = 7,926 s`.

Bemærk den vigtige fysiske observation: **begge** uafklarede kandidater ligger i **præcis det samme stærkt RFI-maskede `GBT_L`-vindue (`1.876,65 MHz`, `~90 %` masket!)**, hvor `62/70` `GBT_L`-stjerner i N57 har `RFI > 80 %`. I hele den rene kohorte (`RFI <= 80 %`, **`903` stjerner**) er der stadig **`k = 0`**, og **`3` ud af `4` GBT-bånd ligger allerede under `1,00 %`**:

- **`GBT_S` (`207` stjerner, `k = 0`):** **`f_95 = 0,95151 %` (`eff`)** — under `1,00 %`!
- **`GBT_C` (`215` stjerner, `k = 0`):** **`f_95 = 0,91288 %` (`eff`)** — under `1,00 %`!
- **`GBT_X` (`259` stjerner, `k = 0`):** **`f_95 = 0,75809 %` (`eff`)** — under `1,00 %`!
- **`GBT C+X` (`454` stjerner, `k = 0`):** **`f_95 = 0,43359 %` (`eff`)** (`0,67430 %` Uniform — skarpere end finkanalsporets `432` ved `0,45602 %`!)
- **Ren RFI ≤ 80 % (`903` stjerner, `k = 0`):** **`f_95 = 0,21852 %` (`eff`)**!
- **Med ærligt `k = 2` (før Spor N58):**
  - **All-Sky `1.000` Sub-ms:** `f_95 = 0,56858 %` (`eff`) / `0,55241 %` (`rå`) — teoretisk `k = 0`-gulv: **`0,19746 %`** (`eff`) / `0,19184 %` (`rå`)!
  - **Sub-ms Exoplaneter (`576` værter):** `f_95 = 0,98653 %` (`eff`, stadig `< 1,00 %`!) — teoretisk `k = 0`-gulv: **`0,34282 %`**!
  - **`GBT_L` (`231` stjerner):** `f_95 = 2,45002 %` (`eff`) — teoretisk `k = 0`-gulv: **`0,85323 %`**!

---

## 2. Prospektiv forsegling og stikprøve (`Stage 0`)

Alle fire forseglede filer i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` blev kryptografisk låst kl. **`2026-12-20T18:27:25.593643+00:00`**, før fuld `170`-stjerners produktion startede:

| Låst fil | Størrelse (bytes) | SHA-256 (præfiks) |
| --- | ---: | --- |
| `n57_170star_1000subms_lscx_exo_manifest.json` | `899.338` | `e218b3bf87b3c703...` |
| `stage0_n57_build_manifest.py` | `53.231` | `b0cdb1c959d3d1f4...` |
| `n57_subms_info_pulse_analyzer.py` | `66.922` | `b23a2ed134bf67e1...` |
| `stage3_n57_forensic_vetting.py` | `46.050` | `5150fc7712f5c4bb...` |

**Stikprøvedesign (`stage0_n57_log.json`):**
- **Antal nye stjerner / scanninger:** `170` stjerner (`1.020` scanninger, `skipped_count = 0`).
- **Båndfordeling:** **`70 GBT_L`** (`1,31–1,88 GHz`, `52` exo, `22` Dual-Regime, median RFI `89,9 %`, `62/70 > 80 %`), **`65 GBT_S`** (`1,99–2,96 GHz`, `65` exo, median RFI `25,1 %`, `0 > 80 %`), **`20 GBT_C`** (`8,06–8,25 GHz`, `20` exo, median RFI `1,5 %`, `0 > 80 %`), **`15 GBT_X`** (`11,06–12,19 GHz`, `15` exo, median RFI `29,9 %`, `0 > 80 %`).
- **Layout og unikke råfiler:** `170/170` `PER_NODE_PAIR_2X512` = **`2.040` unikke `.0001.h5` URL'er** (`2.555,7849 GiB` fjernstørrelse).
- **Afstande:** `11,10–396,38 pc`.
- **Stråle-uafhængighed:** mindste indbyrdes afstand **`2.067,85"`**; mindste afstand til alle `830` tidligere sub-ms-stjerner (`N23–N56`) **`318,68"`** (begge over `>= 300"`).
- **Datamængde:** `34.225.520.640` nye rå pixels → **`205.353.123.840`** kumulative pixels over `1.000` stjerner (`6.120` scanninger); **`127,513 GiB`** streamet direkte i RAM + **`60.620.622.622 B`** (`60,62 GB`) Stage 3-forensik.

![Spor N57 1.000-stjerners all-sky kort og L+S+C+X fordeling](../figures/fig1_n57_1000star_sky_and_lscx_bands.png)

---

## 3. Kalibrering (`2.000` 4-bånds stratificerede OFF-støjforsøg)

Stage 2 (`N57_ANALYZER_SUMMARY.json`, afsluttet `2026-12-21T00:17:29.142643+00:00`, `elapsed_s = 20.995,88`) udførte en **ægte 4-bånds stratificeret `2.000`-forsøgs benchmark** (`GBT_L` `TIC333657795` RFI `34,77 %`, `GBT_S` `TIC129979528` RFI `1,27 %`, `GBT_C` `TIC229747848` RFI `0,00 %`, `GBT_X` `TIC188570092` RFI `1,46 %`, `2.023,53 s`):

| Testsuite | Forsøg (`n`) | Egen detektion (`%`) | Vilkårlig P1–P4 (`%`) | Klassisk 18s (`%`) |
| --- | ---: | ---: | ---: | ---: |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`95,25`** | `95,25` | `0,00` |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`97,00`** | `97,00` | `0,00` |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`97,00`** | `97,00` | `0,00` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`95,75`** | `95,75` | `0,00` |
| `NULL_NOISE_FPR` | `400` | **`0,00`** (`0/400`) | `0,00` | `0,00` |
| **Samlet gennemsnit (`P1–P4`)** | **`1.600` + `400`** | **`96,25 %`** | **`96,25 %`** | **`0,00 %`** |

**Median peak EIRP (`8,5σ`):** `GBT_L` `3,34 × 10^10 GW` · `GBT_S` `2,45 × 10^11 GW` · `GBT_C` `1,69 × 10^11 GW` · `GBT_X` `1,46 × 10^11 GW`.

![Spor N57 4-bånds kalibrering og RFI-fordeling](../figures/fig2_n57_2000trial_benchmark_and_rfi.png)

---

## 4. Alle `21` Stage 2-triggere og Stage 3 forensik (`S1–S7`)

Alle `21` triggere blev behandlet under `zero_forced_negatives: true` (`N57_STAGE3_FORENSIC_VERDICTS.csv`, afsluttet `2026-12-21T07:39:28.553247+00:00`):

- **`UNRESOLVED_ETI_CANDIDATE` (`2`):**
  - **`TIC199444169`** (`TOI-1410`, `GBT_L`, `P2`, `ON=11,835σ`, `OFF=4,058σ`, `DM=+248,53 pc cm^-3`, `W=16`, `t=8,641 s`)
  - **`TIC441738827`** (`TOI-2084`, `GBT_L`, `P2`, `ON=19,197σ`, `OFF=3,651σ`, `DM=+65,09 pc cm^-3`, `W=16`, `t=7,926 s`)
- **`PROVEN_RFI_S2_KNOWN_RFI_BAND` (`2`):** `TIC186810676` (`GBT_C`, `P3`, `8.219,4 MHz`), `TIC281408474` (`GBT_C`, `P3`, `2.879,2 MHz` radar).
- **`PROVEN_RFI_S3_ZERO_DM_COLLAPSE` (`3`):** `TIC4646810` (`GBT_L`, `P2`, `DM0=374,8σ`), `TIC198485881` (`GBT_L`, `P2`, `DM0=690,1σ`, `OFF_DM0=6.940,7σ`), `HIP70529` (`GBT_L`, `P2`, ZDM negativ inversion `-1.326,22σ`).
- **`PROVEN_RFI_S4_CROSS_SKY_PEER` (`5`):** `TIC4646810` (`f0=0,611 Hz`, `28` peers), `TIC436873727` (`2,008 Hz`, `12` peers), `TIC252469648` (`44,442 Hz`, `21` peers), `TIC164767175` (`11,089 Hz`, `26` peers), `TIC20182780` (`2,008 Hz`, `12` peers).
- **`PROVEN_RFI_S5_R1_FULLSCAN_OFF` (`4`):** `TIC291109653` (`P2`, `max_OFF=16,04σ`), `TIC252469648` (`P2`, `max_OFF=18,17σ`), `TIC310380289` (`P2`, `max_OFF=21,50σ`), `TIC164767175` (`P2`, `max_OFF=12,11σ`).
- **`PROVEN_RFI_S6_R4_0002_CARRIER` (`5`):** `TIC48353358` (`P2`, `.0002 OFF=32,64σ`), `TIC20182780` (`P2`, `.0002 OFF=91,95σ`), `HIP84195` (`P2`, `.0002 OFF=54,74σ`), `HIP84195` (`P3`, `.0002 OFF=12,21σ`), `TIC375506058` (`GBT_C`, `P2`, `.0002 OFF=43,48σ`).

**Alle `16/16` Top-16 sub-tærskel-haler** (`N57_TOP16_FORENSIC_VETTING.csv`) er klassificeret **`SUB_GATE_CLEAN_TAIL`** (rank `#1 TIC287256467` `P3` `ON=5.798,7σ / OFF=977,4σ`).

![Spor N57 ON vs OFF kanaldiagnostik](../figures/fig3_n57_on_off_channel_diagnostics.png)

![Spor N57 Stage 3 forensik og Top-16 haler](../figures/fig4_n57_top16_and_forensic_vetting.png)

---

## 5. Komplet kohortetabel (alle `26` kohorter fra `N57_STAGE3_SUMMARY.json`)

| Kohorte | `n_raw` | `n_eff` | `k` | Jeffreys `f_95` (`%`) | Uniform `f_95` (`%`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `N57_ALL_170_RAW` | `170` | `170,000` | `2` | `3,21762` | `3,63578` |
| `N57_ALL_170_EFF` | `170` | `163,625` | `2` | `3,34144` | `3,77473` |
| `N57_EXO_EFF` | `152` | `146,300` | `2` | `3,73168` | `4,21223` |
| `N57_LBAND_EFF` | `70` | `67,375` | `2` | `7,97328` | `8,92271` |
| `N57_SBAND_EFF` | `65` | `62,562` | `0` | `3,01154` | `4,60371` |
| `N57_CBAND_EFF` | `20` | `19,250` | `0` | `9,37866` | `13,75149` |
| `N57_XBAND_EFF` | `15` | `14,438` | `0` | `12,25453` | `17,63878` |
| `N57_DUAL_REGIME_EFF` | `22` | `21,175` | `0` | `8,57352` | `12,63671` |
| `P1_PERIODIC_FFT_N57` | `170` | `161,925` | `0` | `1,17737` | `1,82192` |
| `P2_DISPERSED_N57` | `170` | `164,900` | `2` | `3,31592` | `3,74610` |
| `P3_PACKET_N57` | `170` | `164,900` | `0` | `1,15628` | `1,78954` |
| `P4_CODED_PPM_N57` | `170` | `162,775` | `0` | `1,17126` | `1,81255` |
| `COMBINED_ALLSKY_SUBMS_1000STAR_RAW` | `1.000` | `1.000,000` | `2` | `0,55241` | `0,62760` |
| `COMBINED_ALLSKY_SUBMS_1000STAR_EFF` | `1.000` | `971,510` | `2` | `0,56858` | `0,64595` |
| `COMBINED_NORTH_GBT_892_EFF` | `892` | `866,321` | `2` | `0,63745` | `0,72409` |
| `COMBINED_SOUTH_PARKES_108_EFF` | `108` | `105,190` | `0` | `1,80513` | `2,78168` |
| `COMBINED_LBAND_SUBMS_EFF` | `231` | `223,900` | `2` | `2,45002` | `2,77276` |
| **`COMBINED_SBAND_SUBMS_EFF`** | **`207`** | **`200,649`** | **`0`** | **`0,95151`** | **`1,47463`** |
| **`COMBINED_CBAND_SUBMS_EFF`** | **`215`** | **`209,192`** | **`0`** | **`0,91288`** | **`1,41513`** |
| **`COMBINED_XBAND_SUBMS_EFF`** | **`259`** | **`252,153`** | **`0`** | **`0,75809`** | **`1,17640`** |
| `COMBINED_ALLSKY_SUBMS_EXO_EFF` | `576` | `559,064` | `2` | `0,98653` | `1,11982` |
| **`COMBINED_CXBAND_SUBMS_EFF`** | **`454`** | **`441,771`** | **`0`** | **`0,43359`** | **`0,67430`** |
| **`COMBINED_CLEAN_RFI_LE80_EFF`** | **`903`** | **`877,744`** | **`0`** | **`0,21852`** | **`0,34033`** |
| `N54_REFERENCE_ALLSKY_FINE_1000_EFF` | `1.000` | `963,933` | `0` | `0,19901` | `0,30998` |
| `N54_REFERENCE_FINE_EXO_340_EFF` | `340` | `329,904` | `0` | `0,58008` | `0,90123` |
| `N54_REFERENCE_FINE_CX_432_EFF` | `432` | `419,981` | `0` | `0,45602` | `0,70908` |

![Spor N57 1.000-stjerners sub-ms udvikling N23 til N57](../figures/fig5_n57_1000star_subms_trajectory.png)

![Spor N57 symmetrisk Dual-Regime syntese 1.000 finkanal vs 1.000 sub-ms](../figures/fig6_n57_symmetric_1000fine_1000subms_synthesis.png)

---

## 6. Næste skridt: **Spor N58 (`R1–R6` dybradioforensik af `TIC199444169` & `TIC441738827`)**

Præcis som `N46` (`HIP60559`, `HIP59406`), `N49` (`4` kandidater) og `N52` (`HIP106400`, `HIP84862`) er det naturlige næste skridt en målrettet, prospektivt forseglet **`R1–R6` dybradioforensik** på **`TIC199444169` (`TOI-1410`)** og **`TIC441738827` (`TOI-2084`)** i `1.876,65 MHz` `GBT_L`-vinduet (inkl. fin-DM bowtie, `20+20` same-session & cross-sky `>= 10°` peers, `.0002.h5`, rå `366,2 kHz` OFF + ITU og `1.000`-forsøgs `R6`-kalibrering). Hvis begge afgøres objektivt som RFI (`k = 0`), lukkes hele den symmetriske **`1.000` finkanal + `1.000` sub-ms** dobbelt-kortlægning på:
- **`1.000` Sub-ms All-Sky:** **`0,19746 %` (`eff`) / `0,19184 %` (`rå`)** — **under `0,20 %`!**
- **Alle `4` GBT-bånd `< 1,00 %` i BÅDE finkanal OG sub-ms (`L = 0,85323 %`, `S = 0,95151 %`, `C = 0,91288 %`, `X = 0,75809 %`)!**
- **`576` Sub-ms Exoplaneter:** **`0,34282 %` (`eff`)**!

---

*Alle figurer (`6/6`, 300 DPI) er visuelt gennemgået (`results/VISUAL_REVIEW_N57.json`). Uafhængig ren-stdlib release-audit (`scripts/audit_n57_release.py`, `12/12 PASSED`) verificerer forseglede hashes, råmanifest, kalibrering, Stage 3-domme (inkl. `k = 2`), Beta-PPF for alle `26` kohorter, SHA-256-manifest, spejling, ZIP-arkiv, git-synk og non-rekursiv regression på `N56–N45` + `N37`.*
