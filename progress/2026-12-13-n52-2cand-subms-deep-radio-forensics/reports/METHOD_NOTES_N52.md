# METHOD NOTES — Spor N52 (`Single-Open Hot-B-Tree Multi-Window Streaming` & `R1–R6`)

## 1. Enkelt-Åbning `LRU-8192` Multi-Vindue Streaming
Breakthrough Listen `.0001.h5`-filerne har typisk form `(858112, 1, 512)` med chunk-gitter `(1024, 1, 8)`. At kalde `ds.id.get_chunk_info_by_coord` for alle `2.048` chunks pr. vindue med `512 KB` cacheblokke medførte gentagne 512 KB-læsninger over B-tree-noderne (`~269 MB` ekstra for ét `t0 = 120 s` vindue).

I `n52_2cand_subms_deep_forensics.py` (`_stream_url_multiwindows`) åbnes hvert fjern-arkiv én gang med:
- `KeepAliveRangeFile(url, timeout=45, block_sz=32768, max_cache=8192)` (`32 KB` blokke, op til `256 MB` varm B-tree-cache pr. fil).
- 2-hjørne opslag `(t_lo_c, 0, c_lo_c)` og `(t_hi_c, 0, c_hi_c)` pr. tidsvindue (`0, 60, 120, 180, 240 s`), efterfulgt af 6-tråds parallel prefetch over `[lo_b, hi_b]` (med automatisk fallback til fuld chunk-liste, hvis spændet overstiger `150 MB`).
- Resultat: `~574–581 MB` samlet overførsel pr. 5-vindues scanning uden tab af nøjagtighed.

## 2. Låste Forensiske Søjler (`R1–R5`)
- **R1:** `OFF >= 7,0σ` i `>= 2` scanninger eller `>= 3` vinduer, eller enkelt `OFF >= 10,0σ` med `ON/OFF < 2,0`.
- **R2:** `DM=0 >= 25,0σ` og `Z_DM0 / Z_bowtie >= 1,8` (med symmetri `>= 0,85` eller `OFF_DM0 >= 15,0σ`), eller ekstremt båndtab `>= 85 %` RFI.
- **R3:** `>= 2` af `10` samme-sessions peers `>= 8,0σ` eller `>= 3` af `10` cross-sky `>= 10°` peers `>= 8,0σ` (eller `>= 1` eksakt-frekvens P3 `>= 15,0σ`).
- **R4:** `.0002.h5` (`2,86 kHz`, `299,6 s`) `OFF >= 7,0σ` i `>= 2` scanninger, eller `OFF_max >= 10,0σ` med `ON/OFF < 2,0`, eller eksakt fin-kanal `OFF >= 7,0σ` (`±10 kHz`).
- **R5:** Inden for kendt ITU-R Region 2 allokering + (`raw_off_same_ch_z >= 7,0σ` eller `DM0>=25σ & raw_pk>=10σ` eller `edge<=32ch & peer/OFF>=7σ`).
