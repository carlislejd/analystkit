"""Report chart layout and SVG axis geometry.
Five physical size presets; custom SVG dimensions remain available.
Geometry uses points (72/in); Plotly uses CSS pixels (96/in).
Specification: Audrey, 15 September 2026."""

import math
import re

from .colors import CHART_COLORS, REPORT_COLORS, SERIES_OPACITY, STRUCTURE_COLORS
from .typography import (
    CHART_FONT_FAMILY,
    CHART_FONT_WEIGHT,
    CHART_FONT_SIZE_PT,
    REPORT_FONT_SIZES_PT,
    CAP_HEIGHT_EM,
    ink_above_centre,
    CHART_TYPE_STYLES,
    FONT_SIZES,
    LABEL_GAP_PT,
    LINE_HEIGHT_FACTOR,
    REPORT_CHART_TYPE,
    compute_font_sizes,
    norm_label,
    pt_to_px,
    text_width,
)


# ─────────────────────────────────────────────
# Report chart geometry — POINTS
# ─────────────────────────────────────────────

# Mirrors CTX.report in the JS builder. Every value is a point measurement from the
# rules; the comments say which rule.
REPORT_CTX = {
    "row_height": 12,
    "label_size": REPORT_CHART_TYPE["axis"]["size"],      # Default canvas type size
    "label_gap": LABEL_GAP_PT,                            # 0.085 in from the axis
    "label_width": 30,                                    # y-label gutter
    # 0.1875 pt resolves to 0.25 CSS px at 96 px/in. Every structural line
    # uses this one weight: gridlines, zero, axes and ticks.
    "grid_width": 0.1875,
    "baseline_width": 0.1875,
    "col_gap": 6,
    "pad_x": 8,                                           # inset before the first bar
    "bar_width": 14,
    "opacity": SERIES_OPACITY,                            # marks at 80%
    "line_width": 0.75,
    "line_width_emphasis": 1.25,
    "swatch_size": 4.5,                                   # a CIRCLE, not a square
    "item_gap": 3,
    "legend_gap": 12,
    "legend_size": REPORT_CHART_TYPE["legend"]["size"],   # Default canvas Mono Book size
    "tick_preference": 11,
    "tick_height": 4.5,                                   # CONTINUOUS axes only
    "tick_height_group": 4.5,                           # connected axis ticks
    "value_gap": 5.4,                            # data label above the mark
}


# ─────────────────────────────────────────────
# Canvas sizes
# ─────────────────────────────────────────────

REPORT_SIZE_PRESETS = {
    "performance": {"width": 432, "height": 200, "label": "Performance — 6 × 2.777777 in"},
    "single-page": {"width": 612, "height": 240, "label": "Single page — 8.5 × 3.333333333 in"},
    "new-flows": {"width": 612, "height": 200, "label": "New flows — 8.5 × 2.777777 in"},
    "portfolio-performance": {"width": 414, "height": 144, "label": "Portfolio performance — 5.75 × 2 in"},
    "half-page": {"width": 288, "height": 216, "label": "Half page — 4 × 3 in"},
}
DEFAULT_REPORT_SIZE_PRESET = "single-page"


def svg_export_attributes(size_name=DEFAULT_REPORT_SIZE_PRESET, *, width_pt=None, height_pt=None):
    """Physical SVG dimensions and a point-based viewBox, including axes and labels.

    Custom outliers require both dimensions. CSS pixels stay at 96/in in Plotly;
    an SVG with point units preserves physical size at 72 pt/in in Illustrator.
    """
    if (width_pt is None) != (height_pt is None):
        raise ValueError("Supply both custom dimensions in points")
    if width_pt is None:
        size = REPORT_SIZE_PRESETS[size_name]
        width_pt, height_pt = size["width"], size["height"]
    if not all(math.isfinite(v) and v > 0 for v in (width_pt, height_pt)):
        raise ValueError("SVG dimensions must be positive and finite")
    return {"width": f"{width_pt:g}pt", "height": f"{height_pt:g}pt",
            "viewBox": f"0 0 {width_pt:g} {height_pt:g}"}


SIZE_PRESETS = {
    name: {"width": round(pt_to_px(v["width"])), "height": round(pt_to_px(v["height"]))}
    for name, v in REPORT_SIZE_PRESETS.items()
}

# Public compatibility names point to the one governed Plotly-size registry. No
# screen/deck presets or duplicated fallback table remain.
REPORT_SIZE_PRESETS_PX = SIZE_PRESETS
ALL_SIZE_PRESETS = SIZE_PRESETS
DEFAULT_SIZE_PRESET = DEFAULT_REPORT_SIZE_PRESET


# ─────────────────────────────────────────────
# Margins
# ─────────────────────────────────────────────

MARGIN_PRESETS = {
    "none": {"l": 0, "r": 0, "t": 0, "b": 0},
    "minimal": {"l": 20, "r": 20, "t": 20, "b": 20},
    "standard": {"l": 40, "r": 40, "t": 40, "b": 40},
    "wide": {"l": 60, "r": 60, "t": 60, "b": 60},
}

REPORT_MARGIN = MARGIN_PRESETS["none"]
DEFAULT_MARGIN_PRESET = "none"

# Profile policy is visual policy and therefore belongs here, not in production.py.
CHART_PROFILE_DEFAULTS = {
    "report": {"size_preset": DEFAULT_REPORT_SIZE_PRESET,
               "margin_preset": "none", "legend_preset": "top-right",
               "allow_title": False, "allow_axis_titles": False},
}

DEFAULT_TITLE_GAP_PX = 10
TITLE_SAFETY_PAD_PX = 6
RANGE_TICK_ANNOTATION_NAME = "analystkit_range_label"


# ─────────────────────────────────────────────
# Tick marks
# ─────────────────────────────────────────────

_CONTINUOUS_TYPES = ("line", "area", "stacked-area")


def is_continuous(chart_type: str) -> bool:
    """True if the chart type has a continuous x axis and therefore tick marks."""
    return str(chart_type or "").lower() in _CONTINUOUS_TYPES


def tick_length(chart_type: str) -> float:
    """All report chart X axes use connected 0.0625 in ticks (4.5 pt)."""
    return REPORT_CTX["tick_height"]


def chart_type_for_figure(fig) -> str:
    """Resolve the governing chart type for shared axis and mark rules."""
    for trace in fig.data:
        trace_type = getattr(trace, "type", "")
        if trace_type == "bar":
            return "bar"
        if trace_type in ("scatter", "scattergl"):
            if getattr(trace, "stackgroup", None) or getattr(trace, "fill", None):
                return "area"
            mode = str(getattr(trace, "mode", "") or "")
            if "lines" in mode:
                return "line"
    return str(getattr(fig.data[0], "type", "") or "") if fig.data else ""


def axis_layout_for(chart_type: str, orientation: str = "v") -> dict:
    """Return structural axes for a chart direction.

    Gridlines always follow the numeric value axis. A vertical bar, line or area
    chart therefore uses horizontal y-gridlines; a horizontal bar chart uses
    vertical x-gridlines. Zero is a regular major tick, so its line shares the
    same interval and colour as every other value line.
    """
    xaxis = dict(STYLE_DEFAULTS["xaxis"])
    yaxis = dict(STYLE_DEFAULTS["yaxis"])
    numeric_axis = xaxis if chart_type == "bar" and orientation == "h" else yaxis
    category_axis = yaxis if numeric_axis is xaxis else xaxis

    numeric_axis.update(
        showgrid=True,
        gridwidth=_GRID_W_PX,
        gridcolor=STRUCTURE_COLORS["gridline"],
        # Zero is already a major gridline; do not draw a second overlaid line.
        zeroline=False,
        tickmode="linear",
        tick0=0,
        rangemode="tozero",
        tickcolor=STRUCTURE_COLORS["axis"],
    )
    category_axis.update(showgrid=False, zeroline=False)
    return {"xaxis": xaxis, "yaxis": yaxis}


def apply_axis_layout(fig, chart_type: str = None, orientation: str = "v"):
    """Apply the directional value-axis rule to a Plotly figure in place."""
    kind = chart_type or chart_type_for_figure(fig)
    fig.update_layout(**axis_layout_for(kind, orientation))
    return fig


# ─────────────────────────────────────────────
# Resolved Plotly defaults
# ─────────────────────────────────────────────

_GRID_W_PX = pt_to_px(REPORT_CTX["grid_width"])
_BASE_W_PX = pt_to_px(REPORT_CTX["baseline_width"])

STYLE_DEFAULTS = {
    "font": {
        "family": CHART_TYPE_STYLES["body"]["family"],
        "size": FONT_SIZES[CHART_TYPE_STYLES["body"]["size_role"]],
        "color": CHART_COLORS["label"],
    },
    "title_font": {
        "family": CHART_TYPE_STYLES["title"]["family"],
        "size": FONT_SIZES[CHART_TYPE_STYLES["title"]["size_role"]],
        "color": CHART_COLORS["text"],
    },
    "axis_tickfont": {
        # All chart labels use the fixed Mono Book face.
        "family": CHART_TYPE_STYLES["axis_x"]["family"],
        "size": FONT_SIZES[CHART_TYPE_STYLES["axis_x"]["size_role"]],
        "color": CHART_COLORS["label"],
    },
    "legend_font": {
        "family": CHART_TYPE_STYLES["legend"]["family"],
        "size": FONT_SIZES[CHART_TYPE_STYLES["legend"]["size_role"]],
        "color": CHART_COLORS["text"],
    },
    # No canvas margin — the block bleeds to its frame.
    "margin": dict(REPORT_MARGIN),
    "series_opacity": SERIES_OPACITY,
    "axis": {
        "showgrid": False,
        "gridwidth": _GRID_W_PX,
        "gridcolor": STRUCTURE_COLORS["gridline"],
        "zeroline": False,
        "zerolinewidth": _BASE_W_PX,
        "zerolinecolor": STRUCTURE_COLORS["axis"],
        "showline": False,
        "title": None,
        "ticklen": 0,
        "tickwidth": _BASE_W_PX,
        "tickcolor": STRUCTURE_COLORS["axis"],
        "range_buffer_fraction": 0.02,
        "range_buffer_max_fraction": 0.005,
    },
    "xaxis": {
        "showgrid": False,
        "zeroline": False,
        "showline": True,
        "linecolor": STRUCTURE_COLORS["axis"],
        "linewidth": _BASE_W_PX,
        "ticks": "outside",
        "side": "bottom",
        "title": None,
        # tickangle 0 is the FIRST rung of the ladder, not a fixed setting. Call
        # resolve_x_mode() and apply x_tickangle() rather than assuming it.
        "tickangle": 0,
        "ticklen": pt_to_px(REPORT_CTX["tick_height"]),
        "tickwidth": _BASE_W_PX,
        "tickcolor": STRUCTURE_COLORS["axis"],
    },
    "yaxis": {
        "showgrid": True,
        "gridwidth": _GRID_W_PX,
        "gridcolor": STRUCTURE_COLORS["gridline"],
        # The baseline is solid in both contexts and is a separate stroke from the
        # gridlines, in the axis colour rather than the gridline colour.
        # Zero is a normal major gridline, not a second, heavier overlay.
        "zeroline": False,
        "showline": False,
        "title": None,
        # Keep zero on the same evenly spaced major-tick sequence as the other
        # value lines. This prevents a separately positioned zero reference.
        "tickmode": "linear",
        "tick0": 0,
        "rangemode": "tozero",
        "ticklen": 0,
        "tickwidth": _BASE_W_PX,
        "tickcolor": STRUCTURE_COLORS["axis"],
    },
    "grid": {"width": _GRID_W_PX},
    "legend": {
        "borderwidth": 0,
        "bgcolor": "rgba(0,0,0,0)",
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "right",
        "x": 1,
        "title": None,
        "traceorder": "normal",
        "font": {
            "family": CHART_TYPE_STYLES["legend"]["family"],
            "size": FONT_SIZES[CHART_TYPE_STYLES["legend"]["size_role"]],
            "color": CHART_COLORS["text"],
        },
    },
}


# Named legend arrangements are the only placements applied by AnalystKit itself.
# Each preset is merged over STYLE_DEFAULTS["legend"], so typography and colors still
# resolve from their owning components.
DEFAULT_LEGEND_PRESET = "top-right"
LEGEND_PRESETS = {
    "top-right": {},
    "top-center": {
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": 1.02,
        "yanchor": "bottom",
    },
    "right": {
        "orientation": "v",
        "x": 1.025,
        "xanchor": "left",
        "y": 0.98,
        "yanchor": "top",
    },
}

# Plot marks, range labels, and export geometry are visual decisions even though the
# runtime code performs the mechanics. Their measurements live here.
TRACE_LAYOUT = {
    "line_width_pt": REPORT_CTX["line_width"],
    "line_width_emphasis_pt": REPORT_CTX["line_width_emphasis"],
    "area_line_width_pt": 0,
    "legend_marker_size_pt": REPORT_CTX["swatch_size"],
    "marker_outline_width": 0,
}

RANGE_TICK_LAYOUT = {
    "label_y_position": 0,
    "label_yshift_px": -pt_to_px(LABEL_GAP_PT),
    "tick_length_px": pt_to_px(REPORT_CTX["tick_height"]),
    "tick_angle": 0,
    "ticks": "outside",
    "tick_width_px": _BASE_W_PX,
    "show_ticklabels": False,
    # Reserve the axis-to-ink gap plus the canonical text row. Plotly's annotation
    # box is taller than the bare glyph metrics, so a glyph-only reservation
    # clips the label baseline at the physical SVG edge.
    "minimum_bottom_margin_px": math.ceil(
        pt_to_px(LABEL_GAP_PT + REPORT_CTX["row_height"])
    ),
    "annotation": {
        "name": RANGE_TICK_ANNOTATION_NAME,
        "xref": "x",
        "yref": "paper",
        "xanchor": "center",
        "yanchor": "top",
        "y": 0,
        "yshift": -pt_to_px(LABEL_GAP_PT),
        "align": "center",
        "showarrow": False,
    },
}

# Plotly 6.3 applies native padding before ``ticklabelstandoff``. These are
# renderer calibrations, in CSS pixels, that place interactive tick labels nearest
# the 6.12 pt design gap. The SVG exporter normalizes final text coordinates to the
# exact point geometry because Plotly accepts integer standoff values only.
PLOTLY_AXIS_LABEL_STANDOFF = {"x": 4, "y": 7}

CHART_CONSTRUCTOR_LAYOUT = {
    "hide_axis_titles": True,
    "scatter_legend": True,
}

EXPORT_LAYOUT = {
    "embed_fonts": True,
    "text_as_paths": False,
    "subset_fonts": False,
    "raster_scale": 2,
    "vector_scale": 1,
    # Written once, in CHART_PROFILE_DEFAULTS. Repeating the literal is how the two
    # drifted apart.
    "default_size_preset": DEFAULT_REPORT_SIZE_PRESET,
}


def scaled_point_value(value_pt: float, width: int, height: int) -> float:
    """Convert fixed design geometry to CSS pixels; only typography scales."""
    return pt_to_px(value_pt)


def trace_layout(
    width: int,
    height: int,
    emphasized: bool = False,
    chart_type: str = "line",
) -> dict:
    """Resolve canonical Plotly mark geometry for a canvas."""
    if chart_type in ("area", "stacked-area"):
        width_role = "area_line_width_pt"
    else:
        width_role = "line_width_emphasis_pt" if emphasized else "line_width_pt"
    return {
        "line_width": scaled_point_value(TRACE_LAYOUT[width_role], width, height),
        "legend_marker_size": scaled_point_value(
            TRACE_LAYOUT["legend_marker_size_pt"], width, height
        ),
        "marker_outline_width": TRACE_LAYOUT["marker_outline_width"],
    }


def legend_layout(preset: str = DEFAULT_LEGEND_PRESET) -> dict:
    """Return a resolved legend dictionary for a named design preset."""
    if preset not in LEGEND_PRESETS:
        raise ValueError(
            f"Unknown legend preset {preset!r}. Use one of {tuple(LEGEND_PRESETS)}"
        )
    resolved = dict(STYLE_DEFAULTS["legend"])
    resolved.update(LEGEND_PRESETS[preset])
    resolved["font"] = dict(STYLE_DEFAULTS["legend"]["font"])
    return resolved


# ─────────────────────────────────────────────
# Legends live in the document, not the chart
# ─────────────────────────────────────────────

DRAW_LEGEND = False


def legend_key(names, colors=None, size_preset="single-page"):
    """The legend as DATA, for setting in a document rather than drawing.

    Everything needed to reproduce the key by hand, so nobody has to eyedrop a
    swatch out of an SVG.

    Args:
        names: Series names, in the order they appear in the data.
        colors: Optional pre-resolved hex list; computed from the names if omitted.

    Returns:
        A list of dicts — ``name``, ``color``, ``weight``, ``is_bitwise``, plus the
        swatch and type sizes in points.
    """
    from .colors import colors_for_series, is_bitwise
    from .typography import BITWISE_LEGEND_WEIGHT, DEFAULT_LEGEND_WEIGHT

    names = list(names)
    colors = list(colors) if colors else colors_for_series(names)
    return [
        {
            "name": n,
            "color": c,
            "weight": BITWISE_LEGEND_WEIGHT if is_bitwise(n) else DEFAULT_LEGEND_WEIGHT,
            "is_bitwise": is_bitwise(n),
            "swatch_size_pt": REPORT_CTX["swatch_size"],
            "type_size_pt": REPORT_FONT_SIZES_PT[size_preset],
        }
        for n, c in zip(names, colors)
    ]


# ─────────────────────────────────────────────
# Legend alignment
# ─────────────────────────────────────────────

# The legend row is RIGHT-aligned, ending at the plot's right edge. This is what
# STYLE_DEFAULTS["legend"] has always said on the Plotly path — x 1, xanchor
# "right" — so an SVG renderer that starts the row at the gutter contradicts the
# theme it is meant to implement.
LEGEND_ALIGN = "right"


def legend_row_origin(total_width_pt: float, geo: dict, align: str = None) -> float:
    """Left edge of a horizontal legend row, in points.

    Args:
        total_width_pt: Measured width of the whole row.
        geo: The dict from plot_geometry().
        align: ``"right"`` (default) or ``"left"``.

    Returns:
        The x the first swatch is drawn at.
    """
    if (align or LEGEND_ALIGN) == "left":
        return geo["gutter"]
    return geo["gutter"] + geo["data_width"] - total_width_pt


# One ladder, driven by MEASUREMENT rather than by a category count:
#
#     does "Q1'26" fit the column pitch?   yes -> single tier
#                                          no  -> two tier (label becomes "Q1")
#     does "Q1" fit?                       yes -> done
#                                          no  -> rotate 90 CLOCKWISE (top to bottom)
#
# Below rotation there is no rung: regroup the data into top-N plus "Others". There is
# no truncation rung — the old ``max_label_characters: 34`` silently shortened category
# names, which loses information the reader needs and is not one of the three moves.
#
# Two-tier IS a space-saving move: it shortens Q1'26 to Q1 by hoisting the year to a
# group label, which is why it sits on the same ladder rather than behind a threshold.

def plot_geometry(size_name: str = DEFAULT_REPORT_SIZE_PRESET, legend_right: bool = False,
                  category_count: int = 1) -> dict:
    """Compute the plot box and column pitch, in points, for a Report size preset.

    The y-label gutter is the label width plus the canonical gap; the band is what is
    left over per category once the legend column and the two pad_x insets are taken
    off. The ladder needs the band, and bar height needs the x-label box, so both are
    derived here rather than stored — a stale band silently shortens every bar.

    Args:
        size_name: A key of REPORT_SIZE_PRESETS.
        legend_right: True when the legend sits in a right-hand column, as it does
            for line charts, rather than along the top.
        category_count: Number of categories on the x axis.

    Returns:
        Dict of ``gutter``, ``legend_width``, ``legend_height``, ``data_width`` and
        ``band``, all in points.
    """
    size = REPORT_SIZE_PRESETS[size_name]
    c = REPORT_CTX
    # With DRAW_LEGEND off, neither reservation applies — the strip and the right
    # rail both return to the plot.
    legend_w = max(90.0, size["width"] * 0.28) if (legend_right and DRAW_LEGEND) else 0.0
    legend_h = (0.0 if legend_right or not DRAW_LEGEND
                else c["swatch_size"] + c["legend_gap"] * 0.6)
    gutter = c["label_width"] + c["label_gap"]
    data_w = size["width"] - gutter - legend_w
    n = max(1, int(category_count))
    band = (data_w - c["pad_x"] * 2) / n
    # The topmost y label is centred on the topmost gridline, so its ink rises above
    # the plot. Reserve that, plus the legend strip when one is drawn.
    top_inset = legend_h + ink_above_centre(REPORT_FONT_SIZES_PT[size_name])
    return {
        "gutter": gutter,
        "legend_width": legend_w,
        "legend_height": legend_h,
        "top_inset": top_inset,
        "data_width": data_w,
        "band": band,
    }


def plot_height(size_name: str, resolved: dict, legend_right: bool = False) -> float:
    """Remaining plot height in points, once the x-label box and legend are taken off."""
    size = REPORT_SIZE_PRESETS[size_name]
    geo = plot_geometry(size_name, legend_right, len(resolved["categories"]) or 1)
    return size["height"] - x_label_height(resolved, REPORT_FONT_SIZES_PT[size_name]) - REPORT_CTX["col_gap"] - geo["top_inset"]


X_MODE_SINGLE = "single"
X_MODE_TWO_TIER = "two-tier"
X_MODE_ROTATED = "rotated"

# Clearance added to a measured label before comparing it to the band, so labels do not
# render touching.
_LABEL_CLEARANCE_PT = 2

_QUARTER = re.compile(r"^Q([1-4])'(\d{2})$")


def parse_quarters(categories):
    """Match categories against the ``Q1'26`` form.

    Returns:
        A list of ``(quarter, year)`` tuples, or None if any category is not a
        quarter — two-tier only applies when every label is one.
    """
    matches = [_QUARTER.match(str(c)) for c in categories]
    if len(matches) > 1 and all(matches):
        return [(m.group(1), m.group(2)) for m in matches]
    return None


def resolve_x_mode(categories, band_pt: float, label_size_pt: float = None) -> dict:
    """Walk the escalation ladder and return the x-label mode.

    Args:
        categories: Category labels. Run through ``norm_label`` here, so raw
            spreadsheet forms such as ``Q1 '26`` are measured as they will render.
        band_pt: The column pitch in points — the width available per category.
        label_size_pt: Axis label size; defaults to the single-page type size.

    Returns:
        Dict with ``mode``, the normalised ``categories``, the ``quarters`` tuples
        when they parsed, the distinct ``years``, and ``widest`` in points.
    """
    size = REPORT_CTX["label_size"] if label_size_pt is None else label_size_pt
    cats = [norm_label(c) for c in (categories or [])]
    quarters = parse_quarters(cats)
    years = []
    if quarters:
        for _, year in quarters:
            if year not in years:
                years.append(year)

    widest = max([text_width(c, size) for c in cats], default=0.0)

    mode = X_MODE_SINGLE
    if widest + _LABEL_CLEARANCE_PT > band_pt:
        fits_short = text_width("Q1", size) + _LABEL_CLEARANCE_PT <= band_pt
        if quarters and len(years) > 1 and fits_short:
            mode = X_MODE_TWO_TIER
        else:
            mode = X_MODE_ROTATED

    return {
        "mode": mode,
        "categories": cats,
        "quarters": quarters,
        "years": years,
        "widest": widest,
    }


def x_label_height(resolved: dict, label_size_pt: float = None) -> float:
    """Compute the x-label box height in points from its parts.

    Gap plus label; plus a second gap and label when two-tier; or gap plus the
    rendered length when rotated. Bar height derives from this, so a stale value
    silently shortens every bar — which is why it is computed rather than stored.
    """
    size = REPORT_CTX["label_size"] if label_size_pt is None else label_size_pt
    gap = REPORT_CTX["label_gap"]
    line_h = size * LINE_HEIGHT_FACTOR
    mode = resolved["mode"]
    if mode == X_MODE_SINGLE:
        return gap + line_h
    if mode == X_MODE_TWO_TIER:
        return gap + line_h + gap + line_h
    return gap + resolved["widest"]


def x_tickangle(resolved: dict) -> int:
    """Plotly tickangle for a resolved mode.

    Rotation is 90 degrees CLOCKWISE so the label reads top to bottom. Plotly measures
    tickangle clockwise-positive, so that is +90.
    """
    return 90 if resolved["mode"] == X_MODE_ROTATED else 0


def _year_group_spans(resolved: dict):
    """Return the index boundaries where a two-tier year separator is drawn.

    Separators sit at the boundaries BETWEEN year groups and are SHARED by adjacent
    years — five serve six groups — so the last group never gets a trailing one. Each
    starts at the baseline and stops partway into the year row, at
    ``tick_height_group``.

    Returns:
        List of ``(left_index, right_index)`` pairs the separator falls between, and
        an empty list unless the mode is two-tier. These are the INTERIOR separators
        only — see year_separator_positions() for the bookends that close the row.
    """
    if resolved["mode"] != X_MODE_TWO_TIER or not resolved["quarters"]:
        return []
    quarters = resolved["quarters"]
    out, i = [], 0
    while i < len(quarters):
        year = quarters[i][1]
        j = i
        while j + 1 < len(quarters) and quarters[j + 1][1] == year:
            j += 1
        if j + 1 < len(quarters):
            out.append((j, j + 1))
        i = j + 1
    return out


def year_separator_positions(resolved: dict, geo: dict, bookends: bool = True):
    """X positions in points for every two-tier year separator.

    Interior separators sit at the boundary BETWEEN adjacent year groups and are
    shared by the two years they divide. Bookend separators close the row at the
    plot edges, so the year band reads as bracketed at both ends rather than
    trailing off — six years draw seven separators, not five.

    Args:
        resolved: The dict from resolve_x_mode().
        geo: The dict from plot_geometry(), for the gutter, band and data width.
        bookends: Include the two plot-edge separators.

    Returns:
        A list of x positions in points, left to right, empty unless two-tier.
    """
    if resolved["mode"] != X_MODE_TWO_TIER or not resolved["quarters"]:
        return []
    x0 = geo["gutter"] + REPORT_CTX["pad_x"]
    band = geo["band"]

    def centre(i):
        return x0 + band * (i + 0.5)

    out = [geo["gutter"]] if bookends else []
    out += [(centre(left) + centre(right)) / 2
            for left, right in _year_group_spans(resolved)]
    if bookends:
        out.append(geo["gutter"] + geo["data_width"])
    return out


def period_band_positions(n: int, geo: dict, groups=None):
    """Tick boundaries and label centres for a CONTINUOUS period axis.

    A tick marks a period BOUNDARY. The label names the period and therefore sits
    BETWEEN its two boundaries, never under one — a label under a tick reads as
    pointing at the join between two periods rather than at the period named.

    The axis divides into n equal bands. Boundaries fall at the band edges, so n
    periods produce n + 1 ticks, closed at both ends — the same bracketing the
    two-tier bar axis uses, and what apply_range_tick_marks() does for a range
    period. Marks sit at band CENTRES, because a period's value belongs to the
    whole period rather than to an instant at its edge.

    Args:
        n: Number of periods on the axis.
        geo: The dict from plot_geometry(), for the gutter and data width.
        groups: Optional ``(first_index, last_index)`` spans to group bands into —
            years over quarters, say. Boundaries then fall only at group edges and
            each label centres on its whole group.

    Returns:
        ``(boundaries, centres)``, both lists of x positions in points.
    """
    n = max(1, int(n))
    band = geo["data_width"] / n
    edge = lambda i: geo["gutter"] + band * i
    if not groups:
        return ([edge(i) for i in range(n + 1)],
                [edge(i) + band / 2 for i in range(n)])
    boundaries = [edge(a) for a, _ in groups] + [edge(groups[-1][1] + 1)]
    centres = [(edge(a) + edge(b + 1)) / 2 for a, b in groups]
    return boundaries, centres


def period_interval_points(values, boundaries):
    """Expand whole-period values across their complete tick-to-tick bands.

    Use this for area charts whose values describe a period rather than a single
    instant.  Each value is repeated at its left and right tick boundaries:
    the Q1 value, for example, runs from the Q1-start tick through the Q2-start
    tick.  Consecutive periods therefore meet at their shared boundary instead
    of ending at their label centres.

    Args:
        values: One value per period, ordered left to right.
        boundaries: The ``n + 1`` tick-boundary positions returned by
            :func:`period_band_positions` or ``report_axis_geometry``.

    Returns:
        A list of ``(x, value)`` pairs.  Adjacent periods intentionally share
        duplicate x coordinates at their common boundary, creating a vertical
        transition when their values differ.
    """
    values = list(values)
    boundaries = list(boundaries)
    if len(boundaries) != len(values) + 1:
        raise ValueError(
            "period_interval_points needs one more boundary than period values"
        )
    points = []
    for index, value in enumerate(values):
        points.extend(((boundaries[index], value),
                       (boundaries[index + 1], value)))
    return points


def needs_regrouping(series_count: int) -> bool:
    """True when the palette has run out and the tail should become "Others".

    The full ramp is ten roles. Past that colours repeat and series stop being
    distinguishable, and there is no rung below rotation — the fix is the data, not
    the type.
    """
    return series_count > 10


# ─────────────────────────────────────────────
# Negative axes
# ─────────────────────────────────────────────

# When a chart carries negatives the zero baseline is no longer the bottom of the
# plot, and the x labels must not sit on it — a negative bar would print straight
# through them. Labels hang from the BOTTOM-MOST gridline instead. With no negatives
# that gridline IS the zero line, so this is unconditional rather than a special case.
#
# Tick marks and two-tier year separators start from the same row, staying attached
# to the labels they annotate. The baseline itself still draws at zero: it is the
# zero reference, not the floor.


def x_label_anchor_value(scale_min: float) -> float:
    """The axis value the x-label row, tick marks and year separators hang from."""
    return scale_min


def extend_scale_for_labels(scale_min: float, scale_max: float, step: float,
                            data_min: float, data_max: float, plot_height_pt: float,
                            label_size_pt: float = None, max_steps: int = 4):
    """Extend the axis until every data label fits between its bar and the gridlines.

    A data label needs the 0.075 in gap plus a full line of type beyond the end of
    its bar. Where that does not fit, the label crosses the outermost gridline and
    lands in the x-label row — the defect visible when a small negative sits just
    inside the axis minimum.

    Widening the scale by whole steps is the fix rather than moving the label,
    because the gap is canonical and the label has nowhere else to go. Steps stay
    whole so the axis keeps its nice-number divisions.

    Args:
        scale_min, scale_max: The range the nice-number scale produced.
        step: The scale's tick step.
        data_min, data_max: The extremes actually plotted.
        plot_height_pt: Height of the plot area, for converting points to values.
        label_size_pt: Axis label size; defaults to the single-page type size.
        max_steps: Safety stop, in case the clearance can never be met.

    Returns:
        ``(scale_min, scale_max)`` — unchanged when every label already fits.
    """
    size = REPORT_CTX["label_size"] if label_size_pt is None else label_size_pt
    clearance = REPORT_CTX["value_gap"] + size * LINE_HEIGHT_FACTOR
    for _ in range(max_steps):
        span = (scale_max - scale_min) or 1
        pt_per_unit = plot_height_pt / span
        grew = False
        if data_min < 0 and (data_min - scale_min) * pt_per_unit < clearance:
            scale_min -= step
            grew = True
        if data_max > 0 and (scale_max - data_max) * pt_per_unit < clearance:
            scale_max += step
            grew = True
        if not grew:
            break
    return scale_min, scale_max


# ─────────────────────────────────────────────
# Data label placement
# ─────────────────────────────────────────────

# A negative bar grows downward, so its label belongs below the bar's end. Placing it
# above would put it on the bar's zero-side edge, printing over the bar itself.
LABEL_ABOVE = "above"
LABEL_BELOW = "below"


def data_label_placement(value: float) -> str:
    """Return whether a bar's data label sits above or below the bar."""
    return LABEL_BELOW if value < 0 else LABEL_ABOVE


def data_label_offset(value: float) -> float:
    """Signed offset in points from a bar's end to its data label.

    Positive y is downward in SVG, so a label above the bar takes a negative
    offset. The magnitude is the canonical 0.075 in either way.
    """
    gap = REPORT_CTX["value_gap"]
    return gap if value < 0 else -gap


# ─────────────────────────────────────────────
# Label knockout
# ─────────────────────────────────────────────

# A data label that prints across a gridline needs the line knocked out behind it:
# the chart background, no stroke and no corner radius. That last part is what keeps
# it distinct from the Social pill, which carries fill, border and radius and
# resolves to nothing in Report mode.
# Padding is wider than it is tall: the knockout has to clear the gridline it sits
# on vertically, but horizontally it wants visible air either side of the digits so
# the line does not appear to touch the text.
LABEL_KNOCKOUT_PAD_X_PT = 3.0
LABEL_KNOCKOUT_PAD_Y_PT = 1.5


def label_crosses_gridline(label_y: float, gridline_ys, label_size_pt: float = None,
                           pad_pt: float = None) -> bool:
    """True when a label's box overlaps any gridline and so needs a knockout."""
    size = REPORT_CTX["label_size"] if label_size_pt is None else label_size_pt
    pad = LABEL_KNOCKOUT_PAD_Y_PT if pad_pt is None else pad_pt
    half = size * LINE_HEIGHT_FACTOR / 2 + pad
    return any(abs(g - label_y) <= half for g in gridline_ys)


def label_knockout_box(text, label_size_pt: float = None, pad_x_pt: float = None,
                       pad_y_pt: float = None):
    """Return the knockout size ``(width, height)`` in points for a label."""
    size = REPORT_CTX["label_size"] if label_size_pt is None else label_size_pt
    px = LABEL_KNOCKOUT_PAD_X_PT if pad_x_pt is None else pad_x_pt
    py = LABEL_KNOCKOUT_PAD_Y_PT if pad_y_pt is None else pad_y_pt
    return (text_width(text, size) + px * 2, size * LINE_HEIGHT_FACTOR + py * 2)


# ─────────────────────────────────────────────
# Report page geometry — CSS UNITS
# ─────────────────────────────────────────────

_GAP_PX = round(pt_to_px(LABEL_GAP_PT), 2)  # 7.2

REPORT_LAYOUT = {
    "page": {
        "width": "8.5in",
        "height": "11in",
        "padding": "0.46in 0.54in 0.74in",
        "format": "Letter",
    },
    "cover": {"padding": "0.52in 0.64in"},
    "cover_main": {"margin_top": "1.0in", "max_width": "6.4in"},
    "eyebrow": {"margin_bottom": 14},
    "cover_subtitle": {"margin_top": 22, "max_width": "6.1in"},
    "cover_meta_cell": {"padding": "18px 16px", "min_height": 72},
    "cover_meta_label": {"margin_bottom": 7},
    "cover_note": {"margin_top": 18, "max_width": "6.8in"},
    "page_header": {"padding_bottom": 13, "margin_bottom": 20},
    "section_title": {"margin_bottom": 11},
    "section_intro": {"max_width": "7.0in", "margin_bottom": 16},
    "metric_grid": {"columns": 3, "gap": 10, "margin": "16px 0 16px"},
    "surface": {"border_width": 1, "border_radius": 8},
    "metric_card": {"padding": "14px 13px", "min_height": 88},
    "metric_label": {"margin_bottom": 9},
    "metric_note": {"margin_top": 8},
    "panel": {"padding": "16px 17px", "margin_top": 12},
    "panel_title": {"margin_bottom": 9},
    "list": {"padding_left": 18, "item_gap": 7},
    "two_column": {"gap": 12, "margin_top": 13},
    # A chart block bleeds to its frame, so the panel supplies no padding of its own.
    "chart_panel": {"padding": "0", "min_height": "3.05in"},
    "chart_panel_compact": {"min_height": "2.72in"},
    "chart_panel_tall": {"min_height": "3.58in"},
    "image_panel": {"default_height": "3.6in"},
    "table_cell": {"padding": 8},
    "method_note": {"border_width": 4, "padding": "8px 13px", "margin_top": 10},
    "footer": {"bottom": "0.25in", "left": "0.54in", "right": "0.54in", "padding_top": 8},
    "line_chart_svg": {
        "default_width": 760,
        "default_height": 280,
        # One tick-count authority: REPORT_CTX. A second number here drifted from it.
        "axis_steps": REPORT_CTX["tick_preference"],
        "left": 52,
        "right": 24,
        "top": 32,
        "bottom": 42,
        "title_y": 20,
        "tick_label_offset": _GAP_PX,
        "tick_baseline_offset": _GAP_PX,
        "stroke_width": 3.5,
        "point_radius": 3.2,
        "x_label_bottom_offset": _GAP_PX,
        "stroke_linecap": "round",
        "stroke_linejoin": "round",
    },
    "bar_chart_svg": {
        "default_width": 760,
        "default_height": 300,
        "default_limit": 10,
        "left": 220,
        "right": 58,
        "top": 34,
        "bottom": 24,
        "title_y": 20,
        "label_offset": _GAP_PX,
        "value_offset": pt_to_px(REPORT_CTX["value_gap"]),
        "text_baseline_fraction": 0.62,
        "bar_top_fraction": 0.22,
        "bar_height_fraction": 0.48,
        # Square corners. Report value labels are bare text and the legend swatch
        # radius was deleted outright, so a rounded bar was the last social-flavoured
        # holdover here. Not a rule, but consistent with every other Report edge.
        "bar_radius": 0,
        # max_label_characters is deliberately absent. Truncating a category name is
        # not a rung on the axis ladder — see resolve_x_mode.
    },
    "pdf_export": {
        "viewport_width": 816,
        "viewport_height": 1056,
        "device_scale_factor": 1,
        "navigation_timeout_ms": 20000,
        "page_format": "Letter",
        "print_background": True,
        "margin": {"top": "0", "right": "0", "bottom": "0", "left": "0"},
    },
    "pdf_render": {"resolution": 130},
    "contact_sheet": {
        "thumb_size": (260, 340),
        "columns": 3,
        "cell_width": 300,
        "cell_height": 380,
        "inset": 20,
        "caption_gap": 8,
    },
}


# These title helpers remain for report-document composition and explicit caller
# cleanup. The governed chart profile always clears titles before export because
# chart headlines and subtitles belong in the surrounding document.
_TITLE_ANNOTATION_NAME = "analystkit_chart_title"


def _as_dict(value):
    if value is None:
        return {}
    if hasattr(value, "to_plotly_json"):
        return value.to_plotly_json()
    return dict(value)


def _without_chart_title_annotation(fig):
    return [
        annotation
        for annotation in (fig.layout.annotations or [])
        if getattr(annotation, "name", None) != _TITLE_ANNOTATION_NAME
    ]


def clear_chart_title(fig):
    """Remove both native and plot-relative AnalystKit chart titles."""
    fig.update_layout(title=None)
    fig.layout.annotations = tuple(_without_chart_title_annotation(fig))
    return fig


def get_chart_title_text(fig) -> str:
    """Return visible chart-title text regardless of its Plotly representation."""
    native = str(getattr(fig.layout.title, "text", "") or "").strip()
    if native:
        return native
    for annotation in fig.layout.annotations or []:
        if getattr(annotation, "name", None) == _TITLE_ANNOTATION_NAME:
            return str(getattr(annotation, "text", "") or "").strip()
    return ""


def _minimum_title_margin(title, subtitle, title_size, gap_px):
    line_height = CHART_TYPE_STYLES["subtitle"]["line_height"]
    title_lines = max(1, str(title).lower().count("<br") + str(title).count("\n") + 1)
    subtitle_lines = 0
    if subtitle:
        subtitle_lines = max(
            1,
            str(subtitle).lower().count("<br") + str(subtitle).count("\n") + 1,
        )
    # Plotly advances each annotation line from the outer title font even when a
    # subtitle span renders smaller. Reserve against the larger font so the first
    # line never clips at the canvas edge.
    block_height = (title_lines + subtitle_lines) * title_size * line_height
    return int(math.ceil(block_height + gap_px + TITLE_SAFETY_PAD_PX))


def set_chart_title(
    fig,
    title,
    subtitle=None,
    gap_px: int = DEFAULT_TITLE_GAP_PX,
    x: float = 0,
    xanchor: str = "left",
    reserve_top: bool = True,
    font=None,
    subtitle_font=None,
):
    """Place a title block a fixed number of pixels above the plot area."""
    if gap_px < 0:
        raise ValueError("gap_px must be non-negative")

    clear_chart_title(fig)
    title = str(title or "").strip()
    if not title:
        return fig

    width = int(fig.layout.width or REPORT_SIZE_PRESETS_PX[DEFAULT_REPORT_SIZE_PRESET]["width"])
    height = int(fig.layout.height or REPORT_SIZE_PRESETS_PX[DEFAULT_REPORT_SIZE_PRESET]["height"])
    scaled_fonts = compute_font_sizes(width, height)

    title_font = dict(STYLE_DEFAULTS["title_font"])
    title_font["size"] = scaled_fonts["title"]
    title_font.update(_as_dict(font))
    title_font.update(family=CHART_TYPE_STYLES["title"]["family"], size=scaled_fonts["title"])

    subtitle_type = CHART_TYPE_STYLES["subtitle"]
    subtitle_style = {
        "family": subtitle_type["family"],
        "size": scaled_fonts["title"],
        "color": REPORT_COLORS["grey"],
    }
    subtitle_style.update(_as_dict(subtitle_font))
    subtitle_style.update(family=CHART_TYPE_STYLES["subtitle"]["family"], size=scaled_fonts["title"])

    rendered_text = title
    if subtitle:
        rendered_text += (
            "<br><span style='font-family:{family};font-size:{size}px;color:{color}'>"
            "{subtitle}</span>"
        ).format(subtitle=str(subtitle), **subtitle_style)

    fig.layout.annotations = tuple(_without_chart_title_annotation(fig))
    annotation_align = xanchor if xanchor in {"left", "center", "right"} else "left"
    fig.add_annotation(
        name=_TITLE_ANNOTATION_NAME,
        text=rendered_text,
        x=x,
        xref="paper",
        xanchor=xanchor,
        y=1,
        yref="paper",
        yanchor="bottom",
        yshift=gap_px,
        align=annotation_align,
        showarrow=False,
        font=title_font,
    )

    if reserve_top:
        required = _minimum_title_margin(
            title,
            subtitle,
            float(title_font["size"]),
            gap_px,
        )
        current = int(fig.layout.margin.t or 0)
        if current < required:
            fig.update_layout(margin=dict(t=required))
    return fig


def position_chart_title(fig, gap_px: int = DEFAULT_TITLE_GAP_PX, reserve_top: bool = True):
    """Convert an existing native Plotly title to plot-relative positioning."""
    layout_title = fig.layout.title
    title = str(getattr(layout_title, "text", "") or "").strip()
    if not title:
        return fig

    subtitle_obj = getattr(layout_title, "subtitle", None)
    subtitle = str(getattr(subtitle_obj, "text", "") or "").strip() or None
    title_font = _as_dict(getattr(layout_title, "font", None))
    subtitle_font = _as_dict(getattr(subtitle_obj, "font", None))

    x = getattr(layout_title, "x", None)
    xanchor = getattr(layout_title, "xanchor", None)
    xref = getattr(layout_title, "xref", None) or "container"
    if x is None:
        x = 0
        xanchor = xanchor or "left"
    elif xref == "container":
        width = float(fig.layout.width or REPORT_SIZE_PRESETS_PX[DEFAULT_REPORT_SIZE_PRESET]["width"])
        left = float(fig.layout.margin.l or 0)
        right = float(fig.layout.margin.r or 0)
        plot_width = max(1.0, width - left - right)
        x = (float(x) * width - left) / plot_width
    xanchor = xanchor or "left"

    return set_chart_title(
        fig,
        title,
        subtitle=subtitle,
        gap_px=gap_px,
        x=x,
        xanchor=xanchor,
        reserve_top=reserve_top,
        font=title_font,
        subtitle_font=subtitle_font,
    )


# Explicit SVG axis geometry for the export renderer. Positions are in points,
# with positive Y downward. Text anchors are part of the text, not just its position.
def report_axis_geometry(labels, left_pt, bottom_pt, width_pt, y_ticks=(), *, size_preset="single-page"):
    """Return connected ticks and label attributes for a report SVG.

    y_ticks is an iterable of (formatted label, vertical position in points).
    X labels occupy equal period bands BETWEEN n+1 boundary ticks. The 6.12 pt
    label gap is measured from the axis line to the text ink, not from tick tips.
    The X baseline uses the font cap height so digits/capitals have the exact gap.
    """
    labels = [norm_label(label) for label in labels]
    if not labels or width_pt <= 0:
        raise ValueError("Provide at least one label and positive plot width")
    pitch = width_pt / len(labels)
    gap = LABEL_GAP_PT
    font_size_pt = REPORT_FONT_SIZES_PT[size_preset]
    font = {"font-family": "PPNeueMontrealMono-Book", "font-size": font_size_pt,
            "font-weight": CHART_FONT_WEIGHT, "letter-spacing": 0,
            "font-feature-settings": "'ss03' 1"}
    ticks = [(left_pt + i*pitch, bottom_pt, left_pt + i*pitch,
              bottom_pt + REPORT_CTX["tick_height"]) for i in range(len(labels)+1)]
    x_labels = [{**font, "text": label, "x": left_pt+(i+0.5)*pitch,
                 "y": bottom_pt+gap+CAP_HEIGHT_EM*font_size_pt,
                 "text-anchor": "middle", "text-align": "center"}
                for i, label in enumerate(labels)]
    y_labels = [{**font, "text": str(label), "x": left_pt-gap,
                 "y": y+CAP_HEIGHT_EM*font_size_pt/2,
                 "text-anchor": "end", "text-align": "right"}
                for label, y in y_ticks]
    return {"axis": (left_pt, bottom_pt, left_pt+width_pt, bottom_pt),
            "ticks": ticks, "x_labels": x_labels, "y_labels": y_labels}
