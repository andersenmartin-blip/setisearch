# Spor N43 — BLC1/N41-Grad Radioforensisk Opfølgning af De 2 Uafklarede GBT L-Bånds Stjerner fra Spor N42 (`HIP43726` & `HIP108156`) og Opdateret `600`-Stjerners All-Sky `L+S+C+X` Prævalens

**Dato:** 10. december 2026 · **Kampagne:** `SPOR_N43_N42_2CAND_BLC1_EXHAUSTIVE_RADIO_FORENSICS`  
**Prospektiv blindlås (`locked_utc == sealed_utc`):** `2026-12-10T06:00:05.721512+00:00`  
**Fuld produktion afsluttet (`UTC`):** `2026-12-10T06:47:05.313492+00:00` (`46,75 min` / `2805,13 s`, `23,56 GB` strømmet i RAM)  
**Metodisk princip:** `100 %` ren radio (`radio_only: true`), `zero_forced_negatives: true`, nul disk-`HDF5/.npy` · **`N43_BLC1_EXHAUSTIVE_AUDIT: 12/12 PASSED`**

---

## 1. Resumé og Hovedkonklusion

I **Spor N42** efterlod den prospektivt blinde `600`-stjerners All-Sky `L+S+C+X` radio-SETI-gennemgang (`+100` nye *Gaia DR4*-mål) `3` svage `G4`-triggere fordelt på `2` *Green Bank Telescope* (`GBT 100 m`) L-bånds-stjerner ærligt uafklarede under `zero_forced_negatives: true`:
1. **`HIP43726_A`** (`1417,9659686 MHz`, blok `61`, `global_ch = 1006037`, `SNR_ON_2nd = 7,66`, afstand `16,8743 pc`, *Tier-1 Gaia DR4* exoplanetkandidat + `NSS`).
2. **`HIP43726_B`** (`1417,9661473 MHz`, blok `61`, `global_ch = 1005974`, `SNR_ON_2nd = 7,227`, afstand `16,8743 pc`).
3. **`HIP108156`** (`1420,0051108 MHz`, blok `51`, `global_ch = 844022`, `SNR_ON_2nd = 12,346`, afstand `20,3846 pc`, HI `21 cm`-bånd).

I **Spor N43** gennemførte vi den samme dybdegående, prospektivt blindlåste seks-søjlers `BLC1/N41`-radioforensik (`P1–P6`) direkte over alle rå *Breakthrough Listen* HDF5-data i RAM (`23.555.171.299 bytes = 23,56 GB` strømmet uden at skrive en eneste `.h5`-, `.hdf5`- eller `.npy`-fil til disk).

**Hovedresultat:**
- **Alle `3/3` Spor N42-triggere (`2/2` stjerner) bliver objektivt og entydigt bevist som jordbaseret eller instrumentel radiointerferens (`RESOLVED_PROVEN_RFI`):**
  - **`HIP43726_A` og `HIP43726_B`** bryder **fire uafhængige kontrolsøjler (`P1 + P2 + P3 + P4`)**:
    - **`P1` (`36` himmel-adskilte peers):** Signalerne går direkte igen over portgrænserne i **`8/36`** (`_A`) og **`13/36`** (`_B`) øvrige L-bånd-scans i samme session og samtidige observationsdage — op til **`19,331σ` (`top4_z`)** / **`22,599σ` (`spec_z`)** på nabostjernen `HIP7078` samt op til **`14,707σ` (`19,081σ spec`)** på `HIP42333`.
    - **`P2` (`6/6` `.8.0001.h5` sub-ms scans à `349,53 µs`):** Kraftige zero-DM bredbåndsimpulser i både `ON` (**`13,557σ`**) og `OFF` (**`28,915σ`**) samt matchende lavfrekvente periodiske Welch FFT-toppe i `ON` (`394,8σ @ 1,790 Hz`) og `OFF` (`73,9σ @ 1,746 Hz`).
    - **`P3` (`23,786 MHz` bredbåndssøgning over `8` coarse chunks):** Påviser **`317`** RFI-toppe og **`3` uafhængige bredbånds-lookalikes** med identisk `ON`-tidsprofil (`r = 0,7914–0,8655`) placeret med eksakt `~2,9296875 MHz` (`3000/1024 MHz`) *GUPPI*-grovkanal-afstand ved `1409,1796875 MHz` (`3215,51σ`), `1412,1093722 MHz` (`2515,88σ`) og `1415,0390625 MHz` (`2155,82σ ON / 55.226,75σ OFF`).
    - **`P4` (lineær drift-projektion & `±25 kHz` 2D NCC):** Mens `2D NCC` er `0,4447` (`_A`) / `0,4259` (`_B`) pga. pulserende *OOK*-modulation, rammer den lineære drift-projicerede bane (`-0,10627` / `-0,13440 Hz/s`) **`11,726σ` (`top4_z`)** og **`8,189σ` (`spec_z`)** i `OFF`-skanningerne (`C1 = 9,1σ`, `D1 = 11,7σ`).
  - **`HIP108156`** bryder **to uafhængige kontrolsøjler (`P1 + P4`)**:
    - **`P1` (`59` peers: `53` session + `6` samtidige L-bånd):** Går direkte igen i **`4/59` peers** ved samme frekvens inden for `±0,05 kHz`, stærkest på den samtidige L-bånd-peer **`HIP22263`** (`top4_z = 14,888σ`, `spec_z = 13,338σ`, `Δf = +0,0533 kHz`) og sessions-peeren **`Hip109822`** (`top4_z = 12,037σ`, `Δf = +0,0477 kHz`).
    - **`P4` (drift-projektion `0,00172 Hz/s`):** Rammer **`13,074σ` (`top4_z`)** / **`9,701σ` (`spec_z`)** i `OFF B1` og **`10,916σ`** i `OFF D1`, lige ved en kraftig `~22σ` `1420,0000009 MHz` synthesizer-harmonik (`-5,11 kHz` væk).
- **`P6` (`1.000` kalibreringsforsøg på ægte GBT L-bånd-støj fra begge stjerner):**
  - Signalgenfinding: **`98,40 %` (`492/500`, krav `>= 90,0 %`)**
  - Falsk udelukkelsesrate: **`0,00 %` (`0/500`, krav `== 0,0 %`)**
  - Nul-støj falsk trigger-rate: **`0,00 %` (`0/500`, krav `== 0,0 %`)**
- **Opdateret `600`-stjerners All-Sky `L+S+C+X` radio-SETI-status:**
  - Antal uafklarede stjerner på tværs af samtlige `600` stjerner (`500` GBT + `100` Parkes, `3.720` skanninger, `72.896` blokke, `3.343,38 MHz`) falder fra `k = 3` til **`k = 1`** (udelukkende Spor N40/N41-kandidaten **`HIP44722`** ved `2293,5640373 MHz` i GBT S-bånd, der forbliver helt urørt og ærligt uafklaret).
  - Den samlede `95 %` Bayesianske Jeffreys øvre grænse skærpes markant fra `1,21869 %` til **`0,67768 %` (`effektiv`, `N_eff = 574,87`)** / **`0,64938 %` (`rå`)** — og **`0,00558 %` pr. spektralblok** (`72.896` blokke).
  - **All-Sky L-bånd (`225` stjerner, `N_eff = 211,994`):** **`k = 0`** $\rightarrow$ Jeffreys $f_{95} = \mathbf{0,90088\,\%}$ (`2,58632 % -> 0,90088 %`).
  - **All-Sky Exoplanetværter (`164` værter, `N_eff = 158,751`):** **`k = 0`** $\rightarrow$ Jeffreys $f_{95} = \mathbf{1,20073\,\%}$ (`2,43507 % -> 1,20073 %`).

---

## 2. Datagrundlag og Prospektiv Blindlås (`Stage 0` + Låste Tærskler)

Stage 0 (`stage0_n43_build_2cand_manifest.py`) verificerede alle HDF5-headere via HTTP `HEAD` + `KeepAliveRangeFile` direkte mod `bldata.berkeley.edu/pipeline/` og `seti.berkeley.edu/opendata/api/` og byggede [`n43_2cand_exhaustive_manifest.json`](file:///home/martin/SETI_Fortsaettelse_2026-11-14/inputs_n43_20261210/n43_2cand_exhaustive_manifest.json):

| Trigger | Stjerne | Frekvens [MHz] | Afstand [pc] | Fin `.0000.h5` | Mid `.0002.h5` | Sub-ms `.8.0001.h5` | Peers (Session + Contemp) | Wideband (`8` chunks) | Multi-epoke L-bånd |
| --- | --- | ---: | ---: | :---: | :---: | :---: | :---: | ---: | :---: |
| **`HIP43726_A`** | `HIP43726` | `1417,9659686` | `16,8743` | `6/6` | `6/6` (`277×315392`) | `6/6` (`840497×2464`) | `24 + 12 = 36` | `23,786 MHz` | `0` |
| **`HIP43726_B`** | `HIP43726` | `1417,9661473` | `16,8743` | `6/6` | `6/6` (`277×315392`) | `6/6` (`840497×2464`) | `24 + 12 = 36` | `23,786 MHz` | `0` |
| **`HIP108156`** | `HIP108156` | `1420,0051108` | `20,3846` | `6/6` | `6/6` (`273×315392`) | `6/6` (`839680×2464`) | `53 + 6 = 59` | `23,438 MHz` | `0` |

Alle tærskelværdier i [`METHOD_LOCK.json`](file:///home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/METHOD_LOCK.json) og script-SHA-256 i [`IMPLEMENTATION_LOCK.json`](file:///home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/IMPLEMENTATION_LOCK.json) blev forseglet ved `2026-12-10T06:00:05.721512+00:00` **før** produktionskørslen (`06:47:04Z` / `06:47:05Z`), efter at en indledende tørkørsel (`100` kalibreringsforsøg) havde bestået alle porte (`recall = 100,0 %`, `falsk ekskl. = 0,0 %`, `nul-FPR = 0,0 %`) og alle tørkørselsfiler var slettet.

---

## 3. Detaljerede Resultater på Tværs af De Seks Søjler (`P1–P6`)

| Trigger | Drift [Hz/s] | `P1` Peers (`hits`, maks `top4/spec`) | `P2` Sub-ms (`ON/OFF`, `FFT`) | `P3` WB (`WB+Spot`, `23,5 MHz`) | `P4` (`2D NCC` / `Drift OFF top4`) | `P5` (`Mid ON/OFF`, `Horizons min`) | Endelig Dom (`N43`) |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| **`HIP43726_A`** | `-0,10627` | **`8/36` hits** (`19,33σ / 17,83σ`) | **`13,56σ / 28,92σ`**, `FFT=True` | **`3 + 0` lookalikes** (`317` tops) | `0,445` / **`11,726σ`** (`C1=9,1σ, D1=11,7σ`) | `3,95σ / 12,87σ`, `37,34°` (`29/38`) | **`RESOLVED_PROVEN_RFI`** (`P1+P2+P3+P4`) |
| **`HIP43726_B`** | `-0,13440` | **`13/36` hits** (`19,33σ / 22,60σ`) | **`13,56σ / 28,92σ`**, `FFT=True` | **`3 + 0` lookalikes** (`317` tops) | `0,426` / **`11,726σ`** (`C1=9,1σ, D1=11,7σ`) | `3,95σ / 12,87σ`, `37,34°` (`29/38`) | **`RESOLVED_PROVEN_RFI`** (`P1+P2+P3+P4`) |
| **`HIP108156`** | `+0,00172` | **`4/59` hits** (`14,89σ / 13,34σ`) | `51,64σ / 4,84σ`, `FFT=False` | `0 + 0` lookalikes (`42` tops) | `0,452` / **`13,074σ`** (`B1=13,1σ, D1=10,9σ`) | `3,55σ / 3,26σ`, `46,15°` (`29/38`) | **`RESOLVED_PROVEN_RFI`** (`P1+P4`) |

Særlige fysiske observationer understøtter de forensiske domme:
- For **`HIP43726`** afslørede `P1` en enorm bredspektret interferenskomponent blot `~1 kHz` fra kandidaten selv i øvrige naboscanninger (`wide_5khz_top4_z` op til flere titusinder sigma) samtidig med, at den eksakt identiske *OOK*-tidsprofil gentog sig med `~2,9296875 MHz`-afstand (`3000/1024 MHz`) på `1409,18`, `1412,11` og `1415,04 MHz` samt i `349,5 µs` zero-DM tidspulser ved `1,75–1,79 Hz`.
- For **`HIP108156`** afslørede `P4` stabil smalbandet emission langs `-/+` den målte næsten-nul driftbane (`+0,00172 Hz/s`) i `OFF B1` (`13,074σ`), `OFF C1` (`8,125σ`) og `OFF D1` (`10,916σ`) lige ved en `~22σ` `1420,0000 MHz` instrumentkam, samtidig med at fuld `59`-peer-analysen (`P1`) fangede den eksakt samme bærebølge på uafhængige himmelpositioner (`HIP22263` @ `14,888σ`, `Hip109822` @ `12,037σ`).

---

## 4. Opdaterede `600`-Stjerners All-Sky `L+S+C+X` Prævalensgrænser

Med `HIP43726` (`A+B`) og `HIP108156` afklaret som RFI forbliver udelukkende **Spor N41-kandidaten `HIP44722` (`GBT_S`, `2293,5640373 MHz`)** som `UNRESOLVED_ETI_CANDIDATE` på tværs af hele `600`-stjerners All-Sky radio-SETI-materialet (`N39–N43`). Nedenfor sammenlignes `95 %` Bayesianske grænser fra Spor N42 (`k=3`) og Spor N43 (`k=1`):

| Kohorte | `N_raw` | `N_eff` | N42 `k` | N42 Jeffreys `f95` | N43 `k` | N43 Jeffreys `f95` | N43 Uniform `f95` |
| --- | ---: | ---: | :---: | ---: | :---: | ---: | ---: |
| **`COMBINED_ALLSKY_LSCX_600STAR_EFF`** | `600` | `574,870` | `3` | `1,21869 %` | **`1`** | **`0,67768 %`** | `0,82110 %` |
| **`COMBINED_ALLSKY_LSCX_600STAR_RAW`** | `600` | `600,000` | `3` | `1,16784 %` | **`1`** | **`0,64938 %`** | `0,78687 %` |
| **`COMBINED_NORTH_GBT_500STAR_EFF`** | `500` | `478,082` | `3` | `1,46424 %` | **`1`** | **`0,81439 %`** | `0,98634 %` |
| **`COMBINED_SOUTH_PARKES_100STAR_EFF`** | `100` | `96,787` | `0` | `1,95990 %` | **`0`** | **`1,95990 %`** | `3,01708 %` |
| **`COMBINED_ALLSKY_LBAND_EFF`** | `225` | `211,994` | `2` | `2,58632 %` | **`0`** | **`0,90088 %`** | `1,39664 %` |
| **`COMBINED_ALLSKY_SBAND_EFF`** | `348` | `336,714` | `1` | `1,15459 %` | **`1`** | **`1,15459 %`** | `1,39694 %` |
| **`COMBINED_ALLSKY_CBAND_EFF`** | `22` | `21,312` | `0` | `8,52127 %` | **`0`** | **`8,52146 %`** | `12,56421 %` |
| **`COMBINED_ALLSKY_XBAND_EFF`** | `25` | `24,250` | `0` | `7,53942 %` | **`0`** | **`7,53942 %`** | `11,18751 %` |
| **`COMBINED_ALLSKY_EXO_FINE_EFF`** | `164` | `158,751` | `1` | `2,43507 %` | **`0`** | **`1,20073 %`** | `1,85778 %` |
| **`N42_ALL_100_EFF`** | `100` | `94,250` | `2` | `5,74859 %` | **`0`** | **`2,01199 %`** | `3,09618 %` |
| **`COMBINED_ALLSKY_72896BLOCKS_EFF`** | `72.896` | `70.081,098` | `3` | `0,01004 %` | **`1`** | **`0,00558 %`** | `0,00677 %` |

---

## 5. Visuel Inspektion og Audit-Verifikation

Alle seks `300`-DPI figurer i `figures/` (`fig01_n43_dynamic_spectra_3triggers.png` til `fig06_n43_p6_calibration_600star_bounds.png`) er inspiceret enkeltvis og dokumenteret i [`VISUAL_REVIEW_N43.json`](file:///home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/results/VISUAL_REVIEW_N43.json) (`all_passed: true`), efter målrettede akse- og legend-forbedringer på figurerne 2–6. Den rene Python-stdlib release-audit (`audit_n43_release.py` kørt med `/usr/bin/python3 -S`) bestod **`N43_BLC1_EXHAUSTIVE_AUDIT: 12/12 PASSED`** inklusiv ikke-rekursiv regression på `N42 (01–10)`, `N41 (1–10)`, `N40 (1–10)`, `N39 (01–09,11)` og `N38 (12/12)`.
