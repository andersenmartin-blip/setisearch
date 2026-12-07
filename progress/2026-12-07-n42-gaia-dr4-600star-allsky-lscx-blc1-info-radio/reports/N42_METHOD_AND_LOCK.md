# Spor N42 — Metode og Kryptografisk Låsning

- **Låsefiler:** `METHOD_LOCK.json` (`locked_utc = 2026-12-07T06:09:29.114182+00:00`) og `IMPLEMENTATION_LOCK.json` (`sealed_utc = 2026-12-07T06:09:29.114182+00:00`).
- **Princip:** `zero_forced_negatives: true` og 100 % radio-SETI. Ingen tærskler i `G1–G4` eller `F1/F2/F5` måtte justeres efter forsegling.
- **Låste 4-kanals parametre (identiske med N39):**
  - `G1_GAJJAR_PLASMA_BROADENED`: boksning `[1,2,4,8,16,32,64,128]`, port `>=14,0σ` (2-af-3) / `>=10,0σ` (3-af-3), OFF-veto `<5,5σ`.
  - `G2_PARABOLIC_DECHIRP`: krumning `[-4..-1, 1..4]`, port `>=14,0σ` (2-af-3) / `>=10,0σ` (3-af-3), OFF-veto `<5,5σ`.
  - `G3_FINE_SPECTRAL_COMB_V2`: harmoniske lags `[8..256]`, port `>=14,0σ`, OFF-veto `<8,0σ`.
  - `G4_TEMPORAL_OOK_PACKET_BURST`: top-4 tidspakker, port `>=6,8σ`, modulationskontrast `>=1,6`, OFF-veto `<5,5σ`.
- **Stage 3 netværks-hotfix (`2026-12-07T09:20:24.464764+00:00`):** Efter et ubehandlet `_ssl.c` handshake-timeout i `KeepAliveRangeFile` under første afvikling af `stage3_n42_blc1_forensic_vetting.py`, blev udelukkende netværks-genforsøgsløkken, en begrænset RAM-slice-cache og rækkefølgebevarende kortslutning (`PFB -> Fixed-OFF -> F1 -> F2 -> F5`) opdateret og genforseglet med SHA-256 `d8cb04f5fbef06f7ea19282f558255a72a49d89b629787c251c722eb0835ccd8`. Alle opdagelses- og BLC1-eksklusionsgrænser forblev 100 % uændrede.
- **Kalibreringsbeslutning:** Hovedkørslens empiriske 2.000-forsøgs genkaldelse blev **`94,25 %`** (`0,00 %` Null FPR, `0,00 %` klassisk), og den prospektive blinde lås blev ærligt bevaret uændret (`n_eff_n42 = 94,25`) i stedet for efterjustering.
