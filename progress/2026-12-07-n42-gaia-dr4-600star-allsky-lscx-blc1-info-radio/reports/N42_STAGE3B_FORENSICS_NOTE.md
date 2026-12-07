# Spor N42 — Stage 3B BLC1-Forensisk Notat (`35` Triggere)

Alle **35** Stage 2-triggere (`GBT_L`) blev gennemgået med live RAM-streaming (`252` scanninger, `10,004 GB`, `N42_STAGE3B_RAW_FORENSICS.json`):

1. **Bevisligt RFI (`32/35 = 91,4 %`):**
   - `RAW_HDF5_OFF_SCAN_RFI_CONFIRMED` (`20`): direkte `>=10σ` emission i B1/C1/D1 OFF-scanningerne (`HIP428`, `HIP107556`, `HIP35821`, `HIP62523` x4, `HIP62207`, `HIP72567`, `HIP32439`, `HIP84616`, `HIP75201` x4, `HIP73996` x5).
   - `BLC1_F1_DRIFT_PROJECTED_OFF_RFI` (`8`): emission langs den lineære ON-driftsbane i B1/C1/D1 (`HIP43726` x3 op til `11,240σ`, `HIP23147`, `HIP35136`, `HIP62523`, `HIP100017`, `HIP51547`).
   - `BLC1_F2_SKY_SEPARATED_PEER_RFI` (`4`): alle 4 i `HIP43726` blok 61 (`1417,9669–1417,9706 MHz`), hvor 6 nabostjerner fra samme session `AGBT16A_999_153` viser identisk emission (`14,078–16,114σ`).

2. **Ærligt Uafklarede (`3/35 = 8,6 %`, `2` Stjerner):**
   - **`HIP43726` (`1417,9659686 MHz`, `ON=7,660σ` & `1417,9661473 MHz`, `ON=7,227σ`):** Overlever Fixed-OFF (`3,11–3,42σ`), F1 (`3,42–3,52σ`) og F2 (`5,43–5,78σ < 9,0σ`), med `0` øvrige GBT-sessioner i F5.
   - **`HIP108156` (`1420,0051108 MHz`, `ON=12,346σ`):** Ligger midt i det galaktiske 21 cm HI-bånd med rå Fixed-OFF = `9,652σ` (lige under `10,0σ`-tærsklen), F1 `5,193σ` og F2 `5,891σ` på tværs af 6 peers. Under `zero_forced_negatives: true` klassificeres alle 3 strengt som `UNRESOLVED_ETI_CANDIDATE`, hvilket sammen med N41's `HIP44722` giver `k = 3` i `600` stjerner (`Jeffreys f95 = 1,21869 %`).
