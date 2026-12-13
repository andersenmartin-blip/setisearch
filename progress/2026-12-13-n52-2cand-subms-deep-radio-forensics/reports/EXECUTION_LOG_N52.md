# EXECUTION LOG — Spor N52 (`SPOR_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS`)

- **Dato:** 2026-12-13
- **Stage 0 (`stage0_n52_build_forensic_manifest.py`):**
  - Varighed: `124,49 s`, exit code `0`, `0` fejl.
  - Verificeret mod Breakthrough Listen arkivet via `152` HTTP HEAD opslag: `2` kandidater (`HIP 106400`, `HIP 84862`), `12` kandidatscanninger (`24` `.0002.h5`/`.0001.h5`/`.0000.h5` sæt), `20` samme-session peers, `20` cross-sky `>= 10°` peers og `2` rene `0,0 %`-RFI støjskabeloner (`TIC 301235044 B1`, `HIP 70497 B1`).
- **Pre-production Optimization & Dry-Run:**
  - Første dry-run afslørede HDF5 B-tree læseforstærkning (`87,2 s` pr. vindue ved `t0 = 120 s` på `(1024, 1, 8)` chunks ved fuld 2.048-chunk `get_chunk_info_by_coord` løkke).
  - Ombygget til enkelt-åbning `OrderedDict LRU-8192` (`block_sz=32768`) med 2-hjørne B-tree-opslag + 6-tråds parallel span-prefetch pr. vindue.
  - Dry-run (`HIP 106400`, 2 vinduer, 2+2 peers, 100 R6 forsøg) bestået (`False_Excl = 0,00 %`, `Null_FPR = 0,00 %`), rettet `N50` Stage 3 sti i `stage3_n52_verdict_and_610star_synthesis.py`, ryddet alle `dry_*` / `__pycache__`, og forseglet `METHOD_LOCK.json` + `IMPLEMENTATION_LOCK.json`.
- **Fuld Produktion (`n52_2cand_subms_deep_forensics.py --workers 4` + Stage 3):**
  - Varighed: `4.741,91 s` (`1 t 19 m`), exit code `0`, `0` fejl, `12,0023 GiB` RAM-streamet (`0` HDF5 diskfiler).
  - `60` hovedvinduer, `40` peer-scanninger, `12` `.0002.h5`-scanninger, `1.000` R6-kalibreringsforsøg (`1.114,21 s`).
  - Resultat: `HIP 106400` (`PROVEN_RFI`: `R4_0002_CARRIER;R5_ITU_CORROBORATED`), `HIP 84862` (`PROVEN_RFI`: `R4_0002_CARRIER;R5_ITU_CORROBORATED`), `unresolved_eti_count = 0`, `610`-star sub-ms `f95 = 0,32303 %` (`EFF`).
- **Visuel Gennemgang & Release-Audit:**
  - `6/6` 300-DPI PNG'er inspiceret individuelt; rettet layout-detaljer på `fig01/fig02/fig03/fig05/fig06` og re-inspiceret (`VISUAL_REVIEW_N52.json`: `6/6`, `all_passed: true`).
  - Audit: `/usr/bin/python3 -B -S scripts/audit_n52_release.py` $\rightarrow$ `N52_2CAND_SUBMS_DEEP_FORE_AUDIT: 12/12 PASSED`.
