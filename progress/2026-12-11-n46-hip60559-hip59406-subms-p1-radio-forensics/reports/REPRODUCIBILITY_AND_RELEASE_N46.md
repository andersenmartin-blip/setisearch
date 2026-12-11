# Spor N46 — Reproducerbarhed & Udgivelseskontrol

## 1. Forseglede filer & SHA-256
- Manifest: `inputs_n46_20261211/n46_hip60559_hip59406_manifest.json` (`2` mål `12×3` scan + `HIP 60866` `6` scan + `36` uafhængige nætter)
- `scripts/stage0_n46_build_forensic_manifest.py` (`10.890 B`, `sha256: 4b37ca5d5fbe2a87ba6384989857024ee7fc4a457e3df82d7cf46c60734cd89b`)
- `scripts/n46_subms_p1_exhaustive_forensics.py` (`40.596 B`, `sha256: 70f8c2e4d81a21f5bd6bc249d181d56bedd6437275d8cd10c94b6ea57e5e350b`)
- `scripts/stage3_n46_verdict_and_400star_synthesis.py` (`8.025 B`, `sha256: a354455999ef8f43ea2eb29679e5f0c04b215be74328703610295a8c9719e0f4`)

## 2. Offline pure-stdlib audit
```bash
/usr/bin/python3 -B -S /home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/scripts/audit_n46_release.py
```
Forventet uddata: `N46_HIP60559_HIP59406_FORENSICS_AUDIT: 12/12 PASSED`.
