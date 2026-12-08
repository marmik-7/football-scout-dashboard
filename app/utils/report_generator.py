"""
TOUCHLINE — Editorial PDF Scouting & Comparison Report Generator.

Generates clean, print-ready multi-page A4 PDF reports using PyMuPDF (Story +
DocumentWriter) and Matplotlib (Agg backend) directly from verified dataset
columns and existing analytical helpers.
"""

from __future__ import annotations

import datetime as _dt
import html as _html
import io
import math
import os
import tempfile
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pymupdf
from PIL import Image, ImageDraw, ImageFont

from app.utils.data_loader import (
    clean_competition_name,
    get_cluster_profile,
    get_player_by_name,
    get_position_averages,
    load_data,
)
from app.utils.player_analysis import get_player_strengths_and_weaknesses
from app.utils.player_portraits import PORTRAITS_DIR, get_player_portrait_url, get_player_image_metadata
from app.utils.similarity import find_similar_players, summarize_match_pair
from app.utils.styling import ATTRIBUTE_COLUMNS, POSITION_NAMES


# ---------------------------------------------------------------------------
# Helpers: safe formatting, zero-vs-missing guards, portrait preparation
# ---------------------------------------------------------------------------

def _is_missing(val: Any) -> bool:
    if val is None:
        return True
    try:
        return bool(pd.isna(val))
    except Exception:
        return False


def _safe_float(row: pd.Series, col: str, default: float | None = None) -> float | None:
    if row is None or col not in row.index:
        return default
    val = row.get(col)
    if _is_missing(val):
        return default
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


def _fmt_num(val: float | None, fmt: str = "{:.2f}", fallback: str = "N/A") -> str:
    if val is None or _is_missing(val):
        return fallback
    try:
        return fmt.format(float(val))
    except Exception:
        return fallback


def _fmt_pct(val: float | None) -> str:
    if val is None or _is_missing(val):
        return "—"
    n = int(round(float(val)))
    if 11 <= (n % 100) <= 13:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def _tier_badge_style(pct: float | None) -> tuple[str, str, str]:
    """Returns (label, bg_hex, fg_hex) for print-friendly editorial tier pill."""
    if pct is None or _is_missing(pct):
        return ("N/A", "#F1F3F1", "#5C635E")
    p = float(pct)
    if p >= 90:
        return ("Elite", "#E9F7D2", "#3A6305")
    if p >= 75:
        return ("Strong", "#E2F5EB", "#136C46")
    if p >= 50:
        return ("Average", "#F0F2F0", "#4A524D")
    if p >= 25:
        return ("Below Avg", "#FDF3DF", "#8C5E08")
    return ("Low", "#FCE8E8", "#9B2C2C")


def _esc(text: Any) -> str:
    return _html.escape("" if text is None else str(text), quote=True)


def _clean_nat(nat: Any) -> str:
    if _is_missing(nat):
        return "N/A"
    s = str(nat).strip()
    parts = s.split()
    return parts[-1] if len(parts) > 1 and parts[-1].isupper() else s


def _make_portrait_png(player_row: pd.Series, out_path: str) -> None:
    """
    Creates a crisp 4:5 (240x300) PNG portrait at out_path.
    Uses local cached portrait if available, otherwise renders an editorial monogram card.
    """
    target_w, target_h = 240, 300
    unique_id = str(player_row.get("Player_Unique", player_row.get("Player", "")))
    url = get_player_portrait_url(unique_id)
    meta = get_player_image_metadata(unique_id) or {}

    loaded_img = None
    if url and url.startswith("/assets/players/") and not url.endswith(".svg"):
        fname = url.split("/assets/players/")[-1]
        fpath = os.path.join(PORTRAITS_DIR, fname)
        if os.path.exists(fpath):
            try:
                loaded_img = Image.open(fpath).convert("RGBA")
            except Exception:
                loaded_img = None

    canvas = Image.new("RGB", (target_w, target_h), (242, 245, 240))
    if loaded_img is not None:
        # Focal-aware fit-cover crop to 4:5 keeping head/shoulders centered
        iw, ih = loaded_img.size
        scale = max(target_w / iw, target_h / ih)
        nw, nh = int(round(iw * scale)), int(round(ih * scale))
        resized = loaded_img.resize((nw, nh), Image.Resampling.LANCZOS)
        fx = float(meta.get("focal_x", 50)) / 100.0
        fy = float(meta.get("focal_y", 20)) / 100.0
        left = max(0, min(nw - target_w, int((nw - target_w) * fx)))
        top = max(0, min(nh - target_h, int((nh - target_h) * fy)))
        cropped = resized.crop((left, top, left + target_w, top + target_h))
        if cropped.mode == "RGBA":
            bg = Image.new("RGB", (target_w, target_h), (242, 245, 240))
            bg.paste(cropped, (0, 0), cropped)
            canvas = bg
        else:
            canvas = cropped.convert("RGB")
    else:
        draw = ImageDraw.Draw(canvas)
        # Subtle editorial frame + monogram initials
        draw.rectangle([0, 0, target_w - 1, target_h - 1], fill=(235, 239, 233), outline=(208, 215, 206), width=2)
        draw.rectangle([0, target_h - 10, target_w, target_h], fill=(132, 204, 22))
        name = str(player_row.get("Player", "PL")).strip()
        initials = "".join([w[0].upper() for w in name.split()[:2] if w]) or "TL"
        font = ImageFont.load_default()
        try:
            font = ImageFont.truetype("arialbd.ttf", 64)
        except Exception:
            pass
        bbox = draw.textbbox((0, 0), initials, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((target_w - tw) / 2, (target_h - th) / 2 - 10), initials, fill=(45, 56, 48), font=font)

    canvas.save(out_path, format="PNG", optimize=True)


# ---------------------------------------------------------------------------
# Matplotlib High-DPI Chart Renderers (Print-Friendly Light Editorial Canvas)
# ---------------------------------------------------------------------------

def _render_pizza_png(player_row: pd.Series, out_path: str) -> None:
    """Renders the exact 12-wedge TOUCHLINE percentile pizza chart on a light print canvas."""
    domains = [
        ("Attacking", "#D96B4F", [
            ("Goals / 90", "Gls_per90_pct"),
            ("NP xG / 90", "npxG_per90_pct"),
            ("Shot Quality", "npxG/Sh_pct"),
            ("Finishing\n(G-xG)", "G-xG_pct"),
        ]),
        ("Creation", "#159970", [
            ("xAssists / 90", "xA_per90_pct"),
            ("Key Passes\n/ 90", "KP_per90_pct"),
            ("Prog Passes\n/ 90", "PrgP_per90_pct"),
            ("Prog Carries\n/ 90", "PrgC_per90_pct"),
        ]),
        ("Defending (pAdj)", "#5A8A14", [
            ("pAdj Tackles\n/ 90", "Tkl_pAdj_per90_pct"),
            ("pAdj Int.\n/ 90", "Int_pAdj_per90_pct"),
            ("pAdj Clear.\n/ 90", "Clr_pAdj_per90_pct"),
            ("Aerial Win %", "Won%_pct"),
        ]),
    ]

    labels, values, colors = [], [], []
    for _, col_hex, metrics in domains:
        for lbl, pct_col in metrics:
            v = _safe_float(player_row, pct_col, 0.0)
            labels.append(lbl)
            values.append(max(0.0, min(100.0, v if v is not None else 0.0)))
            colors.append(col_hex)

    n = len(labels)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False)
    width = (2 * np.pi / n) * 0.86

    fig = plt.figure(figsize=(4.4, 4.4), dpi=170, facecolor="#FFFFFF")
    ax = fig.add_subplot(111, polar=True, facecolor="#FAFBFA")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)

    # Background rings
    ax.set_ylim(-18, 108)
    ax.set_yticks([25, 50, 75, 100])
    ax.set_yticklabels(["25", "50", "75", "100"], fontsize=6.5, color="#7A827C")
    ax.yaxis.grid(True, color="#E2E6E1", linestyle="--", linewidth=0.6)
    ax.xaxis.grid(False)
    ax.spines["polar"].set_color("#D5DBD3")
    ax.spines["polar"].set_linewidth(0.8)

    # Full-height subtle slice guides
    ax.bar(angles, [100] * n, width=width, bottom=0, color="#F3F5F2", edgecolor="#E6EAE4", linewidth=0.6, zorder=1)
    # Percentile wedges
    bars = ax.bar(angles, values, width=width, bottom=0, color=colors, alpha=0.88, edgecolor="#FFFFFF", linewidth=1.2, zorder=3)

    # Center editorial hub with mean percentile
    hub = plt.Circle((0, 0), 18, transform=ax.transData._b, color="#141814", zorder=4)
    ax.add_artist(hub)
    mean_pct = float(np.mean(values)) if values else 50.0
    ax.text(0, -18, f"{mean_pct:.0f}", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#B8F34A", zorder=5)

    ax.set_xticks(angles)
    ax.set_xticklabels(labels, fontsize=7.0, fontweight="normal", color="#1E2420")
    ax.tick_params(axis="x", pad=8)

    # Value callouts near outer tip of each wedge
    for bar, val in zip(bars, values):
        ang = bar.get_x() + bar.get_width() / 2.0
        r_pos = max(val - 12, 16) if val >= 28 else val + 10
        txt_col = "#FFFFFF" if val >= 28 else "#2B332E"
        ax.text(ang, r_pos, f"{int(round(val))}", ha="center", va="center", fontsize=6.5, fontweight="bold", color=txt_col, zorder=5)

    # Compact legend at bottom
    from matplotlib.patches import Patch
    legend_handles = [
        Patch(facecolor="#D96B4F", label="Attacking"),
        Patch(facecolor="#159970", label="Creation"),
        Patch(facecolor="#5A8A14", label="Defending (pAdj)"),
    ]
    ax.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.09),
        ncol=3,
        frameon=False,
        fontsize=6.8,
        handlelength=1.0,
        columnspacing=1.0,
    )
    plt.subplots_adjust(top=0.88, bottom=0.14, left=0.12, right=0.88)
    fig.savefig(out_path, dpi=170, facecolor="#FFFFFF")
    plt.close(fig)


def _render_radar_png(
    players: list[pd.Series],
    out_path: str,
    pos_avg: dict[str, float] | None = None,
) -> None:
    """Renders 7D Attribute Radar for 1 player (+pos avg) or 2 players head-to-head."""
    cats = list(ATTRIBUTE_COLUMNS.keys())
    cols = [ATTRIBUTE_COLUMNS[c] for c in cats]
    n = len(cats)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles_closed = angles + [angles[0]]

    fig = plt.figure(figsize=(4.4, 4.4), dpi=170, facecolor="#FFFFFF")
    ax = fig.add_subplot(111, polar=True, facecolor="#FAFBFA")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)

    ax.set_ylim(0, 100)
    ax.set_yticks([25, 50, 75, 100])
    ax.set_yticklabels(["25", "50", "75", "100"], fontsize=6.5, color="#7A827C")
    ax.yaxis.grid(True, color="#E2E6E1", linestyle="--", linewidth=0.6)
    ax.xaxis.grid(True, color="#E2E6E1", linewidth=0.6)
    ax.spines["polar"].set_color("#D5DBD3")
    ax.spines["polar"].set_linewidth(0.8)

    palette = [("#5A8A14", "#84CC16"), ("#0284C7", "#38BDF8")]
    for idx, p_row in enumerate(players[:2]):
        vals = [_safe_float(p_row, c, 50.0) or 50.0 for c in cols]
        vals_closed = vals + [vals[0]]
        line_c, fill_c = palette[idx % len(palette)]
        ax.plot(angles_closed, vals_closed, color=line_c, linewidth=2.0, label=str(p_row.get("Player", f"Player {idx+1}")), zorder=4)
        ax.fill(angles_closed, vals_closed, color=fill_c, alpha=0.18 if idx == 0 else 0.14, zorder=3)
        ax.scatter(angles, vals, color=line_c, s=18, zorder=5)

    if pos_avg and len(players) == 1:
        avg_vals = [float(pos_avg.get(c, 50.0)) for c in cols]
        avg_closed = avg_vals + [avg_vals[0]]
        ax.plot(angles_closed, avg_closed, color="#6B7280", linewidth=1.2, linestyle="--", label="Pos. Average", zorder=2)

    ax.set_xticks(angles)
    ax.set_xticklabels(cats, fontsize=7.5, fontweight="normal", color="#1E2420")
    ax.tick_params(axis="x", pad=8)

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.09),
        ncol=2,
        frameon=False,
        fontsize=7.0,
        handlelength=1.4,
    )
    plt.subplots_adjust(top=0.88, bottom=0.14, left=0.12, right=0.88)
    fig.savefig(out_path, dpi=170, facecolor="#FFFFFF")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Performance Category Definitions (Shared by Scouting & Comparison Reports)
# ---------------------------------------------------------------------------

def _get_performance_categories() -> list[dict[str, Any]]:
    return [
        {
            "title": "1. Scoring",
            "metrics": [
                ("Goals / 90", "Gls_per90", "Gls_per90_pct", "{:.2f}", None),
                ("NP xG / 90", "npxG_per90", "npxG_per90_pct", "{:.2f}", None),
                ("Shots / 90", "Sh_per90", "Sh_per90_pct", "{:.2f}", None),
                ("Shot Quality (npxG/Sh)", "npxG/Sh", "npxG/Sh_pct", "{:.2f}", "no_shots"),
            ],
        },
        {
            "title": "2. Chance Creation",
            "metrics": [
                ("xAssists / 90", "xA_per90", "xA_per90_pct", "{:.2f}", None),
                ("Key Passes / 90", "KP_per90", "KP_per90_pct", "{:.2f}", None),
                ("Shot-Creating Actions / 90", "SCA_per90", "SCA_per90_pct", "{:.2f}", None),
                ("Assists / 90", "Ast_per90", "Ast_per90_pct", "{:.2f}", None),
            ],
        },
        {
            "title": "3. Possession",
            "metrics": [
                ("Pass Completion %", "Cmp%", "Cmp%_pct", "{:.1f}%", None),
                ("Touches / 90", "Touches_per90", "Touches_per90_pct", "{:.1f}", None),
                ("Succ. Take-Ons / 90", "Succ_per90", "Succ_per90_pct", "{:.2f}", None),
                ("Take-On Success %", "Succ%", "Succ%_pct", "{:.1f}%", None),
            ],
        },
        {
            "title": "4. Progression",
            "metrics": [
                ("Prog. Passes / 90", "PrgP_per90", "PrgP_per90_pct", "{:.2f}", None),
                ("Prog. Carries / 90", "PrgC_per90", "PrgC_per90_pct", "{:.2f}", None),
                ("Passes into Penalty Area / 90", "PPA_per90", "PPA_per90_pct", "{:.2f}", None),
            ],
        },
        {
            "title": "5. Defending (pAdj)",
            "metrics": [
                ("pAdj Tackles / 90", "Tkl_pAdj_per90", "Tkl_pAdj_per90_pct", "{:.2f}", None),
                ("pAdj Interceptions / 90", "Int_pAdj_per90", "Int_pAdj_per90_pct", "{:.2f}", None),
                ("pAdj Clearances / 90", "Clr_pAdj_per90", "Clr_pAdj_per90_pct", "{:.2f}", None),
                ("pAdj Blocks / 90", "Blocks_pAdj_per90", "Blocks_pAdj_per90_pct", "{:.2f}", None),
            ],
        },
        {
            "title": "6. Aerial",
            "metrics": [
                ("Aerial Duels Won / 90", "Won_per90", "Won_per90_pct", "{:.2f}", None),
                ("Aerial Win %", "Won%", "Won%_pct", "{:.1f}%", "no_aerials"),
            ],
        },
    ]


def _extract_metric_value(row: pd.Series, raw_col: str, pct_col: str, fmt: str, guard: str | None) -> tuple[str, float | None, float | None]:
    """Returns (formatted_value, raw_float, pct_float) with explicit zero-denominator guards."""
    if guard == "no_shots":
        sh = _safe_float(row, "Sh_per90", 0.0) or 0.0
        if sh <= 0:
            return ("— (0 shots)", None, None)
    elif guard == "no_aerials":
        won = _safe_float(row, "Won_per90", 0.0) or 0.0
        lost = _safe_float(row, "Lost_per90", 0.0) or 0.0
        if won + lost <= 0:
            return ("— (0 duels)", None, None)

    raw_val = _safe_float(row, raw_col)
    pct_val = _safe_float(row, pct_col)
    return (_fmt_num(raw_val, fmt), raw_val, pct_val)


# ---------------------------------------------------------------------------
# Shared PyMuPDF Story -> Multi-page A4 PDF + Header/Footer Stamping
# ---------------------------------------------------------------------------

_BASE_PRINT_CSS = """
body {
    font-family: Helvetica, Arial, sans-serif;
    color: #161A17;
    font-size: 9pt;
    line-height: 1.42;
    margin: 0;
    padding: 0;
}
.brand-bar {
    background-color: #141814;
    border-bottom: 3px solid #B8F34A;
    padding: 9pt 12pt;
    margin-bottom: 10pt;
    border-radius: 4pt;
}
.brand-kicker {
    font-size: 7.5pt;
    font-weight: bold;
    letter-spacing: 1.2pt;
    color: #B8F34A;
    text-transform: uppercase;
}
.doc-title {
    font-family: Times, Georgia, serif;
    font-size: 20pt;
    font-weight: bold;
    color: #F0F2EB;
    margin: 2pt 0 2pt 0;
}
.doc-sub {
    font-size: 8.5pt;
    color: #CDD4C9;
}
.section-h {
    font-size: 8pt;
    font-weight: bold;
    letter-spacing: 0.9pt;
    text-transform: uppercase;
    color: #4D7C0F;
    border-bottom: 1px solid #DCE2DA;
    padding-bottom: 3pt;
    margin: 11pt 0 6pt 0;
}
.card {
    background-color: #F7F9F6;
    border: 1px solid #DCE2DA;
    padding: 8pt 10pt;
    margin-bottom: 8pt;
}
.caveat-box {
    background-color: #FDF7E7;
    border-left: 3px solid #D97706;
    padding: 6pt 9pt;
    font-size: 8.2pt;
    color: #5C4308;
    margin-bottom: 8pt;
}
table.grid {
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 7pt;
}
table.grid th {
    background-color: #EEF2EC;
    color: #2A312C;
    font-size: 7.5pt;
    font-weight: bold;
    text-transform: uppercase;
    letter-spacing: 0.4pt;
    padding: 4pt 6pt;
    border-bottom: 1px solid #CFD6CD;
    text-align: left;
}
table.grid td {
    padding: 3.8pt 6pt;
    border-bottom: 1px solid #E7ECE5;
    font-size: 8.3pt;
    vertical-align: middle;
}
.num {
    text-align: right;
    font-weight: bold;
}
.pill {
    display: inline-block;
    padding: 1.5pt 5pt;
    font-size: 7.2pt;
    font-weight: bold;
    border-radius: 3pt;
}
.muted {
    color: #5C635E;
}
.small {
    font-size: 7.8pt;
}
.page-break {
    page-break-before: always;
}
"""


def _render_html_to_pdf_bytes(html_body: str, archive_dir: str, footer_label: str) -> bytes:
    """Renders HTML + archive assets into A4 PDF bytes with consistent page footers."""
    full_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{_BASE_PRINT_CSS}</style></head><body>{html_body}</body></html>"
    archive = pymupdf.Archive(archive_dir)
    story = pymupdf.Story(html=full_html, archive=archive)

    page_rect = pymupdf.paper_rect("a4")
    content_rect = page_rect + (34, 32, -34, -42)  # generous bottom margin for footer

    raw_pdf_path = os.path.join(archive_dir, "_raw_report.pdf")
    writer = pymupdf.DocumentWriter(raw_pdf_path)
    story.write(writer, lambda _rect_num, _filled: (page_rect, content_rect, None))
    writer.close()

    doc = pymupdf.open(raw_pdf_path)
    total_pages = len(doc)
    today_str = _dt.date.today().isoformat()

    for idx, page in enumerate(doc):
        pw = page.rect.width
        ph = page.rect.height
        # Subtle footer rule + text
        y_line = ph - 30
        page.draw_line(pymupdf.Point(34, y_line), pymupdf.Point(pw - 34, y_line), color=(0.82, 0.85, 0.81), width=0.6)
        page.insert_text(
            pymupdf.Point(34, ph - 18),
            f"{footer_label}  |  Generated {today_str}",
            fontsize=7.5,
            fontname="helv",
            color=(0.38, 0.42, 0.39),
        )
        page_label = f"Page {idx + 1} of {total_pages}"
        page.insert_text(
            pymupdf.Point(pw - 34 - len(page_label) * 3.9, ph - 18),
            page_label,
            fontsize=7.5,
            fontname="helv",
            color=(0.38, 0.42, 0.39),
        )

    out_buf = io.BytesIO()
    doc.save(out_buf, deflate=True, garbage=3)
    doc.close()
    return out_buf.getvalue()


# ---------------------------------------------------------------------------
# Public API 1: Player Scouting Report PDF
# ---------------------------------------------------------------------------

def build_player_scouting_report_pdf(player_name: str) -> bytes:
    """Generates a 2-page editorial scouting report PDF for the given player."""
    row = get_player_by_name(player_name)
    if row is None:
        raise ValueError(f"Player not found: {player_name}")

    df = load_data()
    p_name = str(row.get("Player", player_name))
    pos_code = str(row.get("Pos", "MF"))
    pos_full = POSITION_NAMES.get(pos_code, pos_code)
    club = str(row.get("Squad", "N/A"))
    league = clean_competition_name(row.get("Comp", "N/A"))
    nat = _clean_nat(row.get("Nation"))
    age = _fmt_num(_safe_float(row, "Age"), "{:.0f}")
    mp = _fmt_num(_safe_float(row, "MP"), "{:.0f}")
    mins = _fmt_num(_safe_float(row, "Min"), "{:,.0f}")
    mins_val = _safe_float(row, "Min", 0.0) or 0.0
    n90s = f"{mins_val / 90.0:.1f}" if mins_val > 0 else "0.0"
    cluster_id = int(_safe_float(row, "PlayingStyle_Cluster", _safe_float(row, "Cluster", 0)) or 0)
    cluster_info = get_cluster_profile(pos_code, cluster_id)
    cluster_name = cluster_info.get("name", f"Profile {cluster_id}")

    strengths, weaknesses = get_player_strengths_and_weaknesses(row)
    pos_avg = get_position_averages(pos_code)

    similar_df = find_similar_players(
        str(row.get("Player_Unique", p_name)),
        position_filter=pos_code,
        top_n=3,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        portrait_file = "portrait.png"
        pizza_file = "pizza.png"
        radar_file = "radar.png"
        _make_portrait_png(row, os.path.join(tmpdir, portrait_file))
        _render_pizza_png(row, os.path.join(tmpdir, pizza_file))
        _render_radar_png([row], os.path.join(tmpdir, radar_file), pos_avg=pos_avg)

        # Sample-size caveat
        sample_caveat_html = ""
        if mins_val < 900:
            sample_caveat_html = (
                f"<div class='caveat-box'><strong>Sample Size Note:</strong> { _esc(p_name) } has played "
                f"{_esc(mins)} minutes ({_esc(n90s)} 90s), which is below the 900-minute stability threshold. "
                f"Per-90 rates and positional percentiles may carry higher variance.</div>"
            )

        # Strengths & Weaknesses bullets
        str_items = "".join(
            f"<li><strong>{_esc(s['attribute'])}</strong> ({int(round(float(s['score'])))}th pct &mdash; {_esc(s['level'])})</li>"
            for s in strengths[:3]
        ) or "<li>Balanced profile with no extreme 7D outliers above positional peers.</li>"
        wk_items = "".join(
            f"<li><strong>{_esc(w['attribute'])}</strong> ({int(round(float(w['score'])))}th pct &mdash; {_esc(w['level'])})</li>"
            for w in weaknesses[:3]
        ) or "<li>No major positional deficits recorded across core 7D dimensions.</li>"

        # 6-category tables grouped cleanly on Page 2 (2-column grid of category cards)
        cats = _get_performance_categories()
        cat_tables_html = []
        for cat in cats:
            rows_html = ""
            for m_label, raw_col, pct_col, fmt, guard in cat["metrics"]:
                val_str, _, pct_val = _extract_metric_value(row, raw_col, pct_col, fmt, guard)
                if pct_val is not None:
                    tier_lbl, bg_hex, fg_hex = _tier_badge_style(pct_val)
                    pct_str = _fmt_pct(pct_val)
                    badge_html = f"<span class='pill' style='background-color:{bg_hex};color:{fg_hex};'>{_esc(pct_str)} ({_esc(tier_lbl)})</span>"
                else:
                    badge_html = "<span class='muted small'>—</span>"
                rows_html += (
                    f"<tr>"
                    f"<td>{_esc(m_label)}</td>"
                    f"<td class='num'>{_esc(val_str)}</td>"
                    f"<td style='text-align:right;'>{badge_html}</td>"
                    f"</tr>"
                )
            cat_tables_html.append(
                f"<table class='grid'>"
                f"<thead><tr><th colspan='3'>{_esc(cat['title'])}</th></tr></thead>"
                f"<tbody>{rows_html}</tbody>"
                f"</table>"
            )

        # Pair the 6 category tables into 3 two-column rows so Page 2 fits cleanly
        paired_cats_html = "<table style='width:100%;border-collapse:collapse;'>"
        for i in range(0, len(cat_tables_html), 2):
            left_tbl = cat_tables_html[i]
            right_tbl = cat_tables_html[i + 1] if i + 1 < len(cat_tables_html) else ""
            paired_cats_html += (
                f"<tr>"
                f"<td style='width:49%;vertical-align:top;padding-right:6pt;'>{left_tbl}</td>"
                f"<td style='width:49%;vertical-align:top;padding-left:6pt;'>{right_tbl}</td>"
                f"</tr>"
            )
        paired_cats_html += "</table>"

        # Top 3 Similar Players table
        sim_rows_html = ""
        if similar_df is not None and not similar_df.empty:
            for _, s_row in similar_df.iterrows():
                s_name = str(s_row.get("Player", "N/A"))
                s_club = str(s_row.get("Squad", "N/A"))
                s_pos = str(s_row.get("Pos", "N/A"))
                s_pct = _fmt_num(_safe_float(s_row, "Similarity_Pct"), "{:.1f}%")
                s_note_raw = summarize_match_pair(row, s_row)
                if isinstance(s_note_raw, tuple):
                    s_note = ". ".join(str(x) for x in s_note_raw if x)
                else:
                    s_note = str(s_note_raw or "")
                sim_rows_html += (
                    f"<tr>"
                    f"<td><strong>{_esc(s_name)}</strong><br><span class='muted small'>{_esc(s_club)} ({_esc(s_pos)})</span></td>"
                    f"<td class='num' style='color:#3A6305;'>{_esc(s_pct)}</td>"
                    f"<td class='small'>{_esc(s_note)}</td>"
                    f"</tr>"
                )
        else:
            sim_rows_html = "<tr><td colspan='3' class='muted'>No same-position statistical matches available.</td></tr>"

        # Factual Scouting Conclusion
        top_str_names = ", ".join(s["attribute"] for s in strengths[:2]) if strengths else "balanced multi-phase output"
        top_wk_names = ", ".join(w["attribute"] for w in weaknesses[:2]) if weaknesses else "no major statistical gaps"
        conclusion_text = (
            f"{p_name} profiles as a {cluster_name} ({pos_full}) at {club} in {league}, logging {mins} minutes "
            f"across {mp} appearances. Relative to positional peers across Europe's top five leagues, his standout "
            f"statistical strengths lie in {top_str_names}, while {top_wk_names} represent lower-volume or lower-percentile "
            f"areas in the current sample. Percentiles reflect same-position cohort standing and should be weighed alongside "
            f"team possession share and tactical role."
        )

        html_body = f"""
        <!-- PAGE 1: IDENTITY, EXECUTIVE SUMMARY & VISUAL ANALYSIS -->
        <div class='brand-bar'>
            <div class='brand-kicker'>TOUCHLINE &bull; PLAYER SCOUTING REPORT</div>
            <div class='doc-title'>{_esc(p_name)}</div>
            <div class='doc-sub'>{_esc(club)} &bull; {_esc(league)} &bull; {_esc(pos_full)} &bull; Tactical Profile: {_esc(cluster_name)}</div>
        </div>

        <table style='width:100%;border-collapse:collapse;margin-bottom:8pt;'>
            <tr>
                <td style='width:108pt;vertical-align:top;padding-right:12pt;'>
                    <img src='{portrait_file}' width='102' style='border:1px solid #CFD6CD;border-radius:4pt;'/>
                </td>
                <td style='vertical-align:top;'>
                    <table class='grid' style='margin-bottom:0;'>
                        <tbody>
                            <tr><td class='muted'>Age / Nationality</td><td class='num'>{_esc(age)} yrs &bull; {_esc(nat)}</td></tr>
                            <tr><td class='muted'>Primary Position</td><td class='num'>{_esc(pos_full)} ({_esc(pos_code)})</td></tr>
                            <tr><td class='muted'>Club &amp; League</td><td class='num'>{_esc(club)} &bull; {_esc(league)}</td></tr>
                            <tr><td class='muted'>Matches / Minutes</td><td class='num'>{_esc(mp)} MP &bull; {_esc(mins)} min ({_esc(n90s)} 90s)</td></tr>
                            <tr><td class='muted'>Playing Style Cluster</td><td class='num'>{_esc(cluster_name)}</td></tr>
                        </tbody>
                    </table>
                </td>
            </tr>
        </table>

        {sample_caveat_html}

        <div class='section-h'>Executive Summary</div>
        <div class='card'>
            <div style='margin-bottom:5pt;'>{_esc(cluster_info.get("summary", ""))}</div>
            <table style='width:100%;border-collapse:collapse;'>
                <tr>
                    <td style='width:50%;vertical-align:top;padding-right:8pt;'>
                        <div style='font-weight:bold;font-size:8pt;color:#3A6305;margin-bottom:2pt;'>KEY POSITIONAL STRENGTHS</div>
                        <ul style='margin:0;padding-left:14pt;font-size:8.3pt;'>{str_items}</ul>
                    </td>
                    <td style='width:50%;vertical-align:top;padding-left:8pt;'>
                        <div style='font-weight:bold;font-size:8pt;color:#8C5E08;margin-bottom:2pt;'>AREAS TO MONITOR</div>
                        <ul style='margin:0;padding-left:14pt;font-size:8.3pt;'>{wk_items}</ul>
                    </td>
                </tr>
            </table>
        </div>

        <div class='section-h'>Visual Analysis &mdash; Positional Percentiles &amp; 7D Profile</div>
        <table style='width:100%;border-collapse:collapse;'>
            <tr>
                <td style='width:50%;text-align:center;vertical-align:top;padding-right:4pt;'>
                    <div style='font-weight:bold;font-size:8pt;color:#2A312C;margin-bottom:2pt;'>12-Metric Percentile Pizza (vs {_esc(pos_code)})</div>
                    <img src='{pizza_file}' width='235'/>
                </td>
                <td style='width:50%;text-align:center;vertical-align:top;padding-left:4pt;'>
                    <div style='font-weight:bold;font-size:8pt;color:#2A312C;margin-bottom:2pt;'>7D Attribute Radar vs Positional Avg</div>
                    <img src='{radar_file}' width='235'/>
                </td>
            </tr>
        </table>

        <!-- PAGE 2: PERFORMANCE ANALYSIS, SIMILAR PLAYERS & CONCLUSION -->
        <div class='page-break'></div>
        <div class='brand-bar'>
            <div class='brand-kicker'>TOUCHLINE &bull; PERFORMANCE BREAKDOWN</div>
            <div style='font-family:Times,Georgia,serif;font-size:14pt;font-weight:bold;color:#F0F2EB;'>{_esc(p_name)} &mdash; Statistical Profile ({_esc(pos_code)} Cohort)</div>
        </div>

        {paired_cats_html}

        <div class='section-h'>Top 3 Statistically Similar Players (Same Position)</div>
        <table class='grid'>
            <thead>
                <tr>
                    <th style='width:28%;'>Player &amp; Club</th>
                    <th style='width:14%;text-align:right;'>Similarity</th>
                    <th style='width:58%;'>Statistical Alignment</th>
                </tr>
            </thead>
            <tbody>{sim_rows_html}</tbody>
        </table>

        <div class='section-h'>Scouting Conclusion &amp; Analytical Caveats</div>
        <div class='card'>
            <div>{_esc(conclusion_text)}</div>
        </div>
        """

        return _render_html_to_pdf_bytes(html_body, tmpdir, f"TOUCHLINE Scouting Report: {p_name}")


# ---------------------------------------------------------------------------
# Public API 2: Head-to-Head Comparison Report PDF
# ---------------------------------------------------------------------------

def build_comparison_report_pdf(player_names: list[str], metric_mode: str = "per90") -> bytes:
    """Generates a 2-page head-to-head comparison PDF for two selected players."""
    if not player_names or len(player_names) < 2:
        raise ValueError("Two players are required for a head-to-head comparison report.")

    row_a = get_player_by_name(player_names[0])
    row_b = get_player_by_name(player_names[1])
    if row_a is None or row_b is None:
        raise ValueError("One or more selected players could not be found in the dataset.")

    name_a = str(row_a.get("Player", player_names[0]))
    name_b = str(row_b.get("Player", player_names[1]))
    pos_a = str(row_a.get("Pos", "N/A"))
    pos_b = str(row_b.get("Pos", "N/A"))

    with tempfile.TemporaryDirectory() as tmpdir:
        p_a_img = "portrait_a.png"
        p_b_img = "portrait_b.png"
        radar_img = "radar_cmp.png"
        _make_portrait_png(row_a, os.path.join(tmpdir, p_a_img))
        _make_portrait_png(row_b, os.path.join(tmpdir, p_b_img))
        _render_radar_png([row_a, row_b], os.path.join(tmpdir, radar_img))

        def _card_rows(r: pd.Series) -> str:
            pos_c = str(r.get("Pos", "N/A"))
            r_n90 = f"{(_safe_float(r, 'Min', 0.0) or 0.0) / 90.0:.1f}"
            return (
                f"<tr><td class='muted'>Club</td><td class='num'>{_esc(r.get('Squad', 'N/A'))}</td></tr>"
                f"<tr><td class='muted'>League</td><td class='num'>{_esc(clean_competition_name(r.get('Comp', 'N/A')))}</td></tr>"
                f"<tr><td class='muted'>Pos / Age</td><td class='num'>{_esc(POSITION_NAMES.get(pos_c, pos_c))} &bull; {_esc(_fmt_num(_safe_float(r, 'Age'), '{:.0f}'))} yrs</td></tr>"
                f"<tr><td class='muted'>Minutes</td><td class='num'>{_esc(_fmt_num(_safe_float(r, 'Min'), '{:,.0f}'))} ({_esc(r_n90)} 90s)</td></tr>"
            )

        # 7D Attribute summary + edges
        attr_rows = ""
        edges_a, edges_b = [], []
        biggest_diffs = []
        for attr_label, attr_col in ATTRIBUTE_COLUMNS.items():
            va = _safe_float(row_a, attr_col, 50.0) or 50.0
            vb = _safe_float(row_b, attr_col, 50.0) or 50.0
            diff = va - vb
            biggest_diffs.append((abs(diff), diff, attr_label, va, vb))
            if diff > 2.0:
                edge_html = f"<span class='pill' style='background:#E9F7D2;color:#3A6305;'>{_esc(name_a)} (+{diff:.0f})</span>"
                edges_a.append(attr_label)
            elif diff < -2.0:
                edge_html = f"<span class='pill' style='background:#E0F2FE;color:#075985;'>{_esc(name_b)} (+{abs(diff):.0f})</span>"
                edges_b.append(attr_label)
            else:
                edge_html = "<span class='pill' style='background:#F0F2F0;color:#4A524D;'>Even</span>"

            attr_rows += (
                f"<tr>"
                f"<td>{_esc(attr_label)}</td>"
                f"<td class='num'>{int(round(va))}th</td>"
                f"<td class='num'>{int(round(vb))}th</td>"
                f"<td style='text-align:right;'>{edge_html}</td>"
                f"</tr>"
            )

        biggest_diffs.sort(key=lambda x: x[0], reverse=True)
        diff_summary_items = ""
        for _, diff, lbl, va, vb in biggest_diffs[:3]:
            leader = name_a if diff >= 0 else name_b
            diff_summary_items += (
                f"<li><strong>{_esc(lbl)}</strong>: {_esc(leader)} leads by {abs(diff):.0f} percentile points "
                f"({int(round(va))}th vs {int(round(vb))}th).</li>"
            )

        # All 6 Performance Categories side-by-side on Page 2
        cat_sections_html = ""
        for cat in _get_performance_categories():
            rows_html = ""
            for m_label, raw_col, pct_col, fmt, guard in cat["metrics"]:
                va_str, va_raw, va_pct = _extract_metric_value(row_a, raw_col, pct_col, fmt, guard)
                vb_str, vb_raw, vb_pct = _extract_metric_value(row_b, raw_col, pct_col, fmt, guard)

                if metric_mode == "pct":
                    disp_a = _fmt_pct(va_pct)
                    disp_b = _fmt_pct(vb_pct)
                    cmp_a, cmp_b = va_pct, vb_pct
                else:
                    disp_a = f"{va_str} ({_fmt_pct(va_pct)})" if va_pct is not None else va_str
                    disp_b = f"{vb_str} ({_fmt_pct(vb_pct)})" if vb_pct is not None else vb_str
                    cmp_a, cmp_b = va_raw, vb_raw

                if cmp_a is not None and cmp_b is not None:
                    delta = cmp_a - cmp_b
                    if abs(delta) < 1e-6:
                        edge = "Even"
                    elif delta > 0:
                        edge = name_a.split()[-1]
                    else:
                        edge = name_b.split()[-1]
                else:
                    edge = "—"

                rows_html += (
                    f"<tr>"
                    f"<td>{_esc(m_label)}</td>"
                    f"<td class='num'>{_esc(disp_a)}</td>"
                    f"<td class='num'>{_esc(disp_b)}</td>"
                    f"<td style='text-align:right;' class='muted small'>{_esc(edge)}</td>"
                    f"</tr>"
                )
            cat_sections_html += (
                f"<table class='grid'>"
                f"<thead><tr>"
                f"<th style='width:40%;'>{_esc(cat['title'])}</th>"
                f"<th style='width:23%;text-align:right;'>{_esc(name_a)}</th>"
                f"<th style='width:23%;text-align:right;'>{_esc(name_b)}</th>"
                f"<th style='width:14%;text-align:right;'>Edge</th>"
                f"</tr></thead>"
                f"<tbody>{rows_html}</tbody>"
                f"</table>"
            )

        # Sample & cross-position caveats
        caveats = []
        min_a = _safe_float(row_a, "Min", 0.0) or 0.0
        min_b = _safe_float(row_b, "Min", 0.0) or 0.0
        if min_a < 900 or min_b < 900:
            caveats.append("One or both players have logged fewer than 900 minutes, increasing per-90 variance.")
        if pos_a != pos_b:
            caveats.append(
                f"Cross-position comparison ({pos_a} vs {pos_b}): percentiles are computed within each player's own positional cohort."
            )
        caveat_html = ""
        if caveats:
            caveat_html = f"<div class='caveat-box'><strong>Contextual Note:</strong> {' '.join(_esc(c) for c in caveats)}</div>"

        exec_summary = (
            f"Head-to-head comparison between {name_a} ({pos_a}) and {name_b} ({pos_b}). "
            f"{name_a} holds statistical edges in {', '.join(edges_a) if edges_a else 'no 7D categories (>2 pct)'}, "
            f"whereas {name_b} leads in {', '.join(edges_b) if edges_b else 'no 7D categories (>2 pct)'}."
        )

        html_body = f"""
        <!-- PAGE 1: EQUAL-WEIGHT IDENTITY CARDS, EXECUTIVE SUMMARY & RADAR OVERLAY -->
        <div class='brand-bar'>
            <div class='brand-kicker'>TOUCHLINE &bull; HEAD-TO-HEAD PLAYER COMPARISON</div>
            <div class='doc-title'>{_esc(name_a)} vs {_esc(name_b)}</div>
            <div class='doc-sub'>Display Mode: {_esc("Positional Percentiles" if metric_mode == "pct" else "Per-90 & Positional Percentiles")} &bull; Top 5 European Leagues</div>
        </div>

        <table style='width:100%;border-collapse:collapse;margin-bottom:8pt;'>
            <tr>
                <td style='width:49%;vertical-align:top;padding-right:6pt;'>
                    <div class='card' style='border-top:3px solid #5A8A14;'>
                        <table style='width:100%;border-collapse:collapse;'>
                            <tr>
                                <td style='width:56pt;vertical-align:top;padding-right:8pt;'>
                                    <img src='{p_a_img}' width='52' style='border:1px solid #CFD6CD;border-radius:3pt;'/>
                                </td>
                                <td style='vertical-align:top;'>
                                    <div style='font-weight:bold;font-size:10.5pt;color:#3A6305;'>{_esc(name_a)}</div>
                                    <table class='grid' style='margin-top:3pt;margin-bottom:0;'><tbody>{_card_rows(row_a)}</tbody></table>
                                </td>
                            </tr>
                        </table>
                    </div>
                </td>
                <td style='width:49%;vertical-align:top;padding-left:6pt;'>
                    <div class='card' style='border-top:3px solid #0284C7;'>
                        <table style='width:100%;border-collapse:collapse;'>
                            <tr>
                                <td style='width:56pt;vertical-align:top;padding-right:8pt;'>
                                    <img src='{p_b_img}' width='52' style='border:1px solid #CFD6CD;border-radius:3pt;'/>
                                </td>
                                <td style='vertical-align:top;'>
                                    <div style='font-weight:bold;font-size:10.5pt;color:#075985;'>{_esc(name_b)}</div>
                                    <table class='grid' style='margin-top:3pt;margin-bottom:0;'><tbody>{_card_rows(row_b)}</tbody></table>
                                </td>
                            </tr>
                        </table>
                    </div>
                </td>
            </tr>
        </table>

        {caveat_html}

        <div class='section-h'>Executive Summary</div>
        <div class='card'>{_esc(exec_summary)}</div>

        <div class='section-h'>7D Attribute Overlay &amp; Positional Category Edges</div>
        <table style='width:100%;border-collapse:collapse;'>
            <tr>
                <td style='width:46%;text-align:center;vertical-align:top;padding-right:6pt;'>
                    <img src='{radar_img}' width='230'/>
                </td>
                <td style='width:54%;vertical-align:top;padding-left:6pt;'>
                    <table class='grid'>
                        <thead>
                            <tr>
                                <th>7D Dimension</th>
                                <th style='text-align:right;'>{_esc(name_a.split()[-1])}</th>
                                <th style='text-align:right;'>{_esc(name_b.split()[-1])}</th>
                                <th style='text-align:right;'>Advantage</th>
                            </tr>
                        </thead>
                        <tbody>{attr_rows}</tbody>
                    </table>
                    <div class='card' style='margin-top:4pt;'>
                        <div style='font-weight:bold;font-size:8pt;color:#2A312C;margin-bottom:2pt;'>LARGEST STATISTICAL DIFFERENCES</div>
                        <ul style='margin:0;padding-left:14pt;font-size:8pt;'>{diff_summary_items}</ul>
                    </div>
                </td>
            </tr>
        </table>

        <!-- PAGE 2: DETAILED CATEGORY COMPARISON & FINAL SUMMARY -->
        <div class='page-break'></div>
        <div class='brand-bar'>
            <div class='brand-kicker'>TOUCHLINE &bull; DETAILED METRIC MATRIX</div>
            <div style='font-family:Times,Georgia,serif;font-size:14pt;font-weight:bold;color:#F0F2EB;'>{_esc(name_a)} vs {_esc(name_b)} &mdash; Category Comparison</div>
        </div>

        {cat_sections_html}

        <div class='section-h'>Contextual Interpretation &amp; Final Summary</div>
        <div class='card'>
            {_esc(exec_summary)} Both per-90 outputs and positional percentiles should be interpreted alongside squad possession share, league tempo, and role responsibilities.
        </div>
        """

        return _render_html_to_pdf_bytes(html_body, tmpdir, f"TOUCHLINE Comparison: {name_a} vs {name_b}")
