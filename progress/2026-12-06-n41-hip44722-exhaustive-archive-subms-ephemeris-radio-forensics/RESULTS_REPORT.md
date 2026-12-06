# Spor N41: Dybdegående Arkiv-, Sessions-, Sub-Millisekund- (`349,5 µs`), 2D Matched-Filter & JPL Horizons Rumfartøjs-Forensik af `HIP44722` (`2293,5640373 MHz`)

**Dato:** 2026-12-06 · **Kampagne:** `SPOR_N41_HIP44722_EXHAUSTIVE_ARCHIVE_FULLSESSION_SUBMS_EPHEMERIS_FORENSICS` · **Prospektiv blind-lås:** `2026-12-06T14:41:32.138691+00:00` (`zero_forced_negatives: true`, `radio_only: true`)

---

## 1. Formål og hovedresultat i korte træk

Efter Spor N40 stod kun **én** af de oprindelige 500 all-sky `L+S+C+X` radiokandidater tilbage som ærligt uafklaret: **`HIP44722`** (`2293,5640373 MHz`, `GBT_S`, `14,51 pc`, `MJD 57660,6386 = 2016-09-29 15:19:35 UTC`). I Spor N41 har vi udsat `HIP44722` for enhver uafhængig radio-test, som kan udtrækkes af det eksisterende Berkeley Open Data-arkiv samt NASA JPL Horizons-efemerider — strengt i RAM (`19,08 GB` / `19.082.133.591` bytes strømmet, nul `.h5`/`.npy`-diskfiler) under en forseglet blind-lås:

- **Endelig dom (`zero_forced_negatives: true`):** **`HIP44722` $\rightarrow$ `UNRESOLVED_ETI_CANDIDATE` (`k = 1` tilbage)** (`0/5` låste eksklusionsregler `H1–H5` udløst).
- **Opdateret `500`-stjerners All-Sky `L+S+C+X` prævalensgrænse (`n_eff = 480,62`, `k = 1`):** **Jeffreys $f_{95} = \mathbf{0,81011\,\%}$** (Uniform `0,98116 %`; rå `n = 500`: Jeffreys `0,77882 %`); Syd Parkes `100` (`k = 0`): **`1,95990 %`**; Nord GBT `400` (`k = 1`): **`1,01348 %`**; `60.096` blokke (`k = 1`): **`0,00673 %`**.
- **Kalibrering (`H6`, `1.000` forsøg på rigtige `HIP44722`-støjtæpper):**
  - Signalgenkaldelse (`ON_ONLY_SKY_G4`): **`94,80 %`** (`>= 90,0 %` **BESTÅET**)
  - Falsk udelukkelses-rate: **`0,00 %` (`0/500`)** (`<= 0,5 %` **BESTÅET**)
  - Falsk alarm på ren støj (`NULL_QUIET_NOISE`): **`0,00 %` (`0/500`)** (`== 0,0 %` **BESTÅET**)

---

## 2. Resultater for alle fem dybdegående forensik-søjler (`H1–H5`)

| Søjle | Datagrundlag & metode | Låst tærskel | Målt nøgletal | Udelukket? |
|---|---|---|---|---|
| **H1: Fuld 5t GBT-session (`AGBT16B_999_32`)** | Alle **`53`** non-`HIP44722` fine scans (`seq 0000–0058`), fast `±0,5 kHz` & drift-ekstrapoleret (`-0,01223 Hz/s`) | `top4 >= 9,0σ` / `spec >= 8,0σ` / `pix >= 9,5σ` | Maks **`top4 = 5,436σ`** (`HIP44955`, `0031`), `spec = 4,523σ` | **Nej** |
| **H2: `6/6` sub-ms (`.8.0001.h5`, `349,5 µs`)** | `839.680` prøver/scan ved kanal `1167`, zero-DM renset (`block mean+std` pga. `{1..4}`-kvantisering), `w=16..256` + `0,1–500 Hz` FFT | `ON & OFF >= 8,5σ` ell. FFT ON+OFF `>= 9,0σ` | `ON burst maks = 7,011σ` (`A1`), `OFF maks = 5,963σ` (`C1`), FFT `<= 4,79σ` | **Nej** |
| **H3: Udvidet `46,88 MHz` & `24` harmoniske/L-bånd** | `16` coarse chunks (`2270,1–2317,0 MHz`) + `24` fuld-bånd punkter (`1,8–2,8 GHz`) + `MJD 57515,97` L-bånd IF-kanal `182.274.115` | `>= 2` look-alikes (`r>=0,70`, alias, kam eller drift-twin) | `135` RFI-toppe, **`1` drift-twin (`2288,438 MHz`, `16,66σ` OFF)**, `0/24` spots, L-bånd IF **`2,284σ`** | **Nej** |
| **H4: `±25 kHz` 2D NCC & `+13 Hz` sidebånd** | Glidende 2D normaliseret krydskorrelation af `B1, C1, D1` mod `A1` (`19,41σ`) skabelon (`16×9`) | `OFF top4 >= 8,5σ` OG `2D NCC >= 0,78` | Maks NCC `B1 = 0,629` (`11,94σ` ved `2293,5514 MHz`), `C1 = 0,426`, `D1 = 0,347`; `+13 Hz` `<= 1,46σ` | **Nej** |
| **H5: NASA JPL Horizons (`38` 2016-rumfartøjer)** | Topocentrisk `El, sep, v_los, df/dt` fra GBT `2016-09-29 15:15–15:50 UTC` + siderisk jordrotation | `El > 0°`, `sep <= 15°`, `|df/dt - (-0,0122)| <= 0,005` | `30/38` løst, `14` over horisont, nærmeste **`THEMIS-B` `36,28°`** (`df/dt=-0,243`); siderisk `+0,18578 Hz/s` | **Nej** |

---

## 3. Vigtige sub-tærskel observationer (til ærlig opfølgning)

Selvom **ingen** af `H1–H5` krydser den prospektivt forseglede tærskel, afslørede Spor N41's dybdeanalyser tre bemærkelsesværdige fysiske detaljer i arkivdataene:
1. **Ingen statisk receiver-/IF-fejl og ingen kendt rumfartøjsskygge:** `HIP44722`'s tidligere L-bånd-observation (`MJD 57515,97`) har nøjagtig baggrundsstøj (`2,284σ`) på præcis det samme globale IF-kanalindeks (`182.274.115`), alle `53` øvrige scans i 5-timers GBT-sessionen er rene ved `2293,564 MHz` (`<= 5,436σ`), og alle `14` aktive rumfartøjer over horisonten (bl.a. `THEMIS-B` `36,28°`, `LRO` `37,78°`, `THEMIS-C` `37,88°`) ligger over `36°` væk fra GBT's `5,5'` S-bånd-primærstråle.
2. **To svage nabospor under udelukkelsesgrænsen bør undersøges videre:**
   - I **`H4`** ses i OFF-scannet `B1` (`-12,6 kHz` nede ved `2293,5514139 MHz`) en `15,70σ` smalsporet struktur med `2D NCC = 0,629` mod `A1`'s drift-profil (`C1` har `9,63σ` ved `2293,5504695 MHz`), hvilket ligger under den forseglede `0,78`-grænse men peger på mulige nabolinjer i `2293,55–2293,56 MHz`.
   - I **`H3`** optræder én enkelt OFF-stærk tvilling ved `2288,438224 MHz` (`-5.125,81 kHz`, `OFF top4 = 16,658σ`, drift `-0,01223 Hz/s`, `r_on = 0,170`), under grænsen på `>= 2` look-alikes.
3. **Kvantiserede sub-millisekunddata (`.8.0001.h5`):** Under tørtesten opdagede vi, at GBT's `.8.0001.h5` gemmer diskrete heltal (`{1, 2, 3, 4}`), hvor klassisk `MAD` bliver `0,0`. Dette blev løst prospektivt før blind-låsen med blokvis middel/standardafvigelse over `w = 16–256` (`5,59–89,5 ms`), hvilket gav `0` falske alarmer (`A1–D1` max `7,01σ` / `5,96σ`).

Derfor bevares `HIP44722` med fuld videnskabelig ærlighed som **`UNRESOLVED_ETI_CANDIDATE` (`k = 1`)** indtil DSN/satellit-TLE krydstjek af `2293,55–2293,56 MHz`-nabolinjerne og/eller en ny dedikeret GBT S-bånd-observation.

---

## 4. Visuel dokumentation (`6` figurer ved `300 DPI`)

Alle seks figurer i `figures/` er inspiceret enkeltvist via `read_file` og logget i `results/VISUAL_REVIEW_N41.json` (`PASSED`):
1. `fig_n41_01_hip44722_session53_timeline.png` — Fuld 5-timers `AGBT16B_999_32` tidslinje (`53` peers) og top-10 peers.
2. `fig_n41_02_hip44722_subms_349us_forensics.png` — `6/6` sub-ms (`.8.0001.h5`) zero-DM tidsprofiler og `50–500 Hz` Welch-spektre.
3. `fig_n41_03_hip44722_wideband_47mhz_and_harmonics.png` — Udvidet `46,88 MHz` spektrum (`135` RFI-toppe, `1` twin) + `24` fuld-bånd punkter.
4. `fig_n41_04_hip44722_2d_ncc_and_sideband.png` — `A1` 2D-skabelon, `B1/C1/D1` `±25 kHz` NCC-værdier (`<= 0,629`) og `+13 Hz` kontrol.
5. `fig_n41_05_jpl_horizons_spacecraft_and_drift.png` — NASA JPL Horizons rumfartøjs-elevation/afstand & topocentrisk `df/dt` vs. `-0,01223 Hz/s`.
6. `fig_n41_06_calibration_and_500star_prevalence.png` — `H6` `1.000`-forsøgs sikkerhedskalibrering (`94,80 %` / `0,00 %`) og `500`-stjernet prævalens (`N39 → N40 → N41`).
