from pathlib import Path

import analystkit as ak


def test_report_document_renders_expected_shell(tmp_path: Path):
    doc = ak.ReportDocument(
        title="Sample Report",
        pages=[
            ak.ReportPage(
                title="Sample Cover",
                cover=True,
                eyebrow="Example",
                subtitle="A short report.",
                meta=[
                    ak.ReportMetaItem("Rows", "10"),
                    ak.ReportMetaItem("Prepared", "Today"),
                    ak.ReportMetaItem("Owner", "Research"),
                ],
            ),
            ak.ReportPage(
                title="Signal is concentrated.",
                kicker="Executive readout",
                intro="A compact summary page.",
                page_number=2,
                content=ak.metric_grid(
                    [
                        ak.ReportMetric("Rows", "10", "All rows."),
                        ak.ReportMetric("Themes", "3"),
                        ak.ReportMetric("Done", "8", tone="positive"),
                    ]
                )
                + ak.panel("Takeaways", ak.bullet_list(["One", "Two"]), trusted_html=True),
            ),
        ],
    )

    html = doc.render_html()
    assert "bitwise." in html
    assert "Sample Cover" in html
    assert "metric-card--positive" in html
    assert ak.FONT_FAMILIES["mono"] in html

    path = doc.save_html(tmp_path / "sample.html")
    assert path.exists()
    assert path.read_text(encoding="utf-8").startswith("<!doctype html>")


def test_report_helpers_escape_untrusted_values():
    table = ak.html_table([{"Name": "<x>", "Value": 3}], numeric_columns=["Value"])
    assert "&lt;x&gt;" in table
    assert 'class="num"' in table

    panel = ak.panel("Title", "<script>")
    assert "&lt;script&gt;" in panel


def test_svg_helpers_render_report_charts():
    rows = [{"Month": "Jan", "Requests": 1}, {"Month": "Feb", "Requests": 4}]
    line = ak.line_chart_svg(rows, x="Month", y="Requests", title="Monthly")
    bars = ak.horizontal_bar_svg(rows, label="Month", value="Requests", title="By month")

    assert "<svg" in line
    assert "Monthly" in line
    assert "<rect" in bars
    assert "By month" in bars
    assert "font-size: 10pt" in ak.report_css()
    assert f"font-feature-settings: {ak.MONO_FEATURE_SETTINGS}" in ak.report_css()


def test_report_bar_labels_are_not_truncated():
    label = "A deliberately long category name that must remain complete"
    bars = ak.horizontal_bar_svg(
        [{"label": label, "value": 2}],
        label="label",
        value="value",
        title="Long label",
    )
    assert label in bars
    assert "..." not in bars


def test_report_svg_defaults_resolve_from_layout_component(monkeypatch):
    monkeypatch.setitem(ak.REPORT_LAYOUT["line_chart_svg"], "default_width", 640)
    monkeypatch.setitem(ak.REPORT_LAYOUT["line_chart_svg"], "default_height", 320)
    svg = ak.line_chart_svg(
        [{"x": "Jan", "y": 1}, {"x": "Feb", "y": 2}],
        x="x",
        y="y",
        title="Token driven",
    )
    assert 'viewBox="0 0 640 320"' in svg


def test_report_svg_omits_chart_legend_and_returns_the_space_to_the_plot():
    assert ak.DRAW_LEGEND is False
    geometry = ak.plot_geometry("performance", legend_right=True, category_count=2)
    assert geometry["legend_width"] == 0
    assert geometry["legend_height"] == 0
    assert geometry["data_width"] == (
        ak.REPORT_SIZE_PRESETS["performance"]["width"] - geometry["gutter"]
    )

    line = ak.line_chart_svg(
        [{"x": "Jan", "y": 1}, {"x": "Feb", "y": 2}],
        x="x",
        y="y",
        title="No embedded key",
    )
    assert 'class="legend"' not in line
    assert "Bitwise 10 Index" not in line


def test_report_legend_key_preserves_semantic_colors_and_type_contract():
    names = ["Bitcoin", "Bitwise 10 Index", "Ethereum"]
    key = ak.legend_key(names)

    assert [item["name"] for item in key] == names
    assert [item["color"] for item in key] == ak.colors_for_series(names)
    assert [item["is_bitwise"] for item in key] == [False, True, False]
    assert key[1]["weight"] == ak.BITWISE_LEGEND_WEIGHT
    assert key[0]["weight"] == ak.DEFAULT_LEGEND_WEIGHT
    assert {item["swatch_size_pt"] for item in key} == {ak.REPORT_CTX["swatch_size"]}
    assert {item["type_size_pt"] for item in key} == {ak.REPORT_CTX["legend_size"]}
