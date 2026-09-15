#!/usr/bin/env python3
"""Verify that AnalystKit can create, validate, and export a portable chart."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd

import analystkit as ak


def main() -> int:
    data = pd.DataFrame(
        {
            "category": ["A", "B", "C"],
            "value": [10, 24, 17],
        }
    )
    fig = ak.create_chart(
        data,
        chart_type="bar",
        x="category",
        y="value",
        size_preset="single-page",
    )
    fig = ak.apply_chart_profile(fig, "report", size_preset="single-page")
    ak.attach_chart_metadata(
        fig,
        chart_id="analystkit.install_check",
        display_name="AnalystKit install check",
        source_labels=["Generated sample data"],
        units="sample units",
    )

    validation = ak.validate_chart(fig)
    if not validation["valid"]:
        raise RuntimeError(f"Chart validation failed: {validation['errors']}")

    with tempfile.TemporaryDirectory(prefix="analystkit-check-") as temp_dir:
        temp_path = Path(temp_dir)
        svg_path = Path(ak.export_chart(fig, str(temp_path / "check"), format="svg"))
        if not svg_path.is_file():
            raise RuntimeError("AnalystKit did not create the SVG export")
        import xml.etree.ElementTree as ET
        svg = ET.parse(svg_path).getroot()
        if svg.get("width") != "612pt" or svg.get("height") != "240pt":
            raise RuntimeError("SVG physical dimensions do not match single-page")

    print(
        f"AnalystKit {ak.__version__} is ready: import, theme, validation, "
        "SVG export, and physical dimensions passed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

