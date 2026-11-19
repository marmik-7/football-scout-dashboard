# PRODUCT DESIGN SYSTEM

**Stage:** Stage 1 — Inspect, Research & Plan (No Code Modified)  
**Product Identity:** `TOUCHLINE` (pending approval)  
**Design Posture:** Dark-first, hybrid editorial + analytical, minimal data density, refined rather than decorated.

---

## 1. Design Principles & Explicit Restraints

1. **Surface Hierarchy Without Box Stacking:** Separate sections with **tonal surface shifts** (`#101310` → `#191E19` → `#202720`) and crisp `1px` hairline dividers (`#303830`), rather than nesting cards inside bordered boxes inside accordions.
2. **Signature Accent Discipline:** Reserve `#B8F34A` strictly for **primary CTAs, active navigation state, elite performance indicators, and key focal accents**—never wash entire backgrounds or decorative borders in lime.
3. **Explicit Anti-Patterns (Forbidden):**
   - No background gradients or mesh fills on cards or hero banners.
   - No glowing drop shadows (`box-shadow` with accent colors).
   - No glassmorphism (`backdrop-filter: blur(...)` on panels/headers).
   - No decorative emojis or icon clutter in titles/headers.
   - No colored `border-left: 3px solid ...` or `border-top: 2px solid ...` status stripes on prose boxes.
   - No generic 4-column SaaS KPI counter cards at the top of pages.
   - No rounded pill bloat (`border-radius` stays sharp-editorial: `4px`–`6px` for containers, `2px`–`4px` for tags/buttons).

---

## 2. Colour Palette & Semantic Tokens

### 2.1 Core Surface & Ink Tokens (Refined from Locked Direction)

| Token Name | Hex / Value | Role | Usage |
| --- | --- | --- | --- |
| `--tl-bg` | `#101310` | Canvas Background | Main application background |
| `--tl-bg-rail` | `#141814` | Sidebar & Top Bar | Persistent navigation rail and top header (subtle contrast step from canvas) |
| `--tl-surface` | `#191E19` | Primary Surface | Editorial cards, tables, chart containers, hero panels |
| `--tl-surface-elevated` | `#202720` | Elevated Surface | Hover rows, active tabs, dropdown menus, modals, inset wells |
| `--tl-surface-interactive` | `#273027` | Active Hover | Button/option hover state |
| `--tl-accent` | `#B8F34A` | Signature Accent | Primary CTAs, active nav indicator, key focal metrics, Elite tier |
| `--tl-accent-hover` | `#C7F66D` | Accent Hover | Hover state for primary lime buttons |
| `--tl-accent-dim` | `rgba(184, 243, 74, 0.12)` | Subtle Accent Tint | Active nav background, subtle highlight pill |
| `--tl-accent-border` | `rgba(184, 243, 74, 0.32)` | Accent Hairline | Focus ring, active selection outline |
| `--tl-ink-on-accent` | `#101310` | Dark Ink on Lime | Mandatory text color inside filled `#B8F34A` buttons/badges (13.5:1 contrast) |
| `--tl-text-primary` | `#F0F2EB` | Primary Ink | Headlines, player names, primary values |
| `--tl-text-secondary` | `#C2C8BE` | Body Prose Ink | Scouting summaries, readable editorial copy, table secondary cells |
| `--tl-text-muted` | `#969D94` | Metadata Ink | Labels, units, timestamps, axis ticks, table headers |
| `--tl-border` | `#303830` | Primary Hairline | Structural `1px` borders and horizontal section rules |
| `--tl-border-subtle` | `#232A23` | Inset Hairline | Table row separators, internal grid dividers |

> **Contrast Check:** `#F0F2EB` on `#101310` achieves ~16.1:1 contrast; `#969D94` on `#191E19` achieves ~6.1:1 (WCAG AA compliant even for small `11px` labels); `#B8F34A` on `#101310` achieves ~13.6:1.

### 2.2 Semantic Data & Percentile Spectrum (Harmonized with Warm Charcoal + Lime)

Avoid jarring neon RGB/Tailwind defaults (`#38BDF8` / `#F43F5E` / `#10B981`). Use a restrained, editorial data palette:

| Tier / Role | Percentile Range | Color Hex | Usage |
| --- | --- | --- | --- |
| **Elite** | `90 – 100` | `#B8F34A` (Signature Lime) | Elite percentile bars, top-tier indicators |
| **Strong** | `75 – 89` | `#6CD4A0` (Pitch Sage) | Above-average / high-tier bars |
| **Average** | `50 – 74` | `#969D94` (Muted Stone) | Cohort median range |
| **Below Avg** | `25 – 49` | `#D9A441` (Warm Ochre) | Developing / watch-out indicator |
| **Low** | `0 – 24` | `#CF6A6A` (Muted Terracotta) | Low percentile / negative delta |

### 2.3 Multi-Player Comparison & Cluster Palette (Colorblind-Safe, Dark-Optimized)
Used for up to 4 players in Comparison and 4 clusters in Playing Styles:
1. `#B8F34A` — Pitch Lime (Baseline / Cluster 0)
2. `#6EC4DB` — Muted Ice Blue (Target #1 / Cluster 1)
3. `#E5A94C` — Warm Amber (Target #2 / Cluster 2)
4. `#C88AD8` — Soft Plum (Target #3 / Cluster 3)

### 2.4 Theme Policy (Dark-First)
- **Default & Primary Experience:** Dark-first (`#101310` canvas).
- **Light Mode Decision (for Approval):** Recommend **locking Dark-first as the canonical product experience** (removing the header theme switcher to eliminate dual-theme contrast compromises and focus 100% craft on the dark charcoal + lime visual language), *or* retaining a refined warm-stone Light mode (`#F4F5F0` / `#FFFFFF` / `#3F6212`) only if explicitly requested.

---

## 3. Typography System

### 3.1 Font Stack
- **Display / Editorial Titles:** `Instrument Serif` (or `Barlow Condensed`, pending Brand Decision) + `Inter` fallback.
- **UI, Tables & Prose:** `Inter` (`-apple-system, BlinkMacSystemFont, sans-serif`) + `"Twemoji Country Flags"` for cross-platform flag rendering.
- **Numerical Alignment:** `font-variant-numeric: tabular-nums` enforced on all table numbers, ranks, ages, minutes, per-90 rates, and percentiles (with optional `JetBrains Mono` for compact telemetry tags).

### 3.2 Type Scale & Hierarchy

| Role | Size | Weight | Line Height | Tracking | Usage |
| --- | --- | --- | --- | --- | --- |
| **Hero Display** | `36px – 42px` (desktop) / `28px` (mobile) | `600–700` | `1.05` | `-0.025em` | Player Profile name, Homepage featured headline |
| **Page Title (H1)** | `24px – 26px` | `700` | `1.15` | `-0.02em` | Route masthead titles |
| **Section Title (H2)** | `16px – 18px` | `600` | `1.25` | `-0.015em` | Band & module headings |
| **Card / Block Title (H3)** | `14px` | `600` | `1.3` | `-0.01em` | Sub-panels, archetype titles |
| **Body / Analysis Prose** | `13.5px – 14px` | `400` | `1.6` | `0` | Scouting explanations, playing style descriptions |
| **Table & Control Text** | `12.5px – 13px` | `500` | `1.35` | `0` | Table rows, dropdowns, inputs |
| **Micro Label / Eyebrow** | `10.5px – 11px` | `600` | `1.2` | `+0.08em` | Uppercase section kickers, table headers (`#969D94`) |

---

## 4. Spacing, Grid & Shell Dimensions

- **Base Scale:** `4px` micro-step, `8px` standard grid (`8, 12, 16, 24, 32, 40, 48`).
- **Sidebar Navigation:**
  - Desktop (`>= 768px`): `240px` expanded width (`64px` collapsed icon rail).
  - Mobile (`< 768px`): Slide-over navigation drawer triggered from header hamburger; auto-closes on navigation.
- **Top Utility Bar:** `56px` height, `#141814` background, `1px solid #303830` bottom border. Contains: Mobile menu / Rail toggle, active route context, global player search (`/`), and Shortlist link pill.
- **Content Canvas:** Centered container with `max-width: 1380px`, horizontal padding `24px` (desktop) / `16px` (mobile), vertical gap `32px` between major editorial bands (generous breathing room to prevent claustrophobic density).
- **Grid Breakpoints:**
  - `1440px+` (Desktop): Full 12-column asymmetric splits (`4/8`, `5/7`, `7/5`).
  - `1024px` (Laptop): Use `md`/`lg` (`992px`+) splits so dual-pane workspaces (`Profile`, `Comparison`, `Similar`, `Rankings`) remain side-by-side instead of prematurely stacking at `xl` (`1408px`).
  - `768px` (Tablet): 2-column compact grids for cards/filters; full-width stacked primary chart + table.
  - `390px` (Mobile): Single-column vertical rhythm, `16px` gutters, card-style or horizontal-scroll-safe tables, full-width search access.

---

## 5. Component Standards

### 5.1 Surfaces & Cards
- **Primary Surface (`.tl-surface`):** `background: #191E19`, `border: 1px solid #303830`, `border-radius: 6px`, `padding: 20px–24px`.
- **Editorial Band (`.tl-band`):** Borderless on `#101310` separated by `border-top: 1px solid #303830` and `padding-top: 24px`—preferred for stacked editorial sections to reduce visual boxiness.
- **Hover State:** Subtle border shift `#303830` → `#465246` (no `translateY` bounce on large cards).

### 5.2 Buttons & Interactive Controls
- **Primary Action:** Solid `#B8F34A` fill, `#101310` text (`font-weight: 600`), `radius: 4px`, `height: 36px`. Hover: `#C7F66D`.
- **Secondary Action:** `#202720` background, `1px solid #303830` border, `#F0F2EB` text. Hover: `#273027` + `#465246` border.
- **Subtle / Link Action:** Transparent background, `#C2C8BE` text, hover `#B8F34A`.
- **Segmented Controls (e.g., `Per-90` / `Totals`, `Pizza` / `Radar`):** `#141814` track, `1px solid #303830`, active pill `#202720` with `#F0F2EB` text (or subtle `#B8F34A` underline/text).

### 5.3 Inputs, Filters & Modals
- **Inputs & Selects:** `#141814` background, `1px solid #303830`, `height: 36px`, `radius: 4px`, focus border `#B8F34A` (no wide glowing box-shadow).
- **Filter Toolbars:** Maximum 4–5 visible controls inline; secondary constraints housed in a clean collapsible drawer (`More Filters`) showing an accurate count of *actually active* filters (e.g., `Filters` when 0 active, `Filters · 2` when 2 active).
- **Modals:** `#191E19` background, `1px solid #303830`, `radius: 6px`, `rgba(10, 12, 10, 0.78)` overlay without heavy blur.

### 5.4 Tables
- **Header:** Transparent or `#191E19`, `10.5px` uppercase `#969D94`, `border-bottom: 1px solid #303830`. Active sort column highlighted in `#B8F34A`.
- **Rows:** `48px–54px` comfortable row height, `border-bottom: 1px solid #232A23`, hover `#202720`.
- **Density Rule:** **Max 6–7 columns in default views** (never 14–16 columns by default). Advanced multi-metric views remain accessible via explicit toggle (`Compact` / `Full Metrics`).
- **Clear Units:** Column headers must always indicate units (`Goals / 90`, `xG / 90`, `Pass %`, `pAdj / 90`, `Pct`).

### 5.5 Badges & Tags
- **Restraint Rule:** Maximum 2–3 badges per card/row. Use muted surface pills (`#202720` bg, `#303830` border, `#C2C8BE` text) for metadata (`Center-Back`, `Premier League`), reserving colored tints strictly for semantic status (`Limited Sample <900m` in warm ochre `#D9A441`, `Elite 90+` in `#B8F34A`).

### 5.6 Loading & Empty States
- **Empty States:** Centered `#191E19` container with `1px dashed #303830`, concise explanation of why no players matched, and clear recovery hint (no cartoonish emojis).
- **Loading States:** Muted `#202720` skeleton placeholders or Dash `dcc.Loading` with `#B8F34A` minimal spinner.

---

## 6. Player Portrait System Rules

Inspection of the 1,390 local portraits confirmed a **vertical portrait orientation** (median `180×256px`, W/H ratio `0.71`).

1. **Banish Tiny Circular Avatars:** Never render `rounded-full` circular cutouts that slice heads/ears or look like chat avatars.
2. **Adopt `4:5` (or `3:4`) Editorial Portrait Frames:**
   - **Player Profile Hero:** `176×220px` (desktop) / `128×160px` (mobile), `border-radius: 6px`, `1px solid #303830`, `#202720` matte backdrop, `object-fit: cover; object-position: center 15%`.
   - **Featured Discovery / Podium Cards:** `88×110px` or `72×90px` vertical frame.
   - **Table Identity Cells:** `36×45px` subtle vertical rounded-rectangle (`4px` radius)—fits comfortably in a `54px` row while preserving natural head-and-shoulders framing.
3. **Upscaling Guardrail:** Because source JPGs max out at `256px` height, **never display portraits taller than `240px`** so photos remain crisp and unpixelated.
4. **Placeholder Treatment (`placeholder.svg`):** Redesign the placeholder silhouette to match `#202720` background and `#465246` muted charcoal silhouette (removing the current cool slate `#94A3B8` circle).
5. **Attribution Preservation:** Keep Wikimedia photographer & license metadata in the `title` tooltip (`render_player_portrait`).

---

## 7. Data Visualization & Chart Standards

Every Plotly chart across the platform must follow these 5 rules:
1. **Mandatory Anatomy:** Clear descriptive title + concise plain-English subtitle explaining the scale and cohort + explicit units on axes/hover + visible `50th` percentile peer median reference line.
2. **Understandable Hover Tooltips:** Include *Metric Name*, *Raw Rate/Value with Unit*, and *Positional Percentile Rank* (`e.g., 0.85 goals/90 • 98th percentile among Forwards`).
3. **Palette Integrity:** Transparent `paper_bgcolor` & `plot_bgcolor`; gridlines `#232A23`; axis labels `#969D94`; primary data `#B8F34A` / semantic tier colors.
4. **Pizza Chart (12-Slice) Standards:** Keep 3 clear tactical domains with muted, harmonious dark-mode fills:
   - Attacking: `#E07A5F` (Warm Coral/Terracotta) or `#E5A94C` (Warm Amber)
   - Possession & Creation: `#6EC4DB` (Muted Sky)
   - Defending & Physical: `#B8F34A` (Signature Lime)
   - Thin `#101310` radial dividers (`1.5px`) and a clean central hub (`hole=0.16`).
5. **No Clipped Legends or Overlapping Ticks:** Maintain `angularaxis.rotation=90`, radial ticks at `angle=75` (`0, 25, 50, 75, 100`), and `automargin=True` wrapped in `.scout-chart-container` for `ResizeObserver` responsiveness.

