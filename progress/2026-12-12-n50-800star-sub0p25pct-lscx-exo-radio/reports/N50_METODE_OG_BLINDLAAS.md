# Spor N50 — Metode, Detektorarkitektur & Prospektiv Blindlås

## 1. Prospektiv Forsegling

Begge kryptografiske låsefiler (`METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json`) blev forseglet identisk ved **`2026-12-12T20:32:31.641275+00:00`** (efter bestået 4-stjernet dry-run og før fuld produktionskørsel):

- `zero_forced_negatives: true`
- `radio_only: true`, `ram_only_streaming: true`
- Låste filer (SHA-256 verificeret i `N50_01`):
  - `scripts/stage0_n50_build_manifest.py` (`85.445 B`, `de59e7c8dadc0f1d...`)
  - `scripts/n50_800star_lscx_exo_analyzer.py` (`59.622 B`, `f630928a92345235...`)
  - `scripts/stage3_n50_forensic_vetting.py` (`40.004 B`, `da7d30b299906af5...`)
  - `inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json` (`797.500 B`, `6e5e653dce6ed269...`)

## 2. RAM-Streaming & `LRU-1024` Transport

`KeepAliveRangeFile` benytter en `collections.OrderedDict` LRU-1024 blokcache (`block_sz = 524.288 B = 512 KiB`) over persistent HTTP/HTTPS Keep-Alive `Range`-forespørgsler. Det undgår B-træ-root-eviction ved fin-chunkede HDF5-arkiver og reducerer netværksoverførslen fra `17,8422 TiB` fjerndata til `74,07 GB` (`0,378 %`) i ren RAM uden lokale `.h5`-filer.

## 3. 4-Kanals Blind-Spot v3 & Stage 3 Søjler

- **`G1` (Gajjar Plasma-udtværing, `10–350 Hz`):** Bredder `(1, 4, 16, 64, 128)`, lineær drift & krumning `(-12, 0, +12)`; port `min3 >= 10,0` eller `2of3 >= 14,0`, `OFF < 5,0`.
- **`G2` (Parabolsk De-Chirp):** Bredde `3`, krumning `±(24..48)`, `OFF_veto < 5,5`.
- **`G3` (Fin Spektralkam v2, ACF):** `c_2nd >= 14,0`, `c_off < 10,0`, forhold `>= 2,0`.
- **`G4` (Temporal OOK/Pakkeburst):** Bredder `(1, 4, 16)`, `mod_contrast >= 2,8`, `2nd >= 6,8`, `min3 >= 4,5`, `OFF_veto < 6,0`.
- **Stage 3 (`R5/R1/F1/K1/F2`):** Evaluerer eventuelle Stage 2-triggere objektivt mod rå OFF-scanninger, drift-projektion, `±5 kHz` sidebåndskam (`r >= 0,40, >= 2` toppe `>= 5σ`) og samme-sessions-/samtidige peers (`>= 300"`). Eventuelle overlevende bevares altid som `UNRESOLVED_ETI_CANDIDATE`.
