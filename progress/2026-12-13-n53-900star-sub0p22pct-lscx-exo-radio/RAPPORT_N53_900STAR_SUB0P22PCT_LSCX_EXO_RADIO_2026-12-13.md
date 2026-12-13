# Spor N53A — Udvidelse af Al-Himmel Fin-Kanal Radio-SETI Census til `900` Stjerner (`5.100,90 MHz`) under `< 0,225 %` (`0,22142 %` EFF) med `300` Exoplanetværter & `332` C/X-Stjerner (`k = 0`)

**Kampagne-ID:** `SPOR_N53_900STAR_SUB0P22PCT_LSCX_EXO_RADIO`  
**Dato (UTC):** 2026-12-13 (`20:33:23Z`)  
**Domæne & Datadisciplin:** 100 % Radio-Only (`GBT_C` 4–8 GHz & `GBT_X` 8–12 GHz, `2,794 Hz` opløsning) · 100 % RAM-Only HTTP/HTTPS Range Streaming (`0` HDF5 diskfiler) · Prospektivt forseglet under `zero_forced_negatives: true`  

---

## 1. Hovedkonklusion

**Spor N53A** gennemførte en prospektivt forseglet, blind-låst fin-kanal radio-SETI gennemlysning af **`100` hidtil uberørte nordlige stjerner** (`56` `GBT_C` + `44` `GBT_X`, `600` unikke ABACAD-scanninger, `12.800` rene spektralblokke, `585,84 MHz` ren båndbredde), udvalgt med streng stråle-uafhængighed (`>= 300"` til både hinanden, min. `2.482,53"`, og alle `800` tidligere fin-kanal stjerner fra Spor N37–N50, min. `1.033,27"`). Ud af et fjernkatalog på **`18,9363 TiB`** (`20,82 TB`) blev **`74,9988 GB`** (`0,36 %`) streamet selektivt i RAM uden én eneste lokal `.h5`-fil og analyseret af **Blind-Spot v3** (`G1` Gajjar plasma, `G2` parabolsk dechirp, `G3` fin-kanal harmonisk kam, `G4` temporal OOK/packet burst):

- **Nul Stage-2 triggere (`0/100` stjerner) & Nul uafklarede kandidater (`k = 0`, `external_contacts_900 = 0`):** Alle `100` nye stjerner er rent afsluttet uden tvangsfremsatte afvisninger (`zero_forced_negatives: true`). Alle stærke smalbåndstoppe i Top-16 oversigten (`#1–#8`: `HIP 49809` ved `6.667,49 MHz`, `HIP 64725` ved `4.461,91 MHz`, `HIP 1086` ved `8.666,02 MHz`) blev automatisk afvist før Stage-2 på grund af tilsvarende stærk terrestrisk interferens i de samtidige OFF-scanninger (`21,0σ` til `1.761,3σ`), mens rene støjhaler (`#10–#16`) toppede ved `<= 7,491σ` langt under `14,0σ`-porten.
- **2.000-Forsøgs Real-Noise Kalibrering (`100` stille fliser):** Mean 4-kanal genfindelsesrate på **`96,8125 %`** (`G1 = 90,75 %`, `G2 = 100,00 %`, `G3 = 99,00 %`, `G4 = 97,50 %`), **`0,00 %` (`0/400`) falsk positiv rate (`NULL`)**, og **`0,00 %`** klassisk 1-bin fuldstændighed på samme fysiske signaler — hvilket giver `n_eff = 96,8125` effektive N53-stjerner.
- **Tre Historiske Kumulative Milepæle (`k = 0` over hele fin-kanal-kampagnen):**
  1. **Al-Himmel Fin-Kanal L+S+C+X (`900` stjerner, `5.520` scanninger, `111.296` blokke, `5.100,90 MHz`, `n_eff = 866,245`):** Jeffreys $f_{95} = \mathbf{0,22142\,\%}$ (`Uniform 0,34483 %`, `rå 0,21313 %` — **bryder under `0,225 %`!**)
  2. **Al-Himmel Fin-Kanal Exoplanetværter (`300` værter, `n_eff = 290,829`, `k = 0`):** Jeffreys $f_{95} = \mathbf{0,65769\,\%}$ (`Uniform 1,02129 %` — **under `0,66 %`!**)
  3. **Kombineret Fin-Kanal GBT C+X (`332` kadencer = `171` C + `161` X, `n_eff = 322,293`, `k = 0`):** Jeffreys $f_{95} = \mathbf{0,59372\,\%}$ (`Uniform 0,92235 %` — **bryder både `< 0,60 %` Jeffreys og `< 1,00 %` Uniform!**)

---

## 2. Prospektiv Forsegling, Udvalg & RAM-Only Udførelse

Før produktionskørslen blev hele manifestet (`n53_100star_900lscx_exo_manifest.json`, SHA-256 `4f263593b6bb...`) og alle tre analyse-scripts forseglet med SHA-256 i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` den `2026-12-13T16:05:10.258659+00:00` — efter en bestået 4-stjerners dry-run (`8 m 59 s`, `recall = 93,75 %`, `null_fpr = 0,00 %`, `0` Stage-3 triggere) og fuldstændig oprydning af midlertidige filer.

| Parameter | Spor N53A Observation |
| :--- | :--- |
| **Stikprøve & Bånd** | `100` uberørte nordlige stjerner (`56 GBT_C` + `44 GBT_X`), `600` unikke scan-URL'er |
| **Stjernekohorter i N53** | `16` Cross-Regime Exo+C/X (`COHORT_A`) · `30` Exoplanetværter (`COHORT_B`) · `54` C/X-Udvidelse (`COHORT_C`) |
| **Exoplanetværter & Sub-ms Overlap** | `46` nye exoplanetværter (`254 -> 300`) · `24` stjerner med kryds-regime sub-ms-dækning |
| **Stråle-Uafhængighed (Arcsec)** | Min. indbyrdes afstand = `2.482,53"` · Min. til N37–N50 `800` stjerner = `1.033,27"` (`2` kasseret `< 300"`) |
| **Rådata vs. Streamet i RAM** | `18,9363 TiB` (`20,82 TB`) katalogiseret · `74,9988 GB` (`0,36 %`) streamet · `0` diskfiler |
| **Produktionstid & Afslutning** | `16.081,25 s` (`4 t 28 m 01 s`, `--workers 4`) · afsluttet `2026-12-13T20:33:23Z` · `0` fejl |

---

## 3. Blind-Spot v3 `2.000`-Forsøgs Real-Noise Kalibrering

Kalibreringen blev udført direkte på `100` empirisk udtrukne stille frekvensfliser fra selve Spor N53-dataene (`400` forsøg pr. signaltype + `400` rene støjforsøg = `2.000` forsøg i alt):

| Testklasse / Morfologi | Kanal | Antal Forsøg | Genfundet | Rate | Klassisk 1-bin Rate |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`NULL_NOISE_FPR`** | Alle (`G1–G4`) | `400` | `0` | **`0,00 %`** (`FPR`) | — |
| **`GAJJAR_PLASMA_10_350HZ`** | `G1` | `400` | `363` | **`90,75 %`** | `0,00 %` |
| **`FINE_CURVED_ORBITAL`** | `G2` | `400` | `400` | **`100,00 %`** | `0,00 %` |
| **`FINE_HARMONIC_COMB`** | `G3` | `400` | `396` | **`99,00 %`** | `0,00 %` |
| **`TEMPORAL_OOK_PACKET_BURST`** | `G4` | `400` | `390` | **`97,50 %`** | `0,00 %` |
| **Samlet 4-Kanal Gennemsnit** | `G1–G4` | `1.600` (`+400 NULL`) | `1.549` | **`96,8125 %`** (`n_eff = 96,8125`) | **`0,00 %`** |

---

## 4. Stage-2 Nul-Trigger Kontrol & Top-16 Sub-Tærskel Oversigt (`N53_TOP16_FORENSIC_VETTING.csv`)

Ikke én eneste stjerne passerede de forseglede Stage-2 porte (`ON 2. laveste >= 14,0σ` for `G1–G3` eller `>= 6,8σ` for `G4` uden OFF-veto ved `>= 6,0σ`). De 16 højeste ikke-triggende kandidathaler forklares fuldt ud af to rene fænomener:

| Rang | Stjerne | Bånd / Kanal | Frekvens (`MHz`) | `ON 2nd (σ)` | `OFF max (σ)` | Forklaring / Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| **`1`** | `HIP 49809` | `GBT_C` / `G1` | `6.667,4935` | `264,600` | **`1.761,292`** | `SUB_GATE_NOISE_TAIL` (metanol-bånd fast RFI i OFF) |
| **`2`** | `HIP 49809` | `GBT_C` / `G2` | `6.667,4933` | `153,813` | **`808,409`** | `SUB_GATE_NOISE_TAIL` (samme OFF-dominerede RFI) |
| **`3`** | `HIP 64725` | `GBT_C` / `G4` | `4.461,9141` | `65,260` | **`88,281`** | `SUB_GATE_NOISE_TAIL` (`4,462 GHz` fast OFF-RFI) |
| **`4`** | `HIP 49809` | `GBT_C` / `G3` | `6.667,4881` | `51,346` | **`85,693`** | `SUB_GATE_NOISE_TAIL` (fast OFF-RFI) |
| **`5`** | `HIP 1086` | `GBT_X` / `G4` | `8.666,0157` | `29,123` | **`21,000`** | `SUB_GATE_NOISE_TAIL` (`8,666 GHz` fast OFF-RFI) |
| **`6–8`** | `HIP 64725` / `HIP 1086` | `C/X` / `G1–G2` | `4.461,91` / `8.666,02` | `15,746–28,792` | **`21,362–94,553`** | `SUB_GATE_NOISE_TAIL` (alle OFF-vetoed `>= 6,0σ`) |
| **`9`** | `HIP 1086` | `GBT_X` / `G2` | `8.666,0157` | `11,902` | `0,000` | `SUB_GATE_NOISE_TAIL` (`< 14,0σ` gate) |
| **`10–16`** | `TIC 262715204` m.fl. | `C/X` / `G3–G4` | `4.461,89–8.667,30` | `7,137–7,491` | `3,845–5,853` | `SUB_GATE_NOISE_TAIL` (rene termiske støjhaler `< 14,0σ`) |

---

## 5. Samlet `900`-Stjerners Fin-Kanal Census & Dual-Regime Syntese (`N53_STAGE3_SUMMARY.json`)

| Kohorte | `N_raw` | `N_eff` | `k` (Uafklarede) | Jeffreys 95 % $f_{95}$ | Uniform 95 % $f_{95}$ | Status / Milepæl |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`N53_ALL_100_EFF` (kun N53)** | `100` | `96,812` | `0` | **`1,95939 %`** | `3,01630 %` | Rå: `1,89769 %` (J) / `2,92252 %` (U) |
| **`N53_EXO_HOSTS_EFF` (N53 exo)** | `46` | `44,534` | `0` | **`4,19808 %`** | `6,36739 %` | `46` nye exoplanetværter |
| **`N53_CROSSREGIME_EFF`** | `24` | `23,235` | `0` | **`7,85206 %`** | `11,62772 %` | Kryds-regime m. sub-ms |
| **`N53_GBT_C_EFF` / `N53_GBT_X_EFF`** | `56` / `44` | `54,215` / `42,598` | `0` | `3,46500 %` / `4,38356 %` | `5,28102 %` / `6,64058 %` | N53 båndopdeling |
| **`N53_BLOCKS_12800_EFF`** | `12.800` | `12.392,000` | `0` | **`0,01550 %`** | `0,02417 %` | `12.800` rene N53-blokke |
| **`CH_G1` / `CH_G2` / `CH_G3` / `CH_G4`** | `100` | `90,75–100,00` | `0` | `1,89769–2,08855 %` | `2,92252–3,21089 %` | Alle 4Blind-Spot v3 kanaler |
| **`COMBINED_NORTH_GBT_EFF`** | `789` | `758,706` | `0` | **`0,25276 %`** | `0,39355 %` | Samlet Nord (GBT) |
| **`COMBINED_SOUTH_PARKES_EFF`** | `111` | `107,540` | `0` | **`1,76612 %`** | `2,72229 %` | Samlet Syd (Parkes) |
| **`COMBINED_ALLSKY_LBAND_EFF`** | `226` | `212,962` | `0` | **`0,89681 %`** | `1,39037 %` | Alle L-bånd (`< 0,90 %`) |
| **`COMBINED_ALLSKY_SBAND_EFF`** | `362` | `350,389` | `0` | **`0,54628 %`** | `0,84892 %` | Alle S-bånd (`< 0,55 %`) |
| **`COMBINED_ALLSKY_CBAND_EFF`** | `171` | `165,928` | `0` | **`1,14917 %`** | `1,77862 %` | Alle C-bånd |
| **`COMBINED_ALLSKY_XBAND_EFF`** | `161` | `156,365` | `0` | **`1,21890 %`** | `1,88567 %` | Alle X-bånd |
| **`COMBINED_ALLSKY_CXBAND_EFF`** | **`332`** | `322,293` | `0` | **`0,59372 %`** | **`0,92235 %`** | **Kombineret C+X (`< 0,60 %` J & `< 1,00 %` U)** |
| **`COMBINED_ALLSKY_EXO_FINE_EFF`** | **`300`** | `290,829` | `0` | **`0,65769 %`** | `1,02129 %` | **Exoplanet-milepæl `300` (`< 0,66 %`)** |
| **`COMBINED_ALLSKY_LSCX_900STAR_EFF`** | **`900`** | `866,245` | `0` | **`0,22142 %`** | **`0,34483 %`** | **Al-Himmel Fin-Kanal `900` (`< 0,225 %`)** |
| **`COMBINED_BLOCKS_111296_EFF`** | `111.296` | `107.377,098` | `0` | **`0,00179 %`** | `0,00279 %` | `5.100,90 MHz` ren båndbredde |
| *Til sammenligning: `N52` Sub-ms (`610`)* | *`610`* | *`593,385`* | *`0`* | ***`0,32303 %`*** | *`0,50274 %`* | *Komplet sub-ms (`349,525 µs`)* |

---

## 6. Visuel Dokumentation (`6/6` Godkendte 300-DPI Figurer)

Alle seks figurer i `figures/` blev inspiceret enkeltvist efter endelig rendering (`VISUAL_REVIEW_N53.json`: `all_passed: true`):
1. `fig1_n53_900star_sky_and_bands.png` — Al-himmel fordeling af `900` fin-kanal stjerner + N53 C/X & `46` exoplanetværter.
2. `fig2_n53_2000trial_benchmark_and_rfi.png` — `2.000`-forsøgs Blind-Spot v3 kalibrering (`96,8125 %`) & `111.296` båndfordeling.
3. `fig3_n53_on_off_channel_diagnostics.png` — Empirisk RFI-belægning (`0,0086 %–0,0093 %` median) & ON vs. OFF Top-16 diagnosticering.
4. `fig4_n53_top16_and_forensic_vetting.png` — Top-16 sub-tærskel vandfald & båndfordelte spidsværdier.
5. `fig5_n53_900star_lscx_trajectory.png` — Historisk fin-kanal $f_{95}$-kurve (`N37 -> N53`, `0,22142 %` EFF).
6. `fig6_n53_dual_regime_900fine_610subms_synthesis.png` — Dual-regime radio-syntese (`900` fin-kanal @ `0,22142 %` vs. `610` sub-ms @ `0,32303 %`).
