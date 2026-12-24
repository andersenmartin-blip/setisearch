# Spor N63 (v2): Symmetrisk `1.100 × 1.100` Dual-Regime Radio-SETI Hovedsyntese & Publikationspakke (`40` Kampagner, `1.401` Unikke Stjerner, `799` Dual-Regime, `k = 0`)

- **Kampagne:** `SPOR_N63_DUAL_REGIME_1100X1100_RADIO_SETI_SYNTHESIS_PUBLICATION_V2`
- **Dato:** 24. december 2026 (`locked_utc = 2026-12-24T11:29:10.033868+00:00`, `completed_utc = 2026-12-24T11:29:14.279119+00:00`)
- **Metodik:** 100 % offline, 100 % radio, 100 % deterministisk, prospektivt blindlåst (`zero_forced_negatives: true`)
- **Omfang:** Samler alle **`40` radiokampagner (`N11A–N62`)** (`N59`'s `37` kampagner + `N60` Parkes UWL + `N61` `HIP117542` dyb forensik + `N62` `100` dual-regime sub-ms stjerner) i én samlet, udgivelsesklar v2-pakke med **4-siders PDF-preprint**, **AASTeX `.tex`**, **deterministisk arXiv `.tar.gz`**, **6 300-DPI figurer** og **15 maskinlæsbare katalogfiler (`table1–table5` i CSV/FITS/MRT)**.

---

## 1. Hovedkonklusion i almindeligt sprog

Med **Spor N63 (v2)** har vi samlet hele det rene radio-SETI-program på tværs af nordhimlen (*GBT 100m*, `1,1–11,1 GHz`) og sydhimlen (*Parkes/Murriyang 64m*, inkl. *Ultra-Wideband Low*) til en **eksakt symmetrisk `1.100 × 1.100`-stjerners dobbelt-regime undersøgelse**:

- **Fin-Kanal (`2,79–3,81 Hz`):** **`1.100` unikke stjerner**, `1.120` kadenser, `6.720` skanninger, `127.232` rene blokke (`5.883,712 MHz`), **`32.600` kalibreringsforsøg (`95,356 %` vægtet genfinding)**, **`82/82` triggere opklaret → `k = 0`**.
- **Sub-Millisekund (`349,525 µs`):** **`1.100` unikke stjerner**, `1.120` kadenser, `6.720` skanninger, **`225.485.783.040` rå pixels**, **`28.000` kalibreringsforsøg (`97,317 %` vægtet genfinding)**, **`80/80` triggere opklaret → `k = 0`**.
- **Samlet All-Sky Union:** **`1.401` eksakt deduplikerede unikke stjerner** (**`+74` stjerner over *Price et al. 2020*'s `1.327`!**), heraf **`799` Dual-Regime stjerner (`57,0 %`)** målt i *begge* regimer, `301` kun Fin-Kanal, `301` kun Sub-ms, **`596` exoplanetværter** (`1.171` nord, `230` syd).
- **Alle `162/162` Stage 2-triggere (`82 + 80`) objektivt opklaret → `k = 0` (`external_contacts = 0`).**

### Vigtig videnskabelig afstemning (N59–N62 → N63 v2)

Under N63's strenge fysiske deduplikeringskontrol opdagede vi, at `N59`'s oprindelige navnenormalisering ikke fjernede `_S`-suffikset på ikke-`HIP`-navne. Det betød, at **`ALPHACEN_S` (Fin, N47) == `ALPHACEN` (Sub-ms, N23)** og **`PROXCEN_S` (Fin, N47) == `PROXCEN` (Sub-ms, N23)** tidligere blev talt dobbelt (sammen med det allerede kendte `0,87"`-match `HIP43587 == TIC332064670`).

| Måling | Ustrippet `N60–N62` | Eksakt fysisk `N63 v2` | Ændring |
|---|---:|---:|---:|
| Unikke All-Sky Union-stjerner | `1,403` | **`1,401`** | `-2` (`+74` over *Price+2020*) |
| Dual-Regime-stjerner | `797` | **`799`** | `+2` (`57,0 %` dækning) |
| Fin-Kanal / Sub-ms | `1,100` / `1,100` | **`1,100` / `1,100`** | Uændret |

*Ingen forseglede `N59–N62`-arkiver er ændret.*

---

## 2. Samlede `k = 0` Prævalensgrænser (Jeffreys & Uniform 95 %)

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
|---|---:|---:|---:|---:|---:|
| **All-Sky Union Unikke (`EFF`)** | **1,401** | **1,356.625** | **0** | **`0.14146`** | `0.22042` |
| All-Sky Union Unikke (`RAW`) | 1,401 | 1,401.000 | 0 | `0.13698` | `0.21345` |
| **Sub-ms All-Sky `1.100` (`EFF`)** | **1,100** | **1,069.198** | **0** | **`0.17944`** | `0.27953` |
| **Fin-Kanal All-Sky `1.100` (`EFF`)** | **1,100** | **1,061.120** | **0** | **`0.18080`** | `0.28165` |
| Rene Sub-ms `≤ 80 %` RFI (`EFF`) | 1,001 | 973.478 | 0 | `0.19706` | `0.30695` |
| Nord GBT Sub-ms (`EFF`) | 992 | 964.009 | 0 | `0.19899` | `0.30995` |
| Nord GBT Fin-Kanal (`EFF`) | 889 | 856.394 | 0 | `0.22396` | `0.34879` |
| **Dual-Regime Krydsfelt (`EFF`)** | **799** | **773.693** | **0** | **`0.24787`** | `0.38595` |
| Dual-Regime Krydsfelt (`RAW`) | 799 | 799.000 | 0 | `0.24003` | `0.37377` |
| Union Exoplanetværter (`EFF`) | 596 | 577.967 | 0 | `0.33163` | `0.51609` |
| Dual-Regime Exoplanetværter (`EFF`) | 336 | 325.358 | 0 | `0.58815` | `0.91373` |
| Fin-Kanal Exoplanetværter (`EFF`) | 349 | 338.651 | 0 | `0.56515` | `0.87812` |
| Sub-ms Exoplanetværter (`EFF`) | 580 | 562.972 | 0 | `0.34044` | `0.52978` |
| Sub-ms `C+X` (`4–11 GHz`, `EFF`) | 539 | 524.806 | 0 | `0.36515` | `0.56812` |
| **Parkes Syd Fin-Kanal (`EFF`)** | **211** | **204.728** | **0** | **`0.93266`** | `1.44561` |
| Parkes Syd Sub-ms (`EFF`) | 108 | 105.190 | 0 | `1.80513` | `2.78168` |

### Følsomhedsspænd (`1.100` Fin & `1.100` Sub-ms)
- **Fin-Kanal narrowband `EIRP`:** min **`2.807 GW`**, median **`529.935 GW`**, P90 **`10,085.700 GW`**.
- **Sub-ms isotrop pulsenergi `E_iso`:** min **`8.702 TJ`**, median **`2,279.397 TJ`**, P90 **`108,922.512 TJ`**.

---

## 3. Publikationsleverancer (`publication/`)

- **Preprint PDF (4 afbalancerede sider, headerless):** `publication/ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.pdf` (`1,584,475 B`)
- **AASTeX/LaTeX-kilde:** `publication/ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.tex` (`8,587 B`)
- **Deterministisk arXiv-bundt:** `publication/arxiv_submission_andersen2026_radio_dual_regime_n63_v2.tar.gz` (`1,431,811 B`)
- **15 maskinlæsbare katalogfiler (`publication/tables/`):**
  1. `table1_fine_channel_1100star_catalog.{csv,fits,mrt}` (`1,100 × 22`)
  2. `table2_subms_1100star_catalog.{csv,fits,mrt}` (`1,100 × 19`)
  3. `table3_unified_unique_and_dual_regime_master.{csv,fits,mrt}` (`1,401 × 21`)
  4. `table4_campaign_lineage_40campaigns.{csv,fits,mrt}` (`40 × 14`)
  5. `table5_bayesian_constraints_and_eirp_grid.{csv,fits,mrt}` (`30 × 8`)
  - Samt `VizieR_ReadMe.txt` og `DATA_AVAILABILITY_AND_REPRODUCIBILITY.md`.

## 4. Figurer, Visuel Kontrol & Audit

Alle 6 300-DPI figurer (`figures/fig01–fig06`) og alle 4 renderede PDF-sider er individuelt visuelt inspiceret (`VISUAL_REVIEW_N63.json`: `6/6` figurer, `4/4` PDF-sider, `all_passed: true`).

**Audit:** `audit_n63_release.py` (ren Python stdlib, `12/12 PASSED`) verificerer forseglede SHA-256-låse, 40-kampagners manifest, hygiejne, eksakte `1.100 × 1.100` / `1.401` / `799` / `162/162 → k=0` tal, `15/15` CSV/FITS/MRT-tabeller + PDF/TeX/arXiv, uafhængig 90-iterationers Beta-PPF-genberegning (`18/18` kohorter), `6/6` figurer, `5/5` byte-identiske rapporter, SHA-256-manifest, `WS63 == GIT63` spejling + ZIP-arkiv, repo-dokumentation/Git-synk samt ikke-rekursive regressionskontroller af `N62..N45` og `N37`.
