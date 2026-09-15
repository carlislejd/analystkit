import inspect
import json
from pathlib import Path

import analystkit as ak
import plotly.graph_objects as go
import pytest


def _figure():
    return go.Figure(go.Scatter(x=[1, 2], y=[2, 3], mode="lines", name="Series"))


def test_only_report_profile_is_public_and_old_profiles_fail_clearly():
    assert ak.CHART_PROFILES == ("report",)
    for retired in ("deck", "standalone"):
        with pytest.raises(ValueError, match="Unknown profile"):
            ak.apply_chart_profile(_figure(), retired)


def test_profile_and_metadata_preserve_caller_fields():
    fig = _figure()
    fig.update_layout(meta={"caller_fact": "kept"})
    ak.apply_chart_profile(fig, size_preset="performance")
    ak.attach_chart_metadata(fig, chart_id="test", source_labels=["fixture"])
    assert fig.layout.title.text is None
    assert fig.layout.meta["caller_fact"] == "kept"
    assert ak.get_chart_metadata(fig)["chart_id"] == "test"
    json.dumps(fig.layout.meta)


def test_default_profile_is_single_page_and_fixed_type():
    fig = ak.apply_chart_profile(_figure())
    assert ak.get_chart_metadata(fig)["design_size_preset"] == "single-page"
    assert (fig.layout.width, fig.layout.height) == (816, 320)
    assert fig.layout.font.family == ak.CHART_PLOTLY_FONT_FAMILY
    assert fig.layout.font.size == ak.pt_to_px(10)
    assert fig.layout.xaxis.tickfont.size == ak.pt_to_px(10)
    assert fig.layout.yaxis.tickfont.size == ak.pt_to_px(10)
    assert fig.layout.legend.font.size == ak.pt_to_px(10)


def test_validation_is_report_aware_and_supports_exceptions():
    fig = ak.apply_chart_profile(_figure())
    fig.update_layout(title="Not report-safe")
    result = ak.validate_chart(fig)
    assert not result["valid"]
    assert "report_title" in {item["code"] for item in result["errors"]}
    assert ak.validate_chart(fig, exceptions={"report_title", "design_override"})["valid"]


def test_time_series_requires_coverage_and_as_of():
    fig = ak.apply_chart_profile(_figure())
    ak.attach_chart_metadata(fig, time_series=True)
    codes = {item["code"] for item in ak.validate_chart(fig)["errors"]}
    assert {"missing_actual_coverage", "missing_data_as_of"} <= codes


def test_vector_bundle_manifest_has_hash_runtime_and_both_unit_systems(
    tmp_path: Path, monkeypatch
):
    calls = []

    def fake_export_chart(fig, filename, **kwargs):
        calls.append(kwargs)
        Path(filename).write_text("<svg/>", encoding="utf-8")
        return filename

    import analystkit.production as production

    monkeypatch.setattr(production, "export_chart", fake_export_chart)
    fig = ak.apply_chart_profile(_figure(), size_preset="performance")
    result = ak.export_chart_bundle(fig, tmp_path, "vector")
    manifest = json.loads(Path(result["manifest"]).read_text())
    artifact = manifest["artifacts"][0]

    assert calls == [{
        "format": "svg",
        "scale": ak.EXPORT_LAYOUT["vector_scale"],
        "enforce_design": False,
    }]
    assert artifact["format"] == "svg"
    assert artifact["width"] == 576
    assert artifact["height"] == 267
    assert artifact["width_pt"] == 432
    assert artifact["height_pt"] == 200
    assert len(artifact["sha256"]) == 64
    assert manifest["analystkit_version"] == ak.__version__


@pytest.mark.parametrize("format", ["png", "pdf", "html", "json"])
def test_direct_export_is_svg_only_even_without_design_enforcement(tmp_path, format):
    fig = ak.apply_chart_profile(_figure())
    with pytest.raises(ValueError, match=r"SVG(?:-| )only"):
        ak.export_chart(fig, str(tmp_path / "chart"), format=format, enforce_design=False)
    assert list(tmp_path.iterdir()) == []


def test_bundle_is_svg_only_and_rejects_noncanonical_scale(tmp_path):
    fig = ak.apply_chart_profile(_figure())
    with pytest.raises(ValueError, match=r"SVG(?:-| )only"):
        ak.export_chart_bundle(fig, tmp_path, "chart", formats=("svg", "png"))
    with pytest.raises(ValueError, match="canonical vector scale"):
        ak.export_chart_bundle(fig, tmp_path, "chart", scale=2)


@pytest.mark.parametrize(
    ("mutation", "error_code"),
    [
        (lambda fig: fig.update_layout(title="Injected title"), "report_title"),
        (lambda fig: fig.add_annotation(name="source_note", text="Source: fixture"), "report_source"),
        (lambda fig: fig.update_layout(showlegend=True), "report_legend"),
        (lambda fig: fig.update_xaxes(title="Period"), "report_axis_title"),
    ],
)
def test_report_furniture_injected_after_theme_blocks_bundle(
    tmp_path, monkeypatch, mutation, error_code
):
    export_called = False

    def fake_export_chart(*args, **kwargs):
        nonlocal export_called
        export_called = True

    import analystkit.production as production

    monkeypatch.setattr(production, "export_chart", fake_export_chart)
    fig = ak.apply_chart_profile(_figure())
    mutation(fig)
    result = ak.validate_chart(fig)
    assert error_code in {item["code"] for item in result["errors"]}
    with pytest.raises(ValueError, match="export was blocked"):
        ak.export_chart_bundle(fig, tmp_path, "invalid-report")
    assert export_called is False


def test_direct_export_blocks_unthemed_and_dimension_overrides(tmp_path):
    with pytest.raises(ValueError, match="governed report"):
        ak.export_chart(_figure(), str(tmp_path / "unthemed"))
    with pytest.raises(ValueError, match="governed report"):
        ak.export_chart(
            _figure(),
            str(tmp_path / "unthemed-bypass"),
            enforce_design=False,
        )

    fig = ak.apply_chart_profile(_figure(), size_preset="performance")
    with pytest.raises(ValueError, match="export width"):
        ak.export_chart(fig, str(tmp_path / "wrong-size"), width=816)
    with pytest.raises(ValueError, match="export width"):
        ak.export_chart(
            fig,
            str(tmp_path / "still-wrong-size"),
            width=816,
            enforce_design=False,
        )
    assert list(tmp_path.iterdir()) == []


def test_export_preserves_svg_content_validation_errors(tmp_path, monkeypatch):
    import analystkit._kaleido as kaleido_adapter

    def reject_raster(*args, **kwargs):
        raise ValueError("SVG contains a nested raster image")

    monkeypatch.setattr(kaleido_adapter, "write_static_image", reject_raster)
    fig = ak.apply_chart_profile(_figure())
    with pytest.raises(ValueError, match="nested raster image"):
        ak.export_chart(fig, str(tmp_path / "invalid"))


def test_design_validator_catches_axis_and_font_overrides():
    fig = ak.apply_chart_profile(_figure())
    fig.update_xaxes(ticklen=1, tickfont=dict(size=9))
    fig.update_yaxes(ticklabelstandoff=1)
    messages = ak.validate_design(fig)
    assert any("layout.xaxis.ticklen" in message for message in messages)
    assert any("layout.xaxis.tickfont.size" in message for message in messages)
    assert any("layout.yaxis.ticklabelstandoff" in message for message in messages)


def test_save_chart_has_no_legacy_export_flags():
    parameters = inspect.signature(ak.save_chart).parameters
    assert set(parameters) == {"fig", "title", "output_dir", "size_preset", "enforce_design"}


def test_build_function_convention():
    def build_figure(start_date=None, end_date=None):
        return _figure()

    assert ak.validate_build_function(build_figure)["valid"]

    def wrong_build(start_date, end_date=None):
        return _figure()

    assert not ak.validate_build_function(wrong_build)["valid"]


def test_report_document_key_matches_hidden_series_and_actual_colors():
    fig = go.Figure([
        go.Scatter(x=[1, 2], y=[2, 3], name="Primary", stackgroup="total", mode="lines", showlegend=False),
        go.Scatter(x=[1, 2], y=[1, 2], name="Bitwise 10", stackgroup="total", mode="lines", showlegend=False),
    ])
    ak.apply_chart_profile(fig)
    key = ak.get_chart_metadata(fig)["legend_key"]
    assert [row["name"] for row in key] == ["Primary", "Bitwise 10"]
    assert [row["color"] for row in key] == ak.colors_for_series(["Primary", "Bitwise 10"])
    assert not ak.validate_design(fig)
