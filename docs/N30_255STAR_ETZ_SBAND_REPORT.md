# Spor N30 — Komplet `11/11` GBT S-Bånds `ETZ ±5 kyr` & Sub-`0,80 %` (`0,78487 %` eff / `0,74966 %` rå) `255`-Stjerners All-Sky Informationsbærende Radio-SETI Census

**Kampagne-ID:** `SPOR_N30_ETZ_COMPLETE_AND_255STAR_ALLSKY_SBAND_INFO_RADIO_SETI`  
**Afsluttet (Stage 3 UTC):** `2026-12-01T17:27:57.833018+00:00`  
**Audit-status:** `N30_255STAR_ETZ_SBAND_AUDIT: 12/12 PASSED`  
**Teleskop & vinduer:** *GBT 100m* S-bånd (`DSN 2295`: `2293,0664–2297,3811 MHz` + `RAS 2695`: `2692,8221–2697,3633 MHz`, finopløsning `2,7940 Hz`)

---

## Almindelig Dansk Opsummering

I **Spor N30** har vi analyseret endnu **`50` helt friske og hidtil urørte stjerner** (`300` *Breakthrough Listen* *GBT 100m* S-bånds-skanninger) i de to særligt radiostille internationale beskyttelsesvinduer omkring `2295 MHz` (*Deep Space Network*) og `2695 MHz` (*Radio Astronomy Service*). Det bringer hele vores finkanal-kortlægning på tværs af nord- og sydhimlen (`L`-bånd + `S`-bånd) op på **`255` stråle-uafhængige stjerner**, **`1.530` skanninger** og **`26.240` rene spektralblokke** (`1.203,2827 MHz` samlet ren båndbredde).

Det vigtigste resultat er todelt:
1. **Fuldstændig dækning af *GBT* S-bånds Jordens Transit-Zone (`ETZ ±5 kyr`):** Med de `2` sidste gyldige 6-skanningers S-bånds-mål (`HIP33537` og `HIP22715`) har vi nu undersøgt **`11/11 = 100 %`** af alle gyldige 6-skanningers `ABACAD`-mål i *Breakthrough Listen*s S-bånds-arkiv inden for Jordens Transit-Zone (`9` i Spor N25 + `2` i Spor N30; `f_95 = 16,07561 %` effektivt). Derudover rummer Spor N30 **`15` bekræftede exoplanetværter med `29` planeter** (bl.a. `GJ 876` blot `4,6721 pc` væk, `GJ 251`, `Ross 458`, `υ And` og `TOI-5789`) samt **`36` nærliggende stjerner med høj Gaia `RUWE >= 1,4`** (op til `RUWE = 14,833` hos `HIP77409`), som i morgen kan afsløre nye ledsagere eller exoplaneter i **Gaia DR4**.
2. **Ny historisk milepæl under `0,80 %` (`sub-0,8%`) og `0` ETI-signaler:** Vores 4-kanals Blind-Spot v3-algoritme genfandt i snit **`97,56 %`** af realistiske informationsbærende kunstsignaler (`92,75 %` plasma-spredte, `100,00 %` krumme banedrift-chirps, `97,75 %` fine harmoniske kamme og `99,75 %` digitale *OOK*-datapakker mod **`0,00 %`** hos klassisk 1-bin *turboSETI*) ved **`0,00 %` falsk-positiv rate (`0/400`)**. I selve de `6.400` rene S-bånds-blokke fandtes **`0` Stage 2-triggere**, og alle **`16` top sub-tærskel-haler** blev entydigt afklaret som ren termisk støj (`14`) eller jordbaseret `OFF`-skan-RFI (`2`) $\rightarrow$ **`0` verificerede ETI-signaler (`unresolved_eti_count = 0`, `external_contacts = 0`)**. Ved `k = 0` giver det en øvre 95 %-grænse (Jeffreys) på **`0,78487 %` (`effektiv`, `n_eff = 243,508`) / `0,74966 %` (`rå`, `n = 255`)** — første gang vores finkanal informationsbærende radio-SETI bryder **`< 0,80 %`**.

Alt dette er kørt direkte via HTTP `Range`-streaming i RAM (`30,629 GiB` hentet ud af `4,5654 TiB` rå HDF5-arkiver = **`152,63×` båndbreddebesparelse**, nul lokale `.h5`-filer), og den automatiske **Gaia DR4 Dag-Nul-udløser** for i morgen den 2. december 2026 (`task-31675`) kører fortsat uforstyrret.

---

## 1. Stikprøve (`50` Urørte Stjerner) & Prospektiv Lås

- **Stråle- og overlap-isolation:** Alle `50` stjerner (`n30_sband_manifest.json`) har `0` overlap med samtlige `205` tidligere finkanal-stjerner (`N11A`, `N13`, `N22`, `N25`, `N26`, `N28`). Minimal indbyrdes vinkelafstand er **`5.247,15"`** (`> 300"` GBT S-bånds-krav), og minimal afstand til alle `205` forudgående stjerner er **`1.893,25"`**.
- **Kohorte-sammensætning (`50` stjerner, `300` `.0000.h5` `ABACAD`-skanninger):**
  - `COHORT_A_ETZ_ACTIVE_OR_5KYR`: **`2`** stjerner (`HIP33537`, `HIP22715`, `0` aktive nu, `2` inden for `±5 kyr`), som lukker `11/11 = 100 %` af gyldige 6-skanningers GBT S-bånds `ETZ ±5 kyr`-kadencer sammen med de `9` i Spor N25 (`27` øvrige ETZ-mål i BL-arkivet har kun snapshot-skanninger eller L-bånd).
  - `COHORT_B_NEARBY_EXOPLANET_HOST`: **`15`** værtsstjerner med **`29`** bekræftede planeter (`GJ876` `4,6721 pc`, `HIP33226 / GJ 251` `5,5846 pc`, `HIP63510 / Ross 458`, `HIP98698`, `HIP7513 / ups And`, `HIP98767`, `HIP6379`, `HIP81375`, `HIP99452 / TOI-5789`, `HIP96258`, `HIP25486`, `HIP21547 / 51 Eri`, `HIP75458 / iot Dra`, `HIP99770`, `HIP114971 / gam Psc`).
  - `COHORT_C_HIGH_RUWE_PRE_DR4`: **`33`** yderligere *Pre-DR4* høj-RUWE / nære stjerner; samlet set har **`36`** ud af de `50` N30-stjerner `Gaia DR3 RUWE >= 1,4` (maks. `RUWE = 14,833` for `HIP77409`).
- **Prospektiv kryptografisk forsegling:** Både `METHOD_LOCK.json` (`locked_utc`) og `IMPLEMENTATION_LOCK.json` (`sealed_utc`) blev forseglet **`2026-12-01T17:21:50.134741+00:00`** med SHA-256 over manifest, stage0-script og analyse-script — strengt før produktionskørslens afslutning **`2026-12-01T17:27:36.386285+00:00`**.

---

## 2. Dobbelt ITU S-Bånds Schelling Radiostilhed & `2.000`-Forsøgs Kalibrering

- **Dobbelt ITU-beskyttede vinduer (`6.400` rene blokke, `293,0072 MHz`):**
  - `DSN_2295` (`2293,0664–2297,3811 MHz`): `3.200` rene blokke med middelfraktion `>5σ` RFI på kun **`0,00863 %`**.
  - `RAS_2695` (`2692,8221–2697,3633 MHz`): `3.200` rene blokke med middelfraktion `>5σ` RFI på kun **`0,00877 %`**.
- **`2.000`-forsøgs injektionstest på `100` ægte radiostille GBT S-bånds-fliser:**
  - `G1_GAJJAR_PLASMA_BROADENED`: **`92,75 %`** (klassisk `1`-bin `0,00 %`).
  - `G2_PARABOLIC_DECHIRP` (buet banedrift): **`100,00 %`** (klassisk `1`-bin `0,00 %`).
  - `G3_FINE_SPECTRAL_COMB_V2` (harmonisk OFDM-kam): **`97,75 %`** (klassisk `1`-bin `0,00 %`).
  - `G4_TEMPORAL_OOK_PACKET_BURST` (digital OOK-pakke): **`99,75 %`** (klassisk `1`-bin `0,00 %`).
  - **Samlet middelfuldstændighed:** **`97,56 %`** (`eff_weight = 0,9756` pr. stjerne) mod **`0,00 %`** klassisk *turboSETI*, ved **`0,00 %` Null-FPR (`0/400`)**.
- **Afstandskalibreret sensitivitet (`10σ` $W_1$ EIRP):** Minimum **`18,0633 GW`** (`GJ 876`, `4,6721 pc`; `36,1266 GW` for `G4` pakke), median **`570,268 GW`** (`1.140,536 GW` for `G4` pakke) — dvs. mere end `35×` dybere end Arecibos `20 TW` planetradar.

---

## 3. Stage 3 Forensisk Eftersyn & `16/16` Sub-Gate-Haler

- **Stage 2-triggere (`ABACAD` 3× ON / OFF-veto / modulationskontrast):** **`0`** på tværs af alle `50` stjerner og `6.400` blokke.
- **`16/16` top sub-tærskel-haler (`4` pr. kanal `G1–G4`) efterset i `N30_STAGE3_FORENSIC_VETTING.csv`:**
  - `G1` top (`HIP87108 = 6,039σ`, `HIP75458 = 5,907σ`, `HIP42172 = 5,854σ`, `HIP115142 = 5,798σ`): Alle **`< 14,0σ`** med `OFF = 0,0σ` $\rightarrow$ `SUBTHRESHOLD_NOISE_TAIL`.
  - `G2` top (`HIP22715 = 4,712σ`, `HIP7748 = 4,651σ`, `HIP44901 = 4,649σ`, `HIP33537 = 4,643σ`): Alle **`< 14,0σ`** med `OFF = 0,0σ` $\rightarrow$ `SUBTHRESHOLD_NOISE_TAIL`.
  - `G3` top (`HIP22715 = 7,332σ`, `HIP73165 = 7,217σ`, `HIP114971 = 7,124σ`, `HIP75458 = 7,083σ`): Alle **`< 14,0σ`** (`OFF` `5,90–7,19σ`) $\rightarrow$ `SUBTHRESHOLD_NOISE_TAIL`.
  - `G4` top: `HIP87108` (`on_2nd = 8,438σ >= 6,8σ`, `off_max = 3,070σ`, faldt igennem `min3` / modulationskontrast $\rightarrow$ `VETOED_MIN3_OR_CONTRAST_GATE`); `HIP79882` (`on_2nd = 6,886σ`, `off_max = 6,878σ >= 6,0σ` $\rightarrow$ `VETOED_BY_OFF_SCAN_RFI`); `HIP112748` (`5,947σ`) og `HIP94376` (`5,785σ`) under `6,8σ` $\rightarrow$ `SUBTHRESHOLD_NOISE_TAIL`.
- **Samlet konklusion:** **`unresolved_eti_count = 0`**, **`external_contacts = 0`**.

---

## 4. Samlet Bayesiansk Prævalens (`k = 0`, Jeffreys & Uniform)

| Kohorte | `n_raw` | `n_eff` | Jeffreys `f_95` (%) | Uniform Bayes `f_95` (%) |
| --- | ---: | ---: | ---: | ---: |
| `N30_ALL_50_RAW` (`Spor N30`) | `50` | `50,000` | `3,75011` | `5,70480` |
| `N30_ALL_50_EFF` (`Spor N30`, kalibreret) | `50` | `48,780` | **`3,84161`** | `5,84044` |
| `N30_EXO_HOSTS_EFF` (`15` værter, `29` planeter) | `15` | `14,634` | `12,10305` | `17,43766` |
| `N30_HIGH_RUWE_PRE_DR4_EFF` (`RUWE >= 1,4`) | `36` | `35,122` | `5,28505` | `7,95887` |
| `N30_ALL_6400_BLOCKS_EFF` (`3200 DSN + 3200 RAS`) | `6.400` | `6.243,840` | `0,03076` | `0,04796` |
| **`COMBINED_ETZ_5KYR_11STAR_EFF` (`11/11` GBT S-band)** | `11` | `10,703` | **`16,07561`** | `22,58391` |
| `COMBINED_SBAND_155STAR_EFF` (`N25+N26+N28+N30`) | `155` | `150,955` | **`1,26224`** | `1,95215` |
| `COMBINED_ALLSKY_EXO_HOSTS_EFF` (`L+S`) | `128` | `123,802` | **`1,53639`** | `2,37181` |
| **`COMBINED_ALLSKY_LS_255STAR_RAW` (`1.530` scans)** | **`255`** | `255,000` | **`0,74966`** (**`< 0,80 %`**) | `1,16339` |
| **`COMBINED_ALLSKY_LS_255STAR_EFF` (`N22+N25+N26+N28+N30`)** | **`255`** | `243,508` | **`0,78487`** (**`< 0,80 %`**) | `1,21773` |
| `COMBINED_ALLSKY_LS_26240_BLOCKS_EFF` (`1.203,2827 MHz`) | `26.240` | `25.245,658` | **`0,00761`** | `0,01187` |

---

## 5. Figurer & Verifikationsstatus

Alle `6` publikationsklare 300-DPI figurer er visuelt gennemgået og godkendt (`VISUAL_REVIEW_N30.json: PASSED`):
1. `figures/fig_n30_01_sband_4ch_benchmark.png` (`281.667` B) — `2.000`-forsøgs `G1–G4` kalibrering mod `0,00 %` klassisk & `0/400` Null-FPR.
2. `figures/fig_n30_02_dsn_ras_rfi_quietness.png` (`461.656` B) — `DSN 2295` & `RAS 2695` radiostilhed pr. stjerne og spektralprofil.
3. `figures/fig_n30_03_50star_g1_g4_on_vs_off.png` (`571.763` B) — Alle `50` stjerners `ON` vs. `OFF` maks.-scorer på tværs af `G1–G4`.
4. `figures/fig_n30_04_allsky_255star_etz_sky_map.png` (`774.573` B) — All-sky Mollweide-kort over alle `255` `L+S`-stjerner og `11/11` `ETZ`-bæltet.
5. `figures/fig_n30_05_sub0p8pct_and_etz_f95.png` (`565.360` B) — Bayesiansk prævalensstige under `< 0,80 %` samt `ETZ 11/11` & exoplanet-kohorter.
6. `figures/fig_n30_06_cutouts_and_eirp.png` (`631.020` B) — Injicerede `G2`/`G4`-signaler vs. støjreference, top sub-gate haler og `10σ` EIRP-følsomhed.

**Endelig uafhængig kontrol:** `N30_255STAR_ETZ_SBAND_AUDIT: 12/12 PASSED` (`/usr/bin/python3 -S scripts/audit_n30_255star_etz_sband.py`).
