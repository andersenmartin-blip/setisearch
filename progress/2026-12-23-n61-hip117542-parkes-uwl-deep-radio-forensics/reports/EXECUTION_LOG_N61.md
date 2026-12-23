# EXECUTION_LOG_N61

- **Campaign:** `SPOR_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS`
- **Target:** `HIP117542` @ `1420.00001144 MHz` (sole `k = 1` trigger from Spor N60)
- **Stage 0 Manifest:** `inputs_n61_20261223/n61_hip117542_forensic_manifest.json` (`sha256 = f1b9f387e539ef6c4a767d854bb5572c9ceb9b68730e1baf8b9e4a7d4338717e`)
  - `peers_count = 93` (`>= 10°`), `same_session_2d_peers_count = 33` (`<= 2 d`), `harmonics = 6`, `controls = 6`, `errors = 0`.
- **Dry-Run Verification (pre-lock):**
  - 8-peer dry-run caught Galactic HI wing contamination at old `1420.373 MHz` control (`HIP111978 = 23.70σ`). Shifted peer control frequency to **`1420.773 MHz`** (clean continuum) prior to sealing locks.
  - Fixed Stage 3 `KeyError: 'cohorts'` (`c59["SUBMS_1000_EFF"]`).
  - Purged all `dry_*` outputs and `__pycache__`.
- **Lock Seal:** `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` sealed at `2026-12-23T21:29:37.903501+00:00` (4 locked files).
- **Production Run (`task-41725`):**
  - Command: `n61_hip117542_deep_forensics.py --workers 8 --f6-trials 1000 && stage3_n61_verdict_and_1100star_synthesis.py`
  - Elapsed: `258.99 s`, RAM-streamed `55.906 MiB` (`58,621,952 B`), `0` `.fil`/`.h5` written to disk.
  - Completed: `2026-12-23T21:34:38.572581+00:00`, exit code `0`.
  - Outcome: `PROVEN_RFI_PARKES_UWL_1420MHZ_BIRDIE` (`2/4` pillars: `F1 + F3`), `k = 0`, `South 211 = 0.93266%`, `Fine 1,100 = 0.18080%`, `Union 1,403 = 0.14130%`.
- **Figure Generation & Visual Polish:**
  - Fixed `csv.DictReader` string boolean filter in `plot_n61_figures.py` (`is_control`).
  - Polished `fig02` physical frequency sign (`foff < 0` so exact `1420.000000 MHz` sits at `-11.44 Hz`), `fig03` label clearance below `7.0σ`, and `fig04` legend clearance + `HIP111978` `22.2σ` control annotation.
  - Visually inspected all 6 PNGs (`VISUAL_REVIEW_N61.json`: `figures_reviewed = 6`, `all_passed = true`).
