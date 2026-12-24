================================================================================
Andersen (2026) — Spor N63 v2 Dual-Regime 1,100 x 1,100 Radio-SETI Catalogs
40 Campaigns (N11A-N62) | 1,401 Unique Stars | 799 Dual-Regime | k = 0
================================================================================

Files in tables/:
  - table1_fine_channel_1100star_catalog.{csv,fits,mrt} (1100 rows, 22 cols): 1,100-Star Fine-Channel (2.79-3.81 Hz) Radio-SETI Catalog (N11A-N61)
  - table2_subms_1100star_catalog.{csv,fits,mrt} (1100 rows, 19 cols): 1,100-Star Sub-Millisecond (349.5 us, 225.49B px) Radio-SETI Catalog (N23-N62)
  - table3_unified_unique_and_dual_regime_master.{csv,fits,mrt} (1401 rows, 21 cols): Unified 1,401 Unique Stars & 799 Dual-Regime Master Catalog
  - table4_campaign_lineage_40campaigns.{csv,fits,mrt} (40 rows, 14 cols): 40-Campaign Lineage (N11A-N62, 162/162 Triggers -> k=0)
  - table5_bayesian_constraints_and_eirp_grid.{csv,fits,mrt} (30 rows, 8 cols): Bayesian Upper Limits (Jeffreys/Uniform 95%) & EIRP/E_iso Rate Grid

Notes:
  - Exact physical deduplication strips _S/_R suffixes (ALPHACEN_S==ALPHACEN,
    PROXCEN_S==PROXCEN) and matches coordinates within 60 arcsec (HIP43587==
    TIC332064670 at 0.87 arcsec), yielding 1,401 unique stars and 799 dual-regime
    stars across 1,100 Fine-Channel and 1,100 Sub-ms stars.
  - Sealed prior publications (including N59 1,000x1,000) remain unmodified.
