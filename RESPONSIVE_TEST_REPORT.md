# PakBrand AI — Responsive & Theme Test Report

**Date:** 2026-12-31  
**Tooling:** Built-in Chromium webview viewport emulation  
**Note:** Browser emulation only — physical iPhone 14 Pro Safari, Firefox, and standalone WebKit engines were **not** executed.

---

## 1. Horizontal Overflow Sweep (Dashboard, Light Mode)
Measured `html`, `body`, `[data-testid="stAppViewContainer"]`, `main`, and visible content block bounding boxes against viewport width across all **16** viewports (15 sizes + landscape):

| Category | Viewport | `html` / `main` Width | Max Block Right Edge | Page-Level Overflow |
|---|---|---:|---:|---|
| Mobile | `320 × 568` | 320px | 298px | **PASS** (0px) |
| Mobile | `360 × 800` | 360px | 338px | **PASS** (0px) |
| Mobile | `375 × 667` | 375px | 353px | **PASS** (0px) |
| Mobile | `390 × 844` | 390px | 368px | **PASS** (0px) |
| Mobile (iPhone 14 Pro) | `393 × 852` | 393px | 371px | **PASS** (0px) |
| Mobile | `430 × 932` | 430px | 404px | **PASS** (0px) |
| Tablet | `768 × 1024` | 768px / 767px | 742px | **PASS** (0px) |
| Tablet | `820 × 1180` | 820px / 819px | 790px | **PASS** (0px) |
| Tablet | `1024 × 768` | 1024px / 1023px | 994px | **PASS** (0px) |
| Laptop | `1280 × 720` | 1280px / 1279px | 1238px | **PASS** (0px) |
| Laptop | `1366 × 768` | 1366px / 1365px | 1306px | **PASS** (0px) |
| Laptop | `1440 × 900` | 1440px / 1439px | 1343px | **PASS** (0px) |
| Laptop | `1536 × 864` | 1536px / 1535px | 1391px | **PASS** (0px) |
| Desktop | `1920 × 1080` | 1920px / 1919px | 1583px | **PASS** (0px) |
| Desktop | `2560 × 1440` | 2560px / 2559px | 1908px | **PASS** (0px) |
| Landscape | `852 × 393` | 852px / 851px | 822px | **PASS** (0px) |

*Note: On `320×568` and `393×852`, wide Dashboard tables scroll cleanly inside `.pb-table-wrap` (`overflow-x: auto`) without expanding the viewport. Product Registry switches to native mobile card blocks (`.pb-mobile-cards`) at `≤ 640px`.*

---

## 2. Mobile Touch Targets & Navigation (`393 × 852`)
- Dashboard CTAs (`+ Add Product`, `Verify Product`, all Quick Actions): **`44px` height** — PASS
- Verify Product primary `Verify Product` button: **`338 × 44px`** — PASS
- Verify Product file uploader `Upload` button: **`91.9 × 44px`** (fixed from `40px`) — PASS
- Mobile inputs: minimum **`16px` font-size** enforced in CSS to prevent iOS Safari auto-zoom — PASS
- Sidebar hamburger expand/collapse: verified working in both Light and Dark modes (dark `<<` / `>>` icon fixed) — PASS
- Public NFC route (`/?nfc=N1.FAKE0000.BADSIG` at `393×852`): admin sidebar completely hidden (`[data-testid="stSidebar"]` count = `0`) — PASS

---

## 3. WCAG AA/AAA Theme Contrast Verification

### Light Theme (`#F6F8FB` / `#FFFFFF` / `#101828` / `#475467` / `#047857` / `#2563EB`)
| Pair | Colors | Ratio | Rating |
|---|---|---:|---|
| Primary text / Background | `#101828` on `#F6F8FB` | **16.68:1** | AAA |
| Primary text / Surface | `#101828` on `#FFFFFF` | **17.75:1** | AAA |
| Secondary text / Background | `#475467` on `#F6F8FB` | **7.23:1** | AAA |
| Secondary text / Surface | `#475467` on `#FFFFFF` | **7.69:1** | AAA |
| Button text / Primary | `#FFFFFF` on `#047857` | **5.48:1** | AA |
| Secondary accent / Surface | `#2563EB` on `#FFFFFF` | **5.17:1** | AA |
| Warning / Surface | `#B45309` on `#FFFFFF` | **5.02:1** | AA |
| Error / Surface | `#B42318` on `#FFFFFF` | **6.57:1** | AA |

### Dark Theme (`#090D14` / `#111827` / `#182230` / `#F8FAFC` / `#AAB6C5` / `#34D399` / `#60A5FA`)
| Pair | Colors | Ratio | Rating |
|---|---|---:|---|
| Primary text / Background | `#F8FAFC` on `#090D14` | **18.60:1** | AAA |
| Primary text / Surface | `#F8FAFC` on `#111827` | **16.96:1** | AAA |
| Secondary text / Background | `#AAB6C5` on `#090D14` | **9.46:1** | AAA |
| Secondary text / Surface | `#AAB6C5` on `#111827` | **8.62:1** | AAA |
| Button text / Primary | `#090D14` on `#34D399` | **10.12:1** | AAA |
| Primary accent / Surface | `#34D399` on `#111827` | **9.23:1** | AAA |
| Secondary accent / Surface | `#60A5FA` on `#111827` | **6.98:1** | AA |
| Warning / Surface | `#FBBF24` on `#111827` | **10.63:1** | AAA |
| Error / Surface | `#FB7185` on `#111827` | **6.59:1** | AA |

QR code previews retain pure `#FFFFFF` quiet zones with `#475467` captions across both themes.

---

## 4. Captured Visual Evidence (`SCREENSHOTS/`)
21 screenshots saved covering Desktop Light (all 9 pages + cards + Settings QR), Desktop Dark (Dashboard, Verify Product, NFC Dropdown, AI Analytics, Detection, Settings QR), Mobile Light/Dark (`393×852`), and the public mobile NFC route.
