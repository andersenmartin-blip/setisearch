# Spor N34 Verifikationslog

1. **Stage 0 (`stage0_n34_build_dr4_100star_fine_manifest.py`):**
   - Udelukkede samtlige `305` tidligere finkanalstjerner (`N11A+N13+N22+N25+N26+N28+N30+N31`) og præfiltrerede `4.965` urørte *Gaia DR4*-kandidater fra `N31_LIVE_DR4_RANKED_TARGETS.csv`.
   - Verificerede live via Berkeley OpenData `query-files`/`get-cadence` + HTTP `HEAD` + `h5py` chunk-header i `ProcessPoolExecutor(max_workers=4)`: **`100` unikke stjerner** (`GBT_L=30`, `GBT_S=38`, `PARKES_S=32`; `600` skanninger; `12.800` blokke; `8,2422 TiB` rå; `min_sep_internal = 3.260,23"`; `min_sep_prior_305 = 1.942,47"`).
2. **Tørkørsel (`--dry-run-stars 3 --star-workers 3`):**
   - `HIP10395` (`PARKES_S`), `HIP57802` (`GBT_L`), `HIP23311` (`GBT_S`): `384` blokke, `400` benchmark-forsøg $\rightarrow$ **`97,81 %`** snit-følsomhed (`G1=93,75 %`, `G2=100,00 %`, `G3=98,75 %`, `G4=98,75 %`), **`0,00 %` Null FPR**, **`0,00 %`** klassisk, `0` triggere, RSS `135.176 KB`. Alle `dry_*` og `checkpoints/` slettet inden forsegling.
3. **Prospektiv Forsegling:**
   - `METHOD_LOCK.json` (`locked_utc`) == `IMPLEMENTATION_LOCK.json` (`sealed_utc`) = `2026-12-03T15:04:44.411518+00:00` med eksakt SHA-256 + byte-størrelse for de `3` låste filer (`stage0_n34_build_dr4_100star_fine_manifest.py`, `n34_dr4_info_radio_analyzer.py`, `n34_dr4_100star_fine_manifest.json`). Ingen af disse redigeret efterfølgende.
4. **Fuld Produktion (`100` stjerner, `--star-workers 4`):**
   - Afsluttet på `15.711,42 s` (`2026-12-03T19:26:46.867601+00:00`), `61,3473 GiB` HTTP Range strømmet i RAM (`137,58×` reduktion, `0` disk-HDF5/NPY), `2.000`-forsøgs stratificeret benchmark $\rightarrow$ **`96,19 %`** (`G1=89,25 %`, `G2=100,00 %`, `G3=97,50 %`, `G4=98,00 %`, `Null FPR=0,00 %`, klassisk `0,00 %`), `12` Stage 2-triggere. Midlertidig `results/checkpoints/` slettet straks efter skrivning af slutfiler.
5. **Stage 3 + Stage 3B Rå HDF5-Forensik (Nul Tvungne Nuller):**
   - Første Stage 3-kørsel afviste `5/12` triggere direkte og markerede ærligt `7` som `UNRESOLVED_CANDIDATE`.
   - `stage3b_n34_raw_hdf5_forensics.py` strømmede `30` rå u-subtraherede HDF5-blokke i RAM for `HIP8070`, `HIP57802`, `HIP59406`, `HIP71181`, `HIP60559` og afslørede entydigt `1420,8984375 MHz` (`3/3` OFF `218–4.826σ` / `13.048σ` px, identisk med `HIP7078` `-99,5 min` og N31 `HIP87558` `96,19°`) og `1420,0000 MHz` blok-51 RFI (`18–40σ` `3/3` OFF + `6,63–7,40σ` lokale OFF-pixels + `HIP60559`/`HIP71181` krydsmatch `0,78 kHz`). Revideret Stage 3 gav **`12/12` `REJECTED_PROVEN_RFI`**, **`16/16` haler opklaret**, **`0` ETI**, `COMBINED_ALLSKY_LS_405STAR_EFF = 0,49284 %` (`< 0,50 %`).
6. **Visuel Kontrol (`VISUAL_REVIEW_N34.json`):**
   - `6/6` `300-DPI` PNG-figurer inspiceret visuelt, justeret mod overlejringer (`fig_n34_02` whisker-etiketter, `fig_n34_03` legende-placering og spidsannoteringer, `fig_n34_04` bund-legende & offset, `fig_n34_06` reelle Stage 3B forensiske dynamiske spektre) og godkendt (`6/6 PASSED`).
7. **Ren-Stdlib Audit & Synkronisering:**
   - `/usr/bin/python3 -S scripts/audit_n34_release.py` $\rightarrow$ **`N34_GAIA_DR4_405STAR_AUDIT: 12/12 PASSED`** (inkl. ikke-rekursiv regression af Spor N33 og Spor N31).
