# PakBrand AI — Final QA Report

**Date:** 2026-12-31  
**Environment:** Windows · Python 3.12.10 (`.venv`) · CPU Inference  
**Local URL:** `http://localhost:8501`  
**Mobile Wi-Fi / LAN URL:** `http://192.168.0.20:8501`  
**Backup Location:** `C:\Users\HP\Desktop\PakBrandAI_backup_20261231`  

---

## Executive Summary
PakBrand AI underwent a full visual redesign (Linear/Stripe/Apple/Vercel minimal aesthetic), content cleanup, Light/Dark theme overhaul, 9-item grouped sidebar consolidation, public mobile-first Product Passport mode, 12-scenario E2E audit, `pytest` verification, and Chromium multi-viewport visual QA.

| Metric | Count |
|---|---:|
| Pages redesigned | **11** (9 sidebar views + public Product Passport + mobile NFC route) |
| Automated `pytest` tests | **21 / 21 PASSED** (`49.99s`) |
| E2E scenarios (isolated DB, real AI) | **12 / 12 PASSED** |
| AppTest Light × Dark renders | **18 / 18 PASSED** (0 exceptions, 0 banned strings) |
| WCAG AA/AAA palette pairs | **20 / 20 PASSED** (`10` Light + `10` Dark) |
| Responsive viewports verified | **16 / 16 PASS** (0px page-level horizontal overflow) |
| Verified screenshots saved | **21** in `SCREENSHOTS/` |
| Failed tests (final) | **0** |
| Skipped / hardware-blocked tests | **3** (physical iPhone 14 Pro tap, physical NTAG write, physical USB PC/SC tap) |

---

## Real AI Inference Verification
- **YOLOv8n (`best.pt`, 416px, conf 0.25, IoU 0.50, CPU):** Verified on real product tile from `assets/reports/Final_Evaluation/val_batch0_labels.jpg` (`LU Candi`, confidence `0.957`).
- **MobileNetV3 Large (`mobilenet_features.pt`, 960-dim L2-norm, k=5 cosine similarity):** Similarity `0.8497` vs threshold `0.7496` → **`Visual Match`**.
- **Explainable AI (Grad-CAM):** Genuine convolutional gradient overlay generated (`gradcam_overlay is not None`).
- **Unknown / Edge Inputs:** Blank `416×416` and `1×1` images return `Unknown Product` → `UNKNOWN_PRODUCT`; corrupted and empty bytes fail gracefully without exposing raw stack traces.
- **Evaluation Scope:** `97.95%` accuracy reported in AI Analytics reflects cross-product visual matching (6,776 comparisons), **not** verified real-world counterfeit detection.

---

## QR & NFC Verification Results
- **QR (Ed25519 `PB2` / legacy `PB1`):** Signed LAN URL generated (no `localhost` when configured to LAN IP), rendered onto ISO/IEC 7810 ID-1 PNG (`1011×638`), decoded directly off the card Front PNG via OpenCV, and verified cryptographically. Tampering, external URLs, wrong-product mismatch, revocation, and reissue superseding all pass.
- **NFC (`N1` NDEF URL + Simulation Mode):** Separate Ed25519 `N1` token fits NTAG213 (`126` NDEF bytes `≤ 144B`). Valid, invalid, revoked, and superseded tokens tested. Opening `/?nfc=` in public mode hides the admin sidebar completely. Simulation mode remains clearly labelled throughout.

---

## Bugs Discovered & Fixed During QA
1. **Raw `</div>` code block beneath `<h1>` on 7 pages** (`render_page_header()` blank line + 4-space indentation interpreted as Markdown code block) → replaced with compact single-line HTML in `ui/components.py`.
2. **Dark Mode white rectangle behind selectbox right chevron icon** → fixed by targeting `[data-testid="stSelectbox"] button` and transparent descendants in `ui/theme.py` (verified dark in `SCREENSHOTS/desktop_dark_03_nfc_dropdown.png`).
3. **Dark Mode invisible sidebar collapse/expand (`<<` / `>>`) icon** → forced `color`/`fill`/`stroke` on all button descendants in `ui/theme.py`.
4. **Streamlit `Deploy` button overlapping `Verify Product` & mobile header** → hidden via `.stAppDeployButton` / `[data-testid="stToolbarActions"]`.
5. **Sidebar group labels & `Guest / Public` touching borders** → increased vertical spacing in `app.py` and `ui/theme.py`.
6. **Dashboard `Status Distribution` donut low contrast & `Verification Activity` `23:59:59.9996` date tick** → moved donut labels outside with theme text color and set `xaxis=dict(type="category")`.
7. **Mobile `Upload` button height (`40px` → `44px`)** → enforced `min-height: 44px` inside `@media (max-width: 768px)`.
8. **E2E `S03` test-script missing required argument (`qr_status`)** → fixed and re-ran (`12/12 PASSED`).

---

## Remaining Honest Limitations
- **Physical hardware pending:** Physical **iPhone 14 Pro** Safari taps, physical **NTAG213/215/216** sticker programming via NFC Tools, and physical **USB PC/SC reader** taps were not performed.
- **Browser engines:** Automated browser QA ran in **Chromium webview emulation** only (WebKit/Firefox standalone engines not executed).
- **Non-blocking minor note:** Toggling **Dark** from the sidebar while already viewing `Settings → General` does not automatically update the separate `Theme` radio widget inside `Settings` until page revisit.
- **Security model:** Static NDEF NFC URLs can be copied; opening a signed NFC URL verifies the registry record and signature only, not cryptographic hardware authentication.
