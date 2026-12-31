# PakBrand AI — Functional & E2E Test Report

**Date:** 2026-12-31  
**Python:** 3.12.10 (`.venv`)  
**Database Isolation:** All mutation and E2E tests ran against temporary SQLite databases (`PAKBRAND_DB_PATH`). Production `data/pakbrand.db` retains zero fabricated product rows.

---

## 1. Automated `pytest` Suite — **21 / 21 PASSED (`49.99s`)**
| Module | Test Case | Status |
|---|---|---|
| `test_ai_engine.py` | `test_model_loading_and_compatibility` | PASS |
| `test_ai_engine.py` | `test_preprocessing_and_embedding_norm` | PASS |
| `test_ai_engine.py` | `test_cosine_similarity_exact_formula` | PASS |
| `test_ai_engine.py` | `test_unknown_product_handling` | PASS |
| `test_ai_engine.py` | `test_gradcam_and_inference_on_real_product_batch` | PASS |
| `test_app_startup.py` | `test_all_python_modules_compile` | PASS |
| `test_app_startup.py` | `test_app_imports_cleanly` (9 items, 3 groups, no Research & Methodology) | PASS |
| `test_database_and_nfc.py` | `test_user_auth_hashing_and_settings` | PASS |
| `test_database_and_nfc.py` | `test_registration_duplicate_scans_and_revocation` | PASS |
| `test_identity_module.py` | `test_complete_kolson_registration_card_qr_and_nfc` | PASS |
| `test_identity_module.py` | `test_pcsc_nfc_status_and_helpers` | PASS |
| `test_iphone_ndef_nfc.py` | `test_iphone_ndef_token_fits_ntag213_and_separates_from_qr` | PASS |
| `test_iphone_ndef_nfc.py` | `test_duplicate_physical_uid_rejected_and_validator` | PASS |
| `test_iphone_ndef_nfc.py` | `test_nfc_query_param_route_renders_and_logs` | PASS |
| `test_qr_and_decision.py` | `test_qr_sign_generate_decode_verify` | PASS |
| `test_qr_and_decision.py` | `test_qr_tamper_and_wrong_key_rejected` | PASS |
| `test_qr_and_decision.py` | `test_qr_blocks_external_urls` | PASS |
| `test_qr_and_decision.py` | `test_decision_engine_all_rules` | PASS |
| `test_reports.py` | `test_verification_pdf_generation` | PASS |
| `test_reports.py` | `test_printable_qr_label_pdf` | PASS |
| `test_reports.py` | `test_analytics_reports_loaded_from_assets` | PASS |

---

## 2. 12-Scenario End-to-End Audit — **12 / 12 PASSED**
| # | Scenario | Result | Observed Evidence |
|---|---|---|---|
| S01 | Register product, QR, passport, card PDF & verify | **PASS** | `PKB-000001`, LAN QR (no `localhost`) decoded off Front PNG & verified, PDF `169,318B` |
| S02 | Real YOLOv8n + MobileNetV3 + Grad-CAM | **PASS** | `LU Candi`, conf `0.957`, sim `0.8497`, thr `0.7496` → `Visual Match`, overlay generated |
| S03 | Unsupported product → Unknown/inconclusive | **PASS** | `detected=Unknown Product`, `decision=UNKNOWN_PRODUCT` |
| S04 | Valid QR belonging to different product | **PASS** | `decision=PRODUCT_MISMATCH` (`Product Mismatch`) |
| S05 | Invalid / modified QR rejected | **PASS** | `Invalid QR Signature`, `decision=INVALID_QR` |
| S06 | Revoke product & re-verify | **PASS** | `nfc_status=unit_revoked`, `decision=REVOKED_SERIAL` |
| S07 | NFC reference valid, invalid & revoked URL | **PASS** | Valid pass, fake rejected (`not_found`), revoked rejected (`revoked`) |
| S08 | Theme toggle preserves state & results | **PASS** | Light → Dark preserved session state, 0 exceptions |
| S09 | Restart persistence (DB + keys + QR) | **PASS** | Same key fingerprint `7B98E88FF5F0CEB6`, product & QR persisted |
| S10 | Mobile QR & NFC URL query-param routing | **PASS** | Both `?verify=` and `?nfc=` rendered cleanly |
| S11 | Malformed, empty & `1×1` edge images | **PASS** | All handled gracefully without crash |
| S12 | Session isolation across two products | **PASS** | Zero cross-session data leak between `PKB-000001` and `PKB-000002` |

---

## 3. UI Content & Interactive Inventory Check
- **AppTest sweep (`new_wcag_check.py`):** **18 / 18 renders** (9 pages × Light & Dark) passed with zero exceptions and zero banned strings (`Research & Methodology`, `Defense Build`, `Iqra University`, `Muhammad Saad`, `Welcome to the advanced`).
- **Interactive controls exercised:** All 9 sidebar navigation items, `Dark`/`Light` toggle, `Sign In` / `Admin` auth gate, Dashboard CTAs & Quick Actions, Verify Product stepper/upload/expanders/buttons, Add Product 4-step wizard validation & rerun-safe submit token, Product Registry tabs/search/filters/pagination/CSV, Authentication Cards preview/exports, QR Scanner 4 modes, NFC Scanner 2 tabs & dark selectbox dropdowns, Verification History tabs/filters/PDF, AI Analytics 3 tabs & Plotly charts, Settings LAN URL/test QR/security diagnostics.
- **Physical hardware skipped (honest status):** USB PC/SC reader card tap, physical NTAG213/215/216 tag writing, and physical iPhone 14 Pro Safari tap remain untested until physical hardware arrives.
