"""Report chart typography: PP Neue Montreal Mono Book, sized for each report canvas.
Axis labels are 0.085 in from their axes. Page furniture is separate.
Specification: Audrey, 15 September 2026."""

import re


# ─────────────────────────────────────────────
# Units
# ─────────────────────────────────────────────

PT_PER_INCH = 72
PX_PER_INCH = 96
PX_PER_PT = PX_PER_INCH / PT_PER_INCH  # 1.333…


def pt_to_px(pt: float) -> float:
    """Convert points to CSS pixels."""
    return pt * PX_PER_PT


def px_to_pt(px: float) -> float:
    """Convert CSS pixels to points."""
    return px / PX_PER_PT


def inches_to_pt(inches: float) -> float:
    """Convert inches to points."""
    return inches * PT_PER_INCH


# Report axis labels sit 0.085 in from the axis line (Audrey, 15 Sep 2026).
# Data-label spacing remains separate from axis spacing.
LABEL_GAP_IN = 0.085
LABEL_GAP_PT = round(inches_to_pt(LABEL_GAP_IN), 4)  # 6.12


# ─────────────────────────────────────────────
# Font families
# ─────────────────────────────────────────────

FONT_FAMILIES = {
    "sans": "PP Neue Montreal",
    "mono": "PP Neue Montreal Mono",
    "title": "Items",
}

# Renderer fallbacks are part of the type system: they define the visible result
# when an embedded face is temporarily unavailable.
FONT_FALLBACKS = {
    "sans": "Arial, sans-serif",
    "mono": "monospace",
    "title": "Georgia, serif",
}

# Plotly uses the static Mono Book face for every chart role. Full-document HTML
# typography remains separate in FONT_FAMILIES and FONT_FILES below.
PLOTLY_FONT_FAMILIES = {
    "mono": "PPNeueMontrealMono-Book",
}

FONT_FILES = {
    "light": "PPNeueMontreal-Light.otf",
    "book": "PPNeueMontreal-Book.otf",
    "medium": "PPNeueMontreal-Medium.otf",
    "mono": "PPNeueMontrealMono-Book.ttf",
    "title": "Items-Regular.otf",
}

FONT_FORMATS = {
    "light": "opentype",
    "book": "opentype",
    "medium": "opentype",
    "mono": "truetype",
    "title": "opentype",
}

FONT_WEIGHTS = {"light": 300, "book": 375, "regular": 400, "medium": 500, "bold": 700}
# One point size for every role within a canvas, regardless of chart kind.
REPORT_FONT_SIZES_PT = {
    "performance": 8,
    "single-page": 10,
    "new-flows": 9,
    "portfolio-performance": 7,
    "half-page": 8,
}
CHART_FONT_SIZE_PT = REPORT_FONT_SIZES_PT["single-page"]
CHART_FONT_WEIGHT = 375  # Book named instance, verified from the supplied font.
CHART_FONT_FAMILY = "PPNeueMontrealMono-Book"
CHART_PLOTLY_FONT_FAMILY = PLOTLY_FONT_FAMILIES["mono"]

# Kaleido loads and embeds this exact static Book instance. It maps U+0030 directly
# to the house ``zero.zero`` glyph and needs no variable-font build step.
PLOTLY_FONT_FILES = {
    "mono": "PPNeueMontrealMono-Book.ttf",
}


# Numeric-label classification is retained for existing formatting callers.
# Font selection is always Mono Book, including names.
_NUMERIC_VALUE = re.compile(r"^\(?\$?[\d.,]+[%BTMK]?\)?$")

# The year part is OPTIONAL for a quarter, because the two-tier axis shortens "Q1'26"
# to "Q1" to save width — a truncation that changed face would put the two tiers of
# one axis in different fonts. A bare month does NOT match: "JAN" has no digit.
_NUMERIC_PERIOD = re.compile(r"^(Q[1-4]('\d{2})?|[A-Z]{3}'\d{2})$")

_NUMERIC_YEAR = re.compile(r"^\d{4}$")


def is_numericish(text) -> bool:
    """True if a label is digit-bearing and should therefore be set in Mono."""
    s = str(text).strip()
    return bool(
        _NUMERIC_VALUE.match(s) or _NUMERIC_PERIOD.match(s) or _NUMERIC_YEAR.match(s)
    )


def resolve_family(text, context: str = "report", plotly: bool = False) -> str:
    """Return Mono Book for every report chart label; parameters retained for callers."""
    return CHART_PLOTLY_FONT_FAMILY if plotly else CHART_FONT_FAMILY


# ─────────────────────────────────────────────
# The blank zero
# ─────────────────────────────────────────────

BLANK_ZERO_FEATURE = "ss03"
MONO_FEATURE_SETTINGS = '"%s" 1' % BLANK_ZERO_FEATURE


def feature_settings_for(family: str) -> str:
    """CSS ``font-feature-settings`` for a family, or an empty string.

    Only the Mono faces carry the blank-zero feature, so only they get a setting.
    """
    fam = str(family or "")
    is_mono = "Mono" in fam
    return MONO_FEATURE_SETTINGS if is_mono else ""


REPORT_CHART_TYPE = {
    role: {"size": CHART_FONT_SIZE_PT, "weight": CHART_FONT_WEIGHT,
           "family": "mono", "letter_spacing": 0}
    for role in ("axis", "legend", "data_label", "chart_title")
}
BITWISE_LEGEND_WEIGHT = CHART_FONT_WEIGHT
DEFAULT_LEGEND_WEIGHT = CHART_FONT_WEIGHT

_MONO_ADVANCE = 0.60


def text_width(text, size_pt: float) -> float:
    """Estimate rendered advance width, in the same unit as ``size_pt``."""
    s = str(text)
    advance = _MONO_ADVANCE
    return len(s) * size_pt * advance


# ─────────────────────────────────────────────
# Shared chart typography roles
# ─────────────────────────────────────────────

# ─────────────────────────────────────────────
# Text alignment
# ─────────────────────────────────────────────


# ─────────────────────────────────────────────
# Vertical metrics
# ─────────────────────────────────────────────

# Read from the font binaries; both faces agree.
CAP_HEIGHT_EM = 0.715
X_HEIGHT_EM = 0.510

# Vertical centring must be expressed as a BASELINE POSITION, not as a
# dominant-baseline attribute. Browsers honour dominant-baseline; Illustrator's SVG
# import does not, and a chart that leaves vertical placement to it lands with every
# centred label sitting low. The alphabetic baseline is the one thing every renderer
# agrees on, so compute against it and emit no dominant-baseline at all.
#
# The offset matches what ``dominant-baseline="middle"`` resolves to — half the
# x-height above the baseline — so output is unchanged in a browser.
#
# Use CAP_HEIGHT_EM / 2 instead to centre on the CAP height, which sits digits and
# capitals more truly but shifts every label down by about a tenth of its size.

ALIGN_LEFT = "left"
ALIGN_CENTER = "center"
ALIGN_RIGHT = "right"

_SVG_ANCHOR = {ALIGN_LEFT: "start", ALIGN_CENTER: "middle", ALIGN_RIGHT: "end"}
_PLOTLY_XANCHOR = {ALIGN_LEFT: "left", ALIGN_CENTER: "center", ALIGN_RIGHT: "right"}
_FIGMA_ALIGN = {ALIGN_LEFT: "LEFT", ALIGN_CENTER: "CENTER", ALIGN_RIGHT: "RIGHT"}


def baseline_offset(size_pt: float, metric: str = "x-height") -> float:
    """Distance from a visually centred anchor down to the text baseline, in points.

    Add this to a centre y to get the baseline y. ``"x-height"`` reproduces
    ``dominant-baseline="middle"``; ``"cap-height"`` centres digits and capitals on
    their own height instead.
    """
    half = (X_HEIGHT_EM if metric == "x-height" else CAP_HEIGHT_EM) / 2
    return size_pt * half


def ink_above_centre(size_pt: float) -> float:
    """Distance from a vertically centred anchor up to the top of cap-height ink.

    A label centred on the topmost gridline reaches this far above it, so a plot
    must reserve it or the label clips against the frame. Derived from the same two
    metrics as baseline_offset: the baseline sits X_HEIGHT/2 below the centre, and
    the ink rises CAP_HEIGHT above that baseline.

    Easy to miss, because a legend strip or a canvas margin usually supplies the
    headroom by accident — and the clipping only appears once one of those is
    removed.
    """
    return size_pt * (CAP_HEIGHT_EM - X_HEIGHT_EM / 2)


def role_align(role: str) -> str:
    """The declared horizontal alignment for a chart type role."""
    return CHART_TYPE_STYLES[role].get("align", ALIGN_LEFT)


def svg_text_anchor(align: str) -> str:
    """``text-anchor`` for an SVG <text>. Accepts an align or a role name."""
    return _SVG_ANCHOR[CHART_TYPE_STYLES[align]["align"]
                       if align in CHART_TYPE_STYLES else align]


def plotly_xanchor(align: str) -> str:
    """``xanchor`` for a Plotly annotation or legend. Accepts an align or a role."""
    return _PLOTLY_XANCHOR[CHART_TYPE_STYLES[align]["align"]
                           if align in CHART_TYPE_STYLES else align]


def figma_text_align(align: str) -> str:
    """``textAlignHorizontal`` for a Figma TextNode. Accepts an align or a role.

    Set this on the node rather than centring the node itself: a text box that is
    LEFT-aligned inside a centred frame re-centres wrongly as soon as its content
    changes, and chart labels change with every dataset.
    """
    return _FIGMA_ALIGN[CHART_TYPE_STYLES[align]["align"]
                        if align in CHART_TYPE_STYLES else align]


CHART_TYPE_STYLES = {
    role: {"family": CHART_PLOTLY_FONT_FAMILY, "size_role": size_role,
           "weight": CHART_FONT_WEIGHT, "align": align,
           "family_default": CHART_PLOTLY_FONT_FAMILY,
           "family_numeric": CHART_PLOTLY_FONT_FAMILY}
    for role, size_role, align in (
        ("body", "axis", ALIGN_LEFT), ("title", "title", ALIGN_LEFT),
        ("subtitle", "title", ALIGN_LEFT), ("axis_x", "axis", ALIGN_CENTER),
        ("axis_y", "axis", ALIGN_RIGHT), ("legend", "legend", ALIGN_LEFT),
        ("data_label", "annotation", ALIGN_CENTER), ("source", "annotation", ALIGN_LEFT),
    )
}
CHART_TYPE_STYLES["subtitle"].update(scale=1.0, line_height=1.2)


def role_family(role: str, text=None, context: str = "report") -> str:
    """All report chart roles use Mono Book, including category and series names."""
    return CHART_TYPE_STYLES[role]["family"]


LINE_HEIGHT_FACTOR = 1.2


REPORT_BLOCK_PT = {"width": 612, "height": 240}
FONT_SCALE_REFERENCE = {
    "width": round(pt_to_px(REPORT_BLOCK_PT["width"])),   # 816
    "height": round(pt_to_px(REPORT_BLOCK_PT["height"])),  # 320
}

FONT_SIZES_PT = {
    "title": REPORT_CHART_TYPE["chart_title"]["size"],
    "axis": REPORT_CHART_TYPE["axis"]["size"],        
    "legend": REPORT_CHART_TYPE["legend"]["size"],    
    "annotation": REPORT_CHART_TYPE["data_label"]["size"],
}

# Base Plotly sizes at the reference canvas, in pixels.
FONT_SIZES = {role: pt_to_px(size) for role, size in FONT_SIZES_PT.items()}

# Custom native SVG canvases scale from the default by square root of area.
# Governed report charts always resolve to the explicit, visually reviewed sizes.
FONT_SCALE_LIMITS = {"min": 0.7, "max": 1.0}
MIN_FONT_SIZE = pt_to_px(min(REPORT_FONT_SIZES_PT.values()))


def compute_font_size_pt(width: int, height: int) -> float:
    """Resolve one type size from CSS canvas dimensions, shared by all renderers."""
    from .layout import SIZE_PRESETS
    if width <= 0 or height <= 0:
        raise ValueError("Chart dimensions must be positive")
    for name, dimensions in SIZE_PRESETS.items():
        if width == dimensions["width"] and height == dimensions["height"]:
            return REPORT_FONT_SIZES_PT[name]
    reference = SIZE_PRESETS["single-page"]
    return CHART_FONT_SIZE_PT * (width * height / (reference["width"] * reference["height"])) ** 0.5


def compute_font_scale(width: int, height: int) -> float:
    """Type scale relative to the default single-page chart."""
    return compute_font_size_pt(width, height) / CHART_FONT_SIZE_PT


def compute_font_sizes(width: int, height: int) -> dict:
    """One canvas-specific CSS pixel size for every chart role."""
    return dict.fromkeys(FONT_SIZES, pt_to_px(compute_font_size_pt(width, height)))


# ─────────────────────────────────────────────
# Report page type roles — CSS PIXELS
# ─────────────────────────────────────────────

REPORT_TYPE_STYLES = {
    "brand": {"size": 25, "letter_spacing": 0},
    "eyebrow": {"size": 9, "letter_spacing": 1.2},
    "cover_title": {"size": 57, "line_height": 0.98},
    "cover_subtitle": {"size": 18, "line_height": 1.45},
    "cover_meta_label": {"size": 8, "letter_spacing": 1.1},
    "cover_meta_value": {"size": 15},
    "cover_note": {"size": 9, "line_height": 1.5},
    "page_kicker": {"size": 8},
    "section_title": {"size": 33, "line_height": 1.06},
    "section_intro": {"size": 13.5, "line_height": 1.48},
    "metric_label": {"size": 8},
    "metric_value": {"size": 25, "line_height": 1},
    "metric_note": {"size": 10, "line_height": 1.35},
    "panel_title": {"size": 8, "letter_spacing": 1.1},
    "body": {"size": 12, "line_height": 1.48},
    "table": {"size": 10.2},
    "table_header": {"size": 7.5},
    "table_cell": {"line_height": 1.3},
    "method_note": {"size": 9.8, "line_height": 1.32},
    "footer": {"size": 8, "letter_spacing": 0.6},
}


# ─────────────────────────────────────────────
# Label formatting
# ─────────────────────────────────────────────


def _group(n: float) -> str:
    """Thousands-separate a number, keeping at most two decimals."""
    s = str(round(float(n) * 100) / 100)
    whole, _, dec = s.partition(".")
    if dec in ("0", ""):
        dec = ""
    out = re.sub(r"\B(?=(\d{3})+(?!\d))", ",", whole)
    return out + ("." + dec if dec else "")


def fmt(value: float, unit: str = None) -> str:
    """Format a value to the report label rules.

    A zero never carries its unit — ``$0`` not ``$0B``, ``0`` not ``0%``. The currency
    symbol stays because it names the axis; the magnitude suffix and the percent sign
    do not. Negatives read in accounting parentheses, never with a minus sign.

    Args:
        value: The number to format.
        unit: One of ``"percent"``, ``"currency-b"``, ``"currency-t"``, or None.

    Returns:
        The formatted label.
    """
    v = float(value)
    negative, magnitude = v < 0, abs(v)
    if magnitude == 0:
        return "$0" if unit in ("currency-b", "currency-t") else "0"
    if unit == "percent":
        s = _group(magnitude) + "%"
    elif unit == "currency-b":
        s = "$" + _group(magnitude) + "B"
    elif unit == "currency-t":
        s = "$" + _group(magnitude) + "T"
    else:
        s = _group(magnitude)
    return "(" + s + ")" if negative else s


# Period and year close up with no space, and months are the first three letters
# uppercase. The apostrophe is the straight ASCII one (U+0027) deliberately — these
# labels travel through spreadsheets and generated code where the curly form mangles.
# The typographic form stays in prose.
_PERIOD_SPACED = re.compile(r"^([A-Za-z]{3}|Q[1-4])\s*['’]\s*(\d{2})$", re.IGNORECASE)
_PERIOD_JOINED = re.compile(r"^([A-Za-z]{3}|Q[1-4])(\d{2})$", re.IGNORECASE)


def norm_label(raw) -> str:
    """Normalise a period label: ``Q1 '26`` and ``Q126`` both become ``Q1'26``.

    Anything that is not a recognisable period passes through untouched, so category
    names are safe to run through this.
    """
    s = "" if raw is None else str(raw).strip()
    for pattern in (_PERIOD_SPACED, _PERIOD_JOINED):
        m = pattern.match(s)
        if m:
            return m.group(1).upper() + "'" + m.group(2)
    return s


def format_year(year, continuous: bool = True) -> str:
    """Format a year label.

    Continuous axes use full years — ``2026``, not ``'26``. A two-digit year is only
    correct inside a closed-up period label such as ``Q1'26``.
    """
    s = str(year).strip().lstrip("'")
    if continuous:
        return "20" + s if len(s) == 2 else s
    return s


def embed_svg_font(svg: str, font_path=None) -> str:
    """Embed the complete Book font while preserving editable SVG text nodes.

    Call after SVG generation, before writing the SVG file. The complete font is
    included so edits can introduce characters absent from the original chart.
    This never outlines text or changes label positions. Illustrator may require
    the matching font installed locally; embedded web-font support varies by reader.
    """
    import base64
    from pathlib import Path
    import xml.etree.ElementTree as ET

    path = (Path(font_path) if font_path is not None else
            Path(__file__).resolve().parent / 'fonts' / 'PPNeueMontrealMono-Book.ttf')
    font_bytes = path.read_bytes()  # Missing fonts fail visibly, never substitute.
    if font_bytes[:4] not in (b'\x00\x01\x00\x00', b'OTTO', b'true'):
        raise ValueError('Expected a TrueType/OpenType font file')
    namespace = 'http://www.w3.org/2000/svg'
    ET.register_namespace('', namespace)
    ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
    root = ET.fromstring(svg)
    if root.tag != '{%s}svg' % namespace:
        raise ValueError('Expected an SVG root with the SVG namespace')
    defs = root.find('{%s}defs' % namespace)
    if defs is None:
        defs = ET.Element('{%s}defs' % namespace)
        root.insert(0, defs)
    style_id = 'analystkit-embedded-mono-book'
    for parent in root.iter():
        for node in list(parent):
            css = node.text or ''
            if (node.get('id') == style_id or
                    ('@font-face' in css and CHART_FONT_FAMILY in css)):
                parent.remove(node)
    style = ET.SubElement(defs, '{%s}style' % namespace,
                          {'id': style_id, 'type': 'text/css'})
    encoded = base64.b64encode(font_bytes).decode('ascii')
    style.text = (
        "@font-face{font-family:'PPNeueMontrealMono-Book';"
        "font-style:normal;font-weight:375;"
        "src:url('data:font/ttf;base64," + encoded + "') format('truetype');}"
    )
    for node in root.iter():
        if node.tag not in ('{%s}text' % namespace, '{%s}tspan' % namespace):
            continue
        node.set('font-family', CHART_PLOTLY_FONT_FAMILY)
        node.set('font-weight', str(CHART_FONT_WEIGHT))
        # Override earlier inline or class font choices without changing font size,
        # anchors, coordinate units, transforms, text content or line structure.
        declarations = []
        for declaration in node.get('style', '').split(';'):
            declaration = declaration.strip()
            property_name = declaration.partition(':')[0].strip().lower()
            if declaration and property_name not in ('font-family', 'font-weight', 'font-style'):
                declarations.append(declaration)
        declarations.extend(("font-family:'PPNeueMontrealMono-Book'",
                             'font-weight:375', 'font-style:normal'))
        node.set('style', ';'.join(declarations))
    return ET.tostring(root, encoding='unicode')
