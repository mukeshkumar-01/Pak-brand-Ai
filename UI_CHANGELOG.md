# PakBrand AI — UI Redesign Changelog

**Date:** 2026-12-31  
**Design Direction:** Minimal enterprise aesthetic (Linear, Stripe, Apple, Vercel)

---

## 1. Design System (`ui/theme.py`, `.streamlit/config.toml`)
- Adopted `Inter` typography with reliable system fallback, crisp `8px` spacing grid, `10–14px` radii, subtle shadows, and minimum **`16px` mobile input font-size**.
- Implemented new exact **Light Theme** (`#F6F8FB` bg, `#FFFFFF` surface, `#101828` text, `#475467` secondary, `#E4E7EC` border, `#047857` emerald accent, `#2563EB` secondary) and **Dark Theme** (`#090D14` bg, `#111827` surface, `#182230` elevated, `#F8FAFC` text, `#AAB6C5` secondary, `#283548` border, `#34D399` emerald accent with `#090D14` button text, `#60A5FA` secondary).
- Added shared `style_plotly_fig()` helper so every Plotly chart adapts cleanly across Light and Dark themes.
- Fixed Dark Mode selectbox dropdown & chevron rectangle, invisible sidebar toggle icon (`<<` / `>>`), single-layer alerts, expander headers, and pure-white `#FFFFFF` QR quiet zones with `#475467` captions.
- Hidden Streamlit `Deploy` toolbar button overlapping top-right actions on desktop and mobile.
- Enforced minimum `44px` mobile touch targets including file uploader `Upload` buttons.

## 2. Reusable Components (`ui/components.py`)
- Added `render_step_indicator()` (3-step and 4-step workflows) and `render_empty_state()`.
- Fixed `render_page_header()` to emit compact single-line HTML (eliminated Markdown `</div>` code block bug on 7 pages).
- Streamlined `render_admin_auth_gate()`, `render_nfc_simulation_banner()`, `render_iphone_nfc_instructions()`, and `render_copy_button()` (emerald accent, crisp copy feedback).

## 3. Navigation & Sidebar (`app.py`)
- Created compact original geometric **PakBrand** shield logo SVG + `PakBrand AI` wordmark.
- Grouped sidebar into **3 sections / 9 items**:
  - `MAIN`: Dashboard, Verify Product, Add Product, Product Registry
  - `VERIFICATION`: QR Scanner, NFC Scanner, Verification History
  - `MANAGEMENT`: AI Analytics, Settings
- Removed **Research & Methodology** and **Digital Product Cards** from sidebar (cards remain inside `Product Registry → Authentication Cards`).
- Removed tagline clutter, `"Defense Build"`, university/developer credits from operational screens.
- Enabled **public passport mode** (`hide_sidebar=True`) on `?product_id=`, `?verify=`, and `?nfc=` links when not signed in as admin.

## 4. Page-by-Page Redesign & Copy Cleanup
- **Dashboard (`ui/pages/dashboard.py`):** 4 compact live SQLite KPI cards, `+ Add Product` primary & `Verify Product` secondary CTAs, `Verification Activity` chart (clean categorical date ticks), `Status Distribution` donut (outside readable labels), `Recent Verifications` table, `Quick Actions`, minimal empty states.
- **Verify Product (`ui/pages/verify_product.py`):** 3-step indicator (`Product → QR / NFC → Result`), 2-column desktop workspace, single-column mobile flow, `Verify Another` clean session reset, Grad-CAM & similarity charts tucked into optional expanders, strict file size/empty/corrupted upload guards.
- **Add Product (`ui/pages/add_product.py`):** 4-step wizard (`Details → Images → QR & NFC → Review`), state preservation between steps, inline validation, rerun-safe idempotency token, automatic redirect to `?product_id=`.
- **Digital Product Passport (`ui/pages/digital_product_page.py`):** Clean consumer passport layout, hidden admin sidebar/controls in public mode, white QR box, card preview expander, copy/download/PDF/PNG/print/verify actions.
- **Mobile NFC View (`ui/pages/nfc_verify_page.py`):** Ultra-clean mobile-first landing view for `/?nfc=` with clear static-URL disclosure and Reference vs Hardware UID distinction.
- **Product Registry (`ui/pages/product_registry.py`) & Cards (`ui/pages/digital_cards.py`):** Combined into `Products` + `Authentication Cards` tabs; desktop table auto-switches to mobile cards below `640px`.
- **QR Scanner / NFC Scanner / Verification History / AI Analytics / Settings:** Concise purposeful copy, zero file paths or academic essays on consumer surfaces, zero raw exception traces.
