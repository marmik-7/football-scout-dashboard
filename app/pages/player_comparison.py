import re
import dash
from dash import html, dcc, Input, Output, State, callback, clientside_callback
from dash.exceptions import MissingCallbackContextException
import dash_mantine_components as dmc
import plotly.graph_objects as go
import pandas as pd
from urllib.parse import quote, unquote

from app.utils.data_loader import load_data, get_player_by_name, get_all_player_names
from app.utils.styling import (
    ATTRIBUTE_COLUMNS,
    create_page_header,
    create_workspace_band,
    get_percentile_tier,
    position_badge,
    render_dossier_action_link,
    render_diverging_delta_cell,
    style_figure,
)
from app.utils.charts import build_radar_chart, build_comparison_bars, PLAYER_COMPARE_COLORS
from app.utils.player_portraits import render_player_visual
from app.utils.metric_definitions import SAMPLE_SIZE_THRESHOLD
from app.utils.report_generator import build_comparison_report_pdf
from app.utils.football_visuals import render_league_pill

dash.register_page(__name__, path="/player-comparison", name="Compare", title="Compare Players — TOUCHLINE")

df = load_data()
all_player_names = get_all_player_names()

DEFAULT_PLAYERS = ["Erling Haaland", "Kylian Mbappé"]
if not all(p in all_player_names for p in DEFAULT_PLAYERS):
    DEFAULT_PLAYERS = all_player_names[:2]

BENCHMARK_PRESETS = [
    ("compare-preset-1", "Haaland vs Mbappé", ["Erling Haaland", "Kylian Mbappé"], "lime"),
    ("compare-preset-2", "Saka vs Foden", ["Bukayo Saka", "Phil Foden"], "cyan"),
    ("compare-preset-3", "Saliba vs Gabriel", ["William Saliba", "Gabriel Magalhães"], "teal"),
    ("compare-preset-4", "Rodri vs Rice", ["Rodri", "Declan Rice"], "gray"),
]


def _resolve_preset_players(pair):
    matched = []
    for target in pair:
        if target in all_player_names:
            matched.append(target)
        else:
            partial = [n for n in all_player_names if target.lower() in n.lower()]
            if partial:
                matched.append(partial[0])
    return matched if len(matched) >= 2 else DEFAULT_PLAYERS


def _resolve_player_param(raw_val):
    if not raw_val:
        return None
    dec = unquote(str(raw_val)).strip()
    if dec in all_player_names:
        return dec
    low = dec.lower()
    matches = [n for n in all_player_names if low in n.lower()]
    return matches[0] if matches else None


def layout(player1=None, player2=None, players=None, mode=None, **kwargs):
    init_players = []
    if players:
        raw_list = str(players).split("|") if "|" in str(players) else re.split(r",(?![^()]*\))", str(players))
        for raw_p in raw_list:
            resolved = _resolve_player_param(raw_p)
            if resolved and resolved not in init_players:
                init_players.append(resolved)
            if len(init_players) >= 4:
                break

    p1_res = _resolve_player_param(player1)
    if p1_res and p1_res not in init_players:
        init_players.append(p1_res)
    p2_res = _resolve_player_param(player2)
    if p2_res and p2_res not in init_players and len(init_players) < 4:
        init_players.append(p2_res)

    if len(init_players) == 0:
        init_players = DEFAULT_PLAYERS
    elif len(init_players) == 1:
        anchor = get_player_by_name(init_players[0])
        if anchor is not None:
            same_sub = df[
                (df["SubRole"] == anchor.get("SubRole", ""))
                & (df["Player_Unique"] != anchor["Player_Unique"])
                & (df["Min"] >= 900)
            ]
            if not same_sub.empty:
                partner = same_sub.sort_values("Min", ascending=False).iloc[0]["Player_Unique"]
                init_players.append(partner)
            else:
                init_players.append(all_player_names[0] if all_player_names[0] != init_players[0] else all_player_names[1])

    init_mode = mode if mode in ("per90", "total") else "per90"

    return dmc.Container(
        [
            dcc.Store(id="compare-url-sync-sink", storage_type="memory"),
            create_page_header(
                eyebrow="HEAD-TO-HEAD BENCHMARKING",
                title="Compare Players",
                subtitle="Place 2 to 4 players side by side across 7-axis percentile footprints, diverging deltas, and per-90 or season total rates.",
                badge_text="2–4 PLAYERS",
            ),

            # PLAYER SELECTION & PRESETS BAR
            dmc.Box(
                [
                    dmc.Group(
                        [
                            dmc.Box(
                                [
                                    dmc.Text("SELECTED PLAYERS (PLAYER #1 = BASELINE)", className="scout-section-kicker", mb=4),
                                    dmc.Group(
                                        [
                                            dmc.MultiSelect(
                                                id="compare-players-select",
                                                placeholder="Select 2 to 4 players (search name, club, or position)...",
                                                data=[{"label": name, "value": name} for name in init_players],
                                                value=init_players,
                                                maxValues=4,
                                                searchable=True,
                                                clearable=True,
                                                size="xs",
                                                style={"flex": 1, "minWidth": 0},
                                            ),
                                            dmc.Button(
                                                "⇄ Swap",
                                                id="compare-swap-btn",
                                                size="xs",
                                                variant="default",
                                                attributes={"title": "Swap Player #1 and Player #2"},
                                                style={"height": "30px", "flexShrink": 0, "fontSize": "11px"},
                                            ),
                                        ],
                                        gap="xs",
                                        align="center",
                                        wrap="nowrap",
                                    ),
                                ],
                                style={"flex": "1 1 340px", "minWidth": 0},
                            ),
                            dmc.Box(
                                [
                                    dmc.Text("QUICK MATCHUPS", className="scout-section-kicker", mb=4),
                                    dmc.Group(
                                        [
                                            dmc.Button(
                                                label,
                                                id=btn_id,
                                                size="xs",
                                                variant="outline",
                                                color="gray",
                                                style={"fontSize": "11px", "height": "28px"},
                                            )
                                            for btn_id, label, _, _ in BENCHMARK_PRESETS
                                        ],
                                        gap="xs",
                                        wrap="wrap",
                                    ),
                                ],
                                style={"minWidth": 0, "maxWidth": "100%"},
                            ),
                        ],
                        justify="space-between",
                        wrap="wrap",
                        gap="md",
                        align="center",
                    ),
                ],
                className="scout-command-toolbar",
                mb="xs",
            ),

            html.Div(id="compare-position-warning", style={"marginBottom": "12px"}),

            # HEAD-TO-HEAD CANDIDATE CARDS
            html.Div(id="compare-profiles-container", style={"marginBottom": "18px"}),

            # PRIMARY SPLIT WORKSPACE: LEFT CHARTS (5) | RIGHT VERDICT & DELTA MATRIX (7)
            dmc.Grid(
                [
                    dmc.GridCol(
                        create_workspace_band(
                            dmc.Tabs(
                                id="compare-tabs",
                                value="radar",
                                children=[
                                    dmc.TabsList([
                                        dmc.TabsTab("Radar Overlay (7D)", value="radar"),
                                        dmc.TabsTab("Grouped Bars", value="bars"),
                                    ]),
                                    dmc.TabsPanel(
                                        html.Div(
                                            dcc.Graph(
                                                id="compare-radar-chart",
                                                config={"displayModeBar": False, "responsive": True},
                                                responsive=True,
                                                style={"height": "380px", "width": "100%"},
                                            ),
                                            className="scout-chart-container",
                                        ),
                                        value="radar",
                                        pt="xs",
                                    ),
                                    dmc.TabsPanel(
                                        html.Div(
                                            dcc.Graph(
                                                id="compare-bar-chart",
                                                config={"displayModeBar": False, "responsive": True},
                                                responsive=True,
                                                style={"height": "380px", "width": "100%"},
                                            ),
                                            className="scout-chart-container",
                                        ),
                                        value="bars",
                                        pt="xs",
                                    ),
                                ],
                            ),
                            kicker="VISUAL FOOTPRINT",
                            title="Multi-Player Percentile Overlay",
                            subtitle="7-dimension percentile shape relative to Player #1 baseline",
                            className="scout-surface-panel scout-anchor-sticky",
                        ),
                        span={"base": 12, "lg": 5},
                    ),

                    dmc.GridCol(
                        create_workspace_band(
                            html.Div(id="compare-stats-table-container"),
                            kicker="SIDE-BY-SIDE STATISTICAL ENGINE",
                            title="Category-Grouped Comparison Matrix",
                            subtitle="Diverging deltas (+/- vs Player #1) across percentiles and match output",
                            extra_header=dmc.Group([
                                dmc.Switch(
                                    id="compare-delta-toggle",
                                    label="Show Deltas",
                                    checked=True,
                                    size="xs",
                                    color="lime",
                                ),
                                dmc.SegmentedControl(
                                    id="compare-metric-mode",
                                    data=[
                                        {"label": "Per-90", "value": "per90"},
                                        {"label": "Totals", "value": "total"},
                                    ],
                                    value=init_mode,
                                    size="xs",
                                ),
                                dmc.Button(
                                    "Export CSV",
                                    id="compare-export-btn",
                                    size="xs",
                                    variant="light",
                                    color="lime",
                                ),
                                dmc.Button(
                                    "Download PDF Report",
                                    id="compare-export-pdf-btn",
                                    size="xs",
                                    variant="outline",
                                    color="lime",
                                ),
                                dcc.Download(id="compare-download-csv"),
                                dcc.Download(id="compare-download-pdf"),
                            ], gap="xs", align="center", wrap="wrap"),
                            className="scout-band scout-band--flush",
                        ),
                        span={"base": 12, "lg": 7},
                    ),
                ],
                gap="lg",
                align="flex-start",
            ),
        ],
        fluid=True,
        p=0,
    )


# --------------------------------------------------
# CALLBACKS
# --------------------------------------------------

clientside_callback(
    """
    function(_pathname, indexData) {
        var players = (indexData && indexData.players) ? indexData.players : [];
        return players.map(function(rec) {
            return {
                label: rec.p + " (" + rec.s + ")",
                value: rec.u
            };
        });
    }
    """,
    Output("compare-players-select", "data"),
    Input("url", "pathname"),
    State("cmd-palette-index", "data"),
)


clientside_callback(
    """
    function(selectedPlayers, metricMode) {
        if (
            window.location &&
            window.location.pathname === "/player-comparison" &&
            Array.isArray(selectedPlayers) &&
            selectedPlayers.length > 0
        ) {
            var params = new URLSearchParams();
            params.set("players", selectedPlayers.slice(0, 4).join("|"));
            if (metricMode && metricMode !== "per90") {
                params.set("mode", metricMode);
            }
            var nextUrl = "/player-comparison?" + params.toString();
            if (window.location.pathname + window.location.search !== nextUrl) {
                window.history.replaceState(null, "", nextUrl);
            }
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("compare-url-sync-sink", "data"),
    Input("compare-players-select", "value"),
    Input("compare-metric-mode", "value"),
    prevent_initial_call=True,
)


@callback(
    Output("compare-players-select", "value"),
    [Input(btn_id, "n_clicks") for btn_id, _, _, _ in BENCHMARK_PRESETS],
    Input("compare-swap-btn", "n_clicks"),
    State("compare-players-select", "value"),
    prevent_initial_call=True,
)
def load_benchmark_preset(*args):
    triggered = dash.callback_context.triggered_id
    current_val = args[-1]
    if triggered == "compare-swap-btn":
        if isinstance(current_val, list) and len(current_val) >= 2:
            return [current_val[1], current_val[0]] + current_val[2:]
        return dash.no_update
    for btn_id, _, pair, _ in BENCHMARK_PRESETS:
        if triggered == btn_id:
            return _resolve_preset_players(pair)
    return dash.no_update


@callback(
    Output("compare-position-warning", "children"),
    Output("compare-radar-chart", "figure"),
    Output("compare-bar-chart", "figure"),
    Output("compare-stats-table-container", "children"),
    Output("compare-profiles-container", "children"),
    Input("compare-players-select", "value"),
    Input("compare-metric-mode", "value"),
    Input("compare-delta-toggle", "checked"),
    Input("compare-tabs", "value"),
)
def update_comparison_views(selected_names, metric_mode="per90", show_deltas=True, active_tab="both", theme="dark", **kwargs):
    try:
        trig_id = dash.ctx.triggered_id
    except MissingCallbackContextException:
        trig_id = None
    scout_analyst_mode = kwargs.get("scout_analyst_mode", "scout")
    theme = theme or "dark"
    players = [get_player_by_name(name) for name in (selected_names or []) if get_player_by_name(name) is not None]
    if len(players) < 2:
        warning_msg = dmc.Alert(
            "Select at least 2 players (up to 4) to generate the comparison matrix.",
            title="Selection Needed",
            color="yellow",
            variant="outline",
            radius="sm",
        )
        empty_fig = go.Figure()
        empty_fig.add_annotation(
            text="Select 2 to 4 players to view comparison charts.",
            showarrow=False,
            font=dict(color="#969D94", size=13),
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
        )
        empty_fig = style_figure(empty_fig, height=360, theme=theme)
        return warning_msg, empty_fig, empty_fig, html.Div(), html.Div()

    if trig_id == "compare-tabs":
        if active_tab == "bars":
            return dash.no_update, dash.no_update, build_comparison_bars(players, height=360, theme=theme), dash.no_update, dash.no_update
        return dash.no_update, build_radar_chart(players, include_position_avg=False, height=360, theme=theme), dash.no_update, dash.no_update, dash.no_update

    # 1. Head-to-Head Summary Banner
    p1 = players[0]
    p2 = players[1]
    p1_edges = []
    p2_edges = []
    for attr, col in ATTRIBUTE_COLUMNS.items():
        v1 = float(p1.get(col, 50.0))
        v2 = float(p2.get(col, 50.0))
        diff = v2 - v1
        if diff >= 6.0:
            p2_edges.append((attr, diff, v2, v1))
        elif diff <= -6.0:
            p1_edges.append((attr, abs(diff), v1, v2))

    p1_edges.sort(key=lambda x: x[1], reverse=True)
    p2_edges.sort(key=lambda x: x[1], reverse=True)

    m1 = float(p1.get("Min", 0))
    m2 = float(p2.get("Min", 0))

    p1_edge_str = ", ".join([f"{e[0]} (+{e[1]:.1f})" for e in p1_edges[:3]]) if p1_edges else "Balanced output across baseline traits"
    p2_edge_str = ", ".join([f"{e[0]} (+{e[1]:.1f})" for e in p2_edges[:3]]) if p2_edges else "Balanced output across candidate traits"

    sample_warning_items = []
    if m1 < SAMPLE_SIZE_THRESHOLD:
        sample_warning_items.append(f"{p1['Player']} ({int(m1)}m < 900m)")
    if m2 < SAMPLE_SIZE_THRESHOLD:
        sample_warning_items.append(f"{p2['Player']} ({int(m2)}m < 900m)")

    sample_badge_ui = dmc.Badge(
        "Limited Sample: " + " · ".join(sample_warning_items),
        color="yellow",
        variant="outline",
        size="xs",
    ) if sample_warning_items else None

    primary_tradeoff = f"{p1_edges[0][0]} ({p1['Player']})" if p1_edges else "Baseline profile"
    alt_tradeoff = f"{p2_edges[0][0]} ({p2['Player']})" if p2_edges else "Candidate profile"

    executive_verdict = dmc.Accordion(
        dmc.AccordionItem(
            [
                dmc.AccordionControl(
                    dmc.Group(
                        [
                            dmc.Text("Head-to-Head Verdict & Key Trade-Offs", size="xs", fw=600, c="var(--tl-text-primary)"),
                            dmc.Badge(
                                "ANALYST VIEW" if scout_analyst_mode == "analyst" else "HEAD-TO-HEAD",
                                color="lime",
                                variant="light",
                                size="xs",
                            ),
                            *([sample_badge_ui] if sample_badge_ui else []),
                        ],
                        gap="xs",
                        wrap="wrap",
                    )
                ),
                dmc.AccordionPanel(
                    dmc.Box(
                        [
                            dmc.Text(
                                "EXECUTIVE HEAD-TO-HEAD RECRUITMENT VERDICT",
                                size="10.5px",
                                fw=700,
                                c="var(--tl-accent)",
                                style={"letterSpacing": "0.08em"},
                                mb="xs",
                            ),
                            dmc.Grid(
                                [
                                    dmc.GridCol(
                                        dmc.Box(
                                            [
                                                dmc.Group(
                                                    [
                                                        html.Span("●", style={"color": PLAYER_COMPARE_COLORS[0], "fontSize": "12px", "flexShrink": 0}),
                                                        dmc.Text(f"Baseline Starter Advantage: {p1['Player']}", size="xs", fw=700, c="var(--tl-text-primary)", style={"lineHeight": 1.25}),
                                                    ],
                                                    gap=6,
                                                    wrap="nowrap",
                                                    align="center",
                                                ),
                                                dmc.Text(f"Leads in: {p1_edge_str}.", size="12px", c="var(--tl-text-secondary)", mt=4, style={"lineHeight": 1.45}),
                                            ],
                                            pt=8,
                                            style={"borderTop": f"2px solid {PLAYER_COMPARE_COLORS[0]}", "height": "100%"},
                                        ),
                                        span={"base": 12, "sm": 6},
                                    ),
                                    dmc.GridCol(
                                        dmc.Box(
                                            [
                                                dmc.Group(
                                                    [
                                                        html.Span("●", style={"color": PLAYER_COMPARE_COLORS[1], "fontSize": "12px", "flexShrink": 0}),
                                                        dmc.Text(f"Target Alternative Advantage: {p2['Player']}", size="xs", fw=700, c="var(--tl-text-primary)", style={"lineHeight": 1.25}),
                                                    ],
                                                    gap=6,
                                                    wrap="nowrap",
                                                    align="center",
                                                ),
                                                dmc.Text(f"Leads in: {p2_edge_str}.", size="12px", c="var(--tl-text-secondary)", mt=4, style={"lineHeight": 1.45}),
                                            ],
                                            pt=8,
                                            style={"borderTop": f"2px solid {PLAYER_COMPARE_COLORS[1]}", "height": "100%"},
                                        ),
                                        span={"base": 12, "sm": 6},
                                    ),
                                ],
                                gap="md",
                                mb="xs",
                                align="stretch",
                            ),
                            dmc.Text(
                                f"Key Trade-Off: Prioritize {primary_tradeoff} vs {alt_tradeoff}. "
                                + ("Different position cohorts—percentiles benchmark each player against their own position. " if p1["Pos"] != p2["Pos"] else f"Same {p1['Pos']} position cohort. ")
                                + "Higher percentiles reflect higher event rates, not automatic superiority in every tactical system.",
                                size="12px",
                                c="var(--tl-text-muted)",
                                style={"lineHeight": 1.45},
                            ),
                        ]
                    )
                ),
            ],
            value="verdict",
        ),
        variant="contained",
        radius="sm",
        mt="md",
        styles={
            "item": {"backgroundColor": "var(--tl-surface-primary)", "borderColor": "var(--tl-border)"},
            "control": {"padding": "8px 14px"},
            "content": {"padding": "8px 14px 14px"},
        },
    )

    # 2. Cross-Position Analytical Warning (only show alert when cohorts differ)
    positions = set(p["Pos"] for p in players)
    if len(positions) > 1:
        cross_pos_warning = dmc.Alert(
            f"Mixed Position Cohorts ({', '.join(sorted(positions))}): Percentiles measure standing within each player's own position cohort, not across positions.",
            title="Cross-Position Benchmark Context",
            color="yellow",
            variant="outline",
            radius="sm",
            p="sm",
            style={"fontSize": "12px", "backgroundColor": "var(--tl-surface-primary)", "borderColor": "var(--tl-border)"},
        )
    else:
        cross_pos_warning = html.Div()

    # 3. Build Multi-Player Charts (defer inactive tab chart when running in browser)
    radar_fig = dash.no_update if (trig_id is not None and active_tab == "bars") else build_radar_chart(players, include_position_avg=False, height=360, theme=theme)
    bar_fig = dash.no_update if (trig_id is not None and active_tab == "radar") else build_comparison_bars(players, height=360, theme=theme)

    # 4. Category-Grouped Side-by-Side Comparison Matrix
    is_per90 = (metric_mode == "per90")
    suffix = " / 90" if is_per90 else " (Total)"

    table_headers = [
        dmc.TableTh(
            "METRIC / DIMENSION",
            style={"width": "220px", "minWidth": "175px"},
        )
    ]
    for i, p in enumerate(players):
        color = PLAYER_COMPARE_COLORS[i % len(PLAYER_COMPARE_COLORS)]
        role_badge = (
            dmc.Badge("BASELINE", color="lime", variant="filled", size="xs", style={"flexShrink": 0})
            if i == 0
            else dmc.Badge(f"PLAYER #{i+1}", color="gray", variant="outline", size="xs", style={"flexShrink": 0})
        )
        table_headers.append(
            dmc.TableTh(
                dmc.Group([
                    render_player_visual(p.get("Player_Unique", p["Player"]), pos=p.get("Pos"), ring_color=color, width=30, height=38, radius=5, aspect="4:5"),
                    dmc.Box([
                        dmc.Group([
                            html.Span("●", style={"color": color, "fontSize": "10px", "lineHeight": 1}),
                            dmc.Text(p["Player"], fw=700, c="var(--tl-text-primary)", size="xs", style={"whiteSpace": "nowrap"}),
                        ], gap=5, wrap="nowrap", justify="flex-end"),
                        dmc.Group([
                            role_badge,
                            dmc.Text(f"{p['Squad']}", size="10.5px", c="var(--tl-text-muted)", style={"whiteSpace": "nowrap"}),
                        ], gap=5, mt=3, wrap="nowrap", justify="flex-end"),
                    ]),
                ], gap="xs", align="center", wrap="nowrap", justify="flex-end"),
                style={"textAlign": "right"},
            )
        )
    thead = dmc.TableThead(dmc.TableTr(table_headers))

    def make_section_banner(label):
        return dmc.TableTr(
            dmc.TableTd(
                dmc.Text(label, size="10px", fw=700, c="var(--tl-accent)", style={"letterSpacing": "0.08em"}),
                tableProps={"colSpan": len(players) + 1},
                style={"backgroundColor": "var(--tl-surface-secondary)", "paddingTop": "8px", "paddingBottom": "8px"},
            )
        )

    def make_row(label, values_fn, is_header=False, is_percentile=False, is_numeric=False, precision=1):
        cells = [
            dmc.TableTd(
                dmc.Text(
                    label,
                    fw=600 if is_header else 500,
                    c="var(--tl-text-primary)" if is_header else "var(--tl-text-secondary)",
                    size="xs",
                )
            )
        ]
        baseline_num = None
        for i, p in enumerate(players):
            raw_val = values_fn(p)
            if is_header:
                cells.append(dmc.TableTd(dmc.Text(str(raw_val), fw=600, c="var(--tl-text-primary)", size="xs")))
            elif is_percentile or is_numeric:
                try:
                    num = float(raw_val)
                    if i == 0:
                        baseline_num = num
                    if i > 0 and baseline_num is not None and show_deltas:
                        cells.append(
                            render_diverging_delta_cell(
                                num,
                                baseline_num,
                                is_percentile=is_percentile,
                                decimals=precision,
                            )
                        )
                    else:
                        if is_percentile:
                            tier_info = get_percentile_tier(num)
                            val_span = dmc.Text(f"{num:.1f}", fw=700, size="xs", style={"color": tier_info["color"], "fontVariantNumeric": "tabular-nums"})
                        else:
                            val_span = dmc.Text(
                                f"{num:.{precision}f}" if precision > 0 else f"{int(round(num))}",
                                fw=600,
                                size="xs",
                                c="var(--tl-text-primary)",
                                style={"fontVariantNumeric": "tabular-nums"},
                            )
                        content = (
                            dmc.Group([val_span, dmc.Badge("REF", size="xs", variant="outline", color="gray")], gap=6, align="center", justify="flex-end")
                            if (i == 0 and show_deltas)
                            else val_span
                        )
                        cells.append(dmc.TableTd(content, style={"textAlign": "right"} if i == 0 else None))
                except (ValueError, TypeError):
                    cells.append(dmc.TableTd(dmc.Text(str(raw_val), fw=400, size="xs", c="var(--tl-text-primary)")))
            else:
                cells.append(dmc.TableTd(dmc.Text(str(raw_val), fw=400, size="xs", c="var(--tl-text-primary)")))
        return dmc.TableTr(cells)

    core_rows = [
        make_row("Minutes Played (90s)", lambda p: f"{int(p['Min']):,}m ({int(p['Min']) / 90.0:.1f} × 90s)"),
        make_section_banner("7D POSITIONAL PERCENTILES (0–100)"),
        make_row("Finishing", lambda p: p["Finishing_Score"], is_percentile=True),
        make_row("Creativity", lambda p: p["Creativity_Score"], is_percentile=True),
        make_row("Passing", lambda p: p["Passing_Score"], is_percentile=True),
        make_row("Progression", lambda p: p["Progression_Score"], is_percentile=True),
        make_row("Defending (pAdj)", lambda p: p["Defending_Score"], is_percentile=True),
        make_row("Ball Security", lambda p: p["BallSecurity_Score"], is_percentile=True),
        make_row("Aerial", lambda p: p["Aerial_Score"], is_percentile=True),
        make_section_banner(f"CORE OUTPUT{' / 90' if is_per90 else ' (TOTAL)'}"),
        make_row(f"Goals{suffix}", lambda p: p["Gls_per90"] if is_per90 else p["Gls"], is_numeric=True, precision=2 if is_per90 else 0),
        make_row(f"Expected Goals (xG){suffix}", lambda p: p["xG_per90"] if is_per90 else p["xG"], is_numeric=True, precision=2),
        make_row(f"Assists{suffix}", lambda p: p["Ast_per90"] if is_per90 else p["Ast"], is_numeric=True, precision=2 if is_per90 else 0),
        make_row(f"Expected Assists (xA){suffix}", lambda p: p["xA_per90"] if is_per90 else p["xA"], is_numeric=True, precision=2),
        make_row(f"Progressive Passes{suffix}", lambda p: p["PrgP_per90"] if is_per90 else p["PrgP"], is_numeric=True, precision=1 if is_per90 else 0),
        make_row(f"pAdj Tackles + Int{suffix}", lambda p: (p.get("Tkl_pAdj_per90", 0.0) + p.get("Int_pAdj_per90", 0.0)) if is_per90 else (p.get("Tkl_pAdj", 0.0) + p.get("Int_pAdj", 0.0)), is_numeric=True, precision=2 if is_per90 else 1),
    ]

    full_rows = [
        make_section_banner("IDENTITY & AVAILABILITY"),
        make_row("Club / League", lambda p: f"{p['Squad']} · {p.get('Comp_Clean', '')}"),
        make_row("Position / Sub-Role", lambda p: f"{p['Pos']} · {p.get('SubRole', 'N/A')}"),
        make_row("Age (Birth Year)", lambda p: f"{p['Age']} ({p['Born']})"),
        make_row("Matches / Starts", lambda p: f"{int(p.get('MP', 0))} MP · {int(p.get('Starts', 0))} Starts"),
        make_row("Minutes Played (90s)", lambda p: f"{int(p['Min']):,}m ({int(p['Min']) / 90.0:.1f} × 90s)"),
        make_row("Playing Style Archetype", lambda p: p.get("PlayingStyle_Name", "N/A"), is_header=True),

        make_section_banner("7D POSITIONAL PERCENTILES (0–100)"),
        make_row("Finishing", lambda p: p["Finishing_Score"], is_percentile=True),
        make_row("Creativity", lambda p: p["Creativity_Score"], is_percentile=True),
        make_row("Passing", lambda p: p["Passing_Score"], is_percentile=True),
        make_row("Progression", lambda p: p["Progression_Score"], is_percentile=True),
        make_row("Defending (pAdj)", lambda p: p["Defending_Score"], is_percentile=True),
        make_row("Ball Security", lambda p: p["BallSecurity_Score"], is_percentile=True),
        make_row("Aerial", lambda p: p["Aerial_Score"], is_percentile=True),

        make_section_banner("SCORING & CHANCE CREATION"),
        make_row(f"Goals{suffix}", lambda p: p["Gls_per90"] if is_per90 else p["Gls"], is_numeric=True, precision=2 if is_per90 else 0),
        make_row(f"Expected Goals (xG){suffix}", lambda p: p["xG_per90"] if is_per90 else p["xG"], is_numeric=True, precision=2),
        make_row(f"Non-Penalty xG{suffix}", lambda p: p["npxG_per90"] if is_per90 else p["npxG"], is_numeric=True, precision=2),
        make_row("Finishing Diff (G − xG)", lambda p: p.get("G-xG", 0.0), is_numeric=True, precision=2),
        make_row("Shot Quality (npxG / Sh)", lambda p: "—" if int(p.get("Sh", 0) or 0) == 0 else p.get("npxG/Sh", 0.0), is_numeric=True, precision=3),
        make_row(f"Assists{suffix}", lambda p: p["Ast_per90"] if is_per90 else p["Ast"], is_numeric=True, precision=2 if is_per90 else 0),
        make_row(f"Expected Assists (xA){suffix}", lambda p: p["xA_per90"] if is_per90 else p["xA"], is_numeric=True, precision=2),
        make_row(f"Key Passes{suffix}", lambda p: p["KP_per90"] if is_per90 else p["KP"], is_numeric=True, precision=2 if is_per90 else 0),
        make_row(f"Shot-Creating Actions{suffix}", lambda p: p["SCA_per90"] if is_per90 else p["SCA"], is_numeric=True, precision=2 if is_per90 else 0),

        make_section_banner("POSSESSION & PROGRESSION"),
        make_row("Pass Completion %", lambda p: p["Cmp%"], is_numeric=True, precision=1),
        make_row(f"Touches{suffix}", lambda p: p["Touches_per90"] if is_per90 else p["Touches"], is_numeric=True, precision=1 if is_per90 else 0),
        make_row(f"Passes Received{suffix}", lambda p: p["Rec_per90"] if is_per90 else p["Rec"], is_numeric=True, precision=1 if is_per90 else 0),
        make_row(f"Progressive Passes{suffix}", lambda p: p["PrgP_per90"] if is_per90 else p["PrgP"], is_numeric=True, precision=1 if is_per90 else 0),
        make_row(f"Progressive Carries{suffix}", lambda p: p["PrgC_per90"] if is_per90 else p["PrgC"], is_numeric=True, precision=1 if is_per90 else 0),
        make_row(f"Successful Take-Ons{suffix}", lambda p: p["Succ_per90"] if is_per90 else p["Succ"], is_numeric=True, precision=2 if is_per90 else 0),

        make_section_banner("DEFENDING (RAW & pAdj) & AERIAL"),
        make_row(f"pAdj Tackles + Int{suffix}", lambda p: (p.get("Tkl_pAdj_per90", 0.0) + p.get("Int_pAdj_per90", 0.0)) if is_per90 else (p.get("Tkl_pAdj", 0.0) + p.get("Int_pAdj", 0.0)), is_numeric=True, precision=2 if is_per90 else 1),
        make_row(f"Raw Tackles + Int{suffix}", lambda p: (p.get("Tkl_per90", 0.0) + p.get("Int_per90", 0.0)) if is_per90 else (p.get("Tkl", 0.0) + p.get("Int", 0.0)), is_numeric=True, precision=2 if is_per90 else 0),
        make_row(f"pAdj Clearances{suffix}", lambda p: p.get("Clr_pAdj_per90", 0.0) if is_per90 else p.get("Clr_pAdj", 0.0), is_numeric=True, precision=2 if is_per90 else 1),
        make_row(f"pAdj Ball Recoveries{suffix}", lambda p: p.get("Recov_pAdj_per90", 0.0) if is_per90 else p.get("Recov_pAdj", 0.0), is_numeric=True, precision=2 if is_per90 else 1),
        make_row("Aerial Duel Win %", lambda p: "— (0 contested)" if (float(p.get("Won", 0) or 0) + float(p.get("Lost_stats_misc", 0) or 0)) == 0 else p.get("Won%", 0.0), is_numeric=True, precision=1),
    ]

    def _wrap_matrix_table(tr_rows):
        return html.Div(
            dmc.Table(
                [thead, dmc.TableTbody(tr_rows)],
                striped=False,
                highlightOnHover=True,
                withTableBorder=False,
                withColumnBorders=False,
                className="scout-compact-table scout-sticky-table",
                style={"fontSize": "12.5px"},
            ),
            className="scout-table-scroll",
        )

    table_tabs = dmc.Tabs(
        [
            dmc.TabsList(
                [
                    dmc.TabsTab("Core Comparison", value="core"),
                    dmc.TabsTab("Full Metric Matrix", value="full"),
                ],
                mb="xs",
            ),
            dmc.TabsPanel(_wrap_matrix_table(core_rows), value="core"),
            dmc.TabsPanel(_wrap_matrix_table(full_rows), value="full"),
        ],
        value="core",
    )

    # Tale of the Tape: 7-Dimension Lead Tally across selected players
    dim_leads = [0] * len(players)
    for _attr, _col in ATTRIBUTE_COLUMNS.items():
        vals = [float(p.get(_col, 0.0) or 0.0) for p in players]
        max_v = max(vals)
        winners = [idx for idx, v in enumerate(vals) if abs(v - max_v) < 1e-6]
        if len(winners) == 1:
            dim_leads[winners[0]] += 1

    tape_cells = []
    for i, p in enumerate(players):
        color = PLAYER_COMPARE_COLORS[i % len(PLAYER_COMPARE_COLORS)]
        wins = dim_leads[i]
        pct_w = (wins / 7.0) * 100.0
        tape_cells.append(
            dmc.Box(
                [
                    dmc.Group(
                        [
                            dmc.Group(
                                [
                                    html.Span("●", style={"color": color, "fontSize": "10px"}),
                                    dmc.Text(p["Player"], size="xs", fw=600, c="var(--tl-text-primary)", truncate="end"),
                                ],
                                gap=5,
                                wrap="nowrap",
                                style={"minWidth": 0, "flex": 1},
                            ),
                            dmc.Text(
                                f"{wins}/7 leads",
                                size="11px",
                                fw=700,
                                c=color,
                                style={"fontVariantNumeric": "tabular-nums", "flexShrink": 0},
                            ),
                        ],
                        justify="space-between",
                        wrap="nowrap",
                        mb=5,
                    ),
                    html.Div(
                        html.Div(
                            className="scout-pct-fill",
                            style={"width": f"{max(6.0, pct_w):.1f}%", "backgroundColor": color},
                        ),
                        className="scout-pct-track",
                        style={"width": "100%"},
                    ),
                ]
            )
        )
    tape_strip = dmc.Box(tape_cells, className="tl-tape-strip")

    stats_matrix_ui = html.Div([tape_strip, table_tabs, executive_verdict])

    # 5. Concise Candidate Cards (clean identity + 4 key stats, no repeated pill clutter)
    profile_cards = []
    n_players = len(players)
    lg_span = 4 if n_players == 3 else 6
    for i, p in enumerate(players):
        color = PLAYER_COMPARE_COLORS[i % len(PLAYER_COMPARE_COLORS)]
        dossier_href = f"/player-profile?player={quote(str(p.get('Player_Unique', p['Player'])))}"

        card = dmc.GridCol(
            dmc.Box(
                [
                    dmc.Group([
                        dmc.Group([
                            render_player_visual(p.get("Player_Unique", p["Player"]), pos=p.get("Pos"), ring_color=color, width=54, height=68, aspect="4:5", radius=6, show_vignette=True),
                            dmc.Box([
                                dmc.Group([
                                    html.Span("●", style={"color": color, "fontSize": "11px", "lineHeight": 1, "flexShrink": 0}),
                                    dmc.Text(p["Player"], fw=700, c="var(--tl-text-primary)", size="md", style={"lineHeight": 1.2}),
                                    dmc.Badge("BASELINE" if i == 0 else f"#{i+1}", color="lime" if i == 0 else "gray", variant="light", size="xs", style={"flexShrink": 0}),
                                ], gap="xs", align="center", wrap="wrap"),
                                dmc.Group([
                                    position_badge(p["Pos"], p.get("SubRole", p["Pos"])),
                                    render_league_pill(p.get("Comp_Clean", "")),
                                    dmc.Text(
                                        f"{p['Squad']} · Age {p['Age']} · {int(p.get('Min', 0)):,}m",
                                        size="12px",
                                        c="var(--tl-text-muted)",
                                    ),
                                ], gap=6, mt=5, align="center", wrap="wrap"),
                            ], style={"minWidth": 0, "flex": 1}),
                        ], gap="sm", align="center", wrap="nowrap", style={"minWidth": 0, "flex": 1}),
                        dmc.Box(
                            render_dossier_action_link(dossier_href, label="Profile →"),
                            style={"flexShrink": 0},
                        ),
                    ], justify="space-between", align="flex-start", wrap="nowrap", gap="sm"),

                    dmc.SimpleGrid(
                        [
                            dmc.Box([
                                dmc.Text("GOALS / 90", className="scout-section-kicker"),
                                dmc.Text(f"{float(p.get('Gls_per90', 0.0)):.2f}", size="13.5px", fw=700, c="var(--tl-text-primary)", style={"fontVariantNumeric": "tabular-nums"}),
                            ]),
                            dmc.Box([
                                dmc.Text("xG / 90" if p.get("Pos") == "FW" else ("xA / 90" if p.get("Pos") == "MF" else "AERIAL %"), className="scout-section-kicker"),
                                dmc.Text(
                                    f"{float(p.get('xG_per90', 0.0)):.2f}" if p.get("Pos") == "FW" else (
                                        f"{float(p.get('xA_per90', 0.0)):.2f}" if p.get("Pos") == "MF" else f"{float(p.get('Won%', 0.0)):.1f}%"
                                    ),
                                    size="13.5px",
                                    fw=700,
                                    c="var(--tl-text-primary)",
                                    style={"fontVariantNumeric": "tabular-nums"},
                                ),
                            ]),
                            dmc.Box([
                                dmc.Text("SHOTS / 90" if p.get("Pos") == "FW" else ("PRG PASS / 90" if p.get("Pos") == "MF" else "pAdj TKL+INT"), className="scout-section-kicker"),
                                dmc.Text(
                                    f"{float(p.get('Sh_per90', 0.0)):.2f}" if p.get("Pos") == "FW" else (
                                        f"{float(p.get('PrgP_per90', 0.0)):.1f}" if p.get("Pos") == "MF" else f"{float(p.get('Tkl_pAdj_per90', 0.0)) + float(p.get('Int_pAdj_per90', 0.0)):.2f}"
                                    ),
                                    size="13.5px",
                                    fw=700,
                                    c="var(--tl-text-primary)",
                                    style={"fontVariantNumeric": "tabular-nums"},
                                ),
                            ]),
                            dmc.Box([
                                dmc.Text("STYLE", className="scout-section-kicker"),
                                dmc.Text(p.get("PlayingStyle_Name", "Specialist"), size="13px", fw=600, c="var(--tl-text-secondary)", truncate="end"),
                            ]),
                        ],
                        cols={"base": 2, "xs": 4},
                        spacing="xs",
                        pt="sm",
                        mt="sm",
                        style={"borderTop": "1px solid var(--tl-border-subtle)"},
                    ),
                ],
                className="tl-card",
                p="md",
                style={
                    "borderTop": f"3px solid {color}",
                    "height": "100%",
                },
            ),
            span={"base": 12, "md": 6, "lg": lg_span},
        )
        profile_cards.append(card)

    profiles_container = dmc.Grid(profile_cards, gap="md", align="stretch")

    return cross_pos_warning, radar_fig, bar_fig, stats_matrix_ui, profiles_container


@callback(
    Output("compare-download-csv", "data"),
    Input("compare-export-btn", "n_clicks"),
    State("compare-players-select", "value"),
    State("compare-metric-mode", "value"),
    prevent_initial_call=True,
)
def export_comparison_csv(n_clicks, selected_names, metric_mode):
    if not selected_names or len(selected_names) < 2:
        return dash.no_update
    players = [get_player_by_name(name) for name in selected_names if get_player_by_name(name) is not None]
    if len(players) < 2:
        return dash.no_update

    rows_data = []
    for i, p in enumerate(players):
        role_tag = "BASELINE" if i == 0 else f"TARGET #{i}"
        rows_data.append({
            "Recruitment_Role": role_tag,
            "Player": p["Player"],
            "Squad": p["Squad"],
            "Competition": p.get("Comp_Clean", "Big 5"),
            "Position": p["Pos"],
            "Tactical_SubRole": p.get("SubRole", "N/A"),
            "Age": p["Age"],
            "Minutes": p["Min"],
            "PlayingStyle_DNA": p.get("PlayingStyle_Name", "N/A"),
            "Finishing_Score": round(float(p["Finishing_Score"]), 1),
            "Creativity_Score": round(float(p["Creativity_Score"]), 1),
            "Passing_Score": round(float(p["Passing_Score"]), 1),
            "Progression_Score": round(float(p["Progression_Score"]), 1),
            "Defending_Score_pAdj": round(float(p["Defending_Score"]), 1),
            "BallSecurity_Score": round(float(p["BallSecurity_Score"]), 1),
            "Aerial_Score": round(float(p["Aerial_Score"]), 1),
            "Goals_per90": round(float(p.get("Gls_per90", 0.0)), 2),
            "xG_per90": round(float(p.get("xG_per90", 0.0)), 2),
            "Finishing_Diff_G_minus_xG": round(float(p.get("G-xG", 0.0)), 2),
            "Shot_Quality_npxG_per_Sh": round(float(p.get("npxG/Sh", 0.0)), 2),
            "Assists_per90": round(float(p.get("Ast_per90", 0.0)), 2),
            "xA_per90": round(float(p.get("xA_per90", 0.0)), 2),
            "PrgP_per90": round(float(p.get("PrgP_per90", 0.0)), 1),
            "PrgC_per90": round(float(p.get("PrgC_per90", 0.0)), 1),
            "pAdj_Defending_per90": round(float(p.get("Tkl_pAdj_per90", 0.0) + p.get("Int_pAdj_per90", 0.0)), 2),
        })
    df_exp = pd.DataFrame(rows_data)
    ref_name = re.sub(r"[^\w\-]", "_", players[0]["Player"].replace(" ", "_"))
    return dcc.send_data_frame(df_exp.to_csv, f"scout_comparison_{ref_name}_matrix.csv", index=False)


@callback(
    Output("compare-download-pdf", "data"),
    Input("compare-export-pdf-btn", "n_clicks"),
    State("compare-players-select", "value"),
    State("compare-metric-mode", "value"),
    prevent_initial_call=True,
)
def download_comparison_report_pdf(n_clicks, selected_names, metric_mode):
    if not n_clicks or not selected_names or len(selected_names) < 2:
        return dash.no_update
    pdf_bytes = build_comparison_report_pdf(selected_names[:2], metric_mode=metric_mode or "per90")
    slug = "_vs_".join(re.sub(r"[^\w\-]", "_", n.replace(" ", "_")).lower() for n in selected_names[:2])
    return dcc.send_bytes(pdf_bytes, f"touchline_comparison_{slug}.pdf")
