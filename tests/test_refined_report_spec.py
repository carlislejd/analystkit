import base64
from pathlib import Path
import xml.etree.ElementTree as ET

import analystkit as ak
import pytest


PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "analystkit"
EXPECTED_SIZES = {
    "performance": (432, 200),
    "single-page": (612, 240),
    "new-flows": (612, 200),
    "portfolio-performance": (414, 144),
    "half-page": (288, 216),
}


def test_only_current_sizes_and_single_page_default():
    assert set(ak.REPORT_SIZE_PRESETS) == set(EXPECTED_SIZES)
    assert set(ak.ALL_SIZE_PRESETS) == set(EXPECTED_SIZES)
    assert ak.DEFAULT_SIZE_PRESET == "single-page"
    for name, (width, height) in EXPECTED_SIZES.items():
        assert ak.svg_export_attributes(name) == {
            "width": f"{width}pt",
            "height": f"{height}pt",
            "viewBox": f"0 0 {width} {height}",
        }
        css = ak.ALL_SIZE_PRESETS[name]
        assert css == {
            "width": round(ak.pt_to_px(width)),
            "height": round(ak.pt_to_px(height)),
        }
        assert set(ak.compute_font_sizes(css["width"], css["height"]).values()) == {ak.pt_to_px(6)}
        assert ak.compute_font_scale(css["width"], css["height"]) == pytest.approx(next(iter(ak.compute_font_sizes(**css).values())) / ak.pt_to_px(ak.CHART_FONT_SIZE_PT))


def test_custom_svg_size_and_removed_size_names():
    assert ak.svg_export_attributes(width_pt=360, height_pt=180)["width"] == "360pt"
    with pytest.raises(ValueError):
        ak.svg_export_attributes(width_pt=360)
    for removed in ("report-full", "report-half", "report-page", "full", "1:1", "type_a"):
        with pytest.raises((KeyError, ValueError)):
            ak.svg_export_attributes(removed)


def test_all_chart_roles_are_fixed_mono_book():
    for role in ak.CHART_TYPE_STYLES:
        assert ak.role_family(role, "Japan") == ak.CHART_PLOTLY_FONT_FAMILY
        assert ak.CHART_TYPE_STYLES[role]["weight"] == 375
    assert {value["size"] for value in ak.REPORT_CHART_TYPE.values()} == {6}
    assert ak.BITWISE_LEGEND_WEIGHT == 375
    assert ak.resolve_family("Others", plotly=True) == ak.CHART_PLOTLY_FONT_FAMILY


def test_axis_placement_for_every_size():
    for name, size in ak.REPORT_SIZE_PRESETS.items():
        geometry = ak.report_axis_geometry(
            ["Q1'26", "Q2'26", "Q3'26"],
            30,
            size["height"] - 20,
            size["width"] - 30,
            [("10", 20)],
        )
        assert len(geometry["ticks"]) == 4
        for index, label in enumerate(geometry["x_labels"]):
            assert label["x"] == pytest.approx(
                (geometry["ticks"][index][0] + geometry["ticks"][index + 1][0]) / 2
            )
            assert label["text-anchor"] == "middle"
            assert label["text-align"] == "center"
            assert label["y"] - ak.CAP_HEIGHT_EM * ak.CHART_FONT_SIZE_PT - geometry["axis"][1] == pytest.approx(6.12)
        for tick in geometry["ticks"]:
            assert tick[1] == geometry["axis"][1]
            assert tick[3] - tick[1] == pytest.approx(4.5)
        assert geometry["y_labels"][0]["text-anchor"] == "end"
        assert geometry["y_labels"][0]["text-align"] == "right"
        assert 30 - geometry["y_labels"][0]["x"] == pytest.approx(6.12)


def test_tick_defaults_cover_bars_lines_and_areas():
    for kind in ("bar", "line", "area"):
        assert ak.tick_length(kind) == 4.5
    assert ak.STYLE_DEFAULTS["xaxis"]["ticklen"] == 6
    assert ak.STYLE_DEFAULTS["xaxis"]["showline"] is True
    assert ak.RANGE_TICK_LAYOUT["annotation"]["align"] == "center"
    assert ak.RANGE_TICK_LAYOUT["annotation"]["yshift"] == pytest.approx(-8.16)


def test_full_font_embeds_once_without_outlining():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="432pt" height="200pt">'
        '<text x="20" y="30" text-anchor="middle" style="font-family:Arial">'
        'Q1<tspan>2026</tspan></text></svg>'
    )
    result = ak.embed_svg_font(svg)
    root = ET.fromstring(result)
    namespace = {"s": "http://www.w3.org/2000/svg"}
    text = root.find("s:text", namespace)
    assert "".join(text.itertext()) == "Q12026"
    assert text.get("x") == "20"
    assert text.get("text-anchor") == "middle"
    assert root.get("width") == "432pt"
    assert not root.findall(".//s:path", namespace)
    encoded = result.split("base64,", 1)[1].split("'", 1)[0]
    expected = (PACKAGE_ROOT / "fonts" / "PPNeueMontrealMono-Book.ttf").read_bytes()
    assert base64.b64decode(encoded) == expected
    again = ET.fromstring(ak.embed_svg_font(result))
    assert len(again.findall(".//s:style", namespace)) == 1


@pytest.mark.parametrize("size", EXPECTED_SIZES)
@pytest.mark.parametrize("kind", ("bar", "horizontal-bar", "area", "line"))
def test_canvas_font_rule_keeps_mark_geometry_fixed(size, kind):
    from scripts.verify_report_gallery import build_figure
    fig = build_figure(kind, size)
    expected = ak.pt_to_px(ak.REPORT_FONT_SIZES_PT[size])
    assert fig.layout.font.size == expected
    assert fig.layout.xaxis.tickfont.size == expected
    assert fig.layout.yaxis.tickfont.size == expected
    assert all(trace.textfont.size == expected for trace in fig.data)
    assert all(key["type_size_pt"] == ak.REPORT_FONT_SIZES_PT[size]
               for key in ak.get_chart_metadata(fig)["legend_key"])
    assert fig.layout.xaxis.ticklen == ak.pt_to_px(4.5)
    assert ak.scaled_point_value(1, fig.layout.width, fig.layout.height) == ak.pt_to_px(1)
    assert ak.validate_chart(fig)["valid"]


@pytest.mark.parametrize("kind", ("bar", "horizontal-bar", "area", "line"))
def test_updated_value_axes_follow_orientation_and_include_zero(kind):
    from scripts.verify_report_gallery import build_figure
    fig = build_figure(kind)
    value = fig.layout.xaxis if kind == "horizontal-bar" else fig.layout.yaxis
    category = fig.layout.yaxis if kind == "horizontal-bar" else fig.layout.xaxis
    assert value.showgrid and not category.showgrid
    assert value.gridwidth == pytest.approx(0.25)
    assert value.gridcolor == "#C8C9CA"
    assert value.zeroline is False
    assert value.tickmode == "linear" and value.tick0 == 0
    assert value.range[0] == 0
    assert fig.layout.xaxis.tickfont.color == "#111921"
    assert not ak.validate_design(fig)
    value.gridwidth = 1
    assert ak.validate_design(fig)


def test_period_interval_values_cover_both_edges_and_reject_misalignment():
    from analystkit.layout import period_interval_points
    assert period_interval_points([10, 20], [0, 1, 2]) == [(0, 10), (1, 10), (1, 20), (2, 20)]
    with pytest.raises(ValueError):
        period_interval_points([10, 20], [0, 1])


@pytest.mark.parametrize("size", EXPECTED_SIZES)
@pytest.mark.parametrize("kind", ("area", "line"))
def test_gallery_period_data_reaches_end_boundary(size, kind):
    from datetime import datetime
    from scripts.verify_report_gallery import build_figure
    fig = build_figure(kind, size)
    boundaries = list(fig.layout.xaxis.tickvals)
    assert len(boundaries) == 7
    assert len(fig.layout.annotations) == 6
    for trace in fig.data:
        assert trace.x[-1] == boundaries[-1] == fig.layout.xaxis.range[-1]
        if kind == "area":
            dates = list(map(datetime.fromisoformat, trace.x))
            assert len(dates) > 500 and len(set(dates)) == len(dates)
            assert all((b - a).days == 1 for a, b in zip(dates, dates[1:]))
            assert trace.line.shape == "linear"
            assert len(set(trace.y)) > 500
            assert trace.x[0] == boundaries[0]
        else:
            assert list(trace.x) == boundaries[1:]
    for index, annotation in enumerate(fig.layout.annotations):
        left, right = map(datetime.fromisoformat, boundaries[index:index + 2])
        assert datetime.fromisoformat(annotation.x) == left + (right - left) / 2
    assert ak.validate_chart(fig)["valid"]
