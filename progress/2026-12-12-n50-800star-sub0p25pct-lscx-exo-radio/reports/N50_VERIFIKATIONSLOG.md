# Spor N50 — Verifikations- & Udførelseslog

| Trin | Tidspunkt (UTC) | Kommando / Handling | Observeret Resultat |
| --- | --- | --- | --- |
| Stage 0 | `2026-12-12T20:16:05Z` | `stage0_n50_build_manifest.py` | `100` stjerner (`54 GBT_C, 44 GBT_X, 1 GBT_S, 1 GBT_L`), `600` scans, `12.800` blokke, `46` exo, `14` tværregime N48, `min_int=1.989,91"`, `min_ext=360,73"`. |
| Dry-Run | `2026-12-12T20:32:16Z` | `n50_800star_lscx_exo_analyzer.py --dry-run --max-stars 4 --workers 2` + `stage3 --dry-run` | `4/4` bands OK (`TIC240968774`, `TIC408636441`, `TIC28230919`, `TIC98796344`), `recall=96,25%`, `null_fpr=0,00%`, `cls=0,00%`, `trig=0`, `0` crashes. |
| Blindlås | `2026-12-12T20:32:31Z` | Atomisk forsegling af `METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json` | Identisk `locked_utc == sealed_utc`, `dry_*` & `checkpoints/` slettet inden produktion. |
| Produktion | `2026-12-13T00:14:32Z` | `n50_800star_lscx_exo_analyzer.py --workers 4` (`13.315,3 s`) | `100` stj. / `600` scans / `12.800` blokke (`585,84 MHz`), `74,07 GB` RAM (`0,378 %`), `2.000` inj.-forsøg (`96,8125%` recall, `0,00%` Null FPR, `0,00%` cls), `triggers=0`, `npz=2.478.426 B`. |
| Stage 3 | `2026-12-13T00:14:41Z` | `stage3_n50_forensic_vetting.py` | `0` triggere -> `external_contacts_800 = 0` (`k=0`), `800`-stj. EFF `0,24924%`, Exo `0,77603%`, C+X `0,84728%`, C `1,70087%`, X `1,67047%`. |
| Figurer | `2026-12-13T00:18:30Z` | `plot_n50_figures.py` + enkeltvis `read_file` på alle 6 PNG | `6/6` godkendt @ `300 DPI` (`VISUAL_REVIEW_N50.json: all_passed=true`). |
| Release Audit | Efter mirror & push | `/usr/bin/python3 -B -S audit_n50_release.py` | `12/12 PASSED` (inkl. ikke-rekursiv regression på `N49..N45` + `N37`). |
