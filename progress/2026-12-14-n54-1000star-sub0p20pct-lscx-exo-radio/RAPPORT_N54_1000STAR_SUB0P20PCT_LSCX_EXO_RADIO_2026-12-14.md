# Spor N54 — Milepælen `1.000` Fin-Kanal Stjerner (`5.683,81 MHz`) under `< 0,20 %` (`0,19901 %` EFF) med Alle `4` GBT-Bånd Under `1,00 %`, `432` C/X (`< 0,50 %`) & `340` Exoplanetværter (`< 0,60 %`, `k = 0`)

**Kampagne-ID:** `SPOR_N54_1000STAR_SUB0P20PCT_LSCX_EXO_RADIO`  
**Dato (UTC):** 2026-12-14 (`15:36:49Z`)  
**Domæne & Datadisciplin:** 100 % Radio-Only (`GBT_C` 4–8 GHz & `GBT_X` 8–12 GHz, `2,794 Hz` opløsning) · 100 % RAM-Only HTTP/HTTPS Range Streaming (`0` HDF5 diskfiler) · Prospektivt forseglet under `zero_forced_negatives: true`  

---

## 1. Hovedkonklusion

**Spor N54** udvider den prospektivt forseglede, blind-låste fin-kanal radio-SETI census fra `900` til **`1.000` stråle-uafhængige stjerner** via **`100` hidtil uberørte nordlige stjerner** (`47` `GBT_C` + `53` `GBT_X`, `600` unikke ABACAD-scanninger, `12.736` rene spektralblokke / `582,91 MHz` ren båndbredde — `40` nye exoplanetværter), udvalgt med streng stråle-uafhængighed (`>= 300"` indbyrdes, min. `340,30"`, og mod alle `900` tidligere finkanal-stjerner fra N11a–N53, min. `404,39"`). Ud af **`19,31 TiB`** (`21,23 TB`) katalogiserede fjernarkiver blev **`74,42 GB`** (`0,351 %`) streamet direkte i RAM via `OrderedDict LRU-1024` uden én eneste lokal `.h5`-fil og analyseret med **Blind-Spot v3** (`G1–G4`):

- **Nul Stage-2 triggere (`0/100` stjerner) & Nul uafklarede kandidater (`k = 0`, `external_contacts_1000 = 0`):** Samtlige `100` stjerner blev afsluttet rent under `zero_forced_negatives: true`. Top-16 sub-tærskel oversigten viser entydigt fast terrestrisk interferens i OFF-scanninger (`9,71σ–121,57σ`) på rang `#1–#12` (`HIP 43970`, `HIP 18907`, `HIP 44001` ved `6.667,46 MHz` / `4.461,91 MHz` / `4.462,51 MHz`), mens de resterende haler `#13–#16` toppede ved `7,325σ–8,361σ` langt under `14,0σ`-porten.
- **2.000-Forsøgs Real-Noise Kalibrering (`100` stille fliser):** **`97,6875 %`** gennemsnitlig 4-kanal genfinding (`G1 = 94,00 %`, `G2 = 99,75 %`, `G3 = 99,00 %`, `G4 = 98,00 %`), **`0,00 %` (`0/400`) Null FPR**, og **`0,00 %`** klassisk 1-bin fuldstændighed (`n_eff = 97,6875` N54-stjerner).
- **Fire Samtidige Historiske Milepæle Overholdt ved `k = 0`:**
  1. **Al-Himmel Fin-Kanal `1.000` Stjerner (`6.120` scanninger, `124.032` blokke, `5.683,81 MHz`, `n_eff = 963,933`):** Jeffreys $f_{95} = \mathbf{0,19901\,\%}$ (`EFF`) / **`0,19184 %`** (`RAW`) — **første gang under `0,20 %` (`1` pr. `500` stjerner)!**
  2. **Alle Fire GBT Radiobånd Enkeltvist Under `1,00 %` (`EFF`):** `L (226) = 0,89681 %`, `S (362) = 0,54628 %`, **`C (218) = 0,90153 %`**, **`X (214) = 0,91747 %`**!
  3. **Kombineret GBT `C+X` (`432` kadencer, `n_eff = 419,981`):** Jeffreys $f_{95} = \mathbf{0,45602\,\%}$ (`EFF`) / `0,70908 %` (`Uniform`) — **under `0,50 %`!**
  4. **Al-Himmel Fin-Kanal Exoplanetværter (`340` værter, `n_eff = 329,904`):** Jeffreys $f_{95} = \mathbf{0,58008\,\%}$ (`EFF`) / `0,90123 %` (`Uniform`) — **under `0,60 %` (`< 1,00 %` selv under flad Uniform prior)!**

---

## 2. Prospektiv Forsegling, Datakvalitetskontrol & RAM-Only Udførelse

Under den indledende produktionskørsel gennemførte `n54_1000star_lscx_exo_analyzer.py` fejlfrit **`99` af `100` stjerner** (`0` triggere) med checkpoints gemt løbende, hvorefter den 97. opførte stjerne **`HIP 49868`** (`GBT_C`, `AGBT23A_999_33_29`) afbrød i `g4_ook_bank_snr` (`ValueError: kth(=-3) out of bounds (1)`). Direkte kontrol af alle 6 HDF5-headere viste, at scanningerne `A1..A3`, `B1`, `C1` alle havde fulde `16` tidsintegrationer `(16, 1, 67108864)`, mens den afsluttende `D1` OFF-scanning (`blc73_guppi_60161_47535_HIP50326_0034.rawspec.0000.h5`) var afkortet til kun `n_t = 1` på fjernserveren.

Uden at ændre én eneste linje i `n54_1000star_lscx_exo_analyzer.py` eller `stage3_n54_forensic_vetting.py`, og mens alle `99` udløserfrie checkpoints forblev bevaret, blev **`HIP 49868`** udelukket som `TRUNCATED_D1_NT_1` og transparent erstattet af den stråle-uafhængige `GBT_C`-stjerne **`HIP 59378`** (`AGBT17B_999_37`, `22,09 pc`, alle 6 scanninger verificeret med `n_t >= 16`). Manifest- og metodelåsen blev derefter genforseglet (`locked_utc = 2026-12-14T15:24:04.996879+00:00`) med uændrede SHA-256 checksums for alle 3 pipeline-scripts, hvorefter den genoptagne kørsel fuldførte `HIP 59378` (`0` triggere), det `2.000`-forsøgs benchmark og Stage 3 rent (`12 m 37 s`, exit `0`). En enkelt stjerne (`TIC 232612416`, `GBT_C`) havde kun ét rent frekvensslab (`64` blokke / `2,9292 MHz`), hvorfor N54's faktiske rene blokantal er **`12.736`** (`582,9108 MHz` ren BW) og det kumulative blokantal for alle `1.000` stjerner er **`124.032` blokke**.

| Parameter | Spor N54 Observation |
| :--- | :--- |
| **Stikprøve & Bånd** | `100` uberørte nordlige stjerner (`47 GBT_C` + `53 GBT_X`), `600` unikke scan-URL'er |
| **Kohorter i N54** | `40` Exoplanetværter (`300 -> 340`) · `60` C/X-Udvidelse (`COHORT_C`) |
| **Stråle-Uafhængighed (Arcsec)** | Min. indbyrdes = `340,30"` · Min. til N11a–N53 `900` stjerner = `404,39"` (`3` kasseret inkl. `HIP 49868`) |
| **Rene Blokke & BW** | `12.736` blokke (`5.952 C` + `6.784 X`) · `582,9108 MHz` (cumulative: `124.032` blokke / `5.683,81 MHz`) |
| **Rådata vs. Streamet i RAM** | `21,23 TB` (`19,31 TiB`) katalogiseret · `74,42 GB` (`0,351 %`) streamet · `0` diskfiler |
| **Afslutning & Lås** | Låst `2026-12-14T15:24:05Z` < Afsluttet `15:36:49Z` · `0` fejl · `0` checkpoints tilbage |

---

## 3. Blind-Spot v3 `2.000`-Forsøgs Real-Noise Kalibrering

Kalibreringen blev kørt direkte på `100` stille frekvensfliser fra Spor N54's data (`400` forsøg pr. signaltype + `400` rene støjforsøg = `2.000` forsøg i alt):

| Testklasse / Morfologi | Kanal | Antal Forsøg | Genfundet | Rate | Klassisk 1-bin Rate |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`NULL_NOISE_FPR`** | Alle (`G1–G4`) | `400` | `0` | **`0,00 %`** (`FPR`) | — |
| **`GAJJAR_PLASMA_10_350HZ`** | `G1` | `400` | `376` | **`94,00 %`** | `0,00 %` |
| **`FINE_CURVED_ORBITAL`** | `G2` | `400` | `399` | **`99,75 %`** | `0,00 %` |
| **`FINE_HARMONIC_COMB`** | `G3` | `400` | `396` | **`99,00 %`** | `0,00 %` |
| **`TEMPORAL_OOK_PACKET_BURST`** | `G4` | `400` | `392` | **`98,00 %`** | `0,00 %` |
| **Samlet 4-Kanal Gennemsnit** | `G1–G4` | `1.600` (`+400 NULL`) | `1.563` | **`97,6875 %`** (`n_eff = 97,6875`) | **`0,00 %`** |

---

## 4. Stage-2 Nul-Trigger Kontrol & Top-16 Sub-Tærskel Oversigt (`N54_TOP16_FORENSIC_VETTING.csv`)

| Rang | Stjerne | Bånd / Kanal | Frekvens (`MHz`) | `ON 2nd (σ)` | `OFF max (σ)` | Forklaring / Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| **`1`** | `HIP 43970` | `GBT_C` / `G4` | `6.667,4599` | `76,281` | **`89,070`** | `SUB_GATE_NOISE_TAIL` (metanol-bånd OFF-domineret RFI) |
| **`2`** | `HIP 18907` | `GBT_C` / `G4` | `4.461,9141` | `59,860` | **`103,367`** | `SUB_GATE_NOISE_TAIL` (`4,462 GHz` fast OFF-RFI) |
| **`3`** | `HIP 18907` | `GBT_C` / `G1` | `4.461,9140` | `49,718` | **`87,598`** | `SUB_GATE_NOISE_TAIL` (samme OFF-RFI) |
| **`4`** | `HIP 44001` | `GBT_C` / `G4` | `6.667,4600` | `41,918` | **`29,890`** | `SUB_GATE_NOISE_TAIL` (`>= 6,0σ` OFF-veto) |
| **`5–12`** | `HIP 18907`/`43970`/`44001` | `GBT_C` / `G1–G4` | `4.461,91–6.667,46` | `9,235–40,504` | **`9,708–121,566`** | `SUB_GATE_NOISE_TAIL` (alle OFF-vetoed `>= 6,0σ` / `< 14σ`) |
| **`13–14`** | `HIP 43970` / `HIP 61212` | `GBT_C` / `G1` | `4.462,5054` | `8,361` / `7,869` | `0,000` | `SUB_GATE_NOISE_TAIL` (under `14,0σ`-porten) |
| **`15–16`** | `HIP 83207` / `HIP 22498` | `X` / `C` (`G3`) | `8.667,46` / `6.666,57` | `7,571` / `7,325` | `6,255` / `5,020` | `SUB_GATE_NOISE_TAIL` (rene termiske støjhaler `< 14,0σ`) |

---

## 5. Samlet `1.000`-Stjerners Fin-Kanal Census & Dual-Regime Syntese (`N54_STAGE3_SUMMARY.json`)

| Kohorte | `N_raw` | `N_eff` | `k` (Uafklarede) | Jeffreys 95 % $f_{95}$ | Uniform 95 % $f_{95}$ | Status / Milepæl |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`N54_ALL_100_EFF` (kun N54)** | `100` | `97,688` | `0` | **`1,94206 %`** | `2,98996 %` | Rå: `1,89769 %` (J) / `2,92252 %` (U) |
| **`N54_EXO_HOSTS_EFF` (N54 exo)** | `40` | `39,075` | `0` | **`4,76667 %`** | `7,20275 %` | `40` nye exoplanetværter |
| **`N54_GBT_C_EFF` / `N54_GBT_X_EFF`** | `47` / `53` | `45,913` / `51,774` | `0` | `4,07524 %` / `3,62456 %` | `6,18609 %` / `5,51838 %` | N54 båndopdeling |
| **`N54_BLOCKS_12800_EFF`** | `12.736` | `12.441,480` | `0` | **`0,01544 %`** | `0,02407 %` | `12.736` rene N54-blokke |
| **`CH_G1` / `CH_G2` / `CH_G3` / `CH_G4`** | `100` | `94,00–99,75` | `0` | `1,90239–2,01727 %` | `2,92966–3,10420 %` | Alle 4 Blind-Spot v3 kanaler |
| **`COMBINED_NORTH_GBT_EFF`** | `889` | `856,394` | `0` | **`0,22396 %`** | `0,34879 %` | Samlet Nord (GBT) |
| **`COMBINED_SOUTH_PARKES_EFF`** | `111` | `107,540` | `0` | **`1,76612 %`** | `2,72229 %` | Samlet Syd (Parkes) |
| **`COMBINED_ALLSKY_LBAND_EFF`** | `226` | `212,962` | `0` | **`0,89681 %`** | `1,39037 %` | **L-bånd `< 1,00 %`** |
| **`COMBINED_ALLSKY_SBAND_EFF`** | `362` | `350,389` | `0` | **`0,54628 %`** | `0,84892 %` | **S-bånd `< 1,00 %`** |
| **`COMBINED_ALLSKY_CBAND_EFF`** | `218` | `211,841` | `0` | **`0,90153 %`** | `1,39764 %` | **C-bånd `< 1,00 %` (ny!)** |
| **`COMBINED_ALLSKY_XBAND_EFF`** | `214` | `208,139` | `0` | **`0,91747 %`** | `1,42220 %` | **X-bånd `< 1,00 %` (ny!)** |
| **`COMBINED_ALLSKY_CXBAND_EFF`** | **`432`** | `419,981` | `0` | **`0,45602 %`** | **`0,70908 %`** | **Kombineret C+X (`< 0,50 %`)** |
| **`COMBINED_ALLSKY_EXO_FINE_EFF`** | **`340`** | `329,904` | `0` | **`0,58008 %`** | **`0,90123 %`** | **Exoplaneter (`< 0,60 %` J / `< 1,00 %` U)** |
| **`COMBINED_ALLSKY_LSCX_1000STAR_EFF`** | **`1.000`** | `963,933` | `0` | **`0,19901 %`** | **`0,30998 %`** | **Al-Himmel Fin-Kanal `1.000` (`< 0,20 %`!)** |
| **`COMBINED_BLOCKS_124096_EFF`** | `124.032` | `119.818,578` | `0` | **`0,00160 %`** | `0,00250 %` | `5.683,81 MHz` ren båndbredde |
| *Til sammenligning: `N52` Sub-ms (`610`)* | *`610`* | *`593,385`* | *`0`* | ***`0,32303 %`*** | *`0,50274 %`* | *Komplet sub-ms (`349,525 µs`)* |

---

## 6. Visuel Dokumentation (`6/6` Godkendte 300-DPI Figurer)

Alle seks figurer i `figures/` er inspiceret enkeltvist efter endelig rendering (`VISUAL_REVIEW_N54.json`: `all_passed: true`):
1. `fig1_n54_1000star_sky_and_bands.png` — Al-himmel kort over `1.000` fin-kanal stjerner (`900` tidl. + `100` N54 inkl. `40` exoplanetværter).
2. `fig2_n54_2000trial_benchmark_and_rfi.png` — `2.000`-forsøgs Blind-Spot v3 kalibrering (`97,6875 %`) & `100` stille flisers signaladskillelse.
3. `fig3_n54_on_off_channel_diagnostics.png` — Empirisk RFI-belægning (`0,0086 %–0,0092 %` median over `12.736` blokke) & Top-16 ON vs. OFF diagnosticering.
4. `fig4_n54_top16_and_forensic_vetting.png` — Dynamiske vandfald over alle 6 ABACAD-scanninger for Top-4 halerne (`0` triggere).
5. `fig5_n54_1000star_lscx_trajectory.png` — Al-himmel `1.000`-stjerners progression (`0,19901 %`) + alle 4 GBT-bånd `< 1,00 %` & C+X `< 0,50 %`.
6. `fig6_n54_dual_regime_1000fine_610subms_synthesis.png` — Dual-regime radio-syntese (`1.000` fin-kanal @ `0,19901 %` vs. `610` sub-ms @ `0,32303 %`, samlet `1.610` kadencer ved `k = 0`).
