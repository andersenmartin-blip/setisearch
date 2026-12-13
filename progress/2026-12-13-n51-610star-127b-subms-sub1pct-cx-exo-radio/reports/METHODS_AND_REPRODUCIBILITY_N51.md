# Spor N51 — Metode, Blindlås & Reproducerbarhed

* **Kampagne:** `SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RADIO_SETI`
* **Prospektiv forsegling (`METHOD_LOCK.json` / `IMPLEMENTATION_LOCK.json`):** `2026-12-13T04:23:49.939442+00:00`
* **Forseglede SHA-256 hashes:**
  * `stage0_n51_build_manifest.py`: `df3845a2a1de5ae7d0bb0195880a67efd8a550dfe85a79ff48ee5a36d817f56e` (`48.586 B`)
  * `n51_subms_info_pulse_analyzer.py`: `6334b8543348fd6ca6d7073145949292403037bab331002b6aeeee34a1f9d944` (`66.823 B`)
  * `stage3_n51_forensic_vetting.py`: `0c9ba264a12e26228cc78062c146ebc63d4cedea4ae624da5f2ff7c8d3f4ec89` (`29.143 B`)
  * `n51_110star_610subms_cx_exo_manifest.json`: `2ba3d31e932994e4b9f515ff74edbc9520d1dd9da3e9a33ee598ef5cae29aef9` (`580.774 B`)
* **Transportarkitektur:** `KeepAliveRangeFile` med `collections.OrderedDict` LRU-1024 og `block_sz = 524288` for effektiv HTTP/HTTPS Range-streaming af GBT `blc*_blp*` `PER_NODE_PAIR_2X512` (`.0001.h5`) uden nogen lokal skrivning af `.h5`/`.fil`-filer til disk.
* **Låste 64-Subbånd Detektortærskler (`P1–P4` + `CLASSICAL_18S`):**
  * `P1_PERIODIC_BEACON_FFT`: `3/3 >= 6,0σ` eller `2/3 >= 7,0σ`, `OFF_at_f0 <= 6,2σ`, `ON/OFF >= 1,40×`.
  * `P2_DISPERSED_ANTIDISPERSED_PULSE`: `2/3 >= 6,8σ` eller `1/3 >= 8,4σ`, `OFF_max <= 6,5σ`, `ON/OFF >= 1,30×`.
  * `P3_SUBBAND_DIGITAL_PACKET`: `2/3 >= 7,2σ` eller `1/3 >= 8,8σ`, `OFF_max <= 6,6σ`, `ON/OFF >= 1,30×`, `outband_ratio <= 0,35`.
  * `P4_NONPERIODIC_CODED_PPM_TRAIN`: `3/3 >= 5,6σ` eller `2/3 >= 6,5σ`, `OFF_max <= 5,2σ`, `active_slots >= 5`, `half_agree >= 4`.
  * `CLASSICAL_18S`: `2/3 >= 10,0σ`, `OFF_max <= 6,0σ`.
* **Uafhængig reproduktion:** Kør `N51_MANIFEST_SHA256.json`-kontrol og ren-stdlib audit:
  ```bash
  /usr/bin/python3 -B -S scripts/audit_n51_release.py
  ```
