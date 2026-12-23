# METHOD_NOTES_N61

- **Design:** Prospective, blind-locked, radio-only, RAM-only HTTP Range forensics (`zero_forced_negatives: true`) resolving `HIP117542` (`1420.00001144 MHz`) from Spor N60.
- **Data Access:** Parkes/Murriyang `PKSUWL` Sigproc `.fil` streams (`foff = -3.8146973 Hz`, descending frequency channel order). Zero `.fil`/`.h5` files materialized to disk.
- **Frequency Coordinate Convention:** `f1_rel_hz` and `f1_dyn_rel_hz` in `N61_FORENSIC_SPECTRA.npz` store channel-index offset times `|foff|`. Because `foff < 0`, `plot_n61_figures.py` negates the axis and reverses dynamic-spectrum columns so `fig02` displays true ascending physical frequency, placing exact `1420.000000 MHz` at `-11.44 Hz` relative to `1420.00001144 MHz`.
- **Peer Control Selection:** Off-frequency peer control was set to **`1420.773 MHz`** prior to lock sealing to avoid the Galactic 21-cm HI wing clipped at `1420.373 MHz` during the initial dry-run.
- **Decision Rule:** `proven_rfi = (independent_rfi_pillars_passed >= 2)` across `F1–F4`, conditioned on `F6` false exclusion rate `== 0.0%`. Result: `F1 = True`, `F2 = False`, `F3 = True`, `F4 = False` (`2/4 >= 2`) → `PROVEN_RFI_PARKES_UWL_1420MHZ_BIRDIE`, unlocking `k = 0` across Parkes South (`211`), Fine-Channel (`1,100`), and Union (`1,403`).
- **Immutability:** Prior workspaces `N11A–N60`, sealed `N61` lock targets, `paper_journal/`, and `zenodo_package/` are never modified.
