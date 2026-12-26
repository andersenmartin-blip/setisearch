# Spor N66A — Sydhimlens Sub-Millisekund Gennembrud: `1.300` Sub-ms Stjerner (`265,75` Mia. Pixels), `422` Sydlige Stjerner (`< 0,50 %`), `1.011` Dual-Regime (`< 0,200 %`) & Sidste *Parkes* `_time.h5` (`LHS288_S`)

**Dato:** 26. december 2026 · **Kampagne:** `SPOR_N66A_1300SUBMS_422SOUTH_1000DUAL_SUB0P50PCT_RADIO` · **Datagrundlag:** 100 % radio (`Breakthrough Listen` *Parkes/Murriyang 64m* + *GBT 100m*), 100 % RAM-streamet (`0` `.h5`/`.fil` på disk) · **Politik:** `zero_forced_negatives: true`

---

## 1. Resumé i almindeligt sprog

I **Spor N66A** har vi rettet hele fokus mod **den sydlige himmelhalvkugle (`dec < 0°`)** i vores hurtige sub-millisekund-søgning (`349,525 µs` tidsopløsning, `375,0 MHz` båndbredde), som leder efter ultrakorte radioblink, dispergerede/anti-dispergerede pulser, digitale pakker og kodede pulstog, der ellers forsvinder i klassisk 18-sekunders radioanalyse.

Efter en live-gennemgang af hele *Parkes/Murriyang*-arkivet viste det sig, at `108` af de `109` komplette `_time.h5`-stjerner allerede var gennemgået i Spor N48 — kun én enkelt ultranær stjerne stod tilbage: **`LHS288_S` (`4,832 pc`, `dec = −61,2102°`)**. Den blev kombineret med **`99` sydlige (`dec < 0°`) *GBT 100m*-stjerner**, herunder `11` andre Dual-Regime-stjerner og `33` sydlige exoplanetværter (`36` bekræftede planeter).

Alle **`100/100` stjerner (`600` unikke skanninger, `+20,13 mia.` nye rå pixels)** blev hentet direkte i hukommelsen (`33,492 GiB` produktion + `6,626 GiB` Stage 3-forensik, nul diskfiler) under en prospektivt forseglet blindlås (`2026-12-26T08:41:32Z`). **Resultat: Alle `9/9` Stage 2-triggere er objektivt bevist jordisk eller satellitbaseret radioforstyrrelse (RFI) → `k = 0` uafklarede teknosignaturer.**

### Hovedmilepæle nået med Spor N66A (`k = 0`)
- **`1.300` Sub-ms stjerner (`15.240` kombinerede `1.300 × 1.200` skanninger, `265.751.101.440` kumulative rå pixels):** Jeffreys `f_95 = 0,15185 %` (`EFF`, `RAW = 0,14761 %`, `Uniform = 0,23660 %`).
- **`422` sydlige stjerner (`dec < 0°`) under `0,50 %`:** Jeffreys **`f_95 = 0,46619 %`** (`EFF`, `n_eff = 410,791`, `Uniform = 0,72485 %`) — en markant udvidelse fra `322` til `422` sydlige stjerner.
- **`1.011` Dual-Regime stjerner (`> 1.000`!):** `999 + 12 = 1.011` stjerner er nu undersøgt i **både** finkanal (`2,794 Hz`) og sub-millisekund (`349,525 µs`), med Jeffreys **`f_95 = 0,19589 %`** (`EFF`, `n_eff = 979,323`, `< 0,200 %`!).
- **Forenet all-sky Union (`1.489` unikke fysiske stjerner):** `1.011 Dual + 189 Fine-only + 289 Sub-ms-only = 1.489` (`+162` over *Price+2020*'s `1.327`), Jeffreys **`f_95 = 0,13302 %`** (`EFF`, `Uniform = 0,20729 %`).
- **Over `600` Sub-ms exoplanetværter:** `580 + 33 = 613` værter, Jeffreys **`f_95 = 0,32207 %`** (`EFF`; `Dual Exo 436`: `0,45348 %`).
- **Komplet udtømning af *Parkes* `_time.h5` (`109/109` komplette 6-skans-kadenser):** Sidste stjerne **`LHS288_S`** (`4,832 pc`, `0,00 %` RFI, `E_iso = 243,16 TJ`) gennemført uden triggere → *Parkes* `109`: Jeffreys **`f_95 = 1,78873 %`** (`EFF`).

---

## 2. Prospektiv blindlås, stikprøve & arkitektur

- **Forsegling før produktion:** `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` blev forseglet **`2026-12-26T08:41:32.738391+00:00`** med SHA-256-låse på alle 4 kernefiler (`n66a_100star_1300subms_422south_1000dual_manifest.json`: `591499c7d7271a4379366b59d68626cbdfb82712d25538ff9cb6bc82be0eb14a`). Analyse afsluttedes `2026-12-26T11:06:18.653362+00:00` (`8.677,19 s` = `2 t 24 m 38 s`), og Stage 3 afsluttedes `2026-12-26T11:51:43.308537+00:00`.
- **Stikprøve & nul overlap:**
  - `100/100` stjerner med eksakt **`dec < 0°`**: `dec ∈ [−61,2102°, −0,0316°]` (median `−7,2482°`).
  - Afstand (`100/100` kendte): `4,832–876,565 pc` (median `99,000 pc`). `1` ultranær `≤ 10 pc` stjerne (`LHS288_S`, `4,832 pc`).
  - Teleskoper & bånd: **`1` `PARKES_S`**, **`53` `GBT_L`**, **`27` `GBT_S`**, **`13` `GBT_X`**, **`6` `GBT_C`** (`19` `C+X`).
  - Fil-layout: `68` `SINGLE_SLICE_1024` + `32` `PER_NODE_PAIR_2X512` (`792` unikke HDF5-URL'er, `600` skanninger).
  - Stråle-uafhængighed: `min_sep = 657,5"` internt og `1.045,8"` til alle `1.200` tidligere Sub-ms-stjerner (`0` overlap).
  - `12` nye Dual-Regime stjerner: `LHS288_S`, `HIP18280`, `HIP49809`, `HIP64577`, `HIP49366`, `HIP64725`, `HIP66252`, `HIP66886`, `HIP8497`, `HIP97650`, `HIP85922`, `HIP38939`.
- **Datahygiejne:** `33,492 GiB` produktion + `6,626 GiB` Stage 3 strømmet direkte i RAM (`0` `.h5`/`.hdf5`/`.fil`/`.npy`/`.tmp`/`.pyc` på disk), komprimeret NPZ = `3,795 MB` (`<< 25 MB`).

---

## 3. `2.000`-forsøgs kalibrering & ærlig `NULL_NOISE_FPR`-redegørelse

Kalibreringen blev kørt på rigtige OFF-baggrundsskabeloner fra alle `5` bånd (`PARKES_S`, `GBT_L`, `GBT_S`, `GBT_C`, `GBT_X`) i `1.792,38 s`:

| Kanal / suite | Antal forsøg | Egen genkaldelse / FPR | Klassisk `18 s` |
| --- | ---: | ---: | ---: |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`97,25 %`** | `0,00 %` |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`98,25 %`** | `0,00 %` |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`98,25 %`** | `0,00 %` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`96,50 %`** | `0,00 %` |
| **Gennemsnitlig signalgenkaldelse** | **`1.600`** | **`97,562 %`** | **`0,00 %`** |
| `NULL_NOISE_FPR` | `400` | **`1,25 %` (`5/400`)** | `0,00 %` |

**Ærlig rodårsagsanalyse af `NULL_NOISE_FPR = 1,25 % (5/400)`:**
- `PARKES_S` (`LHS288_S OFF`, `RFI=0,00 %`): **`0/80` (`0,00 %`)**
- `GBT_S` (`TIC39414571 OFF`, `RFI=1,46 %`): **`0/80` (`0,00 %`)**
- `GBT_C` (`HIP26563 OFF`, `RFI=0,00 %`): **`0/80` (`0,00 %`)**
- `GBT_X` (`TIC317483660 OFF`, `RFI=0,00 %`): **`0/80` (`0,00 %`)**
- `P2`, `P3`, `P4`: **`0/400` (`0,00 %`)** på alle tre kanaler.
- Alle **`5/400`** falske null-markeringer opstod udelukkende i **`GBT_L` (`HIP49809 OFF`, `RFI=2,54 %`, `p1_off=28,101σ`)** på **`P1_PERIODIC_BEACON_FFT`** (`trial 1909`: `p1=7,54σ`; `trials 1964, 1969, 1974, 1994`: identisk `p1=7,11σ, p2=5,445σ, p3=5,011σ, classical=3,621σ`). Det skyldes ægte, vedvarende periodisk L-bånds-RFI i enkelt-skanningens baggrundsskabelon (uden ON/OFF-kadenceveto). Den prospektivt forseglede kode og resultater er bevaret **100 % urørt** for fuld videnskabelig gennemsigtighed.

---

## 4. RFI-belægning & følsomhed (`8,5σ` `E_iso`)

| Bånd | Stjerner | Median RFI (`[min, max]`) | Rene `≤ 80 %` | `E_iso` (`8,5σ`, TJ) median (`[min, max]`) |
| --- | ---: | ---: | ---: | ---: |
| `PARKES_S` | `1` | `0,00 %` (`[0,00, 0,00]`) | `1` | **`243,16 TJ`** (`LHS288_S`, `0,23211 Jy ms`) |
| `GBT_L` | `53` | `45,69 %` (`[2,33, 90,36]`) | `40` | `3.931,33 TJ` (`[639,58, 2.000.497,89]`) |
| `GBT_S` | `27` | `42,85 %` (`[1,47, 95,26]`) | `22` | `5.688,98 TJ` (`[1.094,21, 125.571,16]`) |
| `GBT_C` | `6` | `6,61 %` (`[0,00, 54,12]`) | `6` | `96.734,97 TJ` (`[1.275,60, 968.211,69]`) |
| `GBT_X` | `13` | `30,50 %` (`[0,00, 51,29]`) | `13` | `747.455,69 TJ` (`[11.994,40, 2.441.428,09]`) |
| **Total** | **`100`** | — | **`82`** | — |

---

## 5. Stage 3 rå HDF5-forensik (`S1–S7`): `9/9` triggere → `k = 0`

Alle `9` Stage 2-triggere (fordelt på `8` unikke stjerner) blev gennemtestet direkte på rå RAM-streamede HDF5-data (`6,626 GiB`). Alle `9/9` blev objektivt afvist som RFI (**`0` uafklarede teknosignaturer**):

| # | Stjerne | Bånd | Kanal | ON (`σ`) | OFF (`σ`) | Primær parameter | Bevisende søjle & evidens | Dom |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | `HIP64725` | `GBT_L` | `P1` | `21,132` | `17,077` | `f0=7,247 Hz` | `S4`: eksakt `f0=7,247 Hz` matchet på `11` stjerner `≥10°` væk (`max=42,66σ`) | `PROVEN_RFI_S4_CROSS_SKY_PEER` |
| 2 | `TIC189013224` | `GBT_L` | `P3` | `90,972` | `5,978` | `f=1873,7 MHz` | `S2`: `PCS/AWS/MSS 1675–2110 MHz` (`raw_pk=156,6σ, DM0=18,7σ, duty=0,27 %`) | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |
| 3 | `TIC145750719` | `GBT_X` | `P2` | `17,956` | `5,214` | `DM=+1084,99` | `S3`: `DM=0=8.078,8σ` (`3,45×` over `DM=1084,99`, `sym=0,962`) | `PROVEN_RFI_S3_ZERO_DM_COLLAPSE` |
| 4 | `TIC145750719` | `GBT_X` | `P3` | `25.101,566` | `5,403` | `f=3136,8 MHz` | `S6_R4`: `.0002.h5 OFF=733,78σ` (`3/3 ≥ 7σ`, `exOFF=62,38σ`, `ON=460,41σ`) | `PROVEN_RFI_S6_R4_0002_CARRIER` |
| 5 | `TIC98669309` | `GBT_L` | `P2` | `14,084` | `4,472` | `DM=+147,93` | `S2`: `PCS/AWS/MSS 1675–2110 MHz` @ `1747,6 MHz` (`raw_pk=57,4σ, DM0=93,1σ, duty=1,28 %`) | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |
| 6 | `HIP11759` | `GBT_L` | `P1` | `14,496` | `15,229` | `f0=7,247 Hz` | `S4`: eksakt `f0=7,247 Hz` matchet på `10` stjerner `≥10°` væk (`max=42,66σ`) | `PROVEN_RFI_S4_CROSS_SKY_PEER` |
| 7 | `HIP110750` | `GBT_S` | `P3` | `61,522` | `0,000` | `f=2407,5 MHz` | `S2`: `ISM/Wi-Fi 2400–2500 MHz` (`raw_pk=13Mσ, DM0=12,0σ, duty=21,07 %`) | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |
| 8 | `HIP18512` | `GBT_S` | `P3` | `236,829` | `0,000` | `f=2448,5 MHz` | `S2`: `ISM/Wi-Fi 2400–2500 MHz` (`raw_pk=131Mσ, DM0=23,2σ, duty=37,99 %`) | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |
| 9 | `HIP9724` | `GBT_S` | `P3` | `80,974` | `0,000` | `f=2436,8 MHz` | `S2`: `ISM/Wi-Fi 2400–2500 MHz` (`raw_pk=128Mσ, DM0=11,2σ, duty=25,27 %`) | `PROVEN_RFI_S2_KNOWN_RFI_BAND` |

Fordeling af objektive RFI-beviser: **`5` `S2_KNOWN_RFI_BAND`**, **`2` `S4_CROSS_SKY_PEER`**, **`1` `S3_ZERO_DM_COLLAPSE`** og **`1` `S6_R4_0002_CARRIER`**.

**Top-16 sub-tærskel-haler:** `#1 TIC145750719` (`25.101,566σ`, `P3`, afvist via `S6_R4`) samt `#2–#16` (`562,017–2.094,337σ`, alle `P3` `SUB_GATE_CLEAN_TAIL` med stærk `OFF`-veto: `11` i `Iridium 1624,69 MHz`, `2` i `Wi-Fi 2419–2443 MHz`, `1` i `PCS 1961,61 MHz`, `1` i `1718,44 MHz`, `1` i `7897,16 MHz`).

---

## 6. Bayesianske øvre grænser (`95 %` kredibilitetsinterval, `k = 0`)

| Kohorte | `n_raw` | `n_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Union All-Sky Unikke (`1.011 + 189 + 289`)** | **`1.489`** | **`1.442,682`** | `0` | **`0,13302 %`** | `0,20729 %` |
| **Sub-ms All-Sky `1.300` (`EFF`)** | **`1.300`** | **`1.263,635`** | `0` | **`0,15185 %`** | `0,23660 %` |
| Sub-ms All-Sky `1.300` (`RAW`) | `1.300` | `1.300,000` | `0` | `0,14761 %` | `0,23000 %` |
| Fin-Kanal All-Sky `1.200` (ref. `N64`) | `1.200` | `1.158,370` | `0` | `0,16564 %` | `0,25806 %` |
| **Dual-Regime `1.011` (`EFF`, `> 1.000`!)** | **`1.011`** | **`979,323`** | `0` | **`0,19589 %`** | `0,30512 %` |
| Dual-Regime `1.011` (`RAW`) | `1.011` | `1.011,000` | `0` | `0,18976 %` | `0,29558 %` |
| **Sydhimlen `dec < 0°` Sub-ms (`EFF`, `< 0,50 %`!)** | **`422`** | **`410,791`** | `0` | **`0,46619 %`** | `0,72485 %` |
| *Parkes* Syd Sub-ms `_time.h5` (fuldt udtømt) | `109` | `106,166` | `0` | `1,78873 %` | `2,75671 %` |
| *GBT* Sub-ms (`EFF`) | `1.191` | `1.157,470` | `0` | `0,16577 %` | `0,25826 %` |
| Sub-ms Exoplanetværter (`> 600`!) | `613` | `595,167` | `0` | `0,32207 %` | `0,50124 %` |
| Dual-Regime Exoplanetværter | `436` | `422,339` | `0` | `0,45348 %` | `0,70515 %` |
| *GBT* `C+X` Sub-ms | `558` | `543,343` | `0` | `0,35272 %` | `0,54883 %` |
| Rene `≤ 80 %` RFI Sub-ms | `1.164` | `1.131,948` | `0` | `0,16950 %` | `0,26407 %` |
| `GBT_L` / `GBT_S` / `GBT_C` / `GBT_X` | `321 / 312 / 270 / 308` | `311,5 / 302,7 / 262,9 / 300,0` | `0` | `0,61431 / 0,63206 / 0,72721 / 0,63766 %` | — |
| `N66A` isoleret (`100` sydlige stj., `EFF`) | `100` | `97,562` | `0` | `1,94453 %` | `2,99371 %` |

---

## 7. Figurer & næste skridt

Alle `6` 300-DPI figurer er visuelt gennemgået og godkendt (`VISUAL_REVIEW_N66A.json`, `all_passed: true`):
1. `fig01_n66a_1300subms_south_sky_and_bands.png` — All-sky Aitoff (`1.300`, `422` sydlige, `LHS288_S` gul stjerne) og båndfordeling.
2. `fig02_n66a_2000trial_benchmark_and_rfi.png` — `2.000`-forsøgs kalibrering (eksakte `.2f%` + `5/400 GBT L P1`), RFI-boksplot og `E_iso`-kurver.
3. `fig03_n66a_on_off_channel_diagnostics.png` — `P1–P4` ON-mod-OFF diagnostik for `100` sydlige stjerner.
4. `fig04_n66a_top16_and_forensic_vetting.png` — Log-skaleret Top-16 (`562–25.102σ`, `8,8σ` gate) + syntetisk `P2` kalibrerings-spektrogram.
5. `fig05_n66a_1300star_subms_and_422south_trajectory.png` — Sub-ms historisk kurve (`N23 → N66A`, `0,15185 %`) og kohortesammenligning.
6. `fig06_n66a_1000plus_dual_and_union_synthesis.png` — `1.300 × 1.200` syntese og Union-partition (`1.011 + 189 + 289 = 1.489` mod *Price+2020* `1.327`).

**Næste naturlige skridt:**
- **Spor N66B (Publikationspakke v3):** Samle hele `1.300 × 1.200` Dual-Regime / `1.489` Union / `1.011` Dual-Regime (`< 0,200 %`) / `422` Syd (`< 0,50 %`) Radio-SETI-programmet i en opdateret `v3` preprint PDF, LaTeX, arXiv-bundt og AAS/VizieR-kataloger.
- **Spor N67 (Udvidelse mod `1.400` Fin-kanal / `1.500+` Union):** Enten løfte `Fin-kanal` fra `1.200 → 1.300+` (og Dual-Regime mod `1.100+`) eller dybdeundersøge *Parkes* `blpd11` 13-beam multibeam `.stokesI.8b.fil` (`292,57 µs`).
