"""Synthetic vector correlation matrix using the report contract."""

import analystkit as ak
import plotly.graph_objects as go
from plotly.colors import sample_colorscale
from analystkit.layout import TRACE_LAYOUT


def make_figure(profile="report", start_date=None, end_date=None):
    labels = ["Bitcoin", "Gold", "U.S. Equities", "Bonds"]
    matrix = [[1, .18, .42, -.12], [.18, 1, .09, .20], [.42, .09, 1, -.26], [-.12, .20, -.26, 1]]
    # Empty text establishes category axes; vector rectangles draw the data cells.
    fig = go.Figure(go.Scatter(x=labels, y=labels, mode="text", text=[""] * len(labels)))
    for row, values in enumerate(matrix):
        for column, value in enumerate(values):
            color = sample_colorscale(ak.COLOR_SCALES["correlation"], [(value + 1) / 2])[0]
            fig.add_shape(type="rect", x0=column-.5, x1=column+.5, y0=row-.5, y1=row+.5,
                          line_width=TRACE_LAYOUT["marker_outline_width"], fillcolor=color,
                          opacity=ak.SERIES_OPACITY, layer="below")
    ak.apply_chart_profile(fig, profile=profile, size_preset="single-page", auto_colors=False)
    fig.update_xaxes(range=[-.5, len(labels)-.5])
    fig.update_yaxes(range=[len(labels)-.5, -.5], tickvals=labels, ticktext=labels)
    ak.attach_chart_metadata(fig, chart_id="reference.correlation_matrix", display_name="Synthetic Correlation Matrix",
                             requested_end_date="2026-06-30", actual_end_date="2026-06-30", data_as_of="2026-06-30",
                             source_labels=["Deterministic synthetic fixture"], units="correlation", audit_fingerprint="synthetic-v1")
    return fig


def build_figure(start_date=None, end_date=None):
    return make_figure("report", start_date, end_date)


def main(output_dir="outputs/production_contract"):
    return ak.export_chart_bundle(build_figure(), output_dir, "correlation_matrix", formats=("svg",))
