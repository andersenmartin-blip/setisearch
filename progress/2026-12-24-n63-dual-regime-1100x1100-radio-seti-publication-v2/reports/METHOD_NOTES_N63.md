# METHOD_NOTES_N63

- **Offline Reproducibility:** Zero network calls; reads exclusively from SHA-256-verified sealed `N59`, `N60`, `N61`, and `N62` outputs.
- **Canonical Deduplication Rule:** Strip trailing `_S`/`_R`, strip non-`[A-Z0-9.+]`, uppercase; then merge any remaining pairs within `60.0"` great-circle separation.
- **Dual-Regime `N_eff` Weighting:** Union (`1,401`) and Dual-Regime (`799`) effective sample sizes weight each star by `fine_eff_frac` (`1061.12/1100`), `subms_eff_frac` (`1069.198/1100`), or their mean `0.5 * (fine_eff_frac + subms_eff_frac)` for dual-regime stars.
- **Deterministic arXiv Packaging:** `arxiv_submission_andersen2026_radio_dual_regime_n63_v2.tar.gz` sorts archive members lexicographically and fixes `mtime=0`, `uid=0`, `gid=0`, `gzip mtime=0`.
- **Immutability:** Prior workspaces `N11A–N62`, sealed `N63` lock targets, `paper_journal/`, and `zenodo_package/` are untouched.
