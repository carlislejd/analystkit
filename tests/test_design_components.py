from pathlib import Path

import analystkit as ak
import analystkit.colors as colors
import analystkit.layout as layout
import analystkit.typography as typography
import pandas as pd
import plotly.graph_objects as go
import pytest


PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "analystkit"


def test_design_components_have_distinct_ownership_and_top_level_identity():
    assert not hasattr(colors, "FONT_FAMILIES")
    assert not hasattr(colors, "SIZE_PRESETS")
    assert not hasattr(colors, "STYLE_DEFAULTS")
    assert not hasattr(colors, "BITWISE_LEGEND_WEIGHT")
    assert not hasattr(colors, "DEFAULT_LEGEND_WEIGHT")

    assert ak.REPORT_COLORS is colors.REPORT_COLORS
    assert ak.REPORT_STYLE_COLORS is colors.REPORT_STYLE_COLORS
    assert ak.STRUCTURE_COLORS is colors.STRUCTURE_COLORS
    assert ak.FONT_FAMILIES is typography.FONT_FAMILIES
    assert ak.FONT_FILES is typography.FONT_FILES
    assert ak.FONT_FORMATS is typography.FONT_FORMATS
    assert ak.PLOTLY_FONT_FILES is typography.PLOTLY_FONT_FILES
    assert ak.FONT_SIZES is typography.FONT_SIZES
    assert ak.FONT_WEIGHTS is typography.FONT_WEIGHTS
    assert ak.SIZE_PRESETS is layout.SIZE_PRESETS
    assert ak.MARGIN_PRESETS is layout.MARGIN_PRESETS
    assert ak.STYLE_DEFAULTS is layout.STYLE_DEFAULTS
    assert ak.REPORT_LAYOUT is layout.REPORT_LAYOUT
    assert set(typography.FONT_SIZES.values()) == {ak.pt_to_px(10)}
    assert typography.FONT_SIZES_PT["axis"] == 10
    assert typography.FONT_SCALE_REFERENCE == {"width": 816, "height": 320}
    assert typography.CHART_TYPE_STYLES["source"]["size_role"] == "annotation"


def test_plotly_mono_uses_the_bundled_book_font_asset():
    assert ak.PLOTLY_FONT_FAMILIES["mono"] == "PPNeueMontrealMono-Book"
    assert set(ak.PLOTLY_FONT_FILES) == set(ak.PLOTLY_FONT_FAMILIES)
    for filename in ak.PLOTLY_FONT_FILES.values():
        font_path = PACKAGE_ROOT / "fonts" / filename
        assert font_path.is_file()
        assert font_path.stat().st_size > 100_000


def test_theme_reads_live_typography_and_layout_tokens(monkeypatch):
    monkeypatch.setitem(typography.FONT_SIZES, "axis", 31)
    monkeypatch.setitem(layout.MARGIN_PRESETS, "fixture", {"l": 7, "r": 8, "t": 9, "b": 10})
    monkeypatch.setitem(layout.STYLE_DEFAULTS["xaxis"], "tickwidth", 4)

    fig = ak.apply_theme(
        go.Figure(go.Scatter(x=[1, 2], y=[1, 2])),
        size_preset="single-page",
        margin_preset="fixture",
    )
    assert fig.layout.font.size == typography.compute_font_sizes(816, 320)["axis"]
    assert fig.layout.xaxis.tickwidth == 4
    assert fig.layout.margin.to_plotly_json() == {"l": 7, "r": 8, "t": 9, "b": 10}


def test_report_css_reads_color_type_and_layout_components(monkeypatch):
    monkeypatch.setitem(colors.REPORT_STYLE_COLORS, "page", "#ABCDEF")
    monkeypatch.setitem(typography.REPORT_TYPE_STYLES["brand"], "size", 31)
    monkeypatch.setitem(layout.REPORT_LAYOUT["page"], "width", "9in")

    css = ak.report_css()
    assert "background: #ABCDEF" in css
    assert "font-size: 31px" in css
    assert "width: 9in" in css


def test_design_typography_and_layout_rules_are_available_at_top_level():
    assert ak.pt_to_px(6) == 8
    assert ak.norm_label("Q1 '26") == "Q1'26"
    assert ak.format_year("26") == "2026"
    assert ak.resolve_family("$1,200B") == ak.CHART_FONT_FAMILY
    assert ak.resolve_family("Japan") == ak.CHART_FONT_FAMILY
    assert ak.tick_length("bar") == ak.REPORT_CTX["tick_height"]
    assert ak.tick_length("line") == ak.REPORT_CTX["tick_height"]
    assert "axis" not in ak.CHART_TYPE_STYLES
    assert ak.role_align("axis_x") == ak.ALIGN_CENTER
    assert ak.role_align("axis_y") == ak.ALIGN_RIGHT
    assert ak.svg_text_anchor("axis_x") == "middle"
    assert ak.svg_text_anchor("axis_y") == "end"
    assert ak.plotly_xanchor("axis_x") == "center"
    assert ak.plotly_xanchor("axis_y") == "right"
    assert ak.role_family("axis_x", "Category") == ak.PLOTLY_FONT_FAMILIES["mono"]
    assert ak.role_family("axis_y", "$1,200B") == ak.PLOTLY_FONT_FAMILIES["mono"]

    resolved = ak.resolve_x_mode(["Q1'25", "Q2'25", "Q1'26"], band_pt=15)
    assert resolved["mode"] == ak.X_MODE_TWO_TIER
    assert ak.x_tickangle(resolved) == 0
    assert ak.year_group_separators(resolved) == [(1, 2)]


def test_updated_negative_axis_and_mono_rules_are_public():
    assert ak.is_numericish("($10B)")
    assert ak.resolve_family("($10B)") == ak.CHART_FONT_FAMILY
    assert ak.feature_settings_for(ak.FONT_FAMILIES["mono"]) == ak.MONO_FEATURE_SETTINGS
    assert ak.feature_settings_for(ak.FONT_FAMILIES["sans"]) == ""

    resolved = ak.resolve_x_mode(
        ["Q1'25", "Q2'25", "Q1'26", "Q2'26"],
        band_pt=15,
    )
    geometry = ak.plot_geometry("performance", category_count=4)
    separators = ak.year_separator_positions(resolved, geometry)
    assert separators[0] == geometry["gutter"]
    assert separators[-1] == geometry["gutter"] + geometry["data_width"]
    assert len(separators) == len(ak.year_group_separators(resolved)) + 2
    assert ak.legend_row_origin(100, geometry) == (
        geometry["gutter"] + geometry["data_width"] - 100
    )

    assert ak.data_label_placement(-1) == ak.LABEL_BELOW
    assert ak.data_label_placement(1) == ak.LABEL_ABOVE
    assert ak.data_label_offset(-1) == ak.REPORT_CTX["value_gap"]
    assert ak.data_label_offset(1) == -ak.REPORT_CTX["value_gap"]
    assert ak.x_label_anchor_value(-15) == -15
    assert ak.extend_scale_for_labels(-10, 10, 5, -9.9, 9.9, 100, label_size_pt=6) == (-15, 15)

    knockout_width, knockout_height = ak.label_knockout_box("($10B)")
    assert knockout_width > ak.text_width("($10B)", ak.REPORT_CTX["label_size"])
    assert knockout_height > ak.REPORT_CTX["label_size"]
    assert ak.label_crosses_gridline(10, [10])
    assert not ak.label_crosses_gridline(30, [10])


def test_theme_applies_connected_boundary_ticks_to_lines_and_bars():
    line = ak.apply_theme(
        go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="lines")),
        size_preset="single-page",
    )
    bars = ak.apply_theme(
        go.Figure(go.Bar(x=["A", "B"], y=[1, 2])),
        size_preset="single-page",
    )

    assert line.layout.xaxis.ticks == "outside"
    assert line.layout.xaxis.ticklen == round(ak.pt_to_px(ak.tick_length("line")))
    assert bars.layout.xaxis.ticks == "outside"
    assert bars.layout.xaxis.ticklen == round(ak.pt_to_px(ak.tick_length("bar")))
    assert bars.layout.xaxis.tickson == "boundaries"


def test_stacked_area_axis_range_contains_columnwise_stack_total():
    figure = go.Figure(
        [
            go.Scatter(
                x=["2026-01-01", "2026-02-01"],
                y=[4, 7],
                mode="lines",
                stackgroup="assets",
                name="Bitcoin",
            ),
            go.Scatter(
                x=["2026-01-01", "2026-02-01"],
                y=[3, 6],
                mode="lines",
                stackgroup="assets",
                name="Ethereum",
            ),
        ]
    )

    ak.apply_theme(figure)

    assert figure.layout.yaxis.range[0] <= 0
    assert figure.layout.yaxis.range[1] >= 13


def test_range_tick_marks_force_a_date_axis_for_renderable_boundaries_and_midpoints():
    figure = ak.apply_chart_profile(
        go.Figure(
            go.Scatter(
                x=["2025-01-01", "2026-06-30"],
                y=[1, 2],
                mode="lines",
            )
        ),
        size_preset="performance",
    )
    ak.apply_range_tick_marks(
        figure,
        "2025-01-01",
        "2026-06-30",
        period="quarter",
    )

    assert figure.layout.xaxis.type == "date"
    assert len(figure.layout.xaxis.tickvals) == 7
    assert len(figure.layout.annotations) == 6
    for annotation, left, right in zip(
        figure.layout.annotations,
        figure.layout.xaxis.tickvals,
        figure.layout.xaxis.tickvals[1:],
    ):
        left_ts = pd.Timestamp(left)
        right_ts = pd.Timestamp(right)
        assert pd.Timestamp(annotation.x) == left_ts + (right_ts - left_ts) / 2
    assert "NaN" not in figure.to_json()


def test_validator_accepts_the_design_plotly_face_names():
    fig = ak.apply_chart_profile(
        go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="lines")),
        "report",
    )
    warnings = ak.validate_chart(fig)["warnings"]
    assert not any(item["code"] == "non_bitwise_font" for item in warnings)

    fig.update_xaxes(tickfont=dict(family=ak.role_family("axis_x", "Category")))
    assert not any(
        "layout.xaxis.tickfont.family" in item
        for item in ak.validate_design(fig)
    )


def test_profile_defaults_and_mark_geometry_resolve_from_layout_component():
    fig = ak.apply_chart_profile(
        go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="lines", name="Series")),
        "report",
    )
    defaults = ak.CHART_PROFILE_DEFAULTS["report"]
    size = ak.ALL_SIZE_PRESETS[defaults["size_preset"]]
    marks = ak.trace_layout(size["width"], size["height"])

    assert (fig.layout.width, fig.layout.height) == (size["width"], size["height"])
    assert fig.layout.legend.x == ak.legend_layout(defaults["legend_preset"])["x"]
    assert fig.data[0].line.width == marks["line_width"]
    assert fig.data[0].opacity == ak.SERIES_OPACITY


def test_final_design_overrides_are_validation_errors_with_explicit_escape_hatch():
    fig = ak.apply_chart_profile(
        go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="lines", name="Series")),
        "report",
    )
    fig.update_layout(font=dict(size=99), legend=dict(x=0.25))
    fig.data[0].opacity = 0.4

    result = ak.validate_chart(fig)
    design_errors = [item for item in result["errors"] if item["code"] == "design_override"]
    assert not result["valid"]
    assert any("layout.font.size" in item["message"] for item in design_errors)
    assert any("layout.legend.x" in item["message"] for item in design_errors)
    assert any("data[0].opacity" in item["message"] for item in design_errors)
    assert ak.validate_chart(fig, exceptions={"design_override"})["valid"]


def test_custom_plotly_canvas_dimensions_are_rejected():
    with pytest.raises(ValueError, match="width must match"):
        ak.apply_theme(
            go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="lines", name="Series")),
            width=1000,
            height=500,
        )


def test_runtime_renderers_contain_no_literal_visual_measurements_or_colors():
    forbidden = (
        r"#[0-9A-Fa-f]{3,8}",
        r"(?<![\w])rgba?\(",
        r"marker_size\s*:\s*[^=]+\=\s*\d",
        r"tick(?:len|width)\s*=\s*\d",
        r"font-size:\s*\d",
        r"stroke-width=[\"']\d",
    )
    runtime_files = ("plotly_theme.py", "charts.py", "production.py", "reports.py")
    import re

    for filename in runtime_files:
        source = (PACKAGE_ROOT / filename).read_text(encoding="utf-8")
        for pattern in forbidden:
            assert re.search(pattern, source) is None, (filename, pattern)


def test_bare_theme_records_the_selected_design_contract():
    fig = ak.apply_theme(
        go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="lines", name="Series")),
        size_preset="performance",
    )
    metadata = ak.get_chart_metadata(fig)
    assert metadata["design_size_preset"] == "performance"
    assert metadata["design_margin_preset"] == "none"
    assert metadata["profile"] == "report"
    assert ak.validate_design(fig) == []


def test_runtime_layers_import_all_three_design_components():
    for filename in ("plotly_theme.py", "charts.py", "production.py", "reports.py"):
        source = (PACKAGE_ROOT / filename).read_text(encoding="utf-8")
        assert "from .colors import" in source
        assert "from .layout import" in source
        assert "from .typography import" in source


def test_report_runtime_contains_no_literal_css_color_or_font_size_tokens():
    source = (PACKAGE_ROOT / "reports.py").read_text(encoding="utf-8")
    assert "font-size: 25px" not in source
    assert "font-size: 57px" not in source
    assert "color: #" not in source
