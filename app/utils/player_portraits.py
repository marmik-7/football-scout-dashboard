import json
from pathlib import Path
from dash import html
import dash_mantine_components as dmc

PORTRAITS_DIR = Path(__file__).resolve().parent.parent / "assets" / "players"
CUTOUTS_DIR = PORTRAITS_DIR / "cutouts"
METADATA_FILE = PORTRAITS_DIR / "metadata.json"
PLACEHOLDER_URL = "/assets/players/placeholder.svg"

_POS_ACCENT_HEX = {
    "DF": "#6EC4DB",
    "MF": "#B8F34A",
    "FW": "#E5A94C",
}

_METADATA_CACHE = None
_AVAILABLE_FILES_CACHE = None
_AVAILABLE_CUTOUTS_CACHE = None


def _load_metadata():
    global _METADATA_CACHE, _AVAILABLE_FILES_CACHE, _AVAILABLE_CUTOUTS_CACHE
    if _METADATA_CACHE is not None and _AVAILABLE_FILES_CACHE is not None:
        return _METADATA_CACHE

    if METADATA_FILE.exists():
        try:
            with open(METADATA_FILE, "r", encoding="utf-8") as f:
                _METADATA_CACHE = json.load(f)
        except Exception:
            _METADATA_CACHE = {}
    else:
        _METADATA_CACHE = {}

    if PORTRAITS_DIR.exists():
        try:
            _AVAILABLE_FILES_CACHE = {p.name for p in PORTRAITS_DIR.iterdir() if p.is_file()}
        except Exception:
            _AVAILABLE_FILES_CACHE = set()
    else:
        _AVAILABLE_FILES_CACHE = set()

    if CUTOUTS_DIR.exists():
        try:
            _AVAILABLE_CUTOUTS_CACHE = {p.name for p in CUTOUTS_DIR.iterdir() if p.is_file()}
        except Exception:
            _AVAILABLE_CUTOUTS_CACHE = set()
    else:
        _AVAILABLE_CUTOUTS_CACHE = set()

    return _METADATA_CACHE


def reload_metadata():
    """Forces cache refresh (used after downloading new images)."""
    global _METADATA_CACHE, _AVAILABLE_FILES_CACHE, _AVAILABLE_CUTOUTS_CACHE
    _METADATA_CACHE = None
    _AVAILABLE_FILES_CACHE = None
    _AVAILABLE_CUTOUTS_CACHE = None
    return _load_metadata()


def _resolve_player_record(player_identifier, metadata):
    """
    Resolves player record from metadata.
    Prioritizes exact identifier (including club suffixes).
    Never silently assigns a portrait if club disambiguation conflicts exist.
    """
    if not player_identifier:
        return None

    clean_id = str(player_identifier).strip()

    # 1. Exact match (including full name with club disambiguation suffix, e.g. "Nicolás González (Juventus)")
    record = metadata.get(clean_id)
    if record:
        return record

    # 2. Base name match only if no club-specific disambiguation collisions exist in metadata
    if "(" in clean_id:
        base_name = clean_id.split("(")[0].strip()
        # Identity disambiguation guard: if metadata contains club-disambiguated entries
        # for this base name (e.g. "Nicolás González (Juventus)"), never silently assign
        # another club's or unverified portrait to this player.
        has_club_collision = any(
            k != clean_id and k.startswith(f"{base_name} (")
            for k in metadata.keys()
        )
        if not has_club_collision:
            record = metadata.get(base_name)

    return record


def get_player_portrait_url(player_identifier):
    """
    Returns the URL path to a player's cached portrait image,
    or the fallback placeholder if not available.
    """
    if not player_identifier:
        return PLACEHOLDER_URL

    metadata = _load_metadata()
    record = _resolve_player_record(player_identifier, metadata)

    if record and "filename" in record:
        filename = record["filename"]
        if _AVAILABLE_FILES_CACHE is not None and filename in _AVAILABLE_FILES_CACHE:
            return f"/assets/players/{filename}"
        if _AVAILABLE_FILES_CACHE is None and (PORTRAITS_DIR / filename).exists():
            return f"/assets/players/{filename}"

    return PLACEHOLDER_URL


def get_player_image_metadata(player_identifier):
    """
    Returns the metadata dictionary (source, license, attribution, etc.)
    for a player, or None if not found.
    """
    if not player_identifier:
        return None

    metadata = _load_metadata()
    return _resolve_player_record(player_identifier, metadata)


def get_player_initials(player_identifier):
    """Returns 1-2 uppercase initials from a player's display name (ignoring club suffixes)."""
    if not player_identifier:
        return "?"
    base = str(player_identifier).split("(")[0].strip()
    parts = [p for p in base.replace("-", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return f"{parts[0][0]}{parts[-1][0]}".upper()


def get_portrait_filename(player_identifier):
    """Returns verified local portrait filename if available and unambiguous, else None."""
    if not player_identifier:
        return None
    metadata = _load_metadata()
    record = _resolve_player_record(player_identifier, metadata)
    if record and "filename" in record:
        filename = record["filename"]
        if _AVAILABLE_FILES_CACHE is not None and filename in _AVAILABLE_FILES_CACHE:
            return filename
        if _AVAILABLE_FILES_CACHE is None and (PORTRAITS_DIR / filename).exists():
            return filename
    return None


def get_player_cutout_url(player_identifier):
    """Returns the URL path to a transparent RGBA cutout if generated, else None."""
    if not player_identifier:
        return None
    metadata = _load_metadata()
    record = _resolve_player_record(player_identifier, metadata)
    if record and record.get("cutout"):
        cutout_name = record["cutout"]
        if _AVAILABLE_CUTOUTS_CACHE is not None and cutout_name in _AVAILABLE_CUTOUTS_CACHE:
            return f"/assets/players/cutouts/{cutout_name}"
        if _AVAILABLE_CUTOUTS_CACHE is None and (CUTOUTS_DIR / cutout_name).exists():
            return f"/assets/players/cutouts/{cutout_name}"
    return None


def _club_monogram(club_name):
    if not club_name:
        return "FC"
    words = [w for w in str(club_name).split(",")[0].strip().split() if w]
    if not words:
        return "FC"
    if len(words) == 1:
        return words[0][:3].upper()
    return "".join(w[0] for w in words[:3]).upper()


def render_hero_stage(
    player_identifier,
    pos=None,
    club=None,
    width=216,
    height=260,
):
    """
    Renders a borderless broadcast-style Hero Portrait Stage:
    - Layered positional radial wash + subtle circular crest/tactical watermark behind the player.
    - Serves transparent RGBA cutout when available, or focal-centered photo with edge-dissolving mask.
    - Falls back to an oversized editorial monogram when no verified photo exists.
    """
    pos_key = str(pos).upper() if pos else None
    pos_accent = _POS_ACCENT_HEX.get(pos_key, "#B8F34A")
    cutout_url = get_player_cutout_url(player_identifier)
    photo_url = get_player_portrait_url(player_identifier)
    meta = get_player_image_metadata(player_identifier) or {}
    club_tag = _club_monogram(club)

    title_tooltip = str(player_identifier) if player_identifier else "Player Portrait"
    if meta.get("attribution"):
        title_tooltip = f"{player_identifier} (Photo: {meta.get('attribution')} • {meta.get('license', 'CC')})"

    watermark = html.Div(
        [
            html.Div(className="tl-hero-stage__ring"),
            html.Span(club_tag, className="tl-hero-stage__crest-text"),
        ],
        className="tl-hero-stage__watermark",
        **{"aria-hidden": "true"},
    )

    if cutout_url:
        subject = dmc.Image(
            src=cutout_url,
            fallbackSrc=photo_url,
            alt=str(player_identifier),
            className="tl-hero-stage__cutout",
            attributes={"title": title_tooltip, "loading": "eager", "decoding": "async"},
        )
    elif photo_url != PLACEHOLDER_URL:
        if "focal_x" in meta and "focal_y" in meta:
            obj_pos = f"{int(meta['focal_x'])}% {int(meta['focal_y'])}%"
        elif meta.get("width", 0) > meta.get("height", 0):
            obj_pos = "center 24%"
        else:
            obj_pos = "center 16%"

        subject = dmc.Image(
            src=photo_url,
            fallbackSrc=PLACEHOLDER_URL,
            alt=str(player_identifier),
            className="tl-hero-stage__photo",
            fit="cover",
            style={"objectPosition": obj_pos},
            attributes={"title": title_tooltip, "loading": "eager", "decoding": "async"},
        )
    else:
        initials = get_player_initials(player_identifier)
        subject = html.Div(
            [
                html.Span(
                    initials,
                    className="tl-hero-stage__mono-initials",
                    style={"color": "var(--tl-text-primary)"},
                ),
                *(
                    [html.Span(pos_key, className="tl-hero-stage__mono-pos", style={"color": pos_accent})]
                    if pos_key in _POS_ACCENT_HEX
                    else []
                ),
            ],
            className="tl-hero-stage__mono",
            title=f"{player_identifier} · Profile monogram",
        )

    return html.Div(
        [watermark, subject],
        className="tl-hero-stage",
        style={"width": f"{int(width)}px", "height": f"{int(height)}px"},
    )


def render_player_portrait(player_identifier, size=36, radius=6, style=None, width=None, height=None, aspect=None):
    """
    Renders a player portrait component with consistent dimensions, focal-aware object-fit cropping,
    and safe client-side fallback handling.
    Supports square sizing by default or vertical 4:5 portrait framing via aspect="4:5"
    or explicit width/height arguments.
    """
    url = get_player_portrait_url(player_identifier)
    meta = get_player_image_metadata(player_identifier)

    title_tooltip = str(player_identifier) if player_identifier else "Player Portrait"
    if meta and meta.get("attribution"):
        title_tooltip = f"{player_identifier} (Photo: {meta.get('attribution')} • {meta.get('license', 'CC')})"

    w_px = int(width) if width is not None else int(size)
    if height is not None:
        h_px = int(height)
    elif aspect == "4:5":
        h_px = round(w_px * 1.25)
    else:
        h_px = int(size)

    is_vertical = h_px > w_px
    is_hero = max(w_px, h_px) >= 80
    if is_vertical and meta and "focal_x" in meta and "focal_y" in meta:
        obj_pos = f"{int(meta['focal_x'])}% {int(meta['focal_y'])}%"
    elif is_vertical and meta and meta.get("width", 0) > meta.get("height", 0):
        obj_pos = "center 24%"
    else:
        obj_pos = "center 15%" if is_vertical else "center 20%"

    base_style = {
        "width": f"{w_px}px",
        "height": f"{h_px}px",
        "minWidth": f"{w_px}px",
        "minHeight": f"{h_px}px",
        "borderRadius": f"{radius}px",
        "objectFit": "cover",
        "objectPosition": obj_pos,
        "backgroundColor": "var(--scout-surface-secondary, #202720)",
        "border": "1px solid var(--scout-border, #303830)",
        "display": "block",
    }
    if style:
        base_style.update(style)

    return dmc.Image(
        src=url,
        fallbackSrc=PLACEHOLDER_URL,
        alt=str(player_identifier) if player_identifier else "Player Portrait",
        className="scout-portrait-hero" if is_hero else "scout-portrait",
        w=w_px,
        h=h_px,
        radius=radius,
        fit="cover",
        attributes={"title": title_tooltip, "loading": "lazy", "decoding": "async"},
        style=base_style,
    )


def render_player_visual(
    player_identifier,
    pos=None,
    ring_color=None,
    size=36,
    radius=6,
    width=None,
    height=None,
    aspect="4:5",
    show_vignette=False,
    style=None,
):
    """
    Renders an editorial 4:5 player visual frame:
    - Uses focal-point-cropped Wikimedia portrait with optional chart/position accent border and matte vignette.
    - Renders an identity-aware positional monogram card instead of a generic silhouette when no photo exists.
    """
    w_px = int(width) if width is not None else int(size)
    if height is not None:
        h_px = int(height)
    elif aspect == "4:5":
        h_px = round(w_px * 1.25)
    else:
        h_px = int(size)

    pos_key = str(pos).upper() if pos else None
    pos_accent = _POS_ACCENT_HEX.get(pos_key, "#969D94")
    border_col = ring_color or "var(--tl-border, #303830)"
    border_w = "2px" if ring_color else "1px"

    url = get_player_portrait_url(player_identifier)
    if url == PLACEHOLDER_URL:
        initials = get_player_initials(player_identifier)
        is_hero = max(w_px, h_px) >= 100
        font_sz = max(11, int(round(w_px * (0.34 if len(initials) <= 2 else 0.28))))
        mono_style = {
            "width": f"{w_px}px",
            "height": f"{h_px}px",
            "minWidth": f"{w_px}px",
            "minHeight": f"{h_px}px",
            "borderRadius": f"{radius}px",
            "border": f"{border_w} solid {border_col}",
            "borderTop": f"2px solid {ring_color or pos_accent}",
            "--tl-mono-accent": ring_color or pos_accent,
        }
        if style:
            mono_style.update(style)

        children = [
            html.Span(
                initials,
                className="tl-portrait-monogram__initials",
                style={
                    "fontSize": f"{font_sz}px",
                    "fontFamily": '"Instrument Serif", Georgia, serif' if is_hero else '"Inter", sans-serif',
                    "fontWeight": 400 if is_hero else 700,
                },
            )
        ]
        if w_px >= 46 and pos_key in _POS_ACCENT_HEX:
            children.append(
                html.Span(
                    pos_key,
                    className="tl-portrait-monogram__pos",
                    style={"color": pos_accent},
                )
            )
        return html.Div(
            children,
            className="tl-portrait-monogram",
            style=mono_style,
            title=f"{player_identifier} · Profile monogram",
        )

    img = render_player_portrait(
        player_identifier,
        size=size,
        radius=max(0, radius - 1),
        width=w_px,
        height=h_px,
        aspect=aspect,
        style={"border": "none", "borderRadius": "0", "width": "100%", "height": "100%", "minWidth": 0, "minHeight": 0},
    )

    frame_style = {
        "width": f"{w_px}px",
        "height": f"{h_px}px",
        "minWidth": f"{w_px}px",
        "minHeight": f"{h_px}px",
        "borderRadius": f"{radius}px",
        "border": f"{border_w} solid {border_col}",
    }
    if style:
        frame_style.update(style)

    frame_children = [img]
    if show_vignette:
        frame_children.append(html.Div(className="tl-portrait-vignette"))

    return html.Div(frame_children, className="tl-portrait-frame", style=frame_style)
