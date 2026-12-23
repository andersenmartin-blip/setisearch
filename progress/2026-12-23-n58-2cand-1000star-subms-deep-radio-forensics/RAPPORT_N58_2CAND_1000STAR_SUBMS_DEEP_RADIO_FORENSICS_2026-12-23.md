# Rapport — Spor N58: Seks-Søjle Dybradio-Forensik (`R1–R6`) af `TIC199444169` (`TOI-1410`) og `TIC441738827` (`TOI-2084`) & Symmetrisk `1.000 + 1.000` Radio-SETI Milepæl (`k = 0`)

- **Kampagne-ID:** `SPOR_N58_2CAND_1000STAR_SUBMS_DEEP_RADIO_FORENSICS`
- **Dato:** 23. december 2026
- **Afsluttet (UTC):** `2026-12-23T13:59:13.036375+00:00`
- **Blindlåst (UTC):** `2026-12-23T12:59:01.656760+00:00` (prospektivt forseglet før fuld kørsel)
- **Principper:** 100 % radio (`GBT_L` `.0001.h5` + `.0002.h5`), 100 % RAM-streaming (`OrderedDict LRU-8192`, `0` HDF5-filer på disk), `zero_forced_negatives: true`

---

## 1. Resumé i almindeligt sprog

I Spor N57 nåede vores sub-millisekund kortlægning (`349,525 µs` tidsopløsning, `375 MHz` båndbredde) op på **1.000 stråleuafhængige stjerner** og **205,35 mia. rå pixels** (`6.120` skanninger). To `GBT_L`-exoplanetværter i samme kraftigt forstyrrede `1876,65 MHz`-vindue (`~89,7 %` RFI) overlevede den automatiske Stage 3-filterkæde og blev ærligt bevaret som uafklarede kandidater (`k = 2`):

- **`TIC199444169` (`TOI-1410`)** — `2` exoplaneter, `72,7512 pc`, `P2 = 11,835σ` (`DM = +248,53 pc cm⁻³`).
- **`TIC441738827` (`TOI-2084`)** — `1` exoplanet, `114,549 pc`, `P2 = 19,197σ` (`DM = +65,09 pc cm⁻³`).

I **Spor N58** udsatte vi begge kandidater for den fulde blindlåste seks-søjle dybradio-forensik (`R1–R6`), svarende til metoden fra Spor N52: `60` tidsvinduer (`0, 60, 120, 180, 240 s`), `40` uafhængige referencestjerner (`20` fra samme session + `20` cross-sky `≥ 10°`), `12` fulde `.0002.h5`-finopløsningsskanninger (`2,86 kHz`), råkanal- og ITU-tjek (`1675–2110 MHz`) samt en `1.000`-forsøgs real-sky kalibrering (`R6`) på `GBT_L`, `GBT_S` og `GBT_C`.

**Begge kandidater er nu objektivt bevist som menneskeskabt radioforstyrrelse (RFI) af to uafhængige søjler hver (`k = 0`, `external_contacts_1000 = 0`):**

| Stjerne | Almindeligt navn | Bånd | Udløste søjler (`n = 2`) | Primær afgørelse | Centrale beviser |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`TIC199444169`** | `TOI-1410` | `GBT_L` | `R4_0002_CARRIER; R5_ITU_CORROBORATED` | **`PROVEN_RFI_R4_0002_CARRIER`** | `.0002.h5`: `ON = 234,3σ`, `OFF = 383,102σ`, **`exOFF = 383,102σ`** `@ 1702,5003 MHz`; råkanal `OFF = 8,036σ` i `LBAND_US_PCS_CELLULAR_1850_1995MHZ` (`raw_pk = 423,012σ`). |
| **`TIC441738827`** | `TOI-2084` | `GBT_L` | `R2_ZERODM_BANDLOSS; R5_ITU_CORROBORATED` | **`PROVEN_RFI_R2_ZERODM_BANDLOSS`** | Båndtab: `ON DM=0 = 122,921σ`, `OFF DM=0 = 12,408σ` (`≥ 12,0σ`), `RFI = 89,72 %` (`≥ 85 %`); råkanal `OFF = 7,325σ` i `LBAND_US_PCS_CELLULAR_1850_1995MHZ` (`raw_pk = 112.495,211σ`). |

Dermed oplåses den **historiske, fuldt symmetriske `1.000 + 1.000` radio-SETI-milepæl under `0,20 %`**, hvor både finkanal (`N54`) og sub-millisekund (`N57+N58`) har **`k = 0`** uafklarede kandidater.

---

## 2. Seks-søjle metode og real-sky kalibrering (`R1–R6`)

- **`R1` (`R1_FULLSCAN_OFF`):** `5` tidsvinduer (`0, 60, 120, 180, 240 s`) × `6` skanninger = `30` vinduer pr. stjerne (`60` i alt) via enkelt-åbning med varm B-tree cache (`OrderedDict LRU-8192`). Hverken `TIC199444169` (`OFF maks = 4,058σ`) eller `TIC441738827` (`OFF maks = 4,043σ`) udløste `R1`.
- **`R2` (`R2_ZERODM_BANDLOSS`):** L-bånds `19`-DM bowtie (`-600..+600 pc cm⁻³` plus `±DM_cand`). `TIC199444169` lå lige under `R2b`-grænsen (`OFF DM0 = 10,745σ` mod `12,0σ`; `ON DM0 = 185,571σ`, `RFI = 89,889 %`), mens **`TIC441738827` udløste `R2b`** (`ON DM0 = 122,921σ`, `OFF DM0 = 12,408σ`, `RFI = 89,72 %`).
- **`R3` (`R3_PEER_COINCIDENCE`):** `10` same-session + `10` cross-sky (`≥ 10°`) uafhængige `GBT_L`-referencer pr. kandidat (`40` peers i alt), inkl. krydstjek af sammenfaldende `P1`-periodiske kamme. Ingen af de to kandidater nåede tærsklen (`TIC199444169`: `same=1/10 [8,008σ]`, `cross=0/10 [7,064σ]`; `TIC441738827`: `same=0/10 [7,178σ]`, `cross=0/10 [7,064σ]`, `P1_pk=34,265σ @ 11,0886 Hz` uden peer-match).
- **`R4` (`R4_0002_CARRIER`):** Fuld `299,6 s` `.0002.h5`-audit (`2,86 kHz` spektral opløsning) med lokale chunks omkring `f_cand` samt `16` jævnt fordelte bredbåndschunks pr. node tværs over `12` skanninger (`24` filer). **`TIC199444169` udløste `R4` massivt** (`ON = 234,3σ`, `OFF = 383,102σ`, `exOFF = 383,102σ`). `TIC441738827` nåede ikke `R4`-grænsen (`ON = 92,522σ`, `OFF = 9,614σ`, `exOFF = 3,191σ`).
- **`R5` (`R5_ITU_CORROBORATED`):** Rå `366,2 kHz` kanalverifikation koblet til ITU-R Region 2 L/S/C/X/Ku-allokeringer inkl. `1675–2110 MHz`. **Begge kandidater udløste `R5`** i `LBAND_US_PCS_CELLULAR_1850_1995MHZ` (`TIC199444169`: `raw_off = 8,036σ`; `TIC441738827`: `raw_off = 7,325σ`).
- **`R6` (`1.000`-forsøgs real-sky kalibrering):** Kørt på `3` rene `N57` OFF-skabeloner (`GBT_L` `TIC287256467 C1` `54,49 %` RFI, `GBT_S` `TIC129979528 C1` `1,27 %` RFI, `GBT_C` `TIC229747848 B1` `0,00 %` RFI; seed `2026122358`):
  - **`ETI`-genkaldelse (`n = 500`):** **`87,40 %`**
  - **Falsk eksklusion af ægte ON-only ETI:** **`0,00 %`** (`0/500`)
  - **`RFI`-genkaldelse (`n = 250`):** **`96,00 %`**
  - **`Null`-støj FPR (`n = 250`):** **`0,00 %`** (`0/250`)

I alt blev **`13,0173 GiB`** strømmet direkte i RAM (`0` HDF5-filer på disk, NPZ = `2,92 MB`) på `3.605,53 s` (`1 t 0 m 6 s`).

---

## 3. Opdaterede `95 %` øvre grænser — symmetrisk `1.000 + 1.000` census (`k = 0`)

Alle `26` kohorter er uafhængigt genberegnet med `90`-iterationers ren-stdlib Beta PPF (`N58_06`):

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **All-Sky Sub-ms `1.000` stj. (RÅ)** | `1.000` | `1.000,000` | **`0`** | **`0,19184 %`** | `0,29883 %` |
| **All-Sky Sub-ms `1.000` stj. (EFF)** | `1.000` | `971,510` | **`0`** | **`0,19746 %`** | `0,30757 %` |
| Ref: `N54` All-Sky Finkanal `1.000` stj. (EFF) | `1.000` | `963,933` | `0` | `0,19901 %` | `0,30998 %` |
| **Ren `RFI ≤ 80 %` Sub-ms (EFF)** | `903` | `877,744` | **`0`** | **`0,21852 %`** | `0,34033 %` |
| **Nord `GBT` Sub-ms (EFF)** | `892` | `866,321` | **`0`** | **`0,22140 %`** | `0,34480 %` |
| Syd *Parkes* Sub-ms (EFF) | `108` | `105,190` | `0` | `1,80513 %` | `2,78168 %` |
| **Exoplanetværter Sub-ms (EFF)** | `576` | `559,064` | **`0`** | **`0,34282 %`** | `0,53346 %` |
| Ref: `N54` Exoplanetværter Finkanal (EFF) | `340` | `329,904` | `0` | `0,58008 %` | `0,90123 %` |
| **GBT `C+X` Sub-ms (EFF)** | `454` | `441,771` | **`0`** | **`0,43359 %`** | `0,67430 %` |
| Ref: `N54` GBT `C+X` Finkanal (EFF) | `432` | `419,981` | `0` | `0,45602 %` | `0,70908 %` |
| **`GBT_L` Sub-ms (EFF)** | `231` | `223,900` | **`0`** | **`0,85323 %`** | `1,32320 %` |
| **`GBT_S` Sub-ms (EFF)** | `207` | `200,649` | **`0`** | **`0,95151 %`** | `1,47464 %` |
| **`GBT_C` Sub-ms (EFF)** | `215` | `209,192` | **`0`** | **`0,91288 %`** | `1,41513 %` |
| **`GBT_X` Sub-ms (EFF)** | `259` | `252,153` | **`0`** | **`0,75809 %`** | `1,17639 %` |
| `N57+N58` (`170` stj., RÅ / EFF) | `170` | `170,000 / 163,625` | `0` | `1,12184 % / 1,16522 %` | `1,73663 % / 1,80327 %` |
| `N57+N58` `P1 / P2 / P3 / P4` | `170` | `161,925–164,900` | `0` | `1,15628–1,17737 %` | `1,78954–1,82192 %` |

**Bemærk:** Alle fire `GBT`-bånd (`L`, `S`, `C`, `X`) ligger nu **enkeltvis under `1,00 %` EFF** med **`k = 0`**, og hele `1.000`-stjerners sub-millisekund-kortlægningen (`0,19746 %` EFF) slår nu også den symmetriske `1.000`-stjerners finkanal-kortlægning fra Spor N54 (`0,19901 %` EFF).

---

## 4. Figurer (alle 6 visuelt kontrolleret @ 300 DPI)

1. `fig01_n58_six_pillar_matrix_and_verdicts.png` — Seks-søjle beslutningsmatrix og log-skala ON/OFF forensisk styrke.
2. `fig02_n58_r1_fullscan_5window_on_off.png` — `R1` `5`-vindue (`0–240 s`) ON/OFF persistens på alle `60` vinduer.
3. `fig03_n58_r2_bowtie_and_zerodm_collapse.png` — `R2` L-bånds `19`-DM bowtie og båndtabs-/nul-DM-test.
4. `fig04_n58_r3_same_session_and_cross_sky_peers.png` — `R3` kontrol mod `20` same-session og `20` cross-sky (`≥ 10°`) peers.
5. `fig05_n58_r4_r5_0002_carrier_and_raw_channels.png` — `R4` `.0002.h5` (`2,86 kHz`) og `R5` råkanal (`366,2 kHz`) i `ITU US PCS 1850–1995 MHz`.
6. `fig06_n58_r6_calibration_and_1000star_symmetric_synthesis.png` — `R6` `1.000`-forsøgs kalibrering og symmetrisk `1.000 + 1.000` syntese.

---

## 5. Anbefalet næste skridt

Med **`1.000` finkanalstjerner (`N54`, `k = 0`, `0,19901 %`)** og **`1.000` sub-millisekundstjerner (`N57+N58`, `k = 0`, `0,19746 %`, `205,35` mia. pixels)** begge fuldt afklarede og kryptografisk auditerede er næste oplagte fase **Spor N59**: en samlet **Dual-Regime `1.000 + 1.000` publikationssyntese** (eller målrettet udvidelse af *Parkes* sydhimlen fra `108` til `200+` sub-ms stjerner for at presse den sydlige grænse under `1,00 %`).
