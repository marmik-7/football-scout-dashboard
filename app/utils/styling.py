import dash_mantine_components as dmc
from dash import html, dcc
from urllib.parse import quote

from app.utils.metric_definitions import SAMPLE_SIZE_THRESHOLD
from app.utils.player_portraits import render_player_portrait, render_player_visual

# --------------------------------------------------
# TOUCHLINE DESIGN SYSTEM TOKENS (DARK-FIRST EDITORIAL)
# --------------------------------------------------

THEME_TOKENS = {
    "dark": {
        "bg_canvas": "#101310",
        "bg_sidebar": "#141814",
        "bg_surface_primary": "#191E19",
        "bg_surface_secondary": "#1E241E",
        "bg_surface_elevated": "#202720",
        "border_hairline": "#303830",
        "border_subtle": "#232A23",
        "border_focus": "#B8F34A",
        "text_primary": "#F0F2EB",
        "text_secondary": "#CDD4C9",
        "text_muted": "#A7AFA4",
        "accent_lime": "#B8F34A",
        "accent_emerald": "#B8F34A",  # backwards-compatible token alias
        "accent_emerald_dim": "rgba(184, 243, 74, 0.12)",
        "accent_emerald_border": "rgba(184, 243, 74, 0.34)",
        "card_bg": "#191E19",
    },
    "light": {
        "bg_canvas": "#101310",
        "bg_sidebar": "#141814",
        "bg_surface_primary": "#191E19",
        "bg_surface_secondary": "#1E241E",
        "bg_surface_elevated": "#202720",
        "border_hairline": "#303830",
        "border_subtle": "#232A23",
        "border_focus": "#B8F34A",
        "text_primary": "#F0F2EB",
        "text_secondary": "#CDD4C9",
        "text_muted": "#A7AFA4",
        "accent_lime": "#B8F34A",
        "accent_emerald": "#B8F34A",
        "accent_emerald_dim": "rgba(184, 243, 74, 0.12)",
        "accent_emerald_border": "rgba(184, 243, 74, 0.34)",
        "card_bg": "#191E19",
    },
}

# CSS variable references for cohesive dark-first styling
BG = "var(--scout-bg, #101310)"
PANEL = "var(--scout-surface-primary, #191E19)"
PANEL_ALT = "var(--scout-surface-secondary, #1E241E)"
ELEVATED = "var(--scout-surface-elevated, #202720)"
BORDER = "var(--scout-border, #303830)"
BORDER_SUBTLE = "var(--scout-border-subtle, #232A23)"
TEXT = "var(--scout-text-primary, #F0F2EB)"
MUTED = "var(--scout-text-secondary, #CDD4C9)"
SUBTLE = "var(--scout-text-muted, #A7AFA4)"
ACCENT = "var(--scout-accent, #B8F34A)"
ACCENT_BG = "var(--scout-accent-dim, rgba(184, 243, 74, 0.12))"
ACCENT_BORDER = "var(--scout-accent-border, rgba(184, 243, 74, 0.34))"

# Positional and cluster accents (calibrated for #101310 dark surfaces)
POSITION_COLORS = {
    "DF": "#6EC4DB",  # Defender Tactical Cyan
    "MF": "#B8F34A",  # Midfielder Signature Lime
    "FW": "#E5A94C",  # Forward Warm Amber
}

POSITION_BADGE_MAP = {
    "DF": "cyan",
    "MF": "lime",
    "FW": "yellow",
}

POSITION_NAMES = {
    "DF": "Defenders",
    "MF": "Midfielders",
    "FW": "Forwards",
    "ALL": "All Positions",
}

ATTRIBUTE_COLUMNS = {
    "Finishing": "Finishing_Score",
    "Creativity": "Creativity_Score",
    "Passing": "Passing_Score",
    "Progression": "Progression_Score",
    "Defending": "Defending_Score",
    "Ball Security": "BallSecurity_Score",
    "Aerial": "Aerial_Score",
}

CLUSTER_COLORS = [
    "#B8F34A",  # Signature Lime
    "#6EC4DB",  # Tactical Cyan
    "#E5A94C",  # Warm Amber
    "#C88AD8",  # Chalk Violet
]


# --------------------------------------------------
# STANDARDIZED 5-TIER PERCENTILE SCALE
# --------------------------------------------------

def get_percentile_tier(score):
    """
    Standardized 5-tier percentile classification tuned for dark charcoal surfaces:
    - 90-100: Elite         (#B8F34A)
    - 75-89:  Strong        (#6CD4A0)
    - 50-74:  Average       (#969D94)
    - 25-49:  Below Average (#D9A441)
    - 0-24:   Low           (#CF6A6A)
    """
    try:
        val = float(score)
    except (TypeError, ValueError):
        val = 50.0

    if val >= 90:
        return {
            "tier": "Elite",
            "color": "var(--scout-semantic-emerald, #B8F34A)",
            "bar_color": "#B8F34A",
            "badge_color": "lime",
        }
    elif val >= 75:
        return {
            "tier": "Strong",
            "color": "var(--scout-semantic-teal, #6CD4A0)",
            "bar_color": "#6CD4A0",
            "badge_color": "teal",
        }
    elif val >= 50:
        return {
            "tier": "Average",
            "color": "var(--scout-text-muted, #969D94)",
            "bar_color": "#969D94",
            "badge_color": "gray",
        }
    elif val >= 25:
        return {
            "tier": "Below Average",
            "color": "var(--scout-semantic-amber, #D9A441)",
            "bar_color": "#D9A441",
            "badge_color": "yellow",
        }
    else:
        return {
            "tier": "Low",
            "color": "var(--scout-semantic-red, #CF6A6A)",
            "bar_color": "#CF6A6A",
            "badge_color": "red",
        }


# --------------------------------------------------
# PLOTLY FIGURE STYLING
# --------------------------------------------------

def style_figure(fig, height=350, show_grid=True, theme="dark"):
    """
    Applies consistent TOUCHLINE dark-first styling to Plotly figures.
    """
    t = THEME_TOKENS["dark"]

    paper_bg = "rgba(0, 0, 0, 0)"
    plot_bg = "rgba(0, 0, 0, 0)"
    text_color = t["text_primary"]
    muted_color = t["text_muted"]
    grid_color = "#232A23"
    zeroline_color = "#3D463D"
    hover_bg = "#202720"
    hover_text = "#F0F2EB"
    hover_border = "#3E4A3E"

    fig.update_layout(
        height=height,
        autosize=True,
        paper_bgcolor=paper_bg,
        plot_bgcolor=plot_bg,
        font=dict(
            color=text_color,
            family="'Twemoji Country Flags', Inter, -apple-system, BlinkMacSystemFont, sans-serif",
        ),
        title=dict(
            font=dict(color=text_color, size=14, family="'Twemoji Country Flags', Inter, sans-serif", weight=600),
            subtitle=dict(font=dict(color=muted_color, size=11.5, family="'Twemoji Country Flags', Inter, sans-serif")),
        ),
        margin=dict(l=35, r=25, t=40, b=30),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=muted_color, size=11),
        ),
        xaxis=dict(
            gridcolor=grid_color if show_grid else "rgba(0,0,0,0)",
            zerolinecolor=zeroline_color if show_grid else "rgba(0,0,0,0)",
            tickfont=dict(color=muted_color, size=10.5),
            title=dict(font=dict(color=muted_color, size=11)),
        ),
        yaxis=dict(
            gridcolor=grid_color if show_grid else "rgba(0,0,0,0)",
            zerolinecolor=zeroline_color if show_grid else "rgba(0,0,0,0)",
            tickfont=dict(color=muted_color, size=10.5),
            title=dict(font=dict(color=muted_color, size=11)),
        ),
        hoverlabel=dict(
            bgcolor=hover_bg,
            font_size=11.5,
            font_family="'Twemoji Country Flags', Inter, sans-serif",
            font_color=hover_text,
            bordercolor=hover_border,
        ),
    )
    return fig


# --------------------------------------------------
# REUSABLE DESIGN SYSTEM COMPONENTS
# --------------------------------------------------

def create_page_header(title, subtitle=None, badge_text=None, extra=None, eyebrow=None):
    """
    Creates the TOUCHLINE editorial module masthead with uppercase eyebrow,
    Instrument Serif display headline, and hairline divider rule.
    """
    kicker_items = []
    if eyebrow:
        kicker_items.append(dmc.Text(eyebrow, className="scout-masthead__kicker"))
    if badge_text:
        kicker_items.append(
            dmc.Badge(
                badge_text,
                color="gray",
                variant="outline",
                size="xs",
                style={
                    "letterSpacing": "0.06em",
                    "fontSize": "10px",
                    "fontWeight": 600,
                    "borderColor": "#303830",
                    "color": "#969D94",
                },
            )
        )

    left_elements = []
    if kicker_items:
        left_elements.append(dmc.Group(kicker_items, gap="xs", align="center", className="scout-masthead__eyebrow"))

    left_elements.append(dmc.Title(title, order=2, className="scout-masthead__title"))
    if subtitle:
        left_elements.append(dmc.Text(subtitle, className="scout-masthead__subtitle"))

    left_block = dmc.Box(left_elements, style={"minWidth": 0, "flex": "1 1 320px"})
    children = [left_block]
    if extra is not None:
        children.append(dmc.Box(extra, style={"minWidth": 0, "maxWidth": "100%"}))

    return dmc.Box(children, className="scout-masthead")


def create_metric_card(title, value, description=None, color=None):
    """
    Creates a restrained analytical metric tile aligned to the TOUCHLINE charcoal palette.
    """
    val_color = color if color and str(color).startswith("#") else "var(--scout-text-primary, #F0F2EB)"
    if color in ["cyan", "blue"]:
        val_color = "var(--scout-semantic-teal, #6CD4A0)"
    elif color in ["emerald", "teal", "lime"]:
        val_color = "var(--scout-accent, #B8F34A)"
    elif color in ["amber", "yellow", "orange"]:
        val_color = "var(--scout-semantic-amber, #D9A441)"
    elif color in ["crimson", "red"]:
        val_color = "var(--scout-semantic-red, #CF6A6A)"

    return dmc.Card(
        children=[
            dmc.Box(
                [
                    dmc.Text(title.upper(), className="scout-section-kicker"),
                    dmc.Title(
                        str(value),
                        order=2,
                        mt=6,
                        style={
                            "fontVariantNumeric": "tabular-nums",
                            "fontWeight": 700,
                            "letterSpacing": "-0.025em",
                            "fontSize": "24px",
                            "lineHeight": 1.15,
                            "color": val_color,
                        },
                    ),
                    dmc.Text(
                        description,
                        size="12px",
                        mt=5,
                        style={
                            "lineHeight": 1.45,
                            "color": "var(--scout-text-muted, #969D94)",
                        },
                    ) if description else html.Div(),
                ]
            ),
        ],
        withBorder=True,
        radius="md",
        p="md",
        style={
            "backgroundColor": PANEL,
            "borderColor": BORDER,
            "height": "100%",
        },
    )


def create_workspace_band(children, title=None, kicker=None, subtitle=None, extra_header=None, className="scout-band", style=None):
    """
    Creates an editorial hairline-divided workspace band without unnecessary nested boxes.
    """
    band_children = []
    if title or kicker or extra_header is not None:
        title_col = []
        if kicker:
            title_col.append(dmc.Text(kicker.upper(), className="scout-section-kicker", mb=3))
        if title:
            title_col.append(
                dmc.Title(
                    title,
                    order=4,
                    style={
                        "fontWeight": 600,
                        "letterSpacing": "-0.015em",
                        "fontSize": "17px",
                        "lineHeight": 1.28,
                        "color": "var(--scout-text-primary)",
                    },
                )
            )
        if subtitle:
            title_col.append(
                dmc.Text(
                    subtitle,
                    size="12.5px",
                    mt=3,
                    style={"lineHeight": 1.45, "color": "var(--scout-text-muted)"},
                )
            )

        header_left = dmc.Box(title_col, style={"minWidth": 0, "flex": "1 1 240px"})
        if extra_header is not None:
            band_children.append(
                dmc.Group(
                    [header_left, dmc.Box(extra_header, style={"flexShrink": 0})],
                    justify="space-between",
                    align="center",
                    wrap="wrap",
                    gap="sm",
                    className="scout-band__header",
                )
            )
        else:
            band_children.append(dmc.Box(header_left, className="scout-band__header"))

    if isinstance(children, list):
        band_children.extend(children)
    else:
        band_children.append(children)

    return dmc.Box(band_children, className=className, style=style or {})


def create_section_card(children, title=None, subtitle=None, extra_header=None, style=None):
    """
    Creates a restrained architectural surface plane with minimal padding and hairline border.
    """
    card_children = []

    if title or extra_header is not None:
        header_box = dmc.Box(
            [
                dmc.Title(
                    title,
                    order=4,
                    style={
                        "fontWeight": 600,
                        "letterSpacing": "-0.015em",
                        "fontSize": "15px",
                        "color": "var(--scout-text-primary, #F0F2EB)",
                    },
                ) if title else html.Div(),
                dmc.Text(
                    subtitle,
                    size="12px",
                    mt=3,
                    style={
                        "lineHeight": 1.45,
                        "color": "var(--scout-text-muted, #969D94)",
                    },
                ) if subtitle else html.Div(),
            ],
            style={"minWidth": 0},
        )
        if extra_header is not None:
            card_children.append(
                dmc.Group([header_box, extra_header], justify="space-between", align="center", wrap="wrap", gap="sm", mb="sm")
            )
        else:
            card_children.append(dmc.Box(header_box, mb="sm"))

    if isinstance(children, list):
        card_children.extend(children)
    else:
        card_children.append(children)

    base_style = {
        "backgroundColor": PANEL,
        "borderColor": BORDER,
    }
    if style:
        base_style.update(style)

    return dmc.Box(
        card_children,
        className="scout-plane",
        style=base_style,
    )


def position_badge(pos, label=None, size="xs", variant="light"):
    """Consistent semantic position badge using Mantine palette."""
    color = POSITION_BADGE_MAP.get(str(pos), "lime")
    return dmc.Badge(label or str(pos), color=color, variant=variant, size=size, style={"flexShrink": 0})


def render_candidate_cell(player_row, portrait_size=34, show_club=False, show_flag_age=True, meta_override=None, aspect="4:5"):
    """
    Shared candidate identity cell preserving portrait disambiguation, 4:5 vertical portrait framing,
    sample-size guardrail badge, and player profile deep-linking across data tables.
    """
    unique_id = player_row.get("Player_Unique", player_row.get("Player", ""))
    player_name = player_row.get("Player", unique_id)
    mins = float(player_row.get("Min", 0) or 0)
    age_val = player_row.get("Age", 0)
    age_str = str(int(age_val)) if age_val and float(age_val) > 0 else "—"
    nat_display = player_row.get("Nation_Display", player_row.get("Nation_Clean", "N/A"))
    squad = player_row.get("Squad", "")
    profile_url = f"/player-profile?player={quote(str(unique_id))}"

    sample_pill = (
        dmc.Badge(
            f"{int(mins)}m",
            color="yellow",
            variant="outline",
            size="xs",
            style={"fontSize": "8.5px", "height": "15px", "padding": "0 4px"},
        )
        if 0 < mins < SAMPLE_SIZE_THRESHOLD
        else None
    )

    if meta_override is not None:
        meta_line = meta_override
    elif show_club:
        meta_line = f"{squad} · {nat_display} · Age {age_str}"
    elif show_flag_age:
        meta_line = f"{nat_display} · Age {age_str}"
    else:
        meta_line = f"Age {age_str}"

    return dcc.Link(
        dmc.Group(
            [
                render_player_visual(unique_id, pos=player_row.get("Pos"), size=portrait_size, radius=6, aspect=aspect),
                dmc.Box(
                    [
                        dmc.Group(
                            [
                                dmc.Text(
                                    player_name,
                                    size="xs",
                                    fw=600,
                                    c="var(--scout-text-primary)",
                                    className="scout-candidate-name",
                                    style={"whiteSpace": "nowrap"},
                                ),
                                *([sample_pill] if sample_pill else []),
                            ],
                            gap=5,
                            align="center",
                            wrap="nowrap",
                        ),
                        dmc.Text(
                            meta_line,
                            size="11px",
                            c="var(--scout-text-muted)",
                            style={"whiteSpace": "nowrap", "lineHeight": 1.3},
                        ),
                    ],
                    style={"minWidth": 0},
                ),
            ],
            gap="xs",
            align="center",
            wrap="nowrap",
        ),
        href=profile_url,
        style={"textDecoration": "none", "color": "inherit"},
        className="scout-player-link",
    )


def render_percentile_cell(score_val, show_bar=True):
    """
    Renders a tabular percentile score accompanied by a horizontal visual strength indicator.
    """
    try:
        val = max(0.0, min(100.0, float(score_val)))
    except (TypeError, ValueError):
        val = 50.0
    tier_info = get_percentile_tier(val)

    children = [
        dmc.Text(
            f"{val:.1f}",
            size="xs",
            fw=700,
            style={
                "color": tier_info["color"],
                "fontVariantNumeric": "tabular-nums",
                "lineHeight": 1.1,
            },
        )
    ]
    if show_bar:
        children.append(
            html.Div(
                html.Div(
                    className="scout-pct-fill",
                    style={"width": f"{val:.1f}%", "backgroundColor": tier_info["bar_color"]},
                ),
                className="scout-pct-track",
            )
        )

    return dmc.TableTd(
        html.Div(children, className="scout-pct-cell"),
        style={"textAlign": "right"},
    )


def render_diverging_delta_cell(val, baseline_val, is_percentile=True, higher_is_better=True, decimals=2):
    """
    Renders a side-by-side comparison cell with centered diverging bar
    relative to the Player #1 baseline candidate.
    """
    v = float(val or 0.0)
    b = float(baseline_val or 0.0)
    diff = v - b
    favorable = diff >= 0 if higher_is_better else diff <= 0
    val_str = f"{v:.1f}" if is_percentile else f"{v:.{decimals}f}"

    if abs(diff) < 1e-6:
        return dmc.TableTd(
            dmc.Group(
                [
                    dmc.Text(val_str, size="xs", fw=700, c="var(--scout-text-primary)", style={"fontVariantNumeric": "tabular-nums"}),
                    dmc.Text("BASE", size="9px", fw=700, c="var(--scout-text-muted)", style={"letterSpacing": "0.04em"}),
                ],
                justify="flex-end",
                gap=6,
                wrap="nowrap",
            ),
            style={"textAlign": "right"},
        )

    scale_den = 40.0 if is_percentile else max(abs(b), abs(v), 0.25)
    bar_pct = min(50.0, max(5.0, (abs(diff) / scale_den) * 50.0))
    fill_color = "var(--scout-accent, #B8F34A)" if favorable else "var(--scout-semantic-red, #CF6A6A)"
    sign = "+" if diff > 0 else ""
    diff_str = f"{sign}{diff:.1f}" if is_percentile else f"{sign}{diff:.{decimals}f}"
    bar_style = (
        {"left": "50%", "width": f"{bar_pct:.1f}%", "backgroundColor": fill_color}
        if diff > 0
        else {"right": "50%", "width": f"{bar_pct:.1f}%", "backgroundColor": fill_color}
    )

    return dmc.TableTd(
        html.Div(
            [
                dmc.Group(
                    [
                        dmc.Text(val_str, size="xs", fw=700, c="var(--scout-text-primary)", style={"fontVariantNumeric": "tabular-nums"}),
                        dmc.Text(
                            diff_str,
                            size="10px",
                            fw=700,
                            style={"color": fill_color, "fontVariantNumeric": "tabular-nums"},
                        ),
                    ],
                    justify="flex-end",
                    gap=5,
                    wrap="nowrap",
                ),
                html.Div(
                    [
                        html.Div(className="scout-diverging-axis"),
                        html.Div(className="scout-diverging-fill", style=bar_style),
                    ],
                    className="scout-diverging-track",
                ),
            ],
            className="scout-pct-cell",
        ),
        style={"textAlign": "right"},
    )


def render_percentile_bar_track(label, score_val, raw_text=None):
    """
    Renders a horizontal percentile spectrum bar with a 50th-percentile peer reference tick.
    """
    try:
        val = max(0.0, min(100.0, float(score_val)))
    except (TypeError, ValueError):
        val = 50.0
    tier_info = get_percentile_tier(val)

    return dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Group(
                        [
                            dmc.Text(label, fw=600, size="13.5px", c="var(--scout-text-primary)"),
                            dmc.Badge(tier_info["tier"], color=tier_info["badge_color"], variant="light", size="xs"),
                        ],
                        gap="xs",
                        align="center",
                    ),
                    dmc.Group(
                        [
                            dmc.Text(raw_text, size="12px", c="var(--scout-text-muted)") if raw_text else html.Span(),
                            dmc.Text(
                                f"{val:.1f}",
                                fw=700,
                                size="15px",
                                style={"color": tier_info["color"], "fontVariantNumeric": "tabular-nums"},
                            ),
                        ],
                        gap="sm",
                        align="center",
                    ),
                ],
                justify="space-between",
                align="center",
                mb=6,
                wrap="wrap",
                gap="xs",
            ),
            html.Div(
                [
                    html.Div(
                        className="scout-bullet-fill",
                        style={"width": f"{val:.1f}%", "backgroundColor": tier_info["bar_color"]},
                    ),
                    html.Div(className="scout-bullet-peer-tick", title="50th Percentile Peer Baseline"),
                ],
                className="scout-bullet-track",
            ),
        ],
        className="scout-benchmark-row",
    )


def render_dossier_action_link(href, label="Profile →"):
    """Consistent compact button link to a player's profile."""
    return dcc.Link(
        dmc.Button(
            label,
            size="xs",
            variant="light",
            color="lime",
            style={"whiteSpace": "nowrap", "fontWeight": 600},
        ),
        href=href,
        style={"textDecoration": "none"},
    )


def create_empty_state(title="No Records Found", description="Try adjusting your filters or search terms.", icon=None):
    """Creates an editorial empty state block."""
    children = []
    if icon:
        children.append(dmc.Text(icon, style={"fontSize": "22px", "opacity": 0.55}))
    children.extend([
        dmc.Text(title, fw=600, size="sm", c="var(--scout-text-primary, #F0F2EB)", mt="xs" if icon else 0),
        dmc.Text(description, size="xs", c="var(--scout-text-muted, #969D94)", mt=4),
    ])
    return dmc.Box(
        children,
        style={
            "textAlign": "center",
            "padding": "36px 20px",
            "backgroundColor": "var(--scout-surface-primary, #191E19)",
            "border": "1px dashed var(--scout-border, #303830)",
            "borderRadius": "8px",
        },
    )


def position_percentile_warning():
    """Returns an analytical notice clarifying position-relative percentiles."""
    return dmc.Alert(
        "Analytical Notice: Attribute scores are position-relative percentiles (0–100) benchmarked against each player's positional peer cohort. Cross-position comparisons reflect relative standing within each cohort, not absolute statistical equivalence.",
        title="Position-Relative Percentile Benchmarking",
        color="gray",
        variant="outline",
        radius="sm",
        p="sm",
        style={"fontSize": "12px", "borderColor": "#303830", "backgroundColor": "#191E19"},
    )
