import math
from urllib.parse import quote

import dash
from dash import html, dcc, callback, clientside_callback, Input, Output, State
import dash_mantine_components as dmc
import plotly.graph_objects as go

from app.utils.data_loader import load_data
from app.utils.styling import (
    ATTRIBUTE_COLUMNS,
    POSITION_NAMES,
    position_badge,
    style_figure,
    create_workspace_band,
)
from app.utils.player_portraits import (
    render_player_visual,
    render_hero_stage,
    get_player_portrait_url,
    PLACEHOLDER_URL,
)
from app.utils.charts import build_pizza_chart
from app.utils.football_visuals import render_league_pill, LEAGUE_META

dash.register_page(__name__, path="/", name="Home", title="TOUCHLINE — Football Intelligence & Player Discovery")

df = load_data()

ATTRIBUTE_DESCRIPTIONS = {
    "Finishing": "Goal output, non-penalty xG per 90, and shot conversion quality.",
    "Creativity": "Expected assists (xA), key passes, and shot-creating actions.",
    "Passing": "Completion security, passing range, and ball circulation volume.",
    "Progression": "Progressive passes, progressive carries, and forward yardage gained.",
    "Defending": "Possession-adjusted tackles, interceptions, blocks, and ball recoveries.",
    "Ball Security": "Retention under pressure — low miscontrols and dispossessions.",
    "Aerial": "Aerial duel win percentage and volume in contested zones.",
}


def _pick_spotlight_players(data_df):
    """Selects verified 2024–25 Big 5 standouts (>=900 mins) across distinct positions."""
    qualified = data_df[data_df["Min"] >= 900].copy()
    if qualified.empty:
        qualified = data_df.copy()

    def _top_by(pos, col, exclude_names):
        sub = qualified[(qualified["Pos"] == pos) & (~qualified["Player_Unique"].isin(exclude_names))]
        if sub.empty:
            sub = qualified[~qualified["Player_Unique"].isin(exclude_names)]
        ranked = sub.sort_values([col, "Min"], ascending=[False, False])
        for _, cand in ranked.head(5).iterrows():
            if get_player_portrait_url(cand["Player_Unique"]) != PLACEHOLDER_URL:
                return cand
        return ranked.iloc[0]

    # Featured centerpiece: verified creative leader (prefer Florian Wirtz if present, else top MF/FW creator)
    featured_matches = qualified[qualified["Player"] == "Florian Wirtz"]
    featured = featured_matches.iloc[0] if not featured_matches.empty else qualified.sort_values("Creativity_Score", ascending=False).iloc[0]
    used = {featured["Player_Unique"]}

    fw_pick = _top_by("FW", "Finishing_Score", used)
    used.add(fw_pick["Player_Unique"])
    mf_pick = _top_by("MF", "Progression_Score", used)
    used.add(mf_pick["Player_Unique"])
    df_pick = _top_by("DF", "Defending_Score", used)

    return featured, [
        (
            "CLINICAL FINISHER",
            fw_pick,
            "Finishing_Score",
            f"{fw_pick['Finishing_Score']:.0f}th Finishing · {fw_pick['Gls_per90']:.2f} G/90 ({int(fw_pick['Gls'])}G)",
        ),
        (
            "DEEP PROGRESSOR",
            mf_pick,
            "Progression_Score",
            f"{mf_pick['Progression_Score']:.0f}th Progression · {mf_pick['PrgP_per90']:.1f} prgP/90",
        ),
        (
            "DEFENSIVE ANCHOR",
            df_pick,
            "Defending_Score",
            f"{df_pick['Defending_Score']:.0f}th Defending · {df_pick['Won%']:.1f}% aerial",
        ),
    ]


_FEATURED_BASE, _SEASONAL_BASE = _pick_spotlight_players(df)
_SPOTLIGHT_MAP = {
    "creator": ("CREATIVE MAESTRO", _FEATURED_BASE),
    "finisher": ("CLINICAL FINISHER", _SEASONAL_BASE[0][1]),
    "progressor": ("DEEP PROGRESSOR", _SEASONAL_BASE[1][1]),
    "anchor": ("DEFENSIVE ANCHOR", _SEASONAL_BASE[2][1]),
}


def _ordinal(val: float) -> str:
    n = int(round(val))
    if 11 <= (n % 100) <= 13:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def _build_featured_spotlight(player, role_label="FEATURED PLAYER SPOTLIGHT"):
    uid = player["Player_Unique"]
    name = player["Player"]
    club = player["Squad"]
    comp = player.get("Comp_Clean", "Big 5")
    pos = player["Pos"]
    pos_name = POSITION_NAMES.get(pos, pos)
    subrole = player.get("SubRole", pos_name)
    style_name = player.get("PlayingStyle_Name", "Tactical Specialist")
    nation = player.get("Nation_Display", player.get("Nation_Clean", ""))
    mins = int(player.get("Min", 0))

    scores = sorted(
        [(k, float(player[col])) for k, col in ATTRIBUTE_COLUMNS.items()],
        key=lambda x: x[1],
        reverse=True,
    )
    top_3 = scores[:3]

    pos_accent = {"DF": "#6EC4DB", "MF": "#B8F34A", "FW": "#E5A94C"}.get(str(pos).upper(), "#B8F34A")
    mini_pizza = build_pizza_chart(player, height=248, theme="dark", show_legend=False)
    mini_pizza.update_layout(
        polar=dict(angularaxis=dict(tickfont=dict(size=9.2))),
        margin=dict(l=50, r=50, t=24, b=24),
    )

    return dmc.Box(
        [
            dmc.Grid(
                [
                    dmc.GridCol(
                        dmc.Box(
                            [
                                html.Div(
                                    render_hero_stage(uid, pos=pos, club=club, width=148, height=192),
                                    className="tl-hero-stage-col",
                                ),
                                dmc.Box(
                                    [
                                        dmc.Group(
                                            [
                                                dmc.Text(role_label, className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
                                                render_league_pill(comp),
                                            ],
                                            gap="xs",
                                            align="center",
                                            mb=3,
                                        ),
                                        dmc.Title(
                                            name,
                                            order=2,
                                            className="tl-display-title",
                                            style={"fontSize": "clamp(26px, 2.4vw, 34px)"},
                                            mb=6,
                                        ),
                                        dmc.Group(
                                            [
                                                position_badge(pos, subrole, size="xs"),
                                                dmc.Badge(style_name, color="lime", variant="light", size="xs"),
                                            ],
                                            gap=6,
                                            align="center",
                                            wrap="wrap",
                                            mb="xs",
                                        ),
                                        dmc.Text(
                                            f"{club} · {nation} · {mins:,}m ({mins / 90.0:.1f} × 90s)",
                                            size="12.5px",
                                            c="var(--tl-text-secondary)",
                                            mb="sm",
                                        ),
                                        dmc.Group(
                                            [
                                                dmc.Box(
                                                    [
                                                        dmc.Text(dim.upper(), className="scout-section-kicker"),
                                                        dmc.Text(
                                                            f"{_ordinal(val)} pct",
                                                            size="13.5px",
                                                            fw=700,
                                                            c="var(--tl-accent)" if val >= 90 else "var(--tl-text-primary)",
                                                            style={"fontVariantNumeric": "tabular-nums"},
                                                        ),
                                                    ],
                                                    px="sm",
                                                    py=5,
                                                    style={
                                                        "backgroundColor": "var(--tl-surface-secondary)",
                                                        "border": "1px solid var(--tl-border-subtle)",
                                                        "borderRadius": "6px",
                                                    },
                                                )
                                                for dim, val in top_3
                                            ],
                                            gap=6,
                                            wrap="wrap",
                                            mb="sm",
                                        ),
                                        dmc.Group(
                                            [
                                                dcc.Link(
                                                    dmc.Button("Open Profile →", size="xs", variant="filled", color="lime"),
                                                    href=f"/player-profile?player={quote(str(uid))}",
                                                    style={"textDecoration": "none"},
                                                ),
                                                dcc.Link(
                                                    dmc.Button("Find Similar", size="xs", variant="outline", color="gray"),
                                                    href=f"/similar-players?player={quote(str(uid))}",
                                                    style={"textDecoration": "none"},
                                                ),
                                            ],
                                            gap="xs",
                                            align="center",
                                            wrap="wrap",
                                        ),
                                    ],
                                    className="tl-hero-identity-col",
                                    style={"paddingBottom": "14px", "paddingTop": "4px"},
                                ),
                            ],
                            className="tl-hero-top-row",
                        ),
                        span={"base": 12, "md": 7},
                    ),
                    dmc.GridCol(
                        dmc.Box(
                            [
                                dmc.Text("12-SLICE PIZZA", className="scout-section-kicker", ta="center", mb=2),
                                html.Div(
                                    dcc.Graph(
                                        figure=mini_pizza,
                                        config={"displayModeBar": False, "responsive": True},
                                        responsive=True,
                                        style={"height": "238px", "width": "100%"},
                                    ),
                                    className="scout-chart-container",
                                ),
                                dmc.Group(
                                    [
                                        dmc.Group([html.Span(style={"width": "7px", "height": "7px", "borderRadius": "2px", "backgroundColor": "#E07A5F"}), dmc.Text("Attack", size="10px", c="var(--tl-text-muted)")], gap=4),
                                        dmc.Group([html.Span(style={"width": "7px", "height": "7px", "borderRadius": "2px", "backgroundColor": "#6CD4A0"}), dmc.Text("Create", size="10px", c="var(--tl-text-muted)")], gap=4),
                                        dmc.Group([html.Span(style={"width": "7px", "height": "7px", "borderRadius": "2px", "backgroundColor": "#B8F34A"}), dmc.Text("Defend", size="10px", c="var(--tl-text-muted)")], gap=4),
                                    ],
                                    justify="center",
                                    gap="sm",
                                    mt=4,
                                    mb=8,
                                ),
                            ],
                            pt="xs",
                            pb="xs",
                            style={"borderLeft": "1px solid var(--tl-border-subtle)", "height": "100%", "display": "flex", "flexDirection": "column", "justifyContent": "center"},
                            visibleFrom="md",
                        ),
                        span={"base": 12, "md": 5},
                    ),
                ],
                gap="sm",
                align="center",
            )
        ],
        className="tl-spotlight tl-spotlight--broadcast tl-spotlight--compact",
        style={"--tl-stage-accent": pos_accent, "paddingBottom": "0px"},
    )


def _pathway_card(kicker, title, description, href, cta):
    return dcc.Link(
        dmc.Box(
            [
                dmc.Text(kicker.upper(), className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
                dmc.Title(title, order=4, fw=600, mt=4, mb=6, c="var(--tl-text-primary)"),
                dmc.Text(description, size="xs", c="var(--tl-text-muted)", mb="sm", style={"lineHeight": 1.48}),
                dmc.Text(cta, size="xs", fw=600, c="var(--tl-accent)"),
            ],
            p="md",
            className="tl-card tl-card-interactive",
            style={"height": "100%"},
        ),
        href=href,
        style={"textDecoration": "none", "color": "inherit", "display": "block", "height": "100%"},
    )


def _spotlight_card(role_kicker, player, score_col, proof_line):
    uid = player["Player_Unique"]
    score_val = float(player[score_col])
    return dcc.Link(
        dmc.Box(
            [
                dmc.Group(
                    [
                        render_player_visual(uid, pos=player["Pos"], width=60, height=75, radius=6, aspect="4:5", show_vignette=True),
                        dmc.Box(
                            [
                                dmc.Text(role_kicker, className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
                                dmc.Text(player["Player"], size="sm", fw=700, c="var(--tl-text-primary)", truncate="end", mt=2),
                                dmc.Text(
                                    f"{player['Squad']} · {player.get('Comp_Clean', '')} · Age {int(player['Age'])}",
                                    size="11.5px",
                                    c="var(--tl-text-muted)",
                                    truncate="end",
                                ),
                                dmc.Text(
                                    proof_line,
                                    size="11.5px",
                                    fw=500,
                                    c="var(--tl-text-secondary)",
                                    mt=5,
                                    style={"fontVariantNumeric": "tabular-nums"},
                                ),
                            ],
                            style={"flex": 1, "minWidth": 0},
                        ),
                        dmc.Stack(
                            [
                                dmc.Badge(f"{score_val:.0f}th", size="md", color="lime", variant="light", style={"fontVariantNumeric": "tabular-nums"}),
                                dmc.Text("PCT", size="9px", fw=600, c="var(--tl-text-muted)", ta="center"),
                            ],
                            gap=2,
                            align="center",
                        ),
                    ],
                    gap="sm",
                    align="center",
                    wrap="nowrap",
                )
            ],
            p="md",
            className="tl-card tl-card-interactive",
            style={"height": "100%"},
        ),
        href=f"/player-profile?player={quote(str(uid))}",
        style={"textDecoration": "none", "color": "inherit", "display": "block", "height": "100%"},
    )


def layout(**kwargs):
    featured_player, seasonal_spotlights = _pick_spotlight_players(df)

    # Verified Big 5 cohort league distribution
    league_order = ["Premier League", "La Liga", "Bundesliga", "Serie A", "Ligue 1"]
    league_counts = []
    for lg in league_order:
        cnt = int(df["Comp_Clean"].apply(lambda c: lg in [x.strip() for x in str(c).split(",")]).sum())
        league_counts.append((lg, cnt))

    quick_prompts = [
        ("U23 Midfielders", "/player-explorer?pos=MF&age=U23"),
        ("Haaland vs Mbappé", "/player-comparison?players=Erling%20Haaland|Kylian%20Mbapp%C3%A9"),
        ("Wirtz Statistical Twins", "/similar-players?player=Florian%20Wirtz"),
        ("FW Playing Styles", "/playing-styles"),
    ]

    league_pills = [
        dcc.Link(
            html.Span(
                [
                    html.Span(
                        style={
                            "width": "6px",
                            "height": "6px",
                            "borderRadius": "2px",
                            "backgroundColor": LEAGUE_META.get(lg, {}).get("color", "#B8F34A"),
                            "display": "inline-block",
                            "flexShrink": 0,
                        }
                    ),
                    html.Span(lg),
                    html.Span(str(cnt), className="tl-launchpad-league-count"),
                ],
                className="tl-launchpad-league-pill",
            ),
            href=f"/player-explorer?comp={quote(lg)}",
            style={"textDecoration": "none"},
        )
        for lg, cnt in league_counts
    ]

    launchpad_col = dmc.Box(
        [
            dmc.Box(
                [
                    dmc.Group(
                        [
                            dmc.Text("TOUCHLINE · BIG 5 INTELLIGENCE", className="scout-masthead__kicker"),
                            dmc.Badge(f"{len(df):,} OUTFIELDERS · 2024–25", size="xs", variant="outline", color="gray"),
                        ],
                        gap="xs",
                        align="center",
                        mb=8,
                    ),
                    dmc.Title(
                        [
                            "Scout Europe's Top Five Leagues ",
                            html.Em("with Precision.", className="tl-editorial-em"),
                        ],
                        order=1,
                        className="tl-display-title tl-launchpad-title",
                        mb=10,
                    ),
                    dmc.Text(
                        "Evaluate ≥600-minute outfielders using possession-adjusted (pAdj) defending, 7-role percentiles, cosine twin search, and K-Means archetypes.",
                        size="13px",
                        c="var(--tl-text-secondary)",
                        mb="md",
                        style={"lineHeight": 1.5, "maxWidth": "52ch"},
                    ),
                    dmc.Box(
                        [
                            dmc.Select(
                                id="home-hero-search",
                                placeholder="Jump to any player profile (e.g. Yamal, Rodri, Saliba)...",
                                data=[],
                                searchable=True,
                                clearable=True,
                                size="sm",
                                leftSection=html.Img(
                                    src="/assets/search.svg",
                                    alt="Search",
                                    style={"width": "15px", "height": "15px", "display": "block"},
                                ),
                                leftSectionPointerEvents="none",
                                className="scout-search-input tl-launchpad-search",
                            ),
                        ],
                        mb="md",
                    ),
                ]
            ),
            dmc.Box(
                [
                    dmc.Text("CURATED STARTING POINTS", className="scout-section-kicker", mb=6),
                    dmc.Group(
                        [
                            dcc.Link(
                                html.Span(f"{lbl} →", className="tl-prompt-pill"),
                                href=href,
                                style={"textDecoration": "none"},
                            )
                            for lbl, href in quick_prompts
                        ],
                        gap="xs",
                        wrap="wrap",
                        mb="md",
                    ),
                    dmc.Box(
                        [
                            dmc.Text("EXPLORE BY COMPETITION", className="scout-section-kicker", mb=6),
                            dmc.Group(league_pills, gap=6, wrap="wrap"),
                        ],
                        pt="xs",
                        style={"borderTop": "1px solid var(--tl-border-subtle)"},
                    ),
                ]
            ),
        ],
        className="tl-launchpad-panel",
        style={"justifyContent": "space-between"},
    )

    spotlight_col = dmc.Box(
        [
            dmc.Group(
                [
                    dmc.Text("LIVE ARCHETYPE SPOTLIGHT", className="scout-section-kicker"),
                    dmc.SegmentedControl(
                        id="overview-spotlight-select",
                        data=[
                            {"label": "Creator", "value": "creator"},
                            {"label": "Finisher", "value": "finisher"},
                            {"label": "Progressor", "value": "progressor"},
                            {"label": "Anchor", "value": "anchor"},
                        ],
                        value="creator",
                        size="xs",
                        color="lime",
                    ),
                ],
                justify="space-between",
                align="center",
                wrap="wrap",
                gap="xs",
                mb="xs",
            ),
            html.Div(
                _build_featured_spotlight(featured_player, "FEATURED SPOTLIGHT · CREATIVE MAESTRO"),
                id="overview-spotlight-container",
                style={"flex": 1},
            ),
        ],
        style={"height": "100%", "display": "flex", "flexDirection": "column"},
    )

    return dmc.Container(
        [
            # A. Editorial Command Launchpad + Live Archetype Spotlight
            dmc.Grid(
                [
                    dmc.GridCol(launchpad_col, span={"base": 12, "lg": 5}),
                    dmc.GridCol(spotlight_col, span={"base": 12, "lg": 7}),
                ],
                gap="md",
                align="stretch",
                mb="lg",
            ),

            # B. Seasonal Spotlights
            create_workspace_band(
                dmc.SimpleGrid(
                    [_spotlight_card(k, p, sc, pr) for k, p, sc, pr in seasonal_spotlights],
                    cols={"base": 1, "md": 3},
                    spacing="sm",
                ),
                kicker="2024–25 STANDOUT PROFILES",
                title="Seasonal Spotlights Across the Spine",
                subtitle="High-sample players (≥900 mins) leading key positional dimensions this campaign.",
            ),

            dmc.Space(h=18),

            # B2. Direct Workflow Pathways
            create_workspace_band(
                dmc.SimpleGrid(
                    [
                        _pathway_card(
                            "DISCOVER",
                            "Explore All 1,692 Players",
                            "Screen by tactical sub-role, age preset, league, and compound percentile thresholds.",
                            "/player-explorer",
                            "Open Explorer →",
                        ),
                        _pathway_card(
                            "BENCHMARK",
                            "Head-to-Head Comparison",
                            "Stack up to 4 players side by side with 7D radar overlays and diverging deltas.",
                            "/player-comparison",
                            "Compare Players →",
                        ),
                        _pathway_card(
                            "SUCCESSION",
                            "7D Cosine Twin Search",
                            "Locate younger or affordable statistical twins within the same tactical role.",
                            "/similar-players",
                            "Find Similar →",
                        ),
                        _pathway_card(
                            "CLUSTERS",
                            "2D PCA Playing Styles",
                            "Explore 12 empirical K-Means archetypes mapped across tactical principal components.",
                            "/playing-styles",
                            "Explore Styles →",
                        ),
                    ],
                    cols={"base": 1, "sm": 2, "lg": 4},
                    spacing="sm",
                ),
                kicker="SCOUTING WORKFLOWS",
                title="Jump Straight Into Analysis",
            ),

            dmc.Space(h=20),

            # C. Interactive Metric Leaders Explorer
            create_workspace_band(
                [
                    html.Div(id="overview-limitation-notice", style={"marginBottom": "10px"}),
                    dmc.Box(
                        html.Div(
                            dcc.Graph(
                                id="overview-top-players-chart",
                                config={"displayModeBar": False},
                                style={"minHeight": "335px"},
                            ),
                            className="scout-chart-container",
                        ),
                        className="scout-surface-panel",
                    ),
                ],
                kicker="INTERACTIVE LEADERBOARD EXPLORER",
                title="2024–25 Metric Leaders",
                subtitle="Compare positional leaders on a normalized 0–100 percentile scale. Click any bar to open that player's profile.",
                extra_header=dmc.Group(
                    [
                        dmc.Select(
                            id="overview-position-select",
                            label="Position Cohort",
                            data=[
                                {"value": "ALL", "label": "All Outfielders"},
                                {"value": "FW", "label": "Forwards (FW)"},
                                {"value": "MF", "label": "Midfielders (MF)"},
                                {"value": "DF", "label": "Defenders (DF)"},
                            ],
                            value="FW",
                            size="xs",
                            w={"base": "100%", "xs": 170},
                        ),
                        dmc.Select(
                            id="overview-attribute-select",
                            label="Attribute Dimension",
                            data=[{"value": k, "label": k} for k in ATTRIBUTE_COLUMNS.keys()],
                            value="Finishing",
                            size="xs",
                            w={"base": "100%", "xs": 170},
                        ),
                    ],
                    gap="xs",
                    wrap="wrap",
                    className="scout-overview-selectors",
                ),
            ),

            dmc.Space(h=14),

            # Slim Single-Line Verified Cohort Coverage Footer
            dmc.Text(
                "2024–25 Big 5 Coverage (≥600 mins): "
                + " · ".join(f"{lg} ({cnt})" for lg, cnt in league_counts),
                size="12px",
                c="var(--tl-text-muted)",
                ta="center",
            ),
        ],
        fluid=True,
        p=0,
    )


@callback(
    Output("overview-spotlight-container", "children"),
    Input("overview-spotlight-select", "value"),
)
def update_overview_spotlight(role_key):
    role_label, target_player = _SPOTLIGHT_MAP.get(role_key or "creator", ("CREATIVE MAESTRO", _FEATURED_BASE))
    return _build_featured_spotlight(target_player, f"FEATURED SPOTLIGHT · {role_label}")


@callback(
    Output("overview-top-players-chart", "figure"),
    Output("overview-limitation-notice", "children"),
    Input("overview-position-select", "value"),
    Input("overview-attribute-select", "value"),
)
def update_overview_top_players(position, attribute, theme="dark", *args, **kwargs):
    theme = theme or "dark"
    pos = position or "FW"
    attr = attribute if attribute in ATTRIBUTE_COLUMNS else "Finishing"
    col = ATTRIBUTE_COLUMNS[attr]

    if pos == "ALL":
        sub = df.copy()
        pos_label = "All Outfielders"
        notice = dmc.Text(
            f"Note: Percentile scores are benchmarked within each player's own position cohort. {ATTRIBUTE_DESCRIPTIONS.get(attr, '')}",
            size="12px",
            c="var(--tl-below)",
        )
    else:
        sub = df[df["Pos"] == pos].copy()
        pos_label = POSITION_NAMES.get(pos, pos)
        notice = dmc.Text(
            f"{attr}: {ATTRIBUTE_DESCRIPTIONS.get(attr, '')} Benchmarked strictly against {len(sub)} Big 5 {pos_label.lower()}.",
            size="12px",
            c="var(--tl-text-muted)",
        )

    top_df = sub.sort_values([col, "Min"], ascending=[False, False]).head(10).iloc[::-1]
    labels = [f"{r['Player']} · {r['Squad']}  " for _, r in top_df.iterrows()]
    scores = [float(r[col]) for _, r in top_df.iterrows()]
    min_sc = min(scores) if scores else 0.0
    x_low = max(0.0, math.floor((min_sc - 6.0) / 5.0) * 5.0)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=labels,
            x=[s - x_low for s in scores],
            base=[x_low] * len(scores),
            orientation="h",
            width=0.34,
            marker=dict(
                color=["rgba(184, 243, 74, 0.34)" if idx >= len(scores) - 3 else "rgba(110, 196, 219, 0.24)" for idx in range(len(scores))],
                line=dict(color="rgba(240, 242, 235, 0.08)", width=0.5),
            ),
            customdata=list(zip(top_df["SubRole"], top_df["Min"], top_df["Comp_Clean"], top_df["Player_Unique"])),
            hoverinfo="skip",
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            y=labels,
            x=scores,
            mode="markers+text",
            marker=dict(
                size=11,
                color=["#B8F34A" if idx >= len(scores) - 3 else "#6CD4A0" for idx in range(len(scores))],
                line=dict(color="#101310", width=1.6),
            ),
            text=[f"  {s:.1f}" for s in scores],
            textposition="middle right",
            textfont=dict(color="#F0F2EB", size=11.5, family="'JetBrains Mono', Inter, sans-serif"),
            customdata=list(zip(top_df["SubRole"], top_df["Min"], top_df["Comp_Clean"], top_df["Player_Unique"])),
            hovertemplate="<b>%{y}</b><br>" + attr + ": <b>%{x:.1f}th pct</b><br>%{customdata[0]} · %{customdata[1]:,}m · %{customdata[2]}<extra></extra>",
            showlegend=False,
        )
    )

    fig = style_figure(fig, height=340, theme=theme)
    fig.update_layout(
        margin=dict(l=18, r=52, t=16, b=34),
        xaxis=dict(
            range=[x_low, 102.2],
            title=f"{attr} Percentile (Zoomed {x_low:.0f}–100 Scale · Click point to inspect)",
            gridcolor="#262F26",
            tickfont=dict(color="#969D94", size=10.5),
        ),
        yaxis=dict(automargin=True, gridcolor="rgba(0,0,0,0)", tickfont=dict(color="#F0F2EB", size=12)),
        showlegend=False,
        barmode="overlay",
    )
    return fig, notice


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
    Output("home-hero-search", "data"),
    Input("url", "pathname"),
    State("cmd-palette-index", "data"),
)


clientside_callback(
    """
    function(selectedUid) {
        if (selectedUid && String(selectedUid).trim()) {
            return ["/player-profile?player=" + encodeURIComponent(String(selectedUid).trim()), null];
        }
        return [window.dash_clientside.no_update, window.dash_clientside.no_update];
    }
    """,
    Output("url", "href", allow_duplicate=True),
    Output("home-hero-search", "value"),
    Input("home-hero-search", "value"),
    prevent_initial_call=True,
)


clientside_callback(
    """
    function(clickData) {
        if (clickData && clickData.points && clickData.points.length > 0) {
            var cdata = clickData.points[0].customdata;
            if (Array.isArray(cdata) && cdata.length >= 4 && cdata[3]) {
                return "/player-profile?player=" + encodeURIComponent(String(cdata[3]));
            }
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("url", "href", allow_duplicate=True),
    Input("overview-top-players-chart", "clickData"),
    prevent_initial_call=True,
)
