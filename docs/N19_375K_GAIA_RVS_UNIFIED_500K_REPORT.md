# Spor N19 — Teknisk Resultatrapport: `375.000` Nul-Overlap *ESA Gaia DR3 RVS*-Stjerner til `500.000` (En Halv Million!) Forenede Rumbaserede Mælkevejsstjerner (`525.000` Kombineret med *DESI DR1*)

**Dato (UTC):** `2026-11-29`  
**Kampagne-ID:** `SPOR_N19_375K_GAIA_RVS_850NM_UNIFIED_500K_CENSUS`  
**Auditstatus:** `N19_375K_GAIA_RVS_AUDIT: 12/12 PASSED` (`/usr/bin/python3 -S`)  
**Verificerede ETI-fund:** **`0`** tværs over **`375.000`** nye / **`500.000`** forenede *Gaia DR3 RVS*-stjerner (**`1,2005` mia. rå pixels**, **`11.132.306` rumteleskop-transits**) & **`525.000`** kombinerede spektroskopiske Mælkevejsstjerner (**`1,39945` mia. pixels** med *DESI DR1* Spor N18) (`external_contacts == 0`).

---

## 1. Resumé og historisk milepæl

Efter brugergodkendelse af at maksimere antallet af analyserede Mælkevejsstjerner med højeste videnskabelige styrke opskalerer **Spor N19** vores rumbaserede *ESA Gaia DR3 RVS* (`846–870 nm`, $R \approx 11.500$)-søgning med **`375.000` helt nye, strengt verificerede Mælkevejsstjerner** (`0` overlap med de `125.000` tidligere stjerner i Spor N16 + Spor N17). Sammen danner `N16 + N17 + N19` nu en homogen, matematisk forenet **halv-million-stjerners (`500.000`) all-sky Mælkevejscensus fra rummet** — og sammen med de `25.000` fuld-optiske *DESI DR1*-stjerner fra Spor N18 udgør det nu **`525.000` spektroskopisk analyserede Mælkevejsstjerner**.

| Målestok / Størrelse | Spor N19 (Ny) | Forenet Gaia RVS (`N16+N17+N19`) | Kombineret `Gaia RVS + DESI` (`+N18`) |
| :--- | ---: | ---: | ---: |
| **Strenge Mælkevejsstjerner (`parallax > 0,05 mas`)** | **`375.000`** | **`500.000`** | **`525.000`** |
| **Rå spektral-pixels analyseret** | `900.375.000` | **`1.200.500.000`** | **`1.399.450.000`** |
| **Indre søgepixels (`847,0–869,0 nm`)** | `825.375.000` | `1.100.500.000` | `1.274.674.107` |
| **Strømmede `.csv.gz`-shards (`0` bulkfiler på disk)** | `1.256` (`7,4509 GiB` gz) | `1.661` (`9,9556 GiB` gz) | `1.661` RVS + `122` DESI HEALPix |
| **Samlede *Gaia RVS*-transits (`combined_transits`)** | `8.338.720` (med. `21,0`) | **`11.132.306`** | `11.132.306` + `DESI >= 3 exp` |
| **Nære solnaboskabsstjerner (`<= 100 pc` / `<= 50 pc`)** | `7.940` / `2.893` | **`10.543` / `3.883`** | `10.649` / `3.883+` |
| **Bekræftede *NASA Exoplanet Archive*-værter (`pscomppars`)** | Nye værter inkl. `Wolf 1061`, `L 98-59` | **`288` værter (`409` planeter)** | `288+` |
| **Stage 2-triggere / Verificerede ETI-kandidater** | **`1` -> `0 ETI`** | **`1` -> `0 ETI`** | **`4.002` -> `0 ETI`** |
| **Jeffreys `95 %` øvre grænse (`f_95`, rå)** | `0,00051 %` | **`0,00038 %`** | **`0,00037 %`** |
| **Jeffreys `95 %` øvre grænse (`f_95`, effektiv $N_{\mathrm{eff}}$)** | `0,00052 %` (`N_eff = 371.662,5`) | **`0,00039 %`** (`N_eff = 494.620,0`) | **`0,00038 %`** (`N_eff = 507.017,8`) |

> **Videnskabelig bundlinje:** Med `0` verificerede teknosignaturer tværs over `500.000` rumbaserede Mælkevejsstjerner falder prævalensgrænsen for kontinuerlige `850 nm` lasere, sub-tærskel optiske frekvenskamme og skarpe `850 nm`-absorptioner under **`0,00039 %` (`< 1 ud af 256.000` stjerner ved `95 %` konfidens)** tværs over vores galakse.

---

## 2. Prospektiv Blind Forsegling, Nul-Overlap & RAM-Streaming

Før én eneste produktionsstjerne blev hentet, blev analysemetoden og hele shard-listen låst prospektivt og valideret via `--dry-run` på 2 uafhængige hale-shards (`503` accepterede stjerner; bit-eksakt `np.partition` tvillinge-kvantilverifikation med `max_med_diff = 0.00e+00`, `max_iqr_diff = 1.49e-08`, deterministisk 4-tråds scoring):

- **`sealed_utc == locked_utc`:** `2026-11-29T09:28:41.195969+00:00`
- **`n19_375k_gaia_rvs_analyzer.py` SHA-256:** `900ad50294df8c4cdd233ac73ea30af0a4b3b0d5987df89de4556dc454f8cd04`
- **`METHOD_LOCK.json` SHA-256:** `458e011cd2124a138acd91e526aebeb951042e2971a761d4f57dd19bdc78c941`
- **`n19_shard_catalog.json` SHA-256:** `38dcae4479775e2ecbb273bf510e7e1f3e2bb1172c507c99ae895ba8eb666ec3`

### Streng Mælkevejshygiejne & Datastrømning (`1.256` shards)
1. **Nul overlap med N16 + N17:** Alle `405` tidligere strømmede *Gaia RVS*-shards (`85` N16 + `320` N17) blev ekskluderet fra ESA CDN's `3.233` shards; blandt de `2.828` urørte shards blev `1.800` deterministisk udvalgt i `15` all-sky interleaverede passager. Alle `125.000` tidligere `source_id`s blev desuden indlæst i hukommelsen (`rejected_prior_overlap = 0`).
2. **Streng all-sky filtrering:** Af `391.667` scannede spektre over `1.256` MD5-verificerede shards (`8.000.337.153 B` komprimeret / `20.700.147.574 B` dekomprimeret i RAM i `5915,64 s` uden bulkfiler på disk):
   - **`7.624`** fjernet i Magellanske Skyer (`LMC` $r \le 9^\circ$ / `SMC` $r \le 5^\circ$),
   - **`4.880`** fjernet af kvalitetsport (`combined_transits < 6`, `< 2.100` gyldige indre pixels eller median `SNR < 15,0`),
   - **`3.613`** fjernet af *ARI Gaia DR3 TAP* ektragalaktisk/parallakse-port (`in_qso_candidates`, `in_galaxy_candidates` eller `parallax <= 0,05 mas`),
   - hvilket efterlod **`375.000`** rene, unikke Mælkevejsstjerner lagret i 3 Git-kompatible parter (`N19_STAR_SUMMARY_PART1.csv`: `19,10 MB`, `PART2.csv`: `19,15 MB`, `PART3.csv`: `19,25 MB`, à `125.000` stjerner).

![Unified 500k Sky & CMD](figures/fig1_n19_unified_500k_sky_and_hr.png)

---

## 3. 15-Megablok Homogenitet & `2.400`-Forsøgs Real-Data Benchmark

Alle `375.000` nye stjerner blev analyseret i **15 uafhængige all-sky megablokke** à `25.000` stjerner (`16`-modes SVD + $k=25$ tvillinge-manifold + `G1/G2/G3` detektor, `fe <= 2,5 * med(fe)` port). Nulkalibreringen forblev bemærkelsesværdigt stabil gennem alle 15 blokke:
- Median `G1 max Z`: **`3,063 – 3,081`**
- Median `G2 comb Z`: **`3,766 – 3,776`**
- Median `G3 min Z`: **`-2,983 – -3,002`**
- Bloktid (`25.000` stjerner inkl. all-sky CDN + TAP + SVD/kNN + scoring): **`312,9 – 576,1 s`**

| Megablok (25.000 stj.) | Tid [s] | Triggers | Med. `G1 max Z` | Med. `G2 comb Z` | Med. `G3 min Z` |
| :---: | ---: | :---: | ---: | ---: | ---: |
| Blok 1–5 (`0..4`) | `312,9–576,1` | `0, 0, 0, 0, 0` | `3,063–3,076` | `3,767–3,773` | `-2,991..-3,000` |
| Blok 6–10 (`5..9`) | `325,2–435,5` | `0, 0, 0, 0, 1` | `3,066–3,073` | `3,766–3,775` | `-2,983..-3,002` |
| Blok 11–15 (`10..14`) | `332,7–480,9` | `0, 0, 0, 0, 0` | `3,068–3,081` | `3,767–3,776` | `-2,991..-3,001` |

![Megablock Stability & Tail Distributions](figures/fig2_n19_megablock_stability_and_tails.png)

### `2.400`-Forsøgs Head-to-Head Real-Data Benchmark (`60` stratificerede stjerner fra alle `15` blokke)
| Signalklasse / Forfejler | Polaritet | Forsøg | Spor N19 Detektion | Klassisk Baseline | Fysisk Konklusion |
| :--- | :---: | ---: | ---: | ---: | :--- |
| **`G1_NIR_850NM_LASER`** | Positiv | `600` | **`600/600 (100,00 %)`** | `600/600 (100,00 %)` | Fuld sensitivitet til smalle `850 nm` lasere |
| **`G2_NIR_FREQUENCY_COMB`** | Positiv | `600` | **`596/600 (99,33 %)`** | `0/600 (0,00 %)` | Koherent frekvenskam fanger skjulte blinde pletter |
| **`G3_SHARP_ABSORPTION`** | Positiv | `300` | **`294/300 (98,00 %)`** | `300/300 (100,00 %)` | Høj sensitivitet til skarpe absorptions-signaturer |
| **`SINGLE_TRANSIT_COSMIC_RAY`** | Negativ | `300` | **`0/300 (0,00 %)`** | `291/300 (97,00 %)` | `fe`-portning eliminerer enkelt-eksponerings CR'er |
| **`CAII_CHROMOSPHERIC_EMISSION`** | Negativ | `300` | **`0/300 (0,00 %)`** | `300/300 (100,00 %)` | `Ca II`-maskering afviser kromosfære-udbrud `100 %` |
| **`BROAD_PASCHEN_OR_DIB`** | Negativ | `300` | **`5/300 (1,67 %)`** | `44/300 (14,67 %)` | `8,8×` lavere falsk-positiv rate end klassisk søgning |

Samlet 3-kanal middelfuldstændighed over `G1/G2/G3`: **`99,11 %`** (`0,9911`).

![2400-Trial Benchmark Showcase](figures/fig3_n19_benchmark_2400_trials.png)

---

## 4. Stage 3 Live Forensisk Opklaring: Den Ene Stage 2-Trigger + `15/15` Ekstreme Haler

### Den Enlige Stage 2-Trigger tværs over `375.000` Stjerner (`Blok 10`): `Gaia DR3 253848308256306304` = `TYC 3342-1522-1`
Blok 10 frembragte én enkelt Stage 2-trigger (`G3_ANOMALOUS_SHARP_ABSORPTION` ved **`859,72 nm`**, `Z = -9,71`, `flux_excess = -0,14499`, `dist = 1733,47 pc`, `b = -1,71 deg`). Live forensisk inspektion i *ARI Gaia DR3*, *SIMBAD* og det rå *ESA RVS*-spektrum gav en krystalklar fysisk forklaring uden antagelser:
1. **Stjernetype & aktivitet:** *Gaia ESPELS* klassificerer objektet direkte som **`beStar`** (`ew_espels_halpha = -0,2629 nm`), med hurtig rotation **`vbroad = 123,44 km/s`**, `ruwe = 1,555` og `deblended_ccds = 26/125`.
2. **Katastrofal Gaia RVS radialhastigheds-skabelonfejl:** *Gaia DR3 RVS*-rørledningen tvang en ultra-metalfattig F-dværgskabelon (`rv_template_teff = 6250 K`, `[Fe/H] = -2,5`, `log g = 4,0`) ind over denne varme `beStar`-atmosfære (`rv_renormalised_gof = 43,44`, `rv_chisq_pvalue = 0,0`), hvilket fremtvang en fejlagtig **`radial_velocity = +91,52 km/s`**.
3. **4/4 koherente Hydrogen Paschen-linjer forskudt med `-103 km/s`:** Da Gaia DR3 hvilerammede det kombinerede RVS-spektrum med `+91,52 km/s`, blev **alle fire Hydrogen Paschen-linjer P13–P16** forskudt samtidigt mod blåt med $\Delta v = -103,1\text{ km/s}$ (`P16`: `850,483 -> 850,190 nm`, `-103,3 km/s`; `P15`: `854,773 -> 854,460 nm`, `-109,8 km/s`; `P14`: `860,075 -> 859,780 nm`, `-102,8 km/s`; `P13`: `866,740 -> 866,450 nm`, `-100,3 km/s`). Mens `P13, P15, P16` landede inde i de låste `Ca II ±0,45 nm`-masker, landede `P14` (`859,72 nm`) blot **`0,005 nm` (`5 pm`)** uden for den låste `860,075 ± 0,35 nm` Paschen-maske og udløste `G3`.
- **Endelig dom (`REJECTED_NATURAL_ASTROPHYSICAL`):** Bekræftet `BE_STAR_MISSHIFTED_PASCHEN_SERIES` $\rightarrow$ **`0` verificerede ETI-kandidater**.

### Live Revision af Top-15 Sub-Gate Ekstreme Haler (`15/15` Opklaret)
Alle 15 top-ekstreme ikke-triggede haler (`5 G1`, `5 G2`, `5 G3`) fra de `375.000` stjerner blev ligeledes undersøgt live mod *ARI Gaia DR3*, *SIMBAD* og rå *ESA CDN*-spektre (`N19_CANDIDATES_VETTED.csv`):
- **`G2`-haler (`5/5`):** Alle 5 (`max Z = 6,22` mod `7,5`-tærsklen; bl.a. `BD-04 5966` og `UCAC4 183-219229`) er rent Gaussisk look-elsewhere-støj over `375.000 × 213` frekvenser (`GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD`).
- **`G3`-haler (`5/5`):** Alle 5 (`HD 64705 B8`, `HD 164728 A0`, `HD 32457 B9`, `HD 27877 B8V`, `HD 79149 B9III`; ned til `Z = -28,07`) ligger præcist ved `868,26–868,27 nm`: den kendte fotosfæriske høj-eksitations `N I` (`868,028 / 868,340 nm`) & `Fe I`-multiplet i varme B/A-stjerner (`PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM`), stoppet af vores tvillinge-/dybde-porte.
- **`G1`-haler (`5/5`):** `HD 64705` (`868,44 nm`) og `HD 32457` (`868,43 nm`) er højpas-skuldre på den samme `868,3 nm N I`-linje (`PHOTOSPHERIC_NI_WING_SHOULDER_868NM`); `HD 88877` (`A1IV`, `V*`, `850,49 nm`) sidder direkte på **Paschen P16 (`850,483 nm`)** (`PASCHEN_OR_CAII_WING_EMISSION`); `HD 183656` (`Be*`, `B7III`) og `HD 45282` (`Pe*`, `Gwl`, `865,09 nm`) er kendte fotosfæriske/variabilitets-rester (`STELLAR_PHOTOSPHERIC_OR_VAR_WING_RESIDUAL`).

![Stage 3 Live Forensics Gallery](figures/fig4_n19_stage3_forensic_cutouts.png)

---

## 5. Fuldstændig `500.000`-Stjerners Astrofysisk Stratifikation & Live *NASA Exoplanet Archive* Krydsmatch

Tværs over alle **`500.000` forenede *ESA Gaia DR3 RVS*-stjerner** (`25.000 N16 + 100.000 N17 + 375.000 N19`, `0` overlap):

| Delpopulation (Forenet `500.000`-Stjernesæt) | Antal Stjerner | Andel | Med. $P_{\mathrm{tx, 10m}}$ [`kW`] | Jeffreys `f_95` | Uniform `f_95` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Solnaboskabet `d <= 50 pc`** | **`3.883`** | `0,78 %` | **`3.289,45`** (`3,29 MW`) | **`0,04945 %`** | `0,07710 %` |
| **Lokal sfære `d <= 100 pc`** | **`10.543`** | `2,11 %` | **`10.458,21`** (`10,46 MW`) | **`0,01822 %`** | `0,02841 %` |
| **Lokal udvidet `d <= 250 pc`** | **`53.626`** | `10,73 %` | `74.760,74` | **`0,00358 %`** | `0,00559 %` |
| **Nærmeste `500 pc` (`d <= 500 pc`)** | **`146.708`** | `29,34 %` | `225.355,32` | **`0,00131 %`** | `0,00204 %` |
| **`G`-stjerner (Sol-typer, `5200–6000 K`)** | **`105.231`** | `21,05 %` | `372.457,21` | **`0,00183 %`** | `0,00285 %` |
| **`K`-stjerner (`3900–5200 K`)** | **`227.157`** | `45,43 %` | `7.293.056,74` | **`0,00085 %`** | `0,00132 %` |
| **`F`-stjerner (`6000–7500 K`)** | **`83.283`** | `16,66 %` | `591.680,05` | **`0,00231 %`** | `0,00360 %` |
| **`M`-stjerner (`< 3900 K`)** | **`18.047`** | `3,61 %` | `21.819.560,12` | **`0,01064 %`** | `0,01660 %` |
| **`O/B/A` varme stjerner (`>= 7500 K`)** | **`19.012`** | `3,80 %` | `2.596.203,44` | **`0,01010 %`** | `0,01575 %` |
| **Hovedserie-dværge (`CMD`)** | **`241.451`** | `48,29 %` | `440.105,90` | **`0,00080 %`** | `0,00124 %` |
| **Kæmpestjerner (`CMD Giants`)** | **`258.513`** | `51,70 %` | `9.678.229,61` | **`0,00074 %`** | `0,00116 %` |
| **Galaktisk Tynd Skive (`|b| < 10 deg`)** | **`124.627`** | `24,93 %` | `9.019.985,05` | **`0,00154 %`** | `0,00240 %` |
| **Galaktisk Mellemzone (`10 <= |b| < 30 deg`)** | **`208.074`** | `41,61 %` | `2.927.002,80` | **`0,00092 %`** | `0,00144 %` |
| **Galaktisk Halo / Tyk Skive (`|b| >= 30 deg`)** | **`167.299`** | `33,46 %` | `537.024,99` | **`0,00115 %`** | `0,00179 %` |
| **Galaktisk Centrum-kegle (`GC Cone`)** | **`14.969`** | `2,99 %` | `17.113.179,94` | **`0,01283 %`** | `0,02001 %` |
| **Bekræftede NASA Exoplanet-Værter (`409` planeter)** | **`288`** | `0,06 %` | **`90.022,33`** (`90,0 MW`) | **`0,66410 %`** | `1,03120 %` |

### Live *NASA Exoplanet Archive* (`pscomppars`) Højdepunkter Inde i `500.000`-Census
Vores live TAP-krydsmatch fandt **`288` unikke bekræftede exoplanet-værtsstjerner** med **`409` bekræftede exoplaneter** (`0 ETI`, laveste detektionsgrænse **`302,24 kW`** ved `GJ 9066` på `4,47 pc`!). Nærmeste systemer i vores *Gaia RVS* 500k-dækning tæller:
- **`Gl 725 A`** (`2154880616774131840`, `3,52 pc`, `M3`, `1` planet, `SNR = 570,26`, `P_tx,10m = 820,90 kW`),
- **`GJ 15 A`** (`385334230892516480`, `3,56 pc`, `M1`, `2` planeter, `SNR = 996,61`, `789,56 kW`),
- **`Kapteyn`** (`4810594479418041856`, `3,93 pc`, `M2.0V`, `601,70 kW`),
- **`Wolf 1061`** (`4330690742322011520`, `4,31 pc`, `M3.5`, `3` planeter, `723,27 kW` — **ny i Spor N19**),
- **`GJ 9066`** (`76868614540049408`, `4,47 pc`, `M5.0 V`, `GJ 9066 c`, **`302,24 kW`** — **ny i Spor N19**),
- **`LTT 1445 A`** (`6,86 pc`, `2` planeter, `518,02 kW`), **`GJ 357`** (`9,44 pc`, `3` planeter, `955,04 kW`) og **`L 98-59`** (`10,61 pc`, `5` planeter, `569,23 kW` — alle nye i Spor N19!).

![Stratified f95 & NASA Exoplanet Hosts](figures/fig5_n19_stratified_f95_and_exoplanets.png)

---

## 6. Historisk *SETIsearch*-Udvikling til `525.000` Stjerner

Fra vores tidlige `8`-stjerners *HARPS*-pilot (`Spor N11B`, `f_95 = 22,28 %`) og `300`-stjerners *HARPS*-census (`N14`, `0,6854 %`) over *NASA TESS* (`2.058`, `0,1811 %`), *Gaia RVS* (`25.000 -> 125.000`, `0,00770 % -> 0,00156 %`) og *DESI DR1* (`25.000` fuld-optiske stjerner, `N18`) krydser **Spor N19** nu **`500.000` rumbaserede stjerner (`0,00039 %`)** og **`525.000` kombinerede spektroskopiske Mælkevejsstjerner (`0,00038 %` effektivt / `0,00037 %` råt)**.

![Historic Progression to 525k Stars](figures/fig6_n19_historic_525k_progression.png)

---

## 7. Artefakter & Verifikation

- **Workspace:** `analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified/` (`scripts/`, `results/`, `figures/`)
- **Git-spejl:** `setisearch/progress/2026-11-29-n19-375k-gaia-rvs-500k-unified/`
- **Komprimeret arkiv:** `archives_n19/SETI_N19_375K_GAIA_RVS_500K_UNIFIED_2026-11-29.zip`
- **4 byte-identiske rapporter:** `WS19/RESULTS_REPORT.md`, `GIT19/RESULTS_REPORT.md`, `setisearch/docs/N19_375K_GAIA_RVS_UNIFIED_500K_REPORT.md`, `reports/N19_375K_GAIA_RVS_UNIFIED_500K_REPORT.md`
- **12-punkts ren-stdlib audit (`/usr/bin/python3 -S`):** `N19_375K_GAIA_RVS_AUDIT: 12/12 PASSED` (inkl. ikke-rekursiv `N18_12` regressionstest af Spor N18).
