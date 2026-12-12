# Spor N49 — Metode, Seks-Søjlers Forensik (`R1–R6`) & Prospektiv Blindlås

- **Kampagne:** `SPOR_N49_4CAND_SUBMS_DEEP_RADIO_FORENSICS`
- **Forseglings-tidspunkt (`locked_utc == sealed_utc`):** `2026-12-12T15:20:11.610605+00:00`
- **Produktionsafslutning (`N49_FORENSIC_SUMMARY.json` / `N49_STAGE3_SUMMARY.json`):** `2026-12-12T19:06:53.299082+00:00`
- **Regelsæt:** `radio_only = true`, `ram_only_streaming = true`, `zero_forced_negatives = true`

## 1. De seks prospektivt låste søjler (`R1–R6`)
1. **`R1_FULLSCAN_5WIN_OFF_PERSISTENCE`:** Streamer `5` tidsvinduer (`0, 60, 120, 180, 240 s`) over samtlige `6` scanninger (`A1, B1, A2, C1, A3, D1` = `30` vinduer pr. stjerne = `120` vinduer totalt). Afviser som `PROVEN_RFI_R1` hvis `>= 2` OFF-scanninger `>= 7,0σ` eller `>= 3` OFF-vinduer `>= 7,0σ` eller (`max_OFF >= 10,0σ` og `ON/OFF < 2,0`).
2. **`R2_ZERODM_IMPULSE_AND_BAND_LOSS`:** Fuld `15`-DM bowtie (`-18.000..+18.000`) + `DM = 0`-impuls samt L-båndstab over alle kanaler (`P2`, `P3`, `P4`). Afviser ved `DM=0 >= 25,0σ` & `>= 1,8× Z(DM_cand)` & (`sym >= 0,85` eller `OFF_DM0 >= 15,0σ`), eller ved `RFI >= 85%` & `ON_DM0 >= 50,0σ` & `OFF_DM0 >= 12,0σ`.
3. **`R3_SAME_SESSION_AND_CROSS_SKY_PEER_AUDIT`:** Streamer `28` samme-sessions-peers (`AGBT23A_999_46`, `AGBT25B_999_32`, `AGBT22B_999_45`, `AGBT23A_999_01`) + `29` uafhængige på-tværs-af-himlen peers (`>= 10°`, ensartet frekvens- og bånddækning). Afviser hvis `>= 2` samme-sessions-scanninger `>= 8,0σ`, `>= 3` himmel-peers `>= 8,0σ` eller `>= 1` himmel-peer `>= 15,0σ` på eksakt underbånd.
4. **`R4_MULTIPRODUCT_0002_CARRIER_VERIFICATION`:** Streamer fuld scanning (`299,6 s`) af søsterfilen `.0002.h5` (`2,86 kHz` spektralopløsning, `24` scan totalt). Afviser hvis `.0002.h5` OFF `>= 7,0σ` i `>= 2` OFF-scanninger eller eksakt finkanal-bin (`±10 kHz`) i OFF når `>= 7,0σ`.
5. **`R5_SPECTRAL_BANDEDGE_AND_ITU_ALLOCATION`:** Afviser **aldrig** på båndallokering alene — kun hvis kandidaten ligger i et ITU-allokeret bånd (`11.700–12.200 MHz` Ku-satellit, `3.100–3.500 MHz` S-båndsradar, `1.710–2.025 MHz` AWS/PCS) **og** samtidig udviser rå `366,2 kHz` OFF-kanal-overskud `>= 7,0σ` (eller `DM=0 >= 25σ` / båndkant-peer).
6. **`R6_1000TRIAL_REALSKY_CALIBRATION`:** `1.000` kontrolforsøg på ægte rene båndstøjsskabeloner (`500` ON-only ETI-injektioner, `250` syntetiske RFI-forsøg, `250` rene nullstøjsforsøg).

## 2. Kryptografisk Forseglede Filer (`IMPLEMENTATION_LOCK.json`)
| Fil | Bytes | SHA-256 |
|---|---:|---|
| `stage0_n49_build_forensic_manifest.py` | `14.391` | `7fa557195b9186be9f718a9964fcd26248530a318caa3fb63b95b53fc81aa790` |
| `n49_4cand_subms_deep_forensics.py` | `40.916` | `e096e51c7091320a21a2dd7a8057d154b9cbcb7d9f7160d97d1b9211c23eab17` |
| `stage3_n49_verdict_and_500star_synthesis.py` | `10.594` | `173f9e5a1972846a30b5e14a7c8312db95adcf2b8716a5e81b157e3948c15d04` |
| `n49_4cand_forensic_manifest.json` | `83.167` | `8a04fc912ee7563ed0148015dc61af4c38678ae6710f2b0c768b8ff95760336a` |
