# Rapport — Spor N60: Sydhimmel-Udvidelse med `100` `Parkes/Murriyang` Ultra-Wideband Low (`PKSUWL`) Stjerner (`HI 1420,4 + 2×HI 2840,8 MHz`, `1.100` Fin-Kanal / `1.403` Union, `k = 1`)

- **Kampagne-ID:** `SPOR_N60_PARKES_UWL_100STAR_SOUTH_SUB1PCT_WATERHOLE_RADIO`
- **Dato:** 23. december 2026
- **Blindlåst (UTC):** `2026-12-23T20:14:32.865903+00:00` (prospektivt forseglet før produktionskørsel)
- **Afsluttet (UTC):** `2026-12-23T21:20:04.898955+00:00` (analysator) · `2026-12-23T21:20:40.602580+00:00` (Stage 3 forensik)
- **Principper:** `100 %` radio (`PKSUWL` Sigproc `.fil`, `3,8147 Hz`), `100 %` RAM-streaming (`18,750 GiB` af `2,699 TiB` rå, `0` `.fil`/`.h5`-filer på disk), `zero_forced_negatives: true`

---

## 1. Resumé i almindeligt sprog

Med **Spor N60** gennemfører vi den **første sydlige `HI 1420,4 MHz` Vandhuls-kortlægning** i projektets historie og næsten fordobler vores sydlige fin-kanal stikprøve fra `111` til **`211` stråleuafhængige *Parkes/Murriyang*-stjerner** (`+100` nye `PKSUWL`-stjerner, `600` skanninger, `3.200` rene blokke, `199,902 MHz` båndbredde, **`0,0074 %` median RFI**). Samtidig vokser det samlede fin-kanal datasæt til **`1.100` stjerner** (`6.720` skanninger, `127.232` blokke, `5.883,712 MHz`), og vores forenede Dual-Regime union vokser til **`1.403` unikke stjerner** — og overgår dermed **Price et al. (2020)'s `1.327` stjerner**!

- **Kalibrering (`2.000` real-sky forsøg på `24` `PKSUWL`-fliser):** **`97,1875 %`** genkaldelse (`G1=92,50 %`, **`G2=100,00 %`**, `G3=98,00 %`, `G4=98,25 %`), **`0,00 %` Null FPR**, **`0,00 %` klassisk `1`-bin**.
- **Stråleuafhængighed & stikprøve:** `100/100` rene `PKSUWL`-stjerner (`0` fallback behøvet), **`9` exoplanetværter**, **`4` Dual-Regime** overlap med sub-ms (`693 → 697`), **`min_sep_prior = 1.933,3"`**, **`min_sep_internal = 1.880,5"`**.
- **Følsomhed (`SEFD = 40 Jy`):** median `EIRP (W=1) = 2.799,5 GW` (`23` ekstra `HIP`-stjerner bruger konservativ `50 pc`-fallback pga. VizieR/SIMBAD/ARI-timeout under Stage 0).

---

## 2. Ærligt fund: `1` uafklaret kandidat bevaret (`k = 1`, `HIP117542`)

Tværs over alle `3.200` rene blokke var der **kun `1` Stage 2-trigger**, og den overlevede alle `5` låste Stage 3-kontroller (`veto_metric = 7,132`, lige under `7,5σ`-tærsklen i `R1_FIXED_OFF`):

| Stjerne | Kanal | Frekvens | `ON_min3 / ON_2nd` | `OFF_max` | Status |
| --- | --- | ---: | ---: | ---: | --- |
| **`HIP117542`** | `G4_OOK_PACKET` (`w=1, d1=0`) | **`1420,00001144 MHz`** | `7,151σ / 7,707σ` | `3,733σ` | **`UNRESOLVED_ETI_CANDIDATE` (`k = 1`)** |

**Stærk teknisk indikation til Spor N61:** I `top_subthreshold_tails` dukker den **samme heltals-MHz frekvens `1420,0000 MHz`** op på to andre vidt adskilte `PKSUWL`-stjerner: **`HIP3170`** (`1420,0000000 MHz`, `G1 = 9,935σ`, `blk=14`) og **`HIP14587`** (`1420,0000191 MHz`, `G4 = 8,820σ`, `blk=14`). Det ligner et klassisk `1,000 MHz` Parkes UWL synthesizer/LO-ur-artefakt, men efter vores strenge **`zero_forced_negatives: true`**-regel afvises `HIP117542` **ikke** før en fuld dedikeret dybradio-forensik på alle `99` andre `PKSUWL`-stjerner i **Spor N61**!

---

## 3. Bayesianske `95 %` øvre grænser (ærlig `k = 1` vs. teoretisk `k = 0`-bund)

| Kohorte | `N_raw` | `N_eff` | Ærlig `k` | Jeffreys `f_95` (`k`) | Uniform `f_95` (`k`) | Teor. `k=0`-bund (pending N61) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Parkes Syd Fin-kanal (`N11A–N60`)** | `211` | `204,728` | `1` | **`1,89277 %`** | `2,28502 %` | **`0,933 %` (`< 1,00 %`!)** |
| **All-Sky `L / HI` (`Nord+Syd`)** | `326` | `310,149` | `1` | `1,25294 %` | `1,51548 %` | `0,617 %` |
| **All-Sky `S`-bånd (Fin-kanal)** | `462` | `447,577` | `1` | `0,86969 %` | `1,05313 %` | `0,428 %` |
| **Fin-kanal Exoplanetværter** | `349` | `338,651` | **`0`** | **`0,56515 %`** | `0,87813 %` | **`0,565 %`** |
| **All-Sky Fin-kanal Total (`N11A–N60`)** | `1.100` | `1.061,120` | `1` | `0,36764 %` | `0,44585 %` | **`0,181 %`** |
| **Dual-Regime Union (`Unikke`)** | **`1.403`** | `1.358,112` | `1` | `0,28734 %` | `0,34856 %` | **`0,141 %`** |
| **Dual-Regime Fællesmængde** | `697` | `671,894` | **`0`** | **`0,28535 %`** | `0,44421 %` | **`0,285 %`** |
| `N60` Isoleret (`100` `PKSUWL`) | `100` | `97,188` | `1` | `3,95071 %` | `4,74029 %` | `1,952 %` |
| `N60` Blokke (`3.200`) | `3.200` | `3.110,000` | `1` | `0,12557 %` | `0,15240 %` | `0,062 %` |

---

## 4. Figurer & Næste Skridt (**Spor N61**)

Alle `6` 300-DPI-figurer (`fig01–fig06`) er visuelt gennemgået og godkendt (`VISUAL_REVIEW_N60.json`, inkl. opdateret 3-søjle `fig05` der tydeligt adskiller ærlig `k = 1` fra `k = 0`-bunden).

**Oplagt næste skridt — Spor N61:** Målrettet dybradio-forensik (`99` `PKSUWL`-peers + udvidet `OFF`/drift/spektral analyse) af **`HIP117542` @ `1420,00001144 MHz`** for at afklare om `1420,0000 MHz`-signalet er et lokalt UWL-ur-artefakt og dermed oplåse **Parkes Syd `< 1,00 %` (`0,933 %`)**, **`1.100` Fin-kanal `0,181 %`**, og **`1.403` Union `0,141 %` (`k = 0`)**.
