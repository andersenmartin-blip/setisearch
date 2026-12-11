# Spor N47 — Ultra-nære naboer, C/X-bånd og sub-1 % exoplanetværter i 100 % finkanal radio-SETI (700 stjerner all-sky)

**Dato:** 11. december 2026  
**Kampagne-ID:** `SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_SUB1PCT_RADIO_SETI`  
**Konklusion:** **`0` bekræftede ETI-signaler (`external_contacts_700 = 0`)** — alle `4` Stage 2-triggere (`HIP75722` og `HIP63894`) objektivt bevist som terrestrisk/menneskelig radioforstyrrelse (`PROVEN_RFI_R1_FIXED_OFF`).

---

## 1. Hovedresultater i klart dansk

Spor N47 udvider vores finkanal (`~2,794 Hz`) radio-SETI-program med **100 nye, stråle-uafhængige stjerner** (`600` RÅ HDF5-skanninger svarende til `17,6036 TiB` fjernlagret arkivdata), streamet 100 % i RAM (`69.392.752.051 bytes = 64,63 GiB`, kun `0,359 %` af fjernvoluminet) helt uden diskfiler af `.h5`. Alle 100 stjerner ligger mindst `4.116,58"` indbyrdes fra hinanden og mindst `1.834,7"` fra alle 600 tidligere finkanal-mål fra Spor N11A–N44.

Med Spor N47 når hele programmet fire centrale videnskabelige milepæle på én gang:

1. **Samlet all-sky finkanal-program (`L+S+C+X`) bryder under `0,30 %` (`700` stjerner):**  
   På tværs af **700 unikke stjerner** (`589` nordlige GBT + `111` sydlige Parkes), `4.320` skanninger, **`85.696` rene spektrale blokke** og **`3.929,2164 MHz`** ren båndbredde giver `k = 0` uafklarede kandidater en Bayesiansk Jeffreys 95 %-øvre grænse på **`0,28505 %` (effektiv)** / **`0,27392 %` (rå)** (`0,44373 %` Uniform) — og blot **`0,00233 %`** pr. spektral blok (`n_eff = 82.593,098`).
2. **All-sky exoplanetværter bryder under `1,00 %` (`208` værter):**  
   N47 tilføjer **`44` bekræftede exoplanetværter** (Cohort B `42` + `2` blandt de ultra-nære naboer `PROXCEN_S` og `LHS138_S`) og løfter det samlede fine finkanal-antal fra `164` til **`208` exoplanetværter**. Med `k = 0` falder Jeffreys 95 %-grænsen for exoplaneter fra `1,20073 %` til **`0,94630 %`** (`n_eff = 201,761`; `1,46661 %` Uniform).
3. **Massiv kompression af højfrekvente C- og X-bånd (`4–11 GHz`):**  
   Med **`+39` GBT C-bånd** og **`+48` GBT X-bånd** vokser C-båndet fra `22` til **`61` kadencer** (Jeffreys $f_{95}$ falder fra `8,52146 %` til **`3,16684 %`**) og X-båndet fra `25` til **`73` kadencer** (Jeffreys $f_{95}$ falder fra `7,53942 %` til **`2,65347 %`**).
4. **Ny følsomhedsrekord i finkanal radio-SETI (`5,61 GW` ved Proxima Centauri):**  
   Cohort A analyserer **5 ultra-nære naboer (`1,302–4,832 pc`)**, hvilket sætter programmets hidtil skarpeste smalbånds-grænse på **`5,6112 GW` (`W=1`, `2,794 Hz`)** / **`11,2224 GW` (`G4 OOK`)** ved **Proxima Centauri (`1,302 pc`, `2` exoplaneter)** og **`5,9346 GW`** ved **Alpha Centauri AB (`1,339 pc`)**.

---

## 2. De 100 stjerner og kohorter i Spor N47

| Kohorte / Bånd | Antal i N47 | Samlet program (`700` stj.) | N47 `n_eff` | Samlet Jeffreys $f_{95}$ | Bemærkninger |
| --- | ---: | ---: | ---: | ---: | --- |
| **Alle N47-stjerner** | 100 | 700 (`4.320` scans) | 97,75 | **0,28505 %** (rå `0,27392 %`) | `12.800` nye blokke (`85.696` samlet) |
| **Cohort A: Ultra-nære naboer** | 5 | — | 4,888 | `31,12423 %` (N47) | `1,302–4,832 pc` (`PROXCEN_S` ned til `5,61 GW`) |
| **Cohort B: Exoplanetværter (total)** | 44 (`42` B + `2` A) | **208** | 43,01 (N47) / 201,761 (samlet) | **0,94630 %** | Under `1,00 %`-mærket (`< 1 i 105` værter) |
| **GBT X-bånd (`HE3_8666 + RAS_10650`)** | 48 | **73** | 46,92 (N47) / 71,17 (samlet) | **2,65347 %** | Fra `7,53942 %` før N47 (`-64,8 %`) |
| **GBT C-bånd (`PI_HI_4462 + CH3OH_6668`)** | 39 | **61** | 38,123 (N47) / 59,434 (samlet) | **3,16684 %** | Fra `8,52146 %` før N47 (`-62,8 %`) |
| **Parkes S-bånd (`HI2_2841 + CH_3264`)** | 11 | **111** | 10,753 (N47) / 107,54 (samlet) | **1,76613 %** | Inkl. `PROXCEN_S`, `ALPHACEN_S`, `LHS138_S`, `LHS288_S` |
| **GBT S-bånd (`DSN_2295 + RAS_2695`)** | 2 | **361** (`S` i alt) | 1,955 (N47) / 349,421 (`S` samlet) | **0,54779 %** (`S` samlet) | `TIC396562848` (`18,23 pc`), `TIC296739893` (`33,02 pc`) |
| **Nord GBT / Syd Parkes** | `89` / `11` | `589` / `111` | `565,08` / `107,54` | `0,33918 %` / `1,76613 %` | Komplet to-halvkugle-dækning |

### Cohort A (`5` ultra-nære naboer) og følsomhedsrekorder
*Bemærk om manifestet (`stage0_n47_log.json`):* **`LHS1140`** blev eksplicit udeladt med årsagen `LEGACY_FILTERBANK_NOT_H5`, fordi Breakthrough Listen kun udstiller ældre `.fil`-filterbankfiler frem for `.0000.h5`/`_fine.h5` for dette mål, **`TIC267574918`** blev udskiftet (til fordel for `TIC259168516` / TOI-1680) pga. `UNCHUNKED_FULLROW_67M` (`chunks=[1,1,67108864]`), og `6` `TIC`-stjerner blev frasorteret pga. stråleoverlap `< 300"` mod de første `600` stjerner (`BEAM_PRIOR_600_LT_300`).

| Stjerne (ID) | Navn | Bånd / Teleskop | Afstand (`pc`) | Exoplaneter | EIRP `W=1` (`GW`) | EIRP `G4 OOK` (`GW`) | EIRP `W=10` (`GW`) | Middel `>5σ` RFI |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `PROXCEN_S` | Proxima Centauri | `PARKES_S` (Parkes) | 1,3020 | 2 | **5,6112** | **11,2224** | 17,7441 | 0,00829 % |
| `ALPHACEN_S` | Alpha Centauri AB | `PARKES_S` (Parkes) | 1,3390 | 0 | **5,9346** | **11,8693** | 18,7669 | 0,00834 % |
| `GJ15A` | GJ 15 A (Cohort B) | `GBT_X` (GBT) | 3,5624 | 2 | **15,7525** | 31,5050 | 49,8137 | 0,00910 % |
| `HIP8102` | tau Cet (Cohort B) | `PARKES_S` (Parkes) | 3,6512 | 3 | 44,1269 | 88,2538 | 139,5415 | 0,00840 % |
| `LHS138_S` | YZ Cet (`GJ 54.1`) | `PARKES_S` (Parkes) | 3,7120 | 3 | 45,6088 | 91,2175 | 144,2275 | 0,00831 % |
| `LHS292` | LHS 292 (`GJ 3622`) | `GBT_C` (GBT) | 4,5570 | 0 | **17,1842** | 34,3685 | 54,3413 | 0,00837 % |
| `LHS288_S` | LHS 288 (`GJ 3618`) | `PARKES_S` (Parkes) | 4,8320 | 0 | 77,2834 | 154,5668 | 244,3915 | 0,00838 % |

![Figur 1 — N47 himmelkort og 700-stjerners vækst](../figures/fig_n47_01_allsky_700star_ultranearby_cx_exo_map.png)
![Figur 3 — Afstand mod smal-bånds EIRP-følsomhed](../figures/fig_n47_03_eirp_sensitivity_ultranearby_record.png)

---

## 3. Blind-Spot v3 kalibrering på ægte C/X/S-båndsstøj (`2.000` forsøg)

Før produktionsstart blev den fire-kanals Blind-Spot v3-detektor (`G1`–`G4`) samt klassisk `1`-bin fixed-threshold-søgning (`>= 10σ`) forudgående låst i `METHOD_LOCK.json` (`2026-12-11T13:25:00.288484+00:00`, byte-identisk med `IMPLEMENTATION_LOCK.json`). Efter endt skanning blev alle `2.000` stratificerede injektioner kørt på `100` empiriske støjfliser fra selve de 100 N47-stjerner (`400` forsøg pr. morfologi):

- **`G1` (`GAJJAR_PLASMA_10_350HZ`, plasma-udtværede signaler `10–350 Hz`):** `379 / 400` = **`94,75 %`** (klassisk `1`-bin: **`0,00 %`**)
- **`G2` (`FINE_CURVED_ORBITAL`, parabolisk de-chirp):** `398 / 400` = **`99,50 %`** (klassisk `1`-bin: **`0,00 %`**)
- **`G3` (`FINE_HARMONIC_COMB`, sidebåndskam / ACF):** `397 / 400` = **`99,25 %`** (klassisk `1`-bin: **`0,00 %`**)
- **`G4` (`TEMPORAL_OOK_PACKET_BURST`, digitale pakkeburst):** `390 / 400` = **`97,50 %`** (klassisk `1`-bin: **`0,00 %`**)
- **`NULL_NOISE_FPR` (ren empirisk baggrundskontrol):** `0 / 400` = **`0,00 %` falsk positiv-rate**
- **Samlet gennemsnitlig 4-morfi genfinding:** **`97,75 %`** mod **`0,00 %`** for klassisk `1`-bin søgning.

Spektrummiljøet i N47 viste usædvanlig lav forstyrrelse tværs over de `12.800` rene blokke (`585,84 MHz` samlet ren båndbredde): median 5σ-RFI var `0,00866 %` i `GBT_C` (`4.992` blokke), `0,00936 %` i `GBT_X` (`6.144` blokke) og `0,00838 %` i `PARKES_S` (`1.408` blokke).

![Figur 2 — 2.000-trials stratificeret Blind-Spot v3 benchmark](../figures/fig_n47_02_calibration_2000trial_blindspot_v3.png)
![Figur 4 — Empirisk RFI-rolighed på tværs af 12.800 blokke](../figures/fig_n47_04_cxband_rfi_quietness_and_blocks.png)

---

## 4. Stage 2-triggere og prospektiv Stage 3-forensik (`zero_forced_negatives: true`)

I produktionskørslen (afsluttet `2026-12-11T17:18:52.032359+00:00`) fremkom i alt **`4` Stage 2-triggere** (`3` i `G1` og `1` i `G2`; `0` i `G3` og `0` i `G4`) samt **`16` tærskelnære haler**. Med reglen `zero_forced_negatives: true` hentede `stage3_n47_forensic_vetting.py` de friske rå `OFF`-skanninger direkte i RAM (`24` skanninger, `1.428.689.988 bytes` = `1,33 GiB`) og udsatte hver trigger for de låste forensiske søjler (`R5 PFB DC`, `R1_FIXED_OFF >= 7,5σ`, `F1_DRIFT_OFF >= 7,0/8,5/8,5σ`, `K1_SIDEBAND_COMB_OFF r >= 0,40 med >=2 sidebånd >= 5σ`, og `F2_SAME_SESSION_PEER`):

| Stjerne | Bånd / Vindu | Blok | Kanal | Frekvens (`MHz`) | ON 2nd-Min | Lokal Stage-2 OFF | `R1_FIXED_OFF` | `F1_DRIFT_OFF` | `K1` Sidebånd (`r`) | Stage 3-dom (`unresolved=0`) |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `HIP75722` | `GBT_C` / `PI_HI_4462` | 32 | `G2` | 4461,9138852 | `15,580σ` | `4,763σ` | **`12,870σ`** | **`30,186σ`** | `0,5189` (`n=1`) | **`PROVEN_RFI_R1_FIXED_OFF`** |
| `HIP63894` | `GBT_X` / `HE3_8666` | 30 | `G1` | 8666,0699847 | `14,264σ` | `4,564σ` | **`24,941σ`** | **`17,018σ`** | **`0,9996` (`n=18`)** | **`PROVEN_RFI_R1_FIXED_OFF`** |
| `HIP63894` | `GBT_X` / `HE3_8666` | 31 | `G1` | 8666,0284579 | `15,915σ` | `3,841σ` | **`36,679σ`** | **`28,804σ`** | **`0,9999` (`n=41`)** | **`PROVEN_RFI_R1_FIXED_OFF`** |
| `HIP63894` | `GBT_X` / `HE3_8666` | 32 | `G1` | 8666,0027926 | `16,277σ` | `4,861σ` | **`33,200σ`** | **`25,638σ`** | **`0,9999` (`n=37`)** | **`PROVEN_RFI_R1_FIXED_OFF`** |

Alle `4/4` Stage 2-triggere bryder altså **både** den faste `R1_FIXED_OFF`-tærskel (`12,87–36,68σ >= 7,5σ`) **og** den de-chirpede `F1_DRIFT_OFF`-tærskel (`17,02–30,19σ >= 8,5σ`), mens de tre `HIP63894`-triggere i `8666 MHz` desuden viser nærmest perfekt kam-korrelation mellem ON og OFF (`r = 0,9996–0,9999` over `18–41` sidebånd). Alle `16` sub-tærskel-haler i `N47_TOP16_FORENSIC_VETTING.csv` har tilsvarende høj `OFF`-aktivitet eller negativ margin til Stage 2-grænsen. Dermed står Spor N47 tilbage med **`unresolved_eti_stars_n47 = 0`** og hele den 700-stjerners finkanal-serie med **`external_contacts_700 = 0`**.

![Figur 5 — Stage 2 og Stage 3 forensisk opsummering](../figures/fig_n47_05_stage2_stage3b_forensics_summary.png)
![Figur 6 — Progression fra 600 til 700 stjerner og sub-1 % exoplanetværter](../figures/fig_n47_06_700star_exo_sub1pct_and_cx_progression.png)

---

## 5. Reproducerbarhed og uafhængig audit (`12/12 PASSED`)

- **Prospektiv blindlåsning:** `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` forseglet `2026-12-11T13:25:00.288484+00:00` (`locked_utc == sealed_utc`), `4` timer før produktionens afslutning (`17:18:52 UTC`) og Stage 3 (`17:26:59 UTC`).
- **Diskhygiejne:** `0` `.h5`/`.hdf5`/`.npy`/`.tmp`/`.pyc`, `0` `__pycache__` og `0` efterladte checkpoints. `N47_CALIBRATION_AND_SUMMARY.npz` fylder `2.772.763 bytes` (`2,64 MiB`).
- **Uafhængig verifikation:** `/usr/bin/python3 -B -S audit_n47_release.py` genberegner eksakt alle Beta-PPF/Jeffreys-øvre grænser fra bunden af ren Python-stdlib og verificerer `N47_ULTRANEARBY_CXBAND_EXOPLANET_AUDIT: 12/12 PASSED`.
