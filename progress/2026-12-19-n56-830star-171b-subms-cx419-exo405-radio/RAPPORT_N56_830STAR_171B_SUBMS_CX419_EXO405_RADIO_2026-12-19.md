# Spor N56 — 830-Stjerners (`171,13` Mia. Pixels) All-Sky Sub-Millisekund (`349,525 µs`), Exoplanet (`424`) & C/X-Bånds (`419`) Radio-SETI

**Kampagne:** `SPOR_N56_830STAR_171B_SUBMS_CX419_EXO405_RADIO`  
**Dato:** `2026-12-19` (afsluttet `2026-12-20T05:25:24Z`)  
**Datagrundlag:** 100 % radio (`GBT C+X`), 100 % RAM-only streaming (`OrderedDict LRU-1024`, 0 disk-HDF5), prospektivt blindlåst (`zero_forced_negatives: true`)  
**Konklusion:** **`k = 0` uafklarede teknosignaturkandidater** tværs over hele den kumulative `830`-stjerners sub-ms-kortlægning (`5.100` scanninger, `171.127.603.200` rå pixels, `external_contacts_830 = 0`).

---

## 1. Hovedresultat i almindeligt sprog

Spor N56 løfter vores hurtige radio-undersøgelse (`349,525 µs` tidsopløsning) fra `720` til **`830` stjerner** ved at tilføje **`110` helt nye, urørte `GBT C/X`-stjerner** (`46 GBT_C` og `64 GBT_X`, `660` scanninger, `1.320` unikke `.0001.h5`-filer). Med **`61` nye exoplanetværter** (herunder vores nære nabo **`GJ 15 A`** kun **`3,56 pc`** væk!) og **`18` nye Dual-Regime-stjerner** bryder projektet hele **fire store milepæle på én gang**:

- **All-Sky Sub-ms (`830` stjerner, `5.100` scanninger, `171,13` mia. pixels):** Jeffreys **`f_95 = 0,23739 %` (`eff`) / `0,23108 %` (`rå`)** — bryder **`< 0,25 %`**!
- **Sub-ms Exoplanetværter (`424` værter):** **`f_95 = 0,46397 %` (`eff`)** — bryder både **`400+` værter** og **`< 0,50 %`** (markant skarpere end finkanalsporets `340` værter ved `0,58008 %` i Spor N54)!
- **Sub-ms Højfrekvent GBT C+X (`419` stjerner):** **`f_95 = 0,46928 %` (`eff`)** / `0,72963 %` (`Uniform`) — bryder både **`400+` C+X** og **`< 0,50 %`**!
- **Nordlig GBT-halvkugle (`722` stjerner):** **`f_95 = 0,27287 %` (`eff`)**; **Ren RFI ≤ 80 % (`795` stjerner):** **`f_95 = 0,24783 %` (`eff`)** — nu også under `0,25 %`!

Under analysen fandt den automatiske detektor **`11` Stage 2-triggere** (fordelt på **`9` unikke stjerner**, idet `HIP76267` og `HIP974` hver gav både en `P2`- og en `P3`-trigger). Alle **`11/11` triggere blev objektivt bevist som jordbunden radioforstyrrelse (`k = 0`)** ved hjælp af vores fire uafhængige forensiske søjler (`4` × `S2` kendte satellitbånd, `1` × `S4` tvær-himmel-ekko, `2` × `S5_R1` 5-vinduers fuldscan-OFF og `4` × `S6_R4` `.0002.h5`-bærebølgebevis, hvoraf én tillige ramte `S7_R5`).

---

## 2. Prospektiv forsegling og stikprøve (`Stage 0`)

Alle fire forseglede filer i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` blev kryptografisk låst kl. **`2026-12-19T23:31:35.629753+00:00`**, før den fulde produktionskørsel startede:

| Låst fil | Størrelse (bytes) | SHA-256 (præfiks) |
| --- | ---: | --- |
| `n56_110star_830subms_cx_exo_manifest.json` | `580.122` | `37444ee530773b1d...` |
| `stage0_n56_build_manifest.py` | `51.717` | `6142ea7e827ae1ec...` |
| `n56_subms_info_pulse_analyzer.py` | `66.826` | `59c5a63ebab12a88...` |
| `stage3_n56_forensic_vetting.py` | `43.655` | `52bd8ae2aa3ec210...` |

**Stikprøvedesign (`stage0_n56_log.json`):**
- **Antal nye stjerner / scanninger:** `110` stjerner (`660` scanninger, `skipped_count = 1`: `HIP66840` frasorteret korrekt pga. `BEAM_LT_300_97.8"`).
- **Båndfordeling:** `46 GBT_C` (`5,064–8,252 GHz`, `23` exoplanetværter, `9` Dual-Regime) og `64 GBT_X` (`9,939–11,814 GHz`, `38` exoplanetværter, `9` Dual-Regime).
- **Layout og unikke råfiler:** `110/110` `PER_NODE_PAIR_2X512` = **`1.320` unikke `.0001.h5` URL'er** (`1.659,2682 GiB` total fjernstørrelse). Bemærk at `HIP49868` (som blev erstattet i N54 pga. `.0000.h5` `D1 n_t=1`) har fuldt valid `.0001.h5` sub-ms-session her (`32.768 × 512+512`, `15,99 GB`, `RFI = 9,02 %`, `0` triggere).
- **Afstande & nære mål:** `3,56–935,46 pc` (nærmeste: **`GJ 15 A`**, `3,5623 pc`, `GBT_C`, `5,064 GHz`, `8,5σ` fluence `0,058 Jy·ms`, peak EIRP **`9,45 × 10^7 GW` = `94,5 PW`**, `0` triggere).
- **Stråle-uafhængighed:** mindste indbyrdes afstand **`1.234,06"`**; mindste afstand til alle `720` tidligere sub-ms-stjerner (`N23–N55`) **`340,30"`** (begge over kravet på `>= 300"`).
- **Datamængde:** `22.145.925.120` nye rå pixels → **`171.127.603.200`** kumulative pixels over `830` stjerner (`5.100` scanninger); **`82,563 GiB`** streamet direkte i RAM + **`32.978.422.661 B`** (`32,98 GB`) Stage 3-forensik.
- **Spektral RFI-kvalitet:** `0` stjerner over `80 %` masket RFI (`GBT_C` median **`9,40 %`**, interval `1,66–57,21 %`; `GBT_X` median **`5,81 %`**, interval `0,00–56,30 %`).

![Spor N56 830-stjerners all-sky kort og C/X-bånd](../figures/fig1_n56_830star_sky_and_cx_bands.png)

---

## 3. Kalibrering (`2.000` autentiske OFF-støjforsøg)

Stage 2-kørslen (`N56_ANALYZER_SUMMARY.json`, afsluttet `2026-12-20T02:53:44.253491+00:00`, `elapsed_s = 12.122,63`) gennemførte en fuld `2.000`-forsøgs benchmark i autentisk OFF-støj fra **`TIC376524552` (`GBT_C`, RFI `1,66 %`)** og **`TIC436875934` (`GBT_X`, RFI `0,00 %`)** (`1.556,16 s`):

| Testsuite | Forsøg (`n`) | Egen detektion (`%`) | Vilkårlig P1–P4 (`%`) | Klassisk 18s (`%`) |
| --- | ---: | ---: | ---: | ---: |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`96,50`** | `97,00` | `0,00` |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`98,00`** | `98,00` | `0,00` |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`99,00`** | `99,00` | `0,00` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`95,50`** | `95,50` | `0,00` |
| `NULL_NOISE_FPR` | `400` | **`0,00`** (`0/400`) | `0,00` | `0,00` |
| **Samlet gennemsnit (`P1–P4`)** | **`1.600` + `400`** | **`97,25 %`** | **`97,38 %`** | **`0,00 %`** |

**Følsomhed (`8,5σ`):** `GBT_C` median fluence `0,06 Jy·ms` (median peak EIRP `7,30 × 10^10 GW`, interval `9,45 × 10^7–5,31 × 10^12 GW`); `GBT_X` median fluence `0,09 Jy·ms` (median peak EIRP `7,08 × 10^10 GW`, interval `4,40 × 10^9–9,78 × 10^12 GW`).

![Spor N56 2.000-forsøgs kalibrering og RFI-fordeling](../figures/fig2_n56_2000trial_benchmark_and_rfi.png)

---

## 4. Alle `11` Stage 2-triggere og Stage 3 forensik (`S1–S7`)

Alle `11` triggere (fra `9` unikke stjerner) blev objektivt afklaret som jordbunden RFI (`N56_STAGE3_FORENSIC_VERDICTS.csv`, afsluttet `2026-12-20T05:25:24.307824+00:00`):

| Stjerne | Bånd | Kanal | ON (`σ`) | OFF (`σ`) | Forensisk dom & nøglebevis |
| --- | --- | --- | ---: | ---: | --- |
| `HIP83389` | `GBT_C` | `P1` | `8,454` | `5,436` | **`PROVEN_RFI_S4_CROSS_SKY_PEER`**: `f0=28,987 Hz` matchet på `3` stjerner `>=10°` væk (maks `66,37σ`) |
| `TIC293687315` | `GBT_X` | `P3` | `289,728` | `5,105` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`**: X-bånd FSS downlink `11.031,9 MHz` (`raw_pk=200,7σ`, `DM0=26,6σ`) |
| `TIC9443323` | `GBT_X` | `P2` | `22,224` | `5,447` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`**: Ku-bånd FSS/BSS sat `11.949,5 MHz` (`raw_pk=29,9σ`, `DM0=210,5σ`) |
| `HIP76267` | `GBT_X` | `P2` | `8,811` | `5,603` | **`PROVEN_RFI_S5_R1_FULLSCAN_OFF`**: 5-vin OFF (`2/3 OFF >=7σ`, `max_OFF=31,61σ`, `max_ON=17,82σ`) |
| `HIP76267` | `GBT_X` | `P3` | `13,887` | `5,504` | **`PROVEN_RFI_S5_R1_FULLSCAN_OFF`**: 5-vin OFF (`1/3 OFF >=7σ`, `max_OFF=52,99σ`, `max_ON=29,32σ`) |
| `HIP96229` | `GBT_X` | `P3` | `65,002` | `5,688` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`**: Ku-bånd FSS/BSS sat `11.711,6 MHz` (`raw_pk=87,3σ`, `DM0=222,7σ`) |
| `HIP12832` | `GBT_X` | `P2` | `8,416` | `5,323` | **`PROVEN_RFI_S6_R4_0002_CARRIER`**: `.0002.h5 OFF=18,61σ` (`1/3>=7σ`, `exOFF=2,84σ`, `ON=6,97σ`) |
| `HIP974` | `GBT_X` | `P2` | `13,681` | `5,052` | **`PROVEN_RFI_S6_R4_0002_CARRIER`**: `.0002.h5 OFF=14,34σ` (`2/3>=7σ`, `exOFF=1,83σ`, `ON=20,19σ`) |
| `HIP974` | `GBT_X` | `P3` | `62,077` | `5,367` | **`PROVEN_RFI_S6_R4_0002_CARRIER`** (+`S7_R5`): `.0002.h5 OFF=13,89σ` (`3/3>=7σ`, `ON=20,19σ`) |
| `HIP85157` | `GBT_C` | `P2` | `10,178` | `5,449` | **`PROVEN_RFI_S6_R4_0002_CARRIER`**: `.0002.h5 OFF=7,90σ` (`2/3>=7σ`, `exOFF=2,66σ`, `ON=76,33σ`) |
| `HIP77052` | `GBT_C` | `P3` | `9,687` | `5,061` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`**: X-bånd EES sat `8.219,4 MHz` (`raw_pk=28,9σ`, `DM0=4,9σ`) |

**Top-16-haler (`N56_TOP16_FORENSIC_VETTING.csv`):** `13` poster er `SUB_GATE_CLEAN_TAIL` og `3` poster (`#4 TIC293687315`, `#12 HIP96229`, `#15 HIP974`) er ovenstående `PROVEN_RFI`-triggere. Bemærk at de fire højfrekvente `11,814 GHz` X-båndsstjerner `TIC229671380` (`#1`), `TIC219854519` (`#2`), `TIC232608943` (`#6`) og `TIC307958020` (`#9`) viser en kendt `10 GHz` LO-frekvensvisning (`1.615,9–1.762,4 MHz`) i `P3`-subbandetiketten og har alle massive OFF-scores (`179,8–662,6σ`).

![Spor N56 ON vs OFF kanaldiagnostik](../figures/fig3_n56_on_off_channel_diagnostics.png)

![Spor N56 Stage 3 forensik og Top-16 rangering](../figures/fig4_n56_top16_and_forensic_vetting.png)

---

## 5. Komplet kohortetabel (alle `20` kohorter fra `N56_STAGE3_SUMMARY.json`)

Alle øvre `95 %` konfidensgrænser er beregnet med eksakt Beta-invers (`Jeffreys` og `Uniform`) uden tvungne negativer (`zero_forced_negatives: true`):

| Kohorte | `n_raw` | `n_eff` | `k` | Jeffreys `f_95` (`%`) | Uniform `f_95` (`%`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `N56_ALL_110_RAW` | `110` | `110,000` | `0` | `1,72706` | `2,66276` |
| `N56_ALL_110_EFF` | `110` | `106,975` | `0` | `1,77535` | `2,73633` |
| `N56_EXO_EFF` | `61` | `59,323` | `0` | `3,17270` | `4,84489` |
| `N56_CBAND_EFF` | `46` | `44,735` | `0` | `4,17970` | `6,34028` |
| `N56_XBAND_EFF` | `64` | `62,240` | `0` | `3,02685` | `4,62664` |
| `N56_DUAL_REGIME_EFF` | `18` | `17,505` | `0` | `10,25117` | `14,94633` |
| `P1_PERIODIC_FFT_N56` | `110` | `106,150` | `0` | `1,78899` | `2,75711` |
| `P2_DISPERSED_N56` | `110` | `107,800` | `0` | `1,76191` | `2,71587` |
| `P3_PACKET_N56` | `110` | `108,900` | `0` | `1,74431` | `2,68905` |
| `P4_CODED_PPM_N56` | `110` | `105,050` | `0` | `1,80751` | `2,78530` |
| **`COMBINED_ALLSKY_SUBMS_830STAR_RAW`** | **`830`** | **`830,000`** | **`0`** | **`0,23108`** | **`0,35985`** |
| **`COMBINED_ALLSKY_SUBMS_830STAR_EFF`** | **`830`** | **`807,885`** | **`0`** | **`0,23739`** | **`0,36967`** |
| **`COMBINED_NORTH_GBT_722_EFF`** | **`722`** | **`702,696`** | **`0`** | **`0,27287`** | **`0,42481`** |
| `COMBINED_SOUTH_PARKES_108_EFF` | `108` | `105,190` | `0` | `1,80513` | `2,78168` |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** | **`424`** | **`412,764`** | **`0`** | **`0,46397`** | **`0,72140`** |
| **`COMBINED_CXBAND_SUBMS_419_EFF`** | **`419`** | **`408,083`** | **`0`** | **`0,46928`** | **`0,72963`** |
| **`COMBINED_CLEAN_RFI_LE80_EFF`** | **`795`** | **`773,794`** | **`0`** | **`0,24783`** | **`0,38590`** |
| `N54_REFERENCE_ALLSKY_FINE_1000_EFF` | `1.000` | `963,933` | `0` | `0,19901` | `0,30998` |
| `N54_REFERENCE_FINE_EXO_340_EFF` | `340` | `329,904` | `0` | `0,58008` | `0,90123` |
| `N54_REFERENCE_FINE_CX_432_EFF` | `432` | `419,981` | `0` | `0,45602` | `0,70908` |

![Spor N56 830-stjerners sub-ms udvikling N23 til N56](../figures/fig5_n56_830star_subms_trajectory.png)

![Spor N56 Dual-Regime syntese mod N54 finkanal](../figures/fig6_n56_dual_regime_cx_exo_synthesis.png)

---

## 6. Næste skridt

1. **Spor N57 — `1.000`-stjerners sub-ms (`+170` nye stjerner → `< 0,20 %` sub-ms!):** Projektet er nu kun **`170` stjerner** fra en symmetrisk **`1.000` finkanal + `1.000` sub-ms** dobbelt milepæl (`k = 0`).
2. **Samlet Dual-Regime radio-SETI-artikel:** Vi har nu **`1.000` finkanal-stjerner (`0,19901 %`)** + **`830` sub-ms-stjerner (`0,23739 %`, `424` exo, `419` C+X)** uden én eneste uafklaret radiokandidat — et enestående rent publikationsgrundlag.

---

*Alle figurer (`6/6`, 300 DPI) er visuelt gennemgået (`results/VISUAL_REVIEW_N56.json`). Uafhængig ren-stdlib release-audit (`scripts/audit_n56_release.py`, `12/12 PASSED`) verificerer forseglede hashes, råmanifest, kalibrering, alle `11/11` Stage 3-domme, Beta-PPF for alle `20` kohorter, SHA-256-manifest, spejling, ZIP-arkiv, git-synk og non-rekursiv regression på `N55–N45` + `N37`.*
