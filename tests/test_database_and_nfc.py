"""Tests for SQLite persistence, password hashing, revocation, duplicate scans, and NFC simulation."""

from __future__ import annotations

from services.database import DatabaseService
from services.nfc_service import NFCSimulationService
from services.qr_service import QRAuthService


def test_user_auth_hashing_and_settings(temp_db: DatabaseService) -> None:
    assert temp_db.has_admin() is False
    uid = temp_db.create_user("admin1", "Test Admin", "StrongPass!123", role="admin")
    assert uid > 0
    assert temp_db.has_admin() is True

    # Ensure plaintext password is never stored
    users = temp_db.list_users()
    assert "password_hash" not in users[0]

    assert temp_db.authenticate_user("admin1", "WrongPass") is None
    user = temp_db.authenticate_user("admin1", "StrongPass!123")
    assert user is not None and user["role"] == "admin"

    assert temp_db.change_user_password(uid, "WrongCurrent", "NewPass!456") is False
    assert temp_db.change_user_password(uid, "StrongPass!123", "NewPass!456") is True
    assert temp_db.authenticate_user("admin1", "NewPass!456") is not None

    temp_db.set_setting("theme_mode", "light")
    assert temp_db.get_setting("theme_mode") == "light"


def test_registration_duplicate_scans_and_revocation(
    temp_db: DatabaseService, qr_service: QRAuthService, nfc_service: NFCSimulationService
) -> None:
    unit = temp_db.register_product_unit(
        product_name="Tapal Danedar 450g",
        brand_name="Tapal Tea",
        manufacturer_name="Tapal Tea Pvt Ltd",
        ai_class_name="Tapal Danedar",
        category="Tea & Hot Beverages",
        serial_number="PB-TEST-UNIT-001",
        batch_number="B-2026-12",
        manufacturing_date="2026-12-01",
        expiry_date="2027-12-01",
    )
    signed = qr_service.sign_product_identity(
        serial_number=unit["serial_number"],
        product_id=int(unit["product_id"]),
        ai_class_name=unit["ai_class_name"],
        batch_number=unit["batch_number"],
        manufacturing_date=unit["manufacturing_date"],
        expiry_date=unit["expiry_date"],
    )
    temp_db.attach_qr_code(
        product_unit_id=int(unit["unit_id"]),
        payload_version=1,
        nonce=signed["nonce"],
        payload_string=signed["payload_string"],
        signature_b64=signed["signature_b64"],
        public_key_fingerprint=signed["public_key_fingerprint"],
    )

    assert temp_db.increment_qr_scan(int(unit["unit_id"])) == 1
    assert temp_db.increment_qr_scan(int(unit["unit_id"])) == 2

    # NFC Simulation checks
    tag = nfc_service.register_simulated_tag(product_unit_id=int(unit["unit_id"]), tag_reference="NFC-SIM-UNIT1")
    assert tag["is_simulated"] == 1

    ok_res = nfc_service.verify_simulated_tag(tag_reference="NFC-SIM-UNIT1", scenario="normal", expected_class="Tapal Danedar")
    assert ok_res.matched is True and ok_res.status == "Simulated NFC Match"

    inv_res = nfc_service.verify_simulated_tag(tag_reference="NFC-SIM-UNIT1", scenario="invalid")
    assert inv_res.matched is False and inv_res.status == "Simulated Invalid Tag"

    mis_res = nfc_service.verify_simulated_tag(tag_reference="NFC-SIM-UNIT1", scenario="normal", expected_class="Sooper")
    assert mis_res.matched is False and mis_res.status == "Simulated Product Mismatch"

    unav_res = nfc_service.verify_simulated_tag(tag_reference="NFC-SIM-UNIT1", scenario="unavailable")
    assert unav_res.matched is False and unav_res.status == "Unavailable"

    # Log verification & check dashboard aggregation
    temp_db.log_verification(
        {
            "product_unit_id": int(unit["unit_id"]),
            "serial_number": unit["serial_number"],
            "detected_class": "Tapal Danedar",
            "detection_confidence": 0.96,
            "visual_similarity": 0.91,
            "threshold_used": 0.8529,
            "similarity_margin": 0.0571,
            "visual_status": "Visual Match",
            "qr_status": "Valid Signed QR",
            "nfc_status": "Simulated NFC Match",
            "database_status": "Active Record",
            "decision_code": "CHECKS_PASSED",
            "decision_label": "Visual and QR Checks Passed",
            "severity": "warning",
            "explanation": "Duplicate scan check",
            "is_duplicate_scan": True,
            "scan_number": 2,
        }
    )
    stats = temp_db.get_dashboard_stats()
    assert stats["total_registered_products"] == 1
    assert stats["total_verifications"] == 1
    assert stats["passed_verifications"] == 1
    assert stats["suspicious_events"] >= 1  # duplicate scan logged

    # Revoke unit and confirm status propagation
    assert temp_db.update_unit_status(int(unit["unit_id"]), "revoked", reason="Test recall", actor_username="admin")
    fetched = temp_db.get_unit_by_serial("PB-TEST-UNIT-001")
    assert fetched is not None and fetched["status"] == "revoked"
    rev_nfc = nfc_service.verify_simulated_tag(tag_reference="NFC-SIM-UNIT1", scenario="normal")
    assert rev_nfc.status == "Simulated Tag Revoked"
