# Experimental Setup & Workflow Rubric & Fallback Spec (Skill 04 v5.0)

## 16-Rubric Checklist (`own16rubric`)
1. Every unit, port, valve, flow parameter, step, and milestone traces strictly to `/input`.
2. Zero invented pumps, sensors, temperatures, pressures, or step numbers.
3. Strict separation of `case.json` contract vs. `task.md` instructions.
4. Clear 5-stream visual distinction (gas / liquid / solid / energy / signal).
5. Orthogonally port-aligned connections with zero backward or dead-end arrows.
6. Continuous `Step 1..N` numbering matching text sequence (`step_number_gaps == []`).
7. Roadmaps explicitly encode `Phase -> Method -> Deliverable` dependencies.
8. Dashed zoom inset used whenever micro-channel or catalyst-bed detail is required.
9. Zero `box_text_overflows` (labels fit comfortably inside apparatus boxes).
10. Zero `edge_text_collisions` (pipes/arrows never cross through labels).
11. Zero dangling `url(#...)` marker refs (`dangling_refs == []`).
12. Zero `pdf_text_overlaps` and `pdf_boundary_overflows` in `PyMuPDF` PDF eye.
13. Non-blank, unclipped PNG previews (`edge_clipped == False`, `is_blank == False`).
14. Legend matches every stream color, dash pattern, and symbol 1:1.
15. Mode B preserves untouched IDs/styles (`diff` + `change_records[]`) and editable `<text>`.
16. Honest `status="partial"` + `uncertainty[]` when operating parameters or renderers are missing.

## [Synthetic Teaching Example — Do Not Copy Into Live Cases]
- **Apparatus**: Input states N2 feed (50 mL/min) -> `Step 1 MFC` -> `Step 2 350 C Reactor` -> `Step 3 Condenser` with `PG-1` pressure signal. Draw blue gas lines, teal liquid product line, orange dashed heater band, and gray dash-dot `PG-1` signal; run `fig_eye.py render-and-see --mode workflow` verifying `step_number_gaps == []` and 0 overlaps/overflows.
- **Fallback**: Missing temperature/flow value in source -> annotate `"Condition not specified"` on figure and list in `uncertainty[]` (`status="partial"`).
