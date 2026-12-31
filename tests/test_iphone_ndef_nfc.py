"""Tests for iPhone 14 Pro NDEF URL-based physical NFC integration (separate N1 tokens)."""

from __future__ import annotations

import os
import pathlib

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from services.database import DatabaseService
from services.identity_service import IdentityService
from services.pcsc_nfc import validate_physical_uid
from services.qr_service import (
    QRAuthService,
    estimate_ndef_uri_bytes,
    nfc_tag_compatibility,
)


def test_iphone_ndef_token_fits_ntag213_and_separates_from_qr(tmp_path: pathlib.Path) -> None:
    db = DatabaseService(db_path=tmp_path / "ndef.db")
    qr = QRAuthService(private_key_path=tmp_path / "p.pem", public_key_path=tmp_path / "pub.pem")
    ident = IdentityService(db, qr)

    u = ident.register_complete_product(
        product_name="Kolson Slanty",
        brand_name="Kolson",
        manufacturer_name="Continental Snacks",
        category="Snacks",
        batch_number="KOL-NDEF-01",
        manufacturing_date="2026-12-30",
        ai_class_name="Kolson Slanty",
        nfc_mode="iphone_ndef",
        physical_uid="04 a2 3b 9c 12 4e 80",
        base_url="http://10.65.159.73:8501",
    )

    # 1. Distinct Registered NFC Reference vs Physical Hardware UID
    assert u["nfc_ref"] == "PKB-NFC-000001"
    assert u["physical_uid"] == "04:A2:3B:9C:12:4E:80"
    assert u["uid_source"] == "manual_nfc_tools"
    assert u["nfc_mode"] == "iphone_ndef"

    # 2. Separate signed tokens for QR (PB2) and NFC (N1)
    qr_tok = u["payload_string"]
    nfc_tok = u["nfc_signed_token"]
    nfc_url = u["nfc_verification_url"]
    assert qr_tok.startswith("PB2.")
    assert nfc_tok.startswith("N1.")
    assert qr_tok != nfc_tok
    assert nfc_url.startswith("http://10.65.159.73:8501/?nfc=N1.")

    # 3. Fits comfortably inside NTAG213 (144 bytes usable NDEF memory)!
    ndef_size = estimate_ndef_uri_bytes(nfc_url)
    assert ndef_size <= 137, f"NDEF URL too large for NTAG213: {ndef_size} bytes ({nfc_url})"
    assert "NTAG213 (144B) ✓" in nfc_tag_compatibility(ndef_size)

    # 4. Cross-channel token separation: QR token fails NFC verifier & NFC token fails QR verifier
    assert not qr.verify_payload_string(nfc_tok).valid
    assert not ident.resolve_nfc_token_url(qr_tok, allowed_base_url="http://10.65.159.73:8501")["passed"]

    # 5. Valid NFC URL tap succeeds and increments scan count
    res1 = ident.resolve_nfc_token_url(nfc_url, allowed_base_url="http://10.65.159.73:8501", increment_scan=True)
    assert res1["passed"] is True and res1["scan_count"] == 1
    assert res1["unit"]["product_code"] == u["product_code"]
    assert "does NOT prove physical hardware authentication" in res1["message"]

    # 6. Tampered NFC signature rejected
    p0, p1, p2 = nfc_tok.split(".")
    bad_sig = p2[:-1] + ("A" if p2[-1] != "A" else "B")
    res_bad = ident.resolve_nfc_token_url(f"http://10.65.159.73:8501/?nfc={p0}.{p1}.{bad_sig}", allowed_base_url="http://10.65.159.73:8501")
    assert res_bad["passed"] is False and res_bad["status"] == "invalid_signature"

    # 7. Reissue NFC token supersedes old URL while leaving QR token active!
    old_url = nfc_url
    reissued = ident.reissue_nfc_token(unit_id=int(u["unit_id"]), base_url="http://10.65.159.73:8501")
    assert reissued["nfc_verification_url"] != old_url
    assert ident.resolve_nfc_token_url(old_url, allowed_base_url="http://10.65.159.73:8501")["status"] == "superseded"
    assert ident.resolve_nfc_token_url(reissued["nfc_verification_url"], allowed_base_url="http://10.65.159.73:8501")["passed"] is True
    assert ident.check_qr_token_status(u["qr_token_id"])["status"] == "active"

    # 8. Revoke NFC token invalidates URL
    assert ident.revoke_nfc_token(unit_id=int(u["unit_id"])) is True
    assert ident.resolve_nfc_token_url(reissued["nfc_verification_url"], allowed_base_url="http://10.65.159.73:8501")["status"] == "revoked"


def test_duplicate_physical_uid_rejected_and_validator(tmp_path: pathlib.Path) -> None:
    ok, norm = validate_physical_uid("04a23b9c124e80")
    assert ok and norm == "04:A2:3B:9C:12:4E:80"
    ok_empty, norm_empty = validate_physical_uid("")
    assert ok_empty and norm_empty == ""
    ok_bad, _ = validate_physical_uid("INVALID!")
    assert not ok_bad

    db = DatabaseService(db_path=tmp_path / "uid.db")
    qr = QRAuthService(ephemeral=True)
    ident = IdentityService(db, qr)
    ident.register_complete_product(
        product_name="P1", brand_name="B1", manufacturer_name="M1", category="C1",
        batch_number="B1", manufacturing_date="2026-12-30", ai_class_name="Sooper",
        nfc_mode="iphone_ndef", physical_uid="04:11:22:33:44:55:66",
    )
    with pytest.raises(ValueError, match="already"):
        ident.register_complete_product(
            product_name="P2", brand_name="B2", manufacturer_name="M2", category="C2",
            batch_number="B2", manufacturing_date="2026-12-30", ai_class_name="Sooper",
            nfc_mode="iphone_ndef", physical_uid="04112233445566",
        )


def test_nfc_query_param_route_renders_and_logs(tmp_path: pathlib.Path) -> None:
    db_file = tmp_path / "route.db"
    os.environ["PAKBRAND_DB_PATH"] = str(db_file)
    try:
        st.cache_resource.clear()
        db = DatabaseService()
        qr = QRAuthService()
        ident = IdentityService(db, qr)
        u = ident.register_complete_product(
            product_name="LU Prince Mobile Test", brand_name="LU", manufacturer_name="CBL",
            category="Biscuits", batch_number="B-MOB", manufacturing_date="2026-12-30",
            ai_class_name="LU Prince", nfc_mode="iphone_ndef",
            physical_uid="04:AA:BB:CC:DD:EE:FF", base_url="http://localhost:8501",
        )
        at = AppTest.from_file(str(pathlib.Path(__file__).resolve().parent.parent / "app.py"), default_timeout=45)
        at.query_params["nfc"] = u["nfc_signed_token"]
        at.run()
        assert not at.exception and not at.error
        logs = db.list_verification_logs(limit=10)
        assert len(logs) == 1
        assert "iphone_ndef_url" in logs[0]["verified_by"]
    finally:
        st.cache_resource.clear()
        os.environ.pop("PAKBRAND_DB_PATH", None)
