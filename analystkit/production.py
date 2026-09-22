"""Production contracts for portable, inspectable AnalystKit charts.

This module deliberately owns presentation, metadata, validation, and
artifact bookkeeping only. Callers remain responsible for their data,
calculations, and delivery.
"""

import hashlib
import inspect
import json
from datetime import datetime, timezone
from pathlib import Path

from .charts import _KALEIDO_FORMATS, export_chart
from .colors import (
    CHART_COLORS,
    LEGEND_SWATCH_OPACITY,
    REPORT_COLORS,
    SEMANTIC_COLORS,
    SERIES_OPACITY,
    colors_for_series,
    to_rgba,
    is_canonical_color,
    is_bitwise,
)
from .layout import (
    ALL_SIZE_PRESETS,
    CHART_PROFILE_DEFAULTS,
    EXPORT_LAYOUT,
    MARGIN_PRESETS,
    PLOTLY_AXIS_LABEL_STANDOFF,
    RANGE_TICK_ANNOTATION_NAME,
    RANGE_TICK_LAYOUT,
    REPORT_SIZE_PRESETS,
    STYLE_DEFAULTS,
    chart_type_for_figure,
    axis_layout_for,
    clear_chart_title,
    get_chart_title_text,
    legend_layout,
    legend_key,
    scaled_point_value,
    tick_length,
    trace_layout,
)
from .plotly_theme import apply_theme, _is_legend_only_trace
from .typography import (
    FONT_FAMILIES,
    PLOTLY_FONT_FAMILIES,
    compute_font_sizes,
    role_family,
)


CHART_PROFILES = ("report",)
_METADATA_KEY = "analystkit"
_REPORT_FORMATS = ("svg",)


def _json_safe(value):
    """Return ``value`` after proving it is JSON serializable."""
    try:
        return json.loads(json.dumps(value, default=str))
    except (TypeError, ValueError) as exc:
        raise ValueError("Chart metadata must be JSON-serializable") from exc


def _layout_meta(fig):
    meta = fig.layout.meta
    if meta is None:
        return {}
    if not isinstance(meta, dict):
        raise ValueError("fig.layout.meta must be a mapping for AnalystKit metadata")
    return meta.to_plotly_json() if hasattr(meta, "to_plotly_json") else dict(meta)


def apply_chart_profile(fig, profile="report", size_preset=None, margin_preset=None,
                        legend_preset=None, width=None, height=None, auto_colors=True):
    """Theme a bare report chart using the current report design contract."""
    if profile not in CHART_PROFILES:
        raise ValueError("Unknown profile {!r}. Use one of {}".format(profile, CHART_PROFILES))
    profile_defaults = CHART_PROFILE_DEFAULTS[profile]
    if size_preset is None:
        size_preset = profile_defaults["size_preset"]
    if margin_preset is None:
        margin_preset = profile_defaults["margin_preset"]
    if legend_preset is None:
        legend_preset = profile_defaults["legend_preset"]
    fig = apply_theme(fig, size_preset=size_preset, margin_preset=margin_preset,
                      legend_preset=legend_preset, width=width, height=height,
                      auto_colors=auto_colors)
    clear_chart_title(fig)
    if not profile_defaults["allow_axis_titles"]:
        fig.update_xaxes(title=None)
        fig.update_yaxes(title=None)
    fig.update_layout(showlegend=False)
    annotations = [
        annotation
        for annotation in (fig.layout.annotations or [])
        if "source" not in str(getattr(annotation, "name", "") or "").lower()
        and "source" not in str(getattr(annotation, "text", "") or "").lower()
    ]
    fig.layout.annotations = tuple(annotations)
    fig.layout.margin.t = MARGIN_PRESETS[margin_preset]["t"]
    attach_chart_metadata(
        fig,
        profile=profile,
        design_size_preset=size_preset,
        design_margin_preset=margin_preset,
        design_legend_preset=legend_preset,
        design_auto_colors=bool(auto_colors),
        legend_key=_document_legend_key(fig),
    )
    return fig


def _document_legend_key(fig):
    """Resolve the document key from the final series order and actual mark colors."""
    names, colors = [], []
    for trace in fig.data:
        if _is_legend_only_trace(trace):
            continue
        if trace.type == "pie":
            names.extend(list(trace.labels) if trace.labels is not None else [])
            colors.extend(list(trace.marker.colors) if trace.marker.colors is not None else [])
            continue
        color = getattr(getattr(trace, "line", None), "color", None)
        if not isinstance(color, str):
            color = getattr(getattr(trace, "marker", None), "color", None)
        if not isinstance(color, str):
            continue
        names.append(trace.name or "")
        colors.append(color)
    return legend_key(names, colors=colors, size_preset=get_chart_metadata(fig)["design_size_preset"]) if names else []


def attach_chart_metadata(fig, metadata=None, **fields):
    """Merge JSON-safe contract metadata into ``fig.layout.meta`` without discarding caller data."""
    existing = _layout_meta(fig)
    contract = dict(existing.get(_METADATA_KEY, {}))
    if metadata:
        if not isinstance(metadata, dict):
            raise ValueError("metadata must be a mapping")
        contract.update(metadata)
    contract.update(fields)
    contract.setdefault("analystkit_version", _runtime_version())
    existing[_METADATA_KEY] = _json_safe(contract)
    fig.update_layout(meta=_json_safe(existing))
    return fig


def get_chart_metadata(fig):
    """Return only AnalystKit's contract metadata, or an empty dictionary."""
    return dict(_layout_meta(fig).get(_METADATA_KEY, {}))


def _runtime_version():
    from . import __version__
    return __version__


def _title_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(getattr(value, "text", "") or "").strip()


def _axis_title_text(axis):
    return _title_text(getattr(axis, "title", None))


def validate_chart(fig, profile=None, exceptions=None):
    """Return a JSON-safe, profile-aware validation report.

    ``exceptions`` is an iterable of check codes deliberately allowed by a
    particular recipe.
    """
    exceptions = set(exceptions or [])
    metadata = get_chart_metadata(fig)
    profile = profile or metadata.get("profile")
    errors, warnings = [], []

    def add(bucket, code, message):
        if code not in exceptions:
            bucket.append({"code": code, "message": message})

    if profile not in CHART_PROFILES:
        add(errors, "missing_profile", "Set a chart profile with apply_chart_profile or attach_chart_metadata.")
    if not getattr(fig.layout, "width", None) or not getattr(fig.layout, "height", None):
        add(errors, "missing_dimensions", "Chart width and height must be set before export.")
    try:
        _json_safe(_layout_meta(fig))
    except ValueError:
        add(errors, "invalid_metadata", "fig.layout.meta is not JSON-serializable.")

    if profile in CHART_PROFILE_DEFAULTS:
        profile_defaults = CHART_PROFILE_DEFAULTS[profile]
        title_forbidden = not profile_defaults["allow_title"]
        if title_forbidden and get_chart_title_text(fig):
            add(errors, "report_title", "Report charts must not include an embedded title.")
        if not profile_defaults["allow_axis_titles"]:
            for name in ("xaxis", "yaxis"):
                if _axis_title_text(getattr(fig.layout, name)):
                    add(
                        errors,
                        "report_axis_title",
                        "Report charts must not include axis-title text.",
                    )
                    break
    if profile == "report":
        annotations = fig.layout.annotations or []
        if any(
            "source" in str(getattr(a, "name", "") or "").lower()
            or "source" in str(getattr(a, "text", "") or "").lower()
            for a in annotations
        ):
            add(errors, "report_source", "Report charts must keep source text outside the chart.")
    if profile == "report" and fig.layout.showlegend is not False:
        add(errors, "report_legend", "Report charts must keep the legend in the document layer.")

    if metadata.get("time_series") and not (metadata.get("actual_start_date") and metadata.get("actual_end_date")):
        add(errors, "missing_actual_coverage", "Time-series charts require actual_start_date and actual_end_date.")
    if metadata.get("time_series") and not metadata.get("data_as_of"):
        add(errors, "missing_data_as_of", "Time-series charts require data_as_of.")

    font = getattr(fig.layout, "font", None)
    family = getattr(font, "family", None) if font else None
    registered_families = set(FONT_FAMILIES.values()) | set(PLOTLY_FONT_FAMILIES.values())
    if family and family not in registered_families:
        add(warnings, "non_bitwise_font", "Layout font is not a registered Bitwise font.")
    def trace_colors(trace):
        candidates = [
            getattr(getattr(trace, "line", None), "color", None),
            getattr(getattr(trace, "marker", None), "color", None),
            getattr(trace, "fillcolor", None),
        ]
        colorscale = getattr(trace, "colorscale", None)
        if colorscale:
            candidates.extend(stop[1] for stop in colorscale)
        values = []
        for candidate in candidates:
            if isinstance(candidate, (list, tuple)) and not isinstance(candidate, str):
                values.extend(item for item in candidate if isinstance(item, str))
            elif isinstance(candidate, str):
                values.append(candidate)
        return values

    for trace in fig.data:
        if any(not is_canonical_color(color) for color in trace_colors(trace)):
            add(errors, "custom_color", "Chart includes a color outside colors.py.")
            break

    for deviation in validate_design(fig):
        add(errors, "design_override", deviation)

    return {"valid": not errors, "profile": profile, "errors": errors, "warnings": warnings,
            "metadata": metadata}


def _same(actual, expected, tolerance=1e-6):
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return abs(float(actual) - float(expected)) <= tolerance
    return actual == expected


def validate_design(fig):
    """Return final-figure deviations from the governed visual contract."""
    metadata = get_chart_metadata(fig)
    deviations = []
    if metadata.get("profile") == "report":
        if get_chart_title_text(fig):
            deviations.append("report charts must not include an embedded title or subtitle.")
        if fig.layout.showlegend is not False:
            deviations.append("report charts must keep the legend in the document layer.")
        if any(
            "source" in str(getattr(annotation, "name", "") or "").lower()
            or "source" in str(getattr(annotation, "text", "") or "").lower()
            for annotation in (fig.layout.annotations or [])
        ):
            deviations.append("report charts must keep source text outside the chart.")
    required_contract_fields = {
        "design_size_preset",
        "design_margin_preset",
        "design_legend_preset",
        "design_auto_colors",
    }
    if not required_contract_fields <= set(metadata):
        return deviations + [
            "figure has no complete AnalystKit design contract; call apply_theme() "
            "or apply_chart_profile() before export."
        ]

    width = int(fig.layout.width or 0)
    height = int(fig.layout.height or 0)
    if not width or not height:
        return deviations + ["layout width and height must resolve from layout.py before export."]

    size_preset = metadata.get("design_size_preset")
    if size_preset not in ALL_SIZE_PRESETS:
        return deviations + [
            f"design_size_preset {size_preset!r} is not governed by layout.py."
        ]

    legend_preset = metadata.get("design_legend_preset", "top-right")
    expected_fonts = compute_font_sizes(width, height)
    expected_legend = legend_layout(legend_preset)
    def check(path, actual, expected):
        if not _same(actual, expected):
            deviations.append(
                f"{path} must resolve from the design components "
                f"(expected {expected!r}, found {actual!r})."
            )

    expected_size = ALL_SIZE_PRESETS[size_preset]
    check("layout.width", width, expected_size["width"])
    check("layout.height", height, expected_size["height"])

    check("layout.plot_bgcolor", fig.layout.plot_bgcolor, CHART_COLORS["background"])
    check("layout.paper_bgcolor", fig.layout.paper_bgcolor, CHART_COLORS["background"])
    check("layout.font.family", fig.layout.font.family, STYLE_DEFAULTS["font"]["family"])
    check("layout.font.size", fig.layout.font.size, expected_fonts["axis"])
    check("layout.font.color", fig.layout.font.color, STYLE_DEFAULTS["font"]["color"])

    margin_preset = metadata.get("design_margin_preset")
    if margin_preset in MARGIN_PRESETS:
        expected_margin = MARGIN_PRESETS[margin_preset]
        actual_margin = fig.layout.margin.to_plotly_json()
        for key in ("l", "r"):
            check(f"layout.margin.{key}", actual_margin.get(key, 0), expected_margin[key])
        title_present = bool(get_chart_title_text(fig))
        if not title_present:
            check("layout.margin.t", actual_margin.get("t", 0), expected_margin["t"])
        range_labels_present = any(
            getattr(annotation, "name", None) == RANGE_TICK_ANNOTATION_NAME
            for annotation in (fig.layout.annotations or [])
        )
        expected_bottom = expected_margin["b"]
        if range_labels_present:
            expected_bottom = max(
                expected_bottom,
                RANGE_TICK_LAYOUT["minimum_bottom_margin_px"],
            )
        check("layout.margin.b", actual_margin.get("b", 0), expected_bottom)

    expected_x_ticklen = round(
        scaled_point_value(tick_length(chart_type_for_figure(fig)), width, height)
    )
    check("layout.xaxis.ticklen", fig.layout.xaxis.ticklen, expected_x_ticklen)
    check(
        "layout.xaxis.ticks",
        fig.layout.xaxis.ticks,
        RANGE_TICK_LAYOUT["ticks"] if expected_x_ticklen else "",
    )
    check("layout.yaxis.ticklen", fig.layout.yaxis.ticklen, STYLE_DEFAULTS["yaxis"]["ticklen"])

    for axis_name in ("xaxis", "yaxis"):
        axis = getattr(fig.layout, axis_name)
        horizontal = any(t.type == 'bar' and t.orientation == 'h' for t in fig.data)
        expected = axis_layout_for(chart_type_for_figure(fig), 'h' if horizontal else 'v')[axis_name]
        common_keys = (
            "showgrid",
            "showline",
            "zeroline",
            "tickwidth",
            "tickcolor",
        )
        for key in common_keys:
            check(f"layout.{axis_name}.{key}", getattr(axis, key), expected[key])
        if expected["showgrid"]:
            for key in ("gridwidth", "gridcolor", "tickmode", "tick0", "rangemode"):
                check(f"layout.{axis_name}.{key}", getattr(axis, key), expected[key])
        if axis_name == "xaxis":
            for key in ("linecolor", "linewidth", "side"):
                check(f"layout.{axis_name}.{key}", getattr(axis, key), expected[key])
            check(f"layout.{axis_name}.tickson", axis.tickson, "boundaries")
            check(
                f"layout.{axis_name}.ticklabelposition",
                axis.ticklabelposition,
                "outside bottom",
            )
        else:
            for key in ("gridwidth", "gridcolor"):
                check(f"layout.{axis_name}.{key}", getattr(axis, key), expected[key])
            check(
                f"layout.{axis_name}.ticklabelposition",
                axis.ticklabelposition,
                "outside",
            )
        check(
            f"layout.{axis_name}.ticklabelstandoff",
            axis.ticklabelstandoff,
            PLOTLY_AXIS_LABEL_STANDOFF["x" if axis_name == "xaxis" else "y"],
        )
        tick_family = axis.tickfont.family
        allowed_families = {
            STYLE_DEFAULTS["axis_tickfont"]["family"],
            role_family("axis_x" if axis_name == "xaxis" else "axis_y", "Category"),
            role_family("axis_x" if axis_name == "xaxis" else "axis_y", "2026"),
        }
        if tick_family not in allowed_families:
            deviations.append(
                f"layout.{axis_name}.tickfont.family must be an axis family from "
                f"typography.py (found {tick_family!r})."
            )
        check(f"layout.{axis_name}.tickfont.size", axis.tickfont.size, expected_fonts["axis"])
        check(
            f"layout.{axis_name}.tickfont.color",
            axis.tickfont.color,
            STYLE_DEFAULTS["axis_tickfont"]["color"],
        )

    legend = fig.layout.legend
    for key in ("borderwidth", "bgcolor", "orientation", "x", "xanchor", "y", "yanchor"):
        check(f"layout.legend.{key}", getattr(legend, key), expected_legend[key])
    check("layout.legend.font.family", legend.font.family, expected_legend["font"]["family"])
    check("layout.legend.font.size", legend.font.size, expected_fonts["legend"])
    check("layout.legend.font.color", legend.font.color, expected_legend["font"]["color"])

    for index, annotation in enumerate(fig.layout.annotations or ()):
        font = annotation.font
        effective_family = font.family or fig.layout.font.family
        effective_size = font.size or fig.layout.font.size
        check(
            f"layout.annotations[{index}].font.family",
            effective_family,
            role_family("data_label", annotation.text),
        )
        check(
            f"layout.annotations[{index}].font.size",
            effective_size,
            expected_fonts["annotation"],
        )

    for index, trace in enumerate(fig.data):
        values = []
        mode = str(getattr(trace, "mode", "") or "")
        for axis_name in ("x", "y"):
            current = getattr(trace, axis_name, None)
            if current is not None:
                values.extend(list(current))
        legend_only = (
            "markers" in mode
            and "lines" not in mode
            and bool(values)
            and all(value is None for value in values)
        )
        expected_opacity = LEGEND_SWATCH_OPACITY if legend_only else SERIES_OPACITY
        marker_opacity = getattr(getattr(trace, "marker", None), "opacity", None)
        effective_opacity = trace.opacity if trace.opacity is not None else marker_opacity
        check(f"data[{index}].opacity", effective_opacity, expected_opacity)

        trace_type = getattr(trace, "type", "")
        trace_text = getattr(trace, "text", None)
        if trace_text is not None:
            textfont = getattr(trace, "textfont", None)
            effective_family = getattr(textfont, "family", None) or fig.layout.font.family
            effective_size = getattr(textfont, "size", None) or fig.layout.font.size
            check(
                f"data[{index}].textfont.family",
                effective_family,
                role_family("data_label", ""),
            )
            check(
                f"data[{index}].textfont.size",
                effective_size,
                expected_fonts["annotation"],
            )
        is_area = (getattr(trace, "fill", None) not in (None, "none") or bool(getattr(trace, "stackgroup", None)))
        styles = trace_layout(
            width,
            height,
            emphasized=is_bitwise(trace.name),
            chart_type="area" if is_area else trace_type,
        )
        if legend_only:
            check(
                f"data[{index}].marker.size",
                trace.marker.size,
                styles["legend_marker_size"],
            )
            check(
                f"data[{index}].marker.line.width",
                trace.marker.line.width,
                styles["marker_outline_width"],
            )
        if trace_type in ("bar", "histogram", "funnel"):
            check(
                f"data[{index}].marker.line.width",
                trace.marker.line.width,
                styles["marker_outline_width"],
            )
        elif trace_type in ("scatter", "scattergl") and not legend_only:
            if "lines" in mode or getattr(trace, "fill", None) or getattr(trace, "stackgroup", None):
                check(f"data[{index}].line.width", trace.line.width, styles["line_width"])

    if metadata.get("design_auto_colors"):
        visible_series = []
        visible_indices = []
        for index, trace in enumerate(fig.data):
            mode = str(getattr(trace, "mode", "") or "")
            coordinates = []
            for axis_name in ("x", "y"):
                current = getattr(trace, axis_name, None)
                if current is not None:
                    coordinates.extend(list(current))
            legend_only = (
                "markers" in mode
                and "lines" not in mode
                and bool(coordinates)
                and all(value is None for value in coordinates)
            )
            if not legend_only and trace.type != "pie":
                visible_series.append(trace.name or "")
                visible_indices.append(index)
        expected_colors = colors_for_series(visible_series)
        for index, expected_color in zip(visible_indices, expected_colors):
            trace = fig.data[index]
            actual_color = (
                getattr(getattr(trace, "line", None), "color", None)
                or getattr(getattr(trace, "marker", None), "color", None)
            )
            if isinstance(actual_color, str):
                check(f"data[{index}].color", actual_color, expected_color)
                if (getattr(trace, "fill", None) not in (None, "none")
                        or getattr(trace, "stackgroup", None)):
                    check(f"data[{index}].fillcolor", trace.fillcolor, to_rgba(expected_color, SERIES_OPACITY))

    return deviations


def validate_build_function(function):
    """Validate the portable ``build_figure(start_date=None, end_date=None)`` signature."""
    signature = inspect.signature(function)
    parameters = signature.parameters
    errors = []
    for name in ("start_date", "end_date"):
        parameter = parameters.get(name)
        if parameter is None or parameter.default is inspect.Parameter.empty:
            errors.append({"code": "build_signature", "message": "build_figure must accept {}=None".format(name)})
    return {"valid": not errors, "errors": errors}


def export_chart_bundle(fig, output_dir, stem, formats=None,
                        profile=None, exceptions=None, scale=None):
    """Export the governed SVG and a hashed ``<stem>.manifest.json``."""
    resolved_profile = profile or get_chart_metadata(fig).get("profile")
    if resolved_profile not in CHART_PROFILES:
        raise ValueError("Report charts must use the report profile before export.")
    if formats is None:
        formats = _REPORT_FORMATS
    normalized_formats = tuple(requested.lower().lstrip(".") for requested in formats)
    if normalized_formats != _REPORT_FORMATS:
        raise ValueError("Report chart bundles are SVG-only vector exports.")
    if scale is not None and scale != EXPORT_LAYOUT["vector_scale"]:
        raise ValueError("Report SVG scale must match the canonical vector scale.")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    stem = Path(stem).stem
    validation = validate_chart(fig, profile=profile, exceptions=exceptions)
    if not validation["valid"]:
        raise ValueError(
            "Chart failed AnalystKit validation; export was blocked: {}".format(
                validation["errors"]
            )
        )
    artifacts = []
    for fmt in normalized_formats:
        if fmt not in _KALEIDO_FORMATS | {"html", "json"}:
            raise ValueError("Unsupported bundle format {!r}".format(fmt))
        path = output / "{}.{}".format(stem, fmt)
        export_scale = EXPORT_LAYOUT["vector_scale"]
        # This bundle has already passed the governed validator above, including
        # any explicitly declared exceptions. Avoid a second, exception-blind
        # validation pass in the lower-level exporter.
        export_chart(
            fig,
            str(path),
            format=fmt,
            scale=export_scale,
            enforce_design=False,
        )
        payload = path.read_bytes()
        physical_size = REPORT_SIZE_PRESETS[get_chart_metadata(fig)["design_size_preset"]]
        artifacts.append({"filename": path.name, "format": fmt, "bytes": len(payload),
                          "sha256": hashlib.sha256(payload).hexdigest(),
                          "width": fig.layout.width, "height": fig.layout.height,
                          "width_pt": physical_size["width"],
                          "height_pt": physical_size["height"],
                          "scale": export_scale})
    manifest = {"analystkit_version": _runtime_version(),
                "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                "metadata": get_chart_metadata(fig), "validation": validation,
                "artifacts": artifacts}
    manifest_path = output / "{}.manifest.json".format(stem)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"manifest": str(manifest_path), "artifacts": artifacts, "validation": validation}
