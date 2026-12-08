from urllib.parse import quote

import dash
from dash import html, dcc, Input, Output, State, ALL, callback, ctx
import dash_mantine_components as dmc

from app.utils.data_loader import load_data, load_cluster_summary, get_cluster_profile
from app.utils.styling import (
    BORDER,
    TEXT,
    CLUSTER_COLORS,
    ATTRIBUTE_COLUMNS,
    create_page_header,
    create_workspace_band,
    render_candidate_cell,
    render_percentile_cell,
    render_dossier_action_link,
)
from app.utils.charts import build_pca_cluster_scatter, build_cluster_dna_radar
from app.utils.player_portraits import render_player_visual

dash.register_page(__name__, path="/playing-styles", name="Playing Styles", title="Playing Styles — TOUCHLINE")

df = load_data()
summary_df = load_cluster_summary()


def layout():
    return dmc.Container(
        [
            create_page_header(
                eyebrow="TACTICAL ARCHETYPES",
                title="Playing Styles",
                subtitle="Explore empirical K-Means player archetypes across Europe's Big 5 leagues, mapped in 2D Principal Component space.",
                badge_text="K-MEANS · PCA",
            ),

            # SCOPE & PLAYER LOCATOR BAR
            dmc.Box(
                dmc.Grid(
                    [
                        dmc.GridCol(
                            dmc.Select(
                                id="styles-pos-select",
                                data=[
                                    {"label": "Forwards (FW)", "value": "FW"},
                                    {"label": "Midfielders (MF)", "value": "MF"},
                                    {"label": "Defenders (DF)", "value": "DF"},
                                ],
                                value="FW",
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 12, "sm": 6, "lg": 3},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="styles-cluster-select",
                                data=[
                                    {"label": "All 4 Archetypes", "value": "ALL"},
                                    {"label": "Archetype 0", "value": "0"},
                                    {"label": "Archetype 1", "value": "1"},
                                    {"label": "Archetype 2", "value": "2"},
                                    {"label": "Archetype 3", "value": "3"},
                                ],
                                value="ALL",
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 12, "sm": 6, "lg": 4},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="styles-player-locator",
                                placeholder="Locate player in PCA space...",
                                data=[{"label": "Locator: None (Show All)", "value": "NONE"}] + [
                                    {"label": name, "value": name}
                                    for name in sorted(df[df["Pos"] == "FW"]["Player"].unique())
                                ],
                                value="NONE",
                                searchable=True,
                                clearable=True,
                                leftSection=html.Img(src="/assets/search.svg", alt="", style={"width": "13px", "height": "13px", "display": "block"}),
                                leftSectionPointerEvents="none",
                                className="scout-search-input",
                                size="xs",
                            ),
                            span={"base": 12, "sm": 12, "lg": 5},
                        ),
                    ],
                    gap="xs",
                    align="center",
                ),
                className="scout-command-toolbar",
                mb="sm",
            ),

            # INTERACTIVE ARCHETYPE CARDS
            html.Div(id="styles-cards-container", style={"marginBottom": "18px"}),

            # TABBED SPATIAL & ARCHETYPE VISUALIZATION
            create_workspace_band(
                dmc.Tabs(
                    value="pca",
                    children=[
                        dmc.TabsList(
                            [
                                dmc.TabsTab("2D Spatial Projection (PCA)", value="pca"),
                                dmc.TabsTab("Archetype DNA Radar", value="dna"),
                            ],
                            mb="sm",
                        ),
                        dmc.TabsPanel(
                            [
                                html.Div(
                                    dcc.Graph(
                                        id="styles-pca-scatter",
                                        config={"displayModeBar": False, "responsive": True},
                                        responsive=True,
                                        style={"height": "390px", "width": "100%"},
                                    ),
                                    className="scout-chart-container",
                                ),
                                html.Div(id="styles-selected-banner", style={"marginTop": "10px"}),
                            ],
                            value="pca",
                        ),
                        dmc.TabsPanel(
                            html.Div(
                                dcc.Graph(
                                    id="styles-dna-radar",
                                    config={"displayModeBar": False, "responsive": True},
                                    responsive=True,
                                    style={"height": "390px", "width": "100%"},
                                ),
                                className="scout-chart-container",
                            ),
                            value="dna",
                        ),
                    ],
                ),
                kicker="TACTICAL SPACE & ARCHETYPE SHAPE",
                title="Cluster Projection & DNA",
                subtitle="Click any player dot in PCA space to lock the locator and jump to their profile.",
                className="scout-surface-panel",
                style={"marginBottom": "20px"},
            ),

            # TABBED ROSTER & CLUSTER CENTROIDS TABLE
            create_workspace_band(
                dmc.Tabs(
                    value="roster",
                    children=[
                        dmc.TabsList([
                            dmc.TabsTab("Representative Roster (Top 8)", value="roster"),
                            dmc.TabsTab("Cluster Centroids (7D Means)", value="centroids"),
                        ]),
                        dmc.TabsPanel(
                            html.Div(id="styles-roster-table-container", className="scout-table-scroll"),
                            value="roster",
                            pt="sm",
                        ),
                        dmc.TabsPanel(
                            html.Div(id="styles-summary-table-container", className="scout-table-scroll"),
                            value="centroids",
                            pt="sm",
                        ),
                    ],
                ),
                kicker="ARCHETYPE LEDGER",
                title="Classified Players & Centroids",
                subtitle="Filter by any archetype above to inspect top representatives and 7-dimension mean scores.",
            ),
        ],
        fluid=True,
        p=0,
    )


@callback(
    Output("styles-player-locator", "data"),
    Output("styles-player-locator", "value"),
    Input("styles-pos-select", "value"),
)
def update_locator_dropdown(pos):
    pos_players = sorted(df[df["Pos"] == pos]["Player"].unique())
    options = [{"label": "Locator: None (Show All)", "value": "NONE"}] + [
        {"label": name, "value": name} for name in pos_players
    ]
    return options, "NONE"


@callback(
    Output("styles-player-locator", "value", allow_duplicate=True),
    Input("styles-pca-scatter", "clickData"),
    prevent_initial_call=True,
)
def locate_player_from_pca_click(click_data):
    if not click_data or not click_data.get("points"):
        return dash.no_update
    pt = click_data["points"][0]
    cdata = pt.get("customdata")
    if isinstance(cdata, (list, tuple)) and len(cdata) >= 2:
        return str(cdata[1])
    return dash.no_update


def _compute_pca_loading_summary(pos_players):
    """Computes top empirical Pearson correlations between 7D attribute scores and PC1/PC2."""
    if pos_players.empty:
        return "PCA axis correlations unavailable."
    pc1_corrs = sorted(
        [(lbl, float(pos_players[col].corr(pos_players["PC1"]))) for lbl, col in ATTRIBUTE_COLUMNS.items() if col in pos_players.columns],
        key=lambda x: abs(x[1]),
        reverse=True,
    )
    pc2_corrs = sorted(
        [(lbl, float(pos_players[col].corr(pos_players["PC2"]))) for lbl, col in ATTRIBUTE_COLUMNS.items() if col in pos_players.columns],
        key=lambda x: abs(x[1]),
        reverse=True,
    )
    pc1_str = ", ".join(f"{l} ({r:+.2f})" for l, r in pc1_corrs[:3])
    pc2_str = ", ".join(f"{l} ({r:+.2f})" for l, r in pc2_corrs[:3])
    return f"Empirical Axis Correlations — PC1: {pc1_str} · PC2: {pc2_str}"


@callback(
    Output("styles-selected-banner", "children"),
    Input("styles-player-locator", "value"),
    Input("styles-pos-select", "value"),
)
def render_located_player_banner(locator_player, pos):
    pos_key = pos or "FW"
    loading_note = _compute_pca_loading_summary(df[df["Pos"] == pos_key])
    if not locator_player or locator_player == "NONE":
        return dmc.Stack(
            [
                dmc.Text(
                    loading_note,
                    size="11px",
                    fw=500,
                    c="var(--tl-text-secondary)",
                    style={"fontVariantNumeric": "tabular-nums"},
                ),
                dmc.Text(
                    "Tip: Click any point in the PCA scatter plot or choose a player above to inspect coordinates and jump directly to their profile.",
                    size="11px",
                    c="var(--tl-text-muted)",
                ),
            ],
            gap=3,
        )
    matches = df[(df["Pos"] == (pos or "FW")) & (df["Player"] == locator_player)]
    if matches.empty:
        return html.Div()
    row = matches.iloc[0]
    uid = str(row["Player_Unique"])
    enc_uid = quote(uid)
    return dmc.Group(
        [
            dmc.Group(
                [
                    render_player_visual(uid, pos=row["Pos"], width=36, height=45, radius=6, aspect="4:5"),
                    dmc.Badge("LOCATED", size="xs", color="lime", variant="light"),
                    dmc.Text(f"{row['Player']} · {row['Squad']}", size="xs", fw=600, c="var(--tl-text-primary)"),
                    dmc.Text(
                        f"({row.get('PlayingStyle_Name', '')} · PC1 {float(row['PC1']):.2f}, PC2 {float(row['PC2']):.2f})",
                        size="11px",
                        c="var(--tl-text-muted)",
                        style={"fontVariantNumeric": "tabular-nums"},
                    ),
                ],
                gap="xs",
                wrap="wrap",
                align="center",
            ),
            dmc.Group(
                [
                    render_dossier_action_link(f"/player-profile?player={enc_uid}", label="Profile →"),
                    render_dossier_action_link(f"/player-comparison?player1={enc_uid}", label="Compare →"),
                    render_dossier_action_link(f"/similar-players?player={enc_uid}", label="Similar →"),
                ],
                gap="sm",
                wrap="nowrap",
            ),
        ],
        justify="space-between",
        align="center",
        wrap="wrap",
        gap="xs",
        p="xs",
        style={
            "backgroundColor": "var(--tl-surface-secondary)",
            "border": "1px solid var(--tl-accent-border)",
            "borderRadius": "6px",
        },
    )


@callback(
    Output("styles-cluster-select", "value"),
    Input({"type": "style-cluster-btn", "index": ALL}, "n_clicks"),
    State("styles-cluster-select", "value"),
    prevent_initial_call=True,
)
def select_cluster_from_card(clicks, current_cluster):
    if not ctx.triggered or not any(clicks):
        return dash.no_update
    trig_id = ctx.triggered_id
    if isinstance(trig_id, dict) and "index" in trig_id:
        clicked_idx = str(trig_id["index"])
        if str(current_cluster) == clicked_idx:
            return "ALL"
        return clicked_idx
    return dash.no_update


@callback(
    Output("styles-cards-container", "children"),
    Output("styles-pca-scatter", "figure"),
    Output("styles-dna-radar", "figure"),
    Output("styles-summary-table-container", "children"),
    Output("styles-roster-table-container", "children"),
    Input("styles-pos-select", "value"),
    Input("styles-cluster-select", "value"),
    Input("styles-player-locator", "value"),
)
def update_playing_styles(pos, cluster_filter, locator_player="NONE", theme="dark", scout_analyst_mode="scout", *args, **kwargs):
    if args and isinstance(args[0], str) and args[0] in ["dark", "light"]:
        theme = args[0]
    theme = theme or "dark"
    if not pos:
        pos = "FW"

    sub_summary = summary_df[summary_df["Pos"] == pos].sort_values("PlayingStyle_Cluster")
    pos_players = df[df["Pos"] == pos]
    total_pos_players = len(pos_players)

    # 1. Interactive Football-First Archetype Cards
    cards = []
    for _, r in sub_summary.iterrows():
        c_id = int(r["PlayingStyle_Cluster"])
        prof = get_cluster_profile(pos, c_id)
        c_name = prof["name"]
        c_count = int(r["Player_Count"])
        c_pct = (c_count / total_pos_players) * 100.0
        color = CLUSTER_COLORS[c_id % len(CLUSTER_COLORS)]
        is_selected = cluster_filter != "ALL" and str(cluster_filter) == str(c_id)
        is_dimmed = cluster_filter != "ALL" and str(cluster_filter) != str(c_id)

        attr_means = {
            "Finishing": float(r["Finishing"]),
            "Creativity": float(r["Creativity"]),
            "Passing": float(r["Passing"]),
            "Progression": float(r["Progression"]),
            "Defending": float(r["Defending"]),
            "Security": float(r["BallSecurity"]),
            "Aerial": float(r["Aerial"]),
        }
        top_2 = sorted(attr_means.items(), key=lambda x: x[1], reverse=True)[:2]

        anchor_df = pos_players[pos_players["PlayingStyle_Cluster"] == c_id].sort_values("Min", ascending=False).head(3)
        top_anchors = anchor_df["Player"].tolist()
        anchors_str = "Anchors: " + ", ".join(top_anchors) if top_anchors else ""

        card_cls = "scout-archetype-card"
        if is_selected:
            card_cls += " scout-archetype-card--active"
        elif is_dimmed:
            card_cls += " scout-archetype-card--dimmed"

        cards.append(
            dmc.GridCol(
                html.Button(
                    [
                        dmc.Group([
                            dmc.Group([
                                html.Span("●", style={"color": color, "fontSize": "12px", "lineHeight": 1}),
                                dmc.Text(f"STYLE {c_id + 1}", size="10px", fw=700, c="var(--tl-text-muted)", style={"letterSpacing": "0.06em"}),
                            ], gap=6),
                            dmc.Text(f"{c_count} ({c_pct:.1f}%)", size="11px", fw=600, c="var(--tl-text-secondary)", style={"fontVariantNumeric": "tabular-nums"}),
                        ], justify="space-between", w="100%"),
                        dmc.Text(
                            c_name,
                            c="var(--tl-text-primary)",
                            mt=5,
                            fw=700,
                            style={"fontSize": "15px", "letterSpacing": "-0.01em", "lineHeight": 1.25},
                        ),
                        dmc.Text(
                            prof["summary"],
                            size="12px",
                            c="var(--tl-text-muted)",
                            mt=4,
                            lineClamp=2,
                            style={"lineHeight": 1.4},
                        ),
                        dmc.Group([
                            dmc.Badge(f"{top_2[0][0]} {top_2[0][1]:.0f}", size="xs", variant="light", color="lime"),
                            dmc.Badge(f"{top_2[1][0]} {top_2[1][1]:.0f}", size="xs", variant="outline", color="gray"),
                        ], gap=5, mt=8),
                        dmc.Text(anchors_str, size="11px", c="var(--tl-text-muted)", mt=6, lineClamp=1),
                    ],
                    id={"type": "style-cluster-btn", "index": c_id},
                    type="button",
                    n_clicks=0,
                    className=card_cls,
                    style={
                        "borderTop": f"3px solid {color}",
                        "borderColor": color if is_selected else BORDER,
                    },
                ),
                span={"base": 12, "sm": 6, "lg": 3},
            )
        )

    guide_banner = dmc.Group(
        [
            dmc.Group([
                dmc.Text(f"EMPIRICAL {pos} TACTICAL ARCHETYPES", size="10.5px", fw=700, c="var(--tl-accent)", style={"letterSpacing": "0.08em"}),
                dmc.Text("Click any archetype card to highlight in PCA space and filter the roster below", size="11.5px", c="var(--tl-text-muted)"),
            ], gap="xs", wrap="wrap"),
            dmc.Badge(
                "ANALYST VIEW" if scout_analyst_mode == "analyst" else f"{pos} ARCHETYPES · {total_pos_players} PLAYERS",
                color="lime",
                variant="light",
                size="xs",
            ),
        ],
        justify="space-between",
        align="center",
        mb="xs",
    )

    cards_container = html.Div([
        guide_banner,
        dmc.Grid(cards, gap="sm", align="stretch"),
    ])

    # 2. PCA Scatter Plot & DNA Radar
    pca_fig = build_pca_cluster_scatter(
        df,
        pos=pos,
        selected_cluster=cluster_filter,
        highlight_player=locator_player,
        height=390,
        theme=theme,
        show_legend=False,
    )
    radar_fig = build_cluster_dna_radar(summary_df, pos=pos, height=390, theme=theme, show_legend=False)

    # 3. Cluster Summary Means Matrix
    thead_summary = dmc.TableThead(
        dmc.TableTr([
            dmc.TableTh("CLUSTER", style={"minWidth": "90px"}),
            dmc.TableTh("ARCHETYPE NAME", style={"minWidth": "175px"}),
            dmc.TableTh("PLAYERS"),
            dmc.TableTh("FINISHING", style={"textAlign": "right"}),
            dmc.TableTh("CREATIVITY", style={"textAlign": "right"}),
            dmc.TableTh("PASSING", style={"textAlign": "right"}),
            dmc.TableTh("PROGRESSION", style={"textAlign": "right"}),
            dmc.TableTh("DEFENDING", style={"textAlign": "right"}),
            dmc.TableTh("SECURITY", style={"textAlign": "right"}),
            dmc.TableTh("AERIAL", style={"textAlign": "right"}),
        ])
    )

    summary_rows = []
    for _, r in sub_summary.iterrows():
        c_id = int(r["PlayingStyle_Cluster"])
        color = CLUSTER_COLORS[c_id % len(CLUSTER_COLORS)]
        summary_rows.append(
            dmc.TableTr([
                dmc.TableTd(
                    dmc.Group([
                        html.Span("●", style={"color": color, "fontSize": "12px", "lineHeight": 1}),
                        dmc.Text(f"Cluster {c_id}", size="xs", fw=600, style={"color": TEXT}),
                    ], gap=6)
                ),
                dmc.TableTd(dmc.Text(r["Cluster_Name"], fw=600, size="xs", style={"color": TEXT, "whiteSpace": "nowrap"})),
                dmc.TableTd(dmc.Text(str(int(r["Player_Count"])), size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums"})),
                render_percentile_cell(r["Finishing"], show_bar=True),
                render_percentile_cell(r["Creativity"], show_bar=True),
                render_percentile_cell(r["Passing"], show_bar=True),
                render_percentile_cell(r["Progression"], show_bar=True),
                render_percentile_cell(r["Defending"], show_bar=True),
                render_percentile_cell(r["BallSecurity"], show_bar=True),
                render_percentile_cell(r["Aerial"], show_bar=True),
            ])
        )

    summary_table = dmc.Table(
        [thead_summary, dmc.TableTbody(summary_rows)],
        striped=False,
        highlightOnHover=True,
        withTableBorder=False,
        className="scout-compact-table scout-sticky-table",
        style={"fontSize": "12px"},
    )

    # 4. Streamlined Roster Table (Top 8 with key traits instead of 84 mini-bars)
    roster_df = pos_players.copy()
    if cluster_filter != "ALL":
        c_num = int(cluster_filter)
        roster_df = roster_df[roster_df["PlayingStyle_Cluster"] == c_num]

    roster_df = roster_df.sort_values("Min", ascending=False).head(8)

    thead_roster = dmc.TableThead(
        dmc.TableTr([
            dmc.TableTh("PLAYER"),
            dmc.TableTh("CLUB"),
            dmc.TableTh("ARCHETYPE", style={"minWidth": "175px"}),
            dmc.TableTh("MIN"),
            dmc.TableTh("G+A"),
            dmc.TableTh("KEY TRAITS"),
            dmc.TableTh("PROFILE", style={"textAlign": "center"}),
        ])
    )

    trait_cols = [
        ("Finishing", "Finishing_Score"),
        ("Creativity", "Creativity_Score"),
        ("Passing", "Passing_Score"),
        ("Progression", "Progression_Score"),
        ("Defending", "Defending_Score"),
        ("Security", "BallSecurity_Score"),
        ("Aerial", "Aerial_Score"),
    ]

    roster_rows = []
    for _, r in roster_df.iterrows():
        c_id = int(r["PlayingStyle_Cluster"])
        c_color = CLUSTER_COLORS[c_id % len(CLUSTER_COLORS)]
        profile_url = f"/player-profile?player={quote(str(r['Player_Unique']))}"
        ga = int(r.get("Gls", 0) + r.get("Ast", 0))
        mins = float(r.get("Min", 0))
        style_full = r.get("PlayingStyle_Name", f"Cluster {c_id}")
        top_traits = sorted(
            [(lbl, float(r.get(col, 50.0) or 50.0)) for lbl, col in trait_cols],
            key=lambda x: x[1],
            reverse=True,
        )[:2]

        roster_rows.append(
            dmc.TableTr([
                dmc.TableTd(render_candidate_cell(r, portrait_size=34, show_club=False, show_flag_age=False)),
                dmc.TableTd([
                    dmc.Text(r["Squad"], size="xs", fw=600, c="var(--tl-text-primary)"),
                    dmc.Text(r.get("Nation_Display", r["Nation_Clean"]), size="11px", c="dimmed", mt=1),
                ]),
                dmc.TableTd(
                    dmc.Group([
                        html.Span("●", style={"color": c_color, "fontSize": "11px", "lineHeight": 1, "flexShrink": 0}),
                        dmc.Text(style_full, size="xs", fw=600, c="var(--tl-text-primary)", style={"whiteSpace": "nowrap"}),
                    ], gap=6, wrap="nowrap")
                ),
                dmc.TableTd(dmc.Text(f"{int(mins):,}m", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums"})),
                dmc.TableTd(dmc.Text(str(ga), size="xs", fw=700, style={"color": TEXT, "fontVariantNumeric": "tabular-nums"})),
                dmc.TableTd(
                    dmc.Group(
                        [
                            dmc.Badge(f"{lbl} {val:.0f}", size="xs", variant="light", color="lime" if val >= 85 else "gray")
                            for lbl, val in top_traits
                        ],
                        gap=6,
                        wrap="nowrap",
                    )
                ),
                dmc.TableTd(render_dossier_action_link(profile_url), style={"textAlign": "center"}),
            ])
        )

    roster_table = dmc.Table(
        [thead_roster, dmc.TableTbody(roster_rows)],
        striped=False,
        highlightOnHover=True,
        withTableBorder=False,
        className="scout-compact-table scout-sticky-table",
        style={"fontSize": "12px"},
    )

    return cards_container, pca_fig, radar_fig, summary_table, roster_table
