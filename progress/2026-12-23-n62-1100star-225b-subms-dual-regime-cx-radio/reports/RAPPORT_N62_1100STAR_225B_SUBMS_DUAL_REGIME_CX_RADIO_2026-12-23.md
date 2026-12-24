# Spor N62: Symmetrisk `1.100 × 1.100` Dual-Regime Sub-Millisekund Radio-SETI (`225,49 Mia.` Pixels, `< 0,180 %`, `797` Dual-Regime `< 0,250 %`)

- **Kampagne:** `SPOR_N62_1100STAR_225B_SUBMS_DUAL_REGIME_CX_RADIO`
- **Dato:** 23.–24. december 2026 (`locked_utc = 2026-12-23T22:49:07.684327+00:00`, `completed_utc = 2026-12-24T00:12:20.893734+00:00`)
- **Metodik:** 100 % radio, 100 % RAM-streaming (`24.808 GiB` analyseret + `8.865 GiB` Stage 3 forensik = `33.673 GiB` strømmet over HTTP Range fra `3,216.912 GiB` rå; `0` `.h5`/`.fil`-filer på disk), prospektivt blindlåst (`zero_forced_negatives: true`)
- **Nye mål:** **`100` dual-regime stjerner** hentet fra vores eksisterende fin-kanal-katalog (`N59_FINE_1000_CATALOG.csv`): **`49 GBT_C + 36 GBT_X` (`85` C/X) + `15` ultra-nære `GBT_S`** (bl.a. `GJ 244 / Sirius` @ `2.6 pc`, `GJ 380` @ `4.9 pc`), heraf `4` exoplanetværter, `600` unikke `.0001.h5`/`.8.0001.h5` `ABACAD`-skanninger (`min_sep_prior = 852.97"`, `min_sep_internal = 975.63"`).
- **Resultat:** **`3/3` Stage 2-triggere objektivt bevist som jordbunden RFI via `S6_R4_0002_CARRIER` (`OFF = 1,465.76σ` / `13,517.64σ`) → `unresolved_eti_stars_n62 = 0`, `external_contacts = 0` (`k = 0`)!**

---

## 1. Hovedkonklusion i almindeligt sprog

Efter **Spor N60–N61** bragte vores fin-kanal-søgning (`2.8–3.8 Hz`) op på **`1.100` stjerner** (`k = 0`), var vores hurtige sub-millisekund-søgning (`349.525 µs`, `375 MHz`) på `1.000` stjerner. **Spor N62** lukker symmetrien tilbage til eksakt **`1.100 Fin-Kanal × 1.100 Sub-ms`** (`6.720 + 6.720 = 13.440` scanninger!) ved at observere **`100` hidtil ubehandlede sub-ms-stjerner**, hvoraf samtlige `100/100` allerede var undersøgt i fin-kanal!

### Fem nye historiske `k = 0` milepæle (Jeffreys 95 % øvre grænse)

- **All-Sky Sub-ms (`1.100` stjerner, `6.720` scanninger, `225.485.783.040` rå pixels, `k = 0`):** **`0.17944 %` `EFF`** (`< 0.180 %`!) / **`0.17442 %` `RAW`**
- **Dual-Regime Krydsfelt (`797` unikke stjerner målt i *både* Fin-Kanal *og* Sub-ms, `k = 0`):** **`0.24919 %` `EFF`** (`< 0.250 %`!)
- **Rene Sub-ms (`≤ 80 %` RFI, `1.001` stjerner, `k = 0`):** **`0.19706 %` `EFF`** (`< 0.200 %`!) (`98/100` N62-stjerner lå `≤ 80 %` RFI; `GJ244` @ `80.63 %` og `HIP19849` @ `92.76 %` er ærligt talt med som `> 80 %` RFI!)
- **Nord GBT Sub-ms (`992` stjerner, `k = 0`):** **`0.19899 %` `EFF`** (`< 0.200 %`!)
- **Eksakt `1.100 × 1.100` Symmetri:** Fin-Kanal `1.100` (`0.18080 %` `EFF`, N61) og Sub-ms `1.100` (`0.17944 %` `EFF`, N62) side om side over **`1.403` unikke All-Sky Union-stjerner** (`0.14130 %` `EFF`, større end *Price et al. 2020*!).

---

## 2. Kalibrering (`2.000` Real-Sky Forsøg på `GBT_C + GBT_X + GBT_S`)

Benchmarken brugte `3` autentiske stille N62-`OFF`-fliser: `HIP106481` (`GBT_C`, `0.00 %` RFI), `HIP75253` (`GBT_X`, `0.00 %` RFI) og `GJ1245AC` (`GBT_S`, `17.68 %` RFI).

| Kanal | Forsøg | N62 Genfinding | Klassisk `18 s` |
|---|---:|---:|---:|
| **`P1_PERIODIC_BEACON_FFT`** | 400 | **`95.25 %`** | `0.00 %` |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | 400 | **`98.25 %`** | `0.00 %` |
| **`P3_SUBBAND_DIGITAL_PACKET`** | 400 | **`99.50 %`** | `0.00 %` |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | 400 | **`97.75 %`** | `0.00 %` |
| **4-kanals middelværdi** | 1,600 | **`97.688 %`** | `0.00 %` |
| **`NULL_NOISE_FPR`** | 400 | **`0.00 %` (`0/400`)** | `0.00 %` |

---

## 3. Stage 3 Forensisk Opklaring (`S1–S7`, `zero_forced_negatives: true`)

Samtlige `3/3` Stage 2-triggere på tværs af `600` scanninger blev objektivt modbevist af deres ledsagende `.0002.h5` (2.86 kHz, fuld 299.6 s) `OFF`-skanninger (`S6_R4_0002_CARRIER`). Dette skyldes bl.a., at vi inden låseforseglingen opdagede, at `.gpuspec.8.0001.h5` ledsages af `.gpuspec.0002.h5` (uden `.8`).

| Stjerne | Bånd | Kanal | ON / OFF (`σ`) | Parametre | Dom | Evidens (`S6_R4`) |
|---|---|---|---:|---|---|---|
| **`HIP19205`** | `GBT_C` | `P2_DISPERSED` | `95.943 / 5.182` | `DM = -2432.90 pc cm^-3` | **`PROVEN_RFI_S6_R4_0002_CARRIER`** | `.0002.h5 OFF = 1,465.76σ` (`3/3 ≥ 7σ`, `exOFF = 407.69σ`, `ON = 458.27σ`) |
| **`HIP19205`** | `GBT_C` | `P3_PACKET` | `24.005 / 5.287` | `f = 6718.5 MHz` | **`PROVEN_RFI_S6_R4_0002_CARRIER`** | `.0002.h5 OFF = 1,465.76σ` (`3/3 ≥ 7σ`, `exOFF = 407.69σ`, `ON = 458.27σ`) |
| **`GJ905`** | `GBT_S` | `P1_PERIODIC_FFT` | `9.743 / 9.818` | `f0 = 104.163 Hz` | **`PROVEN_RFI_S6_R4_0002_CARRIER`** | `.0002.h5 OFF = 13,517.64σ` (`3/3 ≥ 7σ`, `exOFF = 134.52σ`, `ON = 1,091.62σ`) |

- **Uafklarede `ETI`-kandidater i N62:** **`0`** (`external_contacts = 0`).
- **Sub-tærskel-haler auditeret:** `16/16` (`N62_TOP16_FORENSIC_VETTING.csv`).

---

## 4. Opdaterede `k = 0` Prævalensgrænser (Jeffreys & Uniform 95 % øvre grænse)

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
|---|---:|---:|---:|---:|---:|
| N62 Nye Dual-Regime (`RAW`) | 100 | 100.000 | 0 | `1.89769` | `2.92252` |
| N62 Nye Dual-Regime (`EFF`) | 100 | 97.688 | 0 | `1.94205` | `2.98995` |
| **All-Sky Sub-ms `1.100` (`RAW`)** | 1,100 | 1,100.000 | 0 | **`0.17442`** | `0.27172` |
| **All-Sky Sub-ms `1.100` (`EFF`)** | **1,100** | **1,069.198** | **0** | **`0.17944`** | `0.27953` |
| **Nord GBT Sub-ms (`EFF`)** | **992** | **964.009** | **0** | **`0.19899`** | `0.30995` |
| **Rene `≤ 80 %` RFI Sub-ms (`EFF`)** | **1,001** | **973.478** | **0** | **`0.19706`** | `0.30695` |
| **Dual-Regime Krydsfelt (`EFF`)** | **797** | **769.582** | **0** | **`0.24919`** | `0.38801` |
| All-Sky Sub-ms Exoplanetværter (`EFF`) | 580 | 562.972 | 0 | `0.34044` | `0.52978` |
| Sub-ms `C+X` (`4–11 GHz`, `EFF`) | 539 | 524.806 | 0 | `0.36515` | `0.56812` |
| Sub-ms `L`-bånd (`EFF`) | 231 | 223.900 | 0 | `0.85323` | `1.32320` |
| Sub-ms `S`-bånd (`EFF`) | 222 | 215.302 | 0 | `0.88711` | `1.37543` |
| Sub-ms `C`-bånd (`EFF`) | 264 | 257.059 | 0 | `0.74369` | `1.15416` |
| Sub-ms `X`-bånd (`EFF`) | 295 | 287.321 | 0 | `0.66569` | `1.03365` |
| Parkes Syd Sub-ms (`EFF`) | 108 | 105.190 | 0 | `1.80513` | `2.78168` |
| All-Sky Union Unikke (`EFF`, N61+N62) | 1,403 | 1,358.112 | 0 | **`0.14130`** | `0.22018` |
| Fin-Kanal Reference (`EFF`, N61) | 1,100 | 1,061.120 | 0 | `0.18080` | `0.28165` |

---

## 5. Figurer & Audit

Alle seks 300-DPI figurer er individuelt visuelt inspiceret (`VISUAL_REVIEW_N62.json`: `6/6`, `all_passed: true`):

1. `figures/fig01_n62_sky_coverage_and_dual_regime_map.png` — All-Sky Aitoff over `1.100` Sub-ms stjerner inkl. `100` N62 Dual-Regime `GBT C/X/S`.
2. `figures/fig02_n62_2000trial_4ch_benchmark.png` — `2.000`-forsøgs `P1–P4` benchmark mod klassisk `18 s` (`0.00 %`).
3. `figures/fig03_n62_rfi_and_eiso_sensitivity.png` — RFI%-fordeling (`98/100 ≤ 80 %` rene) & `E_iso` energifølsomhed (`15.1 TJ` min i `GBT_S`).
4. `figures/fig04_n62_stage2_triggers_and_s1_s7_forensics.png` — `3/3` `S6_R4_0002_CARRIER` opklaringer (`k = 0`) & Top-16 ON/OFF.
5. `figures/fig05_n62_symmetric_1100x1100_and_797_dual_milestones.png` — `1.100 × 1.100` symmetriske milepæle (`0.141 %`, `0.179 %`, `0.181 %`, `0.197 %`, `0.199 %`, `0.249 %`).
6. `figures/fig06_n62_all4bands_and_hemisphere_prevalence_evolution.png` — `14`-kampagners Sub-ms udvikling (`N23 → N62`) og alle `4` bånd under `1.00 %`.

**Audit:** `audit_n62_release.py` (ren Python stdlib, `12/12 PASSED`) verificerer låse, manifest, RAM-hygiejne, `2.000`-forsøgs benchmark, Stage 3 og milepæle, uafhængig 90-iterationers Beta-PPF-genberegning (`26/26` kohorter), `6/6` figurer, `5/5` byte-identiske rapporter, SHA-256 manifest, `WS62 == GIT62` spejling + ZIP-arkiv, repo-dokumentation/Git-synk samt ikke-rekursive regressionskontroller af `N61..N45` og `N37`.

## 6. Næste skridt

- **Spor N63 (v2 Dual-Regime `1.100 × 1.100` Publikationspakke):** Opdateret synteseartikel & maskinlæsbare kataloger (CSV/FITS/MRT + PDF + arXiv-bundt) som afløser/udvider `N59` (`1.000 × 1.000`) med `1.100 × 1.100` symmetrien, `Parkes UWL` sydhimlen (`211` `< 1.00 %`), `797` Dual-Regime (`< 0.250 %`) og `1.403` unikke stjerner (`0.14130 %`).
