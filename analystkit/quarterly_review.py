"""Shared rendering geometry for Quarterly Review charts.

Apply this to a render copy. Source traces, exported observations and legend
series metadata stay in their original representation.
"""
from collections import defaultdict
from math import ceil, floor, isfinite, log10
from numbers import Real
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pandas as pd
import plotly.graph_objects as go

from .colors import REPORT_COLORS, STRUCTURE_COLORS
from .layout import REPORT_CTX, RANGE_TICK_ANNOTATION_NAME, STYLE_DEFAULTS, period_interval_points
from .plotly_theme import _value_axis_extents
from .typography import CAP_HEIGHT_EM, CHART_FONT_SIZE_PT, CHART_FONT_WEIGHT, CHART_PLOTLY_FONT_FAMILY, LABEL_GAP_PT, MONO_FEATURE_SETTINGS, pt_to_px, text_width

MAX_VALUE_LINES = 5
STROKE_WIDTH = STYLE_DEFAULTS["grid"]["width"]
STROKE_COLOR = STRUCTURE_COLORS["gridline"]
_FONT = dict(family=CHART_PLOTLY_FONT_FAMILY, size=pt_to_px(CHART_FONT_SIZE_PT), color=REPORT_COLORS["black"])
_QUARTER = re.compile(r"^Q([1-4])[ '\u2019]*(\d{4}|\d{2})$", re.I)
_TICK_NUMBER = re.compile(r"^([$(€£−-]*)([\d,.]+)([%a-zA-Z)]*)$")
_CARTESIAN = {"bar", "scatter", "scattergl"}
_XML_SVG = "{http://www.w3.org/2000/svg}"
_BASELINE = re.compile(r"M\s*([-\d.]+)[, ]+([-\d.]+)\s*H\s*([-\d.]+)")


def _shown(trace):
    return trace.visible not in (False, "legendonly")


def _number(value):
    return isinstance(value, Real) and isfinite(value)


def _axis_name(ref):
    return ref[0] + "axis" + ref[1:]


def enclosing_value_ticks(lower, upper, authored=()):
    """Return at most five tick values enclosing every plotted observation."""
    if lower > upper or not all(isfinite(value) for value in (lower, upper)):
        raise ValueError("Expected finite ordered plot extrema.")
    if lower == upper:
        pad = (abs(lower) or 1) / 10
        lower, upper = (0, pad) if lower == 0 else (lower - pad, upper + pad)
    ticks = sorted(set(float(value) for value in authored if _number(value)))
    if ticks and lower >= ticks[0] - 1e-10 and upper <= ticks[-1] + 1e-10:
        for stride in range(1, len(ticks)):
            selected = ticks[::stride]
            if selected[-1] != ticks[-1]:
                continue
            if (len(ticks) == 2 or len(selected) >= 3) and len(selected) <= MAX_VALUE_LINES and (not (lower < 0 < upper) or 0 in selected or 0 not in ticks):
                return selected
    raw = (upper - lower) / (MAX_VALUE_LINES - 1)
    precision = floor(log10(raw))
    for exponent in range(precision, precision + 3):
        for multiplier in (1, 2, 2.5, 3, 4, 5, 6, 7.5):
            step = 10. ** exponent * multiplier
            if step < raw * (1 - 1e-12):
                continue
            first, last = floor(lower / step + 1e-12), ceil(upper / step - 1e-12)
            if last - first < MAX_VALUE_LINES:
                return [float(format(index * step, ".12g")) for index in range(first, last + 1)]
    raise ValueError("Could not form enclosing value ticks.")


def _label_ticks(axis, selected):
    ticks, labels = list(axis.tickvals or ()), list(axis.ticktext or ())
    authored = dict(zip(ticks, labels)) if len(ticks) == len(labels) else {}
    if not authored and axis.exponentformat == "B":
        # Plotly's array ticks can suppress the configured currency prefix.
        def financial_label(value):
            magnitude = abs(value)
            units = ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k"), (1, ""))
            divisor, unit = next(((scale, symbol) for scale, symbol in units if magnitude >= scale), (1, ""))
            signed = "−" if value < 0 else ""
            return f"{signed}{axis.tickprefix or ''}{magnitude / divisor:.6g}{unit}{axis.ticksuffix or ''}"

        return [financial_label(value) for value in selected]
    examples = []
    for value, label in authored.items():
        if _number(value) and value and isinstance(label, str):
            match = _TICK_NUMBER.fullmatch(label.strip().replace(" ", ""))
            if match:
                display = float(match[2].replace(",", ""))
                if display:
                    examples.append((value, display / abs(value), match[1].strip("(-−"), match[3].rstrip(")"), label))
    if examples:
        _, factor, prefix, suffix, sample = examples[0]
    else:
        prefix, suffix = axis.tickprefix or "", axis.ticksuffix or ""
        factor = 1.
        sample = ""
        if axis.tickformat and axis.tickformat.endswith("%"):
            factor, suffix = 100., "%"
    parentheses = any(str(label).strip().startswith("(") for label in labels)
    def label(value):
        if value in authored:
            return str(authored[value]).strip()
        if not examples and not suffix and not prefix and axis.tickformat:
            # When there were no governed aliases, let Plotly format the ticks.
            return None
        rendered = f"{abs(value) * factor:,.6g}" if "," in sample else f"{abs(value) * factor:.6g}"
        rendered = f"{prefix}{rendered}{suffix}"
        return (f"({rendered})" if parentheses else f"−{rendered}") if value < 0 else rendered
    formatted = [label(value) for value in selected]
    return formatted if None not in formatted else None


def _authored_ticks(axis):
    values = list(axis.tickvals or ())
    if values or not axis.range or not _number(axis.dtick) or axis.dtick <= 0:
        return values
    low, high = axis.range
    if not _number(low) or not _number(high) or (high - low) / axis.dtick > 50:
        return []
    anchor = axis.tick0 or 0
    first = ceil((low - anchor) / axis.dtick)
    last = floor((high - anchor) / axis.dtick)
    return [anchor + index * axis.dtick for index in range(first, last + 1)]


def _apply_value_axes(figure, traces):
    by_ref = defaultdict(list)
    for trace in traces:
        horizontal = trace.type == "bar" and trace.orientation == "h"
        dimension = "x" if horizontal else "y"
        ref = getattr(trace, dimension + "axis", None) or dimension
        by_ref[ref].append(trace)
        if horizontal:
            x_axis = figure.layout[_axis_name(ref)]
            x_axis.update(showline=False, ticks="", ticklen=0)
            category_ref = getattr(trace, "yaxis", None) or "y"
            figure.layout[_axis_name(category_ref)].update(showgrid=False, zeroline=False)
    for ref, members in by_ref.items():
        axis = figure.layout[_axis_name(ref)]
        if axis.type in ("log", "date", "category", "multicategory"):
            continue
        values = _value_axis_extents(figure, ref[0], "xy".replace(ref[0], ""), traces=members)
        if not values:
            continue
        lower, upper = min(values), max(values)
        authored = _authored_ticks(axis)
        finite_ticks = [value for value in authored if _number(value)]
        if finite_ticks:
            # Keep the intended scale when it can be represented at this density.
            lower, upper = min(lower, min(finite_ticks)), max(upper, max(finite_ticks))
        selected = enclosing_value_ticks(lower, upper, authored)
        label_text = _label_ticks(axis, selected)
        overlay = axis.overlaying
        horizontal = ref.startswith("x")
        # The lower y-axis endpoint is the bottom x-axis. Prevent duplicate
        # strokes there. Horizontal charts instead need both outer gridlines.
        span = selected[-1] - selected[0]
        side_padding = span * 0.025
        range_start = selected[0] - side_padding if horizontal else selected[0]
        range_end = selected[-1] + span * (0.07 if horizontal else 0.055)
        options = dict(range=[range_start, range_end], tickmode="array", tickvals=selected,
                       ticktext=label_text, gridwidth=STROKE_WIDTH, gridcolor=STROKE_COLOR,
                       showgrid=not overlay, tickwidth=STROKE_WIDTH, tickcolor=STROKE_COLOR,
                       zeroline=False, zerolinecolor=STROKE_COLOR, zerolinewidth=STROKE_WIDTH)
        if label_text is not None:
            options.update(tickprefix="", ticksuffix="")
        axis.update(**options)


def _period(value):
    match = _QUARTER.fullmatch(str(value).strip())
    if not match:
        return None
    year = int(match[2]) + (2000 if len(match[2]) == 2 else 0)
    return pd.Period(year=year, quarter=int(match[1]), freq="Q")


def _quarter_axis(figure, traces):
    # Work only on the primary x-axis. An explicitly quarterly date axis can
    # contain point observations, which retain their date and interpolation.
    members = [t for t in traces if (t.xaxis or "x") == "x" and t.x is not None]
    if not members:
        return None
    axis = figure.layout.xaxis
    meta = figure.layout.meta or {}
    span = (meta.get("analystkit_period_axes") or {}).get("x")
    if not span and axis.type == "date" and axis.range:
        existing = [a for a in figure.layout.annotations if a.name == RANGE_TICK_ANNOTATION_NAME]
        if existing and all(_period(a.text) for a in existing):
            span = {"period": "quarter", "start": axis.range[0], "end": axis.range[1]}
    categorical = axis.type not in ("date", "linear", "log")
    quarter_values = [_period(x) for t in members for x in t.x if x is not None] if categorical else []
    if quarter_values and all(value is not None for value in quarter_values):
        quarters = pd.period_range(min(quarter_values), max(quarter_values), freq="Q")
        positions = {period: index for index, period in enumerate(quarters)}
        for trace in members:
            xs = [positions[_period(x)] if x is not None else None for x in trace.x]
            is_area = trace.type.startswith("scatter") and (trace.stackgroup or trace.fill not in (None, "none"))
            if is_area:
                # Reuse equal-band coordinates. A stacked trace uses hv plus a
                # terminal value so Plotly receives only one sample per x.
                pairs = [pair for index, value in zip(xs, trace.y) if index is not None
                         for pair in period_interval_points([value], [index, index + 1])]
                if trace.stackgroup:
                    if pairs and len(pairs) == 2 * len(quarters) and len({x for x, _ in pairs[::2]}) == len(quarters):
                        starts = sorted(pairs[::2])
                        pairs = starts + [(starts[-1][0] + 1, starts[-1][1])]
                        trace.line.shape = "hv"
                if pairs:
                    trace.x, trace.y = tuple(zip(*pairs))
            else:
                trace.x = [x + .5 if x is not None else None for x in xs]
        axis.update(type="linear", range=[0, len(quarters)], categoryarray=None)
        bounds = [i / len(quarters) for i in range(len(quarters) + 1)]
    elif span and span["period"] == "quarter":
        quarters = pd.period_range(pd.Timestamp(span["start"]).to_period("Q"),
                                   pd.Timestamp(span["end"]).to_period("Q"), freq="Q")
        dates = [p.start_time for p in quarters] + [(quarters[-1] + 1).start_time]
        first, last = dates[0], dates[-1]
        axis.range = [first.isoformat(), last.isoformat()]
        for trace in members:
            if trace.type not in ("scatter", "scattergl") or trace.xperiod != "M3":
                continue
            if not trace.stackgroup and trace.fill in (None, "none"):
                continue
            dates_by_period = [(pd.Timestamp(x).to_period("Q"), value) for x, value in zip(trace.x, trace.y)]
            if len(set(period for period, _ in dates_by_period)) != len(dates_by_period):
                raise ValueError("Whole-quarter area input needs one value per quarter.")
            dates_by_period.sort()
            if [p for p, _ in dates_by_period] == list(quarters):
                values = [value for _, value in dates_by_period]
                trace.xperiod = None
                trace.x = [value.isoformat() for value in dates]
                trace.y = values + [values[-1]]
                trace.line.shape = "hv"
        bounds = [(value - first) / (last - first) for value in dates]
    else:
        return None
    axis.update(showticklabels=False, ticks="", ticklen=0)
    figure.layout.annotations = [a for a in figure.layout.annotations if a.name != RANGE_TICK_ANNOTATION_NAME]
    labels = [f"Q{q.quarter}'{q.year % 100:02d}" for q in quarters]
    return bounds, labels, list(quarters.year)


def prepare_review_render(fig, *, reserve_top=0, reserve_bottom=0):
    """Return a governed visual copy and optional quarter-axis layout."""
    figure = go.Figure(fig)
    figure.update_layout(font=_FONT)
    # Preserve source series colors and normalize only the type paint.
    figure.update_layout(title_font=_FONT, legend_font=_FONT)
    for annotation in figure.layout.annotations:
        annotation.font.update(**_FONT)
    for axis_name in figure.layout:
        if re.fullmatch(r"[xy]axis\d*", axis_name):
            figure.layout[axis_name].tickfont.update(**_FONT)
    if figure.layout.uniformtext.minsize is not None:
        figure.layout.uniformtext.minsize = _FONT["size"]
    for trace in figure.data:
        for attribute in ("textfont", "insidetextfont", "outsidetextfont"):
            font = getattr(trace, attribute, None)
            if font is not None:
                font.update(**_FONT)
    for shape in figure.layout.shapes:
        if shape.type == "line" and (
            (shape.yref or "y").startswith("y") and shape.y0 == shape.y1 == 0
            or (shape.xref or "x").startswith("x") and shape.x0 == shape.x1 == 0
        ):
            # The enclosing scale owns zero when it is a visible major tick.
            shape.visible = False
    traces = [t for t in figure.data if t.type in _CARTESIAN and _shown(t)]
    quarter = _quarter_axis(figure, traces)
    _apply_value_axes(figure, traces)
    if quarter:
        # Keep the full-size text and make room for an optional year tier.
        figure.layout.margin.b = max(figure.layout.margin.b or 0, 33)
    if reserve_top:
        figure.layout.margin.t = max(figure.layout.margin.t or 0, reserve_top)
    if reserve_bottom:
        figure.layout.margin.b = max(figure.layout.margin.b or 0, reserve_bottom)
    return figure, quarter


def _make_treemap_labels_readable(root):
    for cell in root.findall(f".//{_XML_SVG}g[@class='slice cursor-pointer']"):
        surface = cell.find(f"{_XML_SVG}path[@class='surface']")
        text_group = cell.find(f"{_XML_SVG}g[@class='slicetext']")
        label = text_group.find(f"{_XML_SVG}text") if text_group is not None else None
        if label is None or surface is None:
            continue
        fill = re.search(r"fill: rgb\((\d+), (\d+), (\d+)\)", surface.get("style", ""))
        if fill is None:
            continue
        rgb = [int(value) / 255 for value in fill.groups()]
        linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in rgb]
        luminance = sum(weight * value for weight, value in zip((.2126,.7152,.0722),linear))
        if luminance < .19:
            lines = [node.text for node in label.findall(f"{_XML_SVG}tspan") if node.text]
            if not lines:
                lines = [label.text or ""]
            width = max(text_width(line, _FONT["size"]) for line in lines) + 2
            height = _FONT["size"] * (1.1 + (len(lines) - 1) * 1.3)
            # A separate backing keeps the glyphs dark while leaving the
            # approved treemap fill unchanged.
            text_group.insert(0, ET.Element(_XML_SVG + "rect", {
                "x": f"{-width/2:.3f}", "y": "-7", "width": f"{width:.3f}",
                "height": f"{height:.3f}", "rx": "1",
                "fill": "white", "transform": label.get("transform", ""),
            }))


def write_review_geometry(path, quarter):
    """Finish quarter axes and labels that overprint colored plot marks."""
    tree = ET.parse(path)
    root = tree.getroot()
    for label in root.iter():
        if label.tag not in {_XML_SVG + "text", _XML_SVG + "tspan"}:
            continue
        label.set("fill", _FONT["color"])
        label.set("font-size", str(_FONT["size"]))
        declarations = [declaration for declaration in label.get("style", "").split(";")
                        if declaration.strip() and declaration.partition(":")[0].strip() not in {"fill", "font-size"}]
        declarations.extend((f"fill:{_FONT['color']}", f"font-size:{_FONT['size']:g}px"))
        label.set("style", ";".join(declarations))
    _make_treemap_labels_readable(root)
    if quarter:
        _write_quarter_axis(root, quarter)
    ET.register_namespace("", _XML_SVG[1:-1])
    tree.write(Path(path), encoding="unicode")


def _write_quarter_axis(root, quarter):
    bounds, labels, years = quarter
    x_axis = root.find(f".//{_XML_SVG}path[@class='xlines-above crisp']")
    baseline = _BASELINE.search(x_axis.get("d", "")) if x_axis is not None else None
    if not baseline:
        raise ValueError("No continuous baseline for the Quarterly Review quarter ticks.")
    left, y, right = map(float, baseline.groups())
    width = right - left
    label_y = y + pt_to_px(LABEL_GAP_PT) + CAP_HEIGHT_EM * _FONT["size"]
    tick_height = pt_to_px(REPORT_CTX["tick_height"])
    group = ET.SubElement(root, _XML_SVG + "g", {"id": "quarter-axis"})
    style = {"fill": _FONT["color"], "font-family": _FONT["family"], "font-size": str(_FONT["size"]),
             "font-weight": str(CHART_FONT_WEIGHT), "text-anchor": "middle",
             "font-feature-settings": MONO_FEATURE_SETTINGS}
    positions = [left + edge * width for edge in bounds]
    band = min(b - a for a, b in zip(positions, positions[1:]))
    two_tier = max(text_width(label, CHART_FONT_SIZE_PT) * 4 / 3 for label in labels) + 2 > band
    for x in positions:
        ET.SubElement(group, _XML_SVG + "path", {"class": "quarter-boundary",
                      "d": f"M{x:.6f},{y:.6f}v{tick_height:g}", "stroke": STROKE_COLOR,
                      "stroke-width": str(STROKE_WIDTH), "fill": "none"})
    for index, (a, b) in enumerate(zip(positions, positions[1:])):
        label = labels[index].split("'")[0] if two_tier else labels[index]
        ET.SubElement(group, _XML_SVG + "text", {**style, "class": "quarter-label",
                      "x": f"{(a+b)/2:.6f}", "y": f"{label_y:.6f}"}).text = label
    if two_tier:
        for year in dict.fromkeys(years):
            first = years.index(year)
            last = max(i for i, value in enumerate(years, 1) if value == year)
            ET.SubElement(group, _XML_SVG + "text", {**style, "class": "quarter-year",
                          "x": f"{(positions[first]+positions[last])/2:.6f}",
                          "y": f"{label_y+_FONT['size']+2:.6f}"}).text = str(year)
