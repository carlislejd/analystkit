# AnalystKit API Reference

AnalystKit creates QR report charts as editable vector SVGs. The September 15,
2026 handoff is authoritative: `analystkit/colors.py`, `typography.py`, and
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
to every role within each canvas: performance 8 pt, single-page 10 pt, new-flows
9 pt, portfolio-performance 7 pt, and half-page 8 pt. These sizes are owned by
`typography.REPORT_FONT_SIZES_PT`; only type scales, while design geometry stays fixed. SVGs use physical point dimensions while
retaining Plotly's CSS-pixel viewBox. The complete bundled Mono Book font is
embedded, and labels remain editable text. Illustrator editing requires the
same bundled font on the editing computer; embedding alone does not establish
Illustrator font support.

Charts omit headline, subtitle, source, and visible legend. The document owns
those elements. Ordered legend specifications are stored in chart metadata.
X ticks connect to the bottom axis; labels sit between tick boundaries.
Axis label spacing is 6.12 pt from the axis; data-label spacing is 5.4 pt.
Colors depend on series count, with Bitwise using its separate black role.

## Main interfaces

```python
import analystkit as ak

ak.apply_theme(fig, size_preset=None, margin_preset=None, auto_colors=True)
ak.apply_chart_profile(fig, profile="report", size_preset=None)
ak.create_chart(data, chart_type="bar", x=None, y=None, color_column=None,
                size_preset=None)
ak.attach_chart_metadata(fig, chart_id="...", display_name="...", units="...")
ak.get_chart_metadata(fig)
ak.validate_design(fig)
ak.validate_chart(fig)
ak.export_chart(fig, "outputs/chart", format="svg")
ak.export_chart_bundle(fig, "outputs", "chart", formats=("svg",))
ak.validate_build_function(build_figure)
```

Arguments shown are common usage, not exhaustive signatures. Validation returns
structured errors and warnings; invalid governed exports fail before rendering.
Bundles include a manifest with source metadata, dimensions, hashes and ordered
legend key data. Caller metadata is retained.

## Design APIs

```python
from analystkit import layout as L, typography as T

L.REPORT_SIZE_PRESETS
L.DEFAULT_REPORT_SIZE_PRESET        # single-page
L.svg_export_attributes("performance")
L.report_axis_geometry(labels, left_pt, bottom_pt, width_pt, y_ticks)
T.compute_font_sizes(width, height) # one canvas-specific size for all roles, in CSS pixels
T.compute_font_scale(width, height) # relative to default single-page type
T.CHART_FONT_SIZE_PT                # 6
T.CHART_FONT_WEIGHT                 # 375
T.CHART_FONT_FAMILY                 # PPNeueMontrealMono-Book
T.embed_svg_font(svg, font_path=font_path)
T.fmt(-35.93, "percent")            # (35.93%)
T.norm_label("Q1 '26")              # Q1'26
ak.colors_for_series(names)
ak.colors_for(series_count)
ak.REPORT_COLORS["green"]
ak.SERIES_OPACITY
```

`svg_export_attributes` also supports explicit `width_pt` and `height_pt` for a
custom point-native renderer. Both must be positive and finite. Governed Plotly
charts select one of the five named presets. Do not rewrite CSS conversion:
Plotly uses 96 px/in and physical SVG dimensions use 72 pt/in.

## Document composition

`ReportDocument`, `ReportPage`, `ReportMetric`, and `ReportMetaItem` compose full
HTML/PDF documents. Component helpers include `metric_grid`, `panel`,
`html_table`, `chart_panel`, `image_panel`, `line_chart_svg`, and
`horizontal_bar_svg`. Document furniture is separate from chart typography.
See `REPORT_RECIPES.md` for document workflows.
