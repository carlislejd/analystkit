"""Canonical color component for AnalystKit charts and reports.

Colour follows the DS – Charts rules (Audrey, 25 Aug 2026).
Authority: ~/Claude/AudreyVault/DS-Charts-Rules.md
Sibling implementation: ~/Claude/report-chart-builder/index.template.html (`ROLES`, `SEQ`).

Typography lives in ``typography.py`` and geometry lives in ``layout.py``.
"""

import re

# ─────────────────────────────────────────────
# Color palette — REPORT context
# ─────────────────────────────────────────────

# These are the REPORT values, sampled from the printed Q3 2025 review.
#
# They are deliberately NOT the Social values. The two palettes diverge on purpose —
# ink on paper versus screen — and must never be unified. Social green is #67B77E
# against Report's #45B979, Social aqua #2DB3C6 against Report's #00B7C9. If this
# module ever needs to serve social assets, that palette gets its own dict; it does
# not get merged into this one.
#
# Twelve roles: five base inks, their 50% tints, black, and three greys. Only six are
# independent — the tints should ultimately derive from their base ink rather than be
# hand-entered, so a corrected base does not silently leave its tints wrong.
REPORT_COLORS = {
    'green':        '#45B979',
    'green-light':  '#A7D7B5',
    'teal-dark':    '#006472',
    'teal-light':   '#62A0AD',
    'purple-dark':  '#4F2A84',
    'purple-light': '#927FB5',
    'aqua':         '#00B7C9',
    'aqua-light':   '#A0D4DE',  # provisional — no print source yet
    'grey':         '#6C6C71',
    'grey-light':   '#B7B6B9',  # provisional
    'grey-dark':    '#24272E',  # provisional
    'black':        '#111921',
    'bitwise':      '#111921',  # semantic role, see colors_for_series()
}

# The full ramp in palette order. Families enter Green, Teal, Purple, Aqua, then the
# neutrals; within a family, dark before light. This is the 10+ series sequence and
# the canonical reading order of the palette — it excludes grey-dark (short sequences
# only) and black (the Bitwise role, which takes no palette slot).
#
# Address a colour by ROLE, never by position: REPORT_COLORS['green'], or colors_for(n)
# for a whole sequence. The old positional BITWISE_COLORS list was removed on
# 14 Sep 2026 — an index meant whatever the ramp order happened to be that week, so
# BITWISE_COLORS[4] silently changed colour when the ramp was corrected.
PALETTE_ORDER = [
    'green', 'green-light', 'teal-dark', 'teal-light',
    'purple-dark', 'purple-light', 'aqua', 'aqua-light',
    'grey', 'grey-light',
]

# Series colour is assigned by LEGEND COUNT, never picked freely. Two regimes that do
# not overlap: one to nine run the short sequences, which always end on a grey so no
# chart is ever all-colour; ten or more abandon that for the full ramp, which already
# ends on two greys of its own.
_SHORT_SEQUENCES = {
    1: ['green'],
    2: ['green', 'grey-dark'],
    3: ['green', 'teal-dark', 'grey-dark'],
    4: ['green', 'green-light', 'teal-dark', 'grey-dark'],
    5: ['green', 'green-light', 'teal-dark', 'teal-light', 'grey-dark'],
    6: ['green', 'green-light', 'teal-dark', 'teal-light', 'grey-dark', 'grey'],
    7: ['green', 'green-light', 'teal-dark', 'teal-light', 'purple-dark', 'grey-dark', 'grey'],
    8: ['green', 'green-light', 'teal-dark', 'teal-light', 'purple-dark', 'purple-light',
        'grey-dark', 'grey'],
    9: ['green', 'green-light', 'teal-dark', 'teal-light', 'purple-dark', 'purple-light',
        'aqua', 'grey-dark', 'grey'],
}


def sequence_for(n: int) -> list:
    """Return the ROLE NAMES for a chart with n legend items.

    One to nine take the matching short sequence whole — you take the row for your
    count, you do not slice a longer one. Ten or more run the full ramp in palette
    order, wrapping if the chart somehow exceeds ten.

    Args:
        n: Number of legend items (excluding any Bitwise product line, which does
           not consume a palette slot).

    Returns:
        List of n role names, keys into REPORT_COLORS.
    """
    if n <= 0:
        return []
    if n <= 9:
        return list(_SHORT_SEQUENCES[n])
    return [PALETTE_ORDER[i % len(PALETTE_ORDER)] for i in range(n)]


def colors_for(n: int) -> list:
    """Return the hex colours for a chart with n legend items.

    Args:
        n: Number of legend items.

    Returns:
        List of n hex strings.
    """
    return [REPORT_COLORS[role] for role in sequence_for(n)]


# ─────────────────────────────────────────────
# The Bitwise product line
# ─────────────────────────────────────────────

# A Bitwise product (e.g. "Bitwise 10 Large Cap Crypto Index") is black and bold in
# the legend — a semantic role, not a series slot. It sits at whatever rank its data
# lands on rather than leading, and it does NOT consume a palette position: every
# other series is coloured as if it were not on the chart.
_BITWISE_NAME = re.compile(r'^bitwise\b', re.IGNORECASE)


def is_bitwise(name) -> bool:
    """True if a series name identifies a Bitwise product line."""
    return bool(_BITWISE_NAME.match(str(name or '').strip()))


def colors_for_series(names) -> list:
    """Map series names to hex colours, honouring the Bitwise role.

    Bitwise rows take black and are skipped when counting legend items, so a chart
    with five series one of which is Bitwise uses the four-series sequence.

    Args:
        names: Iterable of series names, in the order they appear in the legend.

    Returns:
        List of hex strings, parallel to `names`.
    """
    names = list(names)
    seq = sequence_for(sum(1 for s in names if not is_bitwise(s)))
    out, k = [], 0
    for s in names:
        if is_bitwise(s):
            out.append(REPORT_COLORS['bitwise'])
        else:
            out.append(REPORT_COLORS[seq[k]] if k < len(seq) else REPORT_COLORS['grey'])
            k += 1
    return out


# ─────────────────────────────────────────────
# Highlight one bar
# ─────────────────────────────────────────────


def highlight_colors(n: int, subject_index: int) -> list:
    """Colours for a ranked single-series bar chart with one highlighted bar.

    The subject is Green and every other bar is Dark Grey — the two-item sequence
    applied to "subject versus everyone else", which is why it reuses those two
    colours rather than introducing an emphasis colour of its own.

    Args:
        n: Total number of bars.
        subject_index: Index of the bar to highlight.

    Returns:
        List of n hex strings.
    """
    return [REPORT_COLORS['green'] if i == subject_index else REPORT_COLORS['grey-dark']
            for i in range(n)]


# ─────────────────────────────────────────────
# Opacity
# ─────────────────────────────────────────────

# Marks on the plot render at 80% so gridlines read through; a legend swatch has
# nothing behind it to reveal and shows the true ink at 100%. Confirmed by measuring
# swatch against fill on a stacked bar chart, and it holds for areas too.
SERIES_OPACITY = 0.8
LEGEND_SWATCH_OPACITY = 1.0


def to_rgba(hex_color: str, alpha: float = SERIES_OPACITY) -> str:
    """Convert a hex colour to an ``rgba()`` string at the given alpha.

    Args:
        hex_color: Colour as ``#RRGGBB`` (or ``#RGB``).
        alpha: Alpha channel, 0.0–1.0. Defaults to the 80% plot opacity.

    Returns:
        An ``rgba(r,g,b,a)`` string.
    """
    h = hex_color.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f'rgba({r},{g},{b},{alpha})'


# ─────────────────────────────────────────────
# Semantic colours — NOT series colours
# ─────────────────────────────────────────────

# Red is not one of the twelve palette roles and must never be handed out as a series
# colour by the sequences above. It is kept here as a named role for the cases where
# a chart genuinely encodes loss or alarm. Introducing it to a series chart is a
# palette conversation, not a code one.
SEMANTIC_COLORS = {
    'negative': '#F05B72',
}

# Structural colors are named separately because a gridline and an axis baseline
# have different visual jobs. ``CHART_COLORS`` retains its legacy keys as aliases
# so existing recipes continue to work while resolving to these canonical roles.
STRUCTURE_COLORS = {
    'gridline': '#E3E3E4',
    'axis': '#C8C9CB',
}

CHART_COLORS = {
    'background': '#ffffff',
    'grid': STRUCTURE_COLORS['gridline'],
    'grid_dark': STRUCTURE_COLORS['axis'],
    'text': REPORT_COLORS['black'],
    'label': REPORT_COLORS['grey'],
}

# Continuous scales are colors too. Governed charts use these explicit stops
# instead of Plotly's external named palettes.
COLOR_SCALES = {
    "correlation": [
        [0.0, SEMANTIC_COLORS["negative"]],
        [0.5, CHART_COLORS["background"]],
        [1.0, REPORT_COLORS["green"]],
    ],
}

# Report-shell roles are colors too. Keeping them here prevents the HTML/PDF
# report layer from becoming a second palette authority.
REPORT_STYLE_COLORS = {
    "paper": CHART_COLORS["background"],
    "page": "#FAFAFA",
    "ink": REPORT_COLORS["grey"],
    "muted": "#8A8990",
    "rule": "#E5E5E5",
    "teal": REPORT_COLORS["teal-dark"],
    "teal_soft": REPORT_COLORS["teal-light"],
    "green": REPORT_COLORS["green"],
    "green_soft": REPORT_COLORS["green-light"],
    "navy": REPORT_COLORS["black"],
    "soft": "#F7FAF8",
    "positive": REPORT_COLORS["green"],
    "negative": SEMANTIC_COLORS["negative"],
    "cover_subtitle": "#CDD1DA",
    "cover_meta_label": "#87909D",
    "cover_meta_value": "#E7E9ED",
    "cover_note": "#9299A5",
    "image_panel": "#F3F4F4",
    "footer": "#B1B1B6",
    "contact_sheet_background": CHART_COLORS["background"],
    "contact_sheet_caption": REPORT_COLORS["grey"],
    "cover_rule": "rgba(255,255,255,0.10)",
    "cover_divider": "rgba(255,255,255,0.08)",
}


def canonical_color_values(include_shell: bool = False) -> set:
    """Return every color value governed by this component."""
    values = (
        set(REPORT_COLORS.values())
        | set(SEMANTIC_COLORS.values())
        | set(STRUCTURE_COLORS.values())
        | set(CHART_COLORS.values())
    )
    for scale in COLOR_SCALES.values():
        values.update(stop[1] for stop in scale)
    if include_shell:
        values.update(REPORT_STYLE_COLORS.values())
    return values


def is_canonical_color(value, include_shell: bool = False) -> bool:
    """True when a hex/rgb/rgba value resolves to a governed color."""
    if not isinstance(value, str):
        return False
    canonical = canonical_color_values(include_shell=include_shell)
    if value.lower() in {item.lower() for item in canonical}:
        return True

    match = re.fullmatch(
        r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*[\d.]+)?\s*\)",
        value,
        re.IGNORECASE,
    )
    if not match:
        return False
    rgb = tuple(int(channel) for channel in match.groups())
    for color in canonical:
        if isinstance(color, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            if rgb == tuple(int(color[index:index + 2], 16) for index in (1, 3, 5)):
                return True
    return False
