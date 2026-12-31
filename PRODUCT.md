# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Brand Manufacturers & Administrators:** Register packaged products, capture multi-angle photos, issue Ed25519-signed QR codes and NFC identities, export printable ISO/IEC 7810 ID-1 authentication cards, monitor verification history, investigate suspicious scans, and revoke compromised units.
- **Retail Consumers & Field Inspectors:** Verify packaged FMCG products on desktop or mobile (including iPhone via signed NDEF URLs and camera/uploaded QR codes) and inspect clear pass, incomplete, warning, or suspicious outcomes without technical jargon.

## Product Purpose

PakBrand AI provides a secure, multi-factor product authentication workspace combining real computer-vision packaging inspection (YOLOv8n + MobileNetV3 Large cosine kNN with per-class calibrated thresholds), Ed25519-signed QR codes, SQLite registry verification, and NDEF/simulated/PC-SC NFC identity workflows. Success means a first-time user can immediately identify what product is being verified, which factors were checked, what evidence is missing, and what action to take next.

## Positioning

Unlike QR-only trackers or uncalibrated visual classifiers, PakBrand AI enforces a deterministic priority decision engine where cryptographic failures, revoked serials, product mismatches, and visual anomalies are never masked by passing secondary factors. Every limitation (cross-product visual matching vs. true counterfeit detection, static NDEF URL copyability, and software NFC simulation) is surfaced honestly.

## Operating Context

- Local Streamlit web server accessible on desktop browsers and mobile devices over Wi-Fi LAN (`http://<lan-ip>:8501`).
- Public verification routes (`?verify=`, `?nfc=`, `?product_id=`) open in a focused consumer shell without administrator navigation.
- CPU-only local inference; no external API uploads of product imagery or keys.

## Capabilities and Constraints

- Existing Python + Streamlit + SQLite + PyTorch/Ultralytics + ReportLab + Plotly stack is preserved.
- Trained models (`best.pt`, `mobilenet_features.pt`, `reference_features.pt`, `thresholds.json`, `config.json`) must not be retrained or modified.
  - YOLOv8n (`imgsz=416`, `conf=0.25`, `iou=0.50`)
  - MobileNetV3 Large (960-dim embeddings, 1,320 reference vectors, 11 classes, k=5 cosine similarity)
- Separate cryptographic tokens for QR (`PB1`/`PB2`) and NFC (`N1`).
- Research & Methodology section is excluded from user-facing navigation and screens; evaluation artifacts remain preserved under `assets/reports/`.

## Brand Commitments

- Name: **PakBrand AI**
- Tagline: *Verify with Confidence.*
- Original minimal vector mark combining scan-frame corners, subtle shield geometry, and verification check.
- Emerald primary accent reserved strictly for brand identity, primary actions, active navigation, and passed verification states.

## Evidence on Hand

- Real evaluation artifacts in `assets/reports/` (615 test images, 1,320 train images, 385 val images, 6,776 cross-product visual matching comparisons).
- Existing SQLite registry database (`data/pakbrand.db`), Ed25519 signing keys (`keys/`), and sample uploads (`data/uploads/`).
- No physical NFC hardware attached in this environment; hardware tap verification stays marked as untested until performed with physical tags/readers.

## Product Principles

1. **Evidence first:** Never fabricate metrics, percentage trends, AI scores, or hardware detections.
2. **Honest assurance:** Clearly distinguish valid signatures, registry records, visual matching, and simulated checks.
3. **Calm precision:** Restrained hierarchy, progressive disclosure for model internals, and clear next actions.
4. **Universal access:** Full keyboard focus, WCAG AA+ contrast in both light and dark themes, and mobile-first touch targets (44px).
5. **Security by default:** Parameterized SQL, strict HTML escaping, isolated public routes, and server-side image validation.

## Accessibility & Inclusion

- Target WCAG 2.1 AA contrast across all text, placeholders, borders, focus rings, and interactive states (verified ≥4.5:1 for normal text in both light and dark modes).
- Minimum 44 × 44 CSS px touch targets for primary interactive controls and 16px minimum mobile input text size (prevents iOS auto-zoom).
- Respect `prefers-reduced-motion` while retaining clear state transitions.
- Never convey verification status by color alone — pair every status with text and iconography.
