"""
TOUCHLINE — Similar Players (/similar-players)
7-dimensional cosine similarity discovery with benchmark <-> top-match pairing,
plain-English similarity drivers, expandable tactical differences, and ranked candidates.
"""
import dash
from dash import html, dcc, callback, clientside_callback, Input, Output, State
import dash_mantine_components as dmc
from urllib.parse import quote, unquote

from app.utils.data_loader import (
    load_data,
    get_all_player_names,
    get_player_by_name,
    get_unique_competitions,
    get_unique_squads,
    get_unique_subroles,
    clean_competition_name,
    format_nation_flag,
)
from app.utils.similarity import find_similar_players, explain_similarity, summarize_match_pair
from app.utils.charts import build_radar_chart, build_similarity_gap_chart
from app.utils.styling import (
    ELEVATED,
    BORDER,
    ACCENT,
    TEXT,
    MUTED,
    ATTRIBUTE_COLUMNS,
    create_page_header,
    create_empty_state,
    render_candidate_cell,
    render_dossier_action_link,
    position_badge,
)
from app.utils.player_portraits import render_player_visual
from app.utils.metric_definitions import get_sample_size_badge
from app.utils.football_visuals import render_league_pill

dash.register_page(__name__, path="/similar-players", name="Similar Players", order=5)

DEFAULT_PLAYER = "Trent Alexander-Arnold"


def _similarity_tier(sim_pct: float) -> tuple[str, str]:
    """Return tier label and TOUCHLINE hex token for cosine similarity percentage."""
    if sim_pct >= 93.0:
        return "Direct Twin", "#B8F34A"
    if sim_pct >= 86.0:
        return "Strong Match", "#6CD4A0"
    if sim_pct >= 78.0:
        return "Partial Match", "#969D94"
    return "Partial Match", "#D9A441"


def layout(player=None, **kwargs):
    df = load_data()
    all_player_names = get_all_player_names()
    decoded_player = unquote(str(player)) if player else None
    if decoded_player and decoded_player in all_player_names:
        default_ref = decoded_player
    elif DEFAULT_PLAYER in all_player_names:
        default_ref = DEFAULT_PLAYER
    else:
        default_ref = all_player_names[0] if all_player_names else None
    unique_subroles = get_unique_subroles()
    unique_competitions = get_unique_competitions()
    unique_squads = get_unique_squads()

    return dmc.Container(
        [
            dcc.Store(id="similar-url-sync-sink", storage_type="memory"),
            create_page_header(
                eyebrow="ANALYZE // STATISTICAL PROFILE MATCHING",
                title="Similar Players",
                subtitle="Locate statistically comparable players across the Big 5 leagues weighted across seven role dimensions.",
                badge_text="7D COSINE ENGINE",
            ),

            # CONTROL BAR
            dmc.Box(
                [
                    dmc.Grid(
                        [
                            dmc.GridCol(
                                dmc.Select(
                                    id="similar-ref-player",
                                    label="Reference Player",
                                    placeholder="Search player, club, or position...",
                                    data=[{"label": default_ref, "value": default_ref}] if default_ref else [],
                                    value=default_ref,
                                    searchable=True,
                                    allowDeselect=False,
                                    className="scout-search-input",
                                ),
                                span={"base": 12, "sm": 6, "md": 4, "lg": 4},
                            ),
                            dmc.GridCol(
                                dmc.Select(
                                    id="similar-pos-filter",
                                    label="Cohort Scope",
                                    data=[
                                        {"label": "Same Position Cohort", "value": "SAME"},
                                        {"label": "Forwards (FW)", "value": "FW"},
                                        {"label": "Midfielders (MF)", "value": "MF"},
                                        {"label": "Defenders (DF)", "value": "DF"},
                                        {"label": "All Positions (Cross-Pos)", "value": "ALL"},
                                    ],
                                    value="SAME",
                                    allowDeselect=False,
                                ),
                                span={"base": 12, "sm": 6, "md": 4, "lg": 3},
                            ),
                            dmc.GridCol(
                                dmc.Select(
                                    id="similar-age-filter",
                                    label="Max Age",
                                    data=[
                                        {"label": "No Limit", "value": "ALL"},
                                        {"label": "U21 (≤ 21)", "value": "21"},
                                        {"label": "U23 (≤ 23)", "value": "23"},
                                        {"label": "U25 (≤ 25)", "value": "25"},
                                        {"label": "U28 (≤ 28)", "value": "28"},
                                    ],
                                    value="ALL",
                                    allowDeselect=False,
                                ),
                                span={"base": 7, "sm": 6, "md": 2, "lg": 3},
                            ),
                            dmc.GridCol(
                                dmc.Button(
                                    "More Filters",
                                    id="similar-filter-drawer-btn",
                                    variant="default",
                                    size="xs",
                                    fullWidth=True,
                                    style={
                                        "borderColor": BORDER,
                                        "backgroundColor": ELEVATED,
                                        "color": TEXT,
                                        "height": "36px",
                                    },
                                ),
                                span={"base": 5, "sm": 6, "md": 2, "lg": 2},
                            ),
                        ],
                        gap="sm",
                        align="flex-end",
                    ),
                    dmc.Collapse(
                        id="similar-advanced-collapse",
                        opened=False,
                        children=dmc.Grid(
                            [
                                dmc.GridCol(
                                    dmc.Select(
                                        id="similar-subrole-filter",
                                        label="Tactical Sub-Role",
                                        data=[{"label": "All Sub-Roles", "value": "ALL"}]
                                        + [{"label": s, "value": s} for s in unique_subroles],
                                        value="ALL",
                                        allowDeselect=False,
                                    ),
                                    span={"base": 12, "sm": 6, "md": 3},
                                ),
                                dmc.GridCol(
                                    dmc.Select(
                                        id="similar-comp-filter",
                                        label="Target League",
                                        data=[{"label": "All 5 Leagues", "value": "ALL"}]
                                        + [{"label": c, "value": c} for c in unique_competitions],
                                        value="ALL",
                                        allowDeselect=False,
                                    ),
                                    span={"base": 12, "sm": 6, "md": 3},
                                ),
                                dmc.GridCol(
                                    dmc.Select(
                                        id="similar-club-filter",
                                        label="Candidate Club",
                                        data=[{"label": "All Clubs", "value": "ALL"}]
                                        + [{"label": s, "value": s} for s in unique_squads],
                                        value="ALL",
                                        searchable=True,
                                        allowDeselect=False,
                                    ),
                                    span={"base": 12, "sm": 6, "md": 3},
                                ),
                                dmc.GridCol(
                                    dmc.Select(
                                        id="similar-top-n",
                                        label="Results Depth",
                                        data=[
                                            {"label": "Top 5 Candidates", "value": "5"},
                                            {"label": "Top 10 Candidates", "value": "10"},
                                            {"label": "Top 15 Candidates", "value": "15"},
                                            {"label": "Top 20 Candidates", "value": "20"},
                                        ],
                                        value="5",
                                        allowDeselect=False,
                                    ),
                                    span={"base": 12, "sm": 6, "md": 3},
                                ),
                            ],
                            gap="sm",
                            mt="sm",
                            pt="sm",
                            style={"borderTop": f"1px solid {BORDER}"},
                        ),
                    ),
                ],
                className="tl-card",
                p="md",
                mb="lg",
            ),

            # VIEW MODE + MAIN WORKSPACE (lg=4 sticky anchor | lg=8 visual + ranked table)
            dmc.Group(
                [
                    dmc.Text(
                        f"Evaluating similarity across {len(df):,} qualified Big 5 outfielders",
                        size="xs",
                        c=MUTED,
                    ),
                    dmc.SegmentedControl(
                        id="similar-view-mode",
                        data=[
                            {"label": "Discovery", "value": "scout"},
                            {"label": "Methodology", "value": "analyst"},
                        ],
                        value="scout",
                        size="xs",
                        color="lime",
                    ),
                ],
                justify="space-between",
                align="center",
                mb="md",
            ),

            dmc.Grid(
                [
                    # LEFT BENCHMARK <-> #1 MATCH + SIMILARITY DRIVERS (7)
                    dmc.GridCol(
                        dmc.Stack(
                            [
                                html.Div(id="similar-banner-container"),
                                html.Div(id="similar-methodology-container"),
                            ],
                            gap="md",
                            style={"height": "100%"},
                        ),
                        span={"base": 12, "lg": 7},
                    ),
                    # RIGHT 7D RADAR OVERLAY (5)
                    dmc.GridCol(
                        dmc.Box(
                            [
                                dmc.Group(
                                    [
                                        dmc.Box([
                                            dmc.Text("7-DIMENSIONAL RESIDUAL GAP", size="10px", fw=700, c=ACCENT, style={"letterSpacing": "0.8px"}),
                                            dmc.Text("Benchmark vs. Closest Statistical Match", size="sm", fw=600, c=TEXT),
                                        ]),
                                        dmc.Text("Match − Benchmark Δ", size="11px", c=MUTED),
                                    ],
                                    justify="space-between",
                                    align="flex-end",
                                    wrap="wrap",
                                    gap="xs",
                                    mb="xs",
                                ),
                                html.Div(
                                    dcc.Graph(
                                        id="similar-radar-chart",
                                        config={"displayModeBar": False, "responsive": True},
                                        responsive=True,
                                        style={"height": "390px", "width": "100%"},
                                    ),
                                    className="scout-chart-container",
                                ),
                            ],
                            className="tl-card",
                            p="md",
                            style={"height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
                        ),
                        span={"base": 12, "lg": 5},
                    ),
                ],
                gap="lg",
                align="stretch",
                mb="lg",
            ),

            # FULL-WIDTH RANKED SIMILAR PLAYERS TABLE
            dmc.Box(
                [
                    dmc.Group(
                        [
                            dmc.Box([
                                dmc.Text("CANDIDATE RANKINGS", size="10px", fw=700, c=ACCENT, style={"letterSpacing": "0.8px"}),
                                dmc.Text("Nearest Profiles by Cosine Fit", size="sm", fw=600, c=TEXT),
                            ]),
                            dmc.Text("Ranked by 7D statistical profile proximity, not definitive tactical suitability", size="11px", c=MUTED),
                        ],
                        justify="space-between",
                        align="flex-end",
                        wrap="wrap",
                        gap="xs",
                        mb="sm",
                    ),
                    html.Div(id="similar-table-container", className="scout-table-scroll"),
                ],
                className="tl-card",
                p="md",
            ),
        ],
        fluid=True,
        p=0,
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
    Output("similar-ref-player", "data"),
    Input("url", "pathname"),
    State("cmd-palette-index", "data"),
)


clientside_callback(
    """
    function(nClicks, opened) {
        return !Boolean(opened);
    }
    """,
    Output("similar-advanced-collapse", "opened"),
    Input("similar-filter-drawer-btn", "n_clicks"),
    State("similar-advanced-collapse", "opened"),
    prevent_initial_call=True,
)

clientside_callback(
    """
    function(refPlayer) {
        if (window.location && window.location.pathname === "/similar-players" && refPlayer) {
            var params = new URLSearchParams();
            params.set("player", refPlayer);
            var nextUrl = "/similar-players?" + params.toString();
            if (window.location.pathname + window.location.search !== nextUrl) {
                window.history.replaceState(null, "", nextUrl);
            }
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("similar-url-sync-sink", "data"),
    Input("similar-ref-player", "value"),
    prevent_initial_call=True,
)


def _render_anchor_card(ref_player, best_match=None, best_sim_pct=None, sim_explanation=None, multi_compare_href=None):
    """Build the bridged Reference Benchmark <-> #1 Match summary card."""
    ref_name = ref_player.get("Player", "Unknown")
    ref_unique = ref_player.get("Player_Unique", ref_name)
    ref_club = ref_player.get("Squad", "")
    ref_comp = clean_competition_name(ref_player.get("Comp", ""))
    ref_pos = ref_player.get("Pos", "MF")
    ref_subrole = ref_player.get("SubRole", "Specialist")
    ref_age = int(ref_player.get("Age", 0))
    ref_min = int(ref_player.get("Min", 0))
    ref_flag = ref_player.get("Nation_Display", format_nation_flag(ref_player.get("Nation_Clean", "")))
    ref_sample = get_sample_size_badge(ref_min)

    ref_dims = sorted(
        [(attr, float(ref_player.get(col, 50.0) or 50.0)) for attr, col in ATTRIBUTE_COLUMNS.items()],
        key=lambda x: x[1],
        reverse=True,
    )
    ref_snapshot = " · ".join(f"{a} {v:.0f}th" for a, v in ref_dims[:2])

    ref_block = dmc.Box(
        [
            dmc.Box(
                [
                    dmc.Group(
                        [
                            dmc.Text("REFERENCE BENCHMARK", size="10px", fw=700, c=ACCENT, style={"letterSpacing": "0.8px"}),
                            dmc.Group([*([ref_sample] if ref_sample else []), position_badge(ref_pos)], gap=6),
                        ],
                        justify="space-between",
                        align="center",
                        mb="xs",
                    ),
                    dmc.Group(
                        [
                            render_player_visual(ref_unique, pos=ref_pos, ring_color="#B8F34A", width=56, height=70, aspect="4:5", radius=6),
                            dmc.Stack(
                                [
                                    dmc.Text(ref_name, size="md", fw=700, c=TEXT, lh=1.2),
                                    dmc.Group([dmc.Text(f"{ref_club}", size="xs", c=TEXT, fw=500), render_league_pill(ref_comp)], gap=6, wrap="wrap"),
                                    dmc.Text(f"{ref_subrole} · {ref_flag} Age {ref_age} · {ref_min:,}'", size="11px", c=MUTED, truncate="end"),
                                    dmc.Text(
                                        f"Standout: {ref_snapshot}",
                                        size="11px",
                                        fw=600,
                                        c=TEXT,
                                        style={"fontVariantNumeric": "tabular-nums"},
                                    ),
                                ],
                                gap=3,
                                style={"flex": 1, "minWidth": 0},
                            ),
                        ],
                        gap="sm",
                        align="center",
                        wrap="nowrap",
                    ),
                ]
            ),
            dmc.Group(
                [
                    render_dossier_action_link(f"/player-profile?player={quote(str(ref_unique))}", label="Open Dossier →"),
                ],
                mt="sm",
            ),
        ],
        style={"height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
    )

    if best_match is None or best_sim_pct is None:
        empty_match = dmc.Box(
            dmc.Text(
                "No candidate satisfies the active filters. Relax age, club, or sub-role limits to restore matches.",
                size="xs",
                c=MUTED,
            ),
            className="tl-similar-match-col",
        )
        return dmc.Box(
            dmc.Grid(
                [
                    dmc.GridCol(ref_block, span={"base": 12, "sm": 6}),
                    dmc.GridCol(empty_match, span={"base": 12, "sm": 6}),
                ],
                gap="md",
                align="stretch",
            ),
            className="tl-card",
            p="md",
        )

    m_name = best_match.get("Player", "Unknown")
    m_unique = best_match.get("Player_Unique", m_name)
    m_club = best_match.get("Squad", "")
    m_comp = clean_competition_name(best_match.get("Comp", ""))
    m_subrole = best_match.get("SubRole", "Specialist")
    m_age = int(best_match.get("Age", 0))
    m_min = int(best_match.get("Min", 0))
    m_flag = best_match.get("Nation_Display", format_nation_flag(best_match.get("Nation_Clean", "")))
    tier_label, tier_color = _similarity_tier(best_sim_pct)
    m_sample = get_sample_size_badge(m_min)

    top_shared = (sim_explanation or {}).get("shared_strengths", [])[:1]
    top_diff = (sim_explanation or {}).get("key_differences", [])[:1]

    match_block = dmc.Box(
        [
            dmc.Box(
                [
                    dmc.Group(
                        [
                            dmc.Text("#1 STATISTICAL MATCH", size="10px", fw=700, c=MUTED, style={"letterSpacing": "0.8px"}),
                            dmc.Badge(
                                f"{best_sim_pct:.1f}% · {tier_label}",
                                size="xs",
                                variant="light",
                                style={"backgroundColor": "rgba(184, 243, 74, 0.12)", "color": tier_color, "border": f"1px solid {BORDER}"},
                            ),
                        ],
                        justify="space-between",
                        align="center",
                        mb="xs",
                    ),
                    dmc.Group(
                        [
                            render_player_visual(m_unique, pos=best_match.get("Pos"), ring_color="#6EC4DB", width=56, height=70, aspect="4:5", radius=6),
                            dmc.Stack(
                                [
                                    dmc.Text(m_name, size="md", fw=700, c=TEXT, lh=1.2),
                                    dmc.Group([dmc.Text(f"{m_club}", size="xs", c=TEXT, fw=500), render_league_pill(m_comp)], gap=6, wrap="wrap"),
                                    dmc.Group(
                                        [
                                            dmc.Text(f"{m_subrole} · {m_flag} Age {m_age} · {m_min:,}'", size="11.5px", c=MUTED, truncate="end", style={"flex": 1, "minWidth": 0}),
                                            *([m_sample] if m_sample else []),
                                        ],
                                        gap=6,
                                        wrap="nowrap",
                                    ),
                                ],
                                gap=3,
                                style={"flex": 1, "minWidth": 0},
                            ),
                        ],
                        gap="sm",
                        align="center",
                        wrap="nowrap",
                    ),
                ]
            ),
            dmc.Group(
                [
                    render_dossier_action_link(f"/player-profile?player={quote(str(m_unique))}", label="Inspect Match →"),
                    render_dossier_action_link(
                        f"/player-comparison?player1={quote(str(ref_unique))}&player2={quote(str(m_unique))}",
                        label="Compare Pair →",
                    ),
                ],
                gap="md",
                wrap="wrap",
                mt="sm",
            ),
        ],
        className="tl-similar-match-col",
        style={"height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
    )

    return dmc.Box(
        dmc.Grid(
            [
                dmc.GridCol(ref_block, span={"base": 12, "sm": 6}),
                dmc.GridCol(match_block, span={"base": 12, "sm": 6}),
            ],
            gap="md",
            align="stretch",
        ),
        className="tl-card",
        p="md",
    )


def _render_drivers_and_notes(sim_explanation: dict, effective_mode: str):
    """Render plain-English similarity drivers plus expandable tactical differences / analyst formula."""
    if not sim_explanation:
        return dmc.Box(
            dmc.Text("Select an active benchmark and match to inspect similarity drivers.", size="xs", c=MUTED),
            className="tl-card",
            p="md",
        )

    shared_list = sim_explanation.get("shared_strengths", [])
    diff_list = sim_explanation.get("key_differences", [])
    pos_compat = sim_explanation.get("positional_compatibility", "")
    succession = sim_explanation.get("succession_note", "")
    disclaimer = sim_explanation.get("tactical_disclaimer", "")

    shared_items = [
        dmc.Group(
            [
                dmc.Box(style={"width": "6px", "height": "6px", "borderRadius": "50%", "backgroundColor": ACCENT, "flexShrink": 0, "marginTop": "6px"}),
                dmc.Text(item, size="xs", c=TEXT, lh=1.45),
            ],
            gap="xs",
            align="flex-start",
            wrap="nowrap",
        )
        for item in shared_list
    ]

    diff_items = [
        dmc.Group(
            [
                dmc.Box(style={"width": "6px", "height": "6px", "borderRadius": "50%", "backgroundColor": "#D9A441", "flexShrink": 0, "marginTop": "6px"}),
                dmc.Text(item, size="xs", c=MUTED, lh=1.45),
            ],
            gap="xs",
            align="flex-start",
            wrap="nowrap",
        )
        for item in diff_list
    ]

    accordion_items = [
        dmc.AccordionItem(
            [
                dmc.AccordionControl(
                    dmc.Text("Key Tactical Differences & Succession", size="xs", fw=600, c=TEXT)
                ),
                dmc.AccordionPanel(
                    dmc.Stack(
                        [
                            dmc.Text(f"Role Fit: {pos_compat}", size="xs", c=TEXT, fw=500),
                            dmc.Text(f"Age Runway: {succession}", size="xs", c=MUTED),
                            dmc.Divider(color=BORDER, my=4),
                            dmc.Text("Primary Statistical Divergences", size="10px", fw=700, c=MUTED, style={"letterSpacing": "0.7px"}),
                            *diff_items,
                            dmc.Text(disclaimer, size="11px", c=MUTED, fs="italic", mt=4),
                        ],
                        gap="xs",
                    )
                ),
            ],
            value="differences",
        )
    ]

    sections = [
        dmc.Box(
            [
                dmc.Text("THE 3 DRIVERS OF SIMILARITY", size="10px", fw=700, c=ACCENT, style={"letterSpacing": "0.8px"}, mb=4),
                dmc.Text("Strongest Shared Tactical Attributes", size="sm", fw=600, c=TEXT, mb="xs"),
                dmc.Stack(shared_items, gap="xs"),
            ]
        ),
        dmc.Accordion(
            accordion_items,
            variant="separated",
            radius="sm",
            styles={
                "item": {"backgroundColor": ELEVATED, "borderColor": BORDER},
                "control": {"padding": "8px 12px"},
                "panel": {"padding": "0 12px 12px"},
            },
        ),
    ]

    if effective_mode == "analyst":
        sections.append(
            dmc.Box(
                [
                    dmc.Text("ANALYST METHODOLOGY & MATHEMATICAL FORMULATION", size="10px", fw=700, c=ACCENT, style={"letterSpacing": "0.8px"}, mb=4),
                    dmc.Text(
                        "Similarity is computed via L2-normalized cosine proximity across 7 z-scored positional-percentile dimensions "
                        "(Finishing, Creativity, Passing, Progression, Defending, Ball Security, and Aerial). "
                        "Same-position searches standardize within each unit cohort (DF, MF, FW); all-player scope standardizes across all 1,692 ≥600-minute outfielders.",
                        size="xs",
                        c=MUTED,
                        lh=1.5,
                    ),
                ],
                p="sm",
                style={"backgroundColor": ELEVATED, "borderRadius": "6px", "border": f"1px solid {BORDER}"},
            )
        )

    return dmc.Box(dmc.Stack(sections, gap="sm"), className="tl-card", p="md")


@callback(
    Output("similar-banner-container", "children"),
    Output("similar-radar-chart", "figure"),
    Output("similar-methodology-container", "children"),
    Output("similar-table-container", "children"),
    Input("similar-ref-player", "value"),
    Input("similar-pos-filter", "value"),
    Input("similar-subrole-filter", "value"),
    Input("similar-club-filter", "value"),
    Input("similar-comp-filter", "value"),
    Input("similar-age-filter", "value"),
    Input("similar-top-n", "value"),
    Input("similar-view-mode", "value"),
)
def update_similar_players(
    ref_name,
    pos_filter,
    subrole_filter,
    club_filter,
    comp_filter,
    max_age,
    top_n,
    local_view_mode="scout",
    theme="dark",
    **kwargs,
):
    effective_mode = "analyst" if (local_view_mode == "analyst" or kwargs.get("scout_analyst_mode") == "analyst") else "scout"
    theme = theme or "dark"

    ref_player = get_player_by_name(ref_name)
    if ref_player is None:
        ref_player = get_player_by_name(DEFAULT_PLAYER)
    if ref_player is None:
        df_all = load_data()
        ref_player = df_all.iloc[0]

    parsed_max_age = None
    if max_age not in (None, "", "ALL"):
        try:
            parsed_max_age = int(max_age)
        except (TypeError, ValueError):
            parsed_max_age = None

    top_n_int = int(top_n) if top_n else 10
    sim_results = find_similar_players(
        ref_player["Player_Unique"],
        position_filter=pos_filter,
        club_filter=club_filter,
        comp_filter=comp_filter,
        max_age=parsed_max_age,
        subrole_filter=subrole_filter,
        top_n=top_n_int,
    )

    if sim_results.empty:
        banner = _render_anchor_card(ref_player)
        radar_fig = build_radar_chart([ref_player], include_position_avg=True, height=390, theme=theme)
        methodology = _render_drivers_and_notes({}, effective_mode)
        table_ui = create_empty_state(
            title="No Comparable Profiles Matched",
            description="Adjust age cap, league, club, or sub-role filters to expand the candidate pool.",
        )
        return banner, radar_fig, methodology, table_ui

    best_match = sim_results.iloc[0]
    best_sim_pct = float(best_match["Similarity_Pct"])
    sim_explanation = explain_similarity(ref_player, best_match)

    ref_unique_str = str(ref_player.get("Player_Unique", ref_player.get("Player", "")))
    top_compare_ids = [ref_unique_str] + [
        str(r.get("Player_Unique", r.get("Player", "")))
        for _, r in sim_results.head(3).iterrows()
    ]
    multi_compare_href = (
        f"/player-comparison?players={quote('|'.join(top_compare_ids), safe='|')}"
        if len(top_compare_ids) >= 3
        else None
    )

    banner = _render_anchor_card(
        ref_player,
        best_match=best_match,
        best_sim_pct=best_sim_pct,
        sim_explanation=sim_explanation,
        multi_compare_href=multi_compare_href,
    )
    radar_fig = build_similarity_gap_chart(ref_player, best_match, height=375, theme=theme)
    methodology = _render_drivers_and_notes(sim_explanation, effective_mode)
    header = dmc.TableThead(
        dmc.TableTr(
            [
                dmc.TableTh("#", style={"width": "34px", "textAlign": "center"}),
                dmc.TableTh("Player"),
                dmc.TableTh("Match", style={"textAlign": "center"}),
                dmc.TableTh("Role & Club"),
                dmc.TableTh("Top Matching Traits"),
                dmc.TableTh("Actions", style={"textAlign": "right"}),
            ]
        )
    )

    rows = []
    for rank, (_, row) in enumerate(sim_results.iterrows(), start=1):
        cand_name = row.get("Player", "Unknown")
        cand_unique = str(row.get("Player_Unique", cand_name))
        sim_pct = float(row.get("Similarity_Pct", 0.0))
        tier_label, tier_color = _similarity_tier(sim_pct)
        cand_pos = row.get("Pos", "MF")
        cand_subrole = row.get("SubRole", "Specialist")
        cand_club = row.get("Squad", "")
        cand_comp = clean_competition_name(row.get("Comp", ""))
        cand_min = int(row.get("Min", 0))
        shared_txt, diff_txt = summarize_match_pair(ref_player, row)
        top_cand_dims = sorted(
            [(attr, float(row.get(col, 50.0) or 50.0)) for attr, col in ATTRIBUTE_COLUMNS.items()],
            key=lambda x: x[1],
            reverse=True,
        )[:2]

        rows.append(
            dmc.TableTr(
                [
                    dmc.TableTd(
                        dmc.Text(f"{rank}", size="xs", fw=700, c=ACCENT if rank == 1 else MUTED, style={"fontVariantNumeric": "tabular-nums"}),
                        style={"textAlign": "center"},
                    ),
                    dmc.TableTd(render_candidate_cell(row, portrait_size=36, show_club=False, show_flag_age=True, aspect="4:5")),
                    dmc.TableTd(
                        dmc.Stack(
                            [
                                dmc.Text(f"{sim_pct:.1f}%", size="sm", fw=700, c=tier_color, style={"fontVariantNumeric": "tabular-nums"}),
                                dmc.Text(tier_label, size="10px", c=MUTED),
                            ],
                            gap=0,
                            align="center",
                        ),
                        style={"textAlign": "center"},
                    ),
                    dmc.TableTd(
                        dmc.Stack(
                            [
                                dmc.Group([position_badge(cand_pos), dmc.Text(f"{cand_min:,}'", size="11px", c=MUTED, style={"fontVariantNumeric": "tabular-nums"})], gap=6),
                                dmc.Text(f"{cand_subrole} · {cand_club} ({cand_comp})", size="12px", c=TEXT, fw=500),
                            ],
                            gap=3,
                        )
                    ),
                    dmc.TableTd(
                        dmc.Tooltip(
                            dmc.Group(
                                [
                                    dmc.Badge(f"{d_name} {d_val:.0f}", size="xs", color="lime", variant="light")
                                    for d_name, d_val in top_cand_dims
                                ],
                                gap=6,
                                wrap="wrap",
                            ),
                            label=f"Shared: {shared_txt} | Diff: {diff_txt}",
                            multiline=True,
                            w=300,
                            withArrow=True,
                        )
                    ),
                    dmc.TableTd(
                        dmc.Group(
                            [
                                html.Button(
                                    html.Span("+ Queue", className="tl-queue-label"),
                                    type="button",
                                    className="tl-queue-compare-btn",
                                    **{"data-compare-player": cand_unique, "data-queue-compact": "1"},
                                    title="Add candidate to floating Compare Queue",
                                ),
                                render_dossier_action_link(f"/player-profile?player={quote(cand_unique)}", label="Profile"),
                                render_dossier_action_link(
                                    f"/player-comparison?player1={quote(ref_unique_str)}&player2={quote(cand_unique)}",
                                    label="Compare →",
                                ),
                            ],
                            gap="xs",
                            justify="flex-end",
                            wrap="nowrap",
                        ),
                        style={"textAlign": "right"},
                    ),
                ]
            )
        )

    table_ui = dmc.Table(
        [header, dmc.TableTbody(rows)],
        striped=False,
        highlightOnHover=True,
        withTableBorder=False,
        className="scout-compact-table scout-sticky-table",
        style={"fontSize": "12px"},
    )

    return banner, radar_fig, methodology, table_ui
