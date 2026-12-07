"""Plotly rendering mechanics for the governed AnalystKit report profile."""

from datetime import date, datetime

import numpy as np
from .colors import (
    CHART_COLORS, LEGEND_SWATCH_OPACITY, SERIES_OPACITY, colors_for,
    colors_for_series, is_bitwise, to_rgba,
)
from .layout import (
    ALL_SIZE_PRESETS, CHART_PROFILE_DEFAULTS, DRAW_LEGEND, MARGIN_PRESETS,
    PLOTLY_AXIS_LABEL_STANDOFF, STYLE_DEFAULTS, chart_type_for_figure,
    clear_chart_title, legend_layout, tick_length, trace_layout, axis_layout_for,
)
from .typography import compute_font_sizes, pt_to_px


# ─────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────

def _calculate_axis_buffer(values, include_zero: bool = False):
    """Calculate axis range with a small buffer so the tallest bar / highest
    point isn't clipped by the plot boundary."""
    if not values:
        return None
    data = np.array(values)
    data = data[np.isfinite(data)]
    if len(data) == 0:
        return None
    if include_zero:
        data = np.append(data, 0.0)

    data_min = float(np.min(data))
    data_max = float(np.max(data))
    data_range = data_max - data_min

    axis_defaults = STYLE_DEFAULTS["axis"]
    buffer = max(
        data_range * axis_defaults["range_buffer_fraction"],
        abs(data_max) * axis_defaults["range_buffer_max_fraction"],
    )
    return (data_min, data_max + buffer)


def _apply_axis_buffers(fig):
    """Buffer the value-axis so max data points aren't clipped.

    For horizontal bar charts → buffers x-axis.
    For everything else → buffers y-axis.
    """
    is_horizontal_bar = any(
        getattr(t, 'type', None) == 'bar' and getattr(t, 'orientation', None) == 'h'
        for t in fig.data
    )

    if is_horizontal_bar:
        vals = _value_axis_extents(fig, value_axis='x', category_axis='y')
        rng = _calculate_axis_buffer(vals, include_zero=True)
        if rng:
            fig.update_xaxes(range=list(rng))
    else:
        vals = _value_axis_extents(fig, value_axis='y', category_axis='x')
        rng = _calculate_axis_buffer(vals, include_zero=fig.layout.yaxis.rangemode == 'tozero' or any(
            getattr(t, 'type', None) in ('bar', 'histogram', 'funnel')
            or getattr(t, 'stackgroup', None)
            or str(getattr(t, 'fill', '') or '').startswith('tozero')
            for t in fig.data
        ))
        if rng:
            fig.update_yaxes(range=list(rng))


def _value_axis_extents(fig, value_axis: str, category_axis: str, *, traces=None):
    """Collect visible value extents, including cumulative stack totals."""
    values = []
    stacks = {}
    barmode = str(getattr(fig.layout, 'barmode', '') or '').lower()

    normalized = {}
    for trace in fig.data if traces is None else traces:
        if trace.visible in (False, 'legendonly'):
            continue
        current = getattr(trace, value_axis, None)
        if current is None:
            continue
        try:
            numeric = np.array(current, dtype=float)
        except (TypeError, ValueError):
            continue

        trace_type = getattr(trace, 'type', '')
        stackgroup = getattr(trace, 'stackgroup', None)
        base = getattr(trace, 'base', None)
        is_stacked_bar = trace_type == 'bar' and base is None and barmode in ('stack', 'relative')
        if stackgroup:
            group = ('area', stackgroup)
            if trace.groupnorm:
                normalized[group] = trace.groupnorm
        elif is_stacked_bar:
            group = ('bar', getattr(trace, 'offsetgroup', None) or '__all__')
        else:
            if base is not None:
                offsets = np.asarray(base, dtype=float)
                numeric = numeric + offsets
                values.extend(np.atleast_1d(offsets)[np.isfinite(np.atleast_1d(offsets))].tolist())
            elif trace_type == 'bar' or str(getattr(trace, 'fill', '')) in ('tozerox', 'tozeroy'):
                values.append(0.)
            values.extend(numeric[np.isfinite(numeric)].tolist())
            continue

        categories = getattr(trace, category_axis, None)
        categories = list(categories) if categories is not None else list(range(len(numeric)))
        bucket = stacks.setdefault(group, {})
        for point_index, value in enumerate(numeric):
            if not np.isfinite(value):
                continue
            category = categories[point_index] if point_index < len(categories) else point_index
            try:
                hash(category)
                key = category
            except TypeError:
                key = repr(category)
            positive, negative = bucket.get(key, (0.0, 0.0))
            if value >= 0:
                positive += float(value)
            else:
                negative += float(value)
            bucket[key] = (positive, negative)

    barnorm = str(getattr(fig.layout, 'barnorm', '') or '').lower()
    for group, category_totals in stacks.items():
        norm = barnorm if group[0] == 'bar' else normalized.get(group)
        if norm in ('percent', 'fraction'):
            upper = 100.0 if norm == 'percent' else 1.0
            values.extend((-upper if any(n < 0 for _, n in category_totals.values()) else 0., upper))
            continue
        for positive, negative in category_totals.values():
            values.extend((negative, positive))
    return values


def _x_tick_len(fig) -> int:
    """Return the fixed 4.5 pt report tick length in Plotly CSS pixels."""
    return round(pt_to_px(tick_length(chart_type_for_figure(fig))))


def _is_date_value(value) -> bool:
    """True when Plotly will infer a value as a date rather than a category."""
    if isinstance(value, (date, datetime, np.datetime64)):
        return True
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _categorical_x_range(fig):
    """Return a closed category-band range so both boundary ticks are visible."""
    explicit_type = str(getattr(fig.layout.xaxis, 'type', '') or '').lower()
    if explicit_type == 'date':
        return None
    values = []
    for trace in fig.data:
        current = getattr(trace, 'x', None)
        if current is not None:
            values.extend(value for value in current if value is not None)
    if not values:
        return None
    if explicit_type != 'category' and (
        not all(isinstance(value, str) for value in values)
        or all(_is_date_value(value) for value in values)
    ):
        return None
    categories = list(dict.fromkeys(values))
    return [-0.5, len(categories) - 0.5]


def _is_area_trace(trace) -> bool:
    """True when a scatter trace draws an area rather than an unfilled line."""
    fill = str(getattr(trace, 'fill', '') or '').lower()
    return bool(getattr(trace, 'stackgroup', None) or (fill and fill != 'none'))


# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

def apply_theme(
    fig,
    size_preset: str = None,
    margin_preset: str = None,
    legend_preset: str = None,
    width: int = None,
    height: int = None,
    auto_colors: bool = True,
):
    """Apply the Bitwise brand theme to *any* Plotly figure.

    This is the primary entry point for AnalystKit. It handles:

    • Dimensions — via ``size_preset``; explicit ``width``/``height`` are
      available for non-governed custom output.
    • Typography — every chart role uses the fixed Mono Book size.
    • Grid & axes — gridlines follow the numeric axis, with zero on the
      regular major-tick sequence.
    • Legend — omitted from report charts; the document owns the key.
    • Colors — when ``auto_colors=True`` (default), scalar trace colors are
      assigned from the canonical hierarchy. Set it to False to preserve
      manually assigned semantic colors.

    Args:
        fig: Any ``plotly.graph_objects.Figure``.
        size_preset: A key from ``ALL_SIZE_PRESETS``. Defaults to the report
            profile's canonical size; ignored when both explicit dimensions are given.
        margin_preset: A key from ``MARGIN_PRESETS`` ('none', 'minimal',
            'standard', 'wide'). Defaults to the report profile's margin.
        legend_preset: A key from ``LEGEND_PRESETS`` ('top-right',
            'top-center', 'right').
        width: Optional explicit width in pixels; it must match ``size_preset``.
        height: Optional explicit height in pixels; it must match ``size_preset``.
        auto_colors: When True, assign the canonical palette to scalar-color
            traces. Set False for manually assigned semantic colors. Per-point
            color arrays and continuous color encodings are preserved.

    Returns:
        The same figure, mutated in-place (also returned for chaining).
    """

    # --- Resolve dimensions ---------------------------------------------------
    report_defaults = CHART_PROFILE_DEFAULTS["report"]
    size_preset = size_preset or report_defaults["size_preset"]
    margin_preset = margin_preset or report_defaults["margin_preset"]
    legend_preset = legend_preset or report_defaults["legend_preset"]
    if size_preset not in ALL_SIZE_PRESETS:
        raise ValueError(
            f"Unknown size preset {size_preset!r}. Use one of {tuple(ALL_SIZE_PRESETS)}"
        )
    if margin_preset not in MARGIN_PRESETS:
        raise ValueError(
            f"Unknown margin preset {margin_preset!r}. Use one of {tuple(MARGIN_PRESETS)}"
        )

    size = ALL_SIZE_PRESETS[size_preset]
    if width is not None and width != size['width']:
        raise ValueError(f"width must match the {size_preset!r} preset ({size['width']} px)")
    if height is not None and height != size['height']:
        raise ValueError(f"height must match the {size_preset!r} preset ({size['height']} px)")
    width = size['width']
    height = size['height']

    margin = MARGIN_PRESETS[margin_preset]

    # Typography supplies one fixed size for every chart role.
    fonts = compute_font_sizes(width, height)
    x_tick_len = _x_tick_len(fig)

    # --- Layout ---------------------------------------------------------------
    default_font = STYLE_DEFAULTS['font']
    default_title_font = STYLE_DEFAULTS['title_font']
    fig.update_layout(
        width=width,
        height=height,
        plot_bgcolor=CHART_COLORS['background'],
        paper_bgcolor=CHART_COLORS['background'],
        font=dict(
            family=default_font['family'],
            size=fonts['axis'],
            color=default_font['color'],
        ),
        title_font=dict(
            family=default_title_font['family'],
            size=fonts['title'],
            color=default_title_font['color'],
        ),
        margin=margin,
    )

    # --- X-axis ---------------------------------------------------------------
    horizontal = any(t.type == 'bar' and t.orientation == 'h' for t in fig.data)
    axes = axis_layout_for(chart_type_for_figure(fig), 'h' if horizontal else 'v')
    fig.update_layout(**axes)
    xaxis_defaults = axes['xaxis']
    tickfont_defaults = STYLE_DEFAULTS['axis_tickfont']
    fig.update_xaxes(
        showgrid=xaxis_defaults['showgrid'],
        zeroline=xaxis_defaults['zeroline'],
        showline=xaxis_defaults['showline'],
        linecolor=xaxis_defaults['linecolor'],
        linewidth=xaxis_defaults['linewidth'],
        side=xaxis_defaults['side'],
        title=xaxis_defaults['title'],
        tickangle=xaxis_defaults['tickangle'],
        ticks=xaxis_defaults['ticks'],
        tickson='boundaries',
        ticklabelposition='outside bottom',
        ticklabelstandoff=PLOTLY_AXIS_LABEL_STANDOFF['x'],
        ticklen=x_tick_len,
        tickwidth=xaxis_defaults['tickwidth'],
        tickcolor=xaxis_defaults['tickcolor'],
        tickfont=dict(
            family=tickfont_defaults['family'],
            size=fonts['axis'],
            color=tickfont_defaults['color'],
        ),
    )
    category_range = _categorical_x_range(fig)
    if category_range is not None:
        fig.update_xaxes(range=category_range)

    # --- Y-axis ---------------------------------------------------------------
    yaxis_defaults = axes['yaxis']
    fig.update_yaxes(
        showgrid=yaxis_defaults['showgrid'],
        gridwidth=yaxis_defaults['gridwidth'],
        gridcolor=yaxis_defaults['gridcolor'],
        zeroline=yaxis_defaults['zeroline'],
        showline=yaxis_defaults['showline'],
        title=yaxis_defaults['title'],
        ticklabelposition='outside',
        ticklabelstandoff=PLOTLY_AXIS_LABEL_STANDOFF['y'],
        ticklen=yaxis_defaults['ticklen'],
        tickwidth=yaxis_defaults['tickwidth'],
        tickcolor=yaxis_defaults['tickcolor'],
        tickfont=dict(
            family=tickfont_defaults['family'],
            size=fonts['axis'],
            color=tickfont_defaults['color'],
        ),
    )

    # --- Axis buffers ---------------------------------------------------------
    _apply_axis_buffers(fig)

    # --- Legend ----------------------------------------------------------------
    legend_defaults = legend_layout(legend_preset)
    legend_font_defaults = legend_defaults['font']
    fig.update_layout(
        showlegend=DRAW_LEGEND,
        legend=dict(
            borderwidth=legend_defaults['borderwidth'],
            bgcolor=legend_defaults['bgcolor'],
            orientation=legend_defaults['orientation'],
            yanchor=legend_defaults['yanchor'],
            y=legend_defaults['y'],
            xanchor=legend_defaults['xanchor'],
            x=legend_defaults['x'],
            title=legend_defaults['title'],
            traceorder=legend_defaults['traceorder'],
            font=dict(
                family=legend_font_defaults['family'],
                size=fonts['legend'],
                color=legend_font_defaults['color'],
            ),
        ),
    )

    # Report charts contain marks, axes, and data labels only.
    clear_chart_title(fig)
    fig.layout.annotations = tuple(
        annotation for annotation in (fig.layout.annotations or ())
        if "source" not in str(annotation.name or "").lower()
        and "source" not in str(annotation.text or "").lower()
    )

    for annotation in fig.layout.annotations:
        annotation.font.size = fonts["annotation"]

    # --- Auto-color traces ----------------------------------------------------
    if auto_colors:
        _auto_apply_colors(fig)
    _apply_trace_styles(fig, width, height)
    _record_design_application(
        fig,
        size_preset=size_preset,
        margin_preset=margin_preset,
        legend_preset=legend_preset,
        auto_colors=auto_colors,
        profile='report',
    )

    return fig


def _record_design_application(
    fig, *, size_preset: str, margin_preset: str, legend_preset: str,
    auto_colors: bool, profile: str = None,
):
    """Persist the selected design contract without discarding caller metadata."""
    meta = fig.layout.meta
    if meta is None:
        resolved = {}
    elif hasattr(meta, "to_plotly_json"):
        resolved = meta.to_plotly_json()
    else:
        resolved = dict(meta)
    contract = dict(resolved.get("analystkit", {}))
    contract.update(
        design_size_preset=size_preset,
        design_margin_preset=margin_preset,
        design_legend_preset=legend_preset,
        design_auto_colors=bool(auto_colors),
    )
    if profile is not None:
        contract['profile'] = profile
    resolved["analystkit"] = contract
    fig.update_layout(meta=resolved)


def _auto_apply_colors(fig):
    """Apply the canonical color hierarchy to traces without explicit colors.

    Named legend traces are assigned together through ``colors_for_series``
    so a Bitwise product takes the semantic black role without consuming a
    palette slot. Pie slices use their labels as the series names.
    """
    if not fig.data:
        return

    series_indices = [
        index
        for index, trace in enumerate(fig.data)
        if trace.type != 'pie' and not _is_legend_only_trace(trace)
    ]
    series_colors = colors_for_series([fig.data[index].name or '' for index in series_indices])
    color_by_index = dict(zip(series_indices, series_colors))

    color_by_name = {
        fig.data[index].name: color
        for index, color in color_by_index.items()
        if fig.data[index].name
    }
    color_by_group = {
        fig.data[index].legendgroup: color
        for index, color in color_by_index.items()
        if fig.data[index].legendgroup
    }
    fallback_colors = colors_for(len(fig.data))

    for i, trace in enumerate(fig.data):
        trace_type = getattr(trace, 'type', '')

        if trace_type == 'pie':
            labels = list(trace.labels) if trace.labels is not None else []
            trace.update(marker_colors=colors_for_series(labels))
            continue

        if trace_type in ('heatmap', 'contour'):
            continue

        marker_color = None
        if hasattr(trace, 'marker') and trace.marker:
            marker_color = getattr(trace.marker, 'color', None)
        if isinstance(marker_color, (list, tuple, np.ndarray)):
            continue

        color = color_by_index.get(i)
        if color is None and trace.name:
            color = color_by_name.get(trace.name)
        if color is None and trace.legendgroup:
            color = color_by_group.get(trace.legendgroup)
        if color is None:
            color = fallback_colors[i]

        if trace_type == 'bar':
            trace.update(marker_color=color)
        elif trace_type in ('scatter', 'scattergl'):
            update = dict(marker_color=color, line_color=color)
            if _is_area_trace(trace):
                # Plotly applies fill opacity independently of trace opacity.
                update['fillcolor'] = to_rgba(color, SERIES_OPACITY)
            trace.update(**update)
        else:
            # Generic fallback — try marker then line
            try:
                trace.update(marker_color=color)
            except Exception:
                pass
            try:
                trace.update(line_color=color)
            except Exception:
                pass


def _is_legend_only_trace(trace) -> bool:
    """True for marker-only traces whose coordinates contain no visible point."""
    mode = str(getattr(trace, 'mode', '') or '')
    if 'markers' not in mode or 'lines' in mode:
        return False
    values = []
    for axis in ('x', 'y'):
        current = getattr(trace, axis, None)
        if current is not None:
            values.extend(list(current))
    return bool(values) and all(value is None for value in values)


def _apply_trace_styles(fig, width: int, height: int):
    """Apply canonical mark geometry and opacity from the design components."""
    for trace in fig.data:
        trace_type = getattr(trace, 'type', '')
        for role in ('textfont', 'insidetextfont', 'outsidetextfont'):
            if role in trace._valid_props:
                getattr(trace, role).size = compute_font_sizes(width, height)['annotation']
        legend_only = _is_legend_only_trace(trace)
        trace.opacity = LEGEND_SWATCH_OPACITY if legend_only else SERIES_OPACITY

        is_area = _is_area_trace(trace)
        styles = trace_layout(
            width,
            height,
            emphasized=is_bitwise(trace.name),
            chart_type='area' if is_area else trace_type,
        )
        if trace_type in ('bar', 'histogram', 'funnel'):
            try:
                trace.update(marker_line_width=styles['marker_outline_width'])
            except Exception:
                pass
        elif trace_type in ('scatter', 'scattergl') and not legend_only:
            mode = str(getattr(trace, 'mode', '') or '')
            if 'lines' in mode or is_area:
                trace.update(line_width=styles['line_width'])


def get_color_palette(n_colors: int):
    """Get N colors from the Bitwise brand palette.

    Delegates to :func:`analystkit.colors.colors_for`, the canonical palette
    implementation. One to nine colors use the exact short sequence for that
    legend count; ten or more use the wrapping full ramp.

    Args:
        n_colors: Number of distinct colors needed.

    Returns:
        List of hex color strings.
    """
    return colors_for(n_colors)
