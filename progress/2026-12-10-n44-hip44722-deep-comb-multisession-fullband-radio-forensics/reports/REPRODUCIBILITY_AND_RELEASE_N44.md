# Reproducerbarhed og Udgivelsesoversigt — Spor N44

Alle beregninger kører `100 %` i RAM via HTTP `Range` (`Accept-Ranges: bytes` + HDF5 chunk B-tree prefetching) uden lokale `.h5`, `.hdf5`, `.npy` eller checkpoints.

## Primære Scripts (forseglet med SHA-256 i `IMPLEMENTATION_LOCK.json`)
1. `scripts/stage0_n44_build_hip44722_deep_manifest.py` — bygger `$INP44/n44_hip44722_deep_manifest.json` (`6` discovery-scanninger, `12` nærmeste peers, `48` cross-session S-båndsscanninger på tværs af `46` sessioner, `35` contiguous `1M`-chunks `2199,32–2301,85 MHz`, `18` spot-targets).
2. `scripts/n44_hip44722_deep_forensics.py` — kører alle 6 søjler `K1–K6`, skriver CSV-tabeller, komprimeret `results/n44_forensic_arrays.npz` (`0,728 MB`) og `results/N44_FORENSIC_SUMMARY.json`.
3. `scripts/stage3_n44_600star_synthesis.py` — opdaterer samtlige `22` `600`-stjerners Beta-PPF-kohorter i `results/N44_STAGE3_SUMMARY.json`.

## Post-analyse, Figurer og Audit
* `scripts/plot_n44_figures.py` — danner de `6` 300-DPI PNG-figurer i `figures/` (`VISUAL_REVIEW_N44.json`).
* `scripts/audit_n44_release.py` — ren stdlib (`/usr/bin/python3 -S`) `12/12`-udgivelseskontrol + ikke-rekursive regressioner af `N43`, `N42`, `N41`, `N40`, `N39` og `N38`.
* Spejl og arkiv: eksakt `1:1`-spejl i `setisearch/progress/2026-12-10-n44-hip44722-deep-comb-multisession-fullband-radio-forensics/` (`GIT44`) og verificeret ZIP-arkiv `archives_n44/SETI_N44_HIP44722_DEEP_COMB_MULTISESSION_FULLBAND_RADIO_FORENSICS_2026-12-10.zip` (`ZIP44`).
