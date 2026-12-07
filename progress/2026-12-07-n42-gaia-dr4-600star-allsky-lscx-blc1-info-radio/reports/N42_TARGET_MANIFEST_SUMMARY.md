# Spor N42 — Målsøgnings- og Manifestnotat (`bldata.berkeley.edu`)

- **Manifestfil:** `inputs_n42_20261207/n42_dr4_100star_fine_manifest.json` (`100` unikke *Gaia DR4*-stjerner, `600` `.0000.h5`-scanninger, `12.800` finkanal-blokke, `8,7863 TiB` rå arkivstørrelse).
- **Kilde og robusthed:** Da `https://seti.berkeley.edu/opendata/api/` returnerede `HTTP 502 Bad Gateway` under Stage 0, udnyttede Spor N42 Breakthrough Listen's åbne GBT-pipelineindeks `https://bldata.berkeley.edu/pipeline/` (`1.285` sessioner, `22.707` unikke mål). Alle 100 mål blev verificeret live med HTTP `HEAD` (`200 OK`, `Accept-Ranges: bytes`) samt `KeepAliveRangeFile` HDF5-headerkontrol (`8 <= n_time <= 256`, `n_chans >= 1.000.000`).
- **Uafhængighed mod alle 500 tidligere fin-kanalstjerner (`N11A–N41`):**
  - Verificeret nul overlap af stjernenavne, normaliserede navne og *Gaia DR3*-ID'er mod samtlige 11 tidligere fin-kanalmanifester (`assert len == 500`).
  - Mindste vinkelafstand til de 500 tidligere stjerner: **`1.406,78"`** (krav $\ge 300''$).
  - Mindste indbyrdes vinkelafstand blandt de 100 nye stjerner: **`4.015,84"`** (krav $\ge 300''$).
- **Fordeling:** `61` `GBT_L` (`1420,4058` + `1666,4000 MHz`), `38` `GBT_S` (`2295,0` + `2695,0 MHz`), `1` `GBT_C` (`HIP57757`, `4462,3363` + `6668,5192 MHz`), `20` stjerner med `dec < 0°`, afstandsspænd `5,79–45,37 pc`, `1` ny *Gaia DR4*-exoplanetkandidat (`HIP43726`) og `4` NSS-baner (`3` nye vs. DR3).
