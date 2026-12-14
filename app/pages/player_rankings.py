import dash
from dash import html, dcc, Input, Output, State, callback, clientside_callback
from dash.exceptions import MissingCallbackContextException
import dash_mantine_components as dmc
import plotly.graph_objects as go
from urllib.parse import quote

from app.utils.data_loader import (
    load_data,
    get_unique_squads,
    get_unique_competitions,
    get_unique_subroles,
)
from app.utils.styling import (
    BORDER,
    TEXT,
    MUTED,
    ACCENT,
    POSITION_NAMES,
    ATTRIBUTE_COLUMNS,
    create_page_header,
    create_workspace_band,
    style_figure,
    get_percentile_tier,
    position_badge,
    render_candidate_cell,
    render_percentile_cell,
    render_dossier_action_link,
)
from app.utils.player_portraits import render_player_visual

dash.register_page(__name__, path="/player-rankings", name="Leaderboards", title="Leaderboards — TOUCHLINE")

df = load_data()
unique_squads = get_unique_squads()
unique_competitions = get_unique_competitions()
unique_subroles = get_unique_subroles()

METRIC_EXPLAINERS = {
    "Finishing": "Measures goals per 90, non-penalty xG, shot accuracy, and conversion over/under expected goals.",
    "Creativity": "Measures expected assists (xA), key passes, shot-creating actions, and direct goal assists per 90.",
    "Passing": "Measures pass completion accuracy, pass volume, and distribution reliability across match phases.",
    "Progression": "Measures progressive passes, progressive carries, and forward territory gained toward the final third.",
    "Defending": "Measures possession-adjusted (pAdj) tackles, interceptions, blocks, clearances, and ball recoveries.",
    "Ball Security": "Measures retention under pressure — resisting dispossessions and reducing miscontrols per 90.",
    "Aerial": "Measures aerial duel win rate and contested aerial volume in both penalty boxes and midfield.",
}


def _format_dimension_headline(r, attr):
    if attr == "Finishing":
        return f"{r.get('Gls_per90', 0.0):.2f} G/90 · {r.get('xG_per90', 0.0):.2f} xG/90"
    if attr in ["Passing", "Progression"]:
        return f"{r.get('PrgP_per90', 0.0):.1f} PrgP/90 · {float(r.get('Cmp%', 0.0)):.1f}% Pass%"
    if attr in ["Defending", "Aerial"]:
        padj_def = float(r.get("Tkl_pAdj_per90", 0.0) + r.get("Int_pAdj_per90", 0.0))
        return f"{padj_def:.2f} pAdj/90 · {float(r.get('Won%', 0.0)):.1f}% Aerial%"
    if attr == "Creativity":
        return f"{r.get('KP_per90', 0.0):.2f} KP/90 · {r.get('xA_per90', 0.0):.2f} xA/90"
    return f"{float(r.get('Cmp%', 0.0)):.1f}% Pass% · {r.get('Succ_per90', 0.0):.2f} Take-ons/90"


layout = dmc.Container(
    [
        create_page_header(
            eyebrow="SEASONAL STANDINGS",
            title="Leaderboards",
            subtitle="Explore positional percentile leaders alongside verified per-90 production across Europe's Big 5 leagues.",
            badge_text="2024–25 LEADERS",
        ),

        # COMPACT QUERY FILTER BAR
        dmc.Box(
            [
                dmc.Grid(
                    [
                        dmc.GridCol(
                            dmc.Select(
                                id="rankings-attr",
                                data=[{"label": f"Metric: {name}", "value": name} for name in ATTRIBUTE_COLUMNS],
                                value="Finishing",
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 12, "sm": 6, "md": 3},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="rankings-pos",
                                data=[
                                    {"label": "Forwards (FW)", "value": "FW"},
                                    {"label": "Midfielders (MF)", "value": "MF"},
                                    {"label": "Defenders (DF)", "value": "DF"},
                                    {"label": "All Positions (Cross-Pos)", "value": "ALL"},
                                ],
                                value="FW",
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 6, "md": 3},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="rankings-subrole",
                                data=[{"label": "Role: All Sub-Roles", "value": "ALL"}] + [
                                    {"label": s, "value": s} for s in unique_subroles
                                ],
                                value="ALL",
                                size="xs",
                                searchable=True,
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 6, "md": 2},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="rankings-depth",
                                data=[
                                    {"label": "Top 10 Leaders", "value": 10},
                                    {"label": "Top 25 Leaders", "value": 25},
                                    {"label": "Top 50 Leaders", "value": 50},
                                    {"label": "Top 100 Leaders", "value": 100},
                                ],
                                value=10,
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 6, "md": 2},
                        ),
                        dmc.GridCol(
                            dmc.Button(
                                "Scope Filters",
                                id="rankings-filter-drawer-btn",
                                variant="default",
                                size="xs",
                                fullWidth=True,
                                style={"borderColor": BORDER, "backgroundColor": "var(--tl-surface-secondary)", "height": "30px"},
                            ),
                            span={"base": 6, "sm": 12, "md": 2},
                        ),
                    ],
                    gap="xs",
                    align="center",
                ),
                dmc.Collapse(
                    id="rankings-advanced-collapse",
                    opened=False,
                    children=dmc.Grid(
                        [
                            dmc.GridCol(
                                dmc.Select(
                                    id="rankings-comp",
                                    label="Competition / League",
                                    data=[{"label": "All 5 Leagues", "value": "ALL"}] + [
                                        {"label": c, "value": c} for c in unique_competitions
                                    ],
                                    value="ALL",
                                    searchable=True,
                                    allowDeselect=False,
                                ),
                                span={"base": 12, "sm": 6, "md": 3},
                            ),
                            dmc.GridCol(
                                dmc.Select(
                                    id="rankings-age-group",
                                    label="Age Bracket",
                                    data=[
                                        {"label": "All Ages", "value": "ALL"},
                                        {"label": "U-21 (≤21)", "value": "U21"},
                                        {"label": "U-23 (≤23)", "value": "U23"},
                                        {"label": "Prime (24–29)", "value": "PRIME"},
                                        {"label": "Veteran (30+)", "value": "30PLUS"},
                                    ],
                                    value="ALL",
                                    allowDeselect=False,
                                ),
                                span={"base": 12, "sm": 6, "md": 3},
                            ),
                            dmc.GridCol(
                                dmc.Select(
                                    id="rankings-squad",
                                    label="Club / Squad",
                                    data=[{"label": "All Clubs", "value": "ALL"}] + [
                                        {"label": s, "value": s} for s in unique_squads
                                    ],
                                    value="ALL",
                                    searchable=True,
                                    allowDeselect=False,
                                ),
                                span={"base": 12, "sm": 6, "md": 3},
                            ),
                            dmc.GridCol(
                                dmc.Select(
                                    id="rankings-order",
                                    label="Order",
                                    data=[
                                        {"label": "Highest First", "value": "desc"},
                                        {"label": "Lowest First", "value": "asc"},
                                    ],
                                    value="desc",
                                    allowDeselect=False,
                                ),
                                span={"base": 12, "sm": 6, "md": 3},
                            ),
                        ],
                        gap="sm",
                        mt="sm",
                        pt="sm",
                        style={"borderTop": "1px solid var(--tl-border-subtle)"},
                    ),
                ),
            ],
            className="scout-band scout-band--flush",
            pb="md",
            style={"borderBottom": "1px solid var(--tl-border-subtle)"},
            mb="md",
        ),

        # METRIC EXPLAINER + TOP-3 PODIUM
        html.Div(id="rankings-notice-container", style={"marginBottom": "16px"}),

        # PRIMARY LEADERBOARD + INTUITIVE DISTRIBUTION SWITCH
        create_workspace_band(
            dmc.Tabs(
                id="rankings-tabs",
                children=[
                    dmc.Group(
                        [
                            dmc.TabsList(
                                [
                                    dmc.TabsTab("Leaderboard Table", value="table"),
                                    dmc.TabsTab("Percentile Distribution Chart", value="chart"),
                                ]
                            ),
                            dmc.SegmentedControl(
                                id="rankings-view-mode",
                                data=[
                                    {"label": "Leaderboard", "value": "scout"},
                                    {"label": "Full 7D Matrix", "value": "analyst"},
                                ],
                                value="scout",
                                size="xs",
                                persistence=True,
                                persistence_type="local",
                            ),
                        ],
                        justify="space-between",
                        align="center",
                        wrap="wrap",
                        gap="xs",
                        mb="sm",
                    ),
                    dmc.TabsPanel(
                        html.Div(id="rankings-table-container", className="scout-table-scroll"),
                        value="table",
                    ),
                    dmc.TabsPanel(
                        dmc.Box(
                            [
                                dmc.Text(
                                    "Horizontal bars show 0–100 positional percentile standing. Dashed vertical lines mark the 50th median and 90th elite threshold.",
                                    size="11.5px",
                                    c=MUTED,
                                    mb="xs",
                                ),
                                html.Div(
                                    dcc.Graph(
                                        id="rankings-bar-chart",
                                        config={"displayModeBar": False, "responsive": True},
                                        responsive=True,
                                    ),
                                    className="scout-chart-container",
                                ),
                            ],
                            className="tl-card",
                            p="md",
                        ),
                        value="chart",
                    ),
                ],
                value="table",
            ),
            kicker="RANKED PLAYERS",
            title="Positional Leaders & Production",
            subtitle="Percentiles benchmark position peers (0–100); right-hand columns show verified per-90 rates.",
            className="scout-band scout-band--flush",
        ),
    ],
    fluid=True,
    p=0,
)


clientside_callback(
    """
    function(nClicks, opened) {
        return !Boolean(opened);
    }
    """,
    Output("rankings-advanced-collapse", "opened"),
    Input("rankings-filter-drawer-btn", "n_clicks"),
    State("rankings-advanced-collapse", "opened"),
    prevent_initial_call=True,
)


clientside_callback(
    """
    function(clickData) {
        if (clickData && clickData.points && clickData.points.length > 0 && clickData.points[0].y) {
            return "/player-profile?player=" + encodeURIComponent(String(clickData.points[0].y));
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("url", "href", allow_duplicate=True),
    Input("rankings-bar-chart", "clickData"),
    prevent_initial_call=True,
)


@callback(
    Output("rankings-notice-container", "children"),
    Output("rankings-bar-chart", "figure"),
    Output("rankings-table-container", "children"),
    Input("rankings-pos", "value"),
    Input("rankings-subrole", "value"),
    Input("rankings-attr", "value"),
    Input("rankings-comp", "value"),
    Input("rankings-age-group", "value"),
    Input("rankings-depth", "value"),
    Input("rankings-order", "value"),
    Input("rankings-squad", "value"),
    Input("rankings-view-mode", "value"),
    Input("rankings-tabs", "value"),
)
def update_rankings(pos, subrole, attr, comp, age_group, depth, order, squad, local_view_mode="scout", active_tab="chart", theme="dark", **kwargs):
    try:
        trig_id = dash.ctx.triggered_id
    except MissingCallbackContextException:
        trig_id = None
    skip_chart = (trig_id is not None and active_tab != "chart")
    only_chart = (trig_id == "rankings-tabs" and active_tab == "chart")

    effective_mode = "analyst" if (local_view_mode == "analyst" or kwargs.get("scout_analyst_mode") == "analyst") else "scout"
    theme = theme or "dark"
    if not attr or attr not in ATTRIBUTE_COLUMNS:
        attr = "Finishing"
    if not pos or pos not in ["FW", "MF", "DF", "ALL"]:
        pos = "FW"

    col = ATTRIBUTE_COLUMNS[attr]
    depth = int(depth) if depth else 10
    ascending = (order == "asc")

    # 1. Metric Explainer + Display Label
    explainer_text = METRIC_EXPLAINERS.get(attr, "")
    pos_display = "Players (All Positions)" if pos == "ALL" else POSITION_NAMES.get(pos, pos)

    # 2. Filter Dataset
    filtered = df.copy()
    if pos != "ALL":
        filtered = filtered[filtered["Pos"] == pos]

    if subrole and subrole != "ALL" and "SubRole" in filtered.columns:
        filtered = filtered[filtered["SubRole"] == subrole]
        pos_display = f"{subrole}s" if not subrole.endswith("s") else subrole

    if comp and comp != "ALL":
        filtered = filtered[filtered["Comp_Clean"].apply(lambda c: comp in [x.strip() for x in str(c).split(",")])]

    if age_group and age_group != "ALL":
        if age_group == "U21":
            filtered = filtered[(filtered["Age"] > 0) & (filtered["Age"] <= 21)]
        elif age_group == "U23":
            filtered = filtered[(filtered["Age"] > 0) & (filtered["Age"] <= 23)]
        elif age_group == "PRIME":
            filtered = filtered[(filtered["Age"] >= 24) & (filtered["Age"] <= 29)]
        elif age_group == "30PLUS":
            filtered = filtered[filtered["Age"] >= 30]

    if squad and squad != "ALL":
        filtered = filtered[filtered["Squad"].apply(lambda s: squad in [c.strip() for c in str(s).split(",")])]

    cohort_match_count = len(filtered)
    if pos == "ALL":
        notice_banner = dmc.Alert(
            f"All Positions selected ({cohort_match_count:,} players): Percentiles are computed relative to each player's primary position group (DF, MF, FW). {explainer_text}",
            title=f"{attr} — Cross-Position Benchmark Context",
            color="yellow",
            variant="outline",
            radius="sm",
            p="sm",
            style={"fontSize": "12px", "backgroundColor": "var(--tl-surface-primary)", "borderColor": "var(--tl-border)"},
        )
    else:
        notice_banner = dmc.Box(
            dmc.Group(
                [
                    dmc.Group(
                        [
                            dmc.Badge(f"{pos} COHORT · {cohort_match_count:,}", color="lime", variant="light", size="xs"),
                            dmc.Text(f"{attr}: {explainer_text}", size="xs", c="var(--tl-text-secondary)"),
                        ],
                        gap="xs",
                        wrap="wrap",
                        align="center",
                    ),
                ],
                justify="space-between",
            ),
            p="sm",
            style={
                "backgroundColor": "var(--tl-surface-primary)",
                "border": "1px solid var(--tl-border)",
                "borderRadius": "6px",
            },
        )

    if filtered.empty:
        empty_fig = go.Figure()
        empty_fig.add_annotation(
            text="No players match the selected criteria.",
            showarrow=False,
            font=dict(color="#969D94", size=13),
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
        )
        empty_fig = style_figure(empty_fig, 380, theme=theme)
        empty_table = dmc.Alert("No candidates found.", color="yellow", variant="light")
        return notice_banner, empty_fig, empty_table

    # 3. Sort & Slice (tie-break deterministically by Minutes descending, then Player_Unique)
    filtered = filtered.sort_values([col, "Min", "Player_Unique"], ascending=[ascending, False, True])
    top_candidates = filtered.head(depth).copy()
    chart_candidates = top_candidates.sort_values([col, "Min", "Player_Unique"], ascending=[not ascending, True, False]).copy()

    # Editorial Top-3 Podium (elevated #1 broadcast spotlight + clean #2/#3 hierarchy)
    podium_cells = []
    podium_accents = [
        ("#B8F34A", "lime", "#1 LEADER", "radial-gradient(ellipse 85% 95% at 15% 50%, rgba(184, 243, 74, 0.11) 0%, transparent 72%), var(--tl-surface-primary)"),
        ("#6CD4A0", "teal", "#2", "var(--tl-surface-primary)"),
        ("#969D94", "gray", "#3", "var(--tl-surface-primary)"),
    ]
    for rank_idx, (_, pr) in enumerate(top_candidates.head(3).iterrows()):
        accent_hex, badge_col, rank_label, card_bg = podium_accents[rank_idx]
        p_score = float(pr[col])
        p_url = f"/player-profile?player={quote(str(pr['Player_Unique']))}"
        p_w, p_h = (56, 70) if rank_idx == 0 else (46, 58)
        podium_cells.append(
            dmc.GridCol(
                dcc.Link(
                    dmc.Box(
                        dmc.Group(
                            [
                                render_player_visual(pr["Player_Unique"], pos=pr["Pos"], ring_color=accent_hex if rank_idx == 0 else None, width=p_w, height=p_h, aspect="4:5", radius=6),
                                dmc.Box(
                                    [
                                        dmc.Group(
                                            [
                                                dmc.Badge(rank_label, color=badge_col, variant="filled" if rank_idx == 0 else "light", size="xs"),
                                                dmc.Text(
                                                    f"{p_score:.1f}th pct",
                                                    fw=700,
                                                    size="xs",
                                                    style={"color": accent_hex, "fontVariantNumeric": "tabular-nums"},
                                                ),
                                            ],
                                            justify="space-between",
                                            align="center",
                                            wrap="nowrap",
                                        ),
                                        dmc.Text(
                                            pr["Player"],
                                            fw=700,
                                            size="md" if rank_idx == 0 else "sm",
                                            c="var(--tl-text-primary)",
                                            className="scout-candidate-name",
                                            truncate="end",
                                            mt=3,
                                        ),
                                        dmc.Text(
                                            f"{pr['Squad']} · {_format_dimension_headline(pr, attr)}",
                                            size="11.5px",
                                            c="var(--tl-text-muted)",
                                            truncate="end",
                                            mt=2,
                                            style={"fontVariantNumeric": "tabular-nums"},
                                        ),
                                    ],
                                    style={"minWidth": 0, "flex": 1},
                                ),
                            ],
                            gap="sm",
                            align="center",
                            wrap="nowrap",
                        ),
                        className="tl-card tl-card-interactive",
                        p="sm" if rank_idx == 0 else "xs",
                        style={"borderTop": f"2.5px solid {accent_hex}", "background": card_bg, "height": "100%"},
                    ),
                    href=p_url,
                    style={"textDecoration": "none", "color": "inherit", "display": "block"},
                    className="scout-player-link",
                ),
                span={"base": 12, "sm": 4},
            )
        )

    notice = html.Div([
        notice_banner,
        dmc.Space(h=10),
        dmc.Grid(podium_cells, gap="sm", align="stretch"),
    ])

    # 4. Distribution Spectrum Bar Chart (skipped when Distribution Chart tab is inactive)
    if skip_chart:
        fig = dash.no_update
    else:
        chart_height = max(390, min(800, len(chart_candidates) * 28 + 100))
        comp_title = f" ({comp})" if comp and comp != "ALL" else ""
        age_title = f" [{age_group}]" if age_group and age_group != "ALL" else ""
        chart_title = f"Top {len(chart_candidates)} {pos_display}{comp_title}{age_title} — {attr}"

        nat_col = "Nation_Display" if "Nation_Display" in chart_candidates.columns else "Nation_Clean"
        scores_list = [float(v) for v in chart_candidates[col].tolist()]
        bar_colors = [get_percentile_tier(val)["bar_color"] for val in scores_list]

        fig = go.Figure(
            go.Bar(
                x=chart_candidates[col],
                y=chart_candidates["Player_Unique"],
                orientation="h",
                marker=dict(
                    color=bar_colors,
                    line=dict(color="#101310", width=0.6),
                ),
                text=chart_candidates[col].apply(lambda v: f"{v:.1f}"),
                textposition="outside",
                cliponaxis=False,
                textfont=dict(color="#F0F2EB", size=10.5),
                customdata=chart_candidates[["Player", "Squad", "Pos", nat_col, "Min"]].values,
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Percentile: <b>%{x:.1f}</b><br>"
                    "Club: %{customdata[1]}<br>"
                    "Position: %{customdata[2]}<br>"
                    "Nationality: %{customdata[3]}<br>"
                    "Minutes: %{customdata[4]:,}m"
                    "<extra></extra>"
                ),
            )
        )

        fig = style_figure(fig, height=chart_height, theme=theme)
        fig.add_vline(x=50, line_dash="dot", line_color="#969D94", line_width=1, opacity=0.45)
        fig.add_vline(x=90, line_dash="dash", line_color="#B8F34A", line_width=1, opacity=0.5)

        fig.update_layout(
            title=dict(text=chart_title, font=dict(color="#F0F2EB", size=13.5)),
            xaxis=dict(
                title=dict(text="Percentile (0–100)", font=dict(color="#969D94", size=11)),
                range=[0, 110],
                gridcolor="#232A23",
                tickfont=dict(color="#969D94", size=10),
            ),
            yaxis=dict(
                title="",
                gridcolor="rgba(0,0,0,0)",
                tickfont=dict(color="#F0F2EB", size=11),
                categoryorder="array",
                categoryarray=chart_candidates["Player_Unique"].tolist(),
                automargin=True,
            ),
            margin=dict(l=12, r=36, t=44, b=34),
        )

    if only_chart:
        return dash.no_update, fig, dash.no_update

    # 5. Leaderboard Matrix Table
    if effective_mode == "scout":
        hdr_s = {"textAlign": "right", "whiteSpace": "normal", "lineHeight": 1.15}
        if attr == "Finishing":
            extra_headers = [
                dmc.TableTh("GOALS / 90", style=hdr_s),
                dmc.TableTh("xG / 90", style=hdr_s),
                dmc.TableTh("G - xG", style=hdr_s),
                dmc.TableTh("xG / SHOT", style=hdr_s),
            ]
        elif attr in ["Passing", "Progression"]:
            extra_headers = [
                dmc.TableTh("PROG. PASS / 90", style=hdr_s),
                dmc.TableTh("PROG. CARRY / 90", style=hdr_s),
                dmc.TableTh("PASS ACC. %", style=hdr_s),
                dmc.TableTh("KEY PASS / 90", style=hdr_s),
            ]
        elif attr in ["Defending", "Aerial"]:
            extra_headers = [
                dmc.TableTh("pAdj DEFENDING", style=hdr_s),
                dmc.TableTh("RAW TKL+INT", style=hdr_s),
                dmc.TableTh("AERIALS WON / 90", style=hdr_s),
                dmc.TableTh("AERIAL WIN %", style=hdr_s),
            ]
        elif attr == "Creativity":
            extra_headers = [
                dmc.TableTh("KEY PASSES / 90", style=hdr_s),
                dmc.TableTh("xA / 90", style=hdr_s),
                dmc.TableTh("SCA / 90", style=hdr_s),
                dmc.TableTh("ASSISTS / 90", style=hdr_s),
            ]
        else:
            extra_headers = [
                dmc.TableTh("PASS ACC. %", style=hdr_s),
                dmc.TableTh("MISCONTROLS / 90", style=hdr_s),
                dmc.TableTh("DISPOSSESSED / 90", style=hdr_s),
                dmc.TableTh("DRIBBLES / 90", style=hdr_s),
            ]

        thead = dmc.TableThead(
            dmc.TableTr([
                dmc.TableTh("RANK", style={"minWidth": "46px"}),
                dmc.TableTh("PLAYER"),
                dmc.TableTh("CLUB"),
                dmc.TableTh("ROLE"),
                dmc.TableTh("MIN"),
                dmc.TableTh(f"{attr.upper()} PCT {'▲' if order == 'asc' else '▼'}", style={"color": "var(--tl-accent)", "fontWeight": "700", "textAlign": "right"}),
                *extra_headers,
                dmc.TableTh("PROFILE", style={"textAlign": "center"}),
            ])
        )

        rows = []
        for rank, (_, r) in enumerate(top_candidates.iterrows(), start=1):
            target_score = float(r[col])
            profile_url = f"/player-profile?player={quote(str(r['Player_Unique']))}"
            mins = float(r.get("Min", 0))
            aerial_tot = float(r.get("Won", 0.0) or 0.0) + float(r.get("Lost_stats_misc", 0.0) or 0.0)
            won_pct_str = f"{float(r.get('Won%', 0.0)):.1f}%" if aerial_tot > 0 else "—"

            if rank == 1:
                rank_badge = dmc.Badge(f"#{rank}", color="lime", variant="filled", size="xs")
            elif rank == 2:
                rank_badge = dmc.Badge(f"#{rank}", color="teal", variant="light", size="xs")
            elif rank == 3:
                rank_badge = dmc.Badge(f"#{rank}", color="gray", variant="light", size="xs")
            else:
                rank_badge = dmc.Badge(f"#{rank}", color="gray", variant="outline", size="xs")

            if attr == "Finishing":
                extra_cells = [
                    dmc.TableTd(dmc.Text(f"{r.get('Gls_per90', 0.0):.2f}", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('xG_per90', 0.0):.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{float(r.get('G-xG', 0.0)):+.2f}", size="xs", fw=600, style={"color": ACCENT if float(r.get("G-xG", 0.0)) >= 0 else "#D9A441", "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{float(r.get('npxG/Sh', 0.0)):.2f}" if int(r.get("Sh", 0) or 0) > 0 else "—", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                ]
            elif attr in ["Passing", "Progression"]:
                extra_cells = [
                    dmc.TableTd(dmc.Text(f"{r.get('PrgP_per90', 0.0):.1f}", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('PrgC_per90', 0.0):.1f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{float(r.get('Cmp%', 0.0)):.1f}%", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('KP_per90', 0.0):.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                ]
            elif attr in ["Defending", "Aerial"]:
                padj_def = float(r.get("Tkl_pAdj_per90", 0.0) + r.get("Int_pAdj_per90", 0.0))
                raw_def = float(r.get("Tkl_per90", 0.0) + r.get("Int_per90", 0.0))
                extra_cells = [
                    dmc.TableTd(dmc.Text(f"{padj_def:.2f}", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{raw_def:.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('Won_per90', 0.0):.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(won_pct_str, size="xs", fw=600, style={"color": ACCENT if (aerial_tot > 0 and float(r.get("Won%", 0.0)) >= 60) else "var(--tl-text-secondary)", "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                ]
            elif attr == "Creativity":
                extra_cells = [
                    dmc.TableTd(dmc.Text(f"{r.get('KP_per90', 0.0):.2f}", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('xA_per90', 0.0):.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('SCA_per90', 0.0):.2f}", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('Ast_per90', 0.0):.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                ]
            else:
                extra_cells = [
                    dmc.TableTd(dmc.Text(f"{float(r.get('Cmp%', 0.0)):.1f}%", size="xs", fw=600, style={"color": TEXT, "fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('Mis_per90', 0.0):.2f}", size="xs", c="var(--tl-below)", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('Dis_per90', 0.0):.2f}", size="xs", c="var(--tl-below)", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                    dmc.TableTd(dmc.Text(f"{r.get('Succ_per90', 0.0):.2f}", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums", "textAlign": "right"})),
                ]

            rows.append(
                dmc.TableTr([
                    dmc.TableTd(rank_badge),
                    dmc.TableTd(render_candidate_cell(r, portrait_size=34, show_club=False, show_flag_age=True)),
                    dmc.TableTd([
                        dmc.Text(r["Squad"], size="xs", fw=600, style={"color": TEXT}),
                        dmc.Text(r.get("Comp_Clean", ""), size="10.5px", c="dimmed"),
                    ]),
                    dmc.TableTd([
                        position_badge(r["Pos"]),
                        dmc.Text(r.get("SubRole", ""), size="10.5px", c="dimmed", mt=2),
                    ]),
                    dmc.TableTd(dmc.Text(f"{int(mins):,}m", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums"})),
                    render_percentile_cell(target_score, show_bar=True),
                    *extra_cells,
                    dmc.TableTd(
                        dmc.Group(
                            [
                                html.Button(
                                    html.Span("+ Compare", className="tl-queue-label"),
                                    type="button",
                                    className="tl-queue-compare-btn",
                                    **{"data-compare-player": str(r["Player_Unique"])},
                                ),
                                render_dossier_action_link(profile_url),
                            ],
                            gap=6,
                            justify="center",
                            wrap="nowrap",
                        ),
                        style={"textAlign": "center"},
                    ),
                ])
            )

        tbody = dmc.TableTbody(rows)
        table = dmc.Table(
            [thead, tbody],
            striped=False,
            highlightOnHover=True,
            withTableBorder=False,
            className="scout-sticky-table scout-compact-table",
            style={"fontSize": "12px"},
        )
        return notice, fig, table

    # FULL 7D MATRIX VIEW
    thead = dmc.TableThead(
        dmc.TableTr([
            dmc.TableTh("RANK", style={"minWidth": "52px"}),
            dmc.TableTh("PLAYER"),
            dmc.TableTh("CLUB / LEAGUE"),
            dmc.TableTh("ROLE"),
            dmc.TableTh("NAT"),
            dmc.TableTh("MINUTES"),
            dmc.TableTh(f"{attr.upper()} SCORE {'▲' if order == 'asc' else '▼'}", style={"color": "var(--tl-accent)", "fontWeight": "700", "textAlign": "right"}),
            dmc.TableTh("TACTICAL DNA"),
            dmc.TableTh("FIN", style={"textAlign": "right"}),
            dmc.TableTh("CRE", style={"textAlign": "right"}),
            dmc.TableTh("PAS", style={"textAlign": "right"}),
            dmc.TableTh("PRG", style={"textAlign": "right"}),
            dmc.TableTh("DEF", style={"textAlign": "right"}),
            dmc.TableTh("SEC", style={"textAlign": "right"}),
            dmc.TableTh("AER", style={"textAlign": "right"}),
            dmc.TableTh("PROFILE", style={"textAlign": "center"}),
        ])
    )

    rows = []
    for rank, (_, r) in enumerate(top_candidates.iterrows(), start=1):
        target_score = float(r[col])
        profile_url = f"/player-profile?player={quote(str(r['Player_Unique']))}"
        mins = float(r.get("Min", 0))

        if rank == 1:
            rank_badge = dmc.Badge(f"#{rank}", color="lime", variant="filled", size="xs")
        elif rank == 2:
            rank_badge = dmc.Badge(f"#{rank}", color="teal", variant="light", size="xs")
        elif rank == 3:
            rank_badge = dmc.Badge(f"#{rank}", color="gray", variant="light", size="xs")
        else:
            rank_badge = dmc.Badge(f"#{rank}", color="gray", variant="outline", size="xs")

        rows.append(
            dmc.TableTr([
                dmc.TableTd(rank_badge),
                dmc.TableTd(render_candidate_cell(r, portrait_size=32, show_club=False, show_flag_age=False)),
                dmc.TableTd([
                    dmc.Text(r["Squad"], size="xs", fw=500, style={"color": TEXT}),
                    dmc.Text(r.get("Comp_Clean", ""), size="10.5px", c="dimmed"),
                ]),
                dmc.TableTd([
                    position_badge(r["Pos"]),
                    dmc.Text(r.get("SubRole", ""), size="10.5px", c="dimmed", mt=2),
                ]),
                dmc.TableTd(dmc.Text(r.get("Nation_Display", r["Nation_Clean"]), size="xs", style={"color": TEXT})),
                dmc.TableTd(dmc.Text(f"{int(mins):,}m", size="xs", c="dimmed", style={"fontVariantNumeric": "tabular-nums"})),
                render_percentile_cell(target_score, show_bar=True),
                dmc.TableTd(dmc.Text(r.get("PlayingStyle_Name", "Specialist"), size="xs", c="var(--tl-text-secondary)")),
                render_percentile_cell(r["Finishing_Score"], show_bar=True),
                render_percentile_cell(r["Creativity_Score"], show_bar=True),
                render_percentile_cell(r["Passing_Score"], show_bar=True),
                render_percentile_cell(r["Progression_Score"], show_bar=True),
                render_percentile_cell(r["Defending_Score"], show_bar=True),
                render_percentile_cell(r.get("BallSecurity_Score", 0.0), show_bar=True),
                render_percentile_cell(r.get("Aerial_Score", 0.0), show_bar=True),
                dmc.TableTd(render_dossier_action_link(profile_url), style={"textAlign": "center"}),
            ])
        )

    tbody = dmc.TableTbody(rows)
    table = dmc.Table(
        [thead, tbody],
        striped=False,
        highlightOnHover=True,
        withTableBorder=False,
        className="scout-compact-table scout-sticky-table",
        style={"fontSize": "12px"},
    )
    return notice, fig, table
