"""
SCOUT Recruitment Intelligence — Player Tactical & Recruitment Analysis
Generates role-tailored strengths/weaknesses, evidence-based recruitment suitability
assessments, and contextual scouting summaries.
"""

from typing import Dict, Any, List, Tuple
import pandas as pd

from app.utils.data_loader import get_position_averages
from app.utils.styling import ATTRIBUTE_COLUMNS
from app.utils.metric_definitions import (
    ROLE_EVALUATION_ATTRIBUTES,
    SAMPLE_SIZE_THRESHOLD,
)


def _safe_float(row, col, default=0.0):
    val = row.get(col, default)
    try:
        if pd.isna(val):
            return float(default)
        return float(val)
    except (TypeError, ValueError):
        return float(default)


def get_player_strengths_and_weaknesses(player_series) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Identifies top strengths and developmental areas grounded in the player's
    tactical sub-role requirements, sample size, and verified statistical percentiles.
    """
    if player_series is None:
        return [], []

    subrole = player_series.get("SubRole", "Tactical Specialist")
    pos = player_series.get("Pos", "MF")
    minutes = _safe_float(player_series, "Min", 0.0)
    is_limited_sample = minutes < SAMPLE_SIZE_THRESHOLD

    # Determine role-relevant attributes
    eval_attrs = ROLE_EVALUATION_ATTRIBUTES.get(
        subrole,
        ["Passing", "Progression", "Defending", "Ball Security", "Creativity"]
    )

    # Calculate percentile scores for role-relevant attributes
    role_scores = []
    for attr in eval_attrs:
        col = ATTRIBUTE_COLUMNS.get(attr)
        if col and col in player_series and pd.notna(player_series.get(col)):
            role_scores.append((attr, float(player_series[col])))

    # Sort role attributes descending
    role_scores.sort(key=lambda x: x[1], reverse=True)

    strengths: List[Dict[str, Any]] = []
    weaknesses: List[Dict[str, Any]] = []

    # 1. Primary role attribute strengths (top attributes >= 55th percentile)
    for attr, score in role_scores:
        if score >= 75:
            strengths.append({
                "attribute": attr,
                "score": score,
                "level": "Elite" if score >= 85 else "Above Average",
                "scout_note": f"{score:.0f}th percentile vs {pos} peers.",
                "is_limited_sample": is_limited_sample,
            })
        elif score >= 55 and len(strengths) < 2:
            strengths.append({
                "attribute": attr,
                "score": score,
                "level": "Solid",
                "scout_note": f"{score:.0f}th percentile vs {pos} peers.",
                "is_limited_sample": is_limited_sample,
            })

    # If no role attributes exceeded 55th, pick highest role attribute
    if not strengths and role_scores:
        top_attr, top_score = role_scores[0]
        strengths.append({
            "attribute": top_attr,
            "score": top_score,
            "level": "Relative Strength",
            "scout_note": f"Highest role dimension at {top_score:.0f}th percentile.",
            "is_limited_sample": is_limited_sample,
        })

    # 2. Key verified granular statistical strengths (using actual CSV percentiles)
    shots = _safe_float(player_series, "Sh", 0.0)
    g_xg = _safe_float(player_series, "G-xG", 0.0)
    g_xg_pct = _safe_float(player_series, "G-xG_pct", 50.0)
    npxg_sh = _safe_float(player_series, "npxG/Sh", 0.0)
    npxg_sh_pct = _safe_float(player_series, "npxG/Sh_pct", 50.0)
    aerial_contested = _safe_float(player_series, "Won", 0.0) + _safe_float(player_series, "Lost_stats_misc", 0.0)
    won_pct = _safe_float(player_series, "Won%", 0.0)
    won_pct_rank = _safe_float(player_series, "Won%_pct", 50.0)

    if pos in ["FW", "MF"] and shots >= 15 and g_xg >= 2.0:
        strengths.append({
            "attribute": "Finishing vs xG",
            "score": g_xg_pct,
            "level": "Above Model",
            "scout_note": f"+{g_xg:.2f} goals above xG ({g_xg_pct:.0f}th pct).",
            "is_limited_sample": is_limited_sample,
        })
    elif pos == "FW" and shots >= 15 and npxg_sh >= 0.16:
        strengths.append({
            "attribute": "Shot Selection Quality",
            "score": npxg_sh_pct,
            "level": "High Value",
            "scout_note": f"{npxg_sh:.2f} npxG per shot ({npxg_sh_pct:.0f}th pct).",
            "is_limited_sample": is_limited_sample,
        })

    if aerial_contested >= 10 and won_pct >= 62.0 and "Aerial" in eval_attrs:
        if not any(s["attribute"] == "Aerial" for s in strengths):
            strengths.append({
                "attribute": "Aerial Win Rate",
                "score": won_pct_rank,
                "level": "Aerial Edge",
                "scout_note": f"Won {won_pct:.1f}% of {int(aerial_contested)} contested aerials ({won_pct_rank:.0f}th pct).",
                "is_limited_sample": is_limited_sample,
            })

    # 3. Role-specific developmental areas (only evaluate attributes expected for the role)
    for attr, score in reversed(role_scores):
        if score <= 40:
            weaknesses.append({
                "attribute": attr,
                "score": score,
                "level": "Low Volume / Rank" if score <= 25 else "Below Median",
                "scout_note": f"{score:.0f}th percentile vs {pos} peers (event volume; verify on video).",
                "is_limited_sample": is_limited_sample,
            })
        if len(weaknesses) >= 2:
            break

    # If no role attributes were <= 40, check lowest role attribute if <= 50
    if not weaknesses and role_scores and role_scores[-1][1] <= 50:
        low_attr, low_score = role_scores[-1]
        weaknesses.append({
            "attribute": low_attr,
            "score": low_score,
            "level": "Watch Area",
            "scout_note": f"Lowest role dimension at {low_score:.0f}th percentile.",
            "is_limited_sample": is_limited_sample,
        })

    # Limit to top 3 strengths and top 2 development areas
    return strengths[:3], weaknesses[:2]


def get_recruitment_suitability_assessment(player_series) -> Dict[str, Any]:
    """
    Produces a cautious, evidence-based statistical summary identifying
    verified numerical standouts, watch-outs, and video verification steps.
    """
    if player_series is None:
        return {}

    name = player_series.get("Player", "Target")
    pos = player_series.get("Pos", "MF")
    subrole = player_series.get("SubRole", "Specialist")
    club = player_series.get("Squad", "Club")
    league = player_series.get("Comp_Clean", "Big 5")
    age = int(_safe_float(player_series, "Age", 25))
    minutes = _safe_float(player_series, "Min", 0.0)

    is_limited = minutes < SAMPLE_SIZE_THRESHOLD
    matches = minutes / 90.0

    attractions: List[str] = []
    concerns: List[str] = []
    scouting_actions: List[str] = []

    # Evaluate Sample Size & Age
    if is_limited:
        concerns.append(
            f"Small Sample ({int(minutes):,} mins, {matches:.1f} × 90s): Below the 900-minute rate stability benchmark; per-90 numbers carry higher variance."
        )
    else:
        attractions.append(
            f"Reliable Sample ({int(minutes):,} mins, {matches:.1f} × 90s): Meets the 900-minute threshold for stable per-90 comparison."
        )

    if age <= 21:
        attractions.append(
            f"Age Runway ({age}): Young profile with room for physical and tactical development."
        )
    elif age >= 31:
        concerns.append(
            f"Veteran Age ({age}): Shorter long-term runway; check physical load and recovery across a full schedule."
        )

    # Evaluate Key Positional & Role Metrics
    shots = _safe_float(player_series, "Sh", 0.0)
    g_xg = _safe_float(player_series, "G-xG", 0.0)
    prgp = _safe_float(player_series, "PrgP_per90", 0.0)
    prgc = _safe_float(player_series, "PrgC_per90", 0.0)
    aerial_contested = _safe_float(player_series, "Won", 0.0) + _safe_float(player_series, "Lost_stats_misc", 0.0)
    won_pct = _safe_float(player_series, "Won%", 0.0)
    mis = _safe_float(player_series, "Mis_per90", 0.0)
    dis = _safe_float(player_series, "Dis_per90", 0.0)

    if pos in ["FW", "MF"] and shots >= 15 and g_xg >= 2.5:
        attractions.append(
            f"Above-xG Conversion (+{g_xg:.2f}): Scored {int(_safe_float(player_series, 'Gls'))} goals from {_safe_float(player_series, 'xG'):.2f} xG."
        )
        concerns.append(
            f"Conversion Regression Watch (+{g_xg:.2f} G−xG): Finishing significantly above xG can normalize over larger shot samples."
        )
    elif pos in ["FW", "MF"] and shots >= 15 and g_xg <= -2.0:
        concerns.append(
            f"Below-xG Conversion ({g_xg:.2f}): Scored {int(_safe_float(player_series, 'Gls'))} goals from {_safe_float(player_series, 'xG'):.2f} xG."
        )

    if prgp >= 6.0:
        attractions.append(
            f"Line-Breaking Passing ({prgp:.1f} PrgP/90): Regularly advances possession through opposition midfield lines."
        )

    if prgc >= 3.0:
        attractions.append(
            f"Ball-Carrying Progression ({prgc:.1f} PrgC/90): Advances play directly into forward space on the dribble."
        )

    if pos == "DF" and aerial_contested >= 10 and won_pct >= 65.0:
        attractions.append(
            f"Aerial Strength ({won_pct:.1f}%): High win rate across {int(aerial_contested)} contested aerial duels."
        )
    elif pos == "DF" and aerial_contested >= 10 and won_pct <= 45.0:
        concerns.append(
            f"Aerial Win Rate ({won_pct:.1f}%): Won fewer than half of {int(aerial_contested)} contested aerial duels."
        )

    if (mis + dis) >= 4.5:
        concerns.append(
            f"Possession Turnovers ({mis + dis:.1f}/90): Combines {mis:.1f} miscontrols and {dis:.1f} dispossessions per 90."
        )

    if not attractions:
        attractions.append(
            f"Steady Role Output: Balanced numbers for {club} in the {subrole} role."
        )

    if not concerns:
        concerns.append(
            f"Team Context: Interpret per-90 rates alongside {club}'s possession share and playing style."
        )

    scouting_actions.append(
        f"Match Video Check: Review recent {league} footage for off-ball movement and pressing habits."
    )
    if is_limited:
        scouting_actions.append(
            "Full-Match Watch: Track 2–3 full 90-minute appearances to confirm these rates hold over more minutes."
        )
    else:
        scouting_actions.append(
            "Role & System Check: Compare defensive transition duties and passing tempo against team needs."
        )

    return {
        "player": name,
        "subrole": subrole,
        "sample_size_status": "Limited (<900m)" if is_limited else "Qualified (≥900m)",
        "attractions": attractions[:3],
        "concerns": concerns[:3],
        "scouting_actions": scouting_actions[:2],
        "disclaimer": (
            "NOTICE: This assessment is an automated statistical synthesis of 2024–25 match event data "
            "and requires video and live match verification before tactical or recruitment decisions."
        ),
    }


def generate_scouting_report(player_series) -> str:
    """
    Generates a professional data-driven scouting summary written from the perspective
    of a Chief Scout and recruitment analyst.
    """
    if player_series is None:
        return "No player data available."

    name = player_series["Player"]
    club = player_series["Squad"]
    comp = player_series.get("Comp_Clean", "Big 5")
    pos = player_series["Pos"]
    pos_full = {"DF": "Defender", "MF": "Midfielder", "FW": "Forward"}.get(pos, pos)
    subrole = player_series.get("SubRole", "Tactical Specialist")
    style = player_series.get("PlayingStyle_Name", "Tactical Specialist")
    minutes = int(player_series.get("Min", 0))

    strengths, weaknesses = get_player_strengths_and_weaknesses(player_series)
    strength_names = [f"{s['attribute']} ({s['score']:.1f}th pct)" for s in strengths]
    weakness_names = [f"{w['attribute']} ({w['score']:.1f}th pct)" for w in weaknesses]

    sample_ctx = "establishing a reliable statistical baseline" if minutes >= SAMPLE_SIZE_THRESHOLD else "representing an emerging sample requiring sample-size caution"

    summary_text = (
        f"{name} operates as a {subrole} ({pos_full}) for {club} in the {comp}, logging {minutes:,} minutes ({sample_ctx}). "
        f"Tactical clustering places them within the '{style}' archetype. "
    )

    if strength_names:
        summary_text += f"Primary role strengths relative to positional peers include {', '.join(strength_names)}. "

    if weakness_names:
        summary_text += f"Key areas for tactical monitoring or development include {', '.join(weakness_names)}. "
    else:
        summary_text += "Maintains balanced output across core role responsibilities without pronounced statistical deficits. "

    summary_text += "Final recruitment evaluation requires complementary video assessment of off-ball positioning and structural discipline."

    return summary_text


def get_player_attribute_comparison(player_series):
    """
    Returns comparison between player's percentile scores and position peer averages.
    """
    if player_series is None:
        return []

    pos = player_series["Pos"]
    pos_avgs = get_position_averages(pos)

    comparison = []
    for attr, col in ATTRIBUTE_COLUMNS.items():
        player_score = float(player_series[col])
        pos_avg = pos_avgs.get(attr, 50.0)
        diff = player_score - pos_avg
        comparison.append({
            "attribute": attr,
            "player_score": round(player_score, 1),
            "position_avg": round(pos_avg, 1),
            "diff": round(diff, 1),
        })

    return comparison
