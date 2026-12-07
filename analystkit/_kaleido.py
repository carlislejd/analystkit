"""Kaleido integration for AnalystKit's bundled Plotly font assets."""

from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from pathlib import Path
import re
from typing import Optional

from .typography import (
    CAP_HEIGHT_EM,
    compute_font_sizes,
    CHART_FONT_WEIGHT,
    LABEL_GAP_PT,
    PLOTLY_FONT_FAMILIES,
    MONO_FEATURE_SETTINGS,
    PLOTLY_FONT_FILES,
    embed_svg_font,
    pt_to_px,
    px_to_pt,
)


FONT_DIR = Path(__file__).resolve().parent / "fonts"
_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
_AXIS_LINE = re.compile(rf"M\s*({_NUMBER})\s*,\s*({_NUMBER})\s*H")
_TRANSLATE = re.compile(rf"translate\(\s*({_NUMBER})(?:[ ,]+({_NUMBER}))?\s*\)")


@lru_cache(maxsize=1)
def _plotly_font_css() -> str:
    role = "mono"
    family = PLOTLY_FONT_FAMILIES[role]
    font_path = FONT_DIR / PLOTLY_FONT_FILES[role]
    encoded = base64.b64encode(font_path.read_bytes()).decode("ascii")
    return (
        "@font-face {"
        f"font-family: '{family}';"
        f"src: url(data:font/ttf;base64,{encoded}) format('truetype');"
        "font-style: normal;"
        f"font-weight: {CHART_FONT_WEIGHT};"
        "font-display: block;"
        "}"
    )


def _page_generator(kaleido):
    """Return a Kaleido page that carries the chart font into Plotly images."""
    page = kaleido.PageGenerator()
    css = _plotly_font_css()
    preload_spans = "".join(
        (
            f'<span aria-hidden="true" style="position:absolute;left:-9999px;'
            f"font-family:'{escape(family, quote=True)}'\">0010</span>"
        )
        for family in (PLOTLY_FONT_FAMILIES["mono"],)
    )
    page.header = page.header.replace(
        '<style id="head-style"></style>',
        f'<style id="head-style">{css} text,tspan{{font-feature-settings:{MONO_FEATURE_SETTINGS};}}</style>',
    )
    page.footer = page.footer.replace(
        '<img id="kaleido-image" />',
        preload_spans + '<img id="kaleido-image" />',
    )
    page.footer = page.footer.replace(
        "        <script src=",
        f"        <script>{_plotly_to_image_patch()}</script>\n        <script src=",
        1,
    )
    return page


@lru_cache(maxsize=1)
def _plotly_to_image_patch() -> str:
    """Wait for bundled Mono Book before Plotly measures and serializes text."""
    family = PLOTLY_FONT_FAMILIES["mono"]
    return f"""
(function () {{
  const originalToImage = Plotly.toImage.bind(Plotly);
  const analystFontReady = document.fonts.load('16px "{family}"', '0010')
    .then(function (fonts) {{
      if (!fonts.length) {{
        throw new Error('AnalystKit Plotly font failed to load: {family}');
      }}
    }});

  Plotly.toImage = function (figure, opts) {{
    return analystFontReady.then(function () {{
      return originalToImage(figure, opts);
    }});
  }};
}})();
"""


def _embed_font_in_svg(
    path: Path,
    *,
    physical_width_pt: Optional[float] = None,
    physical_height_pt: Optional[float] = None,
) -> None:
    """Embed Mono Book and set physical dimensions without changing the viewBox."""
    import xml.etree.ElementTree as ET

    svg = path.read_text(encoding="utf-8")
    svg = embed_svg_font(svg, font_path=FONT_DIR / PLOTLY_FONT_FILES["mono"])
    root = ET.fromstring(svg)
    if any(str(node.tag).endswith("}image") or node.tag == "image" for node in root.iter()):
        raise ValueError(
            "Report SVG export contains a raster <image>; use vector Plotly traces only."
        )
    _normalize_plotly_axis_labels(root)
    if physical_width_pt is not None:
        root.set("width", f"{physical_width_pt:g}pt")
    if physical_height_pt is not None:
        root.set("height", f"{physical_height_pt:g}pt")
    path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")


def _normalize_plotly_axis_labels(root) -> None:
    """Apply exact visual axis gaps after Plotly has generated its SVG."""
    axis_left = axis_y = None
    for node in root.iter():
        classes = set(node.get("class", "").split())
        if "xlines-above" not in classes:
            continue
        match = _AXIS_LINE.search(node.get("d", ""))
        if match:
            axis_left, axis_y = (float(match.group(1)), float(match.group(2)))
            break
    if axis_left is None or axis_y is None:
        # Horizontal bar charts omit the bottom line. Recover the same label
        # geometry from the plot clip without adding a visible horizontal rule.
        view = root.find(".//{*}g[@class='overplot']/{*}g")
        translate = _TRANSLATE.search(view.get("transform", "")) if view is not None else None
        clip = view.get("clip-path", "")[5:-1] if view is not None else ""
        bounds = root.find(f".//{{*}}clipPath[@id='{clip}']/{{*}}rect") if clip else None
        if not translate or bounds is None:
            return
        axis_left = float(translate[1])
        axis_y = float(translate[2] or 0) + float(bounds.get("height"))


    width, height = map(float, root.get("viewBox").split()[2:])
    font_px = compute_font_sizes(width, height)["axis"]
    x_baseline = axis_y + pt_to_px(LABEL_GAP_PT) + CAP_HEIGHT_EM * font_px
    y_right = axis_left - pt_to_px(LABEL_GAP_PT)
    for group in root.iter():
        classes = set(group.get("class", "").split())
        if not ({"xtick", "ytick"} & classes):
            continue
        for text in group:
            if not str(text.tag).endswith("}text") and text.tag != "text":
                continue
            match = _TRANSLATE.search(text.get("transform", ""))
            translate_x = float(match.group(1)) if match else 0.0
            translate_y = float(match.group(2) or 0) if match else 0.0
            if "xtick" in classes:
                text.set("text-anchor", "middle")
                text.set("y", f"{x_baseline - translate_y:.12g}")
            if "ytick" in classes:
                text.set("text-anchor", "end")
                text.set("x", f"{y_right - translate_x:.12g}")


def write_static_image(
    fig,
    filename: str,
    *,
    format: str,
    width: int,
    height: int,
    scale: int,
    physical_width_pt: Optional[float] = None,
    physical_height_pt: Optional[float] = None,
) -> None:
    """Write a static Plotly image with AnalystKit's bundled font context."""
    import kaleido

    kaleido.write_fig_sync(
        fig,
        path=filename,
        opts={
            "format": format,
            "width": width,
            "height": height,
            "scale": scale,
        },
        kopts={"page_generator": _page_generator(kaleido)},
    )
    if format == "svg":
        _embed_font_in_svg(
            Path(filename),
            physical_width_pt=(px_to_pt(width) if physical_width_pt is None else physical_width_pt),
            physical_height_pt=(px_to_pt(height) if physical_height_pt is None else physical_height_pt),
        )
