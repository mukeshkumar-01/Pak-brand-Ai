"""Comprehensive tests for Product Registration, Digital Identity, QR v2 URLs, NFC Cards & ID-1 Cards."""

from __future__ import annotations

import io
import pathlib
import subprocess
import sys

import pytest
from PIL import Image

from config.settings import CUSTOM_AI_CLASS_LABEL
from services.database import DatabaseService
from services.identity_service import IdentityService, save_uploaded_product_image
from services.pcsc_nfc import get_reader_status, mask_nfc_number, validate_nfc_number
from services.qr_service import QRAuthService


def test_complete_kolson_registration_card_qr_and_nfc(tmp_path: pathlib.Path) -> None:
    db_path = tmp_path / "identity_test.db"
    priv = tmp_path / "priv.pem"
    pub = tmp_path / "pub.pem"

    db = DatabaseService(db_path=db_path)
    qr = QRAuthService(private_key_path=priv, public_key_path=pub)
    ident = IdentityService(db, qr)

    admin_id = db.create_user("admin_qa", "Admin QA", "StrongAdmin#2026", role="admin")

    # Save multiple product images with unique filenames
    img_buf = io.BytesIO()
    Image.new("RGB", (320, 320), (220, 38, 38)).save(img_buf, format="PNG")
    raw_front = img_buf.getvalue()
    p_front = save_uploaded_product_image(raw_front, role="front", original_name="kolson_front.png")
    p_back = save_uploaded_product_image(raw_front, role="back", original_name="kolson_back.png")
    assert p_front != p_back and pathlib.Path(p_front).is_file() and pathlib.Path(p_back).is_file()

    # 1. Register Kolson Slanty with simulated NFC + multiple images
    u1 = ident.register_complete_product(
        product_name="Kolson Slanty Jalapeno",
        brand_name="Kolson",
        manufacturer_name="K.S. Sulemanji Esmailji & Sons",
        category="Snacks",
        description="Crispy extruded snack pack",
        country_of_origin="Pakistan",
        weight_volume="50g",
        price=60.0,
        currency="PKR",
        sku="KOL-SL-50G",
        batch_number="KOL-2026-12",
        manufacturing_date="2026-12-01",
        expiry_date="2027-06-01",
        status="active",
        ai_class_name="Kolson Slanty",
        uploaded_images=[
            {"role": "front", "file_path": p_front, "original_filename": "kolson_front.png"},
            {"role": "back", "file_path": p_back, "original_filename": "kolson_back.png"},
        ],
        nfc_mode="simulated",
        base_url="http://192.168.1.50:8501",
        registered_by_id=admin_id,
        actor_username="admin_qa",
    )
    assert u1["product_code"] == "PKB-000001"
    assert u1["serial_number"].startswith("PKB-SN-")
    assert u1["auth_id"].startswith("AUTH-")
    assert u1["nfc_card_number"] == "SIM-NFC-000001"
    assert u1["nfc_mode"] == "simulated"
    assert u1["ai_supported"] == 1
    assert len(u1["images"]) == 2
    assert u1["verification_url"].startswith("http://192.168.1.50:8501/?verify=PB2.")

    # 2. Register custom product outside AI classes with manual NFC
    u2 = ident.register_complete_product(
        product_name="Artisan Organic Honey",
        brand_name="Margalla Pure",
        manufacturer_name="Margalla Foods",
        category="Honey & Spreads",
        batch_number="MP-2026-01",
        manufacturing_date="2026-12-10",
        status="active",
        ai_class_name=CUSTOM_AI_CLASS_LABEL,
        nfc_mode="manual",
        nfc_card_number="NFC-04AABBCCDD",
        base_url="http://localhost:8501",
        registered_by_id=admin_id,
        actor_username="admin_qa",
    )
    assert u2["product_code"] == "PKB-000002"
    assert u2["ai_supported"] == 0
    assert u2["nfc_card_number"] == "NFC-04AABBCCDD"

    # 3. Duplicate active NFC assignment MUST be blocked!
    with pytest.raises(ValueError, match="already"):
        ident.assign_or_replace_nfc_card(unit_id=int(u1["unit_id"]), mode="manual", card_number="NFC-04AABBCCDD")

    # 4. Replace & Unassign preserve assignment history
    rep = ident.assign_or_replace_nfc_card(
        unit_id=int(u1["unit_id"]), mode="manual", card_number="NFC-1122334455", actor_username="admin_qa"
    )
    assert rep["card_number"] == "NFC-1122334455"
    u1_after = ident.get_full_product_view(product_code="PKB-000001")
    assert u1_after is not None and len(u1_after["nfc_history"]) == 2
    assert ident.unassign_nfc_card(unit_id=int(u1["unit_id"]), actor_username="admin_qa") is True

    # 5. Digital Card PNGs / PDF / SVG & ACTUAL OpenCV QR scan from rendered front card!
    assets = ident.generate_and_store_card_assets(u1_after)
    assert assets["front_png"].startswith(b"\x89PNG")
    assert assets["back_png"].startswith(b"\x89PNG")
    assert assets["card_pdf"].startswith(b"%PDF-") and b"%%EOF" in assets["card_pdf"]
    assert b"<svg" in assets["qr_svg"]

    front_img = Image.open(io.BytesIO(assets["front_png"])).convert("RGB")
    assert front_img.size == (1011, 638)
    decoded_from_card = qr.decode_qr_from_image(front_img)
    assert decoded_from_card is not None, "QR code inside rendered card front PNG must be scannable!"
    ver_card = qr.verify_qr_input(decoded_from_card, allowed_base_url="http://192.168.1.50:8501")
    assert ver_card.valid is True and ver_card.payload["pid"] == "PKB-000001"

    # 6. QR Reissue invalidates old token as 'superseded'
    old_token_id = u1["qr_token_id"]
    u1_reissued = ident.reissue_qr_code(unit_id=int(u1["unit_id"]), base_url="http://localhost:8501", actor_username="admin_qa")
    assert u1_reissued["qr_token_id"] != old_token_id
    assert ident.check_qr_token_status(old_token_id)["status"] == "superseded"
    assert ident.check_qr_token_status(u1_reissued["qr_token_id"])["status"] == "active"

    # 7. Edit & revoke + audit log check
    edited = ident.update_product_and_unit(
        unit_id=int(u1["unit_id"]),
        product_name="Kolson Slanty Jalapeno 50g",
        brand_name="Kolson",
        manufacturer_name="K.S. Sulemanji Esmailji & Sons",
        category="Snacks",
        description="Updated desc",
        country_of_origin="Pakistan",
        weight_volume="50g",
        price=70.0,
        currency="PKR",
        sku="KOL-SL-50G-V2",
        batch_number="KOL-2026-12",
        manufacturing_date="2026-12-01",
        expiry_date="2027-06-01",
        actor_username="admin_qa",
    )
    assert edited["product_name"] == "Kolson Slanty Jalapeno 50g"
    assert db.update_unit_status(int(u2["unit_id"]), "revoked", "QA recall", "admin_qa")
    assert ident.lookup_nfc_card("NFC-04AABBCCDD")["unit"]["status"] == "revoked"

    # 8. Filters & pagination
    page_items, total = ident.list_registry_units(brand_filter="Kolson", page=1, page_size=1)
    assert total == 1 and page_items[0]["product_code"] == "PKB-000001"
    assert len(ident.list_audit_logs(50)) >= 4

    # 9. Cross-process persistence check
    del db, qr, ident
    code = (
        f"import pathlib; from services.database import DatabaseService; "
        f"from services.qr_service import QRAuthService; from services.identity_service import IdentityService; "
        f"db = DatabaseService(db_path=pathlib.Path(r'{db_path}')); "
        f"qr = QRAuthService(private_key_path=pathlib.Path(r'{priv}'), public_key_path=pathlib.Path(r'{pub}')); "
        f"ident = IdentityService(db, qr); "
        f"u = ident.get_full_product_view(product_code='PKB-000001'); "
        f"assert u is not None and u['product_name'] == 'Kolson Slanty Jalapeno 50g'; "
        f"assert ident.check_qr_token_status(r'{old_token_id}')['status'] == 'superseded'; "
        f"print('PERSIST_IDENTITY_OK')"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True)
    assert "PERSIST_IDENTITY_OK" in out

    # Clean up generated image copies inside product_images
    for fp in (p_front, p_back):
        pathlib.Path(fp).unlink(missing_ok=True)


def test_pcsc_nfc_status_and_helpers() -> None:
    st = get_reader_status()
    assert isinstance(st.pyscard_available, bool)
    assert isinstance(st.connected, bool)
    assert isinstance(st.readers, list)
    ok, clean = validate_nfc_number("sim-nfc-000001")
    assert ok and clean == "SIM-NFC-000001"
    bad_ok, _ = validate_nfc_number("a!")
    assert not bad_ok
    assert "****" in mask_nfc_number("SIM-NFC-000001")
