# Spor N65 — Eksakt `1.200 × 1.200` Dual-Regime Symmetri (`14.640` Scans, `245,62` Mia. Pixels), `999` Dual-Regime (`< 0,200 %` EFF) og `11/11` Nordlige `≤ 10 pc` Sub-Millisekund Radio-SETI

- **Kampagne-ID:** `SPOR_N65_1200X1200_SYM_999DUAL_SUB0P20PCT_10PC_SUBMS_RADIO`
- **Dato:** 25. december 2026
- **Status:** **GENNEMFØRT — `k = 0` (`external_contacts = 0`), `15/15` Stage 2-triggere objektivt bevist som jordbunden/satellitbaseret RFI (`S1–S7`)**
- **Design:** `100 % radio-only`, `100 % RAM-streamet` (`0` `.h5`/`.fil`-filer på disk), prospektivt blindlåst (`METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json` forseglet `2026-12-25T15:45:06.349752+00:00` **før** produktionskørsel afsluttet `17:03:19.744370+00:00`), `zero_forced_negatives: true`.

---

## 1. Hovedresultater og historiske milepæle

Spor N65 tilføjer **`100` stråle-uafhængige, dual-regime nordlige *GBT 100 m* sub-millisekund-kadenser** (`63 GBT_S` + `37 GBT_L`, `dt = 349,525 µs`, `375,0 MHz`, `600` unikke `.0001.h5`/`.gpuspec.8.0001.h5` URL'er) valgt blandt de tidligere `FINE_ONLY`-stjerner. Det lukker alle **`11/11` nordlige `≤ 10 pc`-nabostjerner** (inkl. `GJ820B` / `61 Cygni B` på `3,50 pc` med streng egen `Gj820b`-kadence, `GJ473AB`, `GJ873` / `EV Lac`, `GJ702A` / `70 Oph`, `GJ768` / `Altair`) samt **`HIP44722`** (`14,51 pc`) i begge radio-regimer.

| Milepæl / Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (`EFF`) | Jeffreys `f_95` (`RAW`) | Uniform `f_95` (`EFF`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Union All-Sky Unikke Stjerner** | `1.401` | `1.356,894` | `0` | **`0,14143 %`** | — | `0,22037 %` |
| **Sub-ms All-Sky (`1.200`, `245,62` mia. px)** | `1.200` | `1.166,073` | `0` | **`0,16455 %`** | `0,15990 %` | `0,25636 %` |
| *Fine-Channel Reference (N64)* | `1.200` | `1.158,370` | `0` | `0,16564 %` | `0,15990 %` | `0,25806 %` |
| **Dual-Regime (`999` = `71,3 %` af Union)** | **`999`** | **`967,549`** | **`0`** | **`0,19827 %`** (`< 0,200 %`!) | `0,19203 %` | `0,30882 %` |
| Nord GBT Sub-ms (`1.092`) | `1.092` | `1.060,884` | `0` | `0,18084 %` | — | `0,28172 %` |
| Clean Sub-ms `RFI ≤ 80 %` (`1.082`) | `1.082` | `1.051,947` | `0` | `0,18238 %` | — | `0,28411 %` |
| Syd Parkes Sub-ms (`108`) | `108` | `105,190` | `0` | `1,80513 %` | — | `2,78168 %` |
| *Syd Parkes Fine Reference (N61)* | `211` | `204,728` | `0` | `0,93266 %` | — | `1,44561 %` |
| Sub-ms `GBT X` (`275` unikke / `295` kad.) | `295` | `287,321` | `0` | `0,66569 %` | — | `1,03365 %` |
| Sub-ms `GBT S` (`285`) | `285` | `276,333` | `0` | `0,69204 %` | — | `1,07438 %` |
| Sub-ms `GBT L` (`268`) | `268` | `259,744` | `0` | `0,73604 %` | — | `1,14234 %` |
| Sub-ms `GBT C` (`264`) | `264` | `257,059` | `0` | `0,74369 %` | — | `1,15416 %` |
| Sub-ms `C+X` (`539`) | `539` | `524,806` | `0` | `0,36515 %` | — | `0,56812 %` |
| Sub-ms Exoplanetværter (`580`) | `580` | `562,972` | `0` | `0,34044 %` | — | `0,52978 %` |
| Dual-Regime Exoplanetværter (`436`) | `436` | `422,274` | `0` | `0,45355 %` | — | `0,70525 %` |
| *Fine Exoplanetværter Reference (N64)* | `449` | `435,901` | `0` | `0,43941 %` | — | `0,68333 %` |
| N65 alene (`100` dual-regime stjerner) | `100` | `96,875` | `0` | `1,95814 %` | `1,89769 %` | `3,01441 %` |
| **N65 Nord `≤ 10 pc` (`11/11` i Dual)** | **`11`** | **`10,656`** | **`0`** | **`16,13883 %`** | — | `22,66368 %` |

**Eksakt symmetrisk Union-partition:**
`999 Dual-Regime + 201 Fine-only + 201 Sub-ms-only = 1.401 unikke fysiske stjerner` (`+74` over *Price et al. 2020*'s `1.327`), med eksakt `1.200 × 1.200` regimesymmetri og **`14.640` totale scans** (`7.320` Fine + `7.320` Sub-ms).

---

## 2. Datagrundlag, RAM-streaming og følsomhed

- **Manifest (`n65_100star_1200subms_999dual_10pc_manifest.json`):** `100` stjerner (`TIER1_LE10PC = 11`, `TIER3_CXS = 53`, `TIER4_LBAND = 36`; `GBT_L = 37`, `GBT_S = 63`), `600` unikke URL'er (`538,169 GiB` rå HDF5-volumen).
- **Stråle-uafhængighed:** mindste vinkelafstand til alle `1.100` tidligere sub-ms-stjerner er **`707,22"`**; indbyrdes i N65 **`2.214,20"`** (langt over `300"` kravet).
- **RAM-streaming & lagerhygiejne:** `15,163 GiB` analyseret + `7,688 GiB` (`8.254.566.301 B`) Stage 3-forensik streamet direkte i RAM (`0` `.h5`/`.hdf5`/`.fil` gemt på disk). `N65_CALIBRATION_AND_SUMMARY.npz` fylder kun **`3,074 MB`**.
- **Kumulative sub-ms pixels:** `+20.132.659.200` nye → **`245.618.442.240`** kumulative rå pixels.
- **Afstand & isotrop pulsenergi (`8,5σ E_iso`):**
  - Samlet (`N = 100`): afstand `3,50–49,10 pc` (median `18,10 pc`); `E_iso` `31,84–6.277,23 TJ` (median `853,32 TJ`).
  - `GBT_L` (`n = 37`): afstand `3,50–20,05 pc` (med. `17,45 pc`); `E_iso` `31,84–1.047,06 TJ` (med. `792,77 TJ`).
  - `GBT_S` (`n = 63`): afstand `4,39–49,10 pc` (med. `18,82 pc`); `E_iso` `50,18–6.277,23 TJ` (med. `921,92 TJ`).
- **RFI-belægning (`mean_rfi_pct`):** samlet median `55,99 %` (gennemsnit `52,42 %`, `0,13–99,41 %`), **`81/100` stjerner `≤ 80 %` RFI**, `19/100` `> 80 %` (`GBT_L`: `33` rene / `4` `>80 %`, med. `65,59 %`; `GBT_S`: `48` rene / `15` `>80 %`, med. `38,69 %`).

### De `11/11` nordlige `≤ 10 pc`-stjerner samt `HIP44722` (nu alle i Dual-Regime)

| Stjerne | Bånd | Afstand (`pc`) | Middel RFI | `E_iso (8,5σ)` | Stage 2-triggere | Stage 3-dom |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `GJ820B` *(61 Cyg B)* | `GBT_L` | `3,50` | `59,26 %` | `31,84 TJ` | `0` | Ren (`k=0`) |
| `GJ473AB` | `GBT_S` | `4,39` | `26,61 %` | `50,18 TJ` | `0` | Ren (`k=0`) |
| `GJ873` *(EV Lac)* | `GBT_S` | `5,05` | `19,79 %` | `66,44 TJ` | `0` | Ren (`k=0`) |
| `GJ702A` *(70 Oph)* | `GBT_S` | `5,11` | `76,42 %` | `68,09 TJ` | `1` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |
| `GJ768` *(Altair)* | `GBT_S` | `5,13` | `17,50 %` | `68,52 TJ` | `0` | Ren (`k=0`) |
| `HIP1242` | `GBT_S` | `6,00` | `77,88 %` | `93,73 TJ` | `0` | Ren (`k=0`) |
| `HIP82817` | `GBT_S` | `6,20` | `96,68 %` | `99,93 TJ` | `1` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |
| `HIP53767` | `GBT_S` | `6,75` | `21,22 %` | `118,54 TJ` | `0` | Ren (`k=0`) |
| `HIP53020` | `GBT_S` | `6,97` | `51,38 %` | `126,36 TJ` | `1` | `PROVEN_RFI_S5_R1_FULLSCAN_OFF` |
| `HIP83945` | `GBT_S` | `7,60` | `29,28 %` | `150,33 TJ` | `0` | Ren (`k=0`) |
| `HIP12781` | `GBT_S` | `7,68` | `53,06 %` | `153,60 TJ` | `0` | Ren (`k=0`) |
| `HIP44722` *(N39/N41-mål)* | `GBT_S` | `14,51` | `99,20 %` | `548,05 TJ` | `0` | Ren (`k=0`) |

---

## 3. `2.000`-forsøgs benchmark-kalibrering

Udført på rigtige støjskabeloner (`HIP76315` `GBT_L`, `RFI=0,10 %`; `HIP95853` `GBT_S`, `RFI=9,28 %`; RNG-seed `2026122565`, `1.884,04 s`):

| Signalfamilie | Forsøg | Own Recall | Any Recall | Klassisk `18 s` | Jeffreys `f_95` (N65 `100` stj.) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`97,50 %`** | `97,50 %` | `0,00 %` | `1,94575 %` |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`97,00 %`** | `97,00 %` | `0,00 %` | `1,95565 %` |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`99,25 %`** | `99,25 %` | `0,00 %` | `1,91186 %` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`93,75 %`** | `93,75 %` | `0,00 %` | `2,02258 %` |
| `NULL_NOISE_FPR` | `400` | **`0,00 %` (`0/400`)** | — | `0,00 %` | — |
| **Samlet middelsignal-recall** | **`2.000`** | **`96,875 %`** | — | **`0,00 %`** | **`1,95814 %`** |

---

## 4. Stage 3 forensisk vetting (`15/15` triggere → `k = 0`)

Alle **`15` Stage 2-triggere** (`14` unikke stjerner; `HIP34115` havde `2`) + **`16/16` sub-tærskel-haler** blev objektivt testet med søjlerne `S1–S7` (`zero_forced_negatives: true`). Samtlige `15/15` blev entydigt bevist som RFI:
- `PROVEN_RFI_S2_KNOWN_RFI_BAND`: **`10`**
- `PROVEN_RFI_S5_R1_FULLSCAN_OFF`: **`2`**
- `PROVEN_RFI_S6_R4_0002_CARRIER`: **`2`**
- `PROVEN_RFI_S3_ZERO_DM_COLLAPSE`: **`1`**

| Stjerne | Bånd | Kanal | ON | OFF | Parametre | Søjler & Objektiv Dom | Evidens |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| `GJ702A` | `GBT_S` | `P3` | `11,643` | `0,000` | `2255,9 MHz, wt=64` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `SPACE_OPS 2180–2290 MHz`, `raw_pk=4e6σ`, `DM0=20,9σ`, `duty=35,40 %` |
| `HIP82817` | `GBT_S` | `P2` | `13,807` | `4,637` | `DM=-527,30, W=8` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `SPACE_OPS 2180–2290 MHz` (`2198,2 MHz`), `raw_pk=9e6σ`, `DM0=14,9σ`, `duty=32,25 %` |
| `HIP53020` | `GBT_S` | `P1` | `16,867` | `8,291` | `f0=343,745 Hz, H=2` | **`PROVEN_RFI_S5_R1_FULLSCAN_OFF`** | `2/3 OFF >=7σ` i `4/15` vinduer (`OFF=15,31σ`, `ON=21,71σ`) + `S7_R5` `SPACE_OPS` |
| `HIP112909` | `GBT_S` | `P1` | `7,353` | `7,248` | `f0=62,515 Hz, H=8` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `SPACE_OPS` (`2185,4 MHz`, `raw_pk=4e6σ`) + `S4`: `12` peers `≥10°` (`16,83σ`) |
| `HIP66147` | `GBT_S` | `P3` | `9,164` | `5,752` | `2179,7 MHz, wf=11,72` | **`PROVEN_RFI_S6_R4_0002_CARRIER`** | `.0002.h5 OFF=26.590,36σ` (`3/3 >=7σ`, `ON=34.998,74σ`) + `S7_R5 raw_off=2e6σ` |
| `HIP910` | `GBT_S` | `P3` | `49,164` | `0,000` | `2179,7 MHz, wf=5,86` | **`PROVEN_RFI_S5_R1_FULLSCAN_OFF`** | `2/3 OFF >=7σ` i `6/15` vinduer (`OFF=44,30σ`, `ON=49,16σ`) + `S7_R5 raw_off=6e6σ` |
| `HIP36439` | `GBT_S` | `P2` | `9,521` | `5,472` | `DM=+19,17, W=4` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `PCS/AWS/MSS` (`2067,5 MHz`, `1,4e7σ`) + `S3 DM0=54,2σ` (`2,94×`, `sym=0,897`) |
| `HIP94376` | `GBT_S` | `P3` | `10,202` | `5,470` | `2273,5 MHz, wf=5,86` | **`PROVEN_RFI_S6_R4_0002_CARRIER`** | `.0002.h5 OFF=18.386,40σ` (`3/3 >=7σ`, `exOFF=46,19σ`) + `S7_R5 raw_off=1e6σ` |
| `HIP23296` | `GBT_S` | `P1` | `74,069` | `-2,667` | `f0=31,258 Hz, DM=0` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `SPACE_OPS` (`2200,0 MHz`, `2e6σ`) + `S4`: `21` peers `≥10°` (`106,23σ`) |
| `HIP85235` | `GBT_L` | `P1` | `8,482` | `8,278` | `f0=9,342 Hz, DM=15,18` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `ARSR_RADAR 1300–1400 MHz` (`1374,0 MHz`, `1,84e8σ`) + `S4`: `4` peers (`20,28σ`) |
| `HIP34115` | `GBT_L` | `P2` | `13,545` | `4,881` | `DM=-17,71, W=8` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `ARSR_RADAR` (`1307,4 MHz`, `1,24e8σ`) + `S3 DM0=28,3σ` (`2,60×`, `OFF=38,9σ`) |
| `HIP34115` | `GBT_L` | `P3` | `39,405` | `6,152` | `1370,9 MHz, wf=5,86` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `ARSR_RADAR 1300–1400 MHz` (`1,24e8σ`, `DM0=102,4σ`, `duty=0,62 %`) |
| `HIP105932` | `GBT_L` | `P3` | `46,139` | `0,000` | `1540,8 MHz, wf=5,86` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `INMARSAT_MSS 1525–1559 MHz` (`8,1e7σ`, `DM0=8,6σ`, `duty=0,57 %`) |
| `HIP73457` | `GBT_L` | `P2` | `12,047` | `5,705` | `DM=-15,18, W=16` | **`PROVEN_RFI_S2_KNOWN_RFI_BAND`** | `INMARSAT_MSS` (`1545,4 MHz`) + `S3 DM0=50,9σ` (`4,81×`, `sym=0,975`) |
| `HIP86141` | `GBT_L` | `P2` | `12,659` | `5,146` | `DM=-10,12, W=2` | **`PROVEN_RFI_S3_ZERO_DM_COLLAPSE`** | `DM0=526,7σ` (`3,94×` vs `DM=-10,12`, `sym=0,927`, `OFF_DM0=15,5σ`) |

---

## 5. Figurer og visuel kvalitetskontrol (`6/6` @ 300 DPI)

Alle `6` 300-DPI PNG-figurer er individuelt visuelt gennemgået og godkendt (`VISUAL_REVIEW_N65.json`, `all_passed: true`):
1. `fig01_n65_1200subms_allsky_and_10pc_bands.png` — All-sky `1.200`-stjerners kort (inkl. `11/11` `≤ 10 pc` stjerner) og båndfordeling (`268 + 285 + 264 + 275 + 108 = 1.200`).
2. `fig02_n65_2000trial_benchmark_and_rfi.png` — `2.000`-forsøgs benchmark, båndvis RFI-belægning og `E_iso`-følsomhedskurver.
3. `fig03_n65_on_off_channel_diagnostics.png` — `P1–P4` `ON` vs. `OFF` spredningsdiagrammer med låste tærskler.
4. `fig04_n65_top16_and_forensic_vetting.png` — Top-16 haler (`15` triggere, `0` uafklarede) og syntetisk `P2` kalibrerings-spektrogram.
5. `fig05_n65_1200star_subms_and_245b_trajectory.png` — Kumulativ `N23 → N65` sub-ms kurve (`245,62` mia. px, `0,16455 %`) og kohortesammenligning.
6. `fig06_n65_exact_1200x1200_999dual_synthesis.png` — Eksakt `1.200 × 1.200` syntese (`999 + 201 + 201 = 1.401`) mod *Price et al. 2020* (`1.327`).

---

## 6. Næste naturlige skridt

1. **Spor N66A — Sydhimmel Sub-ms (`Parkes_S _time.h5`):** udvid Syd-Parkes sub-ms fra `108` mod `200+` stjerner for at presse den sydlige sub-ms grænse fra `1,805 %` ned mod `< 1,00 %` (bemærk: `PKSUWL` har kun fine-kanal `.000.fil`, så sydlige sub-ms bruger urørte `Parkes_S _time.h5`).
2. **Spor N66B — v3 Publikation (`1.200 × 1.200`, `999` Dual-Regime `< 0,200 %`):** opdatér `N63 v2`-artiklen og katalogpakken med `N64 + N65` (`14.640` scans, `245,62` mia. px, `11/11` nordlige `≤ 10 pc` i Dual-Regime).
