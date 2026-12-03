# Spor N34 — Historisk Sub-`0,50 %` *Gaia DR4* All-Sky `405`-Stjerners (`L+S`, `2,794 Hz`) Informationsbærende Radio-SETI Census

**Kampagne-ID:** `SPOR_N34_GAIA_DR4_405STAR_SUB0P5PCT_ALLSKY_INFO_RADIO_SETI`  
**Prospektiv Blind-Forsegling (`METHOD_LOCK == IMPLEMENTATION_LOCK`):** `2026-12-03T15:04:44.411518+00:00`  
**Status:** Afsluttet med **`0` verificerede ETI-kandidater**, **SUB-`0,50 %` All-Sky finkanal-prævalensgrænse (`0,49284 %` eff. / `0,47284 %` rå Jeffreys $f_{95}$ tværs over `405` stjerner og `45.440` blokke)** og bestået uafhængig audit (`N34_GAIA_DR4_405STAR_AUDIT: 12/12 PASSED`).

---

## Almindelig Dansk Opsummering

I **Spor N34** har vi udvidet verdens første all-sky *Gaia DR4* informationsbærende radio-SETI-census ved `~2,794 Hz` spektral opløsning med **`100` helt nye, urørte og stråle-uafhængige *Gaia DR4*-stjerner** i solsystemets umiddelbare nabolag (`8,77–24,43 pc`, median `13,24 pc`), fordelt balanceret på **begge halvkugler** og **alle seks beskyttede ITU/Schelling-radiovinduer**:
- **`30` nordlige *GBT 100m* L-bånd (`HI 1420 + OH 1666 MHz`)** — inkl. de nærmeste mål helt ned til `8,77 pc` (`HIP57802`, `EIRP_min = 63,59 GW`),
- **`38` nordlige *GBT 100m* S-bånd (`DSN 2295 + RAS 2695 MHz`)** (`8,85–14,22 pc`, `EIRP_min >= 64,78 GW`),
- **`32` sydlige *Parkes 64m / Murriyang* S-bånd (`2 × ν_HI 2841 + ITU CH 3264 MHz`)** (`12,80–24,43 pc`, `EIRP_min >= 474,90 GW`).

Alle `100` stjerner blev live-udvalgt i streng prioriteret rækkefølge efter udelukkelse af samtlige `305` tidligere finkanalstjerner (`N11A+N13+N22+N25+N26+N28+N30+N31`, mindste vinkelafstand **`1.942,47"`** til tidligere mål og **`3.260,23"`** indbyrdes; alle resterende `TIER_1–3` *Gaia DR4*-mål udenfor N31 savnede gyldige 6-skanningers dual-vindue fine-L/S-kadenser i live Berkeley OpenData). De `600` rå `.0000.h5`/`_fine.h5`-filer (`8,2422 TiB` råt arkiv) blev strømmet udelukkende i RAM som `61,3473 GiB` chunk-justerede vinduer (`137,58×` båndbreddebesparelse, **`0` `.h5`/`.hdf5`/`.npy` på disk**) tværs over **`12.800` rene blokke** (`586,4503 MHz` effektivt afsøgt med kun **`0,00905 %` `>5σ` RFI**).

Ved prospektivt fastfrysning af `4`-kanals detektoren (`G1–G4`) testede vi mod **`2.000`** stratificerede injektionsforsøg på ægte flerbåndsstøj (`100` fliser i eksakt `30:38:32` forhold): **`96,19 %` middelfuldstændighed** (`G1=89,25 %`, `G2=100,00 %`, `G3=97,50 %`, `G4=98,00 %`) ved **`0,00 %` (`0/400`) falsk-positiv rate**, mens klassisk `1`-bin lineær `turboSETI` fangede **`0,00 %` (`0/1.600`)**.

Under den blinde produktionskørsel opstod **`12` Stage 2-triggere** på `4` `GBT_L`-stjerner (`HIP60559`, `HIP59406`, `HIP71181` i blok `51` omkring `1420,005–1420,018 MHz` og `HIP8070` i blok `14` omkring `1420,897–1420,900 MHz`). Ved fuld Stage 3 + **Stage 3B rå u-subtraheret HDF5-forensik i RAM (`30` skanninger)** uden tvungne nuller blev **alle `12/12` triggere og `16/16` top sub-tærskel-haler entydigt bevist som terrestrisk/instrumentel RFI**:
1. **`5` triggere (`HIP8070`, `HI_1420` blok `14`, `1420,8970–1420,8999 MHz`):** Spektrallækage-vinger `±1,5 kHz` omkring det kendte GBT `1420,8984375 MHz` (`gch=232960`) nul-drift fugle-RFI-signal, som i `HIP8070`'s egne `3/3` rå `OFF`-skanninger når **`333,10σ` (`B1`), `4.825,78σ` (`C1`, enkelpixel `13.048,22σ`) og `218,39σ` (`D1`)**, observeret `99,5 min` efter N31-naboen `HIP7078` (`58.033σ`) og `49,14` dage fra `HIP87558` (`96,19°` væk, `3/3` OFF `31,3–32,6σ`) (`CROSS_STAR_ZERO_DRIFT_OFF_BIRDIE`), plus **`4`** ekstra `HIP8070` blok-14 G4-triggere afvist direkte i OFF-udsnit (`10,80–48,58σ` `TERRESTRIAL_DRIFTING_OFF_RFI`).
2. **`3` triggere (`HIP60559`, `HIP71181`, `HIP59406`, `HI_1420` blok `51`, `1420,0051–1420,0179 MHz`):** Alle `3` stjerner rammes af samme blok-51 **`1420,0000009 MHz` (`gch=845851`)** GBT klok-RFI (`18,08–40,25σ` i alle `3/3` rå `OFF`-skanninger; også `35,3–82,3σ` i `4` blok-51 sub-gate haler), hvor `HIP60559` og `HIP71181` matcher hinanden inden for `0,78 kHz` (`76,4°` og `99,8` dage fra hinanden, `HIP71181` med `6,63–7,40σ` OFF-pixel i alle `3/3` rå `±256`-udsnit og `blk g4_off=13,78σ` $\rightarrow$ **`2 × CROSS_STAR_TOPOCENTRIC_RFI`**), og `HIP59406` udviser `6,80σ` rå OFF-pixel (`D1`), `blk g4_off=10,60σ > g4_on2=7,80σ` og `33 min` tidssammenfald med `HIP60559` (`MULTIWIDE_OFF_SCAN_RFI_COUNTERPART`).

Sammenlagt med `N22 + N25 + N26 + N28 + N30 + N31` (`305` stjerner) bryder den samlede **`405`-stjerners All-Sky `L+S` (`333` Nord *GBT* + `72` Syd *Parkes*, `2.430` skanninger, `45.440` rene blokke, `2.083,2631 MHz`, `137` exoplanetværter)** for første gang **SUB-`0,50 %`** med en Bayesiansk Jeffreys 95 % øvre grænse på **`0,49284 %`** (`effektiv`) / **`0,47284 %`** (`rå`) (`Uniform 0,76615 %` eff. / `0,73515 %` rå) — samt **`0,00438 %` pr. blok**! Dermed lukker projektet nu **begge** højinformations-radioregimer under stærke sub-`1 %` / sub-`0,50 %` grænser: `405` finkanalstjerner (`0,49284 %`) + `200` sub-millisekund-pulsstjerner (`0,97969 %` fra Spor N33).

---

## 1. Måludvalg, Stråle-Uafhængighed & Radiostilhed

| Parameter | Spor N34 (Nye Mål) | Samlet All-Sky `L+S` (`N22+N25+N26+N28+N30+N31+N34`) |
| --- | ---: | ---: |
| Stjerner (nul overlap, stråle-uafh.) | `100` | **`405`** (`333` *GBT* + `72` *Parkes*) |
| Fordeling på bånd | `GBT_L=30`, `GBT_S=38`, `PARKES_S=32` | `L-bånd=149`, `S-bånd=256` |
| Skanninger (`ABACAD`, `6`/stj.) | `600` | **`2.430`** |
| Rene `16.384`-kanals blokke | `12.800` | **`45.440`** |
| Effektiv ren båndbredde | `586,4503 MHz` | **`2.083,2631 MHz`** (`~2,083 GHz`) |
| Rå arkivstrøm / RAM hentet | `8,2422 TiB` / `61,3473 GiB` (`137,58×`) | `~55 TiB` rå / `0` `.h5`/`.npy` på disk |
| Afstandsinterval (Gaia DR4) | `8,7661–24,4286 pc` (med. `13,2357 pc`) | `1,30 pc` – `1,4 kpc` (`137` exoplanetværter) |
| Mindste stråleafstand | `3.260,23"` indbyrdes / `1.942,47"` til `305` tidl. | `>= 300"` på tværs af alle `405` mål |
| `10σ W1` EIRP-tærskel (*GBT* / *Parkes*) | `63,59–167,42 GW` (med. `135,07`) / `474,90–1.728,37 GW` (med. `980,30`) | Ned til `2,81 GW` (*Barnard's Star*, N13) |

### Radiostilhed i 6 Beskyttede Schelling-Vinduer (`12.800` Blokke)

| Radiovindue (`MHz`) | Teleskop | Blokke | Middelfraktion `>5σ` RFI (%) | Maks. blok-RFI (%) |
| --- | --- | ---: | ---: | ---: |
| `HI_1420` (`1420,4058`) | GBT 100m | `1.920` | `0,00890 %` | `0,1141 %` |
| `OH_1666` (`1666,4000`) | GBT 100m | `1.920` | `0,01029 %` | `0,0695 %` |
| `DSN_2295` (`2295,0000`) | GBT 100m | `2.432` | `0,00929 %` | `0,2400 %` |
| `RAS_2695` (`2695,0000`) | GBT 100m | `2.432` | `0,00866 %` | `0,0163 %` |
| `TWO_HI_2841` (`2840,8115`) | Parkes 64m | `2.048` | `0,00852 %` | `0,0309 %` |
| `CH_3264` (`3263,7940`) | Parkes 64m | `2.048` | `0,00873 %` | `0,0548 %` |
| **Alle `12.800` blokke** | **Begge halvkugler** | **`12.800`** | **`0,00905 %`** | **`0,2400 %`** |

---

## 2. Prospektiv `2.000`-Forsøgs Benchmark (Ægte Flerbåndsstøj)

| Morfologi | Forsøg | N34 `4`-Kanals Detektion | Klassisk `1`-bin `turboSETI` | Primær kanal |
| --- | ---: | ---: | ---: | --- |
| `GAJJAR_PLASMA_10_350HZ` | `400` | **`357/400 (89,25 %)`** | `0/400 (0,00 %)` | `G1` (`357`) + `G3` (`95`) |
| `FINE_CURVED_ORBITAL` | `400` | **`400/400 (100,00 %)`** | `0/400 (0,00 %)` | `G2` (`399`) + `G4` (`367`) |
| `FINE_HARMONIC_COMB` | `400` | **`390/400 (97,50 %)`** | `0/400 (0,00 %)` | `G3` (`390`) + `G1` (`67`) |
| `TEMPORAL_OOK_PACKET_BURST` | `400` | **`392/400 (98,00 %)`** | `0/400 (0,00 %)` | `G4` (`392`) |
| **Signalmiddel (`1.600` signaler)** | **`1.600`** | **`1.539/1.600 (96,19 %)`** | **`0/1.600 (0,00 %)`** | Alle `G1–G4` aktive |
| `NULL_NOISE_FPR` (ren støj) | `400` | **`0/400 (0,00 %)`** | `0/400 (0,00 %)` | `Null FPR = 0,00 %` |

---

## 3. Stage 3 & Stage 3B Rå HDF5-Forensik (`12/12` Triggere + `16/16` Haler Opklaret)

| Stjerne (Vindue / Blok) | Kanal & Frekvens (`MHz`) | ON 2. / OFF (`σ`) | Stage 3 + Stage 3B Dom & Rå HDF5-Bevis | Status |
| --- | --- | --- | --- | --- |
| `HIP8070` (`HI_1420`, B14) | `G4` `1420,899966` .. `1420,898806` (`4` stk.) | `13,63–26,64` / `1,98–5,45` | **`TERRESTRIAL_DRIFTING_OFF_RFI`:** `OFF_pix_max = 10,80–48,58σ` (`OFF_stack 4,40–25,77σ`) direkte i `ABACAD`-udsnit. | `REJECTED_PROVEN_RFI` |
| `HIP8070` (`HI_1420`, B14) | `G1/G2/G4` `1420,89697–1420,89993` (`5` stk.) | `11,60–22,11` / `3,07–4,41` | **`CROSS_STAR_ZERO_DRIFT_OFF_BIRDIE` (Stage 3B):** `±1,5 kHz` vinge af `gch=232960` (`1420,8984375 MHz`); rå `3/3` OFF-skanninger = `333,10σ`, **`4.825,78σ` (`13.048,22σ` px)**, `218,39σ` + N31 `HIP87558` (`96,19°`, `+49,14d`, `31,3–32,6σ`) & `HIP7078` (`58.033σ`, `-99,5 min`). | `REJECTED_PROVEN_RFI` |
| `HIP60559` (`HI_1420`, B51) | `G4` `1420,017122` | `7,86` / `5,95` | **`CROSS_STAR_TOPOCENTRIC_RFI`:** Match inden for `0,78 kHz` med `HIP71181` (`off16 = 5,22σ`) + rå `3/3` OFF `35,16–38,35σ` @ `1419,997–1420,000 MHz`. | `REJECTED_PROVEN_RFI` |
| `HIP71181` (`HI_1420`, B51) | `G4` `1420,017904` | `11,70` / `5,39` | **`CROSS_STAR_TOPOCENTRIC_RFI` (Stage 3+3B):** Match m. `HIP60559` (`76,4°`, `+99,8d`), `blk g4_off = 13,78σ`, `3/3` rå OFF-udsnit `6,63–7,40σ` (`C1 spec=8,86σ`) & `18,08–21,45σ` @ `1420,000 MHz`. | `REJECTED_PROVEN_RFI` |
| `HIP59406` (`HI_1420`, B51) | `G4` `1420,005088` | `6,88` / `4,05` | **`MULTIWIDE_OFF_SCAN_RFI_COUNTERPART` (Stage 3B):** Rå `3/3` OFF `33,92–40,25σ` @ `1420,0000 MHz`, `D1` lokal OFF-px `6,80σ`, `blk g4_off = 10,60σ > g4_on2 = 7,80σ`, `33 min` fra `HIP60559`. | `REJECTED_PROVEN_RFI` |

*Yderligere `16/16` top sub-gate-haler på tværs af `G1–G4` (`HI_1420` B51 & `CH_3264` B10) blev verificeret (`14` blokeret af OFF-RFI `12,25–82,34σ`, `2` rene sub-tærskel støjhaler) $\rightarrow$ **`0` uafklarede ETI-kandidater (`k = 0`)**.*

---

## 4. Bayesianske Prævalensgrænser — Sub-`0,50 %` All-Sky Gennembrud

| Kohorte | $N_{\mathrm{rå}}$ | $N_{\mathrm{eff}}$ | $k$ | Jeffreys $f_{95}$ | Uniform Bayes $f_{95}$ |
| --- | ---: | ---: | ---: | ---: | ---: |
| `N34_ALL_100_RAW` / `EFF` (`100` DR4-stj.) | `100` | `100,000` / `96,190` | `0` | `1,89769 %` / `1,97191 %` | `2,92252 %` / `3,03533 %` |
| `N34_GBT_L_EFF` / `GBT_S_EFF` / `PARKES_S_EFF` | `30` / `38` / `32` | `28,857` / `36,552` / `30,781` | `0` | `6,38532 %` / `5,08495 %` / `6,00165 %` | `9,54666 %` / `7,66761 %` / `8,99560 %` |
| `CH_G1` / `CH_G2` / `CH_G3` / `CH_G4` | `100` | `89,25` / `100,00` / `97,50` / `98,00` | `0` | `2,12318 %` / `1,89769 %` / `1,94575 %` / `1,93594 %` | `3,26488 %` / `2,92252 %` / `2,99557 %` / `2,98067 %` |
| `N34_ALL_12800_BLOCKS_EFF` | `12.800` | `12.312,320` | `0` | `0,01560 %` | `0,02433 %` |
| `COMBINED_ALLSKY_EXO_HOSTS_EFF` | `137` | `132,589` | `0` | `1,43550 %` | `2,21754 %` |
| `COMBINED_ALLSKY_LBAND_EFF` | `149` | `139,960` | `0` | `1,36055 %` | `2,10281 %` |
| `COMBINED_ALLSKY_SBAND_EFF` (`SUB-0,80%`) | `256` | `248,553` | `0` | **`0,76901 %`** | `1,19326 %` |
| **`COMBINED_ALLSKY_LS_405STAR_RAW` (`SUB-0,50%`)** | **`405`** | **`405,000`** | **`0`** | **`0,47284 %`** | **`0,73515 %`** |
| **`COMBINED_ALLSKY_LS_405STAR_EFF` (`SUB-0,50%`)** | **`405`** | **`388,513`** | **`0`** | **`0,49284 %`** | **`0,76615 %`** |
| **`COMBINED_ALLSKY_LS_45440_BLOCKS_RAW` / `EFF`** | **`45.440`** | `45.440,0` / `43.806,298` | **`0`** | **`0,00423 %` / `0,00438 %`** | `0,00659 %` / `0,00684 %` |
| *(Dobbelt-Regime Reference — Spor N33 Sub-ms)* | *`200`* | *`194,842`* | *`0`* | *`0,97969 %` (`0,95458 %` rå)* | *`1,51803 %`* |

---

## 5. Visuel Inspektion & Endelig Audit

- Alle `6` `300-DPI` PNG-figurer under `figures/` (`fig_n34_01`–`fig_n34_06`) er individuelt visuelt inspiceret, korrigeret og logget i `results/VISUAL_REVIEW_N34.json` (`all_passed: true`).
- Uafhængig ren-stdlib verifikation (`/usr/bin/python3 -S scripts/audit_n34_release.py`, inkl. ikke-rekursiv regression af både Spor N33 og Spor N31): **`N34_GAIA_DR4_405STAR_AUDIT: 12/12 PASSED`**.
