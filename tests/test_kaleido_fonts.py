from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

import analystkit as ak
from analystkit import PLOTLY_FONT_FAMILIES, PLOTLY_FONT_FILES
from analystkit._kaleido import _page_generator, write_static_image


PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "analystkit"


def test_mono_book_maps_zero_to_the_house_blank_zero_glyph():
    hb_shape = shutil.which("hb-shape")
    if hb_shape is None:
        pytest.skip("hb-shape is only required for the binary font audit")

    font_path = PACKAGE_ROOT / "fonts" / PLOTLY_FONT_FILES["mono"]
    result = subprocess.run(
        [hb_shape, str(font_path), "0"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "[zero.zero=0+600]"


def test_kaleido_page_embeds_and_waits_for_the_plotly_font():
    class PageGenerator:
        header = '<style id="head-style"></style>'
        footer = (
            '        <script src="scope.js"></script>'
            '<body><img id="kaleido-image" /></body>'
        )

    page = _page_generator(SimpleNamespace(PageGenerator=PageGenerator))

    assert "data:font/ttf;base64," in page.header
    assert PLOTLY_FONT_FAMILIES["mono"] in page.header
    assert page.header.count("@font-face") == 1
    assert "document.fonts.load" in page.footer
    assert "Plotly.toImage" in page.footer
    assert page.footer.index("Plotly.toImage") < page.footer.index("scope.js")


def test_svg_export_contains_one_portable_font_and_physical_dimensions(tmp_path, monkeypatch):
    captured = {}

    class PageGenerator:
        header = '<style id="head-style"></style>'
        footer = (
            '        <script src="scope.js"></script>'
            '<body><img id="kaleido-image" /></body>'
        )

    def write_fig_sync(fig, path, opts, kopts):
        captured["opts"] = opts
        captured["page"] = kopts["page_generator"]
        Path(path).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="576" height="267" '
            'viewBox="0 0 576 267">'
            '<path class="xlines-above crisp" d="M 30,200 H 576"/>'
            '<g class="xtick"><text transform="translate(100,0)">Q1</text></g>'
            '<g class="ytick"><text transform="translate(0,50)">10</text></g>'
            '</svg>',
            encoding="utf-8",
        )

    fake_kaleido = SimpleNamespace(
        PageGenerator=PageGenerator,
        write_fig_sync=write_fig_sync,
    )
    monkeypatch.setitem(sys.modules, "kaleido", fake_kaleido)
    output = tmp_path / "chart.svg"

    write_static_image(
        object(),
        str(output),
        format="svg",
        width=576,
        height=267,
        scale=1,
        physical_width_pt=432,
        physical_height_pt=200,
    )

    svg = output.read_text(encoding="utf-8")
    assert captured["opts"] == {
        "format": "svg",
        "width": 576,
        "height": 267,
        "scale": 1,
    }
    assert svg.count("@font-face") == 1
    assert PLOTLY_FONT_FAMILIES["mono"] in svg
    assert 'width="432pt"' in svg
    assert 'height="200pt"' in svg
    assert 'viewBox="0 0 576 267"' in svg
    root = ET.fromstring(svg)
    namespace = {"s": "http://www.w3.org/2000/svg"}
    x_label = root.find('.//s:g[@class="xtick"]/s:text', namespace)
    y_label = root.find('.//s:g[@class="ytick"]/s:text', namespace)
    assert x_label.get("text-anchor") == "middle"
    assert float(x_label.get("y")) == pytest.approx(200 + ak.pt_to_px(6.12) + 0.715 * ak.pt_to_px(6))
    assert y_label.get("text-anchor") == "end"
    assert float(y_label.get("x")) == pytest.approx(30 - ak.pt_to_px(6.12))
    for label in (x_label, y_label):
        assert label.get("font-feature-settings") == '"ss03" 1, "zero" 0'
