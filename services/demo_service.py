"""Idempotent demo product seeding, repair, scenario generation, and bulk export services."""

from __future__ import annotations

import html
import io
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.settings import APP_NAME, PROJECT_ROOT, get_app_base_url, get_db_path
from services.database import DatabaseService, utc_now_iso
from services.demo_catalog import DEMO_IMAGE_DIR_REL, get_demo_catalog
from services.identity_service import IdentityService
from services.product_image_service import to_portable_path
from services.qr_service import QRAuthService

DEMO_IMAGES_DIR: Path = PROJECT_ROOT / DEMO_IMAGE_DIR_REL
DEMO_CODE_PREFIX = "PKB-DEMO-"


def backup_database(db_path: Optional[Path] = None) -> Optional[Path]:
    """Create a timestamped safety copy of the SQLite database before seeding."""
    src = Path(db_path) if db_path else get_db_path()
    if not src.is_file():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = src.parent / f"{src.stem}_backup_{stamp}.db"
    shutil.copy2(src, dest)
    return dest


def seed_demo_products(
    db: DatabaseService,
    identity: IdentityService,
    base_url: Optional[str] = None,
    *,
    create_backup: bool = True,
    actor_username: str = "demo_seeder",
) -> Dict[str, Any]:
    """
    Idempotently seed all 30 realistic Pakistani grocery products using IdentityService.
    Never modifies or deletes existing genuine user records.
    """
    resolved_url = (base_url or get_app_base_url(db)).strip().rstrip("/")
    backup_path = backup_database(db.db_path) if create_backup else None
    catalog = get_demo_catalog()

    created: List[str] = []
    skipped: List[str] = []
    missing_images: List[str] = []
    failed: List[Dict[str, str]] = []
    cards_generated = 0

    for item in catalog:
        pcode = item["product_code"]
        img_path = DEMO_IMAGES_DIR / item["image_file"]
        has_img = img_path.is_file()
        if not has_img:
            missing_images.append(item["image_file"])

        existing = identity.get_full_product_view(product_code=pcode)
        if existing is not None:
            skipped.append(pcode)
            continue

        portable_img = f"{DEMO_IMAGE_DIR_REL}/{item['image_file']}"
        uploaded_imgs = (
            [{"role": "front", "file_path": portable_img, "original_filename": item["image_file"]}]
            if has_img
            else []
        )
        try:
            desc = str(item["description"]).replace(" (demo catalogue record)", "").strip()
            unit = identity.register_complete_product(
                product_name=item["product_name"],
                brand_name=item["brand_name"],
                manufacturer_name=item["manufacturer_name"],
                category=item["category"],
                description=desc,
                country_of_origin=item["country_of_origin"],
                weight_volume=item["weight_volume"],
                price=float(item["price"]),
                currency=item["currency"],
                sku=item["sku"],
                batch_number=item["batch_number"],
                manufacturing_date=item["mfg"],
                expiry_date=item["exp"],
                status=item["status"],
                ai_class_name=item["ai_class_name"],
                uploaded_images=uploaded_imgs,
                nfc_mode="simulated",
                nfc_card_number=item["nfc_ref"],
                physical_uid="",  # Never invent physical hardware UIDs
                base_url=resolved_url,
                actor_username=actor_username,
                custom_product_code=pcode,
                custom_serial_number=item["serial_number"],
            )
            # Ensure simulated NFC card carries exact SIM-NFC-PK-XXXXXX ref & signed N1 URL
            with db._connect() as conn:
                row = conn.execute(
                    "SELECT nfc_card_id FROM nfc_assignments WHERE product_unit_id = ? AND status = 'active' LIMIT 1",
                    (int(unit["unit_id"]),),
                ).fetchone()
                if row:
                    nfc_card_id = int(row[0])
                    signed_nfc = identity.qr_service.sign_nfc_token(
                        nfc_ref=item["nfc_ref"],
                        product_code=pcode,
                        serial_number=item["serial_number"],
                        auth_id=str(unit.get("auth_id") or pcode),
                        base_url=resolved_url,
                    )
                    conn.execute(
                        """
                        UPDATE nfc_cards
                        SET card_number = ?, nfc_ref = ?, physical_uid = NULL,
                            nfc_token_id = ?, nfc_signed_token = ?, nfc_verification_url = ?,
                            nfc_token_status = 'active', nfc_token_issued_at = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            item["nfc_ref"],
                            item["nfc_ref"],
                            signed_nfc["nfc_token_id"],
                            signed_nfc["nfc_signed_token"],
                            signed_nfc["nfc_verification_url"],
                            utc_now_iso(),
                            utc_now_iso(),
                            nfc_card_id,
                        ),
                    )
            full_view = identity.get_full_product_view(product_code=pcode)
            if full_view:
                identity.generate_and_store_card_assets(full_view)
                cards_generated += 1
            created.append(pcode)
        except Exception as exc:
            failed.append({"product_code": pcode, "error": f"{type(exc).__name__}: {exc}"})

    # Save provenance manifest JSON locally (without overwriting user data)
    DEMO_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = DEMO_IMAGES_DIR / "provenance.json"
    manifest_data = [
        {
            "product_code": item["product_code"],
            "product_name": item["product_name"],
            "image_file": item["image_file"],
            "exists": (DEMO_IMAGES_DIR / item["image_file"]).is_file(),
            "source_type": "ai_generated_illustrative_mockup",
            "source_url": item["image_source_url"],
            "note": item["image_provenance"],
        }
        for item in catalog
    ]
    manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

    return {
        "created_count": len(created),
        "skipped_count": len(skipped),
        "failed_count": len(failed),
        "missing_images": missing_images,
        "cards_generated": cards_generated,
        "created": created,
        "failed": failed,
        "backup_path": str(backup_path) if backup_path else "",
        "base_url": resolved_url,
    }


def repair_missing_images(db: DatabaseService, identity: IdentityService) -> int:
    """Attach local assets/products/demo images to any demo product missing a primary image."""
    repaired = 0
    for item in get_demo_catalog():
        img_path = DEMO_IMAGES_DIR / item["image_file"]
        if not img_path.is_file():
            continue
        unit = identity.get_full_product_view(product_code=item["product_code"])
        if not unit:
            continue
        prim = unit.get("primary_image_path") or ""
        if not prim or not Path(prim).is_file():
            with db._connect() as conn:
                portable_img = to_portable_path(img_path)
                conn.execute(
                    """
                    INSERT INTO product_images (product_id, product_unit_id, image_role, file_path, original_filename, uploaded_at)
                    VALUES (?, ?, 'front', ?, ?, ?)
                    """,
                    (int(unit["product_id"]), int(unit["unit_id"]), portable_img, item["image_file"], utc_now_iso()),
                )
                conn.execute(
                    "UPDATE product_units SET image_path = ?, updated_at = ? WHERE id = ?",
                    (portable_img, utc_now_iso(), int(unit["unit_id"])),
                )
            repaired += 1
    return repaired


def regenerate_demo_qr_codes(
    db: DatabaseService, identity: IdentityService, base_url: Optional[str] = None
) -> int:
    """Bulk reissue signed QR codes for all demo products using the active APP_BASE_URL."""
    resolved_url = (base_url or get_app_base_url(db)).strip().rstrip("/")
    updated = 0
    for item in get_demo_catalog():
        unit = identity.get_full_product_view(product_code=item["product_code"])
        if not unit:
            continue
        identity.reissue_qr_code(unit_id=int(unit["unit_id"]), base_url=resolved_url, actor_username="demo_admin")
        updated += 1
    return updated


def regenerate_missing_nfc(
    db: DatabaseService, identity: IdentityService, base_url: Optional[str] = None
) -> int:
    """Ensure every demo product has a unique simulated NFC reference and signed N1 URL."""
    resolved_url = (base_url or get_app_base_url(db)).strip().rstrip("/")
    fixed = 0
    for item in get_demo_catalog():
        unit = identity.get_full_product_view(product_code=item["product_code"])
        if not unit:
            continue
        if not unit.get("nfc_card_number"):
            identity.assign_or_replace_nfc_card(
                unit_id=int(unit["unit_id"]),
                mode="simulated",
                card_number=item["nfc_ref"],
                base_url=resolved_url,
                actor_username="demo_admin",
                reason="Demo NFC repair",
            )
            fixed += 1
    return fixed


def seed_demo_verification_scenarios(
    db: DatabaseService, identity: IdentityService
) -> int:
    """Insert clearly marked synthetic demo events (verified_by='demo_scenario') — never fakes AI scores."""
    with db._connect() as conn:
        existing_cnt = conn.execute(
            "SELECT COUNT(*) FROM verification_logs WHERE verified_by = 'demo_scenario'"
        ).fetchone()[0]
    if existing_cnt >= 6:
        return 0

    def _u(code: str) -> Optional[Dict[str, Any]]:
        return identity.get_full_product_view(product_code=code)

    u_sooper = _u("PKB-DEMO-0011")
    u_tapal = _u("PKB-DEMO-0023")
    u_lays = _u("PKB-DEMO-0001")
    u_slanty = _u("PKB-DEMO-0007")
    u_prince = _u("PKB-DEMO-0012")
    u_shezan = _u("PKB-DEMO-0027")

    scenarios = [
        (u_sooper, "Not Scanned", "Not Scanned", "Valid Signed QR", "Not Used", "Active Record", "INCOMPLETE", "Incomplete", "warning", "Demo: Valid signed QR verified; visual check not yet executed.", False, 1),
        (u_tapal, "Not Scanned", "Not Scanned", "Not Provided", "Simulated NFC Match", "Active Record", "INCOMPLETE", "Incomplete (NFC)", "warning", "Demo: Registered simulated NFC reference lookup succeeded (SIM-NFC-PK-000023).", False, 1),
        (u_lays, "Not Scanned", "Not Scanned", "Invalid QR Signature", "Not Used", "Not Checked", "INVALID_QR", "Invalid QR", "danger", "Demo: Tampered QR payload signature rejected by Ed25519 verification.", False, 0),
        (u_slanty, "Tapal Danedar", "Not Scanned", "Valid Signed QR", "Not Used", "Active Record", "PRODUCT_MISMATCH", "Mismatch", "danger", "Demo: Signed QR belongs to Kolson Slanty while presented label differed.", False, 1),
        (u_prince, "Not Scanned", "Not Scanned", "Valid Signed QR", "Not Used", "Active Record", "INCOMPLETE", "Incomplete", "warning", "Demo: Duplicate scan alert — same serial scanned more than once.", True, 3),
        (u_shezan, "Not Scanned", "Not Scanned", "Valid Signed QR", "Not Used", "Revoked", "REVOKED_SERIAL", "Revoked", "danger", "Demo: Simulated recall — revoked serial blocked from passing.", False, 1),
        (None, "Not Scanned", "Not Scanned", "Not Provided", "Simulated Invalid Tag", "Not Found", "INVALID_NFC_SIM", "Invalid NFC (Sim)", "danger", "Demo: Unknown simulated NFC reference rejected.", False, 0),
    ]
    created = 0
    for u, det_cls, vis_st, qr_st, nfc_st, db_st, d_code, d_lbl, sev, expl, dup, scan_no in scenarios:
        db.log_verification(
            {
                "product_unit_id": int(u["unit_id"]) if u else None,
                "serial_number": str(u["serial_number"]) if u else "",
                "detected_class": det_cls,
                "visual_status": vis_st,
                "qr_status": qr_st,
                "nfc_status": nfc_st,
                "database_status": db_st,
                "decision_code": d_code,
                "decision_label": d_lbl,
                "severity": sev,
                "explanation": expl,
                "is_duplicate_scan": dup,
                "scan_number": scan_no,
                "verified_by": "demo_scenario",
            }
        )
        created += 1
    return created


def remove_demo_data(db: DatabaseService) -> Dict[str, int]:
    """Delete ONLY PKB-DEMO-* records and demo_scenario logs. Genuine user records remain untouched."""
    with db._connect() as conn:
        logs_del = conn.execute("DELETE FROM verification_logs WHERE verified_by = 'demo_scenario'").rowcount
        susp_del = conn.execute(
            "DELETE FROM suspicious_activity WHERE serial_number LIKE 'PKB-DEMO-SN-%' OR description LIKE 'Demo:%'"
        ).rowcount
        unit_ids = [
            int(r[0])
            for r in conn.execute(
                "SELECT u.id FROM product_units u JOIN products p ON p.id = u.product_id WHERE p.product_code LIKE ?",
                (f"{DEMO_CODE_PREFIX}%",),
            ).fetchall()
        ]
        if unit_ids:
            placeholders = ",".join("?" for _ in unit_ids)
            conn.execute(f"DELETE FROM nfc_assignments WHERE product_unit_id IN ({placeholders})", unit_ids)
            conn.execute(f"DELETE FROM qr_codes WHERE product_unit_id IN ({placeholders})", unit_ids)
            conn.execute(f"DELETE FROM product_images WHERE product_unit_id IN ({placeholders})", unit_ids)
            conn.execute(f"DELETE FROM product_units WHERE id IN ({placeholders})", unit_ids)
        prods_del = conn.execute("DELETE FROM products WHERE product_code LIKE ?", (f"{DEMO_CODE_PREFIX}%",)).rowcount
        nfc_del = conn.execute("DELETE FROM nfc_cards WHERE nfc_ref LIKE 'SIM-NFC-PK-%'").rowcount
    return {
        "products_removed": int(prods_del or 0),
        "units_removed": len(unit_ids),
        "nfc_removed": int(nfc_del or 0),
        "logs_removed": int(logs_del or 0),
        "suspicious_removed": int(susp_del or 0),
    }


def list_demo_units(identity: IdentityService) -> List[Dict[str, Any]]:
    rows, _ = identity.list_registry_units(search="PKB-DEMO-", page=1, page_size=200)
    return sorted([r for r in rows if str(r.get("product_code", "")).startswith(DEMO_CODE_PREFIX)], key=lambda r: str(r.get("product_code", "")))


def build_catalogue_dataframe(identity: IdentityService) -> pd.DataFrame:
    units = list_demo_units(identity)
    records = []
    for u in units:
        records.append(
            {
                "Product ID": u.get("product_code"),
                "Product Name": u.get("product_name"),
                "Brand": u.get("brand_name"),
                "Manufacturer": u.get("manufacturer_name"),
                "Category": u.get("category"),
                "Origin": u.get("country_of_origin"),
                "Weight / Volume": u.get("weight_volume"),
                "Sample Price (PKR)": u.get("price"),
                "SKU": u.get("sku"),
                "Batch Number": u.get("batch_number"),
                "Serial Number": u.get("serial_number"),
                "Mfg Date": u.get("manufacturing_date"),
                "Expiry Date": u.get("expiry_date"),
                "NFC Reference": u.get("nfc_card_number"),
                "NFC Mode": u.get("nfc_mode"),
                "Physical UID": "NULL (Not Assigned)",
                "AI Class": u.get("ai_class_name"),
                "AI Supported": "Yes" if int(u.get("ai_supported") or 0) == 1 else "No (Not trained)",
                "Status": str(u.get("status", "")).title(),
                "Demo Data": "Yes",
                "Verification URL": u.get("verification_url"),
                "NFC Verification URL": u.get("nfc_verification_url"),
            }
        )
    return pd.DataFrame(records)


def export_catalogue_xlsx_bytes(identity: IdentityService) -> bytes:
    df = build_catalogue_dataframe(identity)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Demo Products")
    return buf.getvalue()


def export_demo_qr_zip_bytes(identity: IdentityService) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for u in list_demo_units(identity):
            full = identity.get_full_product_view(product_code=u["product_code"])
            if not full:
                continue
            assets = identity.generate_and_store_card_assets(full)
            slug = f"{full['product_code']}_{''.join(c if c.isalnum() else '_' for c in str(full['product_name'])).strip('_')}"
            zf.writestr(f"{slug}_QR.png", assets["qr_png"])
            zf.writestr(f"{slug}_QR.svg", assets["qr_svg"])
    return buf.getvalue()


def export_demo_cards_zip_bytes(identity: IdentityService) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for u in list_demo_units(identity):
            full = identity.get_full_product_view(product_code=u["product_code"])
            if not full:
                continue
            assets = identity.generate_and_store_card_assets(full)
            code = full["product_code"]
            zf.writestr(f"{code}/{code}_front.png", assets["front_png"])
            zf.writestr(f"{code}/{code}_back.png", assets["back_png"])
            zf.writestr(f"{code}/{code}_card.pdf", assets["card_pdf"])
            zf.writestr(f"{code}/{code}_qr.png", assets["qr_png"])
    return buf.getvalue()


def export_demo_product_list_pdf_bytes(identity: IdentityService) -> bytes:
    df = build_catalogue_dataframe(identity)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{APP_NAME}</b> — Demo Product Catalogue ({len(df)} Products)", ParagraphStyle("H", parent=styles["Heading2"], textColor=colors.HexColor("#101828"))),
        Paragraph("Illustrative demonstration catalogue. Batch numbers, retail prices, and simulated NFC references are demo data only.", ParagraphStyle("S", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#596579"))),
        Spacer(1, 8),
    ]
    data = [["ID", "Product", "Brand", "Category", "Price", "Serial", "NFC Ref", "AI Support"]]
    for _, r in df.iterrows():
        data.append([
            str(r["Product ID"]),
            html.escape(str(r["Product Name"])),
            html.escape(str(r["Brand"])),
            html.escape(str(r["Category"])),
            f"PKR {r['Sample Price (PKR)']:.0f}",
            str(r["Serial Number"]),
            str(r["NFC Reference"]),
            "Supported" if str(r["AI Supported"]) == "Yes" else "Not trained",
        ])
    tbl = Table(data, colWidths=[28 * mm, 48 * mm, 32 * mm, 30 * mm, 18 * mm, 38 * mm, 38 * mm, 24 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#047857")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FA")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#E4E7EC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(tbl)
    doc.build(story)
    return buf.getvalue()
