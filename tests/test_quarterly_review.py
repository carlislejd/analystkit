"""The QR render copy preserves observations and enforces geometric rules."""
import pandas as pd
import plotly.graph_objects as go
import pytest

from analystkit import apply_chart_profile, apply_range_tick_marks
from analystkit.quarterly_review import enclosing_value_ticks, prepare_review_render


@pytest.mark.parametrize("lo,hi", [(0, 942), (-18.3, 53), (-1, 1), (3, 3), (0, 0)])
def test_nice_extrema_enclose_plotted_values(lo, hi):
    ticks = enclosing_value_ticks(lo, hi)
    assert 2 <= len(ticks) <= 5
    assert ticks[0] <= lo <= hi <= ticks[-1]


def test_quarter_area_closes_final_band_and_preserves_signed_stack_extents():
    fig = go.Figure([
        go.Scatter(x=["Q1'26", "Q2'26"], y=[5, 20], stackgroup="volume"),
        go.Scatter(x=["Q1'26", "Q2'26"], y=[2, 18], stackgroup="volume"),
    ])
    apply_chart_profile(fig, auto_colors=False)
    render, quarter = prepare_review_render(fig)
    assert list(fig.data[0].x) == ["Q1'26", "Q2'26"]
    assert list(fig.data[0].y) == [5, 20]
    assert list(render.data[0].x) == [0, 1, 2]
    assert list(render.data[0].y) == [5, 20, 20]
    assert render.data[0].line.shape == "hv"
    assert quarter[0] == [0, .5, 1]
    assert render.layout.yaxis.tickvals[0] == 0
    assert render.layout.yaxis.tickvals[-1] >= 38


def test_horizontal_bar_grid_preserves_the_explicit_bar_origin():
    fig = go.Figure(go.Bar(y=["A", "B"], x=[-2, 6], base=[-4, 15], orientation="h"))
    apply_chart_profile(fig, auto_colors=False)
    render, quarter = prepare_review_render(fig)
    assert quarter is None
    assert render.layout.xaxis.showgrid
    assert render.layout.xaxis.showline is False
    assert render.layout.yaxis.showgrid is False
    assert render.layout.xaxis.tickvals[0] <= -6
    assert render.layout.xaxis.tickvals[-1] >= 21


def test_quarter_axis_bookends_do_not_extend_observed_daily_series():
    fig = go.Figure(go.Scatter(x=["2026-01-15", "2026-05-28"], y=[1, 10], fill="tozeroy"))
    apply_range_tick_marks(fig, "2026-01-15", "2026-05-28", period="quarter")
    apply_chart_profile(fig)
    render, quarter = prepare_review_render(fig)
    assert [pd.Timestamp(x) for x in render.layout.xaxis.range] == [
        pd.Timestamp("2026-01-01"), pd.Timestamp("2026-07-01")
    ]
    assert quarter[1] == ["Q1'26", "Q2'26"]
    assert list(render.data[0].x) == ["2026-01-15", "2026-05-28"]


def test_implicit_financial_ticks_keep_the_authored_currency_and_units():
    fig = go.Figure(go.Bar(x=["A", "B"], y=[1e9, 2e9]))
    apply_chart_profile(fig)
    fig.update_yaxes(range=[0, 2.1e9], dtick=1e9, tickprefix="$", exponentformat="B")
    render, _ = prepare_review_render(fig)
    assert list(render.layout.yaxis.ticktext) == ["$0", "$1B", "$2B"]


def test_whole_period_area_preserves_missing_quarter():
    fig = go.Figure(go.Scatter(x=["Q1'26", "Q3'26"], y=[5, 20], fill="tozeroy"))
    apply_chart_profile(fig)
    render, quarter = prepare_review_render(fig)
    assert quarter[1] == ["Q1'26", "Q2'26", "Q3'26"]
    assert list(render.data[0].x) == [0, 1, 2, 3]
    assert list(render.data[0].y) == [5, None, 20, 20]
    assert render.data[0].connectgaps is False
