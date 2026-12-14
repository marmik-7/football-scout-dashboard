import dash
from dash import html, dcc, callback, clientside_callback, Input, Output, State, ALL, ctx
import dash_mantine_components as dmc
import pandas as pd
from urllib.parse import quote, unquote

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
    create_workspace_band,
    render_percentile_bar_track,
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
from app.utils.player_portraits import (
    render_player_visual,
    render_hero_stage,
    get_player_image_metadata,
    get_player_portrait_url,
    PLACEHOLDER_URL,
)
from app.utils.report_generator import build_player_scouting_report_pdf
from app.utils.similarity import find_similar_players
from app.utils.football_visuals import (
    render_subrole_pitch_svg,
    render_league_pill,
    render_pitch_zone_heatmap,
)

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
    """Renders a clean, scannable metric row with hover definition tooltip on the label."""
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
            size="12px",
            fw=700 if pct_val >= 65 else 600,
            style={
                "color": tier["bar_color"] if pct_val >= 65 else "var(--tl-text-muted)",
                "fontVariantNumeric": "tabular-nums",
                "minWidth": "36px",
                "textAlign": "right",
            },
        )

    return dmc.Group(
        [
            dmc.Tooltip(
                dmc.Text(
                    label,
                    size="13px",
                    fw=500,
                    c="var(--tl-text-secondary)",
                    className="tl-metric-label-cue",
                ),
                label=tooltip_body,
                multiline=True,
                w=280,
                withArrow=True,
            ),
            dmc.Group(
                [
                    dmc.Text(
                        val_text,
                        size="13px",
                        fw=700,
                        c="var(--tl-text-primary)",
                        style={"fontVariantNumeric": "tabular-nums"},
                    ),
                    pct_el,
                ],
                gap="sm",
                align="center",
                wrap="nowrap",
            ),
        ],
        justify="space-between",
        align="center",
        wrap="nowrap",
        py=8,
        style={"borderBottom": "1px solid var(--tl-border-subtle)"},
    )


def _category_card(title, kicker, rows):
    return dmc.Box(
        [
            dmc.Text(kicker.upper(), className="scout-section-kicker"),
            dmc.Title(title, order=5, fw=600, mt=2, mb="sm", c="var(--tl-text-primary)", style={"fontSize": "16px"}),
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
                            dmc.Text(z_name, size="12px", c="var(--tl-text-muted)"),
                        ],
                        gap=6,
                        align="center",
                    ),
                    dmc.Text(
                        f"{pct:.1f}%",
                        size="13px",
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
            render_pitch_zone_heatmap(zones, zone_sum),
        ],
        mt="md",
        pt="md",
        style={"borderTop": "1px solid var(--tl-border-subtle)"},
    )


def layout(player=None, chart=None, mode=None, **kwargs):
    all_names = get_all_player_names()
    decoded_player = unquote(str(player)).strip() if player else None
    initial_player = decoded_player if (decoded_player and decoded_player in all_names) else DEFAULT_PLAYER
    initial_chart = chart if chart in ("pizza", "radar") else "pizza"
    initial_mode = mode if mode in ("per90", "total") else "per90"

    return dmc.Container(
        [
            dcc.Store(id="profile-url-sync-sink", storage_type="memory"),
            dmc.Group(
                [
                    dmc.Group(
                        [
                            dmc.Text("PLAYER PROFILE", className="scout-masthead__kicker"),
                            dmc.Badge("BIG 5 · 2024–25", size="xs", variant="outline", color="gray"),
                        ],
                        gap="xs",
                        align="center",
                    ),
                    dmc.Group(
                        [
                            dmc.Box(
                                [
                                    dmc.Select(
                                        id="profile-player-select",
                                        placeholder="Select player, club, or position...",
                                        data=[{"label": initial_player, "value": initial_player}],
                                        value=initial_player,
                                        searchable=True,
                                        size="xs",
                                        w={"base": "100%", "sm": 270},
                                    ),
                                ],
                                style={"minWidth": 0, "flex": "1 1 220px"},
                            ),
                            dmc.Button(
                                "+ Shortlist",
                                id="profile-open-shortlist-btn",
                                variant="filled",
                                color="lime",
                                size="xs",
                            ),
                            dcc.Link(
                                dmc.Button("Compare", variant="outline", color="gray", size="xs"),
                                id="profile-compare-btn",
                                href=f"/player-comparison?player1={quote(str(initial_player))}",
                                style={"textDecoration": "none"},
                            ),
                            dcc.Link(
                                dmc.Button("Similar", variant="outline", color="gray", size="xs"),
                                id="profile-similar-btn",
                                href=f"/similar-players?player={quote(str(initial_player))}",
                                style={"textDecoration": "none"},
                            ),
                            dmc.Button(
                                "Download Report",
                                id="profile-export-pdf-btn",
                                variant="outline",
                                color="lime",
                                size="xs",
                            ),
                            dcc.Download(id="profile-download-pdf"),
                        ],
                        gap="xs",
                        wrap="wrap",
                        align="center",
                    ),
                ],
                justify="space-between",
                align="center",
                wrap="wrap",
                gap="sm",
                pb="sm",
                mb="md",
                style={"borderBottom": "1px solid var(--tl-border-subtle)"},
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

            # Photo Lightbox Modal
            dmc.Modal(
                id="profile-portrait-modal",
                title=dmc.Text("Player Portrait & Attribution", fw=700, size="sm", c="var(--tl-text-primary)"),
                centered=True,
                size="sm",
                opened=False,
                children=html.Div(id="profile-portrait-modal-body"),
            ),

            # Top-Fold: Broadcast Hero (7) | Positional Footprint Chart (5)
            dmc.Grid(
                [
                    dmc.GridCol(
                        html.Div(id="profile-header-banner", style={"height": "100%"}),
                        span={"base": 12, "lg": 7},
                    ),
                    dmc.GridCol(
                        create_workspace_band(
                            [
                                html.Div(
                                    dcc.Graph(
                                        id="profile-radar-chart",
                                        config={"displayModeBar": False},
                                        style={"minHeight": "355px"},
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
                                    {"label": "Pizza", "value": "pizza"},
                                    {"label": "7D Radar", "value": "radar"},
                                ],
                                value=initial_chart,
                                size="xs",
                            ),
                            className="scout-surface-panel",
                            style={"height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
                        ),
                        span={"base": 12, "lg": 5},
                    ),
                ],
                gap="md",
                align="stretch",
            ),

            dmc.Space(h=18),

            # Row 2: 7D Dimensions & Territory (7) | Playing Style & Scout Read (5)
            dmc.Grid(
                [
                    dmc.GridCol(
                        create_workspace_band(
                            html.Div(id="profile-attributes-breakdown"),
                            kicker="0–100 PEER SPECTRUM & PITCH ZONES",
                            title="Positional Dimensions & Territory",
                            className="scout-surface-panel",
                            style={"height": "100%"},
                        ),
                        span={"base": 12, "lg": 7},
                    ),
                    dmc.GridCol(
                        html.Div(id="profile-scouting-summary", style={"height": "100%"}),
                        span={"base": 12, "lg": 5},
                    ),
                ],
                gap="md",
                align="stretch",
            ),

            dmc.Space(h=20),

            # Row 3: Statistical Breakdown & Similar Players (static metric-mode control stays in layout)
            create_workspace_band(
                html.Div(id="profile-stats-grid"),
                kicker="2024–25 STATISTICAL RECORD",
                title="Performance Breakdown & Season Ledger",
                subtitle="Hover any metric name for plain-English context.",
                extra_header=dmc.SegmentedControl(
                    id="profile-metric-mode",
                    data=[
                        {"label": "Per 90 Rates", "value": "per90"},
                        {"label": "Season Totals", "value": "total"},
                    ],
                    value=initial_mode,
                    size="xs",
                ),
            ),

            dmc.Space(h=12),
            dmc.Text(
                "Note: All attribute percentiles (0–100) are benchmarked strictly within each player's positional cohort (≥600 mins, Big 5 2024–25).",
                size="12px",
                c="var(--tl-text-muted)",
                ta="center",
            ),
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
    gls_tot = int(_safe_num(player, "Gls", 0))
    ast_tot = int(_safe_num(player, "Ast", 0))
    xg_tot = _safe_num(player, "xG", 0.0)

    ledger_items = [
        ("Age", f"{age} (b. {born})" if born else str(age)),
        ("Nationality", nation),
        ("Club", club),
        ("League", comp),
    ]

    hero_kpis = [
        ("Matches", f"{mp}", f"{starts} starts", "var(--tl-text-primary)"),
        ("Minutes", f"{minutes:,}", f"{n90s:.1f} × 90s", "var(--tl-text-primary)"),
        ("Goals + Assists", f"{gls_tot + ast_tot}", f"{gls_tot}G · {ast_tot}A · {xg_tot:.1f} xG", "var(--tl-text-primary)"),
        ("Peak Percentile", f"{top_score:.0f}th", top_attr, top_tier["bar_color"]),
    ]

    photo_url = get_player_portrait_url(unique_id)
    photo_meta = get_player_image_metadata(unique_id)
    has_photo = (photo_url != PLACEHOLDER_URL)
    pos_accent = {"DF": "#6EC4DB", "MF": "#B8F34A", "FW": "#E5A94C"}.get(str(pos).upper(), "#B8F34A")
    hero_stage = render_hero_stage(unique_id, pos=pos, club=club, width=250, height=315)
    if has_photo:
        credit_text = (
            f"Photo: {photo_meta.get('attribution')} · {photo_meta.get('license', 'CC')}"
            if (photo_meta and photo_meta.get("attribution"))
            else "Wikimedia Commons · Click to inspect"
        )
        hero_portrait_block = html.Div(
            [
                html.Button(
                    hero_stage,
                    id={"type": "profile-portrait-btn", "id": str(unique_id)},
                    type="button",
                    n_clicks=0,
                    className="tl-hero-stage-btn",
                    title=f"{credit_text} (Click to inspect full portrait)",
                ),
            ],
            className="tl-hero-stage-col",
        )
    else:
        hero_portrait_block = html.Div(
            [hero_stage],
            className="tl-hero-stage-col",
        )

    header = dmc.Box(
        [
            dmc.Box(
                [
                    hero_portrait_block,
                    dmc.Box(
                        [
                            dmc.Group(
                                [
                                    dmc.Group(
                                        [
                                            dmc.Text(
                                                club.upper(),
                                                className="scout-section-kicker",
                                                style={"color": "var(--tl-accent)"},
                                            ),
                                            render_league_pill(comp),
                                        ],
                                        gap="xs",
                                        align="center",
                                    ),
                                    render_subrole_pitch_svg(subrole, width=48, height=30),
                                ],
                                justify="space-between",
                                align="center",
                                mb=4,
                            ),
                            dmc.Title(
                                name,
                                order=1,
                                className="tl-display-title",
                                style={"fontSize": "clamp(30px, 3vw, 42px)"},
                                mb="xs",
                            ),
                            dmc.Group(
                                [
                                    position_badge(pos, subrole, size="sm"),
                                    dmc.Badge(style_name, color="lime", variant="light", size="sm"),
                                    *([sample_badge] if sample_badge else []),
                                    html.Button(
                                        html.Span("+ Compare", className="tl-queue-label"),
                                        type="button",
                                        className="tl-queue-compare-btn",
                                        **{"data-compare-player": str(unique_id)},
                                    ),
                                ],
                                gap="xs",
                                align="center",
                                wrap="wrap",
                                mb="md",
                            ),
                            dmc.SimpleGrid(
                                [
                                    dmc.Box(
                                        [
                                            dmc.Text(k.upper(), className="scout-section-kicker"),
                                            dmc.Text(
                                                v,
                                                size="sm",
                                                fw=600,
                                                c="var(--tl-text-primary)",
                                                mt=3,
                                                style={"fontVariantNumeric": "tabular-nums"},
                                            ),
                                        ],
                                    )
                                    for k, v in ledger_items
                                ],
                                cols=2,
                                spacing="md",
                                verticalSpacing="sm",
                            ),
                        ],
                        className="tl-hero-identity-col",
                    ),
                ],
                className="tl-hero-top-row",
            ),
            dmc.SimpleGrid(
                [
                    dmc.Box(
                        [
                            dmc.Text(k_lbl.upper(), className="scout-section-kicker"),
                            dmc.Text(
                                k_val,
                                fw=700,
                                mt=2,
                                style={
                                    "color": k_col,
                                    "fontSize": "22px",
                                    "fontVariantNumeric": "tabular-nums",
                                    "lineHeight": 1.15,
                                },
                            ),
                            dmc.Text(k_sub, size="12px", c="var(--tl-text-muted)", mt=2),
                        ],
                        className="tl-hero-kpi-cell",
                    )
                    for k_lbl, k_val, k_sub, k_col in hero_kpis
                ],
                cols={"base": 2, "sm": 4},
                spacing="sm",
                className="tl-hero-kpi-strip",
            ),
        ],
        className="tl-spotlight tl-spotlight--broadcast",
        style={"--tl-stage-accent": pos_accent},
    )

    # --------------------------------------------------
    # D. PIZZA / RADAR CHART & 7D SPECTRUM + PITCH ZONES
    # --------------------------------------------------
    if chart_type == "pizza":
        chart_fig = build_pizza_chart(player, height=355, theme=theme)
        chart_note = dmc.Text(
            f"Cohort: {cohort_n} Big 5 {pos_name}",
            size="12px",
            c="var(--tl-text-muted)",
            mt=4,
            style={"textAlign": "center"},
        )
    else:
        pos_avgs = get_position_averages(pos)
        chart_fig = build_radar_chart([player], include_position_avg=True, position_avg_scores=pos_avgs, height=355, theme=theme)
        chart_note = dmc.Text(
            f"Cohort baseline: dashed line = Big 5 {pos_name} avg (n={cohort_n})",
            size="12px",
            c="var(--tl-text-muted)",
            mt=4,
            style={"textAlign": "center"},
        )

    attributes_breakdown = dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Text(f"Benchmarked vs {cohort_n} {pos_name}", size="12.5px", fw=600, c="var(--tl-text-secondary)"),
                    dmc.Text("Tick mark = 50th pct median", size="12px", c="var(--tl-text-muted)"),
                ],
                justify="space-between",
                mb="sm",
                wrap="wrap",
                gap="xs",
            ),
            dmc.SimpleGrid(
                [
                    render_percentile_bar_track(attr, scores_map[attr])
                    for attr in ATTRIBUTE_COLUMNS.keys()
                ],
                cols={"base": 1, "sm": 2},
                spacing="lg",
                verticalSpacing="xs",
            ),
            _build_zone_distribution(player),
        ]
    )

    # --------------------------------------------------
    # E + F. PLAYING STYLE & CONCISE SCOUT READ (WITH COLLAPSIBLE CONTEXT)
    # --------------------------------------------------
    strengths, weaknesses = get_player_strengths_and_weaknesses(player)
    assessment = get_recruitment_suitability_assessment(player)

    top_strength_cards = [
        dmc.Box(
            [
                dmc.Group(
                    [
                        dmc.Text(s.get("attribute", "Strength"), size="13px", fw=600, c="var(--tl-text-primary)"),
                        dmc.Text(
                            f"{float(s.get('score', 50)):.0f}th",
                            size="11.5px",
                            fw=700,
                            className="tl-mono",
                            c="var(--tl-accent)",
                        ),
                    ],
                    justify="space-between",
                ),
                dmc.Text(s.get("scout_note", ""), size="12px", c="var(--tl-text-muted)", mt=2),
            ],
            pb=6,
            mb=6,
            style={"borderBottom": "1px solid var(--tl-border-subtle)"},
        )
        for s in strengths[:3]
    ] or [dmc.Text("Balanced statistical profile with no single extreme outlier.", size="13px", c="dimmed")]

    concise_watchouts = [
        dmc.Text(f"• {c}", size="12.5px", c="var(--tl-text-secondary)", mb=4, style={"lineHeight": 1.45})
        for c in assessment.get("concerns", [])[:2]
    ]

    scouting_summary = dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Text("PLAYING STYLE & SCOUT READ", className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
                    dmc.Badge(assessment.get("sample_size_status", "Qualified"), color="yellow" if minutes < 900 else "lime", variant="outline", size="xs"),
                ],
                justify="space-between",
                align="center",
            ),
            dmc.Title(style_name, order=3, className="tl-display-title", style={"fontSize": "26px"}, mt=4, mb="xs"),
            dmc.Text(cluster_prof["summary"], size="13.5px", c="var(--tl-text-secondary)", mb="md", style={"lineHeight": 1.5}),
            dmc.Text("KEY STRENGTHS", className="scout-section-kicker", c="var(--tl-accent)", mb=6),
            *top_strength_cards,
            dmc.Text("CONTEXT & WATCH-OUTS", className="scout-section-kicker", c="var(--tl-below)", mt="sm", mb=4),
            *concise_watchouts,
            dmc.Accordion(
                dmc.AccordionItem(
                    [
                        dmc.AccordionControl(
                            dmc.Text("Full Scouting Assessment & Next Steps", size="12.5px", fw=600, c="var(--tl-text-primary)")
                        ),
                        dmc.AccordionPanel(
                            dmc.Stack(
                                [
                                    dmc.Text("RECRUITMENT SUITABILITY ASSESSMENT", className="scout-section-kicker"),
                                    dmc.Group(
                                        [dmc.Badge(t, color="gray", variant="outline", size="xs") for t in cluster_prof["traits"]],
                                        gap="xs",
                                    ),
                                    dmc.Text(cluster_prof["interpretation"], size="12.5px", c="var(--tl-text-primary)", style={"lineHeight": 1.45}),
                                    dmc.Text("Statistical Attractions", size="12px", fw=700, c="var(--tl-accent)"),
                                    *[
                                        dmc.Text(f"• {a}", size="12px", c="var(--tl-text-secondary)", style={"lineHeight": 1.4})
                                        for a in assessment.get("attractions", [])[:3]
                                    ],
                                    dmc.Text("Recommended Next Scouting Steps", size="12px", fw=700, c="var(--tl-text-primary)"),
                                    *[
                                        dmc.Text(f"→ {act}", size="12px", c="var(--tl-text-muted)", style={"lineHeight": 1.4})
                                        for act in assessment.get("scouting_actions", [])[:2]
                                    ],
                                    dmc.Text(
                                        assessment.get("disclaimer", ""),
                                        size="11px",
                                        c="var(--tl-text-muted)",
                                        pt="xs",
                                        style={"borderTop": "1px solid var(--tl-border-subtle)", "lineHeight": 1.4},
                                    ),
                                ],
                                gap="xs",
                            )
                        ),
                    ],
                    value="assessment",
                ),
                variant="contained",
                radius="sm",
                mt="md",
                styles={
                    "item": {"backgroundColor": "var(--tl-surface-secondary)", "borderColor": "var(--tl-border)"},
                    "control": {"padding": "8px 12px"},
                    "content": {"padding": "8px 12px 12px"},
                },
            ),
        ],
        className="scout-surface-panel",
        style={"height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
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
                            render_player_visual(s_uid, pos=srow["Pos"], width=52, height=65, radius=6, aspect="4:5"),
                            dmc.Box(
                                [
                                    dmc.Text(srow["Player"], size="13.5px", fw=600, c="var(--tl-text-primary)", truncate="end"),
                                    dmc.Text(f"{srow['Squad']} · Age {int(_safe_num(srow, 'Age', 0))}", size="12px", c="var(--tl-text-muted)", truncate="end"),
                                    dmc.Group(
                                        [
                                            dmc.Badge(f"{sim_score:.1f}% match", size="xs", color="lime", variant="light"),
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
                                dmc.Text("Profile →", size="12px", fw=600, c="var(--tl-accent)"),
                                href=f"/player-profile?player={quote(str(s_uid))}",
                                style={"textDecoration": "none"},
                            ),
                            dcc.Link(
                                dmc.Text("Compare", size="12px", fw=500, c="var(--tl-text-muted)"),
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

    similar_strip = create_workspace_band(
        dmc.SimpleGrid(sim_cards, cols={"base": 1, "xs": 2, "lg": 4}, spacing="sm")
        if sim_cards
        else dmc.Text("No similar role peers found.", size="sm", c="dimmed"),
        kicker="7D COSINE SIMILARITY",
        title=f"Most Similar Players ({subrole})",
        extra_header=dcc.Link(
            dmc.Button("Explore All Similar →", size="xs", variant="subtle", color="lime"),
            href=f"/similar-players?player={quote(str(unique_id))}",
            style={"textDecoration": "none"},
        ),
        className="scout-band scout-band--flush",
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
            _metric_row_item(player, "Expected Goals (xG)", fmt_rate("xG_per90", "xG", 2), None, "xG_per90" if is_per90 else "xG"),
            _metric_row_item(player, "Shots", fmt_rate("Sh_per90", "Sh", 2), "Sh_per90_pct", "Sh_per90"),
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
        ],
    )

    cat_possession = _category_card(
        "Possession",
        "SECURITY & CONTROL",
        [
            _metric_row_item(player, "Pass Completion %", f"{_safe_num(player, 'Cmp%'):.1f}%", "Cmp%_pct", "Cmp%"),
            _metric_row_item(player, "Touches", fmt_rate("Touches_per90", "Touches", 1), "Touches_per90_pct", None, "Total on-ball events recorded per 90 or season."),
            _metric_row_item(player, "Passes Received", fmt_rate("Rec_per90", "Rec", 1), "Rec_per90_pct", None, "Completed passes successfully controlled from teammates."),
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
            _metric_row_item(player, "Minutes per Match", f"{mins_per_match:.0f} mins", None, None, "Average minutes played per appearance."),
        ],
    )

    role_banner = dmc.Group(
        [
            dmc.Group(
                [
                    dmc.Text("ROLE-TAILORED METRICS", className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
                    dmc.Badge(subrole, color="lime", variant="outline", size="xs"),
                ],
                gap="xs",
                align="center",
            ),
            dmc.Text(
                f"Focus: {', '.join(role_focus_labels)} · Uses pAdj Defending Actions (hover labels for context).",
                size="12px",
                c="var(--tl-text-muted)",
            ),
        ],
        justify="space-between",
        align="center",
        wrap="wrap",
        gap="xs",
        mb="md",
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
                            dmc.TableTd(dmc.Text(lbl, size="13px", fw=500)),
                            dmc.TableTd(dmc.Text(tot_str, size="13px", fw=600, style={"fontVariantNumeric": "tabular-nums"}), style={"textAlign": "right"}),
                            dmc.TableTd(dmc.Text(p90_str, size="13px", c="var(--tl-text-secondary)", style={"fontVariantNumeric": "tabular-nums"}), style={"textAlign": "right"}),
                            dmc.TableTd(dmc.Text(pct_str, size="13px", fw=600, c="var(--tl-accent)" if pct_str != "—" else "var(--tl-text-muted)", style={"fontVariantNumeric": "tabular-nums"}), style={"textAlign": "right"}),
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

    # Pick top 2 role-primary stat categories to keep default view crisp & scannable
    if str(pos).upper() == "FW":
        primary_cats = [cat_scoring, cat_creation]
    elif str(pos).upper() == "DF":
        primary_cats = [cat_defending, cat_progression]
    else:
        primary_cats = [cat_creation, cat_progression]

    stats_section = dmc.Box(
        [
            role_banner,
            dmc.Tabs(
                [
                    dmc.TabsList(
                        [
                            dmc.TabsTab("Role Highlights", value="highlights"),
                            dmc.TabsTab("All 6 Categories", value="categories"),
                            dmc.TabsTab("Complete Season Ledger", value="ledger"),
                            dmc.TabsTab(f"Similar Players ({len(sim_cards)})", value="similar"),
                        ],
                        mb="md",
                    ),
                    dmc.TabsPanel(
                        dmc.SimpleGrid(
                            primary_cats,
                            cols={"base": 1, "md": 2},
                            spacing="md",
                        ),
                        value="highlights",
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
                    dmc.TabsPanel(
                        similar_strip,
                        value="similar",
                    ),
                ],
                value="highlights",
            ),
        ]
    )

    stats_grid = stats_section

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

clientside_callback(
    """
    function(playerName, chartType, metricMode) {
        if (window.location && window.location.pathname === "/player-profile" && playerName) {
            var params = new URLSearchParams();
            params.set("player", playerName);
            if (chartType && chartType !== "pizza") {
                params.set("chart", chartType);
            }
            if (metricMode && metricMode !== "per90") {
                params.set("mode", metricMode);
            }
            var nextUrl = "/player-profile?" + params.toString();
            if (window.location.pathname + window.location.search !== nextUrl) {
                window.history.replaceState(null, "", nextUrl);
            }
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("profile-url-sync-sink", "data"),
    Input("profile-player-select", "value"),
    Input("profile-chart-type-toggle", "value"),
    Input("profile-metric-mode", "value"),
    prevent_initial_call=True,
)


clientside_callback(
    """
    function(_pathname, indexData) {
        var players = (indexData && indexData.players) ? indexData.players : [];
        return players.map(function(rec) {
            return {
                label: rec.p + " · " + rec.s + " (" + rec.pos + ")",
                value: rec.u
            };
        });
    }
    """,
    Output("profile-player-select", "data"),
    Input("url", "pathname"),
    State("cmd-palette-index", "data"),
)


clientside_callback(
    """
    function(openClicks, cancelClicks, selectedName, shortlistData) {
        var ctx = window.dash_clientside.callback_context;
        var trig = (ctx && ctx.triggered_id) || (ctx && ctx.triggered && ctx.triggered.length ? ctx.triggered[0].prop_id.split(".")[0] : "");
        if (trig === "profile-open-shortlist-btn") {
            var tier = "A-List Target";
            var notes = "";
            if (Array.isArray(shortlistData) && selectedName) {
                for (var i = 0; i < shortlistData.length; i++) {
                    if (shortlistData[i] && shortlistData[i].player === selectedName) {
                        tier = shortlistData[i].tier || "A-List Target";
                        notes = shortlistData[i].notes || "";
                        break;
                    }
                }
            }
            return [true, selectedName ? ("Player: " + selectedName) : "", null, tier, notes];
        }
        return [false, "", window.dash_clientside.no_update, window.dash_clientside.no_update, window.dash_clientside.no_update];
    }
    """,
    Output("profile-shortlist-modal", "opened"),
    Output("profile-modal-player-title", "children"),
    Output("profile-shortlist-feedback", "children", allow_duplicate=True),
    Output("profile-modal-tier", "value"),
    Output("profile-modal-notes", "value"),
    Input("profile-open-shortlist-btn", "n_clicks"),
    Input("profile-modal-cancel", "n_clicks"),
    State("profile-player-select", "value"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)


@callback(
    Output("scout-shortlists", "data", allow_duplicate=True),
    Output("profile-shortlist-feedback", "children", allow_duplicate=True),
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
    Output("profile-portrait-modal", "opened"),
    Output("profile-portrait-modal-body", "children"),
    Input({"type": "profile-portrait-btn", "id": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def open_profile_portrait_lightbox(n_clicks_list):
    if not ctx.triggered or not any(n_clicks_list or []):
        return dash.no_update, dash.no_update
    trig_val = ctx.triggered[0].get("value")
    if not trig_val:
        return dash.no_update, dash.no_update
    trig_id = ctx.triggered_id
    if not isinstance(trig_id, dict):
        return dash.no_update, dash.no_update
    uid = trig_id.get("id")
    url = get_player_portrait_url(uid)
    meta = get_player_image_metadata(uid) or {}
    if url == PLACEHOLDER_URL:
        return dash.no_update, dash.no_update

    dims = f"{meta.get('width', '?')}×{meta.get('height', '?')}px"
    src_url = meta.get("original_url")
    body = dmc.Stack(
        [
            dmc.Box(
                dmc.Image(
                    src=url,
                    alt=str(uid),
                    fit="contain",
                    h=300,
                    radius="sm",
                    style={"backgroundColor": "#141814", "border": "1px solid var(--tl-border)"},
                )
            ),
            dmc.Stack(
                [
                    dmc.Text(str(uid), fw=700, size="sm", c="var(--tl-text-primary)"),
                    dmc.Text(
                        f"Source: {meta.get('source', 'Wikimedia Commons')} · Resolution: {dims}",
                        size="xs",
                        c="var(--tl-text-muted)",
                    ),
                    dmc.Text(
                        f"Attribution: {meta.get('attribution', 'Unknown')} ({meta.get('license', 'CC')})",
                        size="xs",
                        c="var(--tl-text-secondary)",
                    ),
                    *(
                        [
                            dmc.Anchor(
                                "View original Wikimedia Commons file →",
                                href=src_url,
                                target="_blank",
                                attributes={"rel": "noopener noreferrer"},
                                size="xs",
                                c="lime",
                            )
                        ]
                        if src_url
                        else []
                    ),
                ],
                gap=4,
            ),
        ],
        gap="sm",
    )
    return True, body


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
