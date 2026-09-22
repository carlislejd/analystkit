"""Generate deterministic bar/area/line SVG proofs for every governed size.

Run from the repository root: python3 scripts/verify_report_gallery.py
Data are synthetic; all visual values resolve through AnalystKit.
"""
from pathlib import Path
import json
from datetime import date, timedelta
import numpy as np
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import analystkit as ak
import plotly.graph_objects as go
from analystkit.layout import REPORT_SIZE_PRESETS, DEFAULT_REPORT_SIZE_PRESET, svg_export_attributes

OUTPUT = ROOT / 'outputs' / 'qr_refined_review'
REVIEW_SIZES = REPORT_SIZE_PRESETS


def daily_sample(quarter_end_values, seed_offset=0):
    """Deterministic daily observations, anchored at the sample quarter ends."""
    boundaries = [date(2025, 1, 1), date(2025, 4, 1), date(2025, 7, 1),
                  date(2025, 10, 1), date(2026, 1, 1), date(2026, 4, 1),
                  date(2026, 7, 1)]
    anchors = [quarter_end_values[0] * 0.8, *quarter_end_values]
    rng = np.random.default_rng(20260922 + seed_offset)
    dates, values = [], []
    for index, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
        days = (end - start).days
        fraction = np.arange(days + 1) / days
        walk = np.r_[0.0, rng.normal(0, 0.22, days).cumsum()]
        bridge = walk - fraction * walk[-1]
        segment = anchors[index] + fraction * (anchors[index + 1] - anchors[index]) + bridge
        dates.extend((start + timedelta(days=day)).isoformat() for day in range(days))
        values.extend(float(v) for v in segment[:-1])
    dates.append(boundaries[-1].isoformat())
    values.append(float(anchors[-1]))
    return dates, values


def build_figure(kind='bar', size=DEFAULT_REPORT_SIZE_PRESET):
    periods = ["Q1'25", "Q2'25", "Q3'25", "Q4'25", "Q1'26", "Q2'26"]
    series = {'Primary': [12, 18, 15, 23, 28, 31],
              'Comparator': [9, 11, 14, 16, 18, 21],
              'Others': [4, 6, 5, 8, 7, 10]}
    fig = go.Figure()
    for series_index, (name, values) in enumerate(series.items()):
        if kind == 'horizontal-bar':
            fig.add_bar(y=periods, x=values, name=name, orientation='h')
        elif kind == 'bar':
            fig.add_bar(x=periods, y=values, name=name)
        elif kind == 'area':
            dates, daily_values = daily_sample(values, series_index)
            fig.add_scatter(x=dates, y=daily_values, name=name, mode='lines',
                            stackgroup='total', line_shape='linear')
        else:
            fig.add_scatter(x=periods, y=values, name=name, mode='lines',
                            **({'stackgroup': 'total'} if kind == 'area' else {}))
    ak.apply_chart_profile(fig, 'report', size_preset=size)
    if kind in ('area', 'line'):
        ak.apply_range_tick_marks(fig, '2025-01-01', '2026-07-01')
        boundaries = list(fig.layout.xaxis.tickvals)
        if kind == 'line':
            for trace in fig.data:
                trace.x = boundaries[1:]
    # Analytical intervals for these synthetic ranges; linear ticks require dtick.
    if kind == 'horizontal-bar':
        fig.update_xaxes(dtick=5)
    else:
        fig.update_yaxes(dtick=10 if kind == 'area' else 5)
    ak.attach_chart_metadata(fig, chart_id=f'review.{kind}.{size}',
                             display_name=f'{kind.title()} / {size}',
                             source_labels=['Synthetic QA data'], units='Index',
                             data_as_of='2026-07-01' if kind == 'area' else '2026-06-30',
                             **({'time_series': True,
                                 'actual_start_date': '2025-01-01',
                                 'actual_end_date': '2026-07-01',
                                 'sampling_frequency': 'daily',
                                 'data_note': 'Synthetic daily observations including the closing axis boundary; quarterly labels do not aggregate the data.'}
                                if kind == 'area' else {}))
    return fig


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records = []
    for size, dimensions in REVIEW_SIZES.items():
        for kind in ('bar', 'area', 'line', 'horizontal-bar'):
            fig = build_figure(kind, size)
            stem = f'{kind}_{size.replace(":", "x")}'
            if len(sys.argv) == 1 or kind in sys.argv[1:]:
                ak.export_chart_bundle(fig, OUTPUT, stem, formats=('svg',))
            svg = ET.parse(OUTPUT / f'{stem}.svg').getroot()
            expected = svg_export_attributes(size)
            assert svg.get('width') == expected['width'], stem
            assert svg.get('height') == expected['height'], stem
            assert svg.get('viewBox') == f'0 0 {fig.layout.width} {fig.layout.height}', stem
            svg_text = (OUTPUT / f'{stem}.svg').read_text()
            assert 'PPNeueMontrealMono-Book' in svg_text, stem
            assert not any('NaN' in value for node in svg.iter() for value in node.attrib.values()), stem
            text_nodes = svg.findall('.//{http://www.w3.org/2000/svg}text')
            assert text_nodes and all(t.get('font-family') == ak.CHART_FONT_FAMILY for t in text_nodes), stem
            assert all(t.get('font-weight') == str(ak.CHART_FONT_WEIGHT) for t in text_nodes), stem
            for text_node in text_nodes:
                font_match = re.search(r'font-size:\s*([0-9.]+)px', text_node.get('style', ''))
                assert font_match and abs(float(font_match.group(1)) - fig.layout.font.size) < 0.001, stem
            x_labels = [n for n in svg.iter() if n.get('class') == 'xtick']
            x_ticks = [n for n in svg.iter() if n.get('class') == 'xtick ticks crisp']
            if kind in ('area', 'line'):
                annotations = [n for n in svg.iter() if n.get('class') == 'annotation-text']
                assert len(annotations) == 6 and len(x_ticks) == 7, stem
                # SVG path endpoints must reach the plot's final boundary, not
                # stop under the final centered period label.
                clip = next(n for n in svg.iter() if n.get('class') == 'plotclip')
                plot_width = float(next(iter(clip)).get('width'))
                paths = [n for n in svg.iter() if n.get('class') == 'js-line']
                assert len(paths) == 3, stem
                for path in paths:
                    final_x = float(re.findall(r'[MLH]([-+0-9.]+)', path.get('d'))[-1])
                    assert abs(final_x - plot_width) < 0.02, (stem, final_x, plot_width)
            elif kind == 'bar':
                assert len(x_labels) == 6 and len(x_ticks) == 7, stem
            assert all(n.find('{http://www.w3.org/2000/svg}text').get('text-anchor') == 'middle' for n in x_labels), stem
            assert not svg.findall('.//{http://www.w3.org/2000/svg}image'), stem
            if kind == 'area':
                fills = [n for n in svg.iter() if n.get('class') == 'js-fill']
                assert fills and all(f'fill-opacity: {ak.SERIES_OPACITY}' in n.get('style', '') for n in fills), stem
            assert fig.layout.showlegend is False, stem
            assert not fig.layout.title.text, stem
            records.append({'kind': kind, 'size': size, 'svg': f'{stem}.svg',
                            'width': fig.layout.width, 'height': fig.layout.height,
                            'width_pt': dimensions['width'], 'height_pt': dimensions['height'],
                            'font_size_pt': ak.REPORT_FONT_SIZES_PT[size],
                            'report_size': size in REPORT_SIZE_PRESETS})
            print(stem, flush=True)
    (OUTPUT / 'gallery.json').write_text(json.dumps(records, indent=2))
    sections = []
    for size in REVIEW_SIZES:
        cards = ''.join(f'<article><h3>{r["kind"].title()}</h3><img src="{r["svg"]}" alt="{r["kind"]} {size}"><a href="{r["svg"]}">Open SVG</a></article>'
                        for r in records if r['size'] == size)
        sections.append(f'<section><h2>{size}</h2><div class="row">{cards}</div></section>')
    (OUTPUT / 'index.html').write_text('''<!doctype html><meta charset="utf-8"><title>Report chart design proofs</title>
<style>body{font:16px system-ui;margin:24px;background:#eee;color:#222}section{margin-bottom:32px}.row{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}article{background:white;padding:12px;min-width:0}img{width:100%;height:auto}h3{margin:0 0 12px}a{font-size:12px}</style>
<h1>QR refined chart design proofs</h1><p>Synthetic data. Vertical bar, horizontal bar, stacked area, and line charts in every supported canvas. Five authoritative QR sizes: performance, single-page (default), new-flows, portfolio-performance, and half-page. Fixed 6 pt Mono Book type and black labels in every canvas. Structural lines use the same neutral and weight; horizontal bars use vertical value-gridlines. Line values sit at quarter-end boundaries; area charts use synthetic daily observations through the closing boundary, with quarterly labels and straight segments between daily values. Labels remain centered between boundary ticks. SVGs contain chart elements only; labels and links on this page are review furniture.</p>''' + ''.join(sections))
    print(f'Verified {len(records)} SVGs: {OUTPUT / "index.html"}')


if __name__ == '__main__':
    main()
