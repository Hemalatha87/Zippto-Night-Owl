# Zippto Night Owl — Design System

**Theme:** *Premium Night-Tech Analytics*  
**Status:** Design specification only. Dashboard implementation is deferred until data audit and analysis are complete.

---

## 1. Design Philosophy

Zippto Night Owl examines late-night order profitability with executive clarity. The interface should feel like a modern night-operations command deck—deep, calm, high-contrast, and refined—while avoiding generic black-white-blue dashboard templates.

**Core Principles**
- **Clarity first:** Every color encodes meaning (profitability, risk, cost, or category). Never decorate for decoration's sake.
- **Depth without clutter:** Layered midnight surfaces, subtle glassmorphism, and generous whitespace establish hierarchy.
- **Executive scannability:** Top-level KPIs lead; diagnostic breakdowns and methodology sit progressively lower.
- **Motion with purpose:** Lightweight, smooth transitions reinforce state changes without slowing interaction.

---

## 2. Color Palette

### Core Brand & Surface Tokens

| Token | Name | Hex | Usage |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | Deep Midnight Purple | `#0D0A1A` | Primary application background |
| `--bg-surface` | Midnight Plum | `#141026` | Sidebar, section bands, chart canvas |
| `--bg-elevated` | Rich Indigo | `#1C1736` | Elevated panels, modal sheets, dropdowns |
| `--bg-glass` | Frosted Indigo Glass | `rgba(28, 23, 54, 0.58)` | Glassmorphism KPI & filter cards |
| `--border-subtle` | Violet Hairline | `rgba(139, 92, 246, 0.22)` | Card borders, dividers, table rules |
| `--border-active` | Electric Violet Glow | `rgba(139, 92, 246, 0.55)` | Hover/focus outlines and active tabs |

### Accent & Semantic Tokens

| Token | Name | Hex | Semantic Meaning |
| :--- | :--- | :--- | :--- |
| `--accent-violet` | Electric Violet | `#8B5CF6` | Primary brand accent, selected filters, hero lines |
| `--accent-mint` | Neon Mint | `#2EE6A6` | Profitable margins, positive lift, favorable deltas |
| `--accent-amber` | Warm Amber | `#FFB547` | Caution states, break-even zones, cost warnings |
| `--accent-coral` | Coral Pink | `#FF5C8A` | Losses, negative contribution margin, risk alerts |
| `--text-primary` | Lunar White | `#F3F1FF` | Headings, KPI numerals, primary labels |
| `--text-secondary` | Soft Lavender Gray | `#B8B2D8` | Body text, axis labels, descriptions |
| `--text-muted` | Dusk Slate | `#7F78A3` | Footnotes, timestamps, disabled states |

### Gradients

- **Hero Canvas Gradient:** `radial-gradient(circle at 18% 12%, rgba(139, 92, 246, 0.20), transparent 45%), radial-gradient(circle at 85% 20%, rgba(46, 230, 166, 0.10), transparent 40%), #0D0A1A`
- **Primary Accent Gradient:** `linear-gradient(135deg, #8B5CF6 0%, #6366F1 100%)`
- **Profit Highlight Gradient:** `linear-gradient(135deg, #2EE6A6 0%, #16A394 100%)`
- **Loss Highlight Gradient:** `linear-gradient(135deg, #FF5C8A 0%, #FF8A65 100%)`
- **Glass Card Sheen:** `linear-gradient(145deg, rgba(255, 255, 255, 0.06) 0%, rgba(255, 255, 255, 0.01) 100%)`

---

## 3. Typography

- **Display & Headings:** `Plus Jakarta Sans` (weights `600`, `700`) — geometric, modern, crisp at large scales.
- **Body & UI Controls:** `Inter` (weights `400`, `500`, `600`) — exceptional legibility in dense tables and captions.
- **KPI Numerals & Code/Tables:** `JetBrains Mono` or `Inter` with `font-variant-numeric: tabular-nums` so numbers align vertically across rows and animate smoothly.

| Role | Size | Weight | Line Height | Tracking |
| :--- | :--- | :--- | :--- | :--- |
| Page Title | `32px` | `700` | `1.15` | `-0.02em` |
| Section Heading | `20px` | `600` | `1.25` | `-0.01em` |
| KPI Value | `30px` | `700` | `1.10` | `-0.02em` |
| Card Title | `14px` | `600` | `1.35` | `0.01em` |
| Body Copy | `14px` | `400` | `1.55` | `0` |
| Micro / Caption | `12px` | `500` | `1.40` | `0.02em` |

---

## 4. Layout & Information Hierarchy

- **Grid:** 12-column responsive layout with `24px` outer padding (desktop), `16px` gutters, collapsing gracefully to 2-column (tablet) and 1-column (mobile).
- **Navigation:** Collapsible frosted sidebar (`260px`) for global filters (date window, city/zone, order window, experiment arm) and page switching.
- **Vertical Flow (per view):**
  1. Header bar with concise takeaway title, active filter pills, and data-status badge.
  2. KPI strip (3–5 glass cards max per row) featuring animated counters and delta chips.
  3. Primary visual comparison (e.g., hourly margin curve or treatment vs. control).
  4. Secondary diagnostic breakdown (cost waterfall, cohort table, sensitivity view).
  5. Methodology notes & caveats footer.

---

## 5. Components & Glassmorphism

- **Glass Card:**
  - Background: `var(--bg-glass)`
  - Backdrop filter: `blur(14px) saturate(130%)`
  - Border: `1px solid var(--border-subtle)`
  - Border radius: `16px`
  - Shadow: `0 8px 32px rgba(4, 2, 12, 0.45)`
  - Hover state: subtle `translateY(-2px)`, border shifts to `var(--border-active)`, soft violet ambient glow.
- **Delta Chips:** Pill-shaped (`999px`) badges using translucent fills of Neon Mint (`+`), Coral Pink (`-`), or Warm Amber (neutral/mixed).
- **Buttons & Tabs:** Rounded (`10px`) controls; active tab uses the primary violet gradient pill with crisp Lunar White text.
- **Tables:** Compact row height (`40px`), hairline row borders, sticky headers, tabular numerals, right-aligned numeric columns, subtle row hover tint.

---

## 6. Charts & Data Visualization (Plotly)

- **Background:** Transparent plot and paper backgrounds so charts integrate seamlessly inside glass cards.
- **Gridlines:** Minimal horizontal-only dashed gridlines (`rgba(184, 178, 216, 0.12)`).
- **Direct Labeling:** Prefer direct end-labels and concise annotations over heavy legends.
- **Interactive Tooltips:** Dark elevated card (`#1C1736`) with violet border, tabular numerals, unit formatting, and clear series names.
- **Series Order:**
  1. Electric Violet `#8B5CF6`
  2. Neon Mint `#2EE6A6`
  3. Warm Amber `#FFB547`
  4. Coral Pink `#FF5C8A`
  5. Indigo Tint `#6366F1`
  6. Soft Lavender `#B8B2D8`
- **Diverging Margin Scale:** Coral Pink `#FF5C8A` (loss) → Deep Indigo `#2A234B` (break-even) → Neon Mint `#2EE6A6` (profit).

---

## 7. Motion & Micro-Interactions

- **Easing:** `cubic-bezier(0.22, 1, 0.36, 1)` (smooth deceleration).
- **Page/Card Entrance:** Subtle fade + `8px` upward slide (`280–400ms`), staggered `40ms` per KPI card.
- **Animated KPI Counters:** Smooth count-up (`600–850ms`) on initial load or filter change; respects `prefers-reduced-motion`.
- **Hover Effects:** `180ms` transition on border glow, card lift, and chart crosshair highlight.
- **Performance Rule:** Animate only `transform` and `opacity` to stay lightweight in Streamlit.

---

## 8. Accessibility & Quality Guardrails

- Maintain at least WCAG AA contrast (`4.5:1`) for all body text and KPI labels against dark surfaces.
- Never rely on color alone to signal profit vs. loss—pair colors with `+` / `-` signs, directional arrows, or clear text labels.
- Keep chart font sizes ≥ `12px` for readability on standard laptop screens.
- Preserve responsive spacing so cards and charts do not clip at `1280×720` or narrower tablet viewports.
