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
from app.utils.player_portraits import get_portrait_filename, get_player_initials, get_player_image_metadata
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
        <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap" rel="stylesheet">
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
_PLAYER_RECORDS = []
for _r in (
    _cmd_df[["Player", "Player_Unique", "Squad", "Pos", "SubRole"]]
    .dropna(subset=["Player"])
    .to_dict("records")
):
    _uid = str(_r["Player_Unique"])
    _fname = get_portrait_filename(_uid)
    _meta = get_player_image_metadata(_uid) if _fname else None
    _rec = {
        "u": _uid,
        "p": str(_r["Player"]),
        "s": str(_r.get("Squad", "")),
        "pos": str(_r.get("Pos", "")),
        "r": str(_r.get("SubRole", "")),
        "i": get_player_initials(_uid),
    }
    if _fname:
        _rec["f"] = _fname
        if _meta and "focal_x" in _meta and "focal_y" in _meta:
            _rec["fp"] = f"{int(_meta['focal_x'])}% {int(_meta['focal_y'])}%"
    _PLAYER_RECORDS.append(_rec)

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
            id="cmd-palette-index",
            storage_type="memory",
            data={
                "routes": [
                    {"l": item["label"], "path": item["path"], "icon": item["icon"]}
                    for item in NAV_ITEMS
                ],
                "players": _PLAYER_RECORDS,
            },
        ),
        dcc.Store(
            id="sidebar-collapsed-store",
            storage_type="local",
            data=False,
        ),
        dcc.Store(
            id="scout-compare-queue",
            storage_type="local",
            data=[],
        ),
        html.Button(
            id="tl-compare-signal-btn",
            type="button",
            n_clicks=0,
            style={"display": "none"},
        ),
        html.Div(id="scout-compare-dock", className="tl-compare-dock-wrap"),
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
                dmc.Group(
                    [
                        dmc.Group(
                            [dmc.Kbd("↑↓", size="xs"), dmc.Text("Navigate", size="11px", c="var(--tl-text-muted)")],
                            gap=5,
                            align="center",
                        ),
                        dmc.Group(
                            [dmc.Kbd("Enter", size="xs"), dmc.Text("Open profile", size="11px", c="var(--tl-text-muted)")],
                            gap=5,
                            align="center",
                        ),
                        dmc.Group(
                            [dmc.Kbd("Esc", size="xs"), dmc.Text("Close", size="11px", c="var(--tl-text-muted)")],
                            gap=5,
                            align="center",
                        ),
                    ],
                    gap="md",
                    mt="xs",
                    pt="xs",
                    className="tl-cmd-footer",
                ),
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
                                        html.Span(id="mobile-burger-icon", className="scout-svg-icon scout-svg-icon--menu"),
                                        id="mobile-burger",
                                        n_clicks=0,
                                        variant="subtle",
                                        color="gray",
                                        size="md",
                                        hiddenFrom="sm",
                                        attributes={"title": "Open navigation menu", "aria-label": "Toggle navigation"},
                                    ),
                                    dmc.ActionIcon(
                                        html.Span(className="scout-svg-icon scout-svg-icon--rail"),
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
                                        placeholder="Search player, club, or role...",
                                        data=[],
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
                                            dmc.Text("Command", size="12px", fw=500, visibleFrom="sm"),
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


app.clientside_callback(
    """
    function(burgerClicks, desktopClicks, cmdRailClicks, pathname, isCollapsed, navbar) {
        var ctx = window.dash_clientside.callback_context;
        var trig = (ctx && ctx.triggered_id) || (ctx && ctx.triggered && ctx.triggered.length ? ctx.triggered[0].prop_id.split(".")[0] : "");
        var nextNav = Object.assign({width: 240, breakpoint: "sm", collapsed: {mobile: true}}, navbar || {});
        var curCollapsed = Object.assign({mobile: true}, nextNav.collapsed || {});
        var mobHidden = curCollapsed.mobile !== undefined ? Boolean(curCollapsed.mobile) : true;
        var collapsedBool = Boolean(isCollapsed);

        if (trig === "mobile-burger") {
            mobHidden = !mobHidden;
            nextNav.collapsed = {mobile: mobHidden};
        } else if (trig === "url") {
            mobHidden = true;
            nextNav.collapsed = {mobile: true};
        } else if (trig === "desktop-rail-toggle" || trig === "cmd-action-rail") {
            collapsedBool = !collapsedBool;
            nextNav.width = collapsedBool ? 64 : 240;
        }

        return [
            nextNav,
            collapsedBool ? "scout-shell--rail-collapsed" : "",
            mobHidden ? "scout-svg-icon scout-svg-icon--menu" : "scout-svg-icon scout-svg-icon--close",
            collapsedBool
        ];
    }
    """,
    Output("app-shell", "navbar"),
    Output("app-shell", "className"),
    Output("mobile-burger-icon", "className"),
    Output("sidebar-collapsed-store", "data"),
    Input("mobile-burger", "n_clicks"),
    Input("desktop-rail-toggle", "n_clicks"),
    Input("cmd-action-rail", "n_clicks"),
    Input("url", "pathname"),
    State("sidebar-collapsed-store", "data"),
    State("app-shell", "navbar"),
    prevent_initial_call=True,
)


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


app.clientside_callback(
    """
    function(triggerClicks, urlHref, railClicks, isOpened) {
        var ctx = window.dash_clientside.callback_context;
        var trig = (ctx && ctx.triggered_id) || (ctx && ctx.triggered && ctx.triggered.length ? ctx.triggered[0].prop_id.split(".")[0] : "");
        if (trig === "header-cmd-trigger") {
            return !Boolean(isOpened);
        }
        if (trig === "url" || trig === "cmd-action-rail") {
            return false;
        }
        return Boolean(isOpened);
    }
    """,
    Output("cmd-palette-modal", "opened"),
    Input("header-cmd-trigger", "n_clicks"),
    Input("url", "href"),
    Input("cmd-action-rail", "n_clicks"),
    State("cmd-palette-modal", "opened"),
    prevent_initial_call=True,
)


app.clientside_callback(
    """
    function(query, indexData) {
        var data = indexData || {routes: [], players: []};
        var routes = data.routes || [];
        var players = data.players || [];
        var q = String(query || "").trim().toLowerCase();
        var blocks = [];

        function el(tag, props, children) {
            return {
                namespace: "dash_html_components",
                type: tag,
                props: Object.assign({}, props || {}, children !== undefined ? {children: children} : {})
            };
        }
        function link(href, className, children, style) {
            return {
                namespace: "dash_core_components",
                type: "Link",
                props: {href: href, className: className || "", style: style || {textDecoration: "none"}, children: children}
            };
        }

        var matchedRoutes = routes.filter(function(item) {
            return !q || item.l.toLowerCase().indexOf(q) !== -1 || item.path.toLowerCase().indexOf(q) !== -1;
        }).slice(0, 5);

        if (matchedRoutes.length) {
            blocks.push(el("Div", {className: "scout-section-kicker scout-cmd-kicker"}, "SECTIONS"));
            matchedRoutes.forEach(function(item) {
                blocks.push(
                    link(
                        item.path,
                        "scout-cmd-result scout-cmd-nav-link scout-cmd-route-row",
                        [
                            el("Span", {className: "scout-cmd-route-left"}, [
                                el("Span", {className: "scout-svg-icon scout-svg-icon--" + item.icon}),
                                el("Span", {className: "scout-cmd-title"}, item.l)
                            ]),
                            el("Span", {className: "scout-cmd-path-pill"}, item.path)
                        ]
                    )
                );
            });
        }

        var matches = [];
        if (q) {
            for (var i = 0; i < players.length && matches.length < 7; i++) {
                var rec = players[i];
                if (
                    rec.p.toLowerCase().indexOf(q) !== -1 ||
                    rec.s.toLowerCase().indexOf(q) !== -1 ||
                    rec.r.toLowerCase().indexOf(q) !== -1
                ) {
                    matches.push(rec);
                }
            }
        } else {
            var defaults = ["Kylian Mbappé", "Florian Wirtz", "Lamine Yamal", "Rodri", "Jude Bellingham", "William Saliba"];
            var byName = {};
            for (var j = 0; j < players.length; j++) {
                if (!byName[players[j].p]) {
                    byName[players[j].p] = players[j];
                }
            }
            defaults.forEach(function(name) {
                if (byName[name]) {
                    matches.push(byName[name]);
                }
            });
        }

        if (matches.length) {
            blocks.push(el("Div", {className: "scout-section-kicker scout-cmd-kicker", style: {marginTop: "10px"}}, "PLAYERS & ACTIONS"));
            matches.forEach(function(rec) {
                var enc = encodeURIComponent(rec.u);
                var thumb = rec.f
                    ? el("Img", {
                        src: "/assets/players/" + rec.f,
                        alt: rec.p,
                        loading: "lazy",
                        decoding: "async",
                        className: "scout-cmd-thumb",
                        style: rec.fp ? {objectPosition: rec.fp} : {}
                    })
                    : el("Span", {className: "scout-cmd-thumb-mono scout-cmd-pos--" + rec.pos}, rec.i || "?");
                blocks.push(
                    el("Div", {className: "scout-cmd-result scout-cmd-player-row"}, [
                        link(
                            "/player-profile?player=" + enc,
                            "scout-cmd-nav-link scout-cmd-player-main",
                            [
                                thumb,
                                el("Span", {className: "scout-cmd-pos scout-cmd-pos--" + rec.pos}, rec.pos),
                                el("Span", {className: "scout-cmd-player-meta"}, [
                                    el("Span", {className: "scout-cmd-title"}, rec.p),
                                    el("Span", {className: "scout-cmd-subtitle"}, rec.s + " · " + rec.r)
                                ])
                            ]
                        ),
                        el("Div", {className: "scout-cmd-actions"}, [
                            link("/player-comparison?player1=" + enc, "scout-cmd-action-pill scout-cmd-action-pill--cyan", "Compare"),
                            link("/similar-players?player=" + enc, "scout-cmd-action-pill scout-cmd-action-pill--lime", "Similar")
                        ])
                    ])
                );
            });
        } else if (q) {
            blocks.push(el("Div", {className: "scout-cmd-empty"}, 'No players or sections matching "' + query + '".'));
        }

        return blocks;
    }
    """,
    Output("cmd-palette-results", "children"),
    Input("cmd-palette-input", "value"),
    State("cmd-palette-index", "data"),
)


app.clientside_callback(
    """
    function(indexData) {
        var players = (indexData && indexData.players) ? indexData.players : [];
        return players.map(function(rec) {
            return {
                label: rec.p + " · " + rec.s + " (" + rec.pos + ")",
                value: rec.u
            };
        });
    }
    """,
    Output("header-global-search", "data"),
    Input("cmd-palette-index", "data"),
)


app.clientside_callback(
    """
    function(selectedName) {
        if (selectedName && String(selectedName).trim()) {
            return ["/player-profile?player=" + encodeURIComponent(String(selectedName).trim()), null];
        }
        return [window.dash_clientside.no_update, window.dash_clientside.no_update];
    }
    """,
    Output("url", "href", allow_duplicate=True),
    Output("header-global-search", "value"),
    Input("header-global-search", "value"),
    prevent_initial_call=True,
)


app.clientside_callback(
    """
    function(shortlistData, _pathname) {
        var count = Array.isArray(shortlistData) ? shortlistData.length : 0;
        return "Shortlist · " + count;
    }
    """,
    Output("header-shortlist-badge", "children"),
    Input("scout-shortlists", "data"),
    Input("url", "pathname"),
)


app.clientside_callback(
    """
    function(_sigClicks, currentQueue) {
        var q = Array.isArray(currentQueue) ? currentQueue.slice() : [];
        var pending = window.__tlCompareAction || null;
        window.__tlCompareAction = null;
        if (!pending || !pending.action) {
            return window.dash_clientside.no_update;
        }
        if (pending.action === "clear") {
            return [];
        }
        if (pending.action === "remove" && pending.player) {
            return q.filter(function(item) { return item !== pending.player; });
        }
        if (pending.action === "toggle" && pending.player) {
            var idx = q.indexOf(pending.player);
            if (idx !== -1) {
                q.splice(idx, 1);
                return q;
            }
            if (q.length >= 4) {
                q.shift();
            }
            q.push(pending.player);
            return q;
        }
        return window.dash_clientside.no_update;
    }
    """,
    Output("scout-compare-queue", "data"),
    Input("tl-compare-signal-btn", "n_clicks"),
    State("scout-compare-queue", "data"),
    prevent_initial_call=True,
)


app.clientside_callback(
    """
    function(queue, pathname, indexData) {
        var q = Array.isArray(queue) ? queue : [];
        if (typeof window.__tlSyncCompareButtons === "function") {
            window.__tlSyncCompareButtons(q);
        }
        if (!q.length || (pathname && pathname.indexOf("/player-comparison") === 0)) {
            return null;
        }
        var players = (indexData && indexData.players) ? indexData.players : [];
        var byId = {};
        for (var i = 0; i < players.length; i++) {
            byId[players[i].u] = players[i];
        }

        function el(tag, props, children) {
            return {
                namespace: "dash_html_components",
                type: tag,
                props: Object.assign({}, props || {}, children !== undefined ? {children: children} : {})
            };
        }
        function link(href, className, children) {
            return {
                namespace: "dash_core_components",
                type: "Link",
                props: {href: href, className: className || "", style: {textDecoration: "none"}, children: children}
            };
        }

        var chips = q.map(function(uid, idx) {
            var rec = byId[uid] || {p: uid, pos: "MF", i: "?"};
            var thumb = rec.f
                ? el("Img", {
                    src: "/assets/players/" + rec.f,
                    alt: rec.p,
                    className: "tl-dock-thumb",
                    style: rec.fp ? {objectPosition: rec.fp} : {}
                })
                : el("Span", {className: "tl-dock-mono scout-cmd-pos--" + rec.pos}, rec.i || "?");
            return el("Div", {className: "tl-dock-chip"}, [
                thumb,
                el("Span", {className: "tl-dock-chip-name"}, rec.p),
                el("Button", {
                    type: "button",
                    className: "tl-dock-chip-remove",
                    "data-compare-remove": uid,
                    title: "Remove " + rec.p
                }, "×")
            ]);
        });

        var canCompare = q.length >= 2;
        var compareHref = "/player-comparison?players=" + q.map(encodeURIComponent).join("|");
        var actionEl = canCompare
            ? link(compareHref, "tl-dock-cta", "Compare (" + q.length + ") →")
            : el("Span", {className: "tl-dock-hint"}, "Pick " + (2 - q.length) + " more to compare");

        return el("Div", {className: "tl-compare-dock"}, [
            el("Div", {className: "tl-dock-left"}, [
                el("Span", {className: "tl-dock-kicker"}, "COMPARE QUEUE · " + q.length + "/4"),
                el("Div", {className: "tl-dock-chips"}, chips)
            ]),
            el("Div", {className: "tl-dock-actions"}, [
                actionEl,
                el("Button", {
                    type: "button",
                    className: "tl-dock-clear",
                    "data-compare-clear": "1"
                }, "Clear")
            ])
        ]);
    }
    """,
    Output("scout-compare-dock", "children"),
    Input("scout-compare-queue", "data"),
    Input("url", "pathname"),
    State("cmd-palette-index", "data"),
)


if __name__ == "__main__":
    app.run(debug=True)
