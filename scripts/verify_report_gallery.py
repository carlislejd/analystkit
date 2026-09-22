"""Generate deterministic bar/area/line SVG proofs for every governed size.

Run from the repository root: python3 scripts/verify_report_gallery.py
Data are synthetic; all visual values resolve through AnalystKit.
"""
from pathlib import Path
import json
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


def build_figure(kind='bar', size=DEFAULT_REPORT_SIZE_PRESET):
    periods = ["Q1'25", "Q2'25", "Q3'25", "Q4'25", "Q1'26", "Q2'26"]
    series = {'Primary': [12, 18, 15, 23, 28, 31],
              'Comparator': [9, 11, 14, 16, 18, 21],
              'Others': [4, 6, 5, 8, 7, 10]}
    fig = go.Figure()
    for name, values in series.items():
        if kind == 'horizontal-bar':
            fig.add_bar(y=periods, x=values, name=name, orientation='h')
        elif kind == 'bar':
            fig.add_bar(x=periods, y=values, name=name)
        else:
            fig.add_scatter(x=periods, y=values, name=name, mode='lines',
                            **({'stackgroup': 'total'} if kind == 'area' else {}))
    ak.apply_chart_profile(fig, 'report', size_preset=size)
    # Analytical intervals for these synthetic ranges; linear ticks require dtick.
    if kind == 'horizontal-bar':
        fig.update_xaxes(dtick=5)
    else:
        fig.update_yaxes(dtick=10 if kind == 'area' else 5)
    ak.attach_chart_metadata(fig, chart_id=f'review.{kind}.{size}',
                             display_name=f'{kind.title()} / {size}',
                             source_labels=['Synthetic QA data'], units='Index',
                             data_as_of='2026-06-30')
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
            if kind != 'horizontal-bar':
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
<h1>QR refined chart design proofs</h1><p>Synthetic data. Vertical bar, horizontal bar, stacked area, and line charts in every supported canvas. Five authoritative QR sizes: performance, single-page (default), new-flows, portfolio-performance, and half-page. Fixed 6 pt Mono Book type and black labels in every canvas. Structural lines use the same neutral and weight; horizontal bars use vertical value-gridlines. SVGs contain chart elements only; labels and links on this page are review furniture.</p>''' + ''.join(sections))
    print(f'Verified {len(records)} SVGs: {OUTPUT / "index.html"}')


if __name__ == '__main__':
    main()
