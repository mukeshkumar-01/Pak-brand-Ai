"""Tests for Ed25519 QR signing/verification, URL blocking, and deterministic decision engine."""

from __future__ import annotations

from services.decision_engine import DecisionInput, evaluate_verification
from services.qr_service import QRAuthService


def test_qr_sign_generate_decode_verify(qr_service: QRAuthService) -> None:
    signed = qr_service.sign_product_identity(
        serial_number="PB-20261230-TEST01",
        product_id=1,
        ai_class_name="Tapal Danedar",
        batch_number="BATCH-01",
        manufacturing_date="2026-12-01",
        expiry_date="2027-12-01",
    )
    token = signed["payload_string"]
    assert token.startswith("PB1.")

    # Verify raw string
    ver = qr_service.verify_payload_string(token)
    assert ver.valid is True
    assert ver.status == "Valid Signed QR"
    assert ver.payload is not None
    assert ver.payload["serial"] == "PB-20261230-TEST01"
    assert ver.payload["cls"] == "Tapal Danedar"

    # Generate QR PNG -> decode with OpenCV -> verify again
    img = qr_service.generate_qr_image(token, box_size=8, border=4)
    decoded = qr_service.decode_qr_from_image(img)
    assert decoded == token
    ver2 = qr_service.verify_payload_string(decoded)
    assert ver2.valid is True


def test_qr_tamper_and_wrong_key_rejected(qr_service: QRAuthService) -> None:
    signed = qr_service.sign_product_identity(
        serial_number="PB-20261230-TAMPER",
        product_id=2,
        ai_class_name="Sooper",
        batch_number="B2",
        manufacturing_date="2026-10-01",
    )
    parts = signed["payload_string"].split(".")
    # Flip a character in the payload segment
    payload_seg = parts[1]
    flipped = ("A" if payload_seg[5] != "A" else "B")
    tampered = f"{parts[0]}.{payload_seg[:5]}{flipped}{payload_seg[6:]}.{parts[2]}"
    res = qr_service.verify_payload_string(tampered)
    assert res.valid is False
    assert res.status == "Invalid QR Signature"

    # Different keypair must reject valid token from first keypair
    other_qr = QRAuthService(ephemeral=True)
    res_other = other_qr.verify_payload_string(signed["payload_string"])
    assert res_other.valid is False
    assert res_other.status == "Invalid QR Signature"


def test_qr_blocks_external_urls(qr_service: QRAuthService) -> None:
    for url in ("https://example.com/fake", "http://phish.test", "javascript:alert(1)"):
        res = qr_service.verify_payload_string(url)
        assert res.valid is False
        assert res.status == "External URL Blocked"
        assert res.is_url_blocked is True


def test_decision_engine_all_rules() -> None:
    # 1. Full pass
    d_pass = evaluate_verification(
        DecisionInput("Tapal Danedar", "Visual Match", "Valid Signed QR", "Tapal Danedar", "Not Used", "", "Active Record")
    )
    assert d_pass.decision_code == "CHECKS_PASSED"
    assert d_pass.severity == "success"

    # 2. Duplicate scan warning
    d_dup = evaluate_verification(
        DecisionInput("Tapal Danedar", "Visual Match", "Valid Signed QR", "Tapal Danedar", "Not Used", "", "Active Record", True, 3)
    )
    assert d_dup.decision_code == "CHECKS_PASSED"
    assert d_dup.severity == "warning"
    assert len(d_dup.warnings) == 1

    # 3. NFC fallback when QR unreadable
    d_nfc = evaluate_verification(
        DecisionInput("Sooper", "Visual Match", "Unreadable QR", "", "Simulated NFC Match", "Sooper", "Active Record")
    )
    assert d_nfc.decision_code == "INCOMPLETE_NFC_FALLBACK"
    assert d_nfc.severity == "warning"

    # 4. Visual anomaly
    d_anom = evaluate_verification(
        DecisionInput("Sooper", "Visual Anomaly", "Valid Signed QR", "Sooper", "Not Used", "", "Active Record")
    )
    assert d_anom.decision_code == "VISUAL_ANOMALY"
    assert d_anom.severity == "danger"

    # 5. Invalid QR signature
    d_inv = evaluate_verification(
        DecisionInput("Sooper", "Visual Match", "Invalid QR Signature", "", "Not Used", "", "Not Checked")
    )
    assert d_inv.decision_code == "INVALID_QR"

    # 6. Revoked serial
    d_rev = evaluate_verification(
        DecisionInput("Sooper", "Visual Match", "Valid Signed QR", "Sooper", "Not Used", "", "Revoked")
    )
    assert d_rev.decision_code == "REVOKED_SERIAL"

    # 7. Product mismatch
    d_mis = evaluate_verification(
        DecisionInput("LU Candi", "Visual Match", "Valid Signed QR", "Sooper", "Not Used", "", "Active Record")
    )
    assert d_mis.decision_code == "PRODUCT_MISMATCH"

    # 8. Unknown product
    d_unk = evaluate_verification(
        DecisionInput("Unknown Product", "Unknown Product", "Not Provided")
    )
    assert d_unk.decision_code == "UNKNOWN_PRODUCT"

    # 9. Missing evidence
    d_inc = evaluate_verification(
        DecisionInput("Sooper", "Visual Match", "Not Provided")
    )
    assert d_inc.decision_code == "INCOMPLETE"
