from urllib.parse import quote

import dash
from dash import html, dcc, callback, Input, Output
import dash_mantine_components as dmc
import plotly.graph_objects as go

from app.utils.data_loader import load_data
from app.utils.styling import (
    ATTRIBUTE_COLUMNS,
    POSITION_NAMES,
    position_badge,
    style_figure,
    create_page_header,
    create_workspace_band,
)
from app.utils.player_portraits import render_player_portrait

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
        return sub.sort_values([col, "Min"], ascending=[False, False]).iloc[0]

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
            f"{fw_pick['Finishing_Score']:.0f}th pct Finishing · {fw_pick['Gls_per90']:.2f} goals/90 ({int(fw_pick['Gls'])}G)",
        ),
        (
            "DEEP PROGRESSOR",
            mf_pick,
            "Progression_Score",
            f"{mf_pick['Progression_Score']:.0f}th pct Progression · {mf_pick['PrgP_per90']:.1f} prog passes/90",
        ),
        (
            "DEFENSIVE ANCHOR",
            df_pick,
            "Defending_Score",
            f"{df_pick['Defending_Score']:.0f}th pct Defending · {df_pick['Won%']:.1f}% aerial win rate",
        ),
    ]


def _build_featured_spotlight(player):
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

    return dmc.Box(
        [
            dmc.Group(
                [
                    render_player_portrait(uid, width=144, height=180, radius=10),
                    dmc.Box(
                        [
                            dmc.Group(
                                [
                                    dmc.Text("FEATURED PLAYER SPOTLIGHT", className="scout-section-kicker", style={"color": "var(--tl-accent)"}),
                                    dmc.Text(f"· {comp} · 2024–25", size="11px", c="var(--tl-text-muted)"),
                                ],
                                gap=6,
                                mb=4,
                            ),
                            dmc.Title(
                                name,
                                order=2,
                                className="tl-display-title",
                                style={"fontSize": "clamp(28px, 2.8vw, 38px)"},
                                mb=6,
                            ),
                            dmc.Group(
                                [
                                    position_badge(pos, pos_name, size="sm"),
                                    dmc.Badge(subrole, color="gray", variant="outline", size="sm"),
                                    dmc.Badge(style_name, color="lime", variant="light", size="sm"),
                                ],
                                gap="xs",
                                mb="sm",
                            ),
                            dmc.Text(
                                f"{club} · {nation} · {mins:,} minutes ({mins / 90.0:.1f} × 90s). "
                                f"Ranks in the {top_3[0][1]:.0f}th percentile for {top_3[0][0]} and "
                                f"{top_3[1][1]:.0f}th percentile for {top_3[1][0]} among Big 5 {pos_name}.",
                                size="sm",
                                c="var(--tl-text-secondary)",
                                mb="md",
                                style={"lineHeight": 1.5, "maxWidth": "62ch"},
                            ),
                            dmc.Group(
                                [
                                    dmc.Box(
                                        [
                                            dmc.Text(dim.upper(), className="scout-section-kicker"),
                                            dmc.Text(
                                                f"{val:.0f}th pct",
                                                size="sm",
                                                fw=700,
                                                c="var(--tl-accent)" if val >= 90 else "var(--tl-text-primary)",
                                                style={"fontVariantNumeric": "tabular-nums"},
                                            ),
                                        ],
                                        px="sm",
                                        py=6,
                                        style={
                                            "backgroundColor": "var(--tl-surface-secondary)",
                                            "border": "1px solid var(--tl-border-subtle)",
                                            "borderRadius": "6px",
                                        },
                                    )
                                    for dim, val in top_3
                                ]
                                + [
                                    dcc.Link(
                                        dmc.Button("Open Player Profile →", size="sm", variant="filled", color="lime"),
                                        href=f"/player-profile?player={quote(str(uid))}",
                                        style={"textDecoration": "none"},
                                    ),
                                    dcc.Link(
                                        dmc.Button("Find Similar", size="sm", variant="outline", color="gray"),
                                        href=f"/similar-players?player={quote(str(uid))}",
                                        style={"textDecoration": "none"},
                                    ),
                                ],
                                gap="sm",
                                align="center",
                                wrap="wrap",
                            ),
                        ],
                        style={"flex": "1 1 300px", "minWidth": 0},
                    ),
                ],
                gap="lg",
                align="center",
                wrap="wrap",
            )
        ],
        className="tl-spotlight",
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
                        render_player_portrait(uid, width=60, height=75, radius=6, aspect="4:5"),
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
                        dmc.Badge(f"{score_val:.0f}", size="md", color="lime", variant="light", style={"fontVariantNumeric": "tabular-nums"}),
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

    return dmc.Container(
        [
            create_page_header(
                eyebrow="TOUCHLINE · 2024–25 BIG 5 EDITION",
                title="Football Intelligence & Player Discovery",
                subtitle="Explore 1,692 qualified outfielders across Europe's top five leagues through position-relative percentiles, playing styles, and transparent match data.",
                badge_text=f"{len(df):,} Outfielders · ≥600 Mins",
            ),

            # A. Featured Player Spotlight
            _build_featured_spotlight(featured_player),

            dmc.Space(h=24),

            # B. Curated Discovery Pathways
            create_workspace_band(
                dmc.SimpleGrid(
                    [
                        _pathway_card(
                            "DISCOVER",
                            "Explore Players",
                            "Filter the 1,692-player Big 5 pool by role, league, age profile, and percentile thresholds.",
                            "/player-explorer",
                            "Browse Full Pool →",
                        ),
                        _pathway_card(
                            "BENCHMARK",
                            "Compare Players",
                            "Place up to 4 players side by side with 7-axis radar footprints and per-90 rate deltas.",
                            "/player-comparison",
                            "Open Comparison →",
                        ),
                        _pathway_card(
                            "MATCH",
                            "Similar Players",
                            "Locate tactical counterparts across Europe using 7D attribute cosine similarity.",
                            "/similar-players",
                            "Find Counterparts →",
                        ),
                        _pathway_card(
                            "ARCHETYPES",
                            "Playing Styles",
                            "Inspect empirical K-Means tactical clusters mapped in 2D principal-component space.",
                            "/playing-styles",
                            "Explore Clusters →",
                        ),
                    ],
                    cols={"base": 1, "xs": 2, "lg": 4},
                    spacing="sm",
                ),
                kicker="DISCOVERY PATHWAYS",
                title="Start Exploring",
                className="scout-band scout-band--flush",
            ),

            dmc.Space(h=24),

            # C. Seasonal Spotlights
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

            dmc.Space(h=20),

            # D. Interactive Metric Leaders Explorer
            create_workspace_band(
                [
                    html.Div(id="overview-limitation-notice", style={"marginBottom": "10px"}),
                    dmc.Box(
                        html.Div(
                            dcc.Graph(
                                id="overview-top-players-chart",
                                config={"displayModeBar": False},
                                style={"minHeight": "380px"},
                            ),
                            className="scout-chart-container",
                        ),
                        className="scout-surface-panel",
                    ),
                ],
                kicker="INTERACTIVE LEADERBOARD EXPLORER",
                title="2024–25 Metric Leaders",
                subtitle="Compare positional leaders on a normalized 0–100 percentile scale.",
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

            dmc.Space(h=16),

            # E. Verified Cohort Breakdown Strip
            dmc.Box(
                [
                    dmc.Text("2024–25 BIG 5 COVERAGE · VERIFIED SAMPLE (≥600 MINS)", className="scout-section-kicker", mb="xs"),
                    dmc.SimpleGrid(
                        [
                            dmc.Box(
                                [
                                    dmc.Text(lg, size="xs", fw=600, c="var(--tl-text-secondary)"),
                                    dmc.Text(f"{cnt} players", size="xs", fw=700, c="var(--tl-text-primary)", style={"fontVariantNumeric": "tabular-nums"}),
                                ]
                            )
                            for lg, cnt in league_counts
                        ],
                        cols={"base": 2, "xs": 3, "md": 5},
                        spacing="sm",
                    ),
                ],
                p="md",
                className="tl-card",
            ),
        ],
        fluid=True,
        p=0,
    )


@callback(
    Output("overview-top-players-chart", "figure"),
    Output("overview-limitation-notice", "children"),
    Input("overview-position-select", "value"),
    Input("overview-attribute-select", "value"),
    Input("theme-store", "data"),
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
    labels = [f"{r['Player']} ({r['Squad']})" for _, r in top_df.iterrows()]
    scores = [float(r[col]) for _, r in top_df.iterrows()]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=labels,
            x=scores,
            orientation="h",
            marker=dict(
                color=["#B8F34A" if s >= 90 else "#6CD4A0" for s in scores],
                line=dict(color="#101310", width=0.5),
            ),
            text=[f"{s:.1f}" for s in scores],
            textposition="outside",
            textfont=dict(color="#F0F2EB", size=11),
            customdata=list(zip(top_df["SubRole"], top_df["Min"], top_df["Comp_Clean"])),
            hovertemplate="<b>%{y}</b><br>" + attr + ": <b>%{x:.1f}th pct</b><br>%{customdata[0]} · %{customdata[1]:,}m · %{customdata[2]}<extra></extra>",
        )
    )

    fig.add_vline(x=50, line_dash="dot", line_color="#969D94", line_width=1, opacity=0.45)
    fig = style_figure(fig, height=380, theme=theme)
    fig.update_layout(
        margin=dict(l=10, r=42, t=24, b=28),
        xaxis=dict(range=[0, 108], title=f"{attr} Percentile (0–100 vs Position Cohort)", gridcolor="#232A23"),
        yaxis=dict(automargin=True, gridcolor="rgba(0,0,0,0)"),
        showlegend=False,
    )
    return fig, notice
