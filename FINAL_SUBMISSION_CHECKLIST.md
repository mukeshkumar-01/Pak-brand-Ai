# PakBrand AI — Final Submission Checklist

**Date:** 2026-12-31  
**Project:** PakBrand AI  
**Local Launch URL:** `http://localhost:8501`  
**Mobile LAN URL (same Wi-Fi):** `http://192.168.0.20:8501`  

---

## Launch Instructions
```powershell
cd C:\Users\HP\Desktop\PakBrandAI
.\run.bat
```
Or directly via Python virtual environment:
```powershell
cd C:\Users\HP\Desktop\PakBrandAI
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

---

## Pre-Submission Verification Checklist
- [x] Recoverable backup created at `C:\Users\HP\Desktop\PakBrandAI_backup_20261231`
- [x] Original trained models preserved untouched (`assets/models/best.pt`, `mobilenet_features.pt`, `reference_features.pt`, `thresholds.json`, `assets/config.json`)
- [x] SQLite database preserved (`data/pakbrand.db`, zero fabricated products)
- [x] Private signing key gitignored and never exposed in UI (`keys/ed25519_private.pem`)
- [x] **Research & Methodology** removed from UI, sidebar, and routing (underlying research artifacts preserved in `assets/reports/` and `docs/`)
- [x] Exact Light (`#F6F8FB` / `#047857`) & Dark (`#090D14` / `#34D399`) themes verified WCAG AA/AAA
- [x] 3-group, 9-item sidebar verified + public mobile passport mode hides admin sidebar
- [x] Zero raw HTML blocks, zero overlapping `Deploy` button, dark selectbox chevron & sidebar toggle verified
- [x] `21 / 21` `pytest` tests passing
- [x] `12 / 12` E2E scenarios passing (isolated DB, real AI inference)
- [x] `16 / 16` responsive viewports passing (`0px` horizontal overflow)
- [x] `21` verified screenshots saved in `SCREENSHOTS/`
- [x] Deliverables generated:
  - `QA_REPORT.md`
  - `RESPONSIVE_TEST_REPORT.md`
  - `FUNCTIONAL_TEST_REPORT.md`
  - `UI_CHANGELOG.md`
  - `SCREENSHOTS/`
  - `FINAL_SUBMISSION_CHECKLIST.md`

---

## Live Demonstration Steps (Before Presenting)
1. Ensure laptop and **iPhone 14 Pro** are connected to the same Wi-Fi network.
2. Open **Settings → General**, click **Use LAN URL** (`http://192.168.0.20:8501`), and verify phone connection with the test QR code. *(Allow inbound TCP port `8501` in Windows Firewall on Private networks if needed.)*
3. Sign in (or create initial admin account on **Add Product** / **Settings → Account**).
4. Walk through: **Add Product (4-step wizard)** → **Product Passport & ID-1 Card** → **QR Scanner** → **Verify Product (real YOLOv8n + MobileNetV3 + Grad-CAM)** → **NFC Scanner (URL + Simulation)** → **AI Analytics** → **Dark / Light toggle**.
5. Disclose honestly during Q&A:
   - `97.95%` MobileNetV3 accuracy = cross-product visual matching (6,776 comparisons), not verified counterfeit detection.
   - Static NDEF NFC URLs verify the registry record/signature, not cryptographic hardware authentication.
   - Physical NFC tag tap testing requires physical NTAG hardware.
