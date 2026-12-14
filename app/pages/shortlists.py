"""
TOUCHLINE — Shortlist (/shortlists)
Saved player watchlist with interactive tier filter pills, Cards & Table views,
inline tier/note editing backed by browser localStorage, and CSV export.
"""
import dash
from dash import html, dcc, callback, clientside_callback, Input, Output, State, ALL, ctx
import dash_mantine_components as dmc
import pandas as pd
from urllib.parse import quote

from app.utils.data_loader import (
    get_all_player_names,
    get_player_by_name,
    get_unique_subroles,
    clean_competition_name,
    format_nation_flag,
)
from app.utils.player_analysis import get_player_strengths_and_weaknesses
from app.utils.report_generator import build_player_scouting_report_pdf
from app.utils.styling import (
    PANEL as SURFACE,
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
    get_percentile_tier,
)
from app.utils.player_portraits import render_player_visual

dash.register_page(__name__, path="/shortlists", name="Shortlists", order=7)

PRIORITY_TIERS = [
    {"label": "A-List Target (Priority 1)", "value": "A-List Target", "color": "#B8F34A"},
    {"label": "Primary Alternative (Priority 2)", "value": "Primary Alternative", "color": "#6CD4A0"},
    {"label": "Monitor / Development (Priority 3)", "value": "Monitor / Development", "color": "#D9A441"},
]

ALL_TIER_OPTIONS = PRIORITY_TIERS + [
    {"label": "Watchlist / Monitor", "value": "Watchlist / Monitor", "color": "#969D94"},
    {"label": "U23 Development", "value": "U23 Development", "color": "#6CD4A0"},
]

TIER_HEX_MAP = {t["value"]: t["color"] for t in ALL_TIER_OPTIONS}


def _tier_color(tier_value: str) -> str:
    return TIER_HEX_MAP.get(tier_value or "", "#969D94")


def _top_dimension(player_row) -> tuple[str, float]:
    best_attr = "Overall"
    best_val = 0.0
    for attr_name, col in ATTRIBUTE_COLUMNS.items():
        val = float(player_row.get(col, 0.0) or 0.0)
        if val > best_val:
            best_val = val
            best_attr = attr_name
    return best_attr, best_val


def layout():
    all_player_names = get_all_player_names()
    unique_subroles = get_unique_subroles()

    return dmc.Container(
        [
            create_page_header(
                eyebrow="COLLECT // SAVED WATCHLIST",
                title="Shortlist",
                subtitle="Organize transfer targets and players to watch by priority tier, annotate scouting notes, and export your board.",
                badge_text="LOCAL WATCHLIST",
            ),

            # ADD PLAYER MODAL
            dmc.Modal(
                id="shortlist-add-modal",
                title=dmc.Group(
                    [
                        dmc.Badge(
                            "SHORTLIST",
                            size="xs",
                            style={"backgroundColor": "rgba(184, 243, 74, 0.14)", "color": ACCENT, "border": f"1px solid {BORDER}"},
                        ),
                        dmc.Text("Add Player to Shortlist", size="sm", fw=600, c=TEXT),
                    ],
                    gap="xs",
                ),
                opened=False,
                centered=True,
                radius="sm",
                styles={
                    "content": {"backgroundColor": SURFACE, "border": f"1px solid {BORDER}"},
                    "header": {"backgroundColor": SURFACE, "borderBottom": f"1px solid {BORDER}"},
                },
                children=[
                    dmc.Stack(
                        [
                            dmc.Select(
                                id="shortlist-modal-player",
                                label="Player",
                                placeholder="Search player, club, or position...",
                                data=[{"label": all_player_names[0], "value": all_player_names[0]}] if all_player_names else [],
                                value=all_player_names[0] if all_player_names else None,
                                searchable=True,
                                allowDeselect=False,
                                className="scout-search-input",
                            ),
                            dmc.Select(
                                id="shortlist-modal-tier",
                                label="Priority Tier",
                                data=[{"label": t["label"], "value": t["value"]} for t in PRIORITY_TIERS],
                                value="A-List Target",
                                allowDeselect=False,
                            ),
                            dmc.Textarea(
                                id="shortlist-modal-notes",
                                label="Scouting Notes",
                                placeholder="Role suitability, tactical fit, contract context, or follow-up actions...",
                                minRows=3,
                                autosize=True,
                            ),
                            dmc.Group(
                                [
                                    dmc.Button("Cancel", id="shortlist-modal-cancel", variant="subtle", color="gray", size="xs"),
                                    dmc.Button("Save Player", id="shortlist-modal-submit", variant="filled", color="lime", size="xs", c="#101310"),
                                ],
                                justify="flex-end",
                                mt="xs",
                            ),
                        ],
                        gap="sm",
                    ),
                ],
            ),

            # EDIT PLAYER MODAL
            dcc.Store(id="shortlist-edit-player", storage_type="memory"),
            dmc.Modal(
                id="shortlist-edit-modal",
                title=dmc.Text("Edit Shortlist Entry", size="sm", fw=700, c=TEXT),
                opened=False,
                centered=True,
                radius="sm",
                styles={
                    "content": {"backgroundColor": SURFACE, "border": f"1px solid {BORDER}"},
                    "header": {"backgroundColor": SURFACE, "borderBottom": f"1px solid {BORDER}"},
                },
                children=[
                    dmc.Stack(
                        [
                            dmc.Text(id="shortlist-edit-player-label", size="sm", fw=700, c=ACCENT),
                            dmc.Select(
                                id="shortlist-edit-tier",
                                label="Priority Tier",
                                data=[{"label": t["label"], "value": t["value"]} for t in ALL_TIER_OPTIONS],
                                value="A-List Target",
                                allowDeselect=False,
                            ),
                            dmc.Textarea(
                                id="shortlist-edit-notes",
                                label="Scouting Note",
                                placeholder="Add tactical note, role fit, or follow-up observation...",
                                minRows=3,
                                autosize=True,
                            ),
                            dmc.Group(
                                [
                                    dmc.Button("Cancel", id="shortlist-edit-cancel", variant="subtle", color="gray", size="xs"),
                                    dmc.Button("Save Changes", id="shortlist-edit-save", variant="filled", color="lime", size="xs", c="#101310"),
                                ],
                                justify="flex-end",
                                mt="xs",
                            ),
                        ],
                        gap="sm",
                    ),
                ],
            ),

            # TIER SUMMARY FILTER STRIP
            html.Div(id="shortlist-metrics-container", style={"marginBottom": "14px"}),

            # TOOLBAR (single non-wrapping desktop control band)
            dmc.Box(
                dmc.Group(
                    [
                        dmc.Group(
                            [
                                dmc.TextInput(
                                    id="shortlist-search",
                                    placeholder="Search name or notes...",
                                    value="",
                                    debounce=300,
                                    leftSection=dmc.Text("⌕", size="sm", fw=700, c=MUTED),
                                    leftSectionPointerEvents="none",
                                    style={"flex": "1 1 200px", "minWidth": "180px"},
                                ),
                                dmc.Select(
                                    id="shortlist-filter-tier",
                                    placeholder="All Tiers",
                                    data=[{"label": "All Priority Tiers", "value": "ALL"}]
                                    + [{"label": t["label"], "value": t["value"]} for t in ALL_TIER_OPTIONS],
                                    value="ALL",
                                    allowDeselect=False,
                                    w={"base": "48%", "sm": 155},
                                ),
                                dmc.Select(
                                    id="shortlist-filter-pos",
                                    placeholder="Position",
                                    data=[
                                        {"label": "All Positions", "value": "ALL"},
                                        {"label": "Forwards (FW)", "value": "FW"},
                                        {"label": "Midfielders (MF)", "value": "MF"},
                                        {"label": "Defenders (DF)", "value": "DF"},
                                    ],
                                    value="ALL",
                                    allowDeselect=False,
                                    w={"base": "48%", "sm": 135},
                                ),
                                dmc.Select(
                                    id="shortlist-filter-subrole",
                                    placeholder="Sub-Role",
                                    data=[{"label": "All Sub-Roles", "value": "ALL"}]
                                    + [{"label": s, "value": s} for s in unique_subroles],
                                    value="ALL",
                                    allowDeselect=False,
                                    w={"base": "100%", "sm": 155},
                                ),
                            ],
                            gap="xs",
                            wrap="wrap",
                            style={"flex": "1 1 560px", "minWidth": 0},
                        ),
                        dmc.Group(
                            [
                                dmc.SegmentedControl(
                                    id="shortlist-view-mode",
                                    data=[
                                        {"label": "Cards", "value": "cards"},
                                        {"label": "Board", "value": "board"},
                                        {"label": "Table", "value": "table"},
                                    ],
                                    value="cards",
                                    size="xs",
                                    color="lime",
                                ),
                                dmc.Button(
                                    "+ Add",
                                    id="shortlist-open-add-btn",
                                    variant="filled",
                                    color="lime",
                                    size="xs",
                                    c="#101310",
                                ),
                                dmc.Button(
                                    "CSV",
                                    id="shortlist-export-btn",
                                    variant="default",
                                    size="xs",
                                    attributes={"title": "Export shortlist to CSV"},
                                    style={"borderColor": BORDER, "backgroundColor": ELEVATED, "color": TEXT},
                                ),
                            ],
                            gap="xs",
                            justify="flex-end",
                            wrap="nowrap",
                            style={"flexShrink": 0},
                        ),
                    ],
                    gap="sm",
                    justify="space-between",
                    align="center",
                    wrap="wrap",
                ),
                className="scout-command-toolbar",
                mb="md",
            ),

            dcc.Download(id="shortlist-download-csv"),
            dcc.Download(id="shortlist-download-pdf"),
            html.Div(id="shortlist-feedback-banner", className="scout-toast-slot"),

            # ACTIVE SHORTLIST CONTENT
            html.Div(id="shortlist-table-container"),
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
    Output("shortlist-modal-player", "data"),
    Input("url", "pathname"),
    State("cmd-palette-index", "data"),
)


clientside_callback(
    """
    function(nOpen, nCancel, nSubmit, isOpen) {
        return !Boolean(isOpen);
    }
    """,
    Output("shortlist-add-modal", "opened"),
    Input("shortlist-open-add-btn", "n_clicks"),
    Input("shortlist-modal-cancel", "n_clicks"),
    Input("shortlist-modal-submit", "n_clicks"),
    State("shortlist-add-modal", "opened"),
    prevent_initial_call=True,
)


@callback(
    Output("shortlist-filter-tier", "value", allow_duplicate=True),
    Input({"type": "shortlist-tier-pill", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def filter_by_tier_pill(n_clicks_list):
    if not ctx.triggered or not any(n_clicks_list or []):
        return dash.no_update
    trig_val = ctx.triggered[0].get("value")
    if not trig_val:
        return dash.no_update
    trig_id = ctx.triggered_id
    if not isinstance(trig_id, dict):
        return dash.no_update
    return trig_id.get("index", "ALL")


@callback(
    Output("scout-shortlists", "data", allow_duplicate=True),
    Input("shortlist-modal-submit", "n_clicks"),
    State("shortlist-modal-player", "value"),
    State("shortlist-modal-tier", "value"),
    State("shortlist-modal-notes", "value"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)
def add_player_to_shortlist(n_clicks, player_name, tier, notes, current_data):
    if not n_clicks or not player_name:
        return dash.no_update

    current_data = list(current_data or [])
    updated = []
    found = False
    for item in current_data:
        if item.get("player") == player_name:
            updated.append(
                {
                    "player": player_name,
                    "tier": tier or "A-List Target",
                    "notes": notes if notes is not None and notes.strip() else item.get("notes", ""),
                    "added_at": item.get("added_at", "2024-25 Season"),
                }
            )
            found = True
        else:
            updated.append(item)

    if not found:
        updated.append(
            {
                "player": player_name,
                "tier": tier or "A-List Target",
                "notes": (notes or "").strip() or "Added to shortlist for tactical review.",
                "added_at": "2024-25 Season",
            }
        )

    return updated


@callback(
    Output("scout-shortlists", "data", allow_duplicate=True),
    Input({"type": "shortlist-remove-btn", "index": ALL}, "n_clicks"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)
def remove_player_from_shortlist(n_clicks_list, current_data):
    if not ctx.triggered or not current_data:
        return dash.no_update
    trig_val = ctx.triggered[0].get("value")
    if not trig_val:
        return dash.no_update

    trig_id = ctx.triggered_id
    if not trig_id or not isinstance(trig_id, dict):
        return dash.no_update

    target_player = trig_id.get("index")
    return [item for item in current_data if item.get("player") != target_player]


@callback(
    Output("shortlist-edit-modal", "opened"),
    Output("shortlist-edit-player", "data"),
    Output("shortlist-edit-player-label", "children"),
    Output("shortlist-edit-tier", "value"),
    Output("shortlist-edit-notes", "value"),
    Input({"type": "shortlist-edit-btn", "index": ALL}, "n_clicks"),
    Input("shortlist-edit-cancel", "n_clicks"),
    Input("shortlist-edit-save", "n_clicks"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)
def handle_shortlist_edit_modal(edit_clicks, cancel_clicks, save_clicks, current_data):
    trig_id = ctx.triggered_id
    if trig_id in ("shortlist-edit-cancel", "shortlist-edit-save"):
        return False, dash.no_update, dash.no_update, dash.no_update, dash.no_update
    if isinstance(trig_id, dict) and trig_id.get("type") == "shortlist-edit-btn":
        trig_val = ctx.triggered[0].get("value") if ctx.triggered else None
        if not trig_val:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update
        target_player = trig_id.get("index")
        tier = "A-List Target"
        notes = ""
        for item in (current_data or []):
            if item.get("player") == target_player:
                tier = item.get("tier", "A-List Target")
                notes = item.get("notes", "")
                break
        return True, target_player, target_player, tier, notes
    return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update


@callback(
    Output("scout-shortlists", "data", allow_duplicate=True),
    Output("shortlist-feedback-banner", "children"),
    Input("shortlist-edit-save", "n_clicks"),
    State("shortlist-edit-player", "data"),
    State("shortlist-edit-tier", "value"),
    State("shortlist-edit-notes", "value"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)
def save_edited_shortlist_item(n_clicks, target_player, new_tier, new_note, current_data):
    if not n_clicks or not target_player or not current_data:
        return dash.no_update, dash.no_update
    updated = []
    for item in current_data:
        if item.get("player") == target_player:
            updated.append({**item, "tier": new_tier or item.get("tier", "A-List Target"), "notes": (new_note or "").strip()})
        else:
            updated.append(item)
    feedback = dmc.Alert(
        f"Updated shortlist entry for {target_player}.",
        color="lime",
        variant="light",
        radius="sm",
        p="xs",
        withCloseButton=True,
        className="scout-toast-alert",
    )
    return updated, feedback


def _build_tier_summary_strip(shortlist_data: list, active_tier: str, compare_players: list = None):
    """Build clickable tier filter pills without SaaS KPI progress bars."""
    total_count = len(shortlist_data)
    counts = {t["value"]: 0 for t in PRIORITY_TIERS}
    for item in shortlist_data:
        t = item.get("tier", "A-List Target")
        if t in counts:
            counts[t] += 1
        elif t in ("Watchlist / Monitor", "U23 Development"):
            counts["Monitor / Development"] += 1

    pill_specs = [
        ("ALL", "All Saved", total_count, ACCENT),
        ("A-List Target", "A-List Target", counts["A-List Target"], "#B8F34A"),
        ("Primary Alternative", "Primary Alternative", counts["Primary Alternative"], "#6CD4A0"),
        ("Monitor / Development", "Monitor / Dev", counts["Monitor / Development"], "#D9A441"),
    ]

    pills = []
    for key, label, cnt, dot_color in pill_specs:
        is_active = (active_tier or "ALL") == key
        pills.append(
            dmc.Button(
                dmc.Group(
                    [
                        dmc.Box(
                            style={
                                "width": "7px",
                                "height": "7px",
                                "borderRadius": "50%",
                                "backgroundColor": dot_color,
                            }
                        ),
                        dmc.Text(label, size="xs", fw=600, c=TEXT if is_active else MUTED),
                        dmc.Text(
                            str(cnt),
                            size="xs",
                            fw=700,
                            c=dot_color if is_active else TEXT,
                            style={"fontVariantNumeric": "tabular-nums"},
                        ),
                    ],
                    gap="xs",
                    wrap="nowrap",
                ),
                id={"type": "shortlist-tier-pill", "index": key},
                variant="default",
                size="sm",
                style={
                    "backgroundColor": ELEVATED if is_active else SURFACE,
                    "borderColor": dot_color if is_active else BORDER,
                    "height": "auto",
                    "padding": "7px 12px",
                },
            )
        )

    right_actions = []
    if compare_players and len(compare_players) >= 2:
        compare_href = f"/player-comparison?players={quote('|'.join(compare_players[:4]), safe='|')}"
        right_actions.append(
            dcc.Link(
                dmc.Button(
                    f"Compare Top {min(4, len(compare_players))} →",
                    size="xs",
                    variant="outline",
                    color="lime",
                ),
                href=compare_href,
                style={"textDecoration": "none"},
            )
        )

    return dmc.Group(
        [
            dmc.Group(pills, gap="xs", wrap="wrap"),
            *right_actions,
        ],
        justify="space-between",
        align="center",
        wrap="wrap",
        gap="xs",
    )


@callback(
    Output("shortlist-metrics-container", "children"),
    Output("shortlist-table-container", "children"),
    Input("scout-shortlists", "data"),
    Input("shortlist-search", "value"),
    Input("shortlist-filter-tier", "value"),
    Input("shortlist-filter-pos", "value"),
    Input("shortlist-filter-subrole", "value"),
    Input("shortlist-view-mode", "value"),
)
def update_shortlist_view(
    shortlist_data,
    search,
    filter_tier,
    filter_pos,
    filter_subrole,
    view_mode="cards",
):
    shortlist_data = list(shortlist_data or [])
    if not shortlist_data:
        metrics_strip = _build_tier_summary_strip(shortlist_data, filter_tier or "ALL")
        empty_ui = create_empty_state(
            title="Your Shortlist Is Empty",
            description="Bookmark players from any Player Profile or click '+ Add' above to build your recruitment board.",
        )
        return metrics_strip, empty_ui

    q = (search or "").strip().lower()
    enriched = []
    for item in shortlist_data:
        p_name = item.get("player")
        p_row = get_player_by_name(p_name)
        if p_row is None:
            continue

        tier = item.get("tier", "A-List Target")
        notes = item.get("notes", "")
        pos = p_row.get("Pos", "MF")
        subrole = p_row.get("SubRole", "Specialist")

        if filter_tier and filter_tier != "ALL" and tier != filter_tier:
            continue
        if filter_pos and filter_pos != "ALL" and pos != filter_pos:
            continue
        if filter_subrole and filter_subrole != "ALL" and subrole != filter_subrole:
            continue
        if q:
            haystack = f"{p_name} {p_row.get('Squad', '')} {subrole} {notes}".lower()
            if q not in haystack:
                continue

        enriched.append((item, p_row))

    compare_uids = [str(p_row.get("Player_Unique", item.get("player"))) for item, p_row in enriched[:4]]
    metrics_strip = _build_tier_summary_strip(shortlist_data, filter_tier or "ALL", compare_players=compare_uids)

    if not enriched:
        empty_filtered = create_empty_state(
            title="No Saved Players Match Active Filters",
            description="Clear search or change tier/position filters to inspect other shortlisted targets.",
        )
        return metrics_strip, empty_filtered

    tier_select_data = [{"label": t["value"], "value": t["value"]} for t in ALL_TIER_OPTIONS]

    if (view_mode or "cards") == "cards":
        card_cols = []
        for item, p_row in enriched:
            p_name = item.get("player", p_row.get("Player", "Unknown"))
            p_unique = p_row.get("Player_Unique", p_name)
            tier = item.get("tier", "A-List Target")
            notes = item.get("notes", "")
            tier_hex = _tier_color(tier)
            club = p_row.get("Squad", "")
            comp = clean_competition_name(p_row.get("Comp", ""))
            pos = p_row.get("Pos", "MF")
            subrole = p_row.get("SubRole", "Specialist")
            age = int(p_row.get("Age", 0))
            mins = int(p_row.get("Min", 0))
            flag = p_row.get("Nation_Display", format_nation_flag(p_row.get("Nation_Clean", "")))
            top_attr, top_pct = _top_dimension(p_row)
            pct_color = get_percentile_tier(top_pct)["bar_color"]
            strengths, _ = get_player_strengths_and_weaknesses(p_row)
            top_trait = strengths[0]["attribute"] if strengths else top_attr

            card = dmc.Box(
                [
                    # Header: 4:5 portrait + Identity + Remove
                    dmc.Group(
                        [
                            render_player_visual(p_unique, pos=pos, ring_color=tier_hex, width=56, height=70, aspect="4:5", radius=6),
                            dmc.Stack(
                                [
                                    dmc.Group(
                                        [
                                            position_badge(pos),
                                            dmc.Badge(
                                                tier,
                                                size="xs",
                                                variant="light",
                                                style={
                                                    "backgroundColor": "rgba(255,255,255,0.04)",
                                                    "color": tier_hex,
                                                    "border": f"1px solid {BORDER}",
                                                },
                                            ),
                                        ],
                                        gap=6,
                                    ),
                                    dmc.Anchor(
                                        p_name,
                                        href=f"/player-profile?player={quote(p_name)}",
                                        size="md",
                                        fw=700,
                                        c=TEXT,
                                        underline="hover",
                                        lh=1.2,
                                    ),
                                    dmc.Text(f"{club} · {comp}", size="xs", c=MUTED),
                                    dmc.Text(f"{subrole} · {flag} Age {age} · {mins:,}'", size="11px", c=MUTED),
                                ],
                                gap=3,
                                style={"flex": 1, "minWidth": 0},
                            ),
                            dmc.Button(
                                "×",
                                id={"type": "shortlist-remove-btn", "index": p_name},
                                size="compact-xs",
                                variant="subtle",
                                color="red",
                                attributes={"title": f"Remove {p_name} from shortlist"},
                            ),
                        ],
                        gap="sm",
                        align="flex-start",
                        wrap="nowrap",
                        mb="sm",
                    ),

                    # Top-3 Trait Analytical Bars
                    dmc.SimpleGrid(
                        [
                            dmc.Box(
                                [
                                    dmc.Group(
                                        [
                                            dmc.Text(
                                                {"Ball Security": "Security"}.get(a_name, a_name),
                                                size="10.5px",
                                                fw=600,
                                                c=MUTED,
                                                truncate="end",
                                            ),
                                            dmc.Text(
                                                f"{a_val:.0f}th",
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
                            for a_name, a_val in sorted(
                                [(attr, float(p_row.get(c, 50.0) or 50.0)) for attr, c in ATTRIBUTE_COLUMNS.items()],
                                key=lambda x: x[1],
                                reverse=True,
                            )[:3]
                        ],
                        cols=3,
                        spacing="xs",
                        mb="sm",
                        p="xs",
                        style={"backgroundColor": ELEVATED, "borderRadius": "6px", "border": f"1px solid {BORDER}"},
                    ),

                    # Concise Read-Only Note + Footer Actions (Edit opens clean modal)
                    dmc.Text(
                        notes or "No scouting note recorded yet.",
                        size="12.5px",
                        c=MUTED,
                        lineClamp=2,
                        mb="md",
                        style={"lineHeight": 1.45, "minHeight": "36px"},
                    ),

                    dmc.Group(
                        [
                            dmc.Group(
                                [
                                    render_dossier_action_link(f"/player-profile?player={quote(p_name)}", label="Profile →"),
                                    render_dossier_action_link(f"/player-comparison?player1={quote(p_name)}", label="Compare →"),
                                ],
                                gap="sm",
                            ),
                            dmc.Group(
                                [
                                    dmc.Button(
                                        "Edit",
                                        id={"type": "shortlist-edit-btn", "index": p_name},
                                        size="compact-xs",
                                        variant="default",
                                        style={"borderColor": BORDER, "backgroundColor": ELEVATED, "color": TEXT},
                                    ),
                                    dmc.Button(
                                        "PDF",
                                        id={"type": "shortlist-report-btn", "index": p_name},
                                        size="compact-xs",
                                        variant="outline",
                                        color="lime",
                                    ),
                                ],
                                gap="xs",
                            ),
                        ],
                        justify="space-between",
                        align="center",
                        pt="xs",
                        style={"borderTop": f"1px solid var(--tl-border-subtle)"},
                    ),
                ],
                className="tl-card",
                p="md",
                style={"height": "100%"},
            )

            card_cols.append(dmc.GridCol(card, span={"base": 12, "md": 6, "lg": 6 if len(enriched) <= 2 else 4}))

        return metrics_strip, dmc.Grid(card_cols, gap="md")

    if view_mode == "board":
        lanes = [
            ("A-List Target", "A-List Target", "#B8F34A", ("A-List Target",)),
            ("Primary Alternative", "Primary Alternative", "#6CD4A0", ("Primary Alternative",)),
            ("Monitor / Development", "Monitor & U23 Watch", "#D9A441", ("Monitor / Development", "Watchlist / Monitor", "U23 Development")),
        ]
        board_cols = []
        for _lane_key, lane_title, lane_hex, match_tiers in lanes:
            lane_items = [(it, pr) for it, pr in enriched if it.get("tier", "A-List Target") in match_tiers]
            lane_cards = []
            for item, p_row in lane_items:
                p_name = item.get("player", p_row.get("Player", "Unknown"))
                p_unique = p_row.get("Player_Unique", p_name)
                notes = item.get("notes", "")
                pos = p_row.get("Pos", "MF")
                subrole = p_row.get("SubRole", "Specialist")
                top_attr, top_pct = _top_dimension(p_row)
                pct_color = get_percentile_tier(top_pct)["bar_color"]
                lane_cards.append(
                    dmc.Box(
                        [
                            dmc.Group(
                                [
                                    render_player_visual(p_unique, pos=pos, ring_color=lane_hex, width=42, height=52, aspect="4:5", radius=5),
                                    dmc.Box(
                                        [
                                            dmc.Anchor(
                                                p_name,
                                                href=f"/player-profile?player={quote(p_name)}",
                                                size="sm",
                                                fw=700,
                                                c=TEXT,
                                                underline="hover",
                                                truncate="end",
                                            ),
                                            dmc.Text(f"{p_row.get('Squad', '')} · Age {int(p_row.get('Age', 0))}", size="11px", c=MUTED, truncate="end", mt=2),
                                            dmc.Text(
                                                f"{top_attr} · {top_pct:.0f}th pct",
                                                size="11px",
                                                fw=700,
                                                c=pct_color,
                                                mt=3,
                                                style={"fontVariantNumeric": "tabular-nums"},
                                            ),
                                        ],
                                        style={"flex": 1, "minWidth": 0},
                                    ),
                                    dmc.Button(
                                        "×",
                                        id={"type": "shortlist-remove-btn", "index": p_name},
                                        size="compact-xs",
                                        variant="subtle",
                                        color="red",
                                    ),
                                ],
                                gap="xs",
                                align="flex-start",
                                wrap="nowrap",
                                mb=6,
                            ),
                            dmc.Text(notes or "No scouting note yet.", size="11.5px", c=MUTED, lineClamp=2, mb="xs"),
                            dmc.Group(
                                [
                                    render_dossier_action_link(f"/player-profile?player={quote(p_name)}", label="Profile →"),
                                    dmc.Group(
                                        [
                                            dmc.Button(
                                                "Edit",
                                                id={"type": "shortlist-edit-btn", "index": p_name},
                                                size="compact-xs",
                                                variant="default",
                                                style={"borderColor": BORDER, "backgroundColor": ELEVATED, "color": TEXT},
                                            ),
                                            dmc.Button(
                                                "PDF",
                                                id={"type": "shortlist-report-btn", "index": p_name},
                                                size="compact-xs",
                                                variant="outline",
                                                color="lime",
                                            ),
                                        ],
                                        gap=5,
                                    ),
                                ],
                                justify="space-between",
                                align="center",
                            ),
                        ],
                        className="tl-card",
                        p="sm",
                    )
                )

            board_cols.append(
                dmc.GridCol(
                    dmc.Box(
                        [
                            dmc.Group(
                                [
                                    dmc.Group(
                                        [
                                            dmc.Box(style={"width": "8px", "height": "8px", "borderRadius": "50%", "backgroundColor": lane_hex}),
                                            dmc.Text(lane_title, size="xs", fw=700, c=TEXT),
                                        ],
                                        gap=6,
                                    ),
                                    dmc.Badge(str(len(lane_items)), size="xs", variant="light", color="gray"),
                                ],
                                justify="space-between",
                                pb="xs",
                                style={"borderBottom": f"2px solid {lane_hex}"},
                            ),
                            *(
                                lane_cards
                                if lane_cards
                                else [
                                    dmc.Text(
                                        "No targets in this tier.",
                                        size="xs",
                                        c=MUTED,
                                        ta="center",
                                        py="lg",
                                    )
                                ]
                            ),
                        ],
                        className="tl-kanban-col",
                    ),
                    span={"base": 12, "lg": 4},
                )
            )
        return metrics_strip, dmc.Grid(board_cols, gap="md", align="stretch")

    # TABLE VIEW
    thead = dmc.TableThead(
        dmc.TableTr(
            [
                dmc.TableTh("Player"),
                dmc.TableTh("Tier"),
                dmc.TableTh("Unit & Sub-Role"),
                dmc.TableTh("Club & League"),
                dmc.TableTh("Peak Dimension", style={"textAlign": "right"}),
                dmc.TableTh("Notes"),
                dmc.TableTh("Actions", style={"textAlign": "right"}),
            ]
        )
    )

    rows = []
    for item, p_row in enriched:
        p_name = item.get("player", p_row.get("Player", "Unknown"))
        tier = item.get("tier", "A-List Target")
        notes = item.get("notes", "")
        tier_hex = _tier_color(tier)
        pos = p_row.get("Pos", "MF")
        subrole = p_row.get("SubRole", "Specialist")
        club = p_row.get("Squad", "")
        comp = clean_competition_name(p_row.get("Comp", ""))
        top_attr, top_pct = _top_dimension(p_row)
        pct_color = get_percentile_tier(top_pct)["bar_color"]

        rows.append(
            dmc.TableTr(
                [
                    dmc.TableTd(render_candidate_cell(p_row, portrait_size=36, show_club=False, show_flag_age=True, aspect="4:5")),
                    dmc.TableTd(
                        dmc.Badge(
                            tier,
                            size="xs",
                            variant="light",
                            style={"backgroundColor": ELEVATED, "color": tier_hex, "border": f"1px solid {BORDER}"},
                        )
                    ),
                    dmc.TableTd(
                        dmc.Stack([position_badge(pos), dmc.Text(subrole, size="11px", c=MUTED)], gap=3)
                    ),
                    dmc.TableTd(
                        dmc.Stack([dmc.Text(club, size="xs", fw=500, c=TEXT), dmc.Text(comp, size="11px", c=MUTED)], gap=1)
                    ),
                    dmc.TableTd(
                        dmc.Stack(
                            [
                                dmc.Text(f"{top_pct:.0f}th", size="xs", fw=700, c=pct_color, style={"fontVariantNumeric": "tabular-nums"}),
                                dmc.Text(top_attr, size="10px", c=MUTED),
                            ],
                            gap=0,
                            align="flex-end",
                        ),
                        style={"textAlign": "right"},
                    ),
                    dmc.TableTd(
                        dmc.Text(notes or "—", size="xs", c=MUTED, lineClamp=2, style={"maxWidth": "240px"})
                    ),
                    dmc.TableTd(
                        dmc.Group(
                            [
                                render_dossier_action_link(f"/player-profile?player={quote(p_name)}", label="Profile →"),
                                render_dossier_action_link(f"/player-comparison?player1={quote(p_name)}", label="Compare →"),
                                dmc.Button(
                                    "PDF",
                                    id={"type": "shortlist-report-btn", "index": p_name},
                                    size="compact-xs",
                                    variant="outline",
                                    color="lime",
                                ),
                                dmc.Button(
                                    "×",
                                    id={"type": "shortlist-remove-btn", "index": p_name},
                                    size="compact-xs",
                                    variant="subtle",
                                    color="red",
                                    attributes={"title": f"Remove {p_name} from watchlist"},
                                ),
                            ],
                            gap=6,
                            justify="flex-end",
                            wrap="nowrap",
                        ),
                        style={"textAlign": "right"},
                    ),
                ]
            )
        )

    table = html.Div(
        dmc.Table(
            [thead, dmc.TableTbody(rows)],
            striped=False,
            highlightOnHover=True,
            withTableBorder=False,
            className="scout-compact-table scout-sticky-table",
            style={"fontSize": "12px"},
        ),
        className="scout-table-scroll",
    )
    return metrics_strip, table


@callback(
    Output("shortlist-download-csv", "data"),
    Input("shortlist-export-btn", "n_clicks"),
    State("scout-shortlists", "data"),
    prevent_initial_call=True,
)
def export_shortlist_dossier(n_clicks, shortlist_data):
    if not n_clicks or not shortlist_data:
        return dash.no_update

    records = []
    for item in shortlist_data:
        p_name = item.get("player")
        p_row = get_player_by_name(p_name)
        if p_row is None:
            continue
        top_attr, top_pct = _top_dimension(p_row)
        records.append(
            {
                "Player": p_row.get("Player"),
                "Priority_Tier": item.get("tier"),
                "Position": p_row.get("Pos"),
                "Sub_Role": p_row.get("SubRole"),
                "Cluster": p_row.get("Cluster_Name"),
                "Squad": p_row.get("Squad"),
                "Competition": clean_competition_name(p_row.get("Comp", "")),
                "Age": int(p_row.get("Age", 0)),
                "Minutes": int(p_row.get("Min", 0)),
                "Peak_Attribute": top_attr,
                "Peak_Percentile": round(top_pct, 1),
                "Scouting_Notes": item.get("notes", ""),
                "Added_Context": item.get("added_at", "2024-25 Season"),
            }
        )

    if not records:
        return dash.no_update

    export_df = pd.DataFrame(records)
    return dcc.send_data_frame(export_df.to_csv, "scout_recruitment_dossier_2024_25.csv", index=False)


@callback(
    Output("shortlist-download-pdf", "data"),
    Input({"type": "shortlist-report-btn", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def download_shortlist_player_pdf(n_clicks_list):
    if not ctx.triggered or not any(n_clicks_list or []):
        return dash.no_update
    trig_val = ctx.triggered[0].get("value")
    if not trig_val:
        return dash.no_update
    trig_id = ctx.triggered_id
    if not isinstance(trig_id, dict):
        return dash.no_update
    target_player = trig_id.get("index")
    if not target_player:
        return dash.no_update
    pdf_bytes = build_player_scouting_report_pdf(target_player)
    safe_slug = "".join(ch if ch.isalnum() else "_" for ch in str(target_player)).strip("_").lower()
    return dcc.send_bytes(pdf_bytes, f"touchline_scouting_report_{safe_slug}.pdf")
