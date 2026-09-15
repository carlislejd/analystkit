# Production chart examples

These examples use deterministic synthetic data, the report profile, and the
five current QR presets. `performance_line` uses `performance`, `monthly_flows`
uses `new-flows`, and `correlation_matrix` uses the default `single-page`.
Each exposes `build_figure(start_date=None, end_date=None)` and exports an SVG
bundle with a manifest. No headline, source, or visible legend is rendered.
