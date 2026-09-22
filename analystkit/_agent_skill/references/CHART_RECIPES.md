# AnalystKit Report Chart Recipes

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

## Build and export

```python
import analystkit as ak
import plotly.graph_objects as go

fig = go.Figure(go.Bar(x=["Q1'26", "Q2'26", "Q3'26"], y=[10, 24, 17], name="Series"))
ak.apply_chart_profile(fig, "report", size_preset="single-page")
ak.attach_chart_metadata(fig, chart_id="example.flows", display_name="Sample flows",
                         source_labels=["Synthetic data"], units="Index")
ak.export_chart_bundle(fig, "outputs", "sample", formats=("svg",))
```

## Data preparation

Parse dates explicitly, coerce numeric values, sort observations, select units,
and document omitted rows. Preserve series order across updates. Use named
semantic colors only when the data has semantic meaning; otherwise let the
palette assign colors.

Build custom figures with Plotly graph objects for stacked series, comparisons,
financial data, or analytical annotations. `create_chart()` is for simple data.
Do not override fonts, dimensions, opacity, spacing, or mark geometry afterward.
Analytical tick values and ranges may be supplied without restating design rules.
The value axis now uses linear ticks: supply `dtick` appropriate to the data
(e.g. 5 for a 0–35 range) to avoid Plotly defaulting to one-unit spacing.
`layout.period_interval_points()` is opt-in for whole-period area values;
point-in-time series should retain their original coordinates. Complete-quarter
observations belong at the ending boundary when plotted as a line. Partial-quarter
data must stop at its actual coverage date, even when the axis displays the full
quarter. Never extend incomplete data just to meet a boundary tick. The gallery
uses complete-quarter line values and synthetic daily area observations through
the closing boundary. Quarterly labels describe the axis; they do not require
quarterly aggregation or step interpolation.

## Refresh scripts

```python
def build_figure(start_date=None, end_date=None):
    # Read and normalize data, then build and theme the figure.
    return fig
```

Keep network activity and file writes outside import time. Write outputs from
`main()` or `save_outputs()`. Validate the callable with
`ak.validate_build_function(build_figure)`. Coverage, sources, units, and table
values belong in `fig.layout.meta["analystkit"]`.

## Visual review

Run `python3 scripts/verify_report_gallery.py` for twenty SVGs: vertical bar, horizontal bar, stacked
area, and line in the five sizes. Check physical dimensions, fixed type size,
editable labels, embedded fonts, opacity, tick alignment and clipping. Examples
under `examples/production_contract` show performance, flows, and a matrix.
