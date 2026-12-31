# Testing & Final QA Report — PakBrand AI

**Project:** PakBrand AI — *A Secure AI-Based Multi-Factor Framework for Brand Authentication*  
**University / Developer:** Iqra University · Muhammad Saad  
**Date:** 2026-12-31  
**Environment:** Windows · Python 3.12.10 (`.venv`) · CPU Inference  

---

## 1. Navigation & Scope Cleanup (Phase 1)
- Removed **Research & Methodology** from sidebar navigation, routing, internal links, and user-facing references. Underlying research artifacts (`assets/reports/`, `docs/`) and **AI Analytics** remain fully intact.
- Consolidated duplicate items into **10 unique pages**:
  1. `Dashboard`
  2. `Add Product`
  3. `Product Registry`
  4. `Digital Product Cards`
  5. `Verify Product`
  6. `QR Scanner`
  7. `NFC Scanner` *(includes `NFC Scan & URL Verify` and `Simulation Demo Scenarios` tabs)*
  8. `Verification History`
  9. `AI Analytics`
  10. `Settings`
- Removed development labels (`"Defense Build"` → `"Enterprise Brand Security"`), stale nav names, emojis, and unbalanced `<div class="pb-card">` HTML wrappers around Streamlit widgets (replaced with native `st.container(border=True)`).

---

## 2. Centralized Design System & WCAG AA/AAA Contrast Audit (Phases 2–3)

### Light Theme (`#F6F8FC` / `#FFFFFF` / `#101828` / `#475467` / `#155EEF`)
| Pair | Colors | Contrast | WCAG |
|---|---|---:|---|
| Primary Text / Background | `#101828` on `#F6F8FC` | **16.69:1** | AAA |
| Primary Text / Surface | `#101828` on `#FFFFFF` | **17.75:1** | AAA |
| Secondary Text / Background | `#475467` on `#F6F8FC` | **7.23:1** | AAA |
| Secondary Text / Surface | `#475467` on `#FFFFFF` | **7.69:1** | AAA |
| Primary Button Text / Accent | `#FFFFFF` on `#155EEF` | **5.41:1** | AA |
| Success / Surface | `#067647` on `#FFFFFF` | **5.69:1** | AA |
| Warning / Surface | `#B54708` on `#FFFFFF` | **5.43:1** | AA |
| Error / Surface | `#B42318` on `#FFFFFF` | **6.57:1** | AA |

### Dark Theme (`#080E1A` / `#111B2E` / `#172338` / `#F8FAFC` / `#CBD5E1` / `#60A5FA`)
| Pair | Colors | Contrast | WCAG |
|---|---|---:|---|
| Primary Text / Background | `#F8FAFC` on `#080E1A` | **18.45:1** | AAA |
| Primary Text / Surface | `#F8FAFC` on `#111B2E` | **16.45:1** | AAA |
| Secondary Text / Background | `#CBD5E1` on `#080E1A` | **13.00:1** | AAA |
| Secondary Text / Surface | `#CBD5E1` on `#111B2E` | **11.59:1** | AAA |
| Primary Button Text / Accent | `#080E1A` on `#60A5FA` | **7.59:1** | AAA |
| Accent Text / Surface | `#60A5FA` on `#111B2E` | **6.77:1** | AA |
| Success / Surface | `#34D399` on `#111B2E` | **8.95:1** | AAA |
| Warning / Surface | `#FBBF24` on `#111B2E` | **10.31:1** | AAA |
| Error / Surface | `#FB7185` on `#111B2E` | **6.40:1** | AA |

*Note: Standard `#FFFFFF` on `#60A5FA` is only `2.54:1` (FAIL), so primary buttons in Dark Mode intentionally use `#080E1A` text (`7.59:1 AAA`). QR preview images preserve pure `#FFFFFF` quiet zones with `#475467` captions in both themes.*

---

## 3. Automated Testing Results

### `pytest` Suite
Command: `.\.venv\Scripts\python.exe -m pytest -v --tb=short`  
Result: **21 passed, 0 failed** (`72.86s`)
- AI Engine (5 tests): model loading/compatibility, ImageNet V2 preprocessing & L2 norm, exact cosine k-NN (`k=5`), unknown product handling, real-batch YOLOv8n + MobileNetV3 + Grad-CAM.
- Startup & Navigation (2 tests): compile check, clean import, 10 unique `NAV_ITEMS`, `"Research & Methodology"` absent.
- Database & Simulated NFC (2 tests): PBKDF2 hashing, settings, registration, duplicate scans, revocation.
- Identity Module & Cards (2 tests): transactional registration, ID-1 card PNG/PDF/QR generation & OpenCV decode, PC/SC graceful fallback.
- iPhone 14 Pro NDEF NFC (3 tests): compact `N1` token fits NTAG213 (`126` NDEF bytes `<= 144B`), separate from QR `PB2`, canonical base64url check, duplicate physical UID blocked, `/?nfc=` route rendering & logging.
- QR & Decision Engine (4 tests): Ed25519 sign/decode/verify, tamper/wrong-key rejection, external-URL blocking, all deterministic rules.
- Reports & Analytics (3 tests): ReportLab verification PDF, printable QR label PDF, real CSV/JSON report loading.

### Phase 5 Functional Audit (`qa_functional_audit.py`, isolated temp SQLite DB)
Result: **11 passed, 0 failed**
- Empty DB KPIs strictly zero
- NFC & physical UID validators
- Multi-image registration + iPhone NDEF NFC (`126B`)
- Duplicate physical UID prevention + custom product (`ai_supported=False`)
- SQLite persistence across reopened connection
- ISO/IEC 7810 ID-1 cards (`1011×638` PNGs, PDF, QR SVG) + OpenCV QR decode off Front PNG
- QR reissue (`superseded`), tampering rejection, external-URL blocking, duplicate scan counter, revocation
- NFC `N1` lifecycle, masking, and simulation fallback decision rule
- Product Registry search, brand filter, and CSV export
- `AppTest` sweep of all 10 pages × 2 themes (20 renders) + session state persistence
- Dynamic query-param routes (`?product_id=` valid/invalid, `?nfc=` invalid)

### Compile Check
- **42 / 42** Python files compiled with **0 failures**.

---

## 4. Live Browser QA & 16-Viewport Responsive Audit (Chromium WebView Emulation)
- **Horizontal overflow (`scrollWidth == innerWidth`):** **16 / 16 PASS** (`0px` overflow across `320×568`, `360×800`, `375×667`, `390×844`, `393×852`, `414×896`, `430×932`, `768×1024`, `820×1180`, `1024×768`, `1280×720`, `1366×768`, `1440×900`, `1536×864`, `1920×1080`, `2560×1440`, plus `/?nfc=N1.FAKE0000.BADSIG` at `393×852`).
- **Console errors:** `0` across all pages.
- **Visual defects caught and resolved:**
  1. `stFormSubmitButton` (`Sign In as Administrator`) dark text on `#155EEF` in Light Mode → fixed via `[kind="primaryFormSubmit"]` rules.
  2. Dark Mode `st.info` / `st.warning` white text on pale backgrounds → fixed with explicit dark tinted alert rules and single borders.
  3. Dark Mode `st.expander` header white bar → fixed via `details > summary` styling.
  4. Dark Mode Plotly black titles/axes/ticks/legends → fixed via shared `style_plotly_fig(fig, palette)` helper across `dashboard.py`, `ai_analytics.py`, and `verify_product.py`.
  5. Dark Mode `Settings` QR caption faint gray → fixed via `[data-testid="stImageCaption"] * { color: #475467 !important; }`.
  6. Dark Mode selectbox popup menu & right chevron → styled `[role="listbox"]`, `[data-baseweb="select"] *`, and `button[aria-label="Open"]`.
  7. Mobile button touch target height (`41px` → **`44px`** verified at `393×852` and `768×1024`) and tablet button truncation (`Quick V...` → full `Quick Verify` & `Add Product`).
  8. Product Registry refactored to a responsive scrollable HTML table with inline thumbnails and clickable Product ID links.

---

## 5. Honest Scope & Hardware Testing Limitations
- **Cross-browser engines:** Browser verification was performed in **Chromium webview emulation** only. Standalone Playwright Firefox and WebKit engines were not executed.
- **Physical mobile & NFC hardware:** Physical **iPhone 14 Pro** Safari tap testing, physical **NTAG213/215/216** tag writing via NFC Tools, and physical **USB PC/SC reader** card taps were **not** performed (hardware pending). Do not treat these as hardware-verified until tested with physical tags/phone.
- **Streamlit initial mobile sidebar behavior:** On a brand-new tab opened directly at `393×852`, Streamlit may render the sidebar overlay expanded on initial hydration (resizing collapses it cleanly; users can tap the collapse button).
- **Security & evaluation scope:**
  - MobileNetV3's `97.95%` accuracy measures **cross-product visual matching** (6,776 comparisons), not verified real-world counterfeit detection.
  - Static NDEF NFC URLs can be copied onto another tag; opening a signed NFC URL verifies the database record and Ed25519 signature, **not** cryptographic hardware authentication.
