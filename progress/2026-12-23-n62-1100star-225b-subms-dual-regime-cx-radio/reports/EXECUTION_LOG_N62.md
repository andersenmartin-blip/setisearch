# EXECUTION_LOG_N62

- **Campaign:** `SPOR_N62_1100STAR_225B_SUBMS_DUAL_REGIME_CX_RADIO`
- **Stage 0 (`stage0_n62_build_manifest.py`):**
  - Discovered OpenData API uses `center_freq`, `cadence_url` (returning `.0000/.0001/.0002` mixed together), and `.gpuspec.8.0001.h5` naming.
  - Built hybrid 100%-dual-regime manifest (`N62 ⊂ N59_FINE_1000`): Pool 1 (`bldata` direct `.gpuspec.8.0001.h5`) accepted **`85` C/X stars (`49 GBT_C + 36 GBT_X`)**; Pool 2 (`OpenData` `GBT_S`) accepted **`15` ultra-nearby stars (`GJ244`, `GJ380`, etc.)**. Total `100` stars, `600` unique URLs, `4` exo hosts, `min_sep_prior = 852.97"`, `min_sep_internal = 975.63"`, `3,216.912 GiB` raw, `errors = 0`.
  - Automatically excluded hidden beam neighbor `HIP66840` (`97.83"` from prior Sub-ms).
- **Pre-Lock Dry-Run & Crucial Bug Catch:**
  - Dry-run (`3` stars, `18` scans, mini benchmark): `0` triggers, `96.25%` recall, `0.00%` Null FPR, `0.00–0.36%` RFI.
  - Caught `.gpuspec.8.0001.h5 -> .gpuspec.0002.h5` (no `.8`) mapping before sealing locks and patched `S6_R4` in `stage3_n62_forensic_vetting.py`.
  - Purged `dry_*`, `checkpoints/`, `__pycache__`. Sealed `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` at `2026-12-23T22:49:07.684327+00:00`.
- **Production (`task-41931`):**
  - `100/100` stars, `600/600` scans, `0` skipped, `24.808 GiB` analyzer + `9,518,273,603 B` Stage 3 RAM-streamed (`0` HDF5 on disk).
  - `2,000`-trial benchmark: `P1=95.25%, P2=98.25%, P3=99.50%, P4=97.75%` (`mean=97.688%`, `NullFPR=0.00%`, `Classical_18s=0.00%`).
  - Stage 3 (`S1–S7`): `3/3` triggers objectively resolved by `S6_R4_0002_CARRIER` (`HIP19205 P2+P3`: `OFF=1,465.76σ`; `GJ905 P1`: `OFF=13,517.64σ`) → `k = 0`.
  - Completed `2026-12-24T00:12:20.893734+00:00`, exit code `0`.
- **Visual Review:** Fixed 4 minor polish issues (`fig02` legend overlap, `fig03` `98/100 ≤80%` title, `fig05` label bbox, `fig06` `N23` ylim); all 6 PNGs passed (`VISUAL_REVIEW_N62.json`).
