# Spor N51: `610`-Stjerners (`126,84` Mia. Pixels) All-Sky Sub-Millisekund GBT C/X (`4–11 GHz`) & Sub-`0,70 %` Exoplanet Radio-SETI

**Dato (UTC):** 2026-12-13 · **Kampagne-ID:** `SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RADIO_SETI` · **Protokol:** `100 %` Radio, `100 %` RAM-streaming (`OrderedDict LRU-1024`), `zero_forced_negatives: true`

---

## 1. Hovedresultater & Historiske Milepæle

Spor N51 udvider Projektets all-sky sub-millisekund (`dt = 349,525 µs`, `BW = 375,0 MHz`, `32.768 × 1.024` `.0001.h5`) radio-SETI-census med **`+110` urørte, stråle-uafhængige GBT `100 m` C/X-bånds stjerner** (`56 GBT_C` + `54 GBT_X`, `660` ABACAD-scanninger, `22.145.925.120` nye rå pixels), hvilket bringer det kumulative sub-ms-katalog op på **`610` stjerner**, **`3.780` scanninger** og **`126.835.752.960` (`126,84` mia.) rå tidsfrekvenspixels**.

1. **Sub-`0,70 %` All-Sky Sub-ms Exoplanetværter (`296` værter, `k_exo = 0`):** Med `+55` nye bekræftede exoplanetværter vokser sub-ms exoplanet-kohorten fra `241` til **`296` værter** (`n_eff = 287,950`), og samtlige `55/55` nye værter afsluttes med `0` uafklarede kandidater (`k_exo = 0`). Den eksakte Jeffreys `95 %` øvre grænse falder fra `0,81487 %` (Spor N49) til **`0,66424 %`** (`1,03141 %` Uniform) — nu **under `0,70 %`** i sub-ms parallelt med finkanal-eksplanetgrænsen i Spor N50 (`254` værter, `0,77603 %`).
2. **All-Sky `610`-Stjerners Sub-ms Census (`126,84` Mia. Pixels, `k = 2`):** Under streng prospektiv `zero_forced_negatives: true`-praksis falder **8/10** Stage 2-triggere entydigt på objektiv RFI-forensik (`5` via kendte satellit-/radarbånd `S2` og `3` via `S5_R1` 5-vindues OFF-persistens), mens **`2` ikke-exoplanetstjerner (`HIP 106400` i `GBT_X` og `HIP 84862` i `GBT_C`) ærligt bevares som `UNRESOLVED_ETI_CANDIDATE` (`k = 2`)** til seks-søjlers dybdeforfølgelse i Spor N52. Dermed bliver den blindlåste `610`-stjerners Jeffreys `95 %` øvre grænse **`0,92966 %` EFF** (`0,90442 %` rå; `n_eff = 593,385`), og `575` rene RFI `<= 80 %`-stjerner når **`0,98612 %` (`< 1,00 %`)**.
3. **Sub-ms Højfrekvent GBT C+X (`89 -> 199` Stjerner) & Dual-Regime Overlap (`77` Stjerner):** Spor N51 mere end fordobler den højfrekvente `4–11 GHz` sub-ms-stikprøve (`100 %` GBT C+X: `89 -> 199` stjerner, `n_eff = 193,583`, `f95 = 2,82973 %` ved `k = 2`) og forener **`77`** direkte *Dual-Regime*-mål (`43 GBT_C + 34 GBT_X`), der nu er gennemgået i både fin frekvensopløsning (`2,794 Hz`, `.0000.h5` i `N22–N50`) og sub-ms tidsdomæne (`349,525 µs`, `.0001.h5` i `N51`).

| Kohorte / Milepæl (N51 Forensisk Syntese) | `n_raw` | `n_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `N51_ALL_110_RAW` (kun N51 rå) | 110 | 110,000 | 2 | `4,94061 %` | `5,56312 %` |
| `N51_ALL_110_EFF` (kun N51 kalibreret) | 110 | 106,907 | 2 | `5,08086 %` | `5,71942 %` |
| `N51_EXO_EFF` (kun N51 exoplaneter) | 55 | 53,453 | **0** | **`3,51326 %`** | `5,35287 %` |
| `N51_CBAND_EFF` (`GBT_C`) | 56 | 54,425 | 1 | `6,95880 %` | `8,27532 %` |
| `N51_XBAND_EFF` (`GBT_X`) | 54 | 52,482 | 1 | `7,20823 %` | `8,56560 %` |
| `N51_DUAL_REGIME_EFF` (`77` Dual-Regime mål) | 77 | 74,835 | 2 | `7,19993 %` | `8,06994 %` |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF` (`296` værter)** | **296** | **287,950** | **0** | **`0,66424 %`** | **`1,03141 %`** |
| **`COMBINED_ALLSKY_SUBMS_610STAR_EFF` (`N23–N51`)** | **610** | **593,385** | **2** | **`0,92966 %`** | **`1,05539 %`** |
| `COMBINED_ALLSKY_SUBMS_610STAR_RAW` (`N23–N51`) | 610 | 610,000 | 2 | `0,90442 %` | `1,02679 %` |
| `COMBINED_CLEAN_RFI_LE80_EFF` (`<=80 %` RFI) | 575 | 559,294 | 2 | `0,98612 %` | `1,11936 %` |
| `COMBINED_NORTH_GBT_502_EFF` (Nord GBT) | 502 | 488,196 | 2 | `1,12914 %` | `1,28133 %` |
| `COMBINED_SOUTH_PARKES_108_EFF` (Syd Parkes, udtømt) | 108 | 105,190 | 0 | `1,80513 %` | `2,78168 %` |
| `COMBINED_CXBAND_SUBMS_199_EFF` (`4–11 GHz` C+X) | 199 | 193,583 | 2 | `2,82973 %` | `3,20000 %` |
| *Reference (`N50` Fin-Kanal All-Sky, `k=0`)* | 800 | 769,433 | 0 | `0,24924 %` | `0,38808 %` |
| *Reference (`N50` Fin-Kanal Exo, `k=0`)* | 254 | 246,295 | 0 | `0,77603 %` | `1,20409 %` |
| *Reference (`N50` Fin-Kanal C+X, `k=0`)* | 232 | 225,480 | 0 | `0,84728 %` | `1,31402 %` |

---

## 2. Stikprøvevalg, Prospektiv Lås & RAM-Streaming

* **Urørthed & Stråle-Uafhængighed (Stage 0):** Samtlige `110` stjerner (`660` `.0001.h5` `PER_NODE_PAIR_2X512`-kadenser, `1.665,97 GiB` ekstern datamængde) blev verificeret live mod alle `500` tidligere sub-ms-stjerner (`518` unikke koordinatsæt i `N23, N27, N29, N32, N33, N35, N37, N45, N48`) med `0` duplikerede URL'er, indbyrdes mindsteafstand **`2.303,07"`** (`> 300"`) og mindsteafstand til tidligere sub-ms-mål på **`468,94"`** (`> 300"`). `Stage 0` afsluttedes på `1.939,81 s`.
* **Kryptografisk Blindlås:** Efter godkendt `4`-stjerners dry-run (`98,75 %` mini-recall, `0,00 %` Null FPR) blev samtlige midlertidige filer ryddet, og [`METHOD_LOCK.json`](../METHOD_LOCK.json) + [`IMPLEMENTATION_LOCK.json`](../IMPLEMENTATION_LOCK.json) blev forseglet med SHA-256 hashes kl. **`2026-12-13T04:23:49.939442+00:00`** (godt før produktionsafslutningen **`2026-12-13T07:23:32.275903+00:00`**).
* **100 % RAM-Streaming:** Pipelinen (`KeepAliveRangeFile` med `OrderedDict LRU-1024` og `block_sz = 524.288`) strømmede **`81,899 GiB`** direkte i RAM over `10.775,38 s` (`110/110` stjerner, `0` fejl, `0` lokale HDF5-filer på disk).

---

## 3. `2.000`-Forsøgs Multibånds Kalibrering (`GBT_C` + `GBT_X`)

Kalibreringen blev udført direkte på ægte `0,00 %`-RFI OFF-skanninger (`HIP 70497` `GBT_C` og `TIC 301235044` `GBT_X`, `400` forsøg pr. klasse = `2.000` forsøg, `seed = 2026121351`):

| Detektorkanal | `P1–P4` Egen Recall (%) | Vilkårlig Kanal (%) | Klassisk `18 s` (%) | Falsk Positiv Rate |
| --- | ---: | ---: | ---: | --- |
| `P1_PERIODIC_BEACON_FFT` (`0,5–1.000 Hz`) | **`96,25 %`** | `96,25 %` | `0,00 %` | — |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | **`97,25 %`** | `97,25 %` | `0,00 %` | — |
| `P3_SUBBAND_DIGITAL_PACKET` | **`99,50 %`** | `99,50 %` | `0,00 %` | — |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | **`95,75 %`** | `95,75 %` | `0,00 %` | — |
| `NULL_NOISE_FPR` (`400` ægte OFF-forsøg) | — | — | `0,00 %` | **`0,00 % (0/400)`** |
| **Samlet Middelvægtet Recall** | **`97,188 %`** | — | **`0,00 %`** | **`0,00 %`** |

---

## 4. Stage 3 Forensik (`S1–S4` + `S5_R1` 5-Vindues Kontrol)

Stage 3 strømmede yderligere **`89.716.098.852 B` (`83,56 GiB`)** rå HDF5-data direkte fra fjernarkiver for de **`10` Stage 2-triggere (`7` stjerner)** under streng `zero_forced_negatives: true`:

* **5 triggere bevist som `PROVEN_RFI_S2_KNOWN_RFI_BAND`:**
  * `HIP 54426` (`GBT_X`, `P2`, `P3`, `P4`): Alle tre triggere falder i kendte Ku-/X-bånds FSS/BSS og faste satellit-downlink bånd (`11.647,2–11.950,2 MHz`, `DM0 = 13,9σ`).
  * `HIP 4454` (`GBT_C`, `P3 = 9,036σ`) & `HIP 63503` (`GBT_C`, `P3 = 181,841σ`): Begge ligger i X-bånds Earth Exploration Satellite-allokationen `8.025–8.400 MHz` (`8.178,4` og `8.155,0 MHz`) med enorme rå puls-spidser (`raw_pk = 426,4σ` / `1.265,2σ`, `DM0 = 15,1σ` / `43,1σ`).
* **3 triggere bevist som `PROVEN_RFI_S5_R1_FULLSCAN_OFF` (5-vindues scanning `t0 = 0..240 s`):**
  * `TIC 91051152` (`GBT_X`, `P3 = 10,528σ` ved `11.647,2 MHz`): Stærk OFF-persistens i `2/3` OFF-scanninger med **`max_OFF = 94,29σ`** (mod `max_ON = 10,53σ`).
  * `HIP 89348` (`GBT_X`, `P2 = 11,775σ` & `P3 = 30,132σ` ved `11.670,6 MHz`): I `S5_R1` optræder signalerne i OFF-scanninger op til henholdsvis **`max_OFF = 13,83σ`** (`2/3` OFF `>= 7σ`, `3/15` vinduer) og **`max_OFF = 16,34σ`** (`ON/OFF = 1,84 <= 2,0`).
* **2 ærligt bevarede `UNRESOLVED_ETI_CANDIDATE` (`k = 2`, videreføres til Spor N52):**
  * **`HIP 106400`** (`GBT_X`, `P2_DISPERSED_ANTIDISPERSED_PULSE`, `ON = 12,067σ` vs. `OFF = 5,243σ`, `DM = -24.073,47 pc cm^-3`, `W = 16`, `t = 1,628 s`): Overlevede alle 5 søjler `{S1–S5_R1}`.
  * **`HIP 84862`** (`GBT_C`, `P2_DISPERSED_ANTIDISPERSED_PULSE`, `ON = 7,816σ` vs. `OFF = 5,330σ`, `DM = -956,48 pc cm^-3`, `W = 8`, `t = 4,605 s`): Overlevede alle 5 søjler `{S1–S5_R1}`.

Se den fulde tekniske dokumentation i [`METHODS_AND_REPRODUCIBILITY_N51.md`](METHODS_AND_REPRODUCIBILITY_N51.md), [`STAGE3_FORENSIC_DOSSIER_N51.md`](STAGE3_FORENSIC_DOSSIER_N51.md) og [`DUAL_REGIME_610SUBMS_800FINE_SYNTHESIS_N51.md`](DUAL_REGIME_610SUBMS_800FINE_SYNTHESIS_N51.md), samt de 6 visuelt inspicerede figurer i [`../figures/`](../figures/).

---

## 5. Vejen Videre (Spor N52)

De to ærligt uafklarede `P2`-kandidater fra Spor N51 (**`HIP 106400`** og **`HIP 84862`**) er oplagte mål for **Spor N52**: en prospektiv seks-søjlers (`R1–R6`, BLC1/N49-grad) dybdeforensik med fuld 15-DM bowtie & Eatough zero-DM inversion (`R2`), samme-sessions- & himmel-peers (`R3`), `.0002.h5` mellemopløsningskontrol (`R4`), og rå `366 kHz` spektralkantanalyse (`R5`). Hvis begge enten opklares som RFI eller karakteriseres dybere, vil en fuld lukning (`k = 0`) sænke `610`-stjerners all-sky sub-ms `f_95` til **`0,323 %` (`< 0,33 %`)** og `199`-stjerners sub-ms C+X til **`0,989 %` (`< 1,00 %`)**.
