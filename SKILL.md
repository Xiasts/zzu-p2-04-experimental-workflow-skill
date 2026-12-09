---
name: experimental-setup-workflow-diagrams
description: >
  Fast self-contained experimental setup, workflow, and technical route diagram skill (v5.0) for
  apparatus_and_technical_route workorders. Grounded strictly in /input materials (no invented
  pumps, valves, or operating conditions); enforces orthographic port-aligned piping with 5-stream
  color/dash legend (gas/liquid/solid/energy/signal), continuous numbered step badges (1..N),
  Phase->Method->Milestone roadmap swimlanes, source-preserving SVG DOM edits, and fast zero-Playwright
  fig_eye.py (--mode workflow) SVG/PDF/PNG geometry verification catching step gaps and overlaps.
version: 5.0.0
tags: [apparatus-diagram, workflow, technical-route, svg, provenance, geometry-eye]
---

# Experimental Setup & Technical Route Diagrams (v5.0) — Zero-Bloat Precision + Fast Geometry Eye

This skill covers `apparatus_and_technical_route` tasks. Keep execution fast and focused: read `/input` materials cleanly, draw crisp orthographic apparatus schematics, numbered workflows, or `Phase -> Method -> Milestone` roadmaps as layered editable SVGs, and verify with the sub-second CLI `/skills/weekly-skill/scripts/fig_eye.py --mode workflow` (zero heavy browser overhead).

> Reference guide (consult on demand): [`references/RUBRIC_AND_FALLBACKS.md`](references/RUBRIC_AND_FALLBACKS.md)

---

## 1. Core Engineering & Grounding Rules

1. **Strict `/input` Grounding (Zero Invented Units or Parameters)**:
   - Inspect `/input/case.json` ONLY for `case_id` and `output_contract`; read `/input/task.md` ONLY for diagram subtype (apparatus setup / process workflow / technical roadmap), format, and editing rules.
   - Extract real apparatus lists, port connections, temperatures, pressures, flow rates, residence times, and milestones from `/input/*.pdf` (`pdftotext -layout`, `pdftoppm -png -r 150`) or text/CSV specs. **Never add unmentioned preheaters, pumps, sensors, or guessed T/P values.** Missing conditions must be logged in `uncertainty[]`.
2. **Mode A (Generate Layered SVG) vs. Mode B (Source-Preserving DOM Edit)**:
   - **Mode A**: Build a spacious (`1400x860`) layered SVG (`layer-bg`, `layer-zones`, `layer-flows`, `layer-units`, `layer-insets`, `layer-labels`, `layer-legend`) with editable `<text>`.
   - **Mode B**: Modify `/input/*.svg` in place via `xml.etree.ElementTree`, keeping untouched unit geometries, IDs, and port alignments intact, recording `change_records[]` + `fig_eye.py diff`.
3. **Three Subtype Grammars**:
   - **Apparatus Setup**: Left-to-right or clean U-loop flow (Feed -> Core Reactor/Measurement -> Separation/Collection -> Exhaust/Recirculation) using orthogonal port-aligned routing (`M x1 y1 L xm y1 L xm y2 L x2 y2`) and a **5-stream visual grammar**:
     - Gas (`#0072B2` blue solid), Liquid (`#009E73` teal solid), Solid/Catalyst (`#9467BD` purple double/thick solid), Energy/Heat/Optical (`#D55E00` vermilion dashed), Signal/Control (`#475569` slate dash-dot). Place condition callouts (`350 °C, 1 atm`) beside units without touching pipes; include a dashed zoomed inset box if micro-scale details matter.
   - **Process Workflow**: Continuous sequential badges **`Step 1 -> Step 2 -> ... -> Step N`** matching text order 1:1, explicit parallel branches, recycle loops, and termination states — **zero skipped step numbers and zero dead-end arrows**.
   - **Technical Roadmap**: Horizontal **`Phase -> Method/Task -> Quantified Milestone`** swimlanes showing explicit temporal and deliverable dependencies rather than disconnected text boxes.
4. **Fast Geometry Eye Verification Loop**:
   - Run `fig_eye.py render-and-see --mode workflow` and resolve all `step_number_gaps`, `dangling_refs`, `box_text_overflows`, `edge_text_collisions`, `pdf_text_overlaps`, `pdf_boundary_overflows`, and `png_edge_clipped` flags before finalizing. Disclose missing rasterizers honestly (`status="partial"`), never fabricating PNG/PDFs.

---

## 2. Fast 4-Phase Workflow (64 req / 900s)

- **Phase 1 (Req 1–8)**: Run `python3 -B /skills/weekly-skill/scripts/fig_eye.py env-check`; read `/input/case.json`, `/input/task.md`, and source specs into `units_or_steps[]`, `flows[]`, `conditions[]`, and `legend[]`.
- **Phase 2 (Req 9–24)**: Generate `/app/output/<setup>.svg` + draft `/app/output/result.json`, then scan:
  ```bash
  python3 -B /skills/weekly-skill/scripts/fig_eye.py render-and-see --svg /app/output/<setup>.svg --out-dir /app/output --mode workflow
  ```
- **Phase 3 (Req 25–42)**: Fix any flagged step gaps, narrow boxes, pipe-over-text crossings, or margin clips and re-run `render-and-see --mode workflow`.
- **Phase 4 (Req 43+)**: Run `diff` (Mode B), finalize `/app/output/result.json`, and validate:
  ```bash
  python3 -B /skills/weekly-skill/scripts/fig_eye.py validate --result /app/output/result.json --case /input/case.json --output-dir /app/output
  ```

---

## 3. Compact Native 5-Stream `<defs>` Starter (Copy Directly)

```xml
<defs>
  <marker id="flow-gas" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 1 L9 5 L0 9z" fill="#0072B2"/></marker>
  <marker id="flow-liquid" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 1 L9 5 L0 9z" fill="#009E73"/></marker>
  <marker id="flow-energy" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 1 L9 5 L0 9z" fill="#D55E00"/></marker>
  <marker id="flow-signal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M0 1.5 L8.5 5 L0 8.5z" fill="#475569"/></marker>
</defs>
```
