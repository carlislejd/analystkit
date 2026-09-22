import re
from pathlib import Path

import analystkit as ak
import pandas as pd
import plotly.graph_objects as go


PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "analystkit"


def test_report_palette_and_semantic_roles_match_north_star():
    assert ak.REPORT_COLORS == {
        "green": "#45B979",
        "green-light": "#A7D7B5",
        "teal-dark": "#006472",
        "teal-light": "#62A0AD",
        "purple-dark": "#4F2A84",
        "purple-light": "#927FB5",
        "aqua": "#00B7C9",
        "aqua-light": "#A0D4DE",
        "grey": "#6C6C71",
        "grey-light": "#B7B6B9",
        "grey-dark": "#24272E",
        "black": "#111921",
        "bitwise": "#111921",
    }
    assert ak.SEMANTIC_COLORS == {"negative": "#F05B72"}
    assert not hasattr(ak, "BITWISE_COLORS")
    assert not hasattr(ak, "REPORT_SERIES_COLORS")
    assert ak.SEMANTIC_COLORS["negative"] not in ak.colors_for(25)
    assert ak.STRUCTURE_COLORS == {"gridline": "#C8C9CA", "axis": "#C8C9CA"}
    assert ak.CHART_COLORS["grid"] == ak.STRUCTURE_COLORS["gridline"]
    assert ak.CHART_COLORS["grid_dark"] == ak.STRUCTURE_COLORS["axis"]
    assert ak.CHART_COLORS["text"] == ak.REPORT_COLORS["black"]
    assert ak.CHART_COLORS["label"] == ak.REPORT_COLORS["black"]
    assert all(
        ak.is_canonical_color(color)
        for _, color in ak.COLOR_SCALES["correlation"]
    )


def test_all_palette_entry_points_delegate_to_the_same_sequences():
    for count in (0, 1, 2, 3, 7, 9, 10, 11, 12, 25):
        assert ak.get_color_palette(count) == ak.colors_for(count)
    assert ak.sequence_for(2) == ["green", "grey-dark"]
    assert ak.sequence_for(10) == ak.PALETTE_ORDER
    assert ak.sequence_for(11) == ak.PALETTE_ORDER + ["green"]


def test_bitwise_role_skips_a_palette_slot_and_highlight_helpers_are_canonical():
    names = ["Bitcoin", " Bitwise 10 Index ", "Ethereum", "Gold"]
    assert ak.colors_for_series(names) == ["#45B979", "#111921", "#006472", "#24272E"]
    assert ak.is_bitwise(names[1])
    assert not ak.is_bitwise("BitwiseX")
    assert ak.highlight_colors(4, 2) == ["#24272E", "#24272E", "#45B979", "#24272E"]
    assert ak.to_rgba("#45B979") == "rgba(69,185,121,0.8)"


def test_theme_uses_semantic_series_names_and_pie_labels():
    names = ["Bitcoin", "Bitwise 10 Index", "Ethereum", "Gold"]
    line_figure = go.Figure([
        go.Scatter(x=[1, 2], y=[index, index + 1], name=name)
        for index, name in enumerate(names)
    ])
    ak.apply_theme(line_figure)
    assert [trace.line.color for trace in line_figure.data] == ak.colors_for_series(names)
    assert [trace.opacity for trace in line_figure.data] == [ak.SERIES_OPACITY] * len(names)

    pie_figure = go.Figure(go.Pie(labels=names, values=[4, 3, 2, 1]))
    ak.apply_theme(pie_figure)
    assert list(pie_figure.data[0].marker.colors) == ak.colors_for_series(names)
    assert pie_figure.data[0].opacity == ak.SERIES_OPACITY


def test_hidden_named_series_still_count_for_colors_and_bitwise_consumes_no_slot():
    names = ["Bitcoin", "Bitwise 10 Index", "Ethereum", "Gold"]
    figure = go.Figure(
        [
            go.Scatter(
                x=[1, 2],
                y=[index, index + 1],
                name=name,
                showlegend=False,
            )
            for index, name in enumerate(names)
        ]
    )

    ak.apply_theme(figure)

    assert figure.layout.showlegend is False
    assert [trace.line.color for trace in figure.data] == ak.colors_for_series(names)
    assert figure.data[1].line.color == ak.REPORT_COLORS["bitwise"]
    assert [figure.data[index].line.color for index in (0, 2, 3)] == ak.colors_for(3)


def test_auto_colors_override_scalar_defaults_but_preserve_opt_out_and_arrays():
    auto_figure = go.Figure(go.Scatter(x=[1, 2], y=[1, 2], line=dict(color="#123456")))
    ak.apply_theme(auto_figure)
    assert auto_figure.data[0].line.color == ak.colors_for(1)[0]

    manual_figure = go.Figure(go.Scatter(x=[1, 2], y=[1, 2], line=dict(color="#123456")))
    ak.apply_theme(manual_figure, auto_colors=False)
    assert manual_figure.data[0].line.color == "#123456"

    array_figure = go.Figure(go.Bar(x=["A", "B"], y=[1, 2], marker_color=["red", "blue"]))
    ak.apply_theme(array_figure)
    assert list(array_figure.data[0].marker.color) == ["red", "blue"]


def test_create_chart_uses_plot_opacity_and_report_defaults_hide_the_legend():
    frame = pd.DataFrame(
        {
            "date": [1, 2, 1, 2, 1, 2],
            "value": [1, 2, 2, 3, 3, 4],
            "series": ["Bitcoin", "Bitcoin", "Bitwise 10", "Bitwise 10", "Gold", "Gold"],
        }
    )
    figure = ak.create_chart(frame, chart_type="line", x="date", y="value", color_column="series")
    assert [trace.line.color for trace in figure.data] == ak.colors_for_series(
        ["Bitcoin", "Bitwise 10", "Gold"]
    )
    assert [trace.opacity for trace in figure.data] == [ak.SERIES_OPACITY] * 3
    assert figure.layout.showlegend is False


def test_theme_reads_style_defaults_instead_of_redeclaring_them(monkeypatch):
    monkeypatch.setitem(ak.STYLE_DEFAULTS["xaxis"], "tickwidth", 4)
    monkeypatch.setitem(ak.STYLE_DEFAULTS["legend"], "x", 0.42)

    figure = ak.apply_theme(go.Figure(go.Scatter(x=[1, 2], y=[1, 2])))
    assert figure.layout.xaxis.tickwidth == 4
    assert figure.layout.legend.x == 0.42


def test_validator_recognizes_every_canonical_color():
    for color in set(ak.REPORT_COLORS.values()) | set(ak.SEMANTIC_COLORS.values()):
        figure = go.Figure(go.Scatter(x=[1, 2], y=[1, 2], line=dict(color=color)))
        ak.apply_chart_profile(figure, "report", auto_colors=False)
        warnings = ak.validate_chart(figure)["warnings"]
        assert not any(item["code"] == "custom_color" for item in warnings)


def test_report_helpers_derive_brand_roles_from_colors_module():
    assert ak.REPORT_STYLE_COLORS["green"] == ak.REPORT_COLORS["green"]
    assert ak.REPORT_STYLE_COLORS["teal"] == ak.REPORT_COLORS["teal-dark"]
    assert ak.REPORT_STYLE_COLORS["negative"] == ak.SEMANTIC_COLORS["negative"]
    assert ak.REPORT_STYLE_COLORS["navy"] == ak.REPORT_COLORS["black"]

    rows = [{"label": "A", "value": 1}, {"label": "B", "value": 2}]
    line = ak.line_chart_svg(rows, x="label", y="value", title="Line")
    bars = ak.horizontal_bar_svg(rows, label="label", value="value", title="Bars")
    assert f'stroke="{ak.REPORT_COLORS["green"]}"' in line
    assert f'stroke-opacity="{ak.SERIES_OPACITY}"' in line
    assert bars.count(f'fill="{ak.colors_for(1)[0]}"') == len(rows)


def test_palette_has_no_positional_compatibility_aliases():
    import analystkit.colors as colors

    assert not hasattr(colors, "BITWISE_COLORS")
    assert not hasattr(colors, "REPORT_SERIES_COLORS")
    assert set(ak.PALETTE_ORDER) <= set(ak.REPORT_COLORS)
    assert ak.colors_for(len(ak.PALETTE_ORDER)) == [
        ak.REPORT_COLORS[role] for role in ak.PALETTE_ORDER
    ]


def test_runtime_modules_do_not_redeclare_colors_owned_by_colors_module():
    canonical = {
        color.upper()
        for color in (
            list(ak.REPORT_COLORS.values())
            + list(ak.SEMANTIC_COLORS.values())
            + list(ak.CHART_COLORS.values())
        )
    }
    duplicates = {}
    for path in PACKAGE_ROOT.glob("*.py"):
        if path.name in {"colors.py", "layout.py", "typography.py"}:
            continue
        literals = {value.upper() for value in re.findall(r"#[0-9A-Fa-f]{6}", path.read_text())}
        overlap = sorted(literals & canonical)
        if overlap:
            duplicates[path.name] = overlap
    assert duplicates == {}


def test_colors_outside_the_component_are_export_blocking_errors():
    figure = go.Figure(
        go.Scatter(x=[1, 2], y=[1, 2], mode="lines", line=dict(color="#123456"))
    )
    ak.apply_chart_profile(figure, "report", auto_colors=False)
    result = ak.validate_chart(figure)
    assert not result["valid"]
    assert any(item["code"] == "custom_color" for item in result["errors"])
