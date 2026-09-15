"""Bitwise ad hoc report building utilities.

The report layer is intentionally small: callers own the analysis and pass
already-prepared text, metrics, tables, SVG snippets, screenshots, or chart
exports into a canonical Bitwise HTML-to-PDF shell.
"""

from __future__ import annotations

import html
import math
import subprocess
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .colors import (
    REPORT_COLORS,
    REPORT_STYLE_COLORS,
    SERIES_OPACITY,
    colors_for,
)
from .layout import DRAW_LEGEND, REPORT_CTX, REPORT_LAYOUT, period_band_positions
from .typography import (
    CHART_FONT_FAMILY,
    compute_font_size_pt,
    CHART_FONT_WEIGHT,
    CAP_HEIGHT_EM,
    FONT_FAMILIES,
    FONT_FALLBACKS,
    FONT_FILES,
    FONT_FORMATS,
    FONT_WEIGHTS,
    REPORT_CHART_TYPE,
    REPORT_TYPE_STYLES,
    baseline_offset,
    embed_svg_font,
    feature_settings_for,
    ink_above_centre,
    pt_to_px,
    px_to_pt,
    resolve_family,
    svg_text_anchor,
)


PACKAGE_ROOT = Path(__file__).resolve().parent
FONT_DIR = PACKAGE_ROOT / "fonts"


def _as_file_uri(path: Path) -> str:
    return path.resolve().as_uri()


def _escape(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _attrs(attrs: Mapping[str, Any]) -> str:
    pairs = []
    for key, value in attrs.items():
        if value is None or value is False:
            continue
        if value is True:
            pairs.append(key)
        else:
            pairs.append(f'{key}="{_escape(value)}"')
    return (" " + " ".join(pairs)) if pairs else ""


def _font_style(family: str, size_pt: float) -> str:
    """Inline CSS for a resolved family, including its OpenType features."""
    settings = feature_settings_for(family).replace('"', "'")
    feature = f";font-feature-settings:{settings}" if settings else ""
    return (
        f"font-family:{family};font-size:{size_pt}pt;"
        f"font-weight:{CHART_FONT_WEIGHT}{feature}"
    )


def _svg_open(width: int, height: int, title: str) -> str:
    """Open a report-native vector chart under the external-legend contract."""
    if DRAW_LEGEND:
        raise ValueError("Report-native SVG helpers require an external document legend.")
    aria = f' aria-label="{_escape(title)}"' if title else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{px_to_pt(width):g}pt" '
        f'height="{px_to_pt(height):g}pt" viewBox="0 0 {width:g} {height:g}" role="img"{aria}>'
    )


def _finish_svg(pieces: Sequence[str]) -> str:
    """Close a native chart and embed the complete editable Mono Book face."""
    pieces.append("</svg>")
    return embed_svg_font("".join(pieces), font_path=FONT_DIR / "PPNeueMontrealMono-Book.ttf")


@dataclass
class ReportMetric:
    """A compact KPI card for executive-readout pages."""

    label: str
    value: Any
    note: str = ""
    tone: str = "default"

    def render(self) -> str:
        tone_class = "" if self.tone == "default" else f" metric-card--{_escape(self.tone)}"
        note = f'<div class="metric-note">{_escape(self.note)}</div>' if self.note else ""
        return (
            f'<div class="metric-card{tone_class}">'
            f'<div class="metric-label">{_escape(self.label)}</div>'
            f'<div class="metric-value">{_escape(self.value)}</div>'
            f"{note}</div>"
        )


@dataclass
class ReportMetaItem:
    """A cover-page metadata tile."""

    label: str
    value: Any

    def render(self) -> str:
        return f"<div><span>{_escape(self.label)}</span><strong>{_escape(self.value)}</strong></div>"


@dataclass
class ReportPage:
    """One letter-sized report page.

    Set ``cover=True`` for the dark Bitwise cover page. For interior pages,
    ``content`` should contain trusted component HTML produced by the helpers
    in this module or by the caller.
    """

    title: str
    content: str = ""
    kicker: str = ""
    intro: str = ""
    cover: bool = False
    subtitle: str = ""
    eyebrow: str = ""
    meta: Sequence[ReportMetaItem] = field(default_factory=list)
    note: str = ""
    page_number: Optional[int] = None
    footer_label: str = ""
    extra_class: str = ""

    def render(self, document_title: str) -> str:
        if self.cover:
            meta = "".join(item.render() for item in self.meta)
            note = f'<p class="cover-note">{_escape(self.note)}</p>' if self.note else ""
            subtitle = f'<p class="cover-subtitle">{_escape(self.subtitle)}</p>' if self.subtitle else ""
            eyebrow = f'<div class="eyebrow">{_escape(self.eyebrow)}</div>' if self.eyebrow else ""
            return f"""
            <section class="page cover {self.extra_class}">
              <div class="brand">bitwise.</div>
              <div class="cover-main">
                {eyebrow}
                <h1>{_escape(self.title)}</h1>
                {subtitle}
              </div>
              <div class="cover-meta">{meta}</div>
              {note}
            </section>
            """

        intro = f'<p class="section-intro">{_escape(self.intro)}</p>' if self.intro else ""
        footer_label = self.footer_label or document_title
        footer = ""
        if self.page_number is not None:
            footer = (
                f'<div class="footer"><span>{_escape(footer_label)}</span>'
                f"<span>{_escape(self.page_number)}</span></div>"
            )
        kicker = self.kicker or document_title
        return f"""
        <section class="page {self.extra_class}">
          <header class="page-header">
            <div class="brand">bitwise.</div>
            <div class="page-kicker">{_escape(kicker)}</div>
          </header>
          <h2 class="section-title">{_escape(self.title)}</h2>
          {intro}
          {self.content}
          {footer}
        </section>
        """


@dataclass
class ReportDocument:
    """A complete Bitwise report ready for HTML and optional PDF export."""

    title: str
    pages: Sequence[ReportPage]
    report_date: str = field(default_factory=lambda: f"{date.today():%B} {date.today().day}, {date.today():%Y}")
    css_overrides: str = ""

    def render_html(self) -> str:
        css = report_css() + "\n" + self.css_overrides
        pages = "\n".join(page.render(self.title) for page in self.pages)
        return (
            "<!doctype html>\n"
            '<html lang="en">\n'
            "<head>\n"
            '<meta charset="utf-8">\n'
            f"<title>{_escape(self.title)}</title>\n"
            f"<style>{css}</style>\n"
            "</head>\n"
            f"<body>{pages}</body>\n"
            "</html>\n"
        )

    def save_html(self, path: Union[str, Path]) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(self.render_html(), encoding="utf-8")
        return output

    def export_pdf(self, path: Union[str, Path], html_path: Optional[Union[str, Path]] = None) -> Path:
        if html_path is None:
            html_path = Path(path).with_suffix(".html")
        html_file = self.save_html(html_path)
        return export_report_pdf(html_file, path)


def report_css() -> str:
    """Return the canonical Bitwise report stylesheet."""

    font_book = _as_file_uri(FONT_DIR / FONT_FILES["book"])
    font_mono = _as_file_uri(FONT_DIR / FONT_FILES["mono"])
    font_items = _as_file_uri(FONT_DIR / FONT_FILES["title"])
    font_book_family = FONT_FAMILIES["sans"]
    font_mono_family = FONT_FAMILIES["mono"]
    font_items_family = FONT_FAMILIES["title"]
    mono_features = feature_settings_for(font_mono_family)
    c = REPORT_STYLE_COLORS
    t = REPORT_TYPE_STYLES
    l = REPORT_LAYOUT
    regular_weight = FONT_WEIGHTS["regular"]
    return f"""
    @font-face {{ font-family: '{font_book_family}'; src: url('{font_book}') format('{FONT_FORMATS['book']}'); font-weight: {regular_weight}; }}
    @font-face {{ font-family: '{font_mono_family}'; src: url('{font_mono}') format('{FONT_FORMATS['mono']}'); font-weight: {regular_weight}; }}
    @font-face {{ font-family: '{font_items_family}'; src: url('{font_items}') format('{FONT_FORMATS['title']}'); font-weight: {regular_weight}; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: {c['page']};
      color: {c['ink']};
      font-family: '{font_book_family}', {FONT_FALLBACKS['sans']};
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    @page {{ size: {l['page']['format']}; margin: 0; }}
    .page {{
      width: {l['page']['width']};
      height: {l['page']['height']};
      padding: {l['page']['padding']};
      background: {c['paper']};
      position: relative;
      overflow: hidden;
      break-after: page;
    }}
    .page:last-child {{ break-after: auto; }}
    .cover {{
      background: {c['navy']};
      color: {c['paper']};
      display: flex;
      flex-direction: column;
      padding: {l['cover']['padding']};
    }}
    .brand {{
      font-family: '{font_items_family}', {FONT_FALLBACKS['title']};
      font-size: {t['brand']['size']}px;
      color: inherit;
      letter-spacing: {t['brand']['letter_spacing']}px;
    }}
    .cover-main {{ margin-top: {l['cover_main']['margin_top']}; max-width: {l['cover_main']['max_width']}; }}
    .eyebrow, .page-kicker, .metric-label, th {{
      font-family: '{font_mono_family}', {FONT_FALLBACKS['mono']};
      font-feature-settings: {mono_features};
      text-transform: uppercase;
      letter-spacing: {t['eyebrow']['letter_spacing']}px;
    }}
    .eyebrow {{ font-size: {t['eyebrow']['size']}px; color: {c['teal_soft']}; margin-bottom: {l['eyebrow']['margin_bottom']}px; }}
    h1, h2, h3 {{ margin: 0; font-weight: {regular_weight}; color: inherit; }}
    h1 {{ font-family: '{font_items_family}', {FONT_FALLBACKS['title']}; font-size: {t['cover_title']['size']}px; line-height: {t['cover_title']['line_height']}; }}
    .cover-subtitle {{ margin-top: {l['cover_subtitle']['margin_top']}px; font-size: {t['cover_subtitle']['size']}px; line-height: {t['cover_subtitle']['line_height']}; color: {c['cover_subtitle']}; max-width: {l['cover_subtitle']['max_width']}; }}
    .cover-meta {{ margin-top: auto; display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1px solid {c['cover_rule']}; border-bottom: 1px solid {c['cover_rule']}; }}
    .cover-meta div {{ padding: {l['cover_meta_cell']['padding']}; border-right: 1px solid {c['cover_divider']}; min-height: {l['cover_meta_cell']['min_height']}px; }}
    .cover-meta div:last-child {{ border-right: 0; }}
    .cover-meta span {{ display: block; font-family: '{font_mono_family}', {FONT_FALLBACKS['mono']}; font-feature-settings: {mono_features}; font-size: {t['cover_meta_label']['size']}px; letter-spacing: {t['cover_meta_label']['letter_spacing']}px; text-transform: uppercase; color: {c['cover_meta_label']}; margin-bottom: {l['cover_meta_label']['margin_bottom']}px; }}
    .cover-meta strong {{ font-size: {t['cover_meta_value']['size']}px; font-weight: {regular_weight}; color: {c['cover_meta_value']}; }}
    .cover-note {{ color: {c['cover_note']}; font-size: {t['cover_note']['size']}px; line-height: {t['cover_note']['line_height']}; margin-top: {l['cover_note']['margin_top']}px; max-width: {l['cover_note']['max_width']}; }}
    .page-header {{ display: flex; align-items: baseline; justify-content: space-between; border-bottom: 1px solid {c['rule']}; padding-bottom: {l['page_header']['padding_bottom']}px; margin-bottom: {l['page_header']['margin_bottom']}px; }}
    .page-kicker {{ font-size: {t['page_kicker']['size']}px; color: {c['muted']}; }}
    .section-title {{ font-family: '{font_items_family}', {FONT_FALLBACKS['title']}; font-size: {t['section_title']['size']}px; color: {c['ink']}; line-height: {t['section_title']['line_height']}; margin-bottom: {l['section_title']['margin_bottom']}px; }}
    .section-intro {{ font-size: {t['section_intro']['size']}px; line-height: {t['section_intro']['line_height']}; color: {c['ink']}; max-width: {l['section_intro']['max_width']}; margin: 0 0 {l['section_intro']['margin_bottom']}px; }}
    .metric-grid {{ display: grid; grid-template-columns: repeat({l['metric_grid']['columns']}, 1fr); gap: {l['metric_grid']['gap']}px; margin: {l['metric_grid']['margin']}; }}
    .metric-card, .panel, .chart-panel, .image-panel {{ border: {l['surface']['border_width']}px solid {c['rule']}; border-radius: {l['surface']['border_radius']}px; background: {c['paper']}; }}
    .metric-card {{ padding: {l['metric_card']['padding']}; min-height: {l['metric_card']['min_height']}px; }}
    .metric-label {{ font-size: {t['metric_label']['size']}px; color: {c['muted']}; margin-bottom: {l['metric_label']['margin_bottom']}px; }}
    .metric-value {{ font-size: {t['metric_value']['size']}px; color: {c['teal']}; line-height: {t['metric_value']['line_height']}; }}
    .metric-card--positive .metric-value {{ color: {c['positive']}; }}
    .metric-card--negative .metric-value {{ color: {c['negative']}; }}
    .metric-note {{ margin-top: {l['metric_note']['margin_top']}px; color: {c['muted']}; font-size: {t['metric_note']['size']}px; line-height: {t['metric_note']['line_height']}; }}
    .panel {{ padding: {l['panel']['padding']}; margin-top: {l['panel']['margin_top']}px; }}
    .panel h3 {{ font-family: '{font_mono_family}', {FONT_FALLBACKS['mono']}; font-feature-settings: {mono_features}; font-size: {t['panel_title']['size']}px; letter-spacing: {t['panel_title']['letter_spacing']}px; text-transform: uppercase; color: {c['teal']}; margin-bottom: {l['panel_title']['margin_bottom']}px; }}
    .panel p, li {{ font-size: {t['body']['size']}px; line-height: {t['body']['line_height']}; color: {c['ink']}; }}
    ul {{ margin: 0; padding-left: {l['list']['padding_left']}px; }}
    li + li {{ margin-top: {l['list']['item_gap']}px; }}
    .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: {l['two_column']['gap']}px; margin-top: {l['two_column']['margin_top']}px; }}
    .chart-panel {{ padding: {l['chart_panel']['padding']}; min-height: {l['chart_panel']['min_height']}; overflow: hidden; }}
    .chart-panel.compact {{ min-height: {l['chart_panel_compact']['min_height']}; }}
    .chart-panel.tall {{ min-height: {l['chart_panel_tall']['min_height']}; }}
    .image-panel {{ overflow: hidden; display: flex; align-items: center; justify-content: center; background: {c['image_panel']}; }}
    .image-panel img {{ width: 100%; height: 100%; object-fit: cover; object-position: top left; display: block; }}
    svg {{ width: 100%; height: 100%; display: block; }}
    .chart-title {{ font-family: '{font_book_family}', {FONT_FALLBACKS['sans']}; font-size: {REPORT_CHART_TYPE['chart_title']['size']}pt; font-weight: {REPORT_CHART_TYPE['chart_title']['weight']}; fill: {c['teal']}; text-transform: uppercase; letter-spacing: {REPORT_CHART_TYPE['chart_title']['letter_spacing']}px; }}
    .axis {{ font-size: {REPORT_CHART_TYPE['axis']['size']}pt; fill: {c['muted']}; }}
    .label {{ font-family: '{font_mono_family}', {FONT_FALLBACKS['mono']}; font-feature-settings: {mono_features}; font-size: {REPORT_CHART_TYPE['data_label']['size']}pt; font-weight: {REPORT_CHART_TYPE['data_label']['weight']}; fill: {c['ink']}; }}
    .legend {{ font-size: {REPORT_CHART_TYPE['legend']['size']}pt; font-weight: {REPORT_CHART_TYPE['legend']['weight']}; fill: {c['muted']}; }}
    table {{ width: 100%; border-collapse: collapse; font-size: {t['table']['size']}px; }}
    th {{ background: {c['soft']}; color: {c['teal']}; font-size: {t['table_header']['size']}px; text-align: left; padding: {l['table_cell']['padding']}px; border-top: 1px solid {c['rule']}; border-bottom: 1px solid {c['rule']}; }}
    td {{ padding: {l['table_cell']['padding']}px; border-bottom: 1px solid {c['rule']}; vertical-align: top; line-height: {t['table_cell']['line_height']}; }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .method-note {{ border-left: {l['method_note']['border_width']}px solid {c['green']}; background: {c['soft']}; padding: {l['method_note']['padding']}; margin-top: {l['method_note']['margin_top']}px; font-size: {t['method_note']['size']}px; line-height: {t['method_note']['line_height']}; }}
    .footer {{ position: absolute; bottom: {l['footer']['bottom']}; left: {l['footer']['left']}; right: {l['footer']['right']}; display: flex; justify-content: space-between; font-family: '{font_mono_family}', {FONT_FALLBACKS['mono']}; font-feature-settings: {mono_features}; color: {c['footer']}; font-size: {t['footer']['size']}px; letter-spacing: {t['footer']['letter_spacing']}px; border-top: 1px solid {c['rule']}; padding-top: {l['footer']['padding_top']}px; text-transform: uppercase; }}
    """


def metric_grid(metrics: Sequence[Union[ReportMetric, Mapping[str, Any]]]) -> str:
    """Render a three-column metric grid."""

    rendered = []
    for metric in metrics:
        if isinstance(metric, ReportMetric):
            rendered.append(metric.render())
        else:
            rendered.append(ReportMetric(**metric).render())
    return f'<div class="metric-grid">{"".join(rendered)}</div>'


def panel(title: str, body: str, *, trusted_html: bool = False, class_name: str = "") -> str:
    """Render a bordered report panel."""

    content = body if trusted_html else f"<p>{_escape(body)}</p>"
    classes = "panel" + (f" {class_name}" if class_name else "")
    return f'<div class="{classes}"><h3>{_escape(title)}</h3>{content}</div>'


def bullet_list(items: Iterable[Any]) -> str:
    """Render a report-ready unordered list."""

    return "<ul>" + "".join(f"<li>{_escape(item)}</li>" for item in items) + "</ul>"


def html_table(
    rows: Sequence[Union[Mapping[str, Any], Sequence[Any]]],
    columns: Optional[Sequence[str]] = None,
    *,
    numeric_columns: Sequence[str] = (),
) -> str:
    """Render a compact Bitwise table.

    ``rows`` can be dictionaries or sequences. When dictionaries are supplied
    and ``columns`` is omitted, the first row's key order is used.
    """

    if not rows:
        return "<table><tbody></tbody></table>"

    first = rows[0]
    if columns is None:
        if isinstance(first, Mapping):
            columns = list(first.keys())
        else:
            columns = [str(i + 1) for i in range(len(first))]

    numeric = set(numeric_columns)
    header = "".join(
        f'<th class="{"num" if column in numeric else ""}">{_escape(column)}</th>'
        for column in columns
    )
    body_rows = []
    for row in rows:
        cells = []
        for idx, column in enumerate(columns):
            value = row.get(column, "") if isinstance(row, Mapping) else row[idx]
            cls = ' class="num"' if column in numeric else ""
            cells.append(f"<td{cls}>{_escape(value)}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")

    return f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def chart_panel(svg_or_html: str, *, compact: bool = False, tall: bool = False, class_name: str = "") -> str:
    """Wrap trusted SVG chart markup in the standard report chart panel."""

    if not str(svg_or_html).lstrip().startswith("<svg"):
        raise ValueError("Report chart panels require inline SVG markup.")

    classes = ["chart-panel"]
    if compact:
        classes.append("compact")
    if tall:
        classes.append("tall")
    if class_name:
        classes.append(class_name)
    return f'<div class="{" ".join(classes)}">{svg_or_html}</div>'


def image_panel(path: Union[str, Path], *, alt: str = "", height: Optional[str] = None) -> str:
    """Render a local image inside a report panel."""

    if height is None:
        height = REPORT_LAYOUT["image_panel"]["default_height"]
    uri = _as_file_uri(Path(path))
    return (
        f'<div class="image-panel" style="height:{_escape(height)}">'
        f'<img src="{uri}" alt="{_escape(alt)}"></div>'
    )


def nice_axis(max_value: float, steps: Optional[int] = None) -> Tuple[float, List[float]]:
    """Return a clean y-axis top and tick list for SVG helpers."""

    if steps is None:
        steps = REPORT_LAYOUT["line_chart_svg"]["axis_steps"]
    if max_value <= 0:
        return 1.0, [0.0, 1.0]
    raw = max_value / steps
    magnitude = 10 ** math.floor(math.log10(raw))
    step = math.ceil(raw / magnitude) * magnitude
    top = float(step * steps)
    return top, [float(step * i) for i in range(steps + 1)]


def line_chart_svg(
    rows: Sequence[Mapping[str, Any]],
    *,
    x: str,
    y: str,
    title: str = "",
    width: Optional[int] = None,
    height: Optional[int] = None,
    color: str = REPORT_COLORS["green"],
) -> str:
    """Create a compact report-native SVG line chart."""

    geometry = REPORT_LAYOUT["line_chart_svg"]
    width = geometry["default_width"] if width is None else width
    height = geometry["default_height"] if height is None else height
    font_size_pt = compute_font_size_pt(width, height)
    left, right, top, bottom = (
        geometry["left"], geometry["right"], geometry["top"], geometry["bottom"]
    )
    top = max(top, ink_above_centre(font_size_pt))
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [float(row[y]) for row in rows]
    ymax, ticks = nice_axis(max(values, default=0), geometry["axis_steps"])
    _, period_centres = period_band_positions(
        len(rows), {"gutter": left, "data_width": plot_w}
    )

    def x_for(idx: int) -> float:
        return period_centres[idx]

    def y_for(value: float) -> float:
        return top + (1 - value / ymax) * plot_h

    points = [(x_for(i), y_for(v)) for i, v in enumerate(values)]
    path = " ".join(f"{'M' if i == 0 else 'L'} {px:.1f} {py:.1f}" for i, (px, py) in enumerate(points))
    pieces = [_svg_open(width, height, title)]
    for tick in ticks:
        ty = y_for(tick)
        pieces.append(f'<line x1="{left}" y1="{ty:.1f}" x2="{width-right}" y2="{ty:.1f}" stroke="{REPORT_STYLE_COLORS["rule"]}"/>')
        tick_text = f"{tick:g}"
        tick_family = resolve_family(tick_text, context="report")
        tick_baseline = ty + baseline_offset(pt_to_px(font_size_pt))
        pieces.append(f'<text x="{left-geometry["tick_label_offset"]}" y="{tick_baseline:.1f}" text-anchor="{svg_text_anchor("axis_y")}" class="axis" style="{_font_style(tick_family, font_size_pt)}">{tick_text}</text>')
    pieces.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-opacity="{SERIES_OPACITY}" stroke-width="{geometry["stroke_width"]}" stroke-linecap="{geometry["stroke_linecap"]}" stroke-linejoin="{geometry["stroke_linejoin"]}"/>')
    for px, py in points:
        pieces.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{geometry["point_radius"]}" fill="{color}" fill-opacity="{SERIES_OPACITY}"/>')
    for i, row in enumerate(rows):
        if i in {0, len(rows) - 1}:
            label_text = str(row[x])
            label_family = resolve_family(label_text, context="report")
            label_baseline = (
                top + plot_h + geometry["x_label_bottom_offset"]
                + CAP_HEIGHT_EM * pt_to_px(font_size_pt)
            )
            pieces.append(f'<text x="{x_for(i):.1f}" y="{label_baseline:.1f}" text-anchor="{svg_text_anchor("axis_x")}" class="axis" style="{_font_style(label_family, font_size_pt)}">{_escape(label_text)}</text>')
    return _finish_svg(pieces)


def horizontal_bar_svg(
    rows: Sequence[Mapping[str, Any]],
    *,
    label: str,
    value: str,
    title: str = "",
    width: Optional[int] = None,
    height: Optional[int] = None,
    limit: Optional[int] = None,
    colors: Optional[Sequence[str]] = None,
) -> str:
    """Create a compact report-native horizontal bar SVG."""

    geometry = REPORT_LAYOUT["bar_chart_svg"]
    width = geometry["default_width"] if width is None else width
    height = geometry["default_height"] if height is None else height
    font_size_pt = compute_font_size_pt(width, height)
    limit = geometry["default_limit"] if limit is None else limit
    chart_rows = list(rows)[:limit]
    left, right, top, bottom = (
        geometry["left"], geometry["right"], geometry["top"], geometry["bottom"]
    )
    plot_w = width - left - right
    row_h = (height - top - bottom) / max(1, len(chart_rows))
    max_value = max(float(row[value]) for row in chart_rows) if chart_rows else 1
    palette = list(colors) if colors is not None else colors_for(1)
    if not palette:
        raise ValueError("Horizontal bar charts require at least one color.")
    pieces = [_svg_open(width, height, title)]
    for i, row in enumerate(chart_rows):
        raw_value = float(row[value])
        row_y = top + i * row_h
        bar_w = (raw_value / max_value) * plot_w if max_value else 0
        color = palette[i % len(palette)]
        label_text = str(row[label])
        label_family = resolve_family(label_text, context="report")
        row_centre = row_y + row_h / 2
        baseline = row_centre + baseline_offset(pt_to_px(font_size_pt))
        pieces.append(f'<text x="{left-geometry["label_offset"]}" y="{baseline:.1f}" text-anchor="{svg_text_anchor("axis_y")}" class="axis" style="{_font_style(label_family, font_size_pt)}">{_escape(label_text)}</text>')
        pieces.append(f'<rect x="{left}" y="{row_y + row_h * geometry["bar_top_fraction"]:.1f}" width="{bar_w:.1f}" height="{row_h * geometry["bar_height_fraction"]:.1f}" rx="{geometry["bar_radius"]}" fill="{color}" fill-opacity="{SERIES_OPACITY}"/>')
        pieces.append(f'<text x="{left + bar_w + geometry["value_offset"]:.1f}" y="{baseline:.1f}" class="label" style="{_font_style(CHART_FONT_FAMILY, font_size_pt)}">{raw_value:g}</text>')
    return _finish_svg(pieces)


def export_report_pdf(
    html_path: Union[str, Path],
    pdf_path: Union[str, Path],
    *,
    viewport_width: Optional[int] = None,
    viewport_height: Optional[int] = None,
) -> Path:
    """Export report HTML to PDF with Playwright.

    Playwright is optional and imported lazily so AnalystKit chart usage does
    not require browser dependencies.
    """

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("PDF export requires Playwright: pip install playwright && playwright install chromium") from exc

    export_layout = REPORT_LAYOUT["pdf_export"]
    viewport_width = export_layout["viewport_width"] if viewport_width is None else viewport_width
    viewport_height = export_layout["viewport_height"] if viewport_height is None else viewport_height
    html_file = Path(html_path)
    output = Path(pdf_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": viewport_width, "height": viewport_height},
            device_scale_factor=export_layout["device_scale_factor"],
        )
        page.goto(
            html_file.resolve().as_uri(),
            wait_until="load",
            timeout=export_layout["navigation_timeout_ms"],
        )
        page.emulate_media(media="print")
        page.pdf(
            path=str(output),
            format=export_layout["page_format"],
            print_background=export_layout["print_background"],
            margin=export_layout["margin"],
        )
        browser.close()
    return output


def render_pdf_pages(
    pdf_path: Union[str, Path],
    output_prefix: Union[str, Path],
    *,
    pdftoppm: str = "pdftoppm",
    resolution: Optional[int] = None,
) -> List[Path]:
    """Render PDF pages to PNG files for visual QA."""

    if resolution is None:
        resolution = REPORT_LAYOUT["pdf_render"]["resolution"]
    prefix = Path(output_prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [pdftoppm, "-png", "-r", str(resolution), str(pdf_path), str(prefix)],
        check=True,
    )
    return sorted(prefix.parent.glob(f"{prefix.name}-*.png"))


def make_contact_sheet(
    pages: Sequence[Union[str, Path]],
    output_path: Union[str, Path],
    *,
    thumb_size: Optional[Tuple[int, int]] = None,
    columns: Optional[int] = None,
) -> Path:
    """Create a contact sheet from rendered report pages."""

    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError("Contact-sheet generation requires Pillow: pip install pillow") from exc

    sheet_layout = REPORT_LAYOUT["contact_sheet"]
    thumb_size = sheet_layout["thumb_size"] if thumb_size is None else thumb_size
    columns = sheet_layout["columns"] if columns is None else columns
    images = []
    for page_path in pages:
        image = Image.open(page_path).convert("RGB")
        image.thumbnail(thumb_size)
        images.append(image.copy())
    if not images:
        raise ValueError("No page images supplied for contact sheet.")

    rows = math.ceil(len(images) / columns)
    sheet = Image.new(
        "RGB",
        (columns * sheet_layout["cell_width"], rows * sheet_layout["cell_height"]),
        REPORT_STYLE_COLORS["contact_sheet_background"],
    )
    draw = ImageDraw.Draw(sheet)
    for idx, image in enumerate(images):
        x = (idx % columns) * sheet_layout["cell_width"] + sheet_layout["inset"]
        y = (idx // columns) * sheet_layout["cell_height"] + sheet_layout["inset"]
        sheet.paste(image, (x, y))
        draw.text(
            (x, y + image.height + sheet_layout["caption_gap"]),
            f"Page {idx + 1}",
            fill=REPORT_STYLE_COLORS["contact_sheet_caption"],
        )

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    return output
