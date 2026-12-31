# PakBrand AI — Design System

## Mode

**Operate** — Precision product-authentication workspace optimized for rapid scanning, calm clarity, and high trust across desktop and mobile. Public product passports feature a focused **Experience** focal artifact: the ISO/IEC 7810 ID-1 dark navy digital authentication card.

## Color Tokens

All pairs are mathematically verified for WCAG 2.1 AA contrast (≥ 4.5:1 normal text).

### Light Theme (`light`)

| Role | Token | Hex | Notes |
| --- | --- | --- | --- |
| App background | `--ta-bg` | `#F5F7FA` | Soft neutral canvas |
| Primary surface | `--pb-card` | `#FFFFFF` | Cards, panels, inputs, sidebar |
| Secondary surface | `--pb-subtle` | `#F0F3F7` | Table headers, grouped rows, hover |
| Elevated surface | `--pb-elevated` | `#FFFFFF` | Popovers, dialogs, dropdowns |
| Primary text | `--pb-text` | `#101828` | 17.75:1 on white (AAA) |
| Secondary text | `--pb-text-2` | `#475467` | 7.69:1 on white (AAA) |
| Muted text | `--pb-muted` | `#596579` | 5.30:1 on `#F0F3F7` (AA, tuned from `#667085`) |
| Border | `--pb-border` | `#E4E7EC` | Subtle hairline separation |
| Brand accent | `--ta-brand` | `#047857` | Primary buttons, active nav, pass states (5.48:1 w/ white) |
| Brand hover | `--ta-brand-hover` | `#065F46` | Hover / pressed primary state |
| Interactive accent | `--pb-secondary` | `#1D4ED8` | Links, neutral series, info states (6.70:1 on white) |
| Warning | `--pb-warning` | `#92400E` | Incomplete/amber text (6.84:1 on `#FFFBEB`) |
| Danger | `--pb-danger` | `#B42318` | Revoked/suspicious/error text (6.05:1 on `#FEF3F2`) |

### Dark Theme (`dark`)

| Role | Token | Hex | Notes |
| --- | --- | --- | --- |
| App background | `--ta-bg` | `#0B0D10` | Deep neutral graphite canvas |
| Primary surface | `--pb-card` | `#131619` | Primary content & sidebar surface |
| Secondary surface | `--pb-subtle` | `#1A1E23` | Table headers, grouped rows |
| Elevated surface | `--pb-elevated` | `#20252B` | Popovers, dropdowns, modals |
| Primary text | `--pb-text` | `#F5F7FA` | 16.92:1 on `#131619` (AAA) |
| Secondary text | `--pb-text-2` | `#B7BEC9` | 9.70:1 on `#131619` (AAA) |
| Muted text | `--pb-muted` | `#98A2B3` | 7.05:1 on `#131619` (AAA) |
| Border | `--pb-border` | `#2B3038` | Crisp neutral hairline |
| Brand accent | `--ta-brand` | `#34D399` | Active nav, pass state (10.12:1 w/ `#0B0D10` btn text) |
| Brand hover | `--ta-brand-hover` | `#6EE7B7` | Hover / pressed primary state |
| Interactive accent | `--pb-secondary` | `#60A5FA` | Info / interactive accent (7.14:1 on `#131619`) |
| Warning | `--pb-warning` | `#FBBF24` | Incomplete/amber text (10.88:1 on `#131619`) |
| Danger | `--pb-danger` | `#F87171` | Revoked/suspicious/error text (6.56:1 on `#131619`) |

## Typography

- **Primary UI family:** `Inter`, `-apple-system`, `BlinkMacSystemFont`, `'Segoe UI'`, `Roboto`, `sans-serif`
- **Data / identifiers:** `JetBrains Mono`, `ui-monospace`, `SFMono-Regular`, `monospace` (strictly for serials, product IDs, tokens, UIDs, hashes, and code)
- **Scale:**
  - Page heading (`H1`): `28px` (`1.75rem`), weight `600`, tracking `-0.025em`, line-height `1.22`
  - Section heading: `17px–18px` (`1.0625rem–1.125rem`), weight `600`, tracking `-0.015em`
  - Card / panel title: `15px–16px`, weight `600`
  - Body text: `14px–15px` (`0.9rem`), weight `400`, line-height `1.5`
  - Metadata / labels: `12px–13px` (`0.75rem–0.8125rem`), weight `500`
  - Mobile form inputs: minimum `16px` (prevents iOS Safari auto-zoom)
- **Numerals:** `font-variant-numeric: tabular-nums` across all metrics, scores, tables, timestamps, and charts.

## Spacing & Radii

- **Spacing scale:** `4, 8, 12, 16, 20, 24, 32, 40, 48 px`
- **Border radius:** Inputs/buttons `8px`, inline alerts/controls `10px`, panels/tables `12px`, modal/primary container `14px`, pill badges `999px` (only status tags — never inputs or primary buttons).
- **Elevation:** Minimal soft offset shadows (`0 1px 2px rgba(...)`); borders carry primary separation. No neon glows, glass blur decoration, or one-sided accent bars on rounded containers.

## Motion

- Button hover & press feedback: `140ms cubic-bezier(0.2, 0.8, 0.2, 1)`
- Surface / border transitions: `200ms ease`
- Subtle NFC radar / active scan pulse: active **only** while waiting or processing real work.
- Respects `@media (prefers-reduced-motion: reduce)`.

## Component Rules

- **No nested cards** — structure interior content with hairline dividers, spacing, and subtle tint instead of card-inside-card boxes.
- **No one-sided accent stripes** on rounded cards/alerts — use full tinted hairline borders paired with status icon and label.
- **No fake HTML buttons** — every interactive control uses native Streamlit widgets or `st.download_button`.
- **Single-line / unindented HTML** via `html_block()` helper to prevent CommonMark code-block leaks in `st.markdown`.
- **QR quiet zone:** Every rendered QR code sits on pure `#FFFFFF` with explicit 4-module border in both themes.
- **Brand icons:** Consistent 1.75px stroke Lucide-style vector SVGs throughout; zero emojis in navigation or buttons.
