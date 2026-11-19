import sys
from pathlib import Path
from urllib.parse import quote

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import dash
from dash import Dash, html, dcc, Input, Output, State, ctx, _dash_renderer
import dash_mantine_components as dmc

from app.utils.data_loader import get_all_player_names, load_data
from app.utils.styling import position_badge

# Configure React 19 BEFORE creating Dash app
_dash_renderer._set_react_version("19.2.4")

PAGES_FOLDER = str(Path(__file__).resolve().parent / "pages")

app = Dash(
    __name__,
    use_pages=True,
    pages_folder=PAGES_FOLDER,
    suppress_callback_exceptions=True,
    title="TOUCHLINE — Football Intelligence & Player Discovery",
    update_title=None,
)

app.index_string = """<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
        <link rel="icon" type="image/svg+xml" href="/assets/logo.svg">
        <link rel="alternate icon" type="image/x-icon" href="/assets/favicon.ico">
        {%favicon%}
        {%css%}
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>"""

all_players = get_all_player_names()
_cmd_df = load_data()
_PLAYER_RECORDS = (
    _cmd_df[["Player", "Player_Unique", "Squad", "Pos", "SubRole", "Comp"]]
    .dropna(subset=["Player"])
    .to_dict("records")
)

ROUTE_BREADCRUMBS = {
    "/": "Home",
    "/player-explorer": "Explore Players",
    "/player-profile": "Player Profile",
    "/player-rankings": "Leaderboards",
    "/player-comparison": "Compare Players",
    "/similar-players": "Similar Players",
    "/playing-styles": "Playing Styles",
    "/shortlists": "Shortlist",
}

NAV_CATEGORIES = [
    {
        "category": "DISCOVER",
        "items": [
            {"label": "Home", "path": "/", "id": "nav-overview", "icon": "overview"},
            {"label": "Explore Players", "path": "/player-explorer", "id": "nav-explorer", "icon": "explorer"},
            {"label": "Player Profile", "path": "/player-profile", "id": "nav-profile", "icon": "dossier"},
            {"label": "Leaderboards", "path": "/player-rankings", "id": "nav-rankings", "icon": "rankings"},
        ],
    },
    {
        "category": "ANALYZE",
        "items": [
            {"label": "Compare", "path": "/player-comparison", "id": "nav-comparison", "icon": "comparison"},
            {"label": "Similar Players", "path": "/similar-players", "id": "nav-similar", "icon": "similar"},
            {"label": "Playing Styles", "path": "/playing-styles", "id": "nav-styles", "icon": "styles"},
        ],
    },
    {
        "category": "COLLECT",
        "items": [
            {"label": "Shortlist", "path": "/shortlists", "id": "nav-shortlists", "icon": "shortlists"},
        ],
    },
]

NAV_ITEMS = [item for cat in NAV_CATEGORIES for item in cat["items"]]

app.layout = dmc.MantineProvider(
    id="mantine-provider",
    defaultColorScheme="dark",
    forceColorScheme="dark",
    theme={
        "primaryColor": "lime",
        "primaryShade": {"light": 6, "dark": 4},
        "autoContrast": True,
        "colors": {
            "lime": [
                "#F4FDE0",
                "#E8FABF",
                "#D9F797",
                "#CAFA6E",
                "#B8F34A",
                "#A3DF35",
                "#8AC424",
                "#6FA319",
                "#558010",
                "#3D5E09",
            ],
        },
        "fontFamily": '"Twemoji Country Flags", "Inter", -apple-system, BlinkMacSystemFont, sans-serif',
        "defaultRadius": "sm",
    },
    children=[
        dcc.Location(id="url", refresh="callback-nav"),
        # Retained for backwards compatibility with page chart callbacks; dark-first theme is locked.
        dcc.Store(
            id="theme-store",
            storage_type="local",
            data="dark",
        ),
        dcc.Store(
            id="sidebar-collapsed-store",
            storage_type="local",
            data=False,
        ),
        dcc.Store(
            id="scout-shortlists",
            storage_type="local",
            data=[
                {
                    "player": "Florian Wirtz",
                    "tier": "A-List Target",
                    "notes": "Primary succession candidate for elite attacking midfield creator. 95th percentile creativity.",
                    "added_at": "2024-25 Season",
                },
                {
                    "player": "Moisés Caicedo",
                    "tier": "Primary Alternative",
                    "notes": "Elite ball-winning defensive pivot with top recovery and tackling volumes.",
                    "added_at": "2024-25 Season",
                },
            ],
        ),
        dmc.Modal(
            id="cmd-palette-modal",
            opened=False,
            withCloseButton=False,
            centered=False,
            size="lg",
            padding="sm",
            overlayProps={"backgroundOpacity": 0.65},
            children=[
                dmc.TextInput(
                    id="cmd-palette-input",
                    placeholder="Search 1,692 players, clubs, roles, or pages...",
                    size="sm",
                    leftSection=html.Img(
                        src="/assets/search.svg",
                        alt="Search",
                        style={"width": "15px", "height": "15px", "display": "block"},
                    ),
                    rightSection=dmc.Kbd("ESC", size="xs"),
                    className="scout-search-input",
                    mb="xs",
                ),
                dmc.Group(
                    [
                        dmc.Button(
                            "Toggle Sidebar Rail",
                            id="cmd-action-rail",
                            size="xs",
                            variant="subtle",
                            color="gray",
                            visibleFrom="sm",
                        ),
                        dcc.Link(
                            dmc.Button("Open Shortlist", size="xs", variant="light", color="lime"),
                            href="/shortlists",
                            style={"textDecoration": "none"},
                        ),
                    ],
                    gap="xs",
                    mb="xs",
                    pb="xs",
                    style={"borderBottom": "1px solid var(--tl-border-subtle)"},
                ),
                html.Div(id="cmd-palette-results", style={"maxHeight": "380px", "overflowY": "auto"}),
            ],
        ),
        dmc.AppShell(
            id="app-shell",
            children=[
                # TOP UTILITY HEADER
                dmc.AppShellHeader(
                    dmc.Group(
                        [
                            # Left: Sidebar Toggles, TOUCHLINE Wordmark & Current Route
                            dmc.Group(
                                [
                                    dmc.ActionIcon(
                                        html.Span("☰", style={"fontSize": "15px", "fontWeight": 600, "lineHeight": 1}),
                                        id="mobile-burger",
                                        n_clicks=0,
                                        variant="subtle",
                                        color="gray",
                                        size="md",
                                        hiddenFrom="sm",
                                        attributes={"title": "Open navigation menu", "aria-label": "Toggle navigation"},
                                    ),
                                    dmc.ActionIcon(
                                        html.Span("⇄", style={"fontSize": "12px", "fontWeight": 600}),
                                        id="desktop-rail-toggle",
                                        variant="subtle",
                                        color="gray",
                                        size="sm",
                                        visibleFrom="sm",
                                        attributes={"title": "Collapse or expand navigation rail"},
                                    ),
                                    dcc.Link(
                                        dmc.Group(
                                            [
                                                html.Div(
                                                    html.Img(
                                                        src="/assets/logo.svg",
                                                        alt="TOUCHLINE Logo",
                                                        style={"width": "24px", "height": "24px", "display": "block"},
                                                    ),
                                                    className="scout-brand-emblem",
                                                ),
                                                dmc.Text(
                                                    "TOUCHLINE",
                                                    fw=700,
                                                    size="sm",
                                                    style={
                                                        "letterSpacing": "0.12em",
                                                        "color": "var(--tl-text-primary)",
                                                        "lineHeight": 1,
                                                    },
                                                ),
                                            ],
                                            gap="xs",
                                            align="center",
                                            wrap="nowrap",
                                        ),
                                        href="/",
                                        style={"textDecoration": "none", "color": "inherit"},
                                    ),
                                    dmc.Box(
                                        "/",
                                        visibleFrom="md",
                                        style={"color": "var(--tl-border)", "fontSize": "14px", "userSelect": "none"},
                                    ),
                                    dmc.Text(
                                        "Home",
                                        id="header-route-breadcrumb",
                                        size="xs",
                                        fw=500,
                                        visibleFrom="md",
                                        style={"color": "var(--tl-text-muted)", "whiteSpace": "nowrap"},
                                    ),
                                ],
                                gap="xs",
                                align="center",
                                wrap="nowrap",
                            ),

                            # Center/Right: Global Search + Quick Palette Trigger + Shortlist Pill
                            dmc.Group(
                                [
                                    dmc.Select(
                                        id="header-global-search",
                                        placeholder="Search player (/)",
                                        data=[{"label": name, "value": name} for name in all_players],
                                        searchable=True,
                                        clearable=True,
                                        size="sm",
                                        leftSection=html.Img(
                                            src="/assets/search.svg",
                                            alt="Search",
                                            style={"width": "14px", "height": "14px", "display": "block"},
                                        ),
                                        leftSectionPointerEvents="none",
                                        rightSection=dmc.Kbd("/", size="xs"),
                                        rightSectionPointerEvents="none",
                                        className="scout-header-search scout-search-input",
                                    ),
                                    html.Button(
                                        [
                                            dmc.Group(
                                                [
                                                    html.Img(
                                                        src="/assets/search.svg",
                                                        alt="Search",
                                                        style={"width": "13px", "height": "13px", "display": "block"},
                                                    ),
                                                    dmc.Text("Search", size="12px", fw=500),
                                                ],
                                                gap=6,
                                                wrap="nowrap",
                                                hiddenFrom="sm",
                                            ),
                                            dmc.Text("Quick Search", size="12px", fw=500, visibleFrom="lg"),
                                            dmc.Box(dmc.Kbd("Ctrl+K", size="xs"), visibleFrom="sm"),
                                        ],
                                        id="header-cmd-trigger",
                                        type="button",
                                        className="scout-cmd-trigger",
                                    ),
                                    dcc.Link(
                                        html.Div(
                                            [
                                                html.Span(
                                                    className="scout-svg-icon scout-svg-icon--shortlists",
                                                    style={"width": "13px", "height": "13px", "color": "var(--tl-accent)"},
                                                ),
                                                dmc.Text(
                                                    id="header-shortlist-badge",
                                                    children="Shortlist · 2",
                                                    size="12px",
                                                    fw=600,
                                                    c="var(--tl-text-primary)",
                                                ),
                                            ],
                                            className="scout-pipeline-pill",
                                        ),
                                        href="/shortlists",
                                        style={"textDecoration": "none"},
                                    ),
                                ],
                                gap="xs",
                                align="center",
                                wrap="nowrap",
                                style={"minWidth": 0},
                            ),
                        ],
                        justify="space-between",
                        wrap="nowrap",
                        gap={"base": "xs", "sm": "md"},
                        px={"base": "xs", "sm": "md"},
                        h="100%",
                    )
                ),

                # PERSISTENT LEFT SIDEBAR (240px expanded, 64px collapsed, mobile drawer)
                dmc.AppShellNavbar(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        dmc.Text(cat["category"], className="scout-nav-category scout-rail-hide"),
                                        html.Div(
                                            [
                                                dmc.NavLink(
                                                    id=item["id"],
                                                    label=item["label"],
                                                    href=item["path"],
                                                    attributes={"title": item["label"]},
                                                    leftSection=html.Span(className=f"scout-svg-icon scout-svg-icon--{item['icon']}"),
                                                )
                                                for item in cat["items"]
                                            ]
                                        ),
                                    ],
                                    style={"marginBottom": "14px"},
                                )
                                for cat in NAV_CATEGORIES
                            ],
                            style={"marginTop": "4px", "overflowY": "auto", "flexGrow": 1},
                        ),

                        dmc.Box(
                            [
                                dmc.Text(
                                    "2024–25 Big 5 Leagues",
                                    size="11px",
                                    fw=600,
                                    c="var(--tl-text-primary)",
                                ),
                                dmc.Text(
                                    f"{len(all_players):,} outfielders · ≥600 mins",
                                    size="11px",
                                    c="var(--tl-text-muted)",
                                    mt=2,
                                ),
                            ],
                            className="scout-sidebar-telemetry scout-rail-hide",
                        ),
                    ],
                    p="sm",
                    style={"display": "flex", "flexDirection": "column"},
                ),

                # MAIN CONTENT CANVAS
                dmc.AppShellMain(
                    html.Div(
                        dmc.Container(
                            dash.page_container,
                            fluid=True,
                            p={"base": "sm", "sm": "md", "lg": "lg"},
                        ),
                        className="scout-main-canvas",
                    )
                ),
            ],
            navbar={
                "width": 240,
                "breakpoint": "sm",
                "collapsed": {"mobile": True},
            },
            header={"height": 56},
            padding="sm",
            styles={
                "main": {
                    "backgroundColor": "var(--tl-bg)",
                    "color": "var(--tl-text-primary)",
                    "minHeight": "100vh",
                },
                "navbar": {
                    "backgroundColor": "var(--tl-bg-shell)",
                    "borderRight": "1px solid var(--tl-border-subtle)",
                },
                "header": {
                    "backgroundColor": "var(--tl-bg-shell)",
                    "borderBottom": "1px solid var(--tl-border-subtle)",
                    "color": "var(--tl-text-primary)",
                },
            },
        ),
    ],
)


@app.callback(
    Output("app-shell", "navbar"),
    Output("app-shell", "className"),
    Output("mobile-burger", "children"),
    Output("sidebar-collapsed-store", "data"),
    Input("mobile-burger", "n_clicks"),
    Input("desktop-rail-toggle", "n_clicks"),
    Input("cmd-action-rail", "n_clicks"),
    Input("url", "pathname"),
    State("sidebar-collapsed-store", "data"),
    State("app-shell", "navbar"),
    prevent_initial_call=True,
)
def sync_app_shell_rail(burger_clicks, desktop_clicks, cmd_rail_clicks, pathname, is_collapsed, navbar):
    trig = ctx.triggered_id
    navbar = dict(navbar or {"width": 240, "breakpoint": "sm", "collapsed": {"mobile": True}})
    cur_collapsed = dict(navbar.get("collapsed") or {"mobile": True})
    mob_hidden = bool(cur_collapsed.get("mobile", True))
    collapsed_bool = bool(is_collapsed)

    if trig == "mobile-burger":
        mob_hidden = not mob_hidden
        navbar["collapsed"] = {"mobile": mob_hidden}
    elif trig == "url":
        mob_hidden = True
        navbar["collapsed"] = {"mobile": True}
    elif trig in ("desktop-rail-toggle", "cmd-action-rail"):
        collapsed_bool = not collapsed_bool
        navbar["width"] = 64 if collapsed_bool else 240

    burger_icon = html.Span("☰" if mob_hidden else "✕", style={"fontSize": "15px", "fontWeight": 600, "lineHeight": 1})
    shell_cls = "scout-shell--rail-collapsed" if collapsed_bool else ""
    return navbar, shell_cls, burger_icon, collapsed_bool


@app.callback(
    [Output(item["id"], "active") for item in NAV_ITEMS] + [Output("header-route-breadcrumb", "children")],
    Input("url", "pathname"),
)
def update_active_nav(pathname):
    if not pathname or pathname == "":
        pathname = "/"

    active_flags = []
    for item in NAV_ITEMS:
        if item["path"] == "/":
            active_flags.append(pathname == "/" or pathname == "")
        else:
            active_flags.append(pathname.startswith(item["path"]))

    if not any(active_flags):
        active_flags[0] = True

    crumb = ROUTE_BREADCRUMBS.get(pathname, "Home")
    return active_flags + [crumb]


@app.callback(
    Output("cmd-palette-modal", "opened"),
    Input("header-cmd-trigger", "n_clicks"),
    Input("url", "href"),
    Input("cmd-action-rail", "n_clicks"),
    State("cmd-palette-modal", "opened"),
    prevent_initial_call=True,
)
def toggle_command_palette(trigger_clicks, url_href, rail_clicks, is_opened):
    trig = ctx.triggered_id
    if trig == "header-cmd-trigger":
        return not bool(is_opened)
    if trig in ("url", "cmd-action-rail"):
        return False
    return bool(is_opened)


@app.callback(
    Output("cmd-palette-results", "children"),
    Input("cmd-palette-input", "value"),
)
def render_command_palette_results(query):
    q = str(query or "").strip().lower()
    blocks = []

    matched_routes = [
        item for item in NAV_ITEMS
        if not q or q in item["label"].lower() or q in item["path"].lower()
    ]
    if matched_routes[:6]:
        blocks.append(dmc.Text("SECTIONS", className="scout-section-kicker", mb=4, px=4))
        for item in matched_routes[:5]:
            blocks.append(
                dcc.Link(
                    dmc.Group(
                        [
                            dmc.Group(
                                [
                                    html.Span(className=f"scout-svg-icon scout-svg-icon--{item['icon']}"),
                                    dmc.Text(item["label"], size="xs", fw=600),
                                ],
                                gap="xs",
                            ),
                            dmc.Badge(item["path"], size="xs", variant="outline", color="gray"),
                        ],
                        justify="space-between",
                        w="100%",
                    ),
                    href=item["path"],
                    className="scout-cmd-result",
                    style={"display": "block", "padding": "7px 10px", "textDecoration": "none", "color": "var(--tl-text-primary)"},
                )
            )

    if q:
        matches = [
            rec for rec in _PLAYER_RECORDS
            if q in str(rec["Player"]).lower()
            or q in str(rec.get("Squad", "")).lower()
            or q in str(rec.get("SubRole", "")).lower()
        ][:7]
    else:
        default_names = ["Kylian Mbappé", "Florian Wirtz", "Lamine Yamal", "Rodri", "Jude Bellingham", "William Saliba"]
        rec_map = {rec["Player"]: rec for rec in _PLAYER_RECORDS}
        matches = [rec_map[n] for n in default_names if n in rec_map]

    if matches:
        blocks.append(dmc.Text("PLAYERS & ACTIONS", className="scout-section-kicker", mt="sm", mb=4, px=4))
        for rec in matches:
            uid = rec["Player_Unique"]
            blocks.append(
                dmc.Box(
                    dmc.Group(
                        [
                            dcc.Link(
                                dmc.Group(
                                    [
                                        position_badge(rec["Pos"], size="xs"),
                                        dmc.Box(
                                            [
                                                dmc.Text(rec["Player"], size="xs", fw=600, c="var(--tl-text-primary)"),
                                                dmc.Text(f"{rec['Squad']} · {rec['SubRole']}", size="11px", c="var(--tl-text-muted)"),
                                            ]
                                        ),
                                    ],
                                    gap="xs",
                                ),
                                href=f"/player-profile?player={quote(str(uid))}",
                                style={"textDecoration": "none", "flex": 1, "minWidth": 0},
                            ),
                            dmc.Group(
                                [
                                    dcc.Link(
                                        dmc.Badge("Compare", size="xs", variant="light", color="cyan"),
                                        href=f"/player-comparison?player1={quote(str(uid))}",
                                        style={"textDecoration": "none"},
                                    ),
                                    dcc.Link(
                                        dmc.Badge("Similar", size="xs", variant="light", color="lime"),
                                        href=f"/similar-players?player={quote(str(uid))}",
                                        style={"textDecoration": "none"},
                                    ),
                                ],
                                gap=5,
                                wrap="nowrap",
                            ),
                        ],
                        justify="space-between",
                        align="center",
                        wrap="nowrap",
                    ),
                    className="scout-cmd-result",
                    p="xs",
                )
            )
    elif q:
        blocks.append(dmc.Text(f'No players or sections matching "{query}".', size="xs", c="dimmed", p="sm"))

    return blocks


@app.callback(
    Output("url", "href"),
    Input("header-global-search", "value"),
    prevent_initial_call=True,
)
def jump_to_player_profile(selected_name):
    if selected_name and str(selected_name).strip():
        return f"/player-profile?player={quote(str(selected_name).strip())}"
    return dash.no_update


@app.callback(
    Output("header-shortlist-badge", "children"),
    Input("scout-shortlists", "data"),
    Input("url", "pathname"),
)
def update_header_shortlist_badge(shortlist_data, _pathname):
    count = len(shortlist_data) if isinstance(shortlist_data, list) else 0
    return f"Shortlist · {count}"


if __name__ == "__main__":
    app.run(debug=True)
