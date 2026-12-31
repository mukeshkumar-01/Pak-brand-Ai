"""Isolated recovery, idempotency, signing-key persistence, and backup/restore tests."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from config.settings import DEFAULT_APP_BASE_URL, PROJECT_ROOT
from scripts.init_demo_db import DEMO_SEED_JSON_PATH, init_demo_database
from services.backup_service import create_backup_zip_bytes, restore_backup_zip
from services.database import DatabaseService
from services.identity_service import IdentityService
from services.qr_service import QRAuthService


def _make_fixed_key_env(monkeypatch) -> tuple[str, str]:
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    monkeypatch.setenv("ED25519_PRIVATE_KEY_PEM", priv_pem)
    monkeypatch.setenv("ED25519_PUBLIC_KEY_PEM", pub_pem)
    return priv_pem, pub_pem


def test_demo_seed_json_exists_and_has_no_secrets() -> None:
    assert DEMO_SEED_JSON_PATH.is_file()
    data = json.loads(DEMO_SEED_JSON_PATH.read_text(encoding="utf-8"))
    assert data["production_base_url"] == DEFAULT_APP_BASE_URL
    assert len(data["products"]) == 30
    raw = json.dumps(data).upper()
    assert "BEGIN PRIVATE KEY" not in raw
    assert "ED25519_PRIVATE_KEY" not in raw


def test_isolated_empty_db_auto_init_idempotency_and_restart_tokens(tmp_path: Path, monkeypatch) -> None:
    _make_fixed_key_env(monkeypatch)
    db_path = tmp_path / "isolated_pakbrand.db"
    db = DatabaseService(db_path)
    qr1 = QRAuthService()

    # 1. Auto-init on empty DB creates all 30 demo records with production URLs
    res1 = init_demo_database(
        base_url=DEFAULT_APP_BASE_URL,
        only_if_empty=True,
        include_scenarios=True,
        create_backup=False,
        db=db,
        qr_service=qr1,
    )
    assert res1["skipped_non_empty"] is False
    assert res1["created_count"] == 30
    assert res1["failed_count"] == 0

    # Capture a demo product's issued QR & NFC URLs before simulated restart
    id1 = IdentityService(db, qr1)
    u_before = id1.get_full_product_view(product_code="PKB-DEMO-0007")
    assert u_before is not None
    assert u_before["serial_number"] == "PKB-DEMO-SN-000007"
    assert u_before["nfc_card_number"] == "SIM-NFC-PK-000007"
    assert str(u_before["verification_url"]).startswith(f"{DEFAULT_APP_BASE_URL}/?verify=PB2.")
    assert str(u_before["nfc_verification_url"]).startswith(f"{DEFAULT_APP_BASE_URL}/?nfc=N1.")

    # 2. Add a custom user product; verify re-running init never overwrites or deletes it
    custom = id1.register_complete_product(
        product_name="Custom User Product",
        brand_name="TestBrand",
        manufacturer_name="TestMfg",
        category="Snacks",
        description="Genuine user entry",
        batch_number="USR-001",
        manufacturing_date="2026-10-01",
        expiry_date="2027-10-01",
        status="active",
        ai_class_name="Custom / Unsupported (AI Unavailable)",
        uploaded_images=[],
        nfc_mode="simulated",
        nfc_card_number="SIM-USER-999",
        base_url=DEFAULT_APP_BASE_URL,
        actor_username="admin",
        custom_product_code="PKB-USR-9999",
        custom_serial_number="PKB-USR-SN-9999",
    )
    res2 = init_demo_database(
        base_url=DEFAULT_APP_BASE_URL,
        only_if_empty=False,
        include_scenarios=True,
        create_backup=False,
        db=db,
        qr_service=qr1,
    )
    assert res2["created_count"] == 0
    assert res2["skipped_count"] == 30

    # 3. Simulated restart with SAME Streamlit Secrets Ed25519 key verifies old QR & NFC tokens
    qr2 = QRAuthService()
    assert qr2.key_source == "secrets_or_env"
    qr_check = qr2.verify_qr_input(u_before["verification_url"], allowed_base_url=DEFAULT_APP_BASE_URL)
    assert qr_check.valid is True
    nfc_check = IdentityService(db, qr2).resolve_nfc_token_url(
        u_before["nfc_verification_url"],
        allowed_base_url=DEFAULT_APP_BASE_URL,
        increment_scan=False,
    )
    assert nfc_check["passed"] is True

    # 4. Backup ZIP includes SQLite DB + image + manifest, NEVER private keys
    img_dir = tmp_path / "imgs"
    img_dir.mkdir()
    (img_dir / "custom_prod.png").write_bytes(b"\x89PNG\r\n\x1a\nFAKE")
    backup_zip = create_backup_zip_bytes(
        db,
        key_fingerprint=qr2.get_public_key_fingerprint(),
        extra_image_dirs=[img_dir],
    )
    import io
    with zipfile.ZipFile(io.BytesIO(backup_zip), "r") as zf:
        names = zf.namelist()
        assert "pakbrand.db" in names
        assert "manifest.json" in names
        assert all(not n.lower().endswith((".pem", ".key", ".toml")) for n in names)
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["includes_private_keys"] is False
        assert manifest["summary"]["products"] == 31

    # 5. Restore onto a fresh empty DB recovers all 31 products (30 demo + 1 custom)
    fresh_db = DatabaseService(tmp_path / "fresh_recovered.db")
    fresh_root = tmp_path / "recovered_root"
    restore_out = restore_backup_zip(backup_zip, fresh_db, mode="merge", target_root=fresh_root)
    assert restore_out["post_summary"]["products"] == 31
    assert restore_out["images_restored"] == 1
    recovered_custom = IdentityService(fresh_db, qr2).get_full_product_view(product_code=custom["product_code"])
    assert recovered_custom is not None
    assert recovered_custom["product_name"] == "Custom User Product"
    assert (fresh_root / "data" / "product_images" / "custom_prod.png").is_file()

    # 6. Merge restore does not duplicate or overwrite existing records
    restore_again = restore_backup_zip(backup_zip, fresh_db, mode="merge", target_root=fresh_root)
    assert restore_again["post_summary"]["products"] == 31
    assert PROJECT_ROOT.is_dir()
