# September 15, 2026 QR refinement

- Replaced the design components with the refined QR handoff and bundled Mono Book font.
- Restricted report charts to five named sizes; single-page is the default.
- Removed historical canvas/profile compatibility paths.
- Use one Mono Book size per canvas: performance 8 pt, single-page 10 pt, new-flows 9 pt, portfolio-performance 7 pt, and half-page 8 pt; preserve weight 375 and fixed design geometry.
- Export SVG physical dimensions in points and keep editable text with full font embedding.
- Updated production examples, guides, and the twenty-chart review workflow.

# Changelog

## 2026-09-11

- Replaced all three authoritative design components with the September 11
  design handoff.
- Added correct Mono routing for accounting negatives such as `($10B)` and
  the `ss03` blank-zero feature for CSS/report-native SVG output.
- Added right-aligned legend-row geometry, bookend year separators,
  bottom-gridline x-label anchoring, whole-step scale clearance, signed data
  labels, and gridline-knockout geometry.

## Unreleased

- Split the design system into three explicit sources: `colors.py`,
  `typography.py`, and `layout.py`. Plotly themes, chart helpers, reports,
  validation, examples, and skill references now consume those components.
- Made the three components authoritative: profile/legend presets, trace and
  range-tick geometry, report/export geometry, font fallbacks, and continuous
  color scales no longer live in renderer modules. `validate_design()` detects
  final-figure overrides and governed bundle export blocks invalid figures.
- Added plot-relative standalone titles: the complete title/subtitle block is
  anchored a fixed 10 pixels above the plot area and reserves top margin
  consistently across dimensions and aspect ratios.
- Made `colors.py` the single runtime authority for series sequences,
  semantic Bitwise/negative roles, opacities, chart/report inks, and
  validation allowlists.
- Added a self-contained, cross-harness Agent Skill with synchronized chart,
  report, API, and style references.
- Added Codex and Claude Code plugin manifests plus a Claude marketplace entry.
- Added deterministic skill installation and runtime verification scripts.

## 0.6.0 — 2026-08-05

- Added production chart profiles, structured layout metadata, validation, and
  hash-backed artifact bundles.
- Added a read-only AST migration auditor (`python -m analystkit.migration`).
- Added deterministic performance, monthly-flow, and correlation-matrix
  reference recipes plus focused contract tests.
