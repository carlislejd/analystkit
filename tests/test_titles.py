import analystkit as ak
import pandas as pd
import plotly.graph_objects as go
import pytest


def _line_figure():
    return go.Figure(go.Scatter(x=[1, 2], y=[1, 2], name="Series"))


@pytest.mark.parametrize("size_preset", tuple(ak.REPORT_SIZE_PRESETS))
def test_theme_removes_embedded_title_and_legend_for_every_report_size(size_preset):
    fig = _line_figure()
    fig.update_layout(title="Report furniture belongs in the document")
    ak.apply_theme(fig, size_preset=size_preset)

    size = ak.REPORT_SIZE_PRESETS_PX[size_preset]
    assert (fig.layout.width, fig.layout.height) == (size["width"], size["height"])
    assert ak.get_chart_title_text(fig) == ""
    assert fig.layout.showlegend is False
    assert ak.get_chart_metadata(fig)["profile"] == "report"


def test_create_chart_removes_plotly_express_title():
    frame = pd.DataFrame({"x": [1, 2], "y": [2, 3]})
    fig = ak.create_chart(
        frame,
        chart_type="line",
        x="x",
        y="y",
        size_preset="performance",
        title="PX title",
    )
    assert ak.get_chart_title_text(fig) == ""


def test_late_title_is_a_report_validation_error():
    fig = ak.apply_chart_profile(_line_figure())
    ak.set_chart_title(fig, "Late title")
    result = ak.validate_chart(fig)
    assert not result["valid"]
    assert any(error["code"] == "report_title" for error in result["errors"])


def test_title_gap_cannot_be_negative():
    fig = ak.apply_theme(_line_figure())
    with pytest.raises(ValueError, match="non-negative"):
        ak.set_chart_title(fig, "Title", gap_px=-1)
