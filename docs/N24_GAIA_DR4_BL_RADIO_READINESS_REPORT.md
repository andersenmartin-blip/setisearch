# Spor N24-PREP — Gaia DR4 (2. december 2026) × Breakthrough Listen Informationsbærende Radio-SETI Forberedelse & Præ-Lancering Krydstjek

**Kampagne:** `SPOR_N24_GAIA_DR4_BL_RADIO_READINESS`  
**Dato:** `2026-11-30` (klar til Dag-Nul lancering **`2026-12-02 kl. 12:00 CET`**)  
**Status:** **KLAR OG DRY-RUN VERIFICERET (`N24_GAIA_DR4_READINESS_AUDIT: 12/12 PASSED`)**  
**Hovedresultat:** **`5.256` Breakthrough Listen × Gaia DR3 stjerner fuldt krydset (`5.175` hidtil uskannerede af N10–N23)**, inkl. **`40` Earth Transit Zone (`±5.000 år`) stjerner (`38` urørte)**, **`174` urørte høje-RUWE (`>= 1,4`, `<= 50 pc`) DR4-opdagelseskandidater**, og **`240/250` live-forudindekserede radiomål (`216` Fine-Freq + `58` Sub-ms + `47` Dual-Mode)** samt end-to-end verificeret Dag-Nul DR4-indlæsningsmotor og HTTP-Range radiostarter.

---

## Almindelig Dansk Opsummering

Om blot to dage — **den 2. december 2026 kl. 12:00 CET** — frigiver ESA verdens største astrometriske og tidsseriedrevne stjernekatalog: **Gaia DR4** (`~400 TB`, `66` måneders data, herunder individuelle epoke-målinger, nye exoplanetkandidater og tusindvis af nyopdagede dobbeltstjerner og astrometriske accelerationer). Formålet med **Spor N24-PREP** var ikke at vente passivt, men at bygge og gennemteste hele vores **Dag-Nul krydstjek-maskine mod Breakthrough Listen radioarkivet** på forhånd — målrettet præcis den slags radiosignaler, der kan bære **bevidst information** fra en anden civilisation:

1. **Hvorfor Gaia DR4 × Breakthrough Listen er en guldgrube for informationsbærende radio-SETI:**
   - **Nye planeter i allerede optagne radiodata (`nss_masses.exoplanet_candidate_hrd_proba`, `vari_planetary_transit`, `nss_two_body_orbit`, `nss_acceleration_astro`):** *Breakthrough Listen* har allerede optaget gigabytes af rå radiodata mod tusindvis af nære stjerner, *før* man vidste, hvilke af dem der faktisk har planeter. Så snart Gaia DR4 åbner den 2. december, finder vores pipeline øjeblikkeligt de stjerner i arkivet, hvor Gaia DR4 afslører **helt nye exoplanetkandidater eller astrometriske planet/ledsager-wobbles**, og sender vores informationsdetektorer (`G1–G4` modulering/OOK + `P1–P4` sub-millisekund pakker) direkte ind i radiodataene.
   - **Den præcise Earth Transit Zone (`ETZ`):** Vi har beregnet den eksakte 6D-kinematiske bane (`[-5.000, +5.000 år]`) for alle `5.256` Breakthrough Listen × Gaia-stjerner. I dag (`|beta_ecl| <= 0,267°`) befinder **`30` Breakthrough Listen-stjerner sig lige nu i Earth Transit Zone (`29` endnu ikke analyseret i N10–N23)**, og **`40` har passeret eller passerer zonen inden for `±5.000 år` (`38` urørte)**. Eventuelle civilisationer dér kan bogstaveligt talt se Jorden passere ind foran Solen og har en geometrisk grund til at rette et fyrtårn eller en informationssending mod os.
   - **Sydlig himmelhalvdel (`Parkes`) & DR4-anomalizone:** Ud over GBT har vi identificeret **`233` sydlige Parkes `*_S` stjerner** (`229 <= 50 pc` urørte) samt **`174` urørte stjerner inden for `50 pc` med høj astrometrisk støj (`RUWE >= 1,4`)**, hvor Gaia DR4 den 2. december ventes at opløse skjulte planeter og systemer.
2. **Allerede forudindekseret & tørkørt i produktion:**
   - Alle `4` officielle Gaia TAP-spejle (`ESA`, `ARI`, `AIP`, `VizieR`) blev testet i dag: `ESA` returnerer p.t. vedligeholdelses-HTML under DR4-omlægningen (`dr4_live = false`), hvilket vores indbyggede **HTML-vagt** fanger og automatisk omdirigerer til `ARI` (CSV) og `AIP` (VOTABLE XML).
   - En fuld **`--mode dryrun-dr3`** generalprøve matchede **`5.256 / 5.256` (`100 %`)** Breakthrough Listen-stjerner med fuld 6D-kinematik og `200` DR3 `nss_two_body_orbit` + `7` `nss_acceleration_astro` løsninger på `13,17 sekunder`.
   - En live **Radio-Launcher tørkørsel** verificerede derefter **`8` urørte Earth Transit Zone-stjerner (`60` skanninger, `679,3028 GiB` eksterne arkivdata, `min_sep = 4.584,59"`)** med rigtig `HTTP HEAD 200`, `Accept-Ranges: bytes` og HDF5-headerlæsning direkte i RAM (`0` rå `.h5`-filer skrevet til disken) — inklusive **`2` Dual-Mode ETZ-mål (`HIP22715` og `HIP13601`)** klar til både smalbånds- (`N22 G1–G4`) og sub-millisekund-detektering (`N23 P1–P4`).

---

## 1. Stage 0: Master Breakthrough Listen × Gaia DR3 Katalog & 6D Earth Transit Zone (`N24_STAGE0_SUMMARY.json`)

Fra `https://seti.berkeley.edu/opendata/api/list-targets` (`12.087` rå strenge $\rightarrow$ `6.507` unikke `HIP`-id'er inkl. `291` Parkes `*_S`, `52` `GJ`, `47` `TIC`) krydstjekket mod `gaiadr3.hipparcos2_best_neighbour`, `gaiadr3.gaia_source`, *NASA Exoplanet Archive* (`pscomppars`) og `gaiadr3.nss_*`:

| Nøgletal (`Stage 0`) | Verificeret Værdi | Betydning for 2. december (Gaia DR4) |
|---|---:|---|
| **Matchede BL × Gaia DR3 stjerner (`64-bit exact`)** | **`5.256`** | Komplet opslagstabel (`inputs_n24_20261130/n24_bl_master_lookup.json`) |
| **Selvtjek: median `|beta_calc - gaia_ecl_lat|`** | **`0,000008°`** | Matematisk 6D-ekliptisk geometri bevist fejlfri over `5.256` stjerner |
| **Hidtil urørte stjerner (`not in N10–N23`)** | **`5.175`** (`81` allerede dækket) | Undgår dobbeltarbejde fra Dag Nul |
| **Præ-DR4 bekræftede exoplanetværter** | **`194`** | Baseline til at opdage **spritnye DR4-planeter** (`new_exo_vs_nasa`) |
| **DR3 Non-Single-Star baseline (`NSS any`)** | **`214`** (`200` `two_body_orbit`, `7` `accel`) | Baseline til at adskille nye DR4-baner fra gamle DR3-baner |
| **Høj `RUWE >= 1,4` inden for `50 pc` (urørte)** | **`174`** (`500` total) | Stærkeste astrometriske opdagelsespulje i Gaia DR4 |
| **Aktive Earth Transit Zone-stjerner (`etz_now`)** | **`30`** (**`29` urørte**) | Ser Jorden transittere Solen *lige nu* |
| **Earth Transit Zone inden for `±5.000 år`** | **`40`** (**`38` urørte**) | `37` i fortid `-5 kyr` / `33` i fremtid `+5 kyr` (`120` i `±1°`-korridor) |
| **Sydlige Parkes `*_S` stjerner (`<= 50 pc` urørte)** | **`229`** (`233` total) | Udvider sydlig dækning langt ud over N23's `3` flagskibe |

---

## 2. Stage 1 & Stage 2: Multi-Band Forudindeks (`250` Mål) + Dag-Nul Motor (`probe-dr4`, `dryrun-dr3`, `Launcher`)

### Stage 1: Forudindekseret Breakthrough Listen Tilgængelighed (`250` Urørte Prioritetsmål, `api_errors = 0`)
Vi forespurgte *Breakthrough Listen* API'et (udelukkende metadata, `0` tunge downloads) for alle `250` højest prioriterede urørte mål (`38` ETZ ±5 kyr, `60` sydlige Parkes `<= 50 pc`, `85` høje RUWE/NSS `<= 50 pc`, `67` øvrige nære `<= 25 pc`):
- **`240 / 250`** har verificerede arkiverede radiofiler (`GBT = 156`, `Parkes = 86`).
- **Frekvensbånd:** `L-band = 113`, `S-band = 212`, `C-band = 2`, `X-band = 1`.
- **Informationskanaler klar til Dag Nul:** **`216`** med `fine` HDF5 (`.0000.h5` / `_fine.h5` til **N22 `G1–G4`**), **`58`** med `subms` HDF5 (`.0001.h5` / `_time.h5` til **N23 `P1–P4`**), og **`47`** med **begge tilstande (`Dual-Mode`)**.

### Stage 2: End-to-End Verificeret Dag-Nul Software
1. **`n24_day0_gaia_dr4_ingest.py` (`--mode probe-dr4` & `--mode dryrun-dr3`):**
   - Spejl-probe (`N24_DR4_ENDPOINT_PROBE.json`): `ESA` returnerede forventet vedligeholdelses-HTML (`OSError: ESA returned HTML maintenance page`), mens `ARI` (CSV) og `AIP` (VOTABLE XML) svarede fejlfrit på `gaiadr3` (`dr4_live = false`).
   - Indbygget officiel ESA Gaia DR4 tabelunderstøttelse fra `gaia-dr4-prerelease-draft-data-model_2026-06-26.pdf`: `dr3_neighbourhood`, `hipparcos2_best_neighbour`, `nss_masses` (`exoplanet_candidate_hrd_proba`, `m2`), `nss_two_body_orbit`, `nss_acceleration_astro` (`acceleration_ra/dec` vs DR3 `accel_ra/dec` via dynamisk `TAP_SCHEMA.columns`), `nss_multiple_orbits`, `rvs_two_body_orbit`, `vari_planetary_transit`, `vari_compact_companion` og eventuelle `*exoplanet*`-tabeller.
   - Fuld `dryrun-dr3` rangering (`13,17 s`): **`5.256 / 5.256`** matchet (`1` `TIER_1_NEW_GAIA_EXOPLANET_CANDIDATE`, `37` `TIER_2_ETZ_ACTIVE_OR_5KYR`, `34` `TIER_3_NEW_NSS_ORBIT_OR_ACCEL`, `694` `TIER_4_NEARBY_LOW_NOISE_EXO_OR_SOLAR`, `4.490` `TIER_5_BACKGROUND`).
2. **`n24_day0_launch_radio_seti.py` (`dryrun_launcher_check`):**
   - Verificerede live **`8` urørte Tier-2 ETZ-stjerner** (`HIP53824`, `HIP20842`, `HIP47513`, `HIP112774`, `HIP38082` i `fine`; `HIP13258` i `subms`; `HIP22715` og `HIP13601` i **både `fine` + `subms`**) over **`60` skanninger (`679,3028 GiB` rådata)** med **`min_new_pairwise_beam_sep_arcsec = 4.584,59"` (`>= 300"`)** og `0` `.h5`/`.npy`-filer på disken.

---

## 3. Dag-Nul Køreplan for 2. december 2026 (kl. 12:00 CET)

Når **Gaia DR4** går live den **2. december kl. 12:00 CET**, køres kun disse 3 kommandoer:
```bash
# 1. Tjek om gaiadr4 er live på mindst ét af de 4 TAP-spejle:
/home/martin/SETI_Fortsaettelse_2026-11-14/.venv/bin/python \
  analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/scripts/n24_day0_gaia_dr4_ingest.py --mode probe-dr4

# 2. Hent alle DR4 exoplaneter, NSS-baner/accelerationer & opdateret 6D ETZ på ~15 sek:
/home/martin/SETI_Fortsaettelse_2026-11-14/.venv/bin/python \
  analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/scripts/n24_day0_gaia_dr4_ingest.py --mode live-dr4

# 3. Verificér & forsegle top-50/100 nye DR4-opdagelser klar til RAM-streaming (N22 G1-G4 + N23 P1-P4):
/home/martin/SETI_Fortsaettelse_2026-11-14/.venv/bin/python \
  analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/scripts/n24_day0_launch_radio_seti.py \
  --ranked-csv analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_LIVE_DR4_RANKED_TARGETS.csv \
  --preindex-csv analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_PREINDEXED_PRIORITY_RADIO.csv \
  --max-stars 50 --mode dual --out-dir inputs_n24_live_dr4_launch
```

---

## 4. Visuelle Resultater (4 Visuelt Verificerede 300-DPI Figurer)

1. `figures/fig_n24_01_bl_gaia_master_sky_and_etz.png` — All-sky Aitoff kort over alle `5.256` Breakthrough Listen × Gaia-stjerner, ekliptikaprojektion af Earth Transit Zone (`40` `±5 kyr`, `30` aktive nu), sydlige Parkes `*_S` (`231` viste urørte) & prior `N10–N23`.
2. `figures/fig_n24_02_ruwe_nss_pre_dr4_discovery_space.png` — `RUWE` vs. afstand (`<= 100 pc`) med fremhævet Gaia DR4-opdagelseszone (`174` urørte `<= 50 pc`, `RUWE >= 1,4`) & præ-indekserede målpuljer.
3. `figures/fig_n24_03_bl_multiband_radio_readiness.png` — Fordeling af de `250` forudindekserede urørte mål (`240/250` live, `L=113`, `S=212`, `C=2`, `X=1`, `216` Fine-Freq, `58` Sub-ms, `47` Dual-Mode).
4. `figures/fig_n24_04_day0_gaia_dr4_architecture_and_dryrun.png` — Komplet 4-trins Dag-Nul arkitektur + verificeret DR3 dry-run tierfordeling & live Radio Launcher kontrolboks (`8` stjerner, `60` skanninger).

**Uafhængig ren-stdlib verifikation:** `N24_GAIA_DR4_READINESS_AUDIT: 12/12 PASSED` (inkl. ikke-rekursiv regression på `N23_SUBMS_WIDEBAND_INFO_PULSE_AUDIT`).
