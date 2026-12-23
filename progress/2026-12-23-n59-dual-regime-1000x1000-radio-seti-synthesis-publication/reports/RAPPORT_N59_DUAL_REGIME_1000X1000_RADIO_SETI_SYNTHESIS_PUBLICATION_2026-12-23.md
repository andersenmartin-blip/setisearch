# Rapport — Spor N59: Dual-Regime `1.000 + 1.000` Radio-SETI Hovedsyntese & Publikationspakke (`N11A–N58`, `k = 0`)

- **Kampagne-ID:** `SPOR_N59_DUAL_REGIME_1000X1000_RADIO_SETI_SYNTHESIS_PUBLICATION`
- **Dato:** 23. december 2026
- **Blindlåst (UTC):** `2026-12-23T18:21:59.009525+00:00` (prospektivt forseglet før produktionskørsel)
- **Afsluttet (UTC):** `2026-12-23T18:22:05.620929+00:00` (syntese) · `2026-12-23T18:22:06.703071+00:00` (Stage 3 tabeller)
- **Principper:** `100 %` radio (`GBT` L/S/C/X + `Parkes/Murriyang` S), `100 %` offline-reproducerbar, `zero_forced_negatives: true`, `external_contacts = 0`

---

## 1. Resumé i almindeligt sprog

Med **Spor N59** samler og udgiver vi hele vores radio-SETI-program fra **37 afsluttede kampagner (`N11A–N58`)** i én fuldt kontrolleret, publikationsklar hovedsyntese. To fuldstændig symmetriske kortlægninger på hver **1.000 uafhængige stjerner** er nu lukket med **nul uafklarede signaler (`k = 0`)**:

1. **Fin-kanal (`2,794 Hz`, `16` kampagner `N11A–N54` + `4` dybdeforundersøgelser `N40, N41, N43, N44`):** `1.000` unikke stjerner, `1.020` kadenser, `6.120` skanninger, `124.032` rene blokke, `5.683,81 MHz` radiostille båndbredde (`G1–G4`: plasma-udtværede pulser, krumme drift, fine frekvenskamme, OOK-pakker).
2. **Sub-millisekund (`349,525 µs`, `375 MHz`, `13` kampagner `N23–N57` + `4` dybdeforundersøgelser `N46, N49, N52, N58`):** `1.000` unikke stjerner, `1.020` kadenser, `6.120` skanninger, **`205.353.123.840` rå spektrogram-pixels** (`P1–P4`: FFT-toner, dispergerede/anti-dispergerede bursts, digitale pakker, aperiodisk PPM).

Samlet på tværs af **2.040 kadenser (12.240 skanninger)** blev samtlige **158 Stage 2-triggere (`81` fin-kanal + `77` sub-ms)** deterministisk opklaret med objektive radiokriterier (`k = 0`). Når dubletter mellem de to regimer fjernes — **`692`** eksakte navne-matches plus **`1`** astrometrisk match inden for `60"` (**`TIC332064670 = HIP43587` @ `0,87"`**) — dækker programmet **`1.307` unikke stjerner** på hele himlen (**`1.171` nord / GBT**, **`136` syd / Parkes**, **`588` bekræftede exoplanetværter**), heraf **`693` stjerner dækket i begge regimer** (`331` exoplanetværter).

---

## 2. Hovedresultater & Bayesianske `95 %` øvre grænser (`k = 0`)

End-to-end injektionskalibrering omfatter **`56.600` forsøg** ved **`0,00 %` Null FPR**: fin-kanal (`30.600` forsøg, vægtet middelgenkaldelse **`95,236 %`**; median `EIRP = 458,548 GW`, min. `2,807 GW`, p90 `9.932,362 GW`) og sub-ms (`26.000` forsøg, vægtet middelgenkaldelse **`97,288 %`**; median `E_iso = 2.751,751 TJ`, min. `8,702 TJ`, p90 `124.097,787 TJ`).

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` | Uniform `f_95` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Forenet All-Sky (Unikke, Rå)** | `1.307` | `1.307,000` | `0` | **`0,14682 %`** | `0,22877 %` |
| **Forenet All-Sky (Unikke, Eff.)** | `1.307` | `1.264,812` | `0` | **`0,15171 %`** | `0,23639 %` |
| **Fin-kanal `1.000` (Rå / Eff.)** | `1.000` | `963,933` | `0` | `0,19184 %` / **`0,19901 %`** | `0,29883 %` / `0,30998 %` |
| **Sub-ms `1.000` (Rå / Eff.)** | `1.000` | `971,510` | `0` | `0,19184 %` / **`0,19746 %`** | `0,29883 %` / `0,30757 %` |
| **Dual-Regime Fællesmængde (Eff.)** | `693` | `668,006` | `0` | **`0,28701 %`** | `0,44679 %` |
| **Forenede Exoplanetværter (Eff.)** | `588` | `569,020` | `0` | **`0,33683 %`** | `0,52417 %` |
| **Dual-Regime Exoplanetværter (Eff.)** | `331` | `319,062` | `0` | **`0,59972 %`** | `0,93162 %` |
| Fin-kanal Exoplanetværter | `340` | `329,904` | `0` | `0,58008 %` | `0,90123 %` |
| Sub-ms Exoplanetværter | `576` | `559,064` | `0` | `0,34282 %` | `0,53346 %` |
| Fin-kanal GBT C+X | `432` | `419,981` | `0` | `0,45602 %` | `0,70908 %` |
| Sub-ms GBT C+X | `454` | `441,771` | `0` | `0,43359 %` | `0,67430 %` |
| Fin-kanal GBT `L / S / C / X` | `226/362/218/214` | — | `0` | `0,89681 / 0,54628 / 0,90153 / 0,91747 %` | Alle `< 1,43 %` |
| Sub-ms GBT `L / S / C / X` | `231/207/215/259` | — | `0` | `0,85323 / 0,95151 / 0,91288 / 0,75809 %` | Alle `< 1,48 %` |
| Syd Parkes (Fin / Sub-ms) | `111` / `108` | `107,540` / `105,190` | `0` | `1,76612 %` / `1,80513 %` | `2,72229 %` / `2,78168 %` |
| Afstandsskaller Forenet (`≤10/25/50/100 pc`) | `132/660/945/1.081` | — | `0` | `1,48949 / 0,30016 / 0,20975 / 0,18340 %` | `2,30011–0,28569 %` |

**Nøgleresultat:** Alle **8 enkeltbånds GBT-kohorter (`L, S, C, X` i begge regimer)** ligger uafhængigt under **`1,00 %`** Jeffreys `f_95`, og den samlede union (`0,15171 %` eff. / `0,14682 %` rå) matcher størrelsen af de største klassiske smalbåndskortlægninger (*Price et al. 2020*, `1.327` stjerner, `~0,14 %`), men for ikke-klassiske, informationsbærende og sub-millisekund signaltyper ved ca. `20×` lavere median `EIRP` i fin-kanalsregimet.

---

## 3. Publikationspakke, Tabeller & Figurer

- **8-siders Preprint PDF (Chromium, visuelt verificeret s. 1–8):** `publication/ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.pdf` (`2.898.347 B`)
- **LaTeX-kilde (AAS/AJ-struktureret):** `publication/ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.tex` (`23.961 B`)
- **Deterministisk arXiv-bundt:** `publication/arxiv_submission_andersen2026_radio_dual_regime_n59.tar.gz` (`2.463.424 B`; `00README.XXX` + `.tex` + `6` PNG-figurer)
- **5 Maskinlæsbare AAS/VizieR-tabeltrioer (`15` filer i `.csv`, binær `.fits`, og `.mrt` + `VizieR_ReadMe.txt` + `DATA_AVAILABILITY_AND_REPRODUCIBILITY.md`):**
  1. `table1_fine_channel_1000star_catalog` (`1.000` rækker, `18` kolonner, FITS verificeret)
  2. `table2_subms_1000star_catalog` (`1.000` rækker, `18` kolonner, FITS verificeret)
  3. `table3_unified_unique_and_dual_regime_master` (`1.307` rækker, `18` kolonner, FITS verificeret)
  4. `table4_campaign_lineage_37campaigns` (`37` rækker, `14` kolonner, FITS verificeret)
  5. `table5_bayesian_constraints_and_eirp_grid` (`59` rækker, `7` kolonner, FITS verificeret)
- **6 Publikationsfigurer (300 DPI PNG, alle visuelt godkendt i `VISUAL_REVIEW_N59.json`):** `fig01` (all-sky Mollweide), `fig02` (kampagnevækst & `f_95`-konvergens), `fig03` (blind-spot kalibrering & `158/158` forensik), `fig04` (`EIRP`/`E_iso`-grænser & litteratur), `fig05` (4-bånds GBT- & exoplanetsymmetri), `fig06` (Venn-overlap & afstandsskaller).

---

## 4. Naturlige næste skridt

Den største tilbageværende statistiske asymmetri i programmet er **sydhimlen (Parkes/Murriyang S-bånd)**: kun `111` fin-kanal stjerner (`f_95 = 1,76612 %`) og `108` sub-ms stjerner (`f_95 = 1,80513 %`) mod henholdsvis `889` og `892` nordlige GBT-stjerner (`~0,22 %`). Et oplagt **Spor N60** er derfor en ren sydhimmel-udvidelse (`Parkes/Murriyang` `108/111 → 200+` stjerner for sub-`1,00 %` sydlig grænse) eller udvidelse af den strenge **dual-regime fællesmængde (`693 → 1.000`)**.
