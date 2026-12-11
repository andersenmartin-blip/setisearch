# Spor N45 — Reproducerbarhed & Udgivelseskontrol

## 1. Forseglede filer & SHA-256
- Manifest: `inputs_n45_20261211/n45_dr4_124star_subms_manifest.json` (`sha256: 2ef4cfcd3334cb288d1be1b3c807aab989ca8362e9bf79173861b2c181732d95`)
- `scripts/stage0_n45_build_dr4_subms_manifest.py` (`42.223 B`, `sha256: fa0c7dab69e1fc75210dff07bb8efcc82a8c27f3b55fe54adf4e998beafcea22`)
- `scripts/n45_dr4_subms_info_pulse_analyzer.py` (`63.957 B`, `sha256: 6edcb65d248bc2f0258d35f9092002251b9f5d85948b10bdbdbf6889f74d7528`)
- `scripts/stage3_n45_forensic_vetting.py` (`33.200 B`, `sha256: 6926a3ab3f1c769c6e87950cc99079cb983041130c3e6fe4d901b96725b2a4f4`)

## 2. Offline verifikation (uden netværk eller tredjepartsbiblioteker)
```bash
/usr/bin/python3 -B -S /home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse/scripts/audit_n45_release.py
```
Forventet uddata: `N45_GAIA_DR4_400STAR_SUB0P5PCT_SUBMS_AUDIT: 12/12 PASSED`.

## 3. Fuld reproduktion fra nul (RAM-only)
```bash
VENV_PY="/home/martin/SETI_Fortsaettelse_2026-11-14/.venv/bin/python3"
WS45="/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse"
"$VENV_PY" -B -u "$WS45/scripts/n45_dr4_subms_info_pulse_analyzer.py"
"$VENV_PY" -B -u "$WS45/scripts/stage3_n45_forensic_vetting.py"
"$VENV_PY" -B -u "$WS45/scripts/plot_n45_figures.py"
```
Ingen `.h5`, `.hdf5` eller `.npy` midlertidige filer gemmes på disken under kørslen.
