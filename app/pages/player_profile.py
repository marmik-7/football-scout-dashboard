import dash
from dash import html, dcc, callback, Input, Output, State
import dash_mantine_components as dmc
import pandas as pd
from urllib.parse import quote

from app.utils.data_loader import (
    load_data,
    get_player_by_name,
    get_all_player_names,
    get_position_averages,
    get_cluster_profile,
)
from app.utils.charts import build_radar_chart, build_pizza_chart
from app.utils.styling import (
    ATTRIBUTE_COLUMNS,
    POSITION_NAMES,
    get_percentile_tier,
    position_badge,
    create_page_header,
    create_workspace_band,
    render_percentile_bar_track,
    position_percentile_warning,
)
from app.utils.player_analysis import (
    get_player_strengths_and_weaknesses,
    get_recruitment_suitability_assessment,
)
from app.utils.metric_definitions import (
    get_metric_info,
    get_metric_label,
    get_role_metrics,
    get_sample_size_badge,
)
from app.utils.player_portraits import render_player_portrait
from app.utils.report_generator import build_player_scouting_report_pdf
from app.utils.similarity import find_similar_players

dash.register_page(__name__, path="/player-profile", name="Player Profile", title="Player Profile — TOUCHLINE")

DEFAULT_PLAYER = "Florian Wirtz"


def _safe_num(row, col, default=0.0):
    val = row.get(col, default)
    try:
        if pd.isna(val):
            return float(default)
        return float(val)
    except (TypeError, ValueError):
        return float(default)


def _metric_row_item(player, label, val_text, pct_col=None, metric_key=None, tooltip_fallback=None):
    """Renders a single clean editorial metric row with unit, percentile pill, and '?' definition tooltip."""
    info = get_metric_info(metric_key) if metric_key else {}
    desc = info.get("description") or tooltip_fallback or ""
    why = info.get("why_it_matters") or ""
    tooltip_body = f"{desc} — {why}" if (desc and why) else (desc or label)

    pct_el = html.Span()
    if pct_col and pct_col in player and pd.notna(player.get(pct_col)):
        pct_val = max(0.0, min(100.0, _safe_num(player, pct_col, 50.0)))
        tier = get_percentile_tier(pct_val)
        pct_el = dmc.Text(
            f"{pct_val:.0f}th",
            size="11px",
            fw=700 if pct_val >= 65 else 600,
            style={
                "color": tier["bar_color"] if pct_val >= 65 else "var(--tl-text-muted)",
                "fontVariantNumeric": "tabular-nums",
                "minWidth": "34px",
                "textAlign": "right",
            },
        )

    return dmc.Group(
        [
            dmc.Group(
                [
                    dmc.Text(label, size="xs", fw=500, c="var(--tl-text-secondary)"),
                    dmc.Tooltip(
                        html.Span(
                            "?",
                            style={
                                "display": "inline-flex",
                                "alignItems": "center",
                                "justifyContent": "center",
                                "width": "15px",
                                "height": "15px",
                                "borderRadius": "50%",
                                "border": "1px solid var(--tl-border)",
                                "color": "var(--tl-text-muted)",
                                "fontSize": "9.5px",
                                "fontWeight": 600,
                                "cursor": "help",
                            },
                        ),
                        label=tooltip_body,
                        multiline=True,
                        w=280,
                        withArrow=True,
                    ),
                ],
                gap=6,
                align="center",
                wrap="nowrap",
            ),
            dmc.Group(
                [
                    dmc.Text(
                        val_text,
                        size="xs",
                        fw=700,
                        c="var(--tl-text-primary)",
                        style={"fontVariantNumeric": "tabular-nums"},
                    ),
                    pct_el,
                ],
                gap="xs",
                align="center",
                wrap="nowrap",
            ),
        ],
        justify="space-between",
        align="center",
        wrap="nowrap",
        py=7,
        style={"borderBottom": "1px solid var(--tl-border-subtle)"},
    )


def _category_card(title, kicker, rows):
    return dmc.Box(
        [
            dmc.Text(kicker.upper(), className="scout-section-kicker"),
            dmc.Title(title, order=5, fw=600, mt=2, mb="xs", c="var(--tl-text-primary)"),
            html.Div(rows),
        ],
        className="tl-card",
        p="md",
        style={"height": "100%"},
    )


def _build_zone_distribution(player):
    """Builds verified 2024–25 Pitch Zone Touch Distribution from mutually exclusive possession touch columns."""
    def_pen = max(0.0, _safe_num(player, "Def Pen", 0.0))
    def_3rd_total = _safe_num(player, "Def 3rd_stats_possession", 0.0)
    def_3rd_out = max(0.0, def_3rd_total - def_pen)
    mid_3rd = max(0.0, _safe_num(player, "Mid 3rd_stats_possession", 0.0))
    att_pen = max(0.0, _safe_num(player, "Att Pen", 0.0))
    att_3rd_total = _safe_num(player, "Att 3rd_stats_possession", 0.0)
    att_3rd_out = max(0.0, att_3rd_total - att_pen)

    zone_sum = def_pen + def_3rd_out + mid_3rd + att_3rd_out + att_pen
    touches_total = _safe_num(player, "Touches", zone_sum)
    partial_zone_note = None
    if touches_total > 0 and (zone_sum < 0.88 * touches_total or att_pen > att_3rd_total):
        partial_zone_note = f"{int(zone_sum):,} zoned / {int(touches_total):,} total touches"
    else:
        partial_zone_note = f"{int(max(zone_sum, touches_total)):,} total touches"

    zones = [
        ("Def Pen", def_pen, "#5A6559"),
        ("Def 3rd", def_3rd_out, "#6EC4DB"),
        ("Mid 3rd", mid_3rd, "#969D94"),
        ("Att 3rd", att_3rd_out, "#6CD4A0"),
        ("Att Pen", att_pen, "#B8F34A"),
    ]

    if zone_sum <= 0:
        return dmc.Text("Touch zone distribution unavailable for this player.", size="xs", c="dimmed")

    segments = []
    legend_items = []
    for z_name, z_val, z_col in zones:
        pct = (z_val / zone_sum) * 100.0
        if pct > 0.5:
            segments.append(
                dmc.Tooltip(
                    html.Div(
                        className="tl-zone-segment",
                        style={"width": f"{pct:.2f}%", "backgroundColor": z_col},
                    ),
                    label=f"{z_name}: {int(z_val):,} touches ({pct:.1f}%)",
                    withArrow=True,
                )
            )
        legend_items.append(
            dmc.Box(
                [
                    dmc.Group(
                        [
                            html.Span(style={"width": "8px", "height": "8px", "borderRadius": "2px", "backgroundColor": z_col, "display": "inline-block"}),
                            dmc.Text(z_name, size="10.5px", c="var(--tl-text-muted)"),
                        ],
                        gap=5,
                        align="center",
                    ),
                    dmc.Text(
                        f"{pct:.1f}%",
                        size="xs",
                        fw=700,
                        c="var(--tl-text-primary)",
                        style={"fontVariantNumeric": "tabular-nums"},
                    ),
                ]
            )
        )

    return dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Text("2024–25 PITCH ZONE TOUCH DISTRIBUTION", className="scout-section-kicker"),
                    dmc.Text(
                        partial_zone_note,
                        size="11px",
                        c="var(--tl-text-muted)",
                        style={"fontVariantNumeric": "tabular-nums"},
                    ),
                ],
                justify="space-between",
                align="center",
                mb="xs",
            ),
            html.Div(segments, className="tl-zone-bar", style={"marginBottom": "10px"}),
            dmc.SimpleGrid(legend_items, cols={"base": 3, "sm": 5}, spacing="xs"),
        ],
        mt="md",
        pt="md",
        style={"borderTop": "1px solid var(--tl-border-subtle)"},
    )


def layout(player=None, **kwargs):
    all_names = get_all_player_names()
    initial_player = player if (player and player in all_names) else DEFAULT_PLAYER

    return dmc.Container(
        [
            create_page_header(
                eyebrow="PLAYER INTELLIGENCE",
                title="Player Profile",
                subtitle="Positional percentiles benchmarked within Big 5 2024–25 cohorts, pitch-zone touch footprints, and verified statistical context.",
                extra=dmc.Group(
                    [
                        dmc.Box(
                            [
                                dmc.Select(
                                    id="profile-player-select",
                                    placeholder="Select player...",
                                    data=[{"label": name, "value": name} for name in all_names],
                                    value=initial_player,
                                    searchable=True,
                                    size="sm",
                                    w={"base": "100%", "sm": 260},
                                ),
                            ],
                            style={"minWidth": 0, "flex": "1 1 220px"},
                        ),
                        dmc.Button(
                            "+ Shortlist",
                            id="profile-open-shortlist-btn",
                            variant="filled",
                            color="lime",
                            size="sm",
                        ),
                        dcc.Link(
                            dmc.Button("Compare", variant="outline", color="gray", size="sm"),
                            id="profile-compare-btn",
                            href=f"/player-comparison?player1={quote(str(initial_player))}",
                            style={"textDecoration": "none"},
                        ),
                        dcc.Link(
                            dmc.Button("Similar", variant="outline", color="gray", size="sm"),
                            id="profile-similar-btn",
                            href=f"/similar-players?player={quote(str(initial_player))}",
                            style={"textDecoration": "none"},
                        ),
                        dmc.Button(
                            "Download Report",
                            id="profile-export-pdf-btn",
                            variant="outline",
                            color="lime",
                            size="sm",
                        ),
                        dcc.Download(id="profile-download-pdf"),
                    ],
                    gap="xs",
                    wrap="wrap",
                    align="center",
                ),
            ),

            # Bookmark Modal
            dmc.Modal(
                id="profile-shortlist-modal",
                title=dmc.Text("Add Player to Shortlist", fw=700, size="md", c="var(--tl-text-primary)"),
                centered=True,
                size="md",
                opened=False,
                children=[
                    dmc.Text(id="profile-modal-player-title", fw=600, size="sm", c="var(--tl-text-primary)", mb="xs"),
                    dmc.Select(
                        id="profile-modal-tier",
                        label="Shortlist Tier",
                        data=[
                            {"value": "A-List Target", "label": "A-List Target"},
                            {"value": "Primary Alternative", "label": "Primary Alternative"},
                            {"value": "Watchlist / Monitor", "label": "Watchlist / Monitor"},
                            {"value": "U23 Development", "label": "U23 Development"},
                        ],
                        value="A-List Target",
                        size="sm",
                        mb="sm",
                    ),
                    dmc.Textarea(
                        id="profile-modal-notes",
                        label="Notes",
                        placeholder="Add tactical context or match observation notes...",
                        minRows=3,
                        size="sm",
                        mb="md",
                    ),
                    html.Div(id="profile-shortlist-feedback"),
                    dmc.Group(
                        [
                            dmc.Button("Cancel", id="profile-modal-cancel", variant="subtle", color="gray", size="xs"),
                            dmc.Button("Save to Shortlist", id="profile-modal-submit", variant="filled", color="lime", size="xs"),
                        ],
                        justify="flex-end",
                    ),
                ],
            ),

            # A + B: Player Hero & Identity Ledger
            html.Div(id="profile-header-banner"),

            dmc.Space(h=18),

            # D: Performance Visualizations + 7D Spectrum + Touch Zones
            dmc.Grid(
                [
                    dmc.GridCol(
                        create_workspace_band(
                            [
                                html.Div(
                                    dcc.Graph(
                                        id="profile-radar-chart",
                                        config={"displayModeBar": False},
                                        style={"minHeight": "380px"},
                                    ),
                                    className="scout-chart-container",
                                ),
                                html.Div(id="profile-chart-note"),
                            ],
                            kicker="PERCENTILE PROFILE",
                            title="Positional Footprint",
                            extra_header=dmc.SegmentedControl(
                                id="profile-chart-type-toggle",
                                data=[
                                    {"label": "12-Slice Pizza", "value": "pizza"},
                                    {"label": "7D Radar", "value": "radar"},
                                ],
                                value="pizza",
                                size="xs",
                            ),
                            className="scout-surface-panel",
                            style={"height": "100%"},
                        ),
                        span={"base": 12, "lg": 6},
                    ),
                    dmc.GridCol(
                        create_workspace_band(
                            html.Div(id="profile-attributes-breakdown"),
                            kicker="0–100 PEER SPECTRUM & PITCH ZONES",
                            title="Positional Dimensions & Territory",
                            className="scout-surface-panel",
                            style={"height": "100%"},
                        ),
                        span={"base": 12, "lg": 6},
                    ),
                ],
                gap="md",
            ),

            dmc.Space(h=20),

            # E + F + G: Playing Style, Strengths & Watch-outs, Top-4 Similar Players
            html.Div(id="profile-scouting-summary"),

            dmc.Space(h=20),

            # C + H: Six Performance Categories + Tabbed Season Ledger
            create_workspace_band(
                html.Div(id="profile-stats-grid"),
                kicker="2024–25 STATISTICAL RECORD",
                title="Performance Breakdown & Season Ledger",
                subtitle="Hover any metric for plain-English context. Switch cleanly between Per-90 rates and Season Totals.",
                extra_header=dmc.SegmentedControl(
                    id="profile-metric-mode",
                    data=[
                        {"label": "Per 90 Rates", "value": "per90"},
                        {"label": "Season Totals", "value": "total"},
                    ],
                    value="per90",
                    size="xs",
                ),
            ),

            dmc.Space(h=10),
            position_percentile_warning(),
        ],
        fluid=True,
        p=0,
    )


# --------------------------------------------------
# CALLBACKS
# --------------------------------------------------

@callback(
    Output("profile-header-banner", "children"),
    Output("profile-radar-chart", "figure"),
    Output("profile-chart-note", "children"),
    Output("profile-attributes-breakdown", "children"),
    Output("profile-scouting-summary", "children"),
    Output("profile-stats-grid", "children"),
    Output("profile-compare-btn", "href"),
    Output("profile-similar-btn", "href"),
    Input("profile-player-select", "value"),
    Input("profile-metric-mode", "value"),
    Input("profile-chart-type-toggle", "value"),
    Input("theme-store", "data"),
)
def update_player_profile(selected_name, metric_mode="per90", chart_type="pizza", theme="dark", **kwargs):
    theme = theme or "dark"
    df_all = load_data()
    player = get_player_by_name(selected_name)
    if player is None:
        player = get_player_by_name(DEFAULT_PLAYER)

    unique_id = player["Player_Unique"]
    name = player["Player"]
    club = player["Squad"]
    comp = player.get("Comp_Clean", "Big 5")
    pos = player["Pos"]
    raw_pos = player.get("Pos_Raw", pos)
    pos_name = POSITION_NAMES.get(pos, pos)
    subrole = player.get("SubRole", "Tactical Specialist")
    nation = player.get("Nation_Display", player["Nation_Clean"])
    age = int(_safe_num(player, "Age", 0))
    born = int(_safe_num(player, "Born", 0))
    mp = int(_safe_num(player, "MP", 0))
    starts = int(_safe_num(player, "Starts", 0))
    minutes = int(_safe_num(player, "Min", 0))
    n90s = (minutes / 90.0) if minutes > 0 else 0.0
    cluster_id = int(_safe_num(player, "PlayingStyle_Cluster", 0))
    cluster_prof = get_cluster_profile(pos, cluster_id)
    style_name = cluster_prof["name"]

    cohort_n = int((df_all["Pos"] == pos).sum())
    sample_badge = get_sample_size_badge(minutes)

    scores_map = {attr: _safe_num(player, col, 50.0) for attr, col in ATTRIBUTE_COLUMNS.items()}
    top_attr, top_score = max(scores_map.items(), key=lambda x: x[1])
    top_tier = get_percentile_tier(top_score)

    # --------------------------------------------------
    # A & B. PLAYER HERO & IDENTITY LEDGER
    # --------------------------------------------------
    ledger_items = [
        ("Age", f"{age} (b. {born})" if born else str(age)),
        ("Position", f"{pos_name} ({str(raw_pos).replace(',', ' / ')})" if raw_pos and str(raw_pos) != str(pos) else pos_name),
        ("Sub-Role", subrole),
        ("Club", club),
        ("League", comp),
        ("Nationality", nation),
        ("Matches", str(mp)),
        ("Starts", str(starts)),
        ("Minutes", f"{minutes:,}"),
        ("90s Equivalent", f"{n90s:.1f}"),
    ]

    header = dmc.Box(
        [
            dmc.Group(
                [
                    render_player_portrait(unique_id, width=176, height=220, radius=10, aspect="4:5"),
                    dmc.Box(
                        [
                            dmc.Text(
                                f"{comp} · {club}".upper(),
                                className="scout-section-kicker",
                                style={"color": "var(--tl-accent)"},
                                mb=4,
                            ),
                            dmc.Title(
                                name,
                                order=1,
                                className="tl-display-title",
                                style={"fontSize": "clamp(30px, 3.3vw, 44px)"},
                                mb="xs",
                            ),
                            dmc.Group(
                                [
                                    position_badge(pos, subrole, size="sm"),
                                    dmc.Badge(style_name, color="lime", variant="light", size="sm"),
                                    *([sample_badge] if sample_badge else []),
                                ],
                                gap="xs",
                                wrap="wrap",
                                mb=6,
                            ),
                            dmc.Text(
                                [
                                    "Strongest dimension: ",
                                    html.Span(
                                        f"{top_attr} ({top_score:.0f}th pct vs {cohort_n} Big 5 {pos_name})",
                                        style={"color": top_tier["bar_color"], "fontWeight": 600, "fontVariantNumeric": "tabular-nums"},
                                    ),
                                ],
                                size="xs",
                                c="var(--tl-text-secondary)",
                                mb="md",
                            ),
                            dmc.SimpleGrid(
                                [
                                    dmc.Box(
                                        [
                                            dmc.Text(k.upper(), className="scout-section-kicker"),
                                            dmc.Text(
                                                v,
                                                size="xs",
                                                fw=600,
                                                c="var(--tl-text-primary)",
                                                mt=2,
                                                style={"fontVariantNumeric": "tabular-nums"},
                                            ),
                                        ],
                                        pt=6,
                                        style={"borderTop": "1px solid var(--tl-border-subtle)"},
                                    )
                                    for k, v in ledger_items
                                ],
                                cols={"base": 2, "xs": 3, "md": 5},
                                spacing="sm",
                            ),
                        ],
                        style={"flex": "1 1 320px", "minWidth": 0},
                    ),
                ],
                gap="lg",
                align="center",
                wrap="wrap",
            ),
        ],
        className="tl-spotlight",
    )

    # --------------------------------------------------
    # D. PIZZA / RADAR CHART & 7D SPECTRUM + PITCH ZONES
    # --------------------------------------------------
    if chart_type == "pizza":
        chart_fig = build_pizza_chart(player, height=390, theme=theme)
        chart_note = dmc.Text(
            f"0–100 positional scale across 12 attacking, progression, and pAdj defending slices (cohort: {cohort_n} {pos_name}).",
            size="11.5px",
            c="var(--tl-text-muted)",
            mt="xs",
            style={"textAlign": "center"},
        )
    else:
        pos_avgs = get_position_averages(pos)
        chart_fig = build_radar_chart([player], include_position_avg=True, position_avg_scores=pos_avgs, height=390, theme=theme)
        chart_note = dmc.Text(
            f"7-axis percentile footprint vs Big 5 {pos_name} position average (dashed baseline · n={cohort_n}).",
            size="11.5px",
            c="var(--tl-text-muted)",
            mt="xs",
            style={"textAlign": "center"},
        )

    sorted_dims = sorted(scores_map.items(), key=lambda x: x[1], reverse=True)
    top_two = ", ".join(f"{k} ({v:.0f}th)" for k, v in sorted_dims[:2])
    low_dim, low_val = sorted_dims[-1]
    spectrum_interpretation = (
        f"Stands out among Big 5 {pos_name} in {top_two}. "
        f"{'Broad multi-phase balance with no clear below-median weakness.' if low_val >= 50 else f'Relative gap vs positional median appears in {low_dim} ({low_val:.0f}th pct).'}"
    )

    attributes_breakdown = dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Text(f"Benchmarked vs {cohort_n} {pos_name}", size="11.5px", fw=600, c="var(--tl-text-secondary)"),
                    dmc.Text("Vertical line = 50th pct median", size="11px", c="var(--tl-text-muted)"),
                ],
                justify="space-between",
                mb="xs",
                wrap="wrap",
                gap="xs",
            ),
            *[
                render_percentile_bar_track(attr, scores_map[attr], raw_text=get_percentile_tier(scores_map[attr])["tier"])
                for attr in ATTRIBUTE_COLUMNS.keys()
            ],
            dmc.Text(
                spectrum_interpretation,
                size="12px",
                c="var(--tl-text-secondary)",
                mt="sm",
                style={"lineHeight": 1.45},
            ),
            _build_zone_distribution(player),
        ]
    )

    # --------------------------------------------------
    # E + F + G. PLAYING STYLE, STRENGTHS & WATCH-OUTS, SIMILAR PLAYERS
    # --------------------------------------------------
    strengths, weaknesses = get_player_strengths_and_weaknesses(player)
    assessment = get_recruitment_suitability_assessment(player)

    style_panel = dmc.Box(
        [
            dmc.Text("PLAYING STYLE ARCHETYPE", className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
            dmc.Title(style_name, order=3, className="tl-display-title", style={"fontSize": "28px"}, mt=4, mb="xs"),
            dmc.Text(cluster_prof["summary"], size="sm", c="var(--tl-text-secondary)", mb="sm", style={"lineHeight": 1.5}),
            dmc.Text("DEFINING CLUSTER TRAITS", className="scout-section-kicker", mb=6),
            dmc.Group(
                [dmc.Badge(t, color="gray", variant="outline", size="sm") for t in cluster_prof["traits"]],
                gap="xs",
                mb="sm",
            ),
            dmc.Box(
                [
                    dmc.Text("TACTICAL TAKEAWAY", className="scout-section-kicker", mb=4),
                    dmc.Text(cluster_prof["interpretation"], size="xs", c="var(--tl-text-primary)", style={"lineHeight": 1.5}),
                ],
                p="sm",
                style={
                    "backgroundColor": "var(--tl-surface-secondary)",
                    "border": "1px solid var(--tl-border-subtle)",
                    "borderRadius": "6px",
                },
            ),
        ],
        className="scout-surface-panel",
        style={"height": "100%"},
    )

    strength_items = [
        dmc.Box(
            [
                dmc.Group(
                    [
                        dmc.Text(s.get("attribute", "Strength"), size="xs", fw=600, c="var(--tl-text-primary)"),
                        dmc.Badge(f"{float(s.get('score', 50)):.0f}th", size="xs", color="lime", variant="light"),
                    ],
                    justify="space-between",
                ),
                dmc.Text(s.get("scout_note", ""), size="11.5px", c="var(--tl-text-muted)", mt=2),
            ],
            pb=6,
            mb=6,
            style={"borderBottom": "1px solid var(--tl-border-subtle)"},
        )
        for s in strengths
    ] or [dmc.Text("Balanced profile with no single extreme statistical spike above peers.", size="xs", c="dimmed")]

    watchout_items = [
        dmc.Text(f"• {c}", size="xs", c="var(--tl-text-secondary)", mb=5, style={"lineHeight": 1.45})
        for c in assessment.get("concerns", [])[:3]
    ]

    analysis_panel = dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Box(
                        [
                            dmc.Text("STATISTICAL OBSERVATIONS", className="scout-section-kicker"),
                            dmc.Title("RECRUITMENT SUITABILITY ASSESSMENT", order=5, fw=600, mt=2, c="var(--tl-text-primary)"),
                        ]
                    ),
                    dmc.Badge(assessment.get("sample_size_status", "Qualified"), color="yellow" if minutes < 900 else "lime", variant="outline", size="xs"),
                ],
                justify="space-between",
                align="center",
                mb="sm",
            ),
            dmc.SimpleGrid(
                [
                    dmc.Box(
                        [
                            dmc.Text("Strengths & Statistical Attractions", size="xs", fw=700, c="var(--tl-accent)", mb="xs"),
                            *strength_items,
                            *[
                                dmc.Text(f"• {a}", size="11.5px", c="var(--tl-text-secondary)", mb=4, style={"lineHeight": 1.4})
                                for a in assessment.get("attractions", [])[:2]
                            ],
                        ]
                    ),
                    dmc.Box(
                        [
                            dmc.Text("Watch-outs & Context", size="xs", fw=700, c="var(--tl-below)", mb="xs"),
                            *watchout_items,
                            dmc.Text("Recommended Next Scouting Steps", size="xs", fw=700, c="var(--tl-text-primary)", mt="sm", mb=6),
                            *[
                                dmc.Text(f"→ {act}", size="11.5px", c="var(--tl-text-muted)", mb=4, style={"lineHeight": 1.4})
                                for act in assessment.get("scouting_actions", [])[:2]
                            ],
                        ]
                    ),
                ],
                cols={"base": 1, "sm": 2},
                spacing="md",
            ),
            dmc.Text(
                assessment.get("disclaimer", ""),
                size="10.5px",
                c="var(--tl-text-muted)",
                mt="sm",
                pt="xs",
                style={"borderTop": "1px solid var(--tl-border-subtle)", "lineHeight": 1.4},
            ),
        ],
        className="scout-surface-panel",
        style={"height": "100%"},
    )

    # Top-4 Similar Players Strip
    sim_df = find_similar_players(unique_id, subrole_filter=subrole, top_n=4)
    if sim_df.empty:
        sim_df = find_similar_players(unique_id, top_n=4)

    sim_cards = []
    for _, srow in sim_df.iterrows():
        s_uid = srow["Player_Unique"]
        sim_score = _safe_num(srow, "Similarity_Pct", 0.0)
        sim_cards.append(
            dmc.Box(
                [
                    dmc.Group(
                        [
                            render_player_portrait(s_uid, width=48, height=60, radius=6, aspect="4:5"),
                            dmc.Box(
                                [
                                    dmc.Text(srow["Player"], size="xs", fw=600, c="var(--tl-text-primary)", truncate="end"),
                                    dmc.Text(f"{srow['Squad']} · Age {int(_safe_num(srow, 'Age', 0))}", size="11px", c="var(--tl-text-muted)", truncate="end"),
                                    dmc.Group(
                                        [
                                            dmc.Badge(f"{sim_score:.1f}% match", size="xs", color="lime", variant="light"),
                                            dmc.Text(srow.get("SubRole", srow["Pos"]), size="10.5px", c="var(--tl-text-muted)"),
                                        ],
                                        gap=6,
                                        mt=4,
                                    ),
                                ],
                                style={"flex": 1, "minWidth": 0},
                            ),
                        ],
                        gap="sm",
                        align="center",
                        wrap="nowrap",
                        mb="xs",
                    ),
                    dmc.Group(
                        [
                            dcc.Link(
                                dmc.Text("Profile →", size="11px", fw=600, c="var(--tl-accent)"),
                                href=f"/player-profile?player={quote(str(s_uid))}",
                                style={"textDecoration": "none"},
                            ),
                            dcc.Link(
                                dmc.Text("Compare", size="11px", fw=500, c="var(--tl-text-muted)"),
                                href=f"/player-comparison?player1={quote(str(unique_id))}&player2={quote(str(s_uid))}",
                                style={"textDecoration": "none"},
                            ),
                        ],
                        justify="space-between",
                    ),
                ],
                className="tl-card tl-card-interactive",
                p="sm",
            )
        )

    scouting_summary = dmc.Box(
        [
            dmc.Grid(
                [
                    dmc.GridCol(style_panel, span={"base": 12, "lg": 5}),
                    dmc.GridCol(analysis_panel, span={"base": 12, "lg": 7}),
                ],
                gap="md",
                mb="lg",
            ),
            create_workspace_band(
                dmc.SimpleGrid(sim_cards, cols={"base": 1, "xs": 2, "lg": 4}, spacing="sm")
                if sim_cards
                else dmc.Text("No similar role peers found.", size="xs", c="dimmed"),
                kicker="7D COSINE SIMILARITY",
                title=f"Most Similar Players ({subrole})",
                extra_header=dcc.Link(
                    dmc.Button("Explore All Similar →", size="xs", variant="subtle", color="lime"),
                    href=f"/similar-players?player={quote(str(unique_id))}",
                    style={"textDecoration": "none"},
                ),
            ),
        ]
    )

    # --------------------------------------------------
    # C & H. SIX PERFORMANCE CATEGORIES + SEASON LEDGER
    # --------------------------------------------------
    is_per90 = (metric_mode == "per90")
    suffix_label = "/90" if is_per90 else ""

    def fmt_rate(per90_col, tot_col, dec=2, unit=""):
        col = per90_col if is_per90 else tot_col
        val = _safe_num(player, col, 0.0)
        u = f"{unit}{suffix_label}" if unit else suffix_label
        if not is_per90 and dec == 2 and col in ("Gls", "Ast", "Sh", "KP", "PrgP", "PrgC", "Touches", "Rec", "Succ", "Mis", "Dis", "Tkl_pAdj", "Int_pAdj", "Clr_pAdj", "Recov_pAdj", "SCA", "GCA", "1/3", "PPA", "CPA", "PrgR"):
            return f"{val:.0f}{(' ' + u).rstrip()}" if not u else f"{val:.0f} {u}"
        return f"{val:.{dec}f}{(' ' + u).strip() if u else ''}"

    shots_total = int(_safe_num(player, "Sh", 0))
    sot_raw = player.get("SoT%")
    sot_text = f"{float(sot_raw):.1f}%" if (shots_total > 0 and pd.notna(sot_raw)) else "— (0 shots)"
    npxg_sh_text = f"{_safe_num(player, 'npxG/Sh'):.3f}" if shots_total > 0 else "— (0 shots)"

    aerial_won = int(_safe_num(player, "Won", 0))
    aerial_lost = int(_safe_num(player, "Lost_stats_misc", 0))
    aerial_total = aerial_won + aerial_lost
    won_pct_text = f"{_safe_num(player, 'Won%'):.1f}% ({aerial_won}W/{aerial_lost}L)" if aerial_total > 0 else "— (0 contested)"

    role_metrics = get_role_metrics(subrole, pos)
    role_focus_labels = [get_metric_label(m, "scout") for m in role_metrics[:3]]

    cat_scoring = _category_card(
        "Scoring",
        "FINISHING & SHOT QUALITY",
        [
            _metric_row_item(player, "Goals", fmt_rate("Gls_per90", "Gls", 2), "Gls_per90_pct", "Gls_per90"),
            _metric_row_item(player, "Shots", fmt_rate("Sh_per90", "Sh", 2), "Sh_per90_pct", "Sh_per90"),
            _metric_row_item(player, "Expected Goals (xG)", fmt_rate("xG_per90", "xG", 2), None, "xG_per90" if is_per90 else "xG"),
            _metric_row_item(player, "Non-Penalty xG", fmt_rate("npxG_per90", "npxG", 2), "npxG_per90_pct", "npxG_per90"),
            _metric_row_item(player, "Chance Quality (npxG/Sh)", npxg_sh_text, "npxG/Sh_pct" if shots_total > 0 else None, "npxG/Sh"),
            _metric_row_item(player, "Goals minus xG", f"{_safe_num(player, 'G-xG'):+.2f} goals", "G-xG_pct" if shots_total > 0 else None, "G-xG"),
        ],
    )

    cat_creation = _category_card(
        "Chance Creation",
        "FINAL BALL & THREAT",
        [
            _metric_row_item(player, "Assists", fmt_rate("Ast_per90", "Ast", 2), "Ast_per90_pct", "Ast_per90"),
            _metric_row_item(player, "Expected Assists (xA)", fmt_rate("xA_per90", "xA", 2), "xA_per90_pct", "xA_per90"),
            _metric_row_item(player, "Key Passes", fmt_rate("KP_per90", "KP", 2), "KP_per90_pct", "KP_per90"),
            _metric_row_item(player, "Shot-Creating Actions", fmt_rate("SCA_per90", "SCA", 2), "SCA_per90_pct", "SCA_per90"),
            _metric_row_item(player, "Goal-Creating Actions", fmt_rate("GCA_per90", "GCA", 2), "GCA_per90_pct", "GCA_per90"),
        ],
    )

    cat_possession = _category_card(
        "Possession",
        "SECURITY & CONTROL",
        [
            _metric_row_item(player, "Pass Completion %", f"{_safe_num(player, 'Cmp%'):.1f}%", "Cmp%_pct", "Cmp%"),
            _metric_row_item(player, "Touches", fmt_rate("Touches_per90", "Touches", 1), "Touches_per90_pct", None, "Total on-ball events recorded per 90 or season."),
            _metric_row_item(player, "Passes Received", fmt_rate("Rec_per90", "Rec", 1), "Rec_per90_pct", None, "Completed passes successfully controlled from teammates."),
            _metric_row_item(player, "Passes Comp / Att", f"{int(_safe_num(player, 'Cmp')):,} / {int(_safe_num(player, 'Att')):,}", None, None, "Season completed passes vs total attempts."),
            _metric_row_item(player, "Miscontrols", fmt_rate("Mis_per90", "Mis", 2), "Mis_per90_pct", "Mis_per90"),
            _metric_row_item(player, "Dispossessed", fmt_rate("Dis_per90", "Dis", 2), "Dis_per90_pct", "Dis_per90"),
        ],
    )

    cat_progression = _category_card(
        "Progression",
        "LINE-BREAKING ADVANCE",
        [
            _metric_row_item(player, "Progressive Passes", fmt_rate("PrgP_per90", "PrgP", 2), "PrgP_per90_pct", "PrgP_per90"),
            _metric_row_item(player, "Progressive Carries", fmt_rate("PrgC_per90", "PrgC", 2), "PrgC_per90_pct", "PrgC_per90"),
            _metric_row_item(player, "Successful Take-Ons", fmt_rate("Succ_per90", "Succ", 2), "Succ_per90_pct", "Succ_per90"),
            _metric_row_item(player, "Passes into Penalty Area", fmt_rate("PPA_per90", "PPA", 2), "PPA_per90_pct", "PPA_per90"),
            _metric_row_item(player, "Carries into Penalty Area", fmt_rate("CPA_per90", "CPA", 2), "CPA_per90_pct", "CPA_per90"),
            _metric_row_item(
                player,
                "Passes into Final 3rd",
                f"{(_safe_num(player, '1/3') / n90s if (is_per90 and n90s > 0) else _safe_num(player, '1/3')):.2f}{suffix_label}" if is_per90 else f"{int(_safe_num(player, '1/3'))}",
                None,
                None,
                "Completed passes entering the attacking third.",
            ),
        ],
    )

    cat_defending = _category_card(
        "Defending",
        "POSSESSION-ADJUSTED WORK",
        [
            _metric_row_item(player, "pAdj Tackles", fmt_rate("Tkl_pAdj_per90", "Tkl_pAdj", 2), "Tkl_pAdj_per90_pct", "Tkl_pAdj_per90"),
            _metric_row_item(player, "pAdj Interceptions", fmt_rate("Int_pAdj_per90", "Int_pAdj", 2), "Int_pAdj_per90_pct", "Int_pAdj_per90"),
            _metric_row_item(player, "pAdj Clearances", fmt_rate("Clr_pAdj_per90", "Clr_pAdj", 2), "Clr_pAdj_per90_pct", "Clr_pAdj_per90"),
            _metric_row_item(player, "pAdj Ball Recoveries", fmt_rate("Recov_pAdj_per90", "Recov_pAdj", 2), "Recov_pAdj_per90_pct", "Recov_pAdj_per90"),
            _metric_row_item(player, "Aerial Duel Win %", won_pct_text, "Won%_pct" if aerial_total > 0 else None, "Won%"),
            _metric_row_item(player, "Yellow / Red Cards", f"{int(_safe_num(player, 'CrdY'))}Y / {int(_safe_num(player, 'CrdR'))}R", None, None, "Disciplinary cautions and dismissals logged."),
        ],
    )

    mins_per_match = (minutes / mp) if mp > 0 else 0.0
    cat_availability = _category_card(
        "Availability",
        "MINUTES & WORKLOAD",
        [
            _metric_row_item(player, "Matches Played", f"{mp}", None, None, "Total league appearances in 2024–25."),
            _metric_row_item(player, "Matches Started", f"{starts}", None, None, "Matches named in the starting XI."),
            _metric_row_item(player, "Total Minutes", f"{minutes:,} mins", None, None, "Verified Big 5 league minutes played."),
            _metric_row_item(player, "90s Equivalent", f"{n90s:.1f} × 90m", None, None, "Exact minutes played divided by 90."),
            _metric_row_item(player, "Minutes per Match", f"{mins_per_match:.0f} mins", None, None, "Average minutes played per appearance."),
        ],
    )

    role_banner = dmc.Group(
        [
            dmc.Group(
                [
                    dmc.Text("ROLE-TAILORED METRICS", size="11px", fw=700, c="var(--tl-accent)", style={"letterSpacing": "0.06em"}),
                    dmc.Badge(subrole, color="lime", variant="outline", size="xs"),
                ],
                gap="xs",
            ),
            dmc.Text(
                f"Primary focus for {subrole}: {', '.join(role_focus_labels)}. Defending uses pAdj Defending Actions; percentiles always benchmark per-90 rates within the {pos_name} cohort.",
                size="11.5px",
                c="var(--tl-text-muted)",
            ),
        ],
        justify="space-between",
        align="center",
        wrap="wrap",
        gap="xs",
        p="xs",
        mb="md",
        style={
            "backgroundColor": "var(--tl-surface-secondary)",
            "border": "1px solid var(--tl-border-subtle)",
            "borderRadius": "6px",
        },
    )

    def _ledger_table(rows_list):
        return html.Div(
            dmc.Table(
                [
                    dmc.TableThead(
                        dmc.TableTr([
                            dmc.TableTh("Statistic"),
                            dmc.TableTh("Season Total", style={"textAlign": "right"}),
                            dmc.TableTh("Per 90", style={"textAlign": "right"}),
                            dmc.TableTh("Positional Pct", style={"textAlign": "right"}),
                        ])
                    ),
                    dmc.TableTbody([
                        dmc.TableTr([
                            dmc.TableTd(dmc.Text(lbl, size="xs", fw=500)),
                            dmc.TableTd(dmc.Text(tot_str, size="xs", fw=600, style={"fontVariantNumeric": "tabular-nums"}), style={"textAlign": "right"}),
                            dmc.TableTd(dmc.Text(p90_str, size="xs", c="var(--tl-text-secondary)", style={"fontVariantNumeric": "tabular-nums"}), style={"textAlign": "right"}),
                            dmc.TableTd(dmc.Text(pct_str, size="xs", fw=600, c="var(--tl-accent)" if pct_str != "—" else "var(--tl-text-muted)", style={"fontVariantNumeric": "tabular-nums"}), style={"textAlign": "right"}),
                        ])
                        for lbl, tot_str, p90_str, pct_str in rows_list
                    ]),
                ],
                className="scout-compact-table",
            ),
            className="scout-table-scroll",
        )

    def _pct_s(col):
        return f"{_safe_num(player, col):.0f}th" if (col and col in player and pd.notna(player.get(col))) else "—"

    stats_grid = dmc.Box(
        [
            role_banner,
            dmc.Tabs(
                [
                    dmc.TabsList(
                        [
                            dmc.TabsTab("6 Performance Categories", value="categories"),
                            dmc.TabsTab("Complete Season Ledger", value="ledger"),
                        ],
                        mb="md",
                    ),
                    dmc.TabsPanel(
                        dmc.SimpleGrid(
                            [cat_scoring, cat_creation, cat_possession, cat_progression, cat_defending, cat_availability],
                            cols={"base": 1, "md": 2, "xl": 3},
                            spacing="md",
                        ),
                        value="categories",
                    ),
                    dmc.TabsPanel(
                        _ledger_table([
                            ("Goals", f"{int(_safe_num(player, 'Gls'))}", f"{_safe_num(player, 'Gls_per90'):.2f}", _pct_s("Gls_per90_pct")),
                            ("Expected Goals (xG)", f"{_safe_num(player, 'xG'):.2f}", f"{_safe_num(player, 'xG_per90'):.2f}", "—"),
                            ("Non-Penalty xG", f"{_safe_num(player, 'npxG'):.2f}", f"{_safe_num(player, 'npxG_per90'):.2f}", _pct_s("npxG_per90_pct")),
                            ("Shots / SoT%", f"{shots_total} ({sot_text})", f"{_safe_num(player, 'Sh_per90'):.2f}", _pct_s("Sh_per90_pct")),
                            ("Shot Quality (npxG/Sh)", npxg_sh_text, "—", _pct_s("npxG/Sh_pct") if shots_total > 0 else "—"),
                            ("Goals minus xG", f"{_safe_num(player, 'G-xG'):+.2f}", "—", _pct_s("G-xG_pct") if shots_total > 0 else "—"),
                            ("Assists", f"{int(_safe_num(player, 'Ast'))}", f"{_safe_num(player, 'Ast_per90'):.2f}", _pct_s("Ast_per90_pct")),
                            ("Expected Assists (xA)", f"{_safe_num(player, 'xA'):.2f}", f"{_safe_num(player, 'xA_per90'):.2f}", _pct_s("xA_per90_pct")),
                            ("Key Passes", f"{int(_safe_num(player, 'KP'))}", f"{_safe_num(player, 'KP_per90'):.2f}", _pct_s("KP_per90_pct")),
                            ("Shot-Creating Actions", f"{int(_safe_num(player, 'SCA'))}", f"{_safe_num(player, 'SCA_per90'):.2f}", _pct_s("SCA_per90_pct")),
                            ("Passes Completed / Att", f"{int(_safe_num(player, 'Cmp')):,} / {int(_safe_num(player, 'Att')):,}", f"{_safe_num(player, 'Cmp%'):.1f}%", _pct_s("Cmp%_pct")),
                            ("Touches / Passes Received", f"{int(_safe_num(player, 'Touches')):,} / {int(_safe_num(player, 'Rec')):,}", f"{_safe_num(player, 'Touches_per90'):.1f} / {_safe_num(player, 'Rec_per90'):.1f}", _pct_s("Touches_per90_pct")),
                            ("Progressive Passes / Carries", f"{int(_safe_num(player, 'PrgP'))} / {int(_safe_num(player, 'PrgC'))}", f"{_safe_num(player, 'PrgP_per90'):.2f} / {_safe_num(player, 'PrgC_per90'):.2f}", f"{_pct_s('PrgP_per90_pct')} / {_pct_s('PrgC_per90_pct')}"),
                            ("Successful Take-Ons", f"{int(_safe_num(player, 'Succ'))}", f"{_safe_num(player, 'Succ_per90'):.2f}", _pct_s("Succ_per90_pct")),
                            ("Passes / Carries into Box", f"{int(_safe_num(player, 'PPA'))} / {int(_safe_num(player, 'CPA'))}", f"{_safe_num(player, 'PPA_per90'):.2f} / {_safe_num(player, 'CPA_per90'):.2f}", _pct_s("PPA_per90_pct")),
                            ("pAdj Tackles / Interceptions", f"{_safe_num(player, 'Tkl_pAdj'):.1f} / {_safe_num(player, 'Int_pAdj'):.1f}", f"{_safe_num(player, 'Tkl_pAdj_per90'):.2f} / {_safe_num(player, 'Int_pAdj_per90'):.2f}", f"{_pct_s('Tkl_pAdj_per90_pct')} / {_pct_s('Int_pAdj_per90_pct')}"),
                            ("pAdj Clearances / Recoveries", f"{_safe_num(player, 'Clr_pAdj'):.1f} / {_safe_num(player, 'Recov_pAdj'):.1f}", f"{_safe_num(player, 'Clr_pAdj_per90'):.2f} / {_safe_num(player, 'Recov_pAdj_per90'):.2f}", f"{_pct_s('Clr_pAdj_per90_pct')} / {_pct_s('Recov_pAdj_per90_pct')}"),
                            ("Aerial Duels (Won% / Total)", won_pct_text, f"{_safe_num(player, 'Won_per90'):.2f}", _pct_s("Won%_pct") if aerial_total > 0 else "—"),
                            ("Miscontrols / Dispossessed", f"{int(_safe_num(player, 'Mis'))} / {int(_safe_num(player, 'Dis'))}", f"{_safe_num(player, 'Mis_per90'):.2f} / {_safe_num(player, 'Dis_per90'):.2f}", f"{_pct_s('Mis_per90_pct')} / {_pct_s('Dis_per90_pct')}"),
                            ("Fouls / Cards", f"{int(_safe_num(player, 'Fls'))} ({int(_safe_num(player, 'CrdY'))}Y/{int(_safe_num(player, 'CrdR'))}R)", f"{(_safe_num(player, 'Fls')/n90s if n90s else 0):.2f}", "—"),
                        ]),
                        value="ledger",
                    ),
                ],
                value="categories",
            ),
        ]
    )

    compare_href = f"/player-comparison?player1={quote(str(unique_id))}"
    similar_href = f"/similar-players?player={quote(str(unique_id))}"

    return (
        header,
        chart_fig,
        chart_note,
        attributes_breakdown,
        scouting_summary,
        stats_grid,
        compare_href,
        similar_href,
    )


# --------------------------------------------------
# SHORTLIST BOOKMARKING CALLBACKS
# --------------------------------------------------

@callback(
    Output("profile-shortlist-modal", "opened"),
    Output("profile-modal-player-title", "children"),
    Input("profile-open-shortlist-btn", "n_clicks"),
    Input("profile-modal-cancel", "n_clicks"),
    State("profile-player-select", "value"),
    prevent_initial_call=True,
)
def toggle_profile_shortlist_modal(open_clicks, cancel_clicks, selected_name):
    ctx = dash.callback_context
    if not ctx.triggered:
        return False, ""
    button_id = ctx.triggered_id
    if button_id == "profile-open-shortlist-btn":
        player = get_player_by_name(selected_name)
        title = f"Player: {player['Player']} ({player['Squad']} · {player.get('SubRole', player['Pos'])})" if player is not None else ""
        return True, title
    return False, ""


@callback(
    Output("scout-shortlists", "data", allow_duplicate=True),
    Output("profile-shortlist-feedback", "children"),
    Input("profile-modal-submit", "n_clicks"),
    State("profile-player-select", "value"),
    State("profile-modal-tier", "value"),
    State("profile-modal-notes", "value"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)
def save_profile_to_shortlist(n_clicks=None, player_name=None, tier=None, notes=None, current_data=None, submit_clicks=None):
    clicks = n_clicks or submit_clicks
    if not clicks or not player_name:
        return dash.no_update, dash.no_update

    current_data = current_data or []
    updated = save_candidate_to_store(current_data, player_name, tier, notes)
    feedback = dmc.Alert(
        f"Saved {player_name} to {tier}.",
        color="lime",
        variant="light",
        radius="sm",
        p="xs",
        mb="sm",
    )
    return updated, feedback


def save_candidate_to_store(current_data, player_name, tier, notes):
    updated = []
    found = False
    for item in current_data:
        if item.get("player") == player_name:
            updated.append({
                "player": player_name,
                "tier": tier or "A-List Target",
                "notes": notes or item.get("notes", ""),
                "added_at": item.get("added_at", "2024-25 Season"),
            })
            found = True
        else:
            updated.append(item)

    if not found:
        updated.append({
            "player": player_name,
            "tier": tier or "A-List Target",
            "notes": notes or "Bookmarked from Player Profile.",
            "added_at": "2024-25 Season",
        })

    return updated


@callback(
    Output("profile-download-pdf", "data"),
    Input("profile-export-pdf-btn", "n_clicks"),
    State("profile-player-select", "value"),
    prevent_initial_call=True,
)
def download_player_report_pdf(n_clicks, player_name):
    if not n_clicks or not player_name:
        return dash.no_update
    pdf_bytes = build_player_scouting_report_pdf(player_name)
    safe_slug = "".join(ch if ch.isalnum() else "_" for ch in str(player_name)).strip("_").lower()
    return dcc.send_bytes(pdf_bytes, f"touchline_scouting_report_{safe_slug}.pdf")
