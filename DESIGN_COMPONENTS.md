# AnalystKit Design Components

AnalystKit creates QR report charts as editable vector SVGs. The September 22,
2026 component update is authoritative: `analystkit/colors.py`, `typography.py`, and
`layout.py` own every visual rule. Rendering code consumes these modules.

| Preset | Width × height (points) | Intended use |
|---|---|---|
| `performance` | 432 × 200 | Performance charts |
| `single-page` | 612 × 240 | Default and general report charts |
| `new-flows` | 612 × 200 | Flow charts |
| `portfolio-performance` | 414 × 144 | Portfolio performance |
| `half-page` | 288 × 216 | Half-page charts |

These are the only supported presets. Unknown names fail explicitly. The only
chart profile is `report`; `single-page` is its default. Exported dimensions
include the plot, ticks, and labels.

All chart text is PP Neue Montreal Mono Book, weight 375. One font size applies
to every role in every canvas: fixed 6 pt, owned by
`typography.REPORT_FONT_SIZES_PT`. Neither type nor design geometry scales with the canvas. SVGs use physical point dimensions while
retaining Plotly's CSS-pixel viewBox. The complete bundled Mono Book font is
embedded, and labels remain editable text. Illustrator editing requires the
same bundled font on the editing computer; embedding alone does not establish
Illustrator font support.

Charts omit headline, subtitle, source, and visible legend. The document owns
those elements. Ordered legend specifications are stored in chart metadata.
X ticks connect to the bottom axis; labels sit between tick boundaries.
Axis label spacing is 6.12 pt from the axis; data-label spacing is 5.4 pt.
Colors depend on series count, with Bitwise using its separate black role.

The Quarterly Review exporter uses at most five value lines, including the
outer lines that enclose the data. Horizontal bars use vertical value lines
with no bottom axis stroke. Quarterly axes have 4.5 pt boundary ticks at both
ends, centered labels, and full-width bands for whole-quarter area values.
The bundled font maps U+0030 to the undotted zero and the exported type also
selects the undotted feature explicitly.

## Ownership and enforcement

- `colors.py`: named color roles, series-count sequences, semantic colors, opacity.
- `typography.py`: font files, type roles, units, alignment, label formatting, font embedding.
- `layout.py`: the five sizes, margins, axes, ticks, plot geometry and export attributes.

Do not add visual defaults to chart scripts, exporters, or examples. New visual
requirements belong in the owning design module. Document-shell styles are
separate from chart design and remain defined by these modules.

`validate_design()` checks the final figure against its design contract. Export
rejects unsupported sizes and profiles rather than substituting another size.
Run `python3 -m pytest -q` and `python3 scripts/verify_report_gallery.py` after a
handoff. The gallery covers bar, area, and line in exactly the five report sizes.
