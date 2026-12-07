import plotly.graph_objects as go
import pandas as pd

from app.utils.styling import (
    CLUSTER_COLORS,
    ATTRIBUTE_COLUMNS,
    style_figure,
)

PLAYER_COMPARE_COLORS = [
    "#B8F34A",  # Touchline Signature Lime
    "#6EC4DB",  # Tactical Ice Cyan
    "#E5A94C",  # Warm Amber
    "#C88AD8",  # Violet Chalk
]


def _get_chart_theme_tokens(theme="dark"):
    """Centralized TOUCHLINE chart theme palette helper (dark-first obsidian charcoal + signature lime)."""
    is_light = (theme == "light")
    return {
        "is_light": is_light,
        "text_color": "#0B1220" if is_light else "#F0F2EB",
        "muted_color": "#475569" if is_light else "#969D94",
        "subtle_color": "#64748B" if is_light else "#7E867B",
        "grid_color": "rgba(15, 23, 42, 0.09)" if is_light else "#232A23",
        "line_color": "rgba(15, 23, 42, 0.16)" if is_light else "#303830",
        "wedge_border": "rgba(255, 255, 255, 0.85)" if is_light else "#101310",
        "zeroline_color": "rgba(15, 23, 42, 0.22)" if is_light else "#3D463D",
        "halo_color": "rgba(5, 150, 105, 0.18)" if is_light else "rgba(184, 243, 74, 0.22)",
        "pin_accent": "#059669" if is_light else "#B8F34A",
        "pin_fill": "#FFFFFF" if is_light else "#101310",
        "card_bg": "#FFFFFF" if is_light else "#191E19",
        "attack_color": "#CF6A6A" if is_light else "#E07A5F",
        "create_color": "#0284C7" if is_light else "#6CD4A0",
        "defend_color": "#059669" if is_light else "#B8F34A",
    }


def build_radar_chart(players, include_position_avg=False, position_avg_scores=None, height=390, theme="dark"):
    """
    Builds a 7-dimensional radar chart for one or multiple players with non-overlapping radial ticks
    and vertex markers for crisp multi-candidate visual differentiation.
    """
    tokens = _get_chart_theme_tokens(theme)
    text_color = tokens["text_color"]
    muted_color = tokens["muted_color"]
    grid_color = tokens["grid_color"]
    line_color = tokens["line_color"]

    categories = list(ATTRIBUTE_COLUMNS.keys())
    categories_closed = categories + [categories[0]]

    fig = go.Figure()

    if include_position_avg and position_avg_scores:
        avg_values = [position_avg_scores.get(c, 50.0) for c in categories]
        avg_values_closed = avg_values + [avg_values[0]]
        fig.add_trace(
            go.Scatterpolar(
                r=avg_values_closed,
                theta=categories_closed,
                mode="lines",
                name="Position Peer Avg",
                line=dict(color=muted_color, width=1.6, dash="dash"),
                hoverinfo="r+theta+name",
            )
        )

    multi_player = len(players) >= 3
    for i, p in enumerate(players):
        color = PLAYER_COMPARE_COLORS[i % len(PLAYER_COMPARE_COLORS)]
        values = [
            50.0 if pd.isna(p.get(ATTRIBUTE_COLUMNS[c])) else float(p.get(ATTRIBUTE_COLUMNS[c]))
            for c in categories
        ]
        values_closed = values + [values[0]]
        player_label = p.get("Player_Unique", p.get("Player", f"Player {i+1}"))
        fill_opacity = 0.06 if multi_player else 0.16

        fig.add_trace(
            go.Scatterpolar(
                r=values_closed,
                theta=categories_closed,
                mode="lines+markers",
                fill="toself",
                name=player_label,
                line=dict(color=color, width=2.4),
                marker=dict(color=color, size=5.5, line=dict(color=tokens["pin_fill"], width=1)),
                fillcolor=f"rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, {fill_opacity})",
                hovertemplate=f"<b>{player_label}</b><br>%{{theta}}: <b>%{{r:.1f}}th pct</b><extra></extra>",
            )
        )

    fig = style_figure(fig, height=height, theme=theme)
    fig.update_layout(
        autosize=True,
        polar=dict(
            bgcolor="rgba(0, 0, 0, 0)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                dtick=25,
                angle=75,
                tickangle=0,
                tickfont=dict(color=muted_color, size=10),
                gridcolor=grid_color,
                linecolor=line_color,
            ),
            angularaxis=dict(
                tickfont=dict(color=text_color, size=12, weight=600),
                gridcolor=grid_color,
                linecolor=line_color,
                rotation=90,
                direction="clockwise",
            ),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.14,
            xanchor="center",
            x=0.5,
            font=dict(color=text_color, size=11.5),
        ),
        margin=dict(l=72, r=72, t=34, b=68),
    )
    return fig


def build_pizza_chart(player, height=420, theme="dark"):
    """
    Builds a StatsBomb-style 12-slice percentile pizza chart (polar bar chart) with an editorial hub hole.
    Preserves 3 domain traces and 12 radial wedges cleanly.
    """
    tokens = _get_chart_theme_tokens(theme)
    text_color = tokens["text_color"]
    muted_color = tokens["muted_color"]
    grid_color = tokens["grid_color"]
    line_color = tokens["line_color"]
    wedge_border = tokens["wedge_border"]

    if player is None:
        fig = go.Figure()
        fig.add_annotation(
            text="Select a player to view the Percentile Pizza chart.",
            showarrow=False,
            font=dict(color=muted_color, size=13),
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
        )
        return style_figure(fig, height=height, theme=theme)

    domains = [
        {
            "domain": "Attacking",
            "color": tokens["attack_color"],
            "metrics": [
                ("Goals / 90", "Goals", "Gls_per90_pct", "Gls_per90", "{:.2f}/90"),
                ("NP xG / 90", "NP xG", "npxG_per90_pct", "npxG_per90", "{:.2f}/90"),
                ("Shot Quality", "Shot Quality", "npxG/Sh_pct", "npxG/Sh", "{:.2f} npxG/Sh"),
                ("Finishing (G-xG)", "Finishing", "G-xG_pct", "G-xG", "{:+.2f} vs xG"),
            ],
        },
        {
            "domain": "Possession & Creation",
            "color": tokens["create_color"],
            "metrics": [
                ("xAssists / 90", "xAssists", "xA_per90_pct", "xA_per90", "{:.2f}/90"),
                ("Key Passes / 90", "Key Passes", "KP_per90_pct", "KP_per90", "{:.2f}/90"),
                ("Prog Passes / 90", "Prog Passes", "PrgP_per90_pct", "PrgP_per90", "{:.1f}/90"),
                ("Prog Carries / 90", "Prog Carries", "PrgC_per90_pct", "PrgC_per90", "{:.1f}/90"),
            ],
        },
        {
            "domain": "Defending (pAdj)",
            "color": tokens["defend_color"],
            "metrics": [
                ("pAdj Tackles / 90", "pAdj Tackles", "Tkl_pAdj_per90_pct", "Tkl_pAdj_per90", "{:.2f}/90"),
                ("pAdj Interceptions / 90", "pAdj Int", "Int_pAdj_per90_pct", "Int_pAdj_per90", "{:.2f}/90"),
                ("pAdj Clearances / 90", "pAdj Clear", "Clr_pAdj_per90_pct", "Clr_pAdj_per90", "{:.2f}/90"),
                ("Aerial Win %", "Aerial %", "Won%_pct", "Won%", "{:.1f}%"),
            ],
        },
    ]

    fig = go.Figure()
    angles = []
    labels = []
    current_idx = 0

    for group in domains:
        g_angles = []
        g_radii = []
        g_hover = []
        dom_name = group["domain"]
        for m_label, tick_label, pct_col, raw_col, fmt in group["metrics"]:
            angle = current_idx * 30
            angles.append(angle)
            labels.append(tick_label)
            g_angles.append(angle)

            raw_pct = player.get(pct_col, 50.0)
            pct_val = max(1.0, min(100.0, 50.0 if pd.isna(raw_pct) else float(raw_pct)))
            raw_metric = player.get(raw_col, 0.0)
            raw_val = 0.0 if pd.isna(raw_metric) else float(raw_metric)
            formatted_raw = fmt.format(raw_val)

            g_radii.append(pct_val)
            g_hover.append(
                f"<b>{m_label}</b> ({dom_name})<br>"
                f"Percentile Rank: <b>{pct_val:.1f}th %tile</b><br>"
                f"Value: <b>{formatted_raw}</b><extra></extra>"
            )
            current_idx += 1

        fig.add_trace(
            go.Barpolar(
                r=g_radii,
                theta=g_angles,
                width=[26.5] * len(g_radii),
                marker_color=group["color"],
                marker_line_color=wedge_border,
                marker_line_width=1.4,
                opacity=0.90,
                name=dom_name,
                hovertext=g_hover,
                hoverinfo="text",
            )
        )

    fig = style_figure(fig, height=height, theme=theme)
    fig.update_layout(
        autosize=True,
        polar=dict(
            hole=0.14,
            bgcolor="rgba(0, 0, 0, 0)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                dtick=25,
                angle=75,
                tickangle=0,
                tickfont=dict(color=muted_color, size=10),
                gridcolor=grid_color,
                linecolor=line_color,
            ),
            angularaxis=dict(
                tickmode="array",
                tickvals=angles,
                ticktext=labels,
                tickfont=dict(color=text_color, size=11.5, weight=600),
                rotation=90,
                direction="clockwise",
                gridcolor=grid_color,
                linecolor=line_color,
            ),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.12,
            xanchor="center",
            x=0.5,
            font=dict(color=text_color, size=11.5),
        ),
        margin=dict(l=76, r=76, t=34, b=64),
    )
    return fig


def build_comparison_bars(players, height=390, theme="dark"):
    """
    Builds a grouped horizontal/vertical percentile comparison bar chart with peer and elite threshold guides.
    """
    tokens = _get_chart_theme_tokens(theme)
    text_color = tokens["text_color"]
    muted_color = tokens["muted_color"]
    grid_color = tokens["grid_color"]

    categories = list(ATTRIBUTE_COLUMNS.keys())
    fig = go.Figure()

    for i, p in enumerate(players):
        color = PLAYER_COMPARE_COLORS[i % len(PLAYER_COMPARE_COLORS)]
        values = [
            50.0 if pd.isna(p.get(ATTRIBUTE_COLUMNS[c])) else float(p.get(ATTRIBUTE_COLUMNS[c]))
            for c in categories
        ]
        player_label = p.get("Player_Unique", p.get("Player", f"Player {i+1}"))

        fig.add_trace(
            go.Bar(
                x=categories,
                y=values,
                name=player_label,
                marker=dict(color=color, opacity=0.92),
                text=[f"{v:.0f}" for v in values],
                textposition="outside",
                textfont=dict(color=muted_color, size=10),
                cliponaxis=False,
                hovertemplate=f"<b>{player_label}</b><br>%{{x}}: <b>%{{y:.1f}}th pct</b><extra></extra>",
            )
        )

    fig = style_figure(fig, height=height, theme=theme)
    fig.add_hline(y=50, line_dash="dot", line_color=tokens["subtle_color"], line_width=1, opacity=0.65)
    fig.add_hline(y=90, line_dash="dash", line_color=tokens["pin_accent"], line_width=1, opacity=0.55)

    fig.update_layout(
        autosize=True,
        barmode="group",
        bargap=0.22,
        bargroupgap=0.08,
        yaxis=dict(
            range=[0, 112],
            dtick=25,
            title=dict(text="Percentile Score", font=dict(color=muted_color, size=11)),
            gridcolor=grid_color,
            tickfont=dict(color=muted_color, size=10),
        ),
        xaxis=dict(
            gridcolor="rgba(0,0,0,0)",
            tickfont=dict(color=text_color, size=10.5),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.16,
            xanchor="center",
            x=0.5,
            font=dict(color=text_color, size=10.5),
        ),
        margin=dict(l=46, r=20, t=28, b=72),
    )
    return fig


def build_pca_cluster_scatter(
    df, pos="FW", selected_cluster="ALL", highlight_player=None, height=460, theme="dark", show_legend=True
):
    """
    Builds an interactive 2D PCA scatter plot colored by Playing Style clusters with clean unclipped legend
    and objective PC1/PC2 variance axes.
    """
    tokens = _get_chart_theme_tokens(theme)
    is_light = tokens["is_light"]
    text_color = tokens["text_color"]
    muted_color = tokens["muted_color"]
    grid_color = tokens["grid_color"]
    zeroline_color = tokens["zeroline_color"]
    halo_color = tokens["halo_color"]
    pin_accent = tokens["pin_accent"]
    pin_fill = tokens["pin_fill"]
    card_bg = tokens["card_bg"]

    pos_df = df[df["Pos"] == pos].copy()
    pos_df["Hover_Text"] = pos_df.apply(
        lambda r: (
            f"<b>{r['Player']}</b> ({r['Squad']})<br>"
            f"Style: {r['PlayingStyle_Name']}<br>"
            f"Min: {r['Min']} | Age: {r['Age']}<br>"
            f"PC1: {r['PC1']:.2f} | PC2: {r['PC2']:.2f}"
        ),
        axis=1,
    )

    fig = go.Figure()
    clusters = sorted(pos_df["PlayingStyle_Cluster"].unique())

    for c in clusters:
        cluster_df = pos_df[pos_df["PlayingStyle_Cluster"] == c]
        color = CLUSTER_COLORS[int(c) % len(CLUSTER_COLORS)]
        style_name = cluster_df["PlayingStyle_Name"].iloc[0] if not cluster_df.empty else f"Cluster {c}"

        is_dimmed = selected_cluster != "ALL" and str(selected_cluster) != str(c)
        opacity = 0.14 if is_dimmed else 0.86
        size = 6.5 if is_dimmed else 9.5

        fig.add_trace(
            go.Scatter(
                x=cluster_df["PC1"],
                y=cluster_df["PC2"],
                mode="markers",
                name=style_name,
                marker=dict(
                    color=color,
                    size=size,
                    opacity=opacity,
                    line=dict(color="#FFFFFF" if is_light else "#101310", width=0.7),
                ),
                text=cluster_df["Hover_Text"],
                customdata=list(zip(cluster_df["Player_Unique"].tolist(), cluster_df["Player"].tolist())),
                hoverinfo="text",
            )
        )

    if highlight_player and str(highlight_player).strip() != "" and highlight_player != "NONE":
        p_matches = pos_df[pos_df["Player"] == highlight_player]
        if not p_matches.empty:
            p_row = p_matches.iloc[0]
            fig.add_trace(
                go.Scatter(
                    x=[p_row["PC1"]],
                    y=[p_row["PC2"]],
                    mode="markers",
                    name="Target Halo",
                    marker=dict(
                        symbol="circle",
                        color=halo_color,
                        size=28,
                        line=dict(color=pin_accent, width=2),
                    ),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=[p_row["PC1"]],
                    y=[p_row["PC2"]],
                    mode="markers+text",
                    name=f"Locator: {p_row['Player']}",
                    marker=dict(
                        symbol="diamond",
                        color=pin_fill,
                        size=13,
                        line=dict(color=pin_accent, width=2.5),
                    ),
                    text=[f"  <b>{p_row['Player']}</b>"],
                    textposition="top right",
                    textfont=dict(color=text_color, size=11.5, family="'Twemoji Country Flags', Inter, sans-serif"),
                    hoverinfo="text",
                    hovertext=(
                        f"<b>LOCATED CANDIDATE: {p_row['Player']}</b><br>"
                        f"Squad: {p_row['Squad']} • Pos: {p_row['Pos']} ({p_row.get('SubRole', 'N/A')})<br>"
                        f"Style Archetype: <b>{p_row.get('PlayingStyle_Name', 'Cluster')}</b><br>"
                        f"Coordinates: PC1={p_row['PC1']:.2f}, PC2={p_row['PC2']:.2f}"
                    ),
                    showlegend=True,
                )
            )
            fig.add_annotation(
                x=p_row["PC1"],
                y=p_row["PC2"],
                text=f"<b>{p_row['Player']}</b>",
                showarrow=True,
                arrowhead=2,
                arrowsize=1.0,
                arrowwidth=2,
                arrowcolor=pin_accent,
                ax=34,
                ay=-34,
                font=dict(color=text_color, size=11, family="'Twemoji Country Flags', Inter, sans-serif"),
                bgcolor=card_bg,
                bordercolor=pin_accent,
                borderwidth=1.5,
                borderpad=5,
                opacity=0.96,
            )

    fig = style_figure(fig, height=height, theme=theme)
    fig.add_vline(x=0, line_dash="dot", line_color=zeroline_color, line_width=1)
    fig.add_hline(y=0, line_dash="dot", line_color=zeroline_color, line_width=1)

    fig.update_layout(
        autosize=True,
        title=dict(
            text=f"2D PCA Projection — {pos} Tactical Clusters",
            x=0,
            xref="container",
            font=dict(color=text_color, size=14),
            subtitle=dict(
                text="Dimensionality reduction preserving multi-dimensional attribute distance across observed cohort distributions.",
                font=dict(color=muted_color, size=10.5),
            ),
        ),
        xaxis=dict(
            title=dict(text="Principal Component 1 (PC1)", font=dict(color=muted_color, size=10.5)),
            gridcolor=grid_color,
            zeroline=False,
            tickfont=dict(color=muted_color, size=10),
        ),
        yaxis=dict(
            title=dict(text="Principal Component 2 (PC2)", font=dict(color=muted_color, size=10.5)),
            gridcolor=grid_color,
            zeroline=False,
            tickfont=dict(color=muted_color, size=10),
        ),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.16,
            xanchor="center",
            x=0.5,
            font=dict(color=text_color, size=10.5),
        ),
        margin=dict(l=52, r=24, t=58, b=96 if show_legend else 48),
    )
    return fig


def build_cluster_dna_radar(cluster_summary_df, pos="FW", height=460, theme="dark", show_legend=True):
    """
    Builds an overlaid radar chart comparing the 4 tactical cluster mean footprints
    with rotated radial ticks and non-clipping legend geometry.
    """
    tokens = _get_chart_theme_tokens(theme)
    text_color = tokens["text_color"]
    muted_color = tokens["muted_color"]
    grid_color = tokens["grid_color"]
    line_color = tokens["line_color"]

    categories = list(ATTRIBUTE_COLUMNS.keys())
    categories_closed = categories + [categories[0]]
    sub_summary = cluster_summary_df[cluster_summary_df["Pos"] == pos].sort_values("PlayingStyle_Cluster")

    fig = go.Figure()

    summary_col_map = {
        "Finishing": "Finishing",
        "Creativity": "Creativity",
        "Passing": "Passing",
        "Progression": "Progression",
        "Defending": "Defending",
        "Ball Security": "BallSecurity",
        "Aerial": "Aerial",
    }

    for _, row in sub_summary.iterrows():
        c_id = int(row["PlayingStyle_Cluster"])
        color = CLUSTER_COLORS[c_id % len(CLUSTER_COLORS)]
        name = row["Cluster_Name"]

        values = [float(row[summary_col_map.get(c, c)]) for c in categories]
        values_closed = values + [values[0]]

        fig.add_trace(
            go.Scatterpolar(
                r=values_closed,
                theta=categories_closed,
                mode="lines+markers",
                fill="toself",
                name=name,
                line=dict(color=color, width=2.2),
                marker=dict(color=color, size=4.5),
                fillcolor=f"rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.10)",
                hovertemplate=f"<b>{name}</b><br>%{{theta}}: <b>%{{r:.1f}}</b><extra></extra>",
            )
        )

    fig = style_figure(fig, height=height, theme=theme)
    fig.update_layout(
        autosize=True,
        polar=dict(
            bgcolor="rgba(0, 0, 0, 0)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                dtick=25,
                angle=75,
                tickangle=0,
                tickfont=dict(color=muted_color, size=9),
                gridcolor=grid_color,
                linecolor=line_color,
            ),
            angularaxis=dict(
                tickfont=dict(color=text_color, size=10.5, weight=600),
                gridcolor=grid_color,
                linecolor=line_color,
                rotation=90,
                direction="clockwise",
            ),
        ),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.16,
            xanchor="center",
            x=0.5,
            font=dict(color=text_color, size=10),
        ),
        margin=dict(l=84, r=84, t=42, b=96 if show_legend else 46),
    )
    return fig
