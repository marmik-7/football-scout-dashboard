"""
TOUCHLINE — Football-Native SVG Visual Primitives
Lightweight, cached inline SVG data-URI generators and hybrid interactive pitch graphics
for tactical sub-role indicators, pitch touch-zone heatmaps, and league identity pills.
"""
import base64
from functools import lru_cache
from dash import html
import dash_mantine_components as dmc

_ROLE_ZONES = {
    # Attacking direction: left -> right
    "Center-Back": ("#6EC4DB", [(14, 15, 22, 34)]),
    "Full-Back / Wing-Back": ("#6EC4DB", [(16, 4, 42, 14), (16, 46, 42, 14)]),
    "Defensive Midfielder": ("#B8F34A", [(34, 17, 20, 30)]),
    "Central Midfielder": ("#B8F34A", [(40, 14, 28, 36)]),
    "Attacking Midfielder": ("#B8F34A", [(56, 16, 22, 32)]),
    "Winger": ("#E5A94C", [(54, 4, 34, 15), (54, 45, 34, 15)]),
    "Center Forward": ("#E5A94C", [(68, 16, 22, 32)]),
}

LEAGUE_META = {
    "Premier League": {"abbr": "PL", "color": "#C88AD8"},
    "La Liga": {"abbr": "LL", "color": "#E5A94C"},
    "Bundesliga": {"abbr": "BL", "color": "#CF6A6A"},
    "Serie A": {"abbr": "SA", "color": "#6EC4DB"},
    "Ligue 1": {"abbr": "L1", "color": "#B8F34A"},
}


@lru_cache(maxsize=32)
def _build_subrole_svg_uri(subrole: str) -> str:
    accent, rects = _ROLE_ZONES.get(subrole, ("#B8F34A", [(36, 16, 28, 32)]))
    zone_rects = "\n".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2.5" '
        f'fill="{accent}" fill-opacity="0.68" stroke="{accent}" stroke-width="1.6"/>'
        for x, y, w, h in rects
    )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 64" fill="none">
  <rect x="1" y="1" width="98" height="62" rx="4" fill="#121612" stroke="#2D372D" stroke-width="1.4"/>
  <line x1="50" y1="2" x2="50" y2="62" stroke="#263026" stroke-width="1"/>
  <circle cx="50" cy="32" r="9" stroke="#263026" stroke-width="1"/>
  <rect x="2" y="16" width="14" height="32" stroke="#263026" stroke-width="1"/>
  <rect x="84" y="16" width="14" height="32" stroke="#263026" stroke-width="1"/>
  {zone_rects}
</svg>"""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def render_subrole_pitch_svg(subrole: str, width: int = 40, height: int = 26, show_tooltip: bool = True):
    """Renders a crisp 2D tactical pitch icon highlighting the active Sub-Role zone (left -> right)."""
    if not subrole:
        return html.Span()
    img = html.Img(
        src=_build_subrole_svg_uri(str(subrole)),
        alt=f"{subrole} tactical zone",
        className="tl-role-pitch-svg",
        style={"width": f"{int(width)}px", "height": f"{int(height)}px", "display": "block", "flexShrink": 0},
    )
    if not show_tooltip:
        return img
    return dmc.Tooltip(
        img,
        label=f"{subrole} · Primary tactical operating zone (attacking →)",
        withArrow=True,
    )


def render_league_pill(comp_clean: str):
    """Renders a compact league badge with competition color accent."""
    primary = str(comp_clean or "").split(",")[0].strip()
    meta = LEAGUE_META.get(primary)
    if not meta:
        return dmc.Text(primary or "Big 5", size="11px", c="var(--tl-text-muted)")
    return html.Span(
        [
            html.Span(
                style={
                    "width": "6px",
                    "height": "6px",
                    "borderRadius": "2px",
                    "backgroundColor": meta["color"],
                    "display": "inline-block",
                    "flexShrink": 0,
                }
            ),
            html.Span(comp_clean),
        ],
        className="tl-league-pill",
    )


@lru_cache(maxsize=1)
def _pitch_backdrop_uri() -> str:
    """Horizontal 5-zone tactical pitch markings SVG (attacking left -> right)."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 110" preserveAspectRatio="none" fill="none">
  <rect x="1" y="1" width="498" height="108" rx="6" fill="#131813" stroke="#303830" stroke-width="1.2"/>
  <line x1="166.6" y1="1" x2="166.6" y2="109" stroke="#283128" stroke-width="1" stroke-dasharray="3 3"/>
  <line x1="333.3" y1="1" x2="333.3" y2="109" stroke="#283128" stroke-width="1" stroke-dasharray="3 3"/>
  <line x1="250" y1="1" x2="250" y2="109" stroke="#323D32" stroke-width="1.1"/>
  <circle cx="250" cy="55" r="22" stroke="#323D32" stroke-width="1.1"/>
  <circle cx="250" cy="55" r="2" fill="#465246"/>
  <rect x="1" y="21" width="78" height="68" stroke="#323D32" stroke-width="1.1"/>
  <rect x="1" y="38" width="28" height="34" stroke="#2A342A" stroke-width="1"/>
  <rect x="421" y="21" width="78" height="68" stroke="#323D32" stroke-width="1.1"/>
  <rect x="471" y="38" width="28" height="34" stroke="#2A342A" stroke-width="1"/>
</svg>"""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def render_pitch_zone_heatmap(zones, zone_sum: float):
    """
    Renders an interactive 5-zone anatomical pitch touch-distribution map (left -> right attack).
    `zones`: list of (zone_name, zone_touches, hex_color) ordered Def Pen -> Att Pen.
    """
    if zone_sum <= 0 or not zones:
        return html.Div()

    pcts = [(z_name, z_val, z_col, (z_val / zone_sum) * 100.0) for z_name, z_val, z_col in zones]
    max_pct = max((p[3] for p in pcts), default=1.0) or 1.0

    zone_cells = []
    for z_name, z_val, z_col, pct in pcts:
        rel = pct / max_pct
        fill_alpha = 0.04 + (0.48 * (rel ** 1.25))
        is_dominant = (pct == max_pct and pct > 0)
        zone_cells.append(
            dmc.Tooltip(
                html.Div(
                    [
                        html.Span(z_name, className="tl-pitch-zone__label"),
                        html.Span(
                            f"{pct:.1f}%",
                            className="tl-pitch-zone__pct",
                            style={"color": "#F0F2EB" if rel >= 0.4 else "#A7AFA4"},
                        ),
                    ],
                    className="tl-pitch-zone__cell" + (" tl-pitch-zone__cell--peak" if is_dominant else ""),
                    style={
                        "backgroundColor": f"rgba({int(z_col[1:3], 16)}, {int(z_col[3:5], 16)}, {int(z_col[5:7], 16)}, {fill_alpha:.3f})",
                        "borderBottom": f"2.5px solid {z_col}" if pct > 1.0 else "2px solid transparent",
                    },
                ),
                label=f"{z_name}: {int(z_val):,} touches ({pct:.1f}%)",
                withArrow=True,
            )
        )

    return html.Div(
        [
            html.Img(
                src=_pitch_backdrop_uri(),
                alt="Football pitch zone map",
                className="tl-pitch-map__svg",
                **{"aria-hidden": "true"},
            ),
            html.Div(zone_cells, className="tl-pitch-map__zones"),
            html.Div("ATTACK →", className="tl-pitch-map__dir"),
        ],
        className="tl-pitch-map",
    )
