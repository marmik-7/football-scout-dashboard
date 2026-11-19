from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "players_clustered.csv"
SUMMARY_PATH = PROJECT_ROOT / "data" / "processed" / "cluster_summary.csv"

# Descriptive football-first playing-style names verified against cluster_summary.csv empirical means
CLUSTER_NAMES = {
    ("DF", 0): "Attacking Full-Back",
    ("DF", 1): "Direct Wing-Back",
    ("DF", 2): "Ball-Playing Centre-Back",
    ("DF", 3): "Stopper / Defensive Anchor",
    ("MF", 0): "Deep-Lying Controller",
    ("MF", 1): "Box-Crasher / Direct Midfielder",
    ("MF", 2): "Ball-Winning Anchor",
    ("MF", 3): "Advanced Playmaker",
    ("FW", 0): "Complete Forward",
    ("FW", 1): "Aerial Target Man",
    ("FW", 2): "Creative Wide Forward",
    ("FW", 3): "High-Pressing Forward",
}

CLUSTER_DESCRIPTIONS = {
    ("DF", 0): {
        "summary": "Overlap-first wide defenders driving final-third creation and ball progression from deep flank zones.",
        "traits": ["Creativity (77.8 pct)", "Progression (72.1 pct)", "Finishing (64.5 pct)"],
        "interpretation": "Best suited to systems asking full-backs to stretch the touchline and deliver high-volume cutbacks or crosses.",
    },
    ("DF", 1): {
        "summary": "Vertical wide defenders who carry and play forward directly, accepting higher turnover risk in open transitions.",
        "traits": ["Creativity (56.2 pct)", "Progression (51.0 pct)", "Lower Retention (27.5 pct)"],
        "interpretation": "Thrives in direct transition setups rather than patient slow build-up from the back.",
    },
    ("DF", 2): {
        "summary": "Composed centre-backs combining high pass retention and progressive distribution with reliable aerial coverage.",
        "traits": ["Ball Security (71.2 pct)", "Aerial (66.6 pct)", "Passing (65.4 pct)"],
        "interpretation": "Anchor defenders built for possession-dominant teams that build out calmly through the first line.",
    },
    ("DF", 3): {
        "summary": "No-nonsense central stoppers focused on aerial duels and box defense with minimal ball-carrying risk.",
        "traits": ["Aerial (65.6 pct)", "Ball Security (61.4 pct)", "Low Progression (28.7 pct)"],
        "interpretation": "Reliable alongside a more expansive partner or inside a compact mid-to-low defensive block.",
    },
    ("MF", 0): {
        "summary": "Tempo-setting midfielders combining high-volume progression, clean ball security, and strong defensive coverage.",
        "traits": ["Passing (68.2 pct)", "Ball Security (68.2 pct)", "Defending (62.1 pct)"],
        "interpretation": "Connects defense to attack under pressure while maintaining positional balance without the ball.",
    },
    ("MF", 1): {
        "summary": "Vertical attacking midfielders and inside runners prioritizing penalty-box arrivals over buildup volume.",
        "traits": ["Finishing (62.6 pct)", "Creativity (50.0 pct)", "Low Defending (33.0 pct)"],
        "interpretation": "Adds goal threat from second-line runs; pairs best with a disciplined holding pivot behind them.",
    },
    ("MF", 2): {
        "summary": "Physical ball-winners shielding the back line through tackling volume, aerial dominance, and simple circulation.",
        "traits": ["Aerial (63.5 pct)", "Defending (59.9 pct)", "Ball Security (56.5 pct)"],
        "interpretation": "Built for counter-pressing traps, second-ball recovery, and protecting central defensive corridors.",
    },
    ("MF", 3): {
        "summary": "Primary half-space creators generating chances, progressive passes, and direct scoring threat between the lines.",
        "traits": ["Creativity (78.0 pct)", "Finishing (74.9 pct)", "Progression (71.6 pct)"],
        "interpretation": "Unlocking low blocks starts here—excels receiving between midfield and defensive lines.",
    },
    ("FW", 0): {
        "summary": "All-round attackers and inside forwards combining strong finishing output with link-up creation across zones.",
        "traits": ["Finishing (66.2 pct)", "Creativity (55.6 pct)", "Passing (53.1 pct)"],
        "interpretation": "Versatile goal threats comfortable finishing inside the box or combining with supporting runners.",
    },
    ("FW", 1): {
        "summary": "Penalty-box focal points winning aerial battles and converting central chances with lower buildup involvement.",
        "traits": ["Aerial (71.8 pct)", "Finishing (58.2 pct)", "Low Progression (22.9 pct)"],
        "interpretation": "Best served by early deliveries, wing service, and midfield runners feeding off knockdowns.",
    },
    ("FW", 2): {
        "summary": "Ball-dominant wide forwards and creators driving progression, key passes, and controlled buildup on the flanks.",
        "traits": ["Progression (75.7 pct)", "Passing (73.0 pct)", "Creativity (72.9 pct)"],
        "interpretation": "High-touch creative wingers who break lines off the dribble and supply strikers consistently.",
    },
    ("FW", 3): {
        "summary": "Relentless pressing forwards leading the first line of defense with tireless off-ball work and forward runs.",
        "traits": ["Defending (65.9 pct)", "Progression (50.2 pct)", "Low Finishing Vol (28.3 pct)"],
        "interpretation": "Valuable in high-pressing tactical models that convert turnovers near the opponent penalty area.",
    },
}


def get_cluster_profile(pos, cluster_id):
    """Returns verified archetype name and tactical description for (Pos, Cluster)."""
    try:
        key = (str(pos), int(cluster_id))
    except (TypeError, ValueError):
        return {"name": "Unclassified", "summary": "", "traits": [], "interpretation": ""}
    info = CLUSTER_DESCRIPTIONS.get(key, {})
    return {
        "name": CLUSTER_NAMES.get(key, f"Style {cluster_id}"),
        "summary": info.get("summary", ""),
        "traits": info.get("traits", []),
        "interpretation": info.get("interpretation", ""),
    }

# IOC / FIFA 3-letter country code to Flag emoji mapping (complete dataset coverage)
COUNTRY_FLAGS = {
    "ALB": "🇦🇱", "ALG": "🇩🇿", "ANG": "🇦🇴", "ARG": "🇦🇷", "ARM": "🇦🇲", "AUS": "🇦🇺",
    "AUT": "🇦🇹", "BDI": "🇧🇮", "BEL": "🇧🇪", "BFA": "🇧🇫", "BIH": "🇧🇦", "BRA": "🇧🇷",
    "CAN": "🇨🇦", "CGO": "🇨🇬", "CHI": "🇨🇱", "CIV": "🇨🇮", "CMR": "🇨🇲", "COD": "🇨🇩",
    "COL": "🇨🇴", "CPV": "🇨🇻", "CRO": "🇭🇷", "CTA": "🇨🇫", "CYP": "🇨🇾", "CZE": "🇨🇿",
    "DEN": "🇩🇰", "DOM": "🇩🇴", "ECU": "🇪🇨", "EGY": "🇪🇬", "ENG": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "EQG": "🇬🇶",
    "ESP": "🇪🇸", "EST": "🇪🇪", "FIN": "🇫🇮", "FRA": "🇫🇷", "GAB": "🇬🇦", "GAM": "🇬🇲",
    "GEO": "🇬🇪", "GER": "🇩🇪", "GHA": "🇬🇭", "GLP": "🇬🇵", "GNB": "🇬🇼", "GRE": "🇬🇷",
    "GUF": "🇬🇫", "GUI": "🇬🇳", "HAI": "🇭🇹", "HUN": "🇭🇺", "IDN": "🇮🇩", "IRL": "🇮🇪",
    "IRN": "🇮🇷", "ISL": "🇮🇸", "ISR": "🇮🇱", "ITA": "🇮🇹", "JAM": "🇯🇲", "JOR": "🇯🇴",
    "JPN": "🇯🇵", "KEN": "🇰🇪", "KOR": "🇰🇷", "KOS": "🇽🇰", "KVX": "🇽🇰", "LTU": "🇱🇹",
    "LUX": "🇱🇺", "MAD": "🇲🇬", "MAR": "🇲🇦", "MAS": "🇲🇾", "MEX": "🇲🇽", "MKD": "🇲🇰",
    "MLI": "🇲🇱", "MLT": "🇲🇹", "MNE": "🇲🇪", "MOZ": "🇲🇿", "NED": "🇳🇱", "NGA": "🇳🇬",
    "NIR": "🇬🇧", "NOR": "🇳🇴", "NZL": "🇳🇿", "PAN": "🇵🇦", "PAR": "🇵🇾", "PER": "🇵🇪",
    "PHI": "🇵🇭", "POL": "🇵🇱", "POR": "🇵🇹", "ROU": "🇷🇴", "RUS": "🇷🇺", "SCO": "🏴󠁧󠁢󠁳󠁣󠁴󠁿",
    "SEN": "🇸🇳", "SLE": "🇸🇱", "SRB": "🇷🇸", "SUI": "🇨🇭", "SUR": "🇸🇷", "SVK": "🇸🇰",
    "SVN": "🇸🇮", "SWE": "🇸🇪", "TOG": "🇹🇬", "TUN": "🇹🇳", "TUR": "🇹🇷", "UKR": "🇺🇦",
    "URU": "🇺🇾", "USA": "🇺🇸", "UZB": "🇺🇿", "VEN": "🇻🇪", "WAL": "🏴󠁧󠁢󠁷󠁬󠁳󠁿", "ZAM": "🇿🇲",
    "ZIM": "🇿🇼"
}

# Standard European Top 5 League mappings
COMPETITION_NAMES = {
    "eng Premier League": "Premier League",
    "es La Liga": "La Liga",
    "it Serie A": "Serie A",
    "de Bundesliga": "Bundesliga",
    "fr Ligue 1": "Ligue 1",
}

def clean_competition_name(comp_raw):
    """
    Translates raw competition string into clean league name(s).
    """
    if not comp_raw or pd.isna(comp_raw):
        return "N/A"
    parts = [COMPETITION_NAMES.get(p.strip(), p.strip()) for p in str(comp_raw).split(",")]
    return ", ".join(parts)

def format_nation_flag(nation_code):
    """
    Returns country code with its corresponding national flag emoji.
    """
    if not nation_code or nation_code == "N/A":
        return "N/A"
    flag = COUNTRY_FLAGS.get(str(nation_code).strip(), "🌐")
    return f"{flag} {nation_code}"


_CACHED_DF = None
_CACHED_SUMMARY = None
_PLAYER_LOOKUP_INDEX = {}
_POSITION_AVERAGES_CACHE = {}
_ALL_PLAYER_NAMES_CACHE = None
_UNIQUE_SQUADS_CACHE = None
_UNIQUE_NATIONS_CACHE = None


def load_data():
    """
    Loads and caches the 1,692 player dataset with precomputed
    percentile scores, K-Means clusters, and PCA coordinates.
    Also builds high-speed in-memory hash indexes and benchmark distributions.
    """
    global _CACHED_DF, _PLAYER_LOOKUP_INDEX, _POSITION_AVERAGES_CACHE
    global _ALL_PLAYER_NAMES_CACHE, _UNIQUE_SQUADS_CACHE, _UNIQUE_NATIONS_CACHE

    if _CACHED_DF is not None:
        return _CACHED_DF

    raw_df = pd.read_csv(DATA_PATH)
    df = raw_df.copy()

    # Clean nation values and extract standard 3-letter IOC code
    nation_clean = df["Nation"].fillna("Unknown").apply(
        lambda x: x.split()[-1] if x != "Unknown" and str(x).strip() else "N/A"
    )

    nation_display = nation_clean.apply(format_nation_flag)

    # Disambiguate duplicate player names by appending club in parentheses
    name_counts = df["Player"].value_counts()
    dup_names = set(name_counts[name_counts > 1].index)
    player_unique = df.apply(
        lambda r: f"{r['Player']} ({r['Squad']})" if r["Player"] in dup_names else r["Player"],
        axis=1,
    )

    # Assign descriptive cluster label
    cluster_names = df.apply(
        lambda r: CLUSTER_NAMES.get((r["Pos"], int(r["PlayingStyle_Cluster"])), f"Style {r['PlayingStyle_Cluster']}"),
        axis=1,
    )

    # Clean competition / league names
    comp_clean = df["Comp"].apply(clean_competition_name)

    # Batch assign to avoid DataFrame fragmentation warning
    df = df.assign(
        Comp_Clean=comp_clean,
        Nation_Clean=nation_clean,
        Nation_Display=nation_display,
        Player_Unique=player_unique,
        PlayingStyle_Name=cluster_names,
        Age=pd.to_numeric(df["Age"], errors="coerce").fillna(0).astype(int),
        Born=pd.to_numeric(df["Born"], errors="coerce").fillna(0).astype(int),
        Min=pd.to_numeric(df["Min"], errors="coerce").fillna(0).astype(int),
    )

    # 1. Build O(1) Fast Player Lookup Index
    lookup = {}
    for idx in range(len(df)):
        row = df.iloc[idx]
        u_name = row["Player_Unique"]
        p_name = row["Player"]
        lookup[u_name] = row
        if p_name not in lookup:
            lookup[p_name] = row
    _PLAYER_LOOKUP_INDEX = lookup

    # 2. Precompute Position Attribute Averages
    attr_cols = {
        "Finishing": "Finishing_Score",
        "Creativity": "Creativity_Score",
        "Passing": "Passing_Score",
        "Progression": "Progression_Score",
        "Defending": "Defending_Score",
        "Ball Security": "BallSecurity_Score",
        "Aerial": "Aerial_Score",
    }
    pos_avgs = {}
    for pos_key in ["DF", "MF", "FW", None]:
        sub = df[df["Pos"] == pos_key] if pos_key else df
        pos_avgs[pos_key] = {k: float(sub[v].mean()) for k, v in attr_cols.items()}
    _POSITION_AVERAGES_CACHE = pos_avgs

    # 3. Precompute Lists
    _ALL_PLAYER_NAMES_CACHE = sorted(df["Player_Unique"].tolist())

    squads = set()
    for s in df["Squad"].dropna():
        for club in str(s).split(","):
            clean_club = club.strip()
            if clean_club:
                squads.add(clean_club)
    _UNIQUE_SQUADS_CACHE = sorted(list(squads))

    _UNIQUE_NATIONS_CACHE = sorted([n for n in df["Nation_Clean"].unique() if n != "N/A"])

    _CACHED_DF = df
    return _CACHED_DF


def load_cluster_summary():
    """
    Loads and caches the cluster summary with empirical means.
    """
    global _CACHED_SUMMARY
    if _CACHED_SUMMARY is not None:
        return _CACHED_SUMMARY

    summary = pd.read_csv(SUMMARY_PATH)
    cluster_names = summary.apply(
        lambda r: CLUSTER_NAMES.get((r["Pos"], int(r["PlayingStyle_Cluster"])), f"Cluster {r['PlayingStyle_Cluster']}"),
        axis=1,
    )
    summary = summary.assign(Cluster_Name=cluster_names)
    _CACHED_SUMMARY = summary
    return _CACHED_SUMMARY


def get_player_by_name(player_name):
    """
    High-speed O(1) in-memory lookup of a single player record.
    """
    if not _PLAYER_LOOKUP_INDEX:
        load_data()
    return _PLAYER_LOOKUP_INDEX.get(player_name, None)


def get_all_player_names():
    """
    Returns list of unique display names for dropdowns and search inputs.
    """
    global _ALL_PLAYER_NAMES_CACHE
    if _ALL_PLAYER_NAMES_CACHE is None:
        load_data()
    return _ALL_PLAYER_NAMES_CACHE


def get_unique_squads():
    """
    Returns sorted list of distinct individual club names.
    """
    global _UNIQUE_SQUADS_CACHE
    if _UNIQUE_SQUADS_CACHE is None:
        load_data()
    return _UNIQUE_SQUADS_CACHE


def get_unique_competitions():
    """
    Returns sorted list of distinct European league names.
    """
    return ["Bundesliga", "La Liga", "Ligue 1", "Premier League", "Serie A"]


def get_unique_subroles():
    """
    Returns ordered list of tactical sub-roles.
    """
    return [
        "Center-Back",
        "Full-Back / Wing-Back",
        "Defensive Midfielder",
        "Central Midfielder",
        "Attacking Midfielder",
        "Center Forward",
        "Winger",
    ]


def get_unique_nations():
    """
    Returns sorted list of unique clean nations.
    """
    global _UNIQUE_NATIONS_CACHE
    if _UNIQUE_NATIONS_CACHE is None:
        load_data()
    return _UNIQUE_NATIONS_CACHE


def get_position_averages(pos=None):
    """
    Returns precomputed mean attribute scores for players in a specific position (or all players).
    """
    if not _POSITION_AVERAGES_CACHE:
        load_data()
    return _POSITION_AVERAGES_CACHE.get(pos, _POSITION_AVERAGES_CACHE.get(None, {}))
