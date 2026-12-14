from urllib.parse import quote, unquote

import dash
from dash import html, dcc, Input, Output, State, ALL, callback, clientside_callback, ctx
import dash_mantine_components as dmc
import pandas as pd
import numpy as np

from app.utils.data_loader import (
    load_data,
    get_unique_squads,
    get_unique_nations,
    get_unique_competitions,
    get_unique_subroles,
)
from app.utils.styling import (
    BORDER,
    ATTRIBUTE_COLUMNS,
    create_page_header,
    get_percentile_tier,
    position_badge,
    render_candidate_cell,
    render_percentile_cell,
)
from app.utils.metric_definitions import SAMPLE_SIZE_THRESHOLD
from app.utils.player_portraits import render_player_visual
from app.utils.football_visuals import render_subrole_pitch_svg, render_league_pill

dash.register_page(__name__, path="/player-explorer", name="Explore Players", title="Explore Players — TOUCHLINE")

df = load_data()
unique_squads = get_unique_squads()
unique_nations = get_unique_nations()
unique_competitions = get_unique_competitions()
unique_subroles = get_unique_subroles()

PAGE_SIZE = 15

def layout(comp=None, pos=None, age=None, subrole=None, **kwargs):
    init_pos = pos if pos in ("DF", "MF", "FW") else "ALL"
    init_comp = unquote(str(comp)).strip() if comp else "ALL"
    if init_comp not in unique_competitions:
        init_comp = "ALL"
    init_age = age if age in ("U21", "U23", "PRIME", "30PLUS") else "ALL"
    init_subrole = unquote(str(subrole)).strip() if subrole else "ALL"
    if init_subrole not in unique_subroles:
        init_subrole = "ALL"

    return dmc.Container(
    [
        create_page_header(
            eyebrow="DISCOVERY POOL",
            title="Explore Players",
            subtitle="Screen 1,692 Big 5 outfielders (≥600 mins) across Cards, Table, and Full Matrix views.",
            badge_text=f"{len(df):,} Outfielders",
        ),

        # COMMAND FILTER BAR
        dmc.Box(
            [
                dmc.Grid(
                    [
                        dmc.GridCol(
                            dmc.TextInput(
                                id="explorer-search",
                                placeholder="Search player name...",
                                debounce=300,
                                leftSection=html.Img(src="/assets/search.svg", alt="", style={"width": "13px", "height": "13px", "display": "block"}),
                                leftSectionPointerEvents="none",
                                className="scout-search-input",
                                size="xs",
                            ),
                            span={"base": 12, "sm": 6, "md": 3},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="explorer-pos",
                                data=[
                                    {"label": "Pos: All", "value": "ALL"},
                                    {"label": "Defenders (DF)", "value": "DF"},
                                    {"label": "Midfielders (MF)", "value": "MF"},
                                    {"label": "Forwards (FW)", "value": "FW"},
                                ],
                                value=init_pos,
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 3, "md": 2},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="explorer-subrole",
                                data=[{"label": "Role: All", "value": "ALL"}] + [
                                    {"label": s, "value": s} for s in unique_subroles
                                ],
                                value=init_subrole,
                                size="xs",
                                searchable=True,
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 3, "md": 2},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="explorer-comp",
                                data=[{"label": "League: Big 5", "value": "ALL"}] + [
                                    {"label": c, "value": c} for c in unique_competitions
                                ],
                                value=init_comp,
                                size="xs",
                                searchable=True,
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 4, "md": 2},
                        ),
                        dmc.GridCol(
                            dmc.Select(
                                id="explorer-age-preset",
                                data=[
                                    {"label": "Age: All", "value": "ALL"},
                                    {"label": "U-21 (≤21)", "value": "U21"},
                                    {"label": "U-23 (≤23)", "value": "U23"},
                                    {"label": "Prime (24–29)", "value": "PRIME"},
                                    {"label": "30+", "value": "30PLUS"},
                                ],
                                value=init_age,
                                size="xs",
                                allowDeselect=False,
                            ),
                            span={"base": 6, "sm": 4, "md": 1},
                        ),
                        dmc.GridCol(
                            dmc.Button(
                                [
                                    dmc.Text("Filters", size="12px", fw=600),
                                    dmc.Badge(id="explorer-active-filters-badge", children="0", size="xs", variant="outline", color="gray", ml=6),
                                ],
                                id="explorer-filter-drawer-btn",
                                variant="default",
                                size="xs",
                                fullWidth=True,
                                style={"borderColor": BORDER, "backgroundColor": "var(--tl-surface-secondary)", "height": "30px"},
                            ),
                            span={"base": 12, "sm": 4, "md": 2},
                        ),
                    ],
                    gap="xs",
                    align="center",
                ),

                dmc.Collapse(
                    id="explorer-advanced-collapse",
                    opened=False,
                    children=dmc.Box(
                        [
                            dmc.Grid(
                                [
                                    dmc.GridCol(
                                        dmc.Select(
                                            id="explorer-sort-attr",
                                            label="Sort Metric",
                                            data=[
                                                {"label": f"{name} (Percentile)", "value": col}
                                                for name, col in ATTRIBUTE_COLUMNS.items()
                                            ] + [
                                                {"label": "Finishing Diff (G - xG)", "value": "G-xG"},
                                                {"label": "Shot Quality (npxG/Sh)", "value": "npxG/Sh"},
                                                {"label": "Minutes Played", "value": "Min"},
                                                {"label": "Goals + Assists (G+A)", "value": "G+A"},
                                                {"label": "Goals", "value": "Gls"},
                                                {"label": "Assists", "value": "Ast"},
                                                {"label": "Expected Goals (xG)", "value": "xG"},
                                                {"label": "pAdj Defending Actions", "value": "Tkl_pAdj_per90"},
                                                {"label": "Age", "value": "Age"},
                                            ],
                                            value="Finishing_Score",
                                            searchable=True,
                                            allowDeselect=False,
                                        ),
                                        span={"base": 12, "sm": 6, "md": 3},
                                    ),
                                    dmc.GridCol(
                                        dmc.Select(
                                            id="explorer-sort-order",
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
                                    dmc.GridCol(
                                        dmc.Select(
                                            id="explorer-squad",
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
                                            id="explorer-nation",
                                            label="Nationality",
                                            data=[{"label": "All Nationalities", "value": "ALL"}] + [
                                                {"label": n, "value": n} for n in unique_nations
                                            ],
                                            value="ALL",
                                            searchable=True,
                                            allowDeselect=False,
                                        ),
                                        span={"base": 12, "sm": 6, "md": 3},
                                    ),
                                ],
                                gap="sm",
                            ),
                            dmc.Space(h=10),
                            dmc.Grid(
                                [
                                    dmc.GridCol(
                                        dmc.Box([
                                            dmc.Text("MIN MINUTES", size="10px", fw=600, c="var(--tl-text-muted)", mb=4),
                                            dmc.Slider(
                                                id="explorer-min-minutes",
                                                min=600, max=3000, step=100, value=600,
                                                marks=[{"value": 600, "label": "600m"}, {"value": 1500, "label": "1500m"}, {"value": 2500, "label": "2500m"}],
                                                color="lime", size="xs",
                                            ),
                                        ]),
                                        span={"base": 12, "sm": 6, "md": 3},
                                    ),
                                    dmc.GridCol(
                                        dmc.Box([
                                            dmc.Text("MIN PRIMARY SCORE", size="10px", fw=600, c="var(--tl-text-muted)", mb=4),
                                            dmc.Slider(
                                                id="explorer-min-score",
                                                min=0, max=90, step=5, value=0,
                                                marks=[{"value": 0, "label": "0"}, {"value": 50, "label": "50"}, {"value": 80, "label": "80"}],
                                                color="lime", size="xs",
                                            ),
                                        ]),
                                        span={"base": 12, "sm": 6, "md": 3},
                                    ),
                                    dmc.GridCol(
                                        dmc.Select(
                                            id="explorer-sec-attr",
                                            label="Secondary Threshold",
                                            data=[{"label": "None", "value": "NONE"}] + [
                                                {"label": name, "value": col} for name, col in ATTRIBUTE_COLUMNS.items()
                                            ],
                                            value="NONE",
                                            searchable=True,
                                            allowDeselect=False,
                                        ),
                                        span={"base": 12, "sm": 6, "md": 3},
                                    ),
                                    dmc.GridCol(
                                        dmc.Box([
                                            dmc.Text("MIN SECONDARY SCORE", size="10px", fw=600, c="var(--tl-text-muted)", mb=4),
                                            dmc.Slider(
                                                id="explorer-sec-score",
                                                min=0, max=90, step=5, value=0,
                                                marks=[{"value": 0, "label": "0"}, {"value": 50, "label": "50"}, {"value": 80, "label": "80"}],
                                                color="lime", size="xs",
                                            ),
                                        ]),
                                        span={"base": 12, "sm": 6, "md": 3},
                                    ),
                                ],
                                gap="sm",
                                align="flex-end",
                            ),
                        ],
                        mt="sm",
                        pt="sm",
                        pb="xs",
                        style={"borderTop": "1px solid var(--tl-border-subtle)"},
                    ),
                ),
            ],
            className="scout-band scout-band--flush",
            pb="md",
            style={"borderBottom": "1px solid var(--tl-border-subtle)"},
        ),

        # RESULTS WORKSPACE
        dmc.Box(
            [
                dmc.Group(
                    [
                        dmc.Group(
                            [
                                dmc.Text(id="explorer-count-label", size="xs", fw=600, c="var(--tl-text-primary)"),
                                dmc.Badge("pAdj · Positional Pct", size="xs", variant="outline", color="gray"),
                            ],
                            gap="xs",
                            align="center",
                        ),
                        dmc.Group(
                            [
                                dmc.SegmentedControl(
                                    id="explorer-view-mode",
                                    data=[
                                        {"label": "Cards", "value": "cards"},
                                        {"label": "Table", "value": "scout"},
                                        {"label": "Full Matrix", "value": "analyst"},
                                    ],
                                    value="scout",
                                    size="xs",
                                    persistence=True,
                                    persistence_type="local",
                                ),
                                dmc.Pagination(
                                    id="explorer-pagination",
                                    total=1,
                                    value=1,
                                    color="lime",
                                    size="xs",
                                ),
                            ],
                            gap="sm",
                            align="center",
                            wrap="wrap",
                        ),
                    ],
                    justify="space-between",
                    align="center",
                    mb="sm",
                    mt="md",
                    wrap="wrap",
                    gap="sm",
                ),
                html.Div(id="explorer-table-container"),
                dmc.Group(
                    [
                        dmc.Text("Positional percentiles (0–100) reflect standing within each player's position group.", size="11px", c="var(--tl-text-muted)"),
                        dmc.Pagination(
                            id="explorer-pagination-bottom",
                            total=1,
                            value=1,
                            color="lime",
                            size="xs",
                        ),
                    ],
                    justify="space-between",
                    align="center",
                    mt="md",
                    wrap="wrap",
                    gap="sm",
                ),
            ]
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
    Output("explorer-advanced-collapse", "opened"),
    Input("explorer-filter-drawer-btn", "n_clicks"),
    State("explorer-advanced-collapse", "opened"),
    prevent_initial_call=True,
)

clientside_callback(
    """
    function() {
        return 1;
    }
    """,
    Output("explorer-pagination", "value", allow_duplicate=True),
    Input("explorer-search", "value"),
    Input("explorer-pos", "value"),
    Input("explorer-subrole", "value"),
    Input("explorer-comp", "value"),
    Input("explorer-squad", "value"),
    Input("explorer-nation", "value"),
    Input("explorer-age-preset", "value"),
    Input("explorer-sort-attr", "value"),
    Input("explorer-sort-order", "value"),
    Input("explorer-min-minutes", "value"),
    Input("explorer-min-score", "value"),
    Input("explorer-sec-attr", "value"),
    Input("explorer-sec-score", "value"),
    prevent_initial_call=True,
)


@callback(
    Output("explorer-sort-attr", "value"),
    Output("explorer-sort-order", "value"),
    Input({"type": "explorer-sort-col", "col": ALL}, "n_clicks"),
    State("explorer-sort-attr", "value"),
    State("explorer-sort-order", "value"),
    prevent_initial_call=True,
)
def sort_by_column_header(n_clicks_list, current_attr, current_order):
    if not ctx.triggered or not any(n_clicks_list or []):
        return dash.no_update, dash.no_update
    trig_val = ctx.triggered[0].get("value")
    if not trig_val:
        return dash.no_update, dash.no_update
    trig_id = ctx.triggered_id
    if not isinstance(trig_id, dict) or "col" not in trig_id:
        return dash.no_update, dash.no_update

    clicked_col = trig_id["col"]
    if clicked_col == current_attr:
        next_order = "asc" if current_order == "desc" else "desc"
        return dash.no_update, next_order
    return clicked_col, "desc"


@callback(
    Output("explorer-active-filters-badge", "children"),
    Output("explorer-active-filters-badge", "variant"),
    Input("explorer-squad", "value"),
    Input("explorer-nation", "value"),
    Input("explorer-min-minutes", "value"),
    Input("explorer-min-score", "value"),
    Input("explorer-sec-attr", "value"),
    Input("explorer-sec-score", "value"),
)
def update_advanced_filter_badge(squad, nation, min_min, min_score, sec_attr, sec_score):
    active = 0
    if squad and squad != "ALL":
        active += 1
    if nation and nation != "ALL":
        active += 1
    if min_min and min_min > 600:
        active += 1
    if min_score and min_score > 0:
        active += 1
    if sec_attr and sec_attr != "NONE" and sec_score and sec_score > 0:
        active += 1
    if active > 0:
        return f"{active}", "filled"
    return "0", "outline"


clientside_callback(
    """
    function(val, total) {
        return [val || 1, total || 1];
    }
    """,
    Output("explorer-pagination-bottom", "value"),
    Output("explorer-pagination-bottom", "total"),
    Input("explorer-pagination", "value"),
    Input("explorer-pagination", "total"),
)

clientside_callback(
    """
    function(bottomVal) {
        if (bottomVal !== null && bottomVal !== undefined) {
            return bottomVal;
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("explorer-pagination", "value", allow_duplicate=True),
    Input("explorer-pagination-bottom", "value"),
    prevent_initial_call=True,
)


@callback(
    Output("explorer-table-container", "children"),
    Output("explorer-count-label", "children"),
    Output("explorer-pagination", "total"),
    Input("explorer-search", "value"),
    Input("explorer-pos", "value"),
    Input("explorer-subrole", "value"),
    Input("explorer-comp", "value"),
    Input("explorer-squad", "value"),
    Input("explorer-nation", "value"),
    Input("explorer-age-preset", "value"),
    Input("explorer-sort-attr", "value"),
    Input("explorer-sort-order", "value"),
    Input("explorer-min-minutes", "value"),
    Input("explorer-min-score", "value"),
    Input("explorer-sec-attr", "value"),
    Input("explorer-sec-score", "value"),
    Input("explorer-pagination", "value"),
    Input("explorer-view-mode", "value"),
)
def update_explorer_table(search, pos, subrole, comp, squad, nation, age_preset, sort_attr, sort_order, min_min, min_score, sec_attr, sec_score, page, local_view_mode="scout", **kwargs):
    if local_view_mode == "cards":
        effective_mode = "cards"
    elif local_view_mode == "analyst" or kwargs.get("scout_analyst_mode") == "analyst":
        effective_mode = "analyst"
    else:
        effective_mode = "scout"

    filtered = df.copy()

    if search and str(search).strip():
        query = str(search).strip().lower()
        filtered = filtered[filtered["Player"].str.lower().str.contains(query, na=False)]

    if pos and pos != "ALL":
        filtered = filtered[filtered["Pos"] == pos]

    if subrole and subrole != "ALL" and "SubRole" in filtered.columns:
        filtered = filtered[filtered["SubRole"] == subrole]

    if comp and comp != "ALL":
        filtered = filtered[filtered["Comp_Clean"].apply(lambda c: comp in [x.strip() for x in str(c).split(",")])]

    if squad and squad != "ALL":
        filtered = filtered[filtered["Squad"].apply(lambda s: squad in [c.strip() for c in str(s).split(",")])]

    if nation and nation != "ALL":
        filtered = filtered[filtered["Nation_Clean"] == nation]

    if age_preset and age_preset != "ALL":
        if age_preset == "U21":
            filtered = filtered[(filtered["Age"] > 0) & (filtered["Age"] <= 21)]
        elif age_preset == "U23":
            filtered = filtered[(filtered["Age"] > 0) & (filtered["Age"] <= 23)]
        elif age_preset == "PRIME":
            filtered = filtered[(filtered["Age"] >= 24) & (filtered["Age"] <= 29)]
        elif age_preset == "30PLUS":
            filtered = filtered[filtered["Age"] >= 30]

    if min_min and min_min > 600:
        filtered = filtered[filtered["Min"] >= min_min]

    if min_score and min_score > 0 and sort_attr in filtered.columns:
        filtered = filtered[filtered[sort_attr] >= min_score]

    if sec_attr and sec_attr != "NONE" and sec_score and sec_score > 0 and sec_attr in filtered.columns:
        filtered = filtered[filtered[sec_attr] >= sec_score]

    ascending = (sort_order == "asc")
    if sort_attr == "G+A":
        filtered = filtered.assign(_ga_sort=filtered["Gls"].fillna(0) + filtered["Ast"].fillna(0)).sort_values(
            "_ga_sort", ascending=ascending
        )
    elif sort_attr and sort_attr in filtered.columns:
        filtered = filtered.sort_values(sort_attr, ascending=ascending)

    total_matching = len(filtered)
    total_pages = max(1, int(np.ceil(total_matching / PAGE_SIZE)))

    if page is None or page < 1:
        page = 1
    elif page > total_pages:
        page = total_pages

    start_idx = (page - 1) * PAGE_SIZE
    end_idx = min(start_idx + PAGE_SIZE, total_matching)
    page_df = filtered.iloc[start_idx:end_idx]

    if total_matching == 0:
        count_text = "No players match the selected filters."
    else:
        count_text = f"Showing {start_idx + 1}–{end_idx} of {total_matching} matching players"

    # 1. CARDS VIEW
    if effective_mode == "cards":
        if total_matching == 0:
            return dmc.Box(
                dmc.Text("No players matched your filter criteria.", size="sm", c="var(--tl-text-muted)"),
                className="tl-card",
                p="xl",
                style={"textAlign": "center"},
            ), count_text, total_pages

        cards = []
        for _, r in page_df.iterrows():
            uid = r["Player_Unique"]
            mins = int(r.get("Min", 0))
            gls = int(r.get("Gls", 0)) if pd.notna(r.get("Gls")) else 0
            ast = int(r.get("Ast", 0)) if pd.notna(r.get("Ast")) else 0
            subrole_str = r.get("SubRole", r["Pos"])
            scores = sorted(
                [(attr, float(r[c])) for attr, c in ATTRIBUTE_COLUMNS.items()],
                key=lambda x: x[1],
                reverse=True,
            )
            top_3 = scores[:3]

            mini_bars = [
                dmc.Box(
                    [
                        dmc.Group(
                            [
                                dmc.Text(
                                    {"Ball Security": "Security"}.get(a_name, a_name),
                                    size="10.5px",
                                    fw=600,
                                    c="var(--tl-text-secondary)",
                                    truncate="end",
                                ),
                                dmc.Text(
                                    f"{a_val:.0f}",
                                    size="10.5px",
                                    fw=700,
                                    style={"color": get_percentile_tier(a_val)["color"], "fontVariantNumeric": "tabular-nums"},
                                ),
                            ],
                            justify="space-between",
                            gap=4,
                            wrap="nowrap",
                            mb=3,
                        ),
                        html.Div(
                            html.Div(
                                className="scout-pct-fill",
                                style={"width": f"{max(4.0, min(100.0, a_val)):.1f}%", "backgroundColor": get_percentile_tier(a_val)["bar_color"]},
                            ),
                            className="scout-pct-track",
                            style={"width": "100%"},
                        ),
                    ]
                )
                for a_name, a_val in top_3
            ]

            cards.append(
                dmc.Box(
                    [
                        dcc.Link(
                            dmc.Box(
                                [
                                    dmc.Group(
                                        [
                                            render_player_visual(uid, pos=r["Pos"], width=56, height=70, radius=6, aspect="4:5", show_vignette=True),
                                            dmc.Box(
                                                [
                                                    dmc.Group(
                                                        [
                                                            dmc.Text(r["Player"], size="sm", fw=700, c="var(--tl-text-primary)", className="scout-candidate-name", truncate="end", style={"flex": 1, "minWidth": 0}),
                                                            render_subrole_pitch_svg(subrole_str, width=40, height=25, show_tooltip=False),
                                                        ],
                                                        gap=6,
                                                        align="center",
                                                        wrap="nowrap",
                                                    ),
                                                    dmc.Group(
                                                        [
                                                            dmc.Text(f"{r['Squad']} · Age {int(r['Age'])}", size="11px", c="var(--tl-text-muted)", truncate="end"),
                                                            render_league_pill(r.get("Comp_Clean", "")),
                                                        ],
                                                        gap=6,
                                                        mt=2,
                                                        wrap="wrap",
                                                    ),
                                                    dmc.Group(
                                                        [
                                                            position_badge(r["Pos"], subrole_str, size="xs"),
                                                            dmc.Text(r.get("PlayingStyle_Name", ""), size="11px", c="var(--tl-text-secondary)", truncate="end"),
                                                        ],
                                                        gap=6,
                                                        mt=6,
                                                        wrap="nowrap",
                                                    ),
                                                ],
                                                style={"flex": 1, "minWidth": 0},
                                            ),
                                        ],
                                        gap="sm",
                                        align="center",
                                        wrap="nowrap",
                                        mb="sm",
                                    ),
                                    dmc.SimpleGrid(mini_bars, cols=3, spacing="xs", mb="sm"),
                                ]
                            ),
                            href=f"/player-profile?player={quote(str(uid))}",
                            style={"textDecoration": "none", "color": "inherit", "display": "block"},
                            className="scout-player-link",
                        ),
                        dmc.Group(
                            [
                                dmc.Text(
                                    f"{gls}G + {ast}A · {mins:,}m",
                                    size="11px",
                                    c="var(--tl-text-muted)",
                                    style={"fontVariantNumeric": "tabular-nums"},
                                ),
                                dmc.Group(
                                    [
                                        html.Button(
                                            html.Span("+ Compare", className="tl-queue-label"),
                                            type="button",
                                            className="tl-queue-compare-btn",
                                            **{"data-compare-player": str(uid)},
                                        ),
                                        dcc.Link(
                                            dmc.Text("Profile →", size="11.5px", fw=600, c="var(--tl-accent)"),
                                            href=f"/player-profile?player={quote(str(uid))}",
                                            style={"textDecoration": "none"},
                                        ),
                                    ],
                                    gap="xs",
                                    align="center",
                                ),
                            ],
                            justify="space-between",
                            align="center",
                            pt="xs",
                            style={"borderTop": "1px solid var(--tl-border-subtle)"},
                        ),
                    ],
                    className="tl-card tl-card-interactive",
                    p="sm",
                    style={"height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
                )
            )
        return dmc.SimpleGrid(cards, cols={"base": 1, "sm": 2, "lg": 3}, spacing="sm"), count_text, total_pages

    sort_arrow = " ▲" if ascending else " ▼"

    def col_header(label, col_key, align="left"):
        is_active = (sort_attr == col_key)
        th_label = f"{label}{sort_arrow}" if is_active else label
        th_style = {"textAlign": align} if align != "left" else {}
        justify_map = {"right": "flex-end", "center": "center", "left": "flex-start"}
        btn_style = {
            "color": "var(--tl-accent)" if is_active else "inherit",
            "fontWeight": "700" if is_active else "600",
            "justifyContent": justify_map.get(align, "flex-start"),
        }
        return dmc.TableTh(
            html.Button(
                th_label,
                id={"type": "explorer-sort-col", "col": col_key},
                type="button",
                n_clicks=0,
                className="scout-sort-header",
                style=btn_style,
                title=f"Sort by {label}",
            ),
            style=th_style,
        )

    # 2. CLEAN TABLE VIEW (7 columns: peak + secondary profile + explicit quick actions)
    if effective_mode == "scout":
        asset_label = f"PRIMARY SCOUTING ASSET{sort_arrow}" if "Score" in str(sort_attr) else "PRIMARY SCOUTING ASSET"
        thead = dmc.TableThead(
            dmc.TableTr([
                dmc.TableTh("PLAYER"),
                dmc.TableTh("CLUB / LEAGUE"),
                dmc.TableTh("ROLE & STYLE"),
                col_header("MINUTES", "Min"),
                col_header("G+A", sort_attr if sort_attr in ["Gls", "Ast", "G-xG"] else "G+A", align="center"),
                dmc.TableTh(asset_label),
                dmc.TableTh("ACTIONS", style={"textAlign": "right"}),
            ])
        )
        rows = []
        for _, r in page_df.iterrows():
            uid = r["Player_Unique"]
            mins = float(r.get("Min", 0))
            gls = int(r.get("Gls", 0)) if pd.notna(r.get("Gls")) else 0
            ast = int(r.get("Ast", 0)) if pd.notna(r.get("Ast")) else 0
            ga = gls + ast

            scores = sorted(
                [(attr, float(r[c])) for attr, c in ATTRIBUTE_COLUMNS.items()],
                key=lambda x: x[1],
                reverse=True,
            )
            top_attr, top_score = scores[0]
            sec_attr, sec_score = scores[1]
            tier_info = get_percentile_tier(top_score)

            rows.append(
                dmc.TableTr([
                    dmc.TableTd(render_candidate_cell(r, portrait_size=34, show_club=False, show_flag_age=True)),
                    dmc.TableTd(
                        dmc.Stack(
                            [
                                dmc.Text(r["Squad"], size="xs", fw=600, c="var(--tl-text-primary)"),
                                render_league_pill(r.get("Comp_Clean", "")),
                            ],
                            gap=3,
                            align="flex-start",
                        )
                    ),
                    dmc.TableTd([
                        position_badge(r["Pos"], r.get("SubRole", r["Pos"])),
                        dmc.Text(r.get("PlayingStyle_Name", "Specialist"), size="11px", c="var(--tl-text-muted)", mt=3),
                    ]),
                    dmc.TableTd([
                        dmc.Text(f"{int(mins):,}m", size="xs", fw=600, c="var(--tl-text-primary)", style={"fontVariantNumeric": "tabular-nums"}),
                        dmc.Text(
                            "Low sample" if mins < SAMPLE_SIZE_THRESHOLD else f"{mins / 90.0:.1f} × 90s",
                            size="10.5px",
                            c="var(--tl-below)" if mins < SAMPLE_SIZE_THRESHOLD else "var(--tl-text-muted)",
                            style={"fontVariantNumeric": "tabular-nums"},
                        ),
                    ]),
                    dmc.TableTd(
                        dmc.Group(
                            [
                                dmc.Text(str(ga), size="xs", fw=700, c="var(--tl-text-primary)", style={"fontVariantNumeric": "tabular-nums"}),
                                dmc.Text(f"({gls}G+{ast}A)", size="11px", c="var(--tl-text-muted)", style={"fontVariantNumeric": "tabular-nums"}),
                            ],
                            gap=4,
                            justify="center",
                        )
                    ),
                    dmc.TableTd(
                        dmc.Box(
                            [
                                dmc.Group(
                                    [
                                        dmc.Text(top_attr, size="11.5px", fw=600, c="var(--tl-text-primary)"),
                                        dmc.Text(
                                            f"{top_score:.1f}",
                                            size="11.5px",
                                            fw=700,
                                            style={"color": tier_info["color"], "fontVariantNumeric": "tabular-nums"},
                                        ),
                                    ],
                                    justify="space-between",
                                    gap="xs",
                                    mb=3,
                                ),
                                html.Div(
                                    html.Div(
                                        className="scout-pct-fill",
                                        style={"width": f"{max(4.0, min(100.0, top_score)):.1f}%", "backgroundColor": tier_info["bar_color"]},
                                    ),
                                    className="scout-pct-track",
                                    style={"width": "155px"},
                                ),
                                dmc.Text(
                                    f"2nd: {sec_attr} ({sec_score:.0f}th)",
                                    size="10px",
                                    c="var(--tl-text-muted)",
                                    mt=3,
                                    style={"fontVariantNumeric": "tabular-nums"},
                                ),
                            ],
                            style={"minWidth": "155px"},
                        )
                    ),
                    dmc.TableTd(
                        dmc.Group(
                            [
                                html.Button(
                                    "+",
                                    type="button",
                                    className="tl-queue-compare-btn",
                                    **{"data-compare-player": uid},
                                    title="Add to quick compare queue",
                                ),
                                dcc.Link(
                                    dmc.Button("Profile →", size="compact-xs", variant="light", color="lime"),
                                    href=f"/player-profile?player={quote(str(uid))}",
                                    style={"textDecoration": "none"},
                                ),
                            ],
                            gap=5,
                            justify="flex-end",
                            wrap="nowrap",
                        )
                    ),
                ])
            )
        if total_matching == 0:
            rows = [
                dmc.TableTr([
                    dmc.TableTd(
                        dmc.Box([
                            dmc.Text("No players matched your filter criteria.", size="xs", fw=600, c="var(--tl-text-primary)"),
                            dmc.Text("Try lowering the minimum minutes or threshold sliders.", size="11px", c="var(--tl-text-muted)", mt=2),
                        ], style={"textAlign": "center", "padding": "28px 12px"}),
                        tableProps={"colSpan": 7},
                    )
                ])
            ]
        tbody = dmc.TableTbody(rows)
        table = dmc.Table(
            [thead, tbody],
            striped=False,
            highlightOnHover=True,
            withTableBorder=False,
            withColumnBorders=False,
            className="scout-compact-table scout-sticky-table",
            style={"fontSize": "12.5px"},
        )
        return html.Div(table, className="scout-table-scroll"), count_text, total_pages

    # 3. FULL MATRIX VIEW (14 columns)
    thead = dmc.TableThead(
        dmc.TableTr([
            dmc.TableTh("PLAYER"),
            dmc.TableTh("CLUB / LEAGUE"),
            dmc.TableTh("ROLE"),
            dmc.TableTh("NAT"),
            col_header("AGE", "Age"),
            col_header("MINUTES", "Min"),
            col_header("G+A", sort_attr if sort_attr in ["Gls", "Ast", "G-xG"] else "G+A", align="right"),
            col_header("FIN", "Finishing_Score", align="right"),
            col_header("CRE", "Creativity_Score", align="right"),
            col_header("PAS", "Passing_Score", align="right"),
            col_header("PRG", "Progression_Score", align="right"),
            col_header("DEF", "Defending_Score", align="right"),
            col_header("SEC", "BallSecurity_Score", align="right"),
            col_header("AER", "Aerial_Score", align="right"),
        ])
    )

    rows = []
    for _, r in page_df.iterrows():
        nat_display = r.get("Nation_Display", r.get("Nation_Clean", "N/A"))
        age_str = str(int(r["Age"])) if r["Age"] > 0 else "—"
        mins = float(r.get("Min", 0))
        gls = int(r.get("Gls", 0)) if pd.notna(r.get("Gls")) else 0
        ast = int(r.get("Ast", 0)) if pd.notna(r.get("Ast")) else 0
        ga = gls + ast

        rows.append(
            dmc.TableTr([
                dmc.TableTd(render_candidate_cell(r, portrait_size=32, show_club=False, show_flag_age=False)),
                dmc.TableTd([
                    dmc.Text(r["Squad"], size="xs", fw=500, c="var(--tl-text-primary)"),
                    dmc.Text(r.get("Comp_Clean", ""), size="10.5px", c="var(--tl-text-muted)"),
                ]),
                dmc.TableTd([
                    position_badge(r["Pos"]),
                    dmc.Text(r.get("SubRole", ""), size="10.5px", c="var(--tl-text-muted)", mt=2),
                ]),
                dmc.TableTd(dmc.Text(nat_display, size="xs", c="var(--tl-text-primary)")),
                dmc.TableTd(dmc.Text(age_str, size="xs", c="var(--tl-text-primary)", style={"fontVariantNumeric": "tabular-nums"})),
                dmc.TableTd(dmc.Text(f"{int(mins):,}", size="xs", c="var(--tl-text-muted)", style={"fontVariantNumeric": "tabular-nums"})),
                dmc.TableTd(dmc.Text(str(ga), size="xs", fw=600, c="var(--tl-text-primary)", style={"fontVariantNumeric": "tabular-nums"})),
                render_percentile_cell(r["Finishing_Score"], show_bar=True),
                render_percentile_cell(r["Creativity_Score"], show_bar=True),
                render_percentile_cell(r["Passing_Score"], show_bar=True),
                render_percentile_cell(r["Progression_Score"], show_bar=True),
                render_percentile_cell(r["Defending_Score"], show_bar=True),
                render_percentile_cell(r["BallSecurity_Score"], show_bar=True),
                render_percentile_cell(r["Aerial_Score"], show_bar=True),
            ])
        )

    if total_matching == 0:
        rows = [
            dmc.TableTr([
                dmc.TableTd(
                    dmc.Box([
                        dmc.Text("No players matched your filter criteria.", size="xs", fw=600, c="var(--tl-text-primary)"),
                        dmc.Text("Try lowering the minimum minutes or threshold sliders.", size="11px", c="var(--tl-text-muted)", mt=2),
                    ], style={"textAlign": "center", "padding": "28px 12px"}),
                    tableProps={"colSpan": 14},
                )
            ])
        ]

    tbody = dmc.TableTbody(rows)
    table = dmc.Table(
        [thead, tbody],
        striped=False,
        highlightOnHover=True,
        withTableBorder=False,
        withColumnBorders=False,
        className="scout-compact-table scout-sticky-table",
        style={"fontSize": "12.5px"},
    )
    return html.Div(table, className="scout-table-scroll"), count_text, total_pages
