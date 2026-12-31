"""Tests for ReportLab PDF reports, printable QR labels, and analytics report loader."""

from __future__ import annotations

from PIL import Image

from services.analytics_service import load_all_reports
from services.qr_service import QRAuthService
from services.report_service import (
    generate_printable_qr_label_pdf,
    generate_verification_pdf,
)


def test_verification_pdf_generation() -> None:
    sample_img = Image.new("RGB", (200, 200), color=(16, 185, 129))
    pdf = generate_verification_pdf(
        verification_uid="VER-TEST-001",
        timestamp="2026-12-30T15:00:00Z",
        detected_class="Tapal Danedar",
        detection_confidence=0.97,
        visual_similarity=0.9012,
        threshold_used=0.8529,
        similarity_margin=0.0483,
        visual_status="Visual Match",
        qr_status="Valid Signed QR",
        nfc_status="Not Used",
        database_status="Active Record",
        decision_label="Visual and QR Checks Passed",
        severity="success",
        explanation="All visual and cryptographic checks passed.",
        reasons=["Visual match verified.", "Ed25519 signature verified."],
        warnings=[],
        serial_number="PB-TEST-001",
        product_image=sample_img,
        heatmap_image=sample_img,
        top5_scores=[0.91, 0.90, 0.90, 0.89, 0.89],
    )
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 2000


def test_printable_qr_label_pdf(qr_service: QRAuthService) -> None:
    signed = qr_service.sign_product_identity(
        serial_number="PB-LABEL-001",
        product_id=1,
        ai_class_name="Sooper",
        batch_number="B1",
        manufacturing_date="2026-12-01",
    )
    qr_png = qr_service.generate_qr_png_bytes(signed["payload_string"])
    pdf = generate_printable_qr_label_pdf(
        unit={
            "serial_number": "PB-LABEL-001",
            "product_name": "Sooper Family Pack",
            "brand_name": "Peek Freans",
            "ai_class_name": "Sooper",
            "manufacturer_name": "EBM",
            "batch_number": "B1",
            "manufacturing_date": "2026-12-01",
            "expiry_date": "2027-12-01",
        },
        qr_png_bytes=qr_png,
        public_key_fingerprint=signed["public_key_fingerprint"],
    )
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1500


def test_analytics_reports_loaded_from_assets() -> None:
    reports = load_all_reports()
    assert not reports["results_df"].empty
    assert len(reports["results_df"]) == 15
    assert not reports["calibration_df"].empty
    assert len(reports["calibration_df"]) == 11
    assert not reports["visual_test_df"].empty
    assert len(reports["visual_test_df"]) == 11
    assert reports["visual_cm"]["total"] == 6776
    assert reports["final_cm"] is not None
    assert reports["final_cm"]["ground_truth_instances"] == 616
