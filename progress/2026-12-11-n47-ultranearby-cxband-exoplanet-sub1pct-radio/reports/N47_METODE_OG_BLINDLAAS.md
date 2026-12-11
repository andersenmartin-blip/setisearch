# Spor N47 — Metode, Prospektive Blindlåse & RAM-Only Arkitektur

**Kampagne:** `SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_SUB1PCT_RADIO_SETI`  
**Prospektiv låsning (`locked_utc == sealed_utc`):** `2026-12-11T13:25:00.288484+00:00`

---

## 1. Låste filer og kryptografiske fingeraftryk (SHA-256)

Ingen af nedenstående filer blev ændret efter forseglingen kl. `13:25:00.288484+00:00`:

| Rolle | Filnavn | Størrelse (`bytes`) | SHA-256 |
| --- | --- | ---: | --- |
| Manifestbygger (`Stage 0`) | `scripts/stage0_n47_build_manifest.py` | 68.953 | `ed995e0a9ac6612636783b361124212dc9854b7701b74bca6ec2e414a6fcf1cb` |
| Hovedanalysator (`G1–G4`) | `scripts/n47_ultranearby_cx_exo_analyzer.py` | 59.313 | `e5e4ab08510305cfda53b8c9cc8d454e7267989cb58d20d758bade7735458f00` |
| Forensisk kontrol (`Stage 3`) | `scripts/stage3_n47_forensic_vetting.py` | 38.701 | `5ffd877026447a7e1f6254f33e055ac8188dc7a60ca20a8bfbb1338625d2cd89` |
| Stjerne- & URL-manifest | `inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json` | 772.312 | `3fcbeb6d1ec95591513f22cb0af5733f395b34822855706eaddc5304c238eb61` |

---

## 2. Detektorparametre (Blind-Spot v3 + N44 Stage 3)

- **Stråleuafhængighed:** `min_beam_separation_arcsec = 4.116,58"` internt og `min_sep_from_prior_600_arcsec = 1.834,70"` mod samtlige `600` stjerner fra Spor N11A–N44 (alle under `300"` blev automatisk frasorteret i Stage 0).
- **RAM-only HTTP Range-streaming:** `69.392.752.051 bytes` (`64,63 GiB`) streamet direkte i hukommelsen fra `19.355.411.164.845 bytes` (`17,6036 TiB`) fjerndata (`0,359 %` transferrate), plus `1.428.689.988 bytes` under Stage 3-forensik — nul lokale HDF5-kopier.
- **Blind-Spot v3 tærskler:**
  - `G1` (`GAJJAR_PLASMA_10_350HZ`), `G2` (`FINE_CURVED_ORBITAL`), `G3` (`FINE_HARMONIC_COMB`): `>= 10,0σ` (alle 3 ON) eller `>= 14,0σ` (2-af-3 ON) mod `OFF < 5,0σ` (`G2 OFF < 5,5σ`; `G3 comb >= 14,0` & `OFF_comb < 10,0` & ratio `>= 2,0`).
  - `G4` (`TEMPORAL_OOK_PACKET_BURST`): modulation-kontrast `>= 2,8`, `ON_2nd >= 6,8σ`, `ON_min3 >= 4,5σ`, `OFF < 6,0σ`.
  - Klassisk reference: `1`-bin fixed-threshold `>= 10,0σ`.
- **Stage 3 (`zero_forced_negatives: true`):** Enhver Stage 2-trigger forbliver `UNRESOLVED_ETI_CANDIDATE`, medmindre den objektivt bevises via mindst én forudlåst søjle: `R5_PFB_DC_SPIKE`, `R1_FIXED_OFF (>= 7,5σ)`, `F1_DRIFT_OFF (>= 7,0/8,5/8,5σ)`, `K1_SIDEBAND_COMB_OFF (r >= 0,40 & >=2 sidebånd >= 5,0σ)` eller `F2_SAME_SESSION_PEER (>= 7,0/10,0σ)`.
