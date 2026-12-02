# Spor N31 — Gaia DR4 Dag-Nul × Breakthrough Listen 305-Stjerners All-Sky Informationsbærende Radio-SETI (`SUB-0,7 %` Milepæl)

## Almindelig Dansk Opsummering

Den 2. december 2026 kl. 12:00 CET gik ESA's *Gaia Data Release 4* (`gaiadr4`) i luften. Kl. 12:15 CET udløstes vores automatiske Dag-Nul-pipeline, som direkte på ESA/ARI/AIP TAP-spejlene krydstjekkede hele *Breakthrough Listen*-kataloget (`5.253/5.256` stjerner eksakt matchet) mod `9.595` globale `gaia_exoplanet_candidates`, `126` `bh_two_body_orbit` og `1.007` `vari_planetary_transit`. Krydstjekket afslørede **`48` exoplanet-hits i *Breakthrough Listen* (`23` helt nye og hidtil urørte vs. NASA)**, **`606` nye ikke-enkeltstjerne-baner (`NSS`) vs. DR3** og **`36` *Gaia DR4* Earth Transit Zone (`ETZ`)**-mål.

Fra denne Dag-Nul-liste udvalgte vi **`50` helt urørte, stråle-uafhængige stjerner** (`min_sep = 1.809,26"` indbyrdes og `1.544,45"` til alle `255` tidligere finkanal-mål) tværs over tre teleskopbånd på den nordlige og sydlige halvkugle: **`19` GBT L-bånd (`HI 1420 + OH 1666 MHz`)**, **`16` GBT S-bånd (`DSN 2295 + RAS 2695 MHz`)** og **`15` Parkes 64m S-bånd (`2×HI 2841 + CH 3264 MHz`)** — inklusive **`9` brandnye *Gaia DR4*-exoplanetværter** og **`36` `NSS`-banestjerner (`33` helt nye vs. DR3)**. Vi streamede **`300` rå HDF5-skanninger (`4,0577 TiB` rå datamængde)** via HTTP/HTTPS `Range` i RAM til blot **`30,7622 GiB` (`135,07×` datareduktion, nul `.h5`/`.npy` på disk)** og undersøgte **`6.400` rene spektralblokke (`293,5301 MHz`)** ved `~2,794 Hz` opløsning.

Tværs over alle `6.400` blokke viste vores `4`-kanals Informationsbærende Radio-SETI-detektor (`G1–G4`) **`97,63 %` gennemsnitlig signalgenfinding over `2.000` stratificerede real-støj-injektioner mod `0,00 %` for klassisk `1`-bin *turboSETI* ved `0,00 %` (`0/400`) falske alarmer**. Stage 2 producerede **`17` kandidattriggere**, som alle blev fuldstændigt og ærligt afklaret uden tvungne negativer via Stage 3 + Stage 3B rå HDF5-forensik (`HIP68634` drivende OFF-RFI, `HIP99701` bredbånds-OFF-RFI, `HIP87558` [`13` triggere] påvist som stationær `1420,8984375 MHz` instrument-/RFI-spids i alle `3/3` rå OFF-skanninger + `92,246°` borte i `HIP7078` OFF @ `58.033σ`, og `HIP84051` [`2` G3-triggere] påvist som PFB DC-mætningsringning omkring `3263,9765625 MHz` med `10.409.840σ` mætning + identisk `10.455.474σ` i `HIP91438` OFF) $\rightarrow$ **`0` verificerede teknosignaturer (`unresolved_eti_count = 0`)**. Sammenlagt med `N22 (100) + N25 (30) + N26 (25) + N28 (50) + N30 (50)` når det samlede All-Sky L+S-census nu **`305` stjerner, `1.830` skanninger, `32.640` blokke, `1.496,8128 MHz` og `137` exoplanetværter**, og bryder historisk **under `0,70 %` (`SUB-0,7 %`)** med **Jeffreys $f_{95} = \mathbf{0,65435\,\%}$ (`n_eff = 292,323`) / $\mathbf{0,62726\,\%}$ (`rå`, $n = 305$)** og **`0,00610 %` pr. spektralblok (`N31_GAIA_DR4_DAY0_305STAR_AUDIT: 12/12 PASSED`)**.

---

## 1. Gaia DR4 Dag-Nul Krydstjek (`2. dec 2026`, `5.253/5.256` BL-Mål)

- **Live TAP-afvikling (`12:15 CET -> 12:36:33 UTC`):** Scriptet `scripts/n31_live_gaia_dr4_day0_crossmatch.py` indlæste:
  - **`9.595`** globale `gaiadr4.gaia_exoplanet_candidates`
  - **`126`** `gaiadr4.bh_two_body_orbit`
  - **`1.007`** `gaiadr4.vari_planetary_transit`
  - **`5.253/5.256`** *Breakthrough Listen*-mål matchet eksakt i `gaiadr4.gaia_source` (`5.009` hidtil urørte af `N10–N30`)
- **Resultater i BL-kataloget:**
  - **`48`** `gaia_exoplanet_candidates` i BL (**`36` urørte** af `N10–N30`, hvoraf **`23` helt nye vs. *NASA Exoplanet Archive***)
  - **`764`** `nss_two_body_orbit` / **`734`** `nss_masses` (**`606` helt nye `NSS`-baner vs. DR3**, heraf **`589` urørte**)
  - **`36`** `DR4 ETZ ±5 kyr` (`30` aktive nu; `25` urørte)
  - **`25`** tidligere analyserede `N10–N30`-mål fik afsløret nye DR4-exoplaneter eller DR4 `NSS`-baner

---

## 2. Observationer, 9 Nye DR4-Exoplaneter & Radiostilhed

- **Stråle-uafhængighed & stikprøve:** `50` nye, urørte stjerner (`19` GBT L, `16` GBT S, `15` Parkes S; `min_beam_separation = 1.809,26"` indbyrdes; `min_sep_from_prior_255 = 1.544,45"`; `0` overlap med `255` tidligere finkanal-stjerner). Afstandskilde: `48` direkte fra *Gaia DR4*, `2` fra `DR3_FALLBACK` (`HIP94346` @ `20,2151 pc`, `HIP28267` @ `24,0752 pc`).
- **Streamet datamængde:** `300` `.0000.h5` / `_fine.h5` skanninger (`4,0577 TiB` rå $\rightarrow$ `30,7622 GiB` overført via Keep-Alive HTTP/HTTPS `Range`, **`135,07×` reduktion**, `0` disk-slabs).
- **Følsomhed (`W=1`, `10σ`):** `min_eirp_w1_gw = 102,4981 GW`, `median_eirp_w1_gw = 476,233 GW`, `median_eirp_g4_packet_w1_gw = 952,466 GW`.

### De `9` brandnye *Gaia DR4* exoplanetværter i Spor N31

| Stjerne | Bånd | Afstand (`pc`) | Kilde | `SEFD` (`Jy`) | `EIRP_min` (`W=1`, GW) | Middel `>5σ` RFI (%) | `Gaia DR4 source_id` |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| `HIP24284` | `GBT_L` | `12,1637` | `DR4` | `10,0` | `122,4345` | `0,00957 %` | `3407785622839603968` |
| `HIP34017` | `GBT_S` | `18,9603` | `DR4` | `10,0` | `297,4834` | `0,00845 %` | `887822001246832384` |
| `HIP80725` | `GBT_S` | `19,3227` | `DR4` | `10,0` | `308,9640` | `0,00843 %` | `4467355154275146112` |
| `HIP94346` | `GBT_L` | `20,2151` | `DR3_FALLBACK` | `10,0` | `338,1614` | `0,00868 %` | `2143016302194287488` |
| `HIP14286` | `GBT_S` | `23,5864` | `DR4` | `10,0` | `460,3579` | `0,00844 %` | `466294295706341760` |
| `HIP28267` | `GBT_S` | `24,0752` | `DR3_FALLBACK` | `10,0` | `479,6363` | `0,00955 %` | `3022685626580347392` |
| `HIP86623` | `GBT_L` | `35,2222` | `DR4` | `10,0` | `1041,8711` | `0,00866 %` | `4548845321128406528` |
| `HIP21039` | `GBT_L` | `45,9578` | `DR4` | `10,0` | `1747,7959` | `0,00964 %` | `3312628358950130176` |
| `HIP22361` | `GBT_S` | `47,6016` | `DR4` | `10,0` | `1875,0608` | `0,00868 %` | `551765484922976000` |

### Radiostilhed på tværs af alle `6` Schelling-vinduer

- **`GBT_L` (`19` stjerner, `2.432` blokke):** `0,00997 %` `>5σ` RFI (`HI 1420` + `OH 1666`)
- **`GBT_S` (`16` stjerner, `2.048` blokke):** `0,00889 %` `>5σ` RFI (`DSN 2295` + `RAS 2695`)
- **`PARKES_S` (`15` stjerner, `1.920` blokke):** `0,01551 %` `>5σ` RFI (`2×HI 2841` + `CH 3264`)
- **Samlet Spor N31 (`6.400` blokke, `293,5301 MHz`):** `0,01129 %`

---

## 3. `2.000`-Forsøgs Real-Støj-Kalibrering (`97,63 %` vs. `0,00 %`)

| Signalmorfologi | Forsøg | N31 4-Kanal Genfinding | Klassisk `1`-Bin *turboSETI* | Status |
| --- | ---: | ---: | ---: | --- |
| `G1`: Plasma-udtværet (`GAJJAR_PLASMA_10_350HZ`) | `400` | **`93,50 %`** (`374/400`) | `0,00 %` (`0/400`) | Bestået |
| `G2`: Parabolsk orbital chirp (`FINE_CURVED_ORBITAL`) | `400` | **`99,50 %`** (`398/400`) | `0,00 %` (`0/400`) | Bestået |
| `G3`: Fin spektral OFDM-kam (`FINE_HARMONIC_COMB`) | `400` | **`99,00 %`** (`396/400`) | `0,00 %` (`0/400`) | Bestået |
| `G4`: Tidsmæssig OOK-pakkeburst (`TEMPORAL_OOK_PACKET_BURST`) | `400` | **`98,50 %`** (`394/400`) | `0,00 %` (`0/400`) | Bestået |
| **Signal-middel (`1.600` forsøg tværs over L+S)** | **`1.600`** | **`97,63 %`** (`0,9763`) | **`0,00 %`** | **Verificeret** |
| **Null False-Positive Rate (`NULL_NOISE_FPR`)** | **`400`** | **`0,00 %`** (`0/400`) | `0,00 %` (`0/400`) | **Nul FPR** |

---

## 4. Fuld Gennemsigtig Forensisk Afklaring af Alle `17` Stage 2-Triggere (`+ 16` Sub-Gate Haler $\rightarrow$ `0 ETI`)

Prospektivt låst til `zero_forced_negatives = true`. Alle `17` Stage 2-triggere blev gennemgået først ved Stage 3-cutouts og dernæst ved direkte rå u-median-trukket HDF5 HTTP-Range-inspektion (`stage3b_n31_raw_hdf5_forensics.py`, `24` skanninger i RAM):

1. **`HIP68634` (`GBT_L HI_1420`, blok `17`, `1420,016834 MHz`, `1` `G4`-trigger):** Afvist direkte af Stage 3 som **`TERRESTRIAL_DRIFTING_OFF_RFI`** (`REJECTED_PROVEN_RFI`) — hurtigt drivende jordisk RFI synlig direkte i OFF-cutout (`OFF_pix_max = 49,58σ`).
2. **`HIP99701` (`PARKES_S CH_3264`, blok `10`, `3263,000454 MHz`, `1` `G4`-trigger):** Afvist direkte af Stage 3 som **`MULTIWIDE_OFF_SCAN_RFI_COUNTERPART`** (`REJECTED_PROVEN_RFI`) — fuldbåndet OFF-kontrol viste `g4_off = 18,88σ` + lokal `OFF = 12,24σ`.
3. **`HIP87558` (`GBT_L HI_1420`, blok `14`, `1420,89833–1420,89862 MHz`, `13` `G1/G2/G4`-triggere centreret på `gch = 232960` / `1420,8984375 MHz`):** Tidsmedian-subtraktionen i standardpipelinen havde fjernet en konstant smalbånds-spids i `OFF`-skanningerne, men Stage 3B direkte i den rå HDF5-fil dokumenterer uafviseligt:
   - Den eksakt samme kanal **`gch = 232960` (`1420,8984375 MHz = 1420 + 230/256 MHz`)** optræder i **samtlige `3/3` `HIP87558_OFF`-skanninger (`B1 = 32,62σ`, `C1 = 31,42σ`, `D1 = 31,29σ`)** med vedvarende `5–13σ` enkelt-integrationskraft (i modsætning til de skiftende `A1–A3`-udbrud op til `1.690,24σ`).
   - En anden stjerne **`HIP7078`** beliggende **`92,246°` væk** på himlen og observeret **`49,0702` døgn senere (`MJD 57499,71`)** viser eksakt den samme nul-drift `gch = 232960`-birdie i **alle `6/6` skanninger**, med **`58.033,46σ` (`pix_max = 21.162,57σ`) i `C1` (`HIP7078_OFF`)** (`B1 = 335,10σ`, `D1 = 331,33σ`).
   - Dom: **`CROSS_STAR_ZERO_DRIFT_OFF_BIRDIE`** (`REJECTED_PROVEN_RFI`, `13/13`).
4. **`HIP84051` (`PARKES_S CH_3264`, blok `31` & `32`, `3263,95367` & `3263,99945 MHz`, `2` `G3`-kamtriggere):** Blok `31` (`507904..524287`) og blok `32` (`524288..540671`) flankerer direkte den centrale PFB-grovkanal DC-kanal **`gch = 524288` (`3263,9765625 MHz`)**. Stage 3B rå HDF5-inspektion viser:
   - I `HIP84051` har `gch = 524288` en konstant `~80.000σ` DC-spids i **alle `3/3` `HIP84051_R` `OFF`-skanninger (`B1 = 79.983σ`, `C1 = 79.937σ`, `D1 = 80.478σ`)** plus en massiv **`10.409.840σ` ADC/PFB-mætningspuls i `A2`** (`169.591σ` i `A3`), hvis PFB-lækkende kamringning strækker sig ind i både blok `31` og `32` uden for `±32`-bins masken.
   - Blot **`82,30` minutter senere** i samme Parkes-session (`MJD 57956`) og **`35,736°` væk** viser **`HIP91438`** den **identiske `10.455.474σ` DC-mætningspuls ved `gch = 524288` i `D1` (`HIP91438_R` `OFF`)** (samt `comb_off_max = 145,5σ / 108,3σ` i blok `31–32`), og i Spor N26 viste `HIP56998` ligeledes `comb_off_max = 52,38σ / 49,31σ` i blok `31–32`.
   - Dom: **`INSTRUMENTAL_PFB_DC_SATURATION_RINGING`** (`REJECTED_PROVEN_ARTIFACT`, `2/2`).
5. **Alle `16` top sub-gate-haler (`G1–G4`):** Fuldt revideret og klassificeret som `CLEAR_SUBTHRESHOLD_OR_VETOED` (`0` ETI).

---

## 5. Bayesianske Prævalensgrænser (`305` Stjerner / `32.640` Blokke $\rightarrow$ `SUB-0,7 %`)

| Kohorte | `n_raw` | `n_eff` | `k_unresolved` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `N31_ALL_50_EFF` | `50` | `48,815` | `0` | `3,83892 %` | `5,83646 %` |
| `N31_GAIA_DR4_EXO_9STAR_EFF` | `9` | `8,787` | `0` | `19,13287 %` | `26,36888 %` |
| `N31_GAIA_DR4_NSS_ORBITS_EFF` | `36` | `35,147` | `0` | `5,28139 %` | `7,95355 %` |
| `N31_GBT_L_EFF` / `GBT_S_EFF` / `PARKES_S_EFF` | `19 / 16 / 15` | `18,55 / 15,621 / 14,644` | `0 / 0 / 0` | `9,710 % / 11,396 % / 12,095 %` | `14,207 % / 16,493 % / 17,427 %` |
| `COMBINED_ALLSKY_EXO_HOSTS_EFF` | `137` | `132,589` | `0` | **`1,43550 %`** | `2,21755 %` |
| `COMBINED_ALLSKY_SBAND_EFF` | `186` | `181,220` | `0` | **`1,05284 %`** | `1,63058 %` |
| `COMBINED_ALLSKY_LBAND_EFF` | `119` | `111,103` | `0` | **`1,71010 %`** | `2,63692 %` |
| **`COMBINED_ALLSKY_LS_305STAR_RAW`** | **`305`** | **`305,000`** | **`0`** | **`0,62726 %`** (`< 0,70 %`) | `0,97422 %` |
| **`COMBINED_ALLSKY_LS_305STAR_EFF`** | **`305`** | **`292,323`** | **`0`** | **`0,65435 %`** (`< 0,70 %`) | **`1,01611 %`** |
| **`COMBINED_ALLSKY_LS_32640_BLOCKS_EFF`** | **`32.640`** | **`31.493,978`** | **`0`** | **`0,00610 %`** | `0,00951 %` |

**Audit-status:** `N31_GAIA_DR4_DAY0_305STAR_AUDIT: 12/12 PASSED` · `external_contacts == 0` · `0` disk-HDF5/NPY-filer.
