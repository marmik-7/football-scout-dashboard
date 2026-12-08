# TOUCHLINE — Football Intelligence & Player Discovery

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Dash](https://img.shields.io/badge/Dash-4.5.0-008080.svg)](https://dash.plotly.com/)
[![Dash Mantine Components](https://img.shields.io/badge/DMC-3.0.0-339AF0.svg)](https://dash-mantine-components.com/)
[![Plotly](https://img.shields.io/badge/Plotly-7.1.0-3F4F75.svg)](https://plotly.com/)
[![Scikit-Learn](https://img.shields.io/badge/scikit--learn-1.9.0-F7931E.svg)](https://scikit-learn.org/)

**TOUCHLINE** is a dark-first football scouting and recruitment intelligence platform built with Python, Plotly Dash, Dash Mantine Components, PyMuPDF, and Scikit-learn. Designed for player discovery, role benchmarking, and recruitment committee workflows, TOUCHLINE delivers possession-adjusted (`pAdj`) defensive metrics, 12-slice percentile pizza charts, anatomical 5-zone pitch touch heatmaps, 7-role tactical classification, unsupervised playing style clustering, cosine similarity succession search, and printable 2-page PDF scouting & comparison dossiers.

Covers **1,692 qualified outfielders** across Europe's Big 5 Leagues (Premier League, La Liga, Serie A, Bundesliga, Ligue 1) for the **2024–25 Season** ($\ge 600$ minutes played), paired with **1,390 focal-aware player portraits** and **206 transparent WebP broadcast cutouts**.

---

## 8 Specialized Recruitment Modules

```mermaid
flowchart TD
    M1["01 Home<br/>Spotlight, Workflows & Leaders"]
    M2["02 Explore Players<br/>Cards, Table & Full Matrix"]
    M3["03 Player Profile<br/>12-Slice Pizza, Pitch Zones & PDF"]
    M4["04 Compare<br/>Tale of the Tape & Delta Matrix"]
    M5["05 Similar Players<br/>7D Cosine Twin Search"]
    M6["06 Playing Styles<br/>K-Means & 2D PCA Territories"]
    M7["07 Leaderboards<br/>Podium & Per-90 Standings"]
    M8["08 Shortlist<br/>Kanban Board, Cards & Dossiers"]

    M1 --> M3
    M2 --> M3
    M2 --> M4
    M3 --> M4
    M3 --> M8
    M5 --> M4
    M6 --> M3
```

### 1. `01 Home` — Discovery & Spotlight Hub
- **Interactive Featured Spotlight:** Switch seamlessly across 4 seasonal archetypes (*Creator*, *Finisher*, *Progressor*, *Anchor*) with broadcast cutout stages, sub-role mini-pitch diagrams, league pills, and a live 12-slice percentile pizza preview.
- **Seasonal Spine Spotlights & Scouting Workflows:** High-sample standouts ($\ge 900$ mins) across Forward, Midfield, and Defensive lines plus direct workflow cards into Explorer, Compare, Similar Players, and Playing Styles.
- **Interactive Metric Leaders:** Click-through horizontal bar leaderboard across all 7 dimensions and position cohorts.

### 2. `02 Explore Players` — Multi-Attribute Screening
- **Three View Modes:** Switch persistently between **Cards** (portrait, sub-role pitch SVG, league pill, top-3 percentile bars, `+ Compare` queue toggle), **Table** (streamlined 6-column scouting table), and **Full Matrix** (14-column sortable 7D matrix).
- **Compound Filtering:** Filter across Big 5 competitions, 204 clubs, 101 nationalities, 7 tactical sub-roles, age presets (*U-21*, *U-23*, *Prime 24–29*, *30+*), minutes slider, and primary + secondary attribute thresholds.

### 3. `03 Player Profile` — Broadcast Matchday Dossier
- **Broadcast Hero Stage:** Serves transparent RGBA cutouts (or focal-centered `4:5` portraits / editorial monograms) with a portrait attribution lightbox.
- **12-Slice Percentile Pizza & 7D Radar:** Toggle between the 12-slice domain pizza (with mean percentile hub) and 7D Radar with position peer average overlay.
- **Anatomical 5-Zone Pitch Touch Heatmap:** Visualizes touches across `Def Pen`, `Def 3rd`, `Mid 3rd`, `Att 3rd`, and `Att Pen` on a proportional 2D SVG football pitch.
- **Role-Tailored Metrics, Season Ledger & PDF Export:** Switch between `Per 90 Rates` and `Season Totals`, inspect automated scouting takeaways, queue for comparison, bookmark to shortlist, or export a 2-page PDF Scouting Report.

### 4. `04 Compare` — Head-to-Head Differential Matrix
- **Cross-Page Compare Queue Dock:** Queue 2 to 4 players from Explorer, Leaderboards, Profile, or Similar Players and launch head-to-head comparison in one click.
- **Tale of the Tape & Diverging Deltas:** Displays 7-dimension lead tallies, overlaid 7D radar / grouped bars, baseline-relative diverging delta bars (`±Δ`), CSV matrix export, and 2-page Comparison PDF export.

### 5. `05 Similar Players` — Algorithmic Succession Search
- **7D Cosine Similarity Engine:** Identifies statistical twins on position-standardized 7D attribute vectors with plain-English similarity drivers and tactical differences.
- **Succession Filters:** Scope by `Max Age` (e.g., U21 / U23 replacements), sub-role, league, and club.

### 6. `06 Playing Styles` — Unsupervised Archetype Clustering
- **K-Means & 2D PCA Projection:** Maps 12 empirical tactical archetypes (4 per position group) with translucent 1.45-SD covariance ellipses, empirical `PC1`/`PC2` Pearson axis correlations, an interactive player locator pin, and Archetype DNA radar overlays.

### 7. `07 Leaderboards` — Positional Standings
- **Top-3 Editorial Podium & Distribution Views:** Highlights positional leaders across all 7 dimensions alongside verified per-90 production columns (`Goals/90`, `xG/90`, `G-xG`, `pAdj Defending`, `KP/90`, `xA/90`) and `+ Compare` quick actions.

### 8. `08 Shortlist` — Recruitment Pipeline & Kanban Board
- **Cards, 3-Column Board (Kanban) & Table Views:** Organize targets across *A-List Target*, *Primary Alternative*, and *Monitor / Development* lanes backed by browser `localStorage`.
- **Dossier Exports:** Generate per-player 2-page PDF scouting reports or compile the full shortlist into a recruitment committee CSV dossier.

---

## Advanced Football Analytics Framework

1. **Possession-Adjusted Defending (`pAdj`):** Normalizes defensive counting volumes (`Tkl`, `TklW`, `Int`, `Blocks`, `Clr`, `Recov`) against estimated squad possession share:
   $$\text{pAdj Factor} = \text{clip}\left(\frac{50.0}{100.0 - \text{Possession}_{\text{team}}},\ 0.70,\ 1.45\right)$$
2. **7 Empirical Tactical Sub-Roles:** *Center-Back*, *Full-Back / Wing-Back*, *Defensive Midfielder*, *Central Midfielder*, *Attacking Midfielder*, *Center Forward*, and *Winger*.
3. **Finishing Efficiency & Shot Quality:** Tracks `G - xG` finishing variance and `npxG / Sh` chance quality with explicit zero-shot and zero-contested-aerial guards.

---

## Architecture & Visual Design

- **O(1) In-Memory Indexing:** Precomputed player hash maps and positional benchmark distributions deliver sub-50ms callback responsiveness across all 1,692 players.
- **TOUCHLINE Dark-First Editorial System:** Built on obsidian charcoal surfaces (`#101310`, `#141814`, `#191E19`), `1px` hairline dividers (`#303830`), signature pitch lime (`#B8F34A`), and a 3-font stack (`Instrument Serif` display titles, `Inter` UI prose, `JetBrains Mono` telemetry + tabular numerals).
- **Global Command Palette (`Ctrl+K` / `/`):** Instant client-side search across all 1,692 players, clubs, roles, and routes with keyboard navigation.

---

## Automated Verification Suites

Run the 19-suite unit and integration test harness:
```bash
python scripts/test_suite.py
```

Run the headless Chromium Playwright E2E check (all 8 routes, Spotlight switcher, Pitch Zone Map, Compare Queue Dock, Shortlists Kanban Board, `Ctrl+K`, URL sync, Explorer sort, and `390px` mobile layout):
```bash
python scripts/e2e_browser_check.py
```

---

## Local Setup & Launch

1. **Clone repository**
   ```bash
   git clone https://github.com/marmik-7/football-scout-dashboard.git
   cd football-scout-dashboard
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv

   # Windows:
   .venv\Scripts\activate

   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Launch TOUCHLINE**
   ```bash
   python app/app.py
   ```
   Open **`http://127.0.0.1:8050/`** in your browser.
