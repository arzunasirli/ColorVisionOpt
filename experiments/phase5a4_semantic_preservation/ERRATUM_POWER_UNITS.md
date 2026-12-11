# Erratum: modeled power units in the Phase 5A2 and Phase 5A3 reports

**Problem.** `oled_model.powertutor_model.average_pixel_power` (used through `render.render_power`) returns the mean modeled
power in **mW per pixel**. For example, the original Flatly dashboard is 0.0028776 mW/px. The Phase 5A2 and Phase 5A3 reports multiplied this by 10⁶ and
labelled the result "µW/px". A factor of 10⁶ converts mW to **nW**, so every power value printed in those tables is in **nW per pixel**.

**Correction.** Divide the printed number by 1000 to get µW/px, or by 10⁶ to get mW/px.

| Location (unchanged historical evidence) | Printed | Correct value |
| --- | --- | --- |
| `phase5a2_graph_refinement/PHASE5A2_REPORT.md`, §3 table column "Power µW/px", and the text "modeled µW per pixel" | e.g. 2854 (2878) | 2.854 (2.878) µW/px = 0.002854 (0.002878) mW/px |
| `phase5a2_graph_refinement/PHASE5A2_REPORT.md`, §4 item 5 "(2182 → 2210)" | 2182 → 2210 | 2.182 → 2.210 µW/px |
| `phase5a3_adaptive_repair/PHASE5A3_REPORT.md`, §2 table column "Power µW/px" | e.g. 2878, 1274 | 2.878, 1.274 µW/px |
| `phase5a3_adaptive_repair/results/comparison.{csv,json}` field `full_render_modeled_power_uW_px` | e.g. 2878.0 | field is nW/px; divide by 1000 for µW/px |

**Unaffected.** Every stored mW/px value (`full_render_modeled_power`, `original_modeled_power`, `approximated_power_mW_per_pixel`), every relative change (for example +1.3 %), every
ordering between methods, and all objective values. No conclusion in either report depends on the unit label.

The historical files are not edited. Phase 5A4 reports power in µW/px computed as mW/px × 1000 (`full_render_modeled_power_uW_px_corrected`).
All values remain modeled historical Nexus One estimates, not measurements.
