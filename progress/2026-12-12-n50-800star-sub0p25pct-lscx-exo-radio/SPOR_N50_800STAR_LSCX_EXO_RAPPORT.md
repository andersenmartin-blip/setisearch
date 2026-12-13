# Spor N50 — 800-Stjerners All-Sky L+S+C+X Fin-Kanal (`2,794 Hz`), Sub-`0,25 %` Prævalens & Sub-`0,80 %` Exoplanet Radio-SETI

**Kampagne-ID:** `SPOR_N50_800STAR_SUB0P25PCT_LSCX_EXO_RADIO_SETI`  
**Dato & tidsstempel (UTC):** Forseglet `2026-12-12T20:32:31.641275+00:00` · Stage 2 afsluttet `2026-12-13T00:14:32.027231+00:00` · Stage 3 afsluttet `2026-12-13T00:14:41.097136+00:00`  
**Observatør / Metode:** 100 % ren radio · 100 % RAM-streaming (nul `.h5` eller midlertidige arrays på disk) · Prospektivt låst (`zero_forced_negatives: true`)

---

## 1. Hovedkonklusion

Spor N50 udvider projektets forenede all-sky fin-kanals (`2,794 Hz`, `18,25 s` integrationsskridt) `L+S+C+X` radio-SETI-census fra **700 til 800 stråle-uafhængige stjerner** (`+100` helt uberørte stjerner / `+600` `ABACAD`-skanninger / `+12.800` rene spektralblokke). Alle tre videnskabelige hovedmilepæle bliver nået ved **`k = 0` uafklarede kandidater (`external_contacts_800 = 0`)**:

| Milepæl / Kohorte | Før N50 (N47, `700` stj.) | N50 tilført (`+100` stj.) | Efter N50 (`800` stj.) | $n_{\mathrm{eff}}$ (`k = 0`) | Jeffreys $f_{95}$ | Uniform $f_{95}$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All-Sky Fin-Kanal `L+S+C+X` (EFF)** | `700` (`0,28505 %`) | **`+100`** | **`800`** | `769,433` | **`0,24924 %`** (`< 0,25 %`) | `0,38808 %` |
| **All-Sky Fin-Kanal `L+S+C+X` (RAW)** | `700` (`0,27392 %`) | `+100` | `800` | `800,000` | **`0,23973 %`** | `0,37330 %` |
| **All-Sky Fin-Kanal Exoplanetværter** | `208` (`0,94630 %`) | **`+46`** | **`254`** | `246,295` | **`0,77603 %`** (`< 0,80 %`) | `1,20409 %` |
| **Kombineret GBT C+X (`4–11,1 GHz`)** | `134` (`1,46158 %`) | **`+98`** | **`232`** | `225,480` | **`0,84728 %`** (`< 0,85 %`) | `1,31402 %` |
| **Individuel GBT C-Bånd (`4–8 GHz`)** | `61` (`3,16684 %`) | **`+54`** | **`115`** | `111,713` | **`1,70087 %`** (`< 2,00 %`) | `2,62284 %` |
| **Individuel GBT X-Bånd (`8–11,6 GHz`)** | `73` (`2,65347 %`) | **`+44`** | **`117`** | `113,768` | **`1,67047 %`** (`< 2,00 %`) | `2,57649 %` |
| **Nordlige GBT-stjerner (`L+S+C+X`)** | `589` (`0,33918 %`) | `+100` | `689` | `661,893` | **`0,28966 %`** | `0,45090 %` |
| **Sydlige Parkes-stjerner (`S`)** | `111` (`1,76613 %`) | `+0` | `111` | `107,540` | `1,76612 %` | `2,72229 %` |
| **All-Sky S-Bånd (`GBT+Parkes`)** | `361` (`0,54779 %`) | `+1` | `362` | `350,389` | `0,54628 %` | `0,84892 %` |
| **All-Sky L-Bånd (`GBT`)** | `225` (`0,90088 %`) | `+1` | `226` | `212,962` | `0,89681 %` | `1,39037 %` |
| **Samlede rene blokke (N11a–N50)** | `85.696` (`0,00233 %`) | `+12.800` | **`98.496`** | `94.985,098` | **`0,00202 %`** | `0,00315 %` |

Dertil kommer tværregime-resultatet mellem finkanal og sub-millisekund: `14` ud af de `100` N50-stjerner er tidligere undersøgt i sub-ms (`N45/N48`), så de nu er verificeret i både `349,5 µs` og `2,794 Hz` (`k = 0`). Sammen med N49 (`500` sub-ms stjerner, `f95 = 0,39384 %`, `241` exoplanetværter ved `0,81487 %`) foreligger nu et dobbelt-regime radio-SETI-resultat uden registrerede teknosignaturer tværs over `1.300` samlede kadenser (`800` finkanal + `500` sub-ms).

---

## 2. Målsætning, Stråleuafhængighed & RAM-Streaming (Stage 0)

Stage 0-manifestet (`n50_100star_800lscx_exo_manifest.json`) blev opbygget direkte mod live `bldata.berkeley.edu/pipeline/`, NASA Exoplanet Archive (`pscomppars`) samt *Gaia* DR4/DR3 og udelukkede alle **700 tidligere fin-kanalstjerner** fra `N11a, N13, N22, N25, N26, N28, N30, N31, N34, N36, N39, N42` og `N47`:

- **Antal nye stjerner & scanninger:** `100` stjerner · `600` `ABACAD` `.0000.h5` scanninger · `12.800` spektralblokke (`585,84 MHz` ren båndbredde; akkumuleret `4.920` scanninger, `98.496` blokke, `4.515,0564 MHz` ren BW).
- **Stråleuafhængighed:** Minimal parvis vinkeladskillelse indbyrdes i N50 er **`1.989,91"`** (`> 33 bueminutter`) og mod samtlige `700` tidligere fin-kanalstjerner **`360,73"`** (`> 300"` GBT-grænsen).
- **Bånd- og kohortefordeling (`N50`):**
  - Bånd: **`54 GBT_C`** (`4.462 & 6.668 MHz`), **`44 GBT_X`** (`8.666 & 10.650 MHz`), **`1 GBT_S`** (`TIC28230919`, `2.295 & 2.695 MHz`), **`1 GBT_L`** (`TIC98796344 / LTT 1445 A` ved `6,8693 pc`, `1.420 & 1.666 MHz`, kampagnens laveste `EIRP_W1 = 39,0479 GW`).
  - Kohorter: `9` `COHORT_A_CROSSREGIME_EXO_CX`, `2` `COHORT_A_CROSSREGIME_EXO`, `35` `COHORT_B_EXOPLANET_HOST`, `54` `COHORT_C_CXBAND_EXPANSION` (**46 exoplanetværter** i alt + **14 tværregime N48+N50-stjerner**).
- **RAM-effektivitet & transport:** Via `OrderedDict` `LRU-1024`-cache (`512 KiB` HTTP `Range`-blokke) blev **`74.072.355.021 B` (`74,07 GB`)** streamet direkte ind i RAM ud af **`19.617.728.264.645 B` (`17,8422 TiB` raw archive)** svarende til kun **`0,378 %`** overført datamængde — med **0 `.h5` filer på disk**.

---

## 3. Prospektiv Blindlås & Blind-Spot v3 Kalibrering (`2.000` Forsøg)

Inden produktionskørslen blev en 4-stjernet dry-run (`TIC240968774`, `TIC408636441`, `TIC28230919`, `TIC98796344`; `96,25 %` følsomhed, `0,00 %` Null FPR, `0,00 %` klassisk `1`-bin) verificeret og opryddet. Derefter blev både `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` forseglet atomisk kl. **`2026-12-12T20:32:31.641275+00:00`**, dvs. **3 timer og 42 minutter før** analysens afslutning (`2026-12-13T00:14:32.027231+00:00`). Ingen låste filer er ændret siden.

I den fulde produktionskørsel kørte den prospektivt låste **4-kanals Blind-Spot v3-kerne** `2.000` stratificerede real-støj-injektionsforsøg tværs over `100` empiriske støj-tiles fra N50-datasættet (`400` forsøg pr. morfologi):

| Morfologi / Kontrol | Forsøg | N50 4-Kanals Detektion | Klassisk `1`-Bin (`10σ`) | Primær Kanal-Ydelse |
| --- | ---: | ---: | ---: | --- |
| `NULL_NOISE_FPR` (ren støjkontrol) | `400` | **`0,00 %`** (`0/400`) | `0,00 %` | `0` falske alarmer |
| `GAJJAR_PLASMA_10_350HZ` | `400` | **`90,50 %`** (`362/400`) | `0,00 %` | `G1=362`, `G3=93`, `G4=1` |
| `FINE_CURVED_ORBITAL` | `400` | **`100,00 %`** (`400/400`) | `0,00 %` | `G2=400`, `G4=374`, `G1=4` |
| `FINE_HARMONIC_COMB` (ACF v2) | `400` | **`99,50 %`** (`398/400`) | `0,00 %` | `G3=398`, `G1=80`, `G4=51` |
| `TEMPORAL_OOK_PACKET_BURST` | `400` | **`97,25 %`** (`389/400`) | `0,00 %` | `G4=389` |
| **Gennemsnit (4 signal-morfologier)** | `1.600` | **`96,8125 %`** | **`0,00 %`** | **`Null FPR = 0,00 %`** |

Den klassiske 1-bin tærskelsøger overser **100 %** (`0,00 %` completeness) af alle fire signaltyper, hvor Blind-Spot v3 opnår **`96,8125 %`** genkaldelse ved **`0,00 %`** falsk positivrate.

---

## 4. Stage 2 & Stage 3 Efterforskning (Zero Forced Negatives)

Tværs over alle `12.800` rene spektralblokke (`585,84 MHz` ren båndbredde) viste spektrummiljøet ekstrem radiostilhed med median `5σ` RFI-belægning omkring **`0,0085–0,0099 %`** på tværs af båndene (`GBT_C` `0,0086 %`, `GBT_X` `0,0091 %`, `GBT_S` `0,0099 %`, `GBT_L` `0,0085 %`):

- **Stage 2-triggere:** **`0`** over-tærskel-kandidater i nogen af kanalerne (`G1=0, G2=0, G3=0, G4=0`).
- **Stage 3 (`R5/R1/F1/K1/F2`):** `0` triggere til opklaring $\rightarrow$ **`unresolved_eti_stars_n50 = 0` (`external_contacts_800 = 0`)** uden brug af nogen tvangsmæssige eksklusioner (`zero_forced_negatives: true`).
- **Top-16 sub-tærskel-haler (`N50_TOP16_FORENSIC_VETTING.csv`):**
  - Rank `#1` (`TIC98796344`, `GBT_L`, `G4`, `1421,8070 MHz`, `ON2 = 10,242σ`) viste samtidig **`OFF_max = 18,909σ`** (`>= 6,0σ` G4-OFF-veto) og ses i det dynamiske vandfaldsbillede (`fig5`) som en vedvarende skråt drivende jordbaseret RFI-linje gennem alle seks `ABACAD`-scanninger (`A1–D1`).
  - Rank `#2–#16` lå alle rent under deres respektive `14,0σ`-grænser (`ON2 <= 7,441σ`, margin `>= 6,559σ`) som forventede Gaussiske maksimalsvingninger.

---

## 5. Visuelle Figurer (Alle 6 ved 300 DPI Visuelt Inspiceret)

Alle seks figurer i `figures/` er inspiceret enkeltvist for læsbarhed og manglende overlap ([VISUAL_REVIEW_N50.json](../results/VISUAL_REVIEW_N50.json)):

1. [`fig1_n50_800star_allsky_map.png`](../figures/fig1_n50_800star_allsky_map.png) — 800-stjerners all-sky Aitoff-kort (`700` prior + `100` nye N50 med exoplanet- & tværregime-markeringer) samt akkumuleret kohortevækst.
2. [`fig2_n50_sub0p25_prevalence_evolution.png`](../figures/fig2_n50_sub0p25_prevalence_evolution.png) — Udviklingen fra N44 (`600`) og N47 (`700`) til N50 (`800` stj. `0,24924 %` EFF / `254` exoplaneter `0,77603 %` / `C+X` `232` `0,84728 %` / `C` `1,70087 %` / `X` `1,67047 %`).
3. [`fig3_n50_4ch_calibration_matrix.png`](../figures/fig3_n50_4ch_calibration_matrix.png) — `2.000`-forsøgs Blind-Spot v3 kalibreringsmatrix (`96,8125 %` mod `0,00 %` klassisk og `0,00 %` Null FPR).
4. [`fig4_n50_stage2_trigger_distribution_and_tails.png`](../figures/fig4_n50_stage2_trigger_distribution_and_tails.png) — `12.800` bloks RFI-belægning + Top-16 sub-tærskel-haler.
5. [`fig5_n50_stage3_forensic_waterfalls.png`](../figures/fig5_n50_stage3_forensic_waterfalls.png) — Dynamiske ABACAD-vandfaldsudsnit for Top-4 haler (`#1` `TIC98796344` vedvarende `18,91σ` OFF-RFI vs. `#2–#4` rene støjhaler).
6. [`fig6_n50_dual_regime_summary_dashboard.png`](../figures/fig6_n50_dual_regime_summary_dashboard.png) — Samlet dobbelt-regime radio-SETI-overblik (`800` fin-kanal `0,24924 %` + `500` sub-ms `0,39384 %`).

---

## 6. Reproducerbarhed & Uafhængig Release-Audit

- **Primært workspace:** `/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio`
- **Stage 0 manifest:** `/home/martin/SETI_Fortsaettelse_2026-11-14/inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json`
- **GitHub-spejl (`setisearch`):** `setisearch/progress/2026-12-12-n50-800star-sub0p25pct-lscx-exo-radio`
- **Arkivpakke:** `/home/martin/SETI_Fortsaettelse_2026-11-14/archives_n50/SETI_N50_800STAR_SUB0P25PCT_LSCX_EXO_RADIO_2026-12-12.zip`
- **Verifikation:** Alle 12 uafhængige kontrolporte i ren Python-stdlib (`audit_n50_release.py` under `/usr/bin/python3 -B -S`) — inkl. SHA-256-låstjek, uafhængig 90-iterations Beta-PPF-genberegning, zero-disk hygiejne og ikke-rekursiv regressionstest af `N45–N49` + `N37` — bekræftes bestået (`N50_800STAR_LSCX_EXO_AUDIT: 12/12 PASSED`).
