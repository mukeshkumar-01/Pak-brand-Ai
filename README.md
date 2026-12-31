# PakBrand AI

**A Secure AI-Based Multi-Factor Framework for Brand Authentication**  
*Verify with Confidence.*

- **University:** Iqra University  
- **Developer:** Muhammad Saad  
- **Level:** Graduate-Level Research Project  

---

## Overview

PakBrand AI is an end-to-end brand authentication platform that combines **real computer vision inference**, **explainable AI**, **cryptographic QR authentication**, **SQLite persistence**, **clearly labelled NFC simulation**, and a **deterministic multi-factor decision engine** inside an enterprise-grade Streamlit interface.

### Key Capabilities
1. **Real AI Object Detection (YOLOv8n):** Detects and localizes 11 Pakistani retail FMCG product lines (`416px`, `conf=0.25`, `iou=0.50`, CPU inference). Multi-product images allow interactive bounding-box selection.
2. **Visual Similarity Verification (MobileNetV3 Large):** Extracts L2-normalized **960-dimensional** embeddings from RGB product crops (`classifier = nn.Identity()`, ImageNet V2 preprocessing) and computes mean **top-5 cosine similarity** against 1,320 reference vectors (120/class).
3. **Product-Specific Threshold Calibration:** Compares similarity against full-precision per-class **5th-percentile** thresholds to distinguish `Visual Match`, `Visual Anomaly`, and `Unknown Product`.
4. **Genuine Explainable AI (Grad-CAM):** Computes gradients of the actual top-5 cosine similarity score with respect to MobileNetV3 Large's final convolutional feature map — never artificial heatmaps.
5. **Ed25519 Signed QR Authentication:** Generates and validates compact, versioned, URL-free tokens (`PB1.<payload>.<signature>`). Detects 1-bit tampering, rejects unknown signers, blocks external URLs, and tracks repeat scans.
6. **NFC Simulation Mode:** Clearly labelled software demonstration of NFC tag binding, invalid/mismatched/unavailable tag states, and fallback when a QR code is physically unreadable.
7. **Deterministic Multi-Factor Decision Engine:** Priority-ordered rules ensure forged QR codes, revoked serials, class mismatches, and visual anomalies are never masked.
8. **ReportLab PDF Reports & Printable Labels:** Downloads complete verification audit reports and print-ready signed QR labels.
9. **Enterprise Analytics & Research Defence Modules:** Live SQLite dashboard metrics plus interactive Plotly evaluation charts loaded directly from `assets/reports/`.

---

## Supported Product Classes (11)
`Fresher Guava` · `Islamabad Tea` · `Kolson Slanty` · `LU Candi` · `LU Prince` · `Meezan Ultra Rich Tea` · `Shezan Apple` · `Sooper` · `Super Crisp` · `Supreme Tea` · `Tapal Danedar`

---

## Quick Start (Windows)

### Option A — Automated Setup & One-Click Launch
```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
.\run.bat
```

### Option B — Manual Run
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The application opens at `http://localhost:8501`.

On first visit to **Product Registration** or **Settings**, create your initial Administrator account securely in the UI (stored using salted PBKDF2-HMAC-SHA256 with 260,000 iterations — no hardcoded default passwords).

---

## Running Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Project Structure
```
PakBrandAI/
├── app.py                          # Main Streamlit entrypoint
├── config/settings.py              # Paths, constants, secret loader
├── services/
│   ├── ai_engine.py                # YOLOv8n + MobileNetV3 + cosine kNN + Grad-CAM
│   ├── database.py                 # SQLite schema (9 tables), PBKDF2 auth, audit logs
│   ├── qr_service.py               # Ed25519 key lifecycle, PB1 signing & OpenCV decoder
│   ├── nfc_service.py              # Labelled NFC Simulation Mode
│   ├── decision_engine.py          # Deterministic multi-factor verdict logic
│   ├── analytics_service.py        # Reads assets/reports/ CSV/JSON/SVG artifacts
│   └── report_service.py           # ReportLab PDF reports & QR labels
├── ui/
│   ├── theme.py                    # TailAdmin V2.0 Light & Dark CSS + Outfit font + SVG icons
│   ├── components.py               # KPI cards, factor cards, auth gate, banners
│   └── pages/                      # All 10 navigation pages
├── assets/                         # Extracted from PakBrand_AI_Final.zip
├── tests/                          # Pytest test suite
├── docs/                           # Deployment, Demo & Testing guides
├── .streamlit/                     # Theme & secrets.toml.example
├── requirements.txt
├── packages.txt
├── setup.ps1
└── run.bat
```

---

## Scientific & Security Disclaimers
- **Counterfeit Evaluation Disclosure:** The reported **97.95%** MobileNetV3 accuracy measures *cross-product visual matching* (6,776 comparisons across 11 product classes). Independently verified physical counterfeit samples were not part of the dataset.
- **Authenticity Guarantee:** A copied QR code, visual similarity score, or simulated NFC event alone is not conclusive proof of physical authenticity.
- **NFC Simulation Notice:** NFC verification is a software simulation for academic demonstration, not hardware cryptographic authentication.
- **Secrets Hygiene:** Private Ed25519 keys (`keys/*.pem`), local SQLite databases (`data/*.db`), and `.streamlit/secrets.toml` are excluded via `.gitignore`.
