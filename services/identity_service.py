"""Transactional Digital Product Identity, Multi-Image, QR Lifecycle, NFC Cards & Audit service."""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

from config.settings import (
    CARDS_EXPORT_DIR,
    CUSTOM_AI_CLASS_LABEL,
    PRODUCT_IMAGES_DIR,
    QR_EXPORTS_DIR,
    ensure_runtime_dirs,
)
from services.card_service import (
    generate_card_pdf_bytes,
    generate_qr_svg_bytes,
    render_card_back_png,
    render_card_front_png,
)
from services.database import DatabaseService, utc_now_iso
from services.pcsc_nfc import assurance_for_mode, validate_nfc_number, validate_physical_uid
from services.qr_service import QRAuthService, estimate_ndef_uri_bytes, nfc_tag_compatibility


def save_uploaded_product_image(raw_bytes: bytes, role: str, original_name: str = "") -> str:
    """Validate and persist a product image with a unique SHA-256 + random filename."""
    ensure_runtime_dirs()
    import io

    Image.open(io.BytesIO(raw_bytes)).verify()
    ext = Path(original_name).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".png"
    digest = hashlib.sha256(raw_bytes).hexdigest()[:10]
    uniq = secrets.token_hex(3)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_role = "".join(c for c in role.lower() if c.isalnum() or c == "_")[:20] or "img"
    out_path = PRODUCT_IMAGES_DIR / f"{safe_role}_{stamp}_{digest}_{uniq}{ext}"
    out_path.write_bytes(raw_bytes)
    return str(out_path)


class IdentityService:
    """High-level transactional manager for Products, Digital Identities, NFC Cards, QR Codes & Cards."""

    def __init__(self, db: DatabaseService, qr_service: QRAuthService) -> None:
        self.db = db
        self.qr_service = qr_service

    # ------------------------------------------------------------------
    # Atomic DB-backed Unique ID Sequences
    # ------------------------------------------------------------------
    def _next_sequence(self, conn: sqlite3.Connection, seq_key: str) -> int:
        row = conn.execute(
            "SELECT next_val FROM id_sequences WHERE seq_key = ?", (seq_key,)
        ).fetchone()
        if row is None:
            # Seed safely above any existing rows if migrating
            start = 1
            if seq_key == "product_code":
                max_row = conn.execute("SELECT COALESCE(MAX(id), 0) FROM products").fetchone()
                start = int(max_row[0]) + 1
            elif seq_key.startswith("serial_"):
                max_row = conn.execute("SELECT COALESCE(MAX(id), 0) FROM product_units").fetchone()
                start = int(max_row[0]) + 1
            elif seq_key == "sim_nfc":
                cnt_row = conn.execute("SELECT COUNT(*) FROM nfc_cards WHERE mode = 'simulated'").fetchone()
                start = int(cnt_row[0]) + 1
            elif seq_key == "nfc_ref":
                cnt_row = conn.execute("SELECT COUNT(*) FROM nfc_cards WHERE nfc_ref LIKE 'PKB-NFC-%'").fetchone()
                start = int(cnt_row[0]) + 1
            conn.execute(
                "INSERT INTO id_sequences (seq_key, next_val) VALUES (?, ?)",
                (seq_key, start + 1),
            )
            return start
        val = int(row[0])
        conn.execute(
            "UPDATE id_sequences SET next_val = ? WHERE seq_key = ?", (val + 1, seq_key)
        )
        return val

    def preview_next_nfc_ref(self) -> str:
        with self.db._connect() as conn:
            row = conn.execute(
                "SELECT next_val FROM id_sequences WHERE seq_key = 'nfc_ref'"
            ).fetchone()
            nxt = int(row[0]) if row else (
                int(conn.execute("SELECT COUNT(*) FROM nfc_cards WHERE nfc_ref LIKE 'PKB-NFC-%'").fetchone()[0]) + 1
            )
        return f"PKB-NFC-{nxt:06d}"

    def preview_next_sim_nfc_number(self) -> str:
        with self.db._connect() as conn:
            row = conn.execute(
                "SELECT next_val FROM id_sequences WHERE seq_key = 'sim_nfc'"
            ).fetchone()
            nxt = int(row[0]) if row else (
                int(conn.execute("SELECT COUNT(*) FROM nfc_cards WHERE mode = 'simulated'").fetchone()[0]) + 1
            )
        return f"SIM-NFC-{nxt:06d}"

    def _log_audit(
        self,
        conn: sqlite3.Connection,
        *,
        actor: str,
        action: str,
        entity_type: str,
        entity_id: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        conn.execute(
            """
            INSERT INTO audit_logs (actor, action, entity_type, entity_id, details_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (actor, action, entity_type, str(entity_id), json.dumps(details or {}), utc_now_iso()),
        )

    def _ensure_manufacturer_in_tx(self, conn: sqlite3.Connection, name: str, country: str = "Pakistan") -> int:
        clean = name.strip()
        if not clean:
            raise ValueError("Manufacturer name is required.")
        row = conn.execute(
            "SELECT id FROM manufacturers WHERE name = ? COLLATE NOCASE", (clean,)
        ).fetchone()
        if row:
            return int(row[0])
        cur = conn.execute(
            "INSERT INTO manufacturers (name, country, created_at) VALUES (?, ?, ?)",
            (clean, country.strip() or "Pakistan", utc_now_iso()),
        )
        return int(cur.lastrowid)

    # ------------------------------------------------------------------
    # Transactional Complete Product Registration
    # ------------------------------------------------------------------
    def register_complete_product(
        self,
        *,
        product_name: str,
        brand_name: str,
        manufacturer_name: str,
        category: str,
        description: str = "",
        country_of_origin: str = "Pakistan",
        weight_volume: str = "",
        price: Optional[float] = None,
        currency: str = "PKR",
        sku: str = "",
        batch_number: str,
        manufacturing_date: str,
        expiry_date: Optional[str] = None,
        status: str = "active",
        ai_class_name: str,
        uploaded_images: Optional[List[Dict[str, str]]] = None,
        nfc_mode: str = "none",  # "none" | "iphone_ndef" | "physical" | "manual" | "simulated"
        nfc_card_number: str = "",
        nfc_card_uid: str = "",
        physical_uid: str = "",
        nfc_reader_name: str = "",
        base_url: str = "https://pakbrandai.streamlit.app",
        registered_by_id: Optional[int] = None,
        actor_username: str = "admin",
        custom_product_code: Optional[str] = None,
        custom_serial_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Atomically register product + unit + images + optional NFC card/assignment + Ed25519 QR v2 + audit log.
        """
        if status not in ("active", "revoked"):
            raise ValueError("Product status must be 'active' or 'revoked'.")
        if not product_name.strip() or not brand_name.strip() or not manufacturer_name.strip():
            raise ValueError("Product Name, Brand Name, and Manufacturer Name are required.")
        if not batch_number.strip():
            raise ValueError("Batch Number is required.")

        ai_supported = 0 if ai_class_name == CUSTOM_AI_CLASS_LABEL else 1
        now = utc_now_iso()
        year_str = datetime.now(timezone.utc).strftime("%Y")

        # Validate optional physical hardware UID (e.g. read via NFC Tools on iPhone 14 Pro)
        clean_phys_uid = ""
        if physical_uid and physical_uid.strip():
            ok_u, res_u = validate_physical_uid(physical_uid)
            if not ok_u:
                raise ValueError(res_u)
            clean_phys_uid = res_u

        # Validate manual / physical NFC card number BEFORE starting writes
        clean_nfc_num = ""
        if nfc_mode in ("physical", "manual"):
            ok, res_msg = validate_nfc_number(nfc_card_number)
            if not ok:
                raise ValueError(res_msg)
            clean_nfc_num = res_msg

        with self.db._connect() as conn:
            # 1. Generate guaranteed-unique IDs atomically
            if custom_product_code and custom_product_code.strip():
                product_code = custom_product_code.strip().upper()
            else:
                p_seq = self._next_sequence(conn, "product_code")
                product_code = f"PKB-{p_seq:06d}"
                while conn.execute("SELECT 1 FROM products WHERE product_code = ?", (product_code,)).fetchone():
                    p_seq = self._next_sequence(conn, "product_code")
                    product_code = f"PKB-{p_seq:06d}"

            if custom_serial_number and custom_serial_number.strip():
                serial_number = custom_serial_number.strip().upper()
            else:
                s_seq = self._next_sequence(conn, f"serial_{year_str}")
                serial_number = f"PKB-SN-{year_str}-{s_seq:06d}"
                while conn.execute("SELECT 1 FROM product_units WHERE serial_number = ?", (serial_number,)).fetchone():
                    s_seq = self._next_sequence(conn, f"serial_{year_str}")
                    serial_number = f"PKB-SN-{year_str}-{s_seq:06d}"

            auth_id = f"AUTH-{secrets.token_hex(4).upper()}"
            while conn.execute("SELECT 1 FROM product_units WHERE auth_id = ?", (auth_id,)).fetchone():
                auth_id = f"AUTH-{secrets.token_hex(4).upper()}"

            public_token = secrets.token_urlsafe(12)

            # 2. Insert manufacturer & product
            mfr_id = self._ensure_manufacturer_in_tx(conn, manufacturer_name, country_of_origin)
            cur_prod = conn.execute(
                """
                INSERT INTO products (
                    product_code, product_name, brand_name, manufacturer_id, ai_class_name,
                    ai_supported, category, description, country_of_origin, weight_volume,
                    price, currency, sku, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_code,
                    product_name.strip(),
                    brand_name.strip(),
                    mfr_id,
                    ai_class_name,
                    ai_supported,
                    category.strip() or "General FMCG",
                    description.strip(),
                    country_of_origin.strip() or "Pakistan",
                    weight_volume.strip(),
                    float(price) if price is not None and price > 0 else None,
                    (currency or "PKR").strip().upper(),
                    sku.strip(),
                    registered_by_id,
                    now,
                    now,
                ),
            )
            product_id = int(cur_prod.lastrowid)

            # Pick primary image path (front preferred)
            primary_img_path = ""
            if uploaded_images:
                front_match = next((img["file_path"] for img in uploaded_images if img.get("role") == "front"), None)
                primary_img_path = front_match or uploaded_images[0]["file_path"]

            # 3. Insert physical product unit
            cur_unit = conn.execute(
                """
                INSERT INTO product_units (
                    product_id, serial_number, auth_id, public_token, batch_number,
                    manufacturing_date, expiry_date, image_path, status,
                    registered_by, registered_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    serial_number,
                    auth_id,
                    public_token,
                    batch_number.strip(),
                    manufacturing_date,
                    expiry_date or None,
                    primary_img_path,
                    status,
                    registered_by_id,
                    now,
                    now,
                ),
            )
            unit_id = int(cur_unit.lastrowid)

            # 4. Save all product images
            for img in uploaded_images or []:
                conn.execute(
                    """
                    INSERT INTO product_images (product_id, product_unit_id, image_role, file_path, original_filename, uploaded_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        product_id,
                        unit_id,
                        str(img.get("role", "reference")),
                        str(img["file_path"]),
                        str(img.get("original_filename", "")),
                        now,
                    ),
                )

            # 5. Assign NFC Card + Separate Ed25519 N1 NFC Token transactionally!
            if nfc_mode in ("iphone_ndef", "physical", "manual", "simulated"):
                if nfc_mode == "iphone_ndef":
                    r_seq = self._next_sequence(conn, "nfc_ref")
                    clean_nfc_num = f"PKB-NFC-{r_seq:06d}"
                    while conn.execute("SELECT 1 FROM nfc_cards WHERE card_number = ? OR nfc_ref = ?", (clean_nfc_num, clean_nfc_num)).fetchone():
                        r_seq = self._next_sequence(conn, "nfc_ref")
                        clean_nfc_num = f"PKB-NFC-{r_seq:06d}"
                    nfc_ref_val = clean_nfc_num
                    uid_val = clean_phys_uid
                    uid_src = "manual_nfc_tools" if clean_phys_uid else "none"
                elif nfc_mode == "simulated":
                    n_seq = self._next_sequence(conn, "sim_nfc")
                    clean_nfc_num = f"SIM-NFC-{n_seq:06d}"
                    while conn.execute("SELECT 1 FROM nfc_cards WHERE card_number = ?", (clean_nfc_num,)).fetchone():
                        n_seq = self._next_sequence(conn, "sim_nfc")
                        clean_nfc_num = f"SIM-NFC-{n_seq:06d}"
                    nfc_ref_val = clean_nfc_num
                    uid_val = ":".join(secrets.token_hex(7).upper()[i : i + 2] for i in range(0, 14, 2))
                    uid_src = "simulated"
                elif nfc_mode == "physical":
                    nfc_ref_val = clean_nfc_num
                    uid_val = (clean_phys_uid or nfc_card_uid or clean_nfc_num).strip().upper()
                    uid_src = "pcsc_reader"
                else:
                    nfc_ref_val = clean_nfc_num
                    uid_val = clean_phys_uid
                    uid_src = "manual_nfc_tools" if clean_phys_uid else "none"

                # Prevent duplicate active physical hardware UID across different units
                if clean_phys_uid:
                    dup_uid = conn.execute(
                        """
                        SELECT c.card_number FROM nfc_cards c
                        JOIN nfc_assignments a ON a.nfc_card_id = c.id AND a.status = 'active'
                        WHERE c.physical_uid = ? COLLATE NOCASE LIMIT 1
                        """,
                        (clean_phys_uid,),
                    ).fetchone()
                    if dup_uid:
                        raise ValueError(
                            f"Physical NFC UID '{clean_phys_uid}' is already actively assigned to '{dup_uid[0]}'."
                        )

                # Generate SEPARATE Ed25519 N1 signed NFC verification token & short NDEF URL
                nfc_signed = self.qr_service.sign_nfc_token(
                    nfc_ref=nfc_ref_val,
                    product_code=product_code,
                    serial_number=serial_number,
                    auth_id=auth_id,
                    base_url=base_url,
                )

                existing_card = conn.execute(
                    "SELECT id, status, mode FROM nfc_cards WHERE card_number = ? COLLATE NOCASE",
                    (clean_nfc_num,),
                ).fetchone()
                if existing_card:
                    active_assign = conn.execute(
                        "SELECT product_unit_id FROM nfc_assignments WHERE nfc_card_id = ? AND status = 'active'",
                        (existing_card["id"],),
                    ).fetchone()
                    if active_assign:
                        raise ValueError(
                            f"NFC card '{clean_nfc_num}' is already actively assigned to another product unit."
                        )
                    if existing_card["status"] in ("revoked", "disabled"):
                        raise ValueError(
                            f"NFC card '{clean_nfc_num}' is {existing_card['status']} and cannot be assigned."
                        )
                    nfc_card_id = int(existing_card["id"])
                    conn.execute(
                        """
                        UPDATE nfc_cards
                        SET status = 'assigned', nfc_ref = ?, physical_uid = ?, uid_source = ?,
                            nfc_token_id = ?, nfc_signed_token = ?, nfc_verification_url = ?,
                            nfc_token_status = 'active', nfc_token_issued_at = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            nfc_ref_val, clean_phys_uid, uid_src,
                            nfc_signed["nfc_token_id"], nfc_signed["nfc_signed_token"], nfc_signed["nfc_verification_url"],
                            now, now, nfc_card_id,
                        ),
                    )
                else:
                    cur_card = conn.execute(
                        """
                        INSERT INTO nfc_cards (
                            card_number, nfc_ref, card_uid, physical_uid, uid_source, mode, status,
                            assurance_level, reader_name, nfc_token_id, nfc_signed_token,
                            nfc_verification_url, nfc_token_status, nfc_token_issued_at,
                            nfc_scan_count, notes, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, 'assigned', ?, ?, ?, ?, ?, 'active', ?, 0, ?, ?, ?)
                        """,
                        (
                            clean_nfc_num,
                            nfc_ref_val,
                            uid_val,
                            clean_phys_uid,
                            uid_src,
                            nfc_mode,
                            assurance_for_mode(nfc_mode),
                            nfc_reader_name,
                            nfc_signed["nfc_token_id"],
                            nfc_signed["nfc_signed_token"],
                            nfc_signed["nfc_verification_url"],
                            now,
                            f"Assigned during registration of {product_code}",
                            now,
                            now,
                        ),
                    )
                    nfc_card_id = int(cur_card.lastrowid)

                conn.execute(
                    """
                    INSERT INTO nfc_token_history (nfc_card_id, nfc_token_id, status, issued_at, reason)
                    VALUES (?, ?, 'active', ?, 'Initial registration')
                    """,
                    (nfc_card_id, nfc_signed["nfc_token_id"], now),
                )
                conn.execute(
                    """
                    INSERT INTO nfc_assignments (nfc_card_id, product_unit_id, status, assigned_by, assigned_at, reason)
                    VALUES (?, ?, 'active', ?, ?, 'Initial registration')
                    """,
                    (nfc_card_id, unit_id, actor_username, now),
                )
                if nfc_mode == "simulated":
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO nfc_tags (tag_reference, product_unit_id, simulated_uid, status, is_simulated, notes, created_at)
                        VALUES (?, ?, ?, 'active', 1, ?, ?)
                        """,
                        (clean_nfc_num, unit_id, uid_val, f"Synced from Add Product ({product_code})", now),
                    )

            # 6. Sign Ed25519 QR v2 token & save inside the SAME transaction
            signed = self.qr_service.sign_product_identity_v2(
                product_code=product_code,
                serial_number=serial_number,
                auth_id=auth_id,
                ai_class_name=ai_class_name,
                batch_number=batch_number.strip(),
                base_url=base_url,
                product_id_num=product_id,
            )
            ensure_runtime_dirs()
            qr_png = self.qr_service.generate_qr_png_bytes(signed["verification_url"], box_size=10, border=4)
            qr_path = QR_EXPORTS_DIR / f"QR_{serial_number}_{signed['token_id']}.png"
            qr_path.write_bytes(qr_png)

            conn.execute(
                """
                INSERT INTO qr_codes (
                    product_unit_id, payload_version, nonce, token_id, payload_string,
                    verification_url, signature_b64, public_key_fingerprint, qr_image_path,
                    status, is_current, scan_count, issued_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', 1, 0, ?)
                """,
                (
                    unit_id,
                    signed["payload_version"],
                    signed["nonce"],
                    signed["token_id"],
                    signed["payload_string"],
                    signed["verification_url"],
                    signed["signature_b64"],
                    signed["public_key_fingerprint"],
                    str(qr_path),
                    now,
                ),
            )

            self._log_audit(
                conn,
                actor=actor_username,
                action="PRODUCT_REGISTERED",
                entity_type="product_unit",
                entity_id=product_code,
                details={
                    "serial_number": serial_number,
                    "auth_id": auth_id,
                    "ai_class": ai_class_name,
                    "ai_supported": bool(ai_supported),
                    "nfc_card": clean_nfc_num or None,
                    "nfc_mode": nfc_mode,
                    "qr_token_id": signed["token_id"],
                },
            )

        # Render & cache front/back card PNGs cleanly outside transaction lock
        full_view = self.get_full_product_view(product_code=product_code)
        assert full_view is not None
        self.generate_and_store_card_assets(full_view)
        return full_view

    def generate_and_store_card_assets(self, unit: Dict[str, Any]) -> Dict[str, bytes]:
        """Generate Front PNG, Back PNG, PDF (ID-1 size), and QR SVG."""
        ensure_runtime_dirs()
        qr_target = unit.get("verification_url") or unit.get("payload_string") or ""
        front_png = render_card_front_png(
            unit=unit,
            qr_data=qr_target,
            product_image_path=unit.get("primary_image_path") or unit.get("image_path"),
        )
        back_png = render_card_back_png(
            unit=unit,
            verification_url=qr_target,
        )
        card_pdf = generate_card_pdf_bytes(front_png=front_png, back_png=back_png, unit=unit)
        qr_svg = generate_qr_svg_bytes(qr_target)
        qr_png = self.qr_service.generate_qr_png_bytes(qr_target, box_size=10, border=4)

        code = unit.get("product_code") or f"PKB-{unit.get('product_id', 0)}"
        (CARDS_EXPORT_DIR / f"{code}_front.png").write_bytes(front_png)
        (CARDS_EXPORT_DIR / f"{code}_back.png").write_bytes(back_png)
        (CARDS_EXPORT_DIR / f"{code}_card.pdf").write_bytes(card_pdf)

        return {
            "front_png": front_png,
            "back_png": back_png,
            "card_pdf": card_pdf,
            "qr_svg": qr_svg,
            "qr_png": qr_png,
        }

    # ------------------------------------------------------------------
    # Full Digital Product Identity Queries
    # ------------------------------------------------------------------
    def _enrich_unit_row(self, conn: sqlite3.Connection, row: sqlite3.Row) -> Dict[str, Any]:
        item = dict(row)
        unit_id = int(item["unit_id"])
        product_id = int(item["product_id"])

        # Images
        imgs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, image_role, file_path, original_filename, uploaded_at FROM product_images WHERE product_id = ? ORDER BY CASE image_role WHEN 'front' THEN 1 WHEN 'back' THEN 2 WHEN 'logo' THEN 3 WHEN 'packaging' THEN 4 WHEN 'label' THEN 5 ELSE 6 END, id ASC",
                (product_id,),
            ).fetchall()
        ]
        item["images"] = imgs
        front = next((i["file_path"] for i in imgs if i["image_role"] == "front" and Path(i["file_path"]).is_file()), None)
        logo = next((i["file_path"] for i in imgs if i["image_role"] == "logo" and Path(i["file_path"]).is_file()), None)
        any_img = next((i["file_path"] for i in imgs if Path(i["file_path"]).is_file()), None)
        legacy_img = item.get("image_path") if item.get("image_path") and Path(item["image_path"]).is_file() else None
        item["primary_image_path"] = front or any_img or legacy_img or ""
        item["logo_image_path"] = logo or ""

        # Active NFC Card assignment
        nfc_row = conn.execute(
            """
            SELECT c.id AS nfc_card_id, c.card_number, c.nfc_ref, c.card_uid,
                   c.physical_uid, c.uid_source, c.mode, c.status AS card_status,
                   c.assurance_level, c.reader_name, c.nfc_token_id, c.nfc_signed_token,
                   c.nfc_verification_url, c.nfc_token_status, c.nfc_token_issued_at,
                   c.nfc_scan_count, c.nfc_last_scanned_at,
                   a.assigned_at, a.assigned_by
            FROM nfc_assignments a
            JOIN nfc_cards c ON c.id = a.nfc_card_id
            WHERE a.product_unit_id = ? AND a.status = 'active'
            LIMIT 1
            """,
            (unit_id,),
        ).fetchone()
        if nfc_row:
            ver_url_nfc = str(nfc_row["nfc_verification_url"] or "")
            ndef_len = estimate_ndef_uri_bytes(ver_url_nfc) if ver_url_nfc else 0
            item["nfc_card_id"] = nfc_row["nfc_card_id"]
            item["nfc_card_number"] = nfc_row["card_number"]
            item["nfc_ref"] = nfc_row["nfc_ref"] or nfc_row["card_number"]
            item["nfc_card_uid"] = nfc_row["card_uid"]
            item["physical_uid"] = nfc_row["physical_uid"] or ""
            item["uid_source"] = nfc_row["uid_source"] or "none"
            item["nfc_mode"] = nfc_row["mode"]
            item["nfc_card_status"] = nfc_row["card_status"]
            item["nfc_assignment_status"] = "Assigned"
            item["nfc_assurance_level"] = nfc_row["assurance_level"]
            item["nfc_assigned_at"] = nfc_row["assigned_at"]
            item["nfc_token_id"] = nfc_row["nfc_token_id"] or ""
            item["nfc_signed_token"] = nfc_row["nfc_signed_token"] or ""
            item["nfc_verification_url"] = ver_url_nfc
            item["nfc_token_status"] = nfc_row["nfc_token_status"] or "active"
            item["nfc_token_issued_at"] = nfc_row["nfc_token_issued_at"]
            item["nfc_scan_count"] = int(nfc_row["nfc_scan_count"] or 0)
            item["nfc_last_scanned_at"] = nfc_row["nfc_last_scanned_at"]
            item["nfc_ndef_bytes"] = ndef_len
            item["nfc_tag_compatibility"] = nfc_tag_compatibility(ndef_len) if ndef_len else ""
        else:
            item["nfc_card_id"] = None
            item["nfc_card_number"] = ""
            item["nfc_ref"] = ""
            item["nfc_card_uid"] = ""
            item["physical_uid"] = ""
            item["uid_source"] = "none"
            item["nfc_mode"] = ""
            item["nfc_card_status"] = "unassigned"
            item["nfc_assignment_status"] = "Unassigned"
            item["nfc_assurance_level"] = "No NFC card assigned"
            item["nfc_assigned_at"] = None
            item["nfc_token_id"] = ""
            item["nfc_signed_token"] = ""
            item["nfc_verification_url"] = ""
            item["nfc_token_status"] = "none"
            item["nfc_token_issued_at"] = None
            item["nfc_scan_count"] = 0
            item["nfc_last_scanned_at"] = None
            item["nfc_ndef_bytes"] = 0
            item["nfc_tag_compatibility"] = ""

        # NFC assignment history
        item["nfc_history"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT c.card_number, c.mode, a.status, a.assigned_by, a.assigned_at, a.unassigned_at, a.reason
                FROM nfc_assignments a
                JOIN nfc_cards c ON c.id = a.nfc_card_id
                WHERE a.product_unit_id = ?
                ORDER BY a.id DESC
                """,
                (unit_id,),
            ).fetchall()
        ]

        # QR history
        item["qr_history"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, payload_version, token_id, status, is_current, scan_count, issued_at, revoked_at, revocation_reason
                FROM qr_codes WHERE product_unit_id = ? ORDER BY id DESC
                """,
                (unit_id,),
            ).fetchall()
        ]

        # Verification stats for this unit
        v_stat = conn.execute(
            """
            SELECT COUNT(*) AS cnt, MAX(created_at) AS last_dt
            FROM verification_logs
            WHERE product_unit_id = ? OR serial_number = ?
            """,
            (unit_id, item["serial_number"]),
        ).fetchone()
        item["verification_count"] = int(v_stat["cnt"]) if v_stat else 0
        item["last_verified_at"] = v_stat["last_dt"] if v_stat else None
        return item

    def get_full_product_view(
        self,
        *,
        product_code: Optional[str] = None,
        unit_id: Optional[int] = None,
        serial_number: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        base_sql = self.db._unit_select_sql()
        with self.db._connect() as conn:
            if product_code:
                row = conn.execute(
                    base_sql + " WHERE p.product_code = ? COLLATE NOCASE ORDER BY u.id DESC LIMIT 1",
                    (product_code.strip(),),
                ).fetchone()
            elif unit_id is not None:
                row = conn.execute(base_sql + " WHERE u.id = ? LIMIT 1", (int(unit_id),)).fetchone()
            elif serial_number:
                row = conn.execute(
                    base_sql + " WHERE u.serial_number = ? COLLATE NOCASE LIMIT 1",
                    (serial_number.strip(),),
                ).fetchone()
            else:
                return None
            return self._enrich_unit_row(conn, row) if row else None

    def list_registry_units(
        self,
        *,
        search: str = "",
        brand_filter: str = "all",
        category_filter: str = "all",
        status_filter: str = "all",
        page: int = 1,
        page_size: int = 10,
    ) -> Tuple[List[Dict[str, Any]], int]:
        conditions: List[str] = []
        params: List[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            conditions.append(
                """(
                    p.product_code LIKE ? OR p.product_name LIKE ? OR p.brand_name LIKE ?
                    OR u.serial_number LIKE ? OR u.auth_id LIKE ? OR m.name LIKE ? OR u.batch_number LIKE ?
                    OR EXISTS (
                        SELECT 1 FROM nfc_assignments na JOIN nfc_cards nc ON nc.id = na.nfc_card_id
                        WHERE na.product_unit_id = u.id AND na.status = 'active' AND nc.card_number LIKE ?
                    )
                )"""
            )
            params.extend([like] * 8)
        if brand_filter and brand_filter != "all":
            conditions.append("p.brand_name = ?")
            params.append(brand_filter)
        if category_filter and category_filter != "all":
            conditions.append("p.category = ?")
            params.append(category_filter)
        if status_filter in ("active", "revoked"):
            conditions.append("u.status = ?")
            params.append(status_filter)

        where_sql = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        offset = max(0, (max(1, page) - 1) * page_size)

        with self.db._connect() as conn:
            total = int(
                conn.execute(
                    f"""
                    SELECT COUNT(*) FROM product_units u
                    JOIN products p ON p.id = u.product_id
                    JOIN manufacturers m ON m.id = p.manufacturer_id
                    {where_sql}
                    """,
                    tuple(params),
                ).fetchone()[0]
            )
            rows = conn.execute(
                self.db._unit_select_sql() + where_sql + " ORDER BY u.registered_at DESC, u.id DESC LIMIT ? OFFSET ?",
                tuple(params + [int(page_size), int(offset)]),
            ).fetchall()
            items = [self._enrich_unit_row(conn, r) for r in rows]
        return items, total

    def get_distinct_brands(self) -> List[str]:
        with self.db._connect() as conn:
            return [r[0] for r in conn.execute("SELECT DISTINCT brand_name FROM products ORDER BY brand_name ASC").fetchall()]

    def get_distinct_categories(self) -> List[str]:
        with self.db._connect() as conn:
            return [r[0] for r in conn.execute("SELECT DISTINCT category FROM products ORDER BY category ASC").fetchall()]

    # ------------------------------------------------------------------
    # Editing Product Metadata
    # ------------------------------------------------------------------
    def update_product_and_unit(
        self,
        *,
        unit_id: int,
        product_name: str,
        brand_name: str,
        manufacturer_name: str,
        category: str,
        description: str,
        country_of_origin: str,
        weight_volume: str,
        price: Optional[float],
        currency: str,
        sku: str,
        batch_number: str,
        manufacturing_date: str,
        expiry_date: Optional[str],
        actor_username: str = "admin",
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        with self.db._connect() as conn:
            row = conn.execute("SELECT product_id, serial_number FROM product_units WHERE id = ?", (unit_id,)).fetchone()
            if not row:
                raise ValueError("Product unit not found.")
            mfr_id = self._ensure_manufacturer_in_tx(conn, manufacturer_name, country_of_origin)
            conn.execute(
                """
                UPDATE products
                SET product_name = ?, brand_name = ?, manufacturer_id = ?, category = ?,
                    description = ?, country_of_origin = ?, weight_volume = ?, price = ?,
                    currency = ?, sku = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    product_name.strip(),
                    brand_name.strip(),
                    mfr_id,
                    category.strip(),
                    description.strip(),
                    country_of_origin.strip(),
                    weight_volume.strip(),
                    float(price) if price is not None and price > 0 else None,
                    (currency or "PKR").strip().upper(),
                    sku.strip(),
                    now,
                    row["product_id"],
                ),
            )
            conn.execute(
                """
                UPDATE product_units
                SET batch_number = ?, manufacturing_date = ?, expiry_date = ?, updated_at = ?
                WHERE id = ?
                """,
                (batch_number.strip(), manufacturing_date, expiry_date or None, now, unit_id),
            )
            self._log_audit(
                conn,
                actor=actor_username,
                action="PRODUCT_UPDATED",
                entity_type="product_unit",
                entity_id=row["serial_number"],
                details={"product_name": product_name.strip(), "batch_number": batch_number.strip()},
            )
        updated = self.get_full_product_view(unit_id=unit_id)
        assert updated is not None
        return updated

    # ------------------------------------------------------------------
    # QR Reissue, Revocation & Token Status Verification
    # ------------------------------------------------------------------
    def check_qr_token_status(self, token_id: str) -> Dict[str, Any]:
        """Look up whether a signed token's nonce/token_id is active, revoked, or superseded."""
        with self.db._connect() as conn:
            row = conn.execute(
                "SELECT id, product_unit_id, status, is_current, scan_count, revoked_at, revocation_reason FROM qr_codes WHERE token_id = ? LIMIT 1",
                (token_id.strip(),),
            ).fetchone()
            if not row:
                return {"found": False, "status": "not_in_registry", "is_current": False}
            return {
                "found": True,
                "qr_id": row["id"],
                "product_unit_id": row["product_unit_id"],
                "status": row["status"],
                "is_current": bool(row["is_current"]),
                "scan_count": int(row["scan_count"]),
                "revoked_at": row["revoked_at"],
                "revocation_reason": row["revocation_reason"],
            }

    def reissue_qr_code(
        self,
        *,
        unit_id: int,
        base_url: str,
        actor_username: str = "admin",
        reason: str = "Reissued by administrator",
    ) -> Dict[str, Any]:
        """Invalidate previous QR token as 'superseded' and issue a fresh signed PB2 QR token."""
        unit = self.get_full_product_view(unit_id=unit_id)
        if not unit:
            raise ValueError("Product unit not found.")
        signed = self.qr_service.sign_product_identity_v2(
            product_code=unit["product_code"],
            serial_number=unit["serial_number"],
            auth_id=unit["auth_id"],
            ai_class_name=unit["ai_class_name"],
            batch_number=unit["batch_number"],
            base_url=base_url,
            product_id_num=int(unit["product_id"]),
        )
        qr_png = self.qr_service.generate_qr_png_bytes(signed["verification_url"], box_size=10, border=4)
        qr_path = QR_EXPORTS_DIR / f"QR_{unit['serial_number']}_{signed['token_id']}.png"
        ensure_runtime_dirs()
        qr_path.write_bytes(qr_png)

        now = utc_now_iso()
        with self.db._connect() as conn:
            conn.execute(
                """
                UPDATE qr_codes
                SET is_current = 0, status = 'superseded', revoked_at = ?, revocation_reason = ?
                WHERE product_unit_id = ? AND is_current = 1
                """,
                (now, reason, unit_id),
            )
            conn.execute(
                """
                INSERT INTO qr_codes (
                    product_unit_id, payload_version, nonce, token_id, payload_string,
                    verification_url, signature_b64, public_key_fingerprint, qr_image_path,
                    status, is_current, scan_count, issued_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', 1, 0, ?)
                """,
                (
                    unit_id,
                    signed["payload_version"],
                    signed["nonce"],
                    signed["token_id"],
                    signed["payload_string"],
                    signed["verification_url"],
                    signed["signature_b64"],
                    signed["public_key_fingerprint"],
                    str(qr_path),
                    now,
                ),
            )
            self._log_audit(
                conn,
                actor=actor_username,
                action="QR_REISSUED",
                entity_type="product_unit",
                entity_id=unit["product_code"],
                details={"new_token_id": signed["token_id"], "reason": reason},
            )
        refreshed = self.get_full_product_view(unit_id=unit_id)
        assert refreshed is not None
        self.generate_and_store_card_assets(refreshed)
        return refreshed

    def revoke_qr_code(
        self,
        *,
        unit_id: int,
        reason: str = "Revoked by administrator",
        actor_username: str = "admin",
    ) -> bool:
        now = utc_now_iso()
        with self.db._connect() as conn:
            cur = conn.execute(
                """
                UPDATE qr_codes
                SET status = 'revoked', revoked_at = ?, revocation_reason = ?
                WHERE product_unit_id = ? AND is_current = 1
                """,
                (now, reason.strip() or "Revoked by administrator", unit_id),
            )
            if cur.rowcount > 0:
                self._log_audit(
                    conn,
                    actor=actor_username,
                    action="QR_REVOKED",
                    entity_type="product_unit",
                    entity_id=str(unit_id),
                    details={"reason": reason},
                )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # iPhone NDEF NFC Token Lifecycle & Verification (Separate from QR!)
    # ------------------------------------------------------------------
    def reissue_nfc_token(
        self,
        *,
        unit_id: int,
        base_url: str,
        actor_username: str = "admin",
        reason: str = "Reissued NFC URL token",
    ) -> Dict[str, Any]:
        """Supersede old N1 NFC token and issue a fresh separate signed /?nfc= URL."""
        unit = self.get_full_product_view(unit_id=unit_id)
        if not unit or not unit.get("nfc_card_id"):
            raise ValueError("No active NFC card/reference is assigned to this product unit.")
        nfc_ref = str(unit.get("nfc_ref") or unit.get("nfc_card_number"))
        signed = self.qr_service.sign_nfc_token(
            nfc_ref=nfc_ref,
            product_code=unit["product_code"],
            serial_number=unit["serial_number"],
            auth_id=unit["auth_id"],
            base_url=base_url,
        )
        now = utc_now_iso()
        with self.db._connect() as conn:
            conn.execute(
                "UPDATE nfc_token_history SET status = 'superseded', revoked_at = ?, reason = ? WHERE nfc_card_id = ? AND status = 'active'",
                (now, reason, unit["nfc_card_id"]),
            )
            conn.execute(
                """
                UPDATE nfc_cards
                SET nfc_token_id = ?, nfc_signed_token = ?, nfc_verification_url = ?,
                    nfc_token_status = 'active', nfc_token_issued_at = ?, nfc_scan_count = 0, updated_at = ?
                WHERE id = ?
                """,
                (
                    signed["nfc_token_id"],
                    signed["nfc_signed_token"],
                    signed["nfc_verification_url"],
                    now,
                    now,
                    unit["nfc_card_id"],
                ),
            )
            conn.execute(
                "INSERT INTO nfc_token_history (nfc_card_id, nfc_token_id, status, issued_at, reason) VALUES (?, ?, 'active', ?, ?)",
                (unit["nfc_card_id"], signed["nfc_token_id"], now, reason),
            )
            self._log_audit(
                conn,
                actor=actor_username,
                action="NFC_TOKEN_REISSUED",
                entity_type="nfc_card",
                entity_id=nfc_ref,
                details={"new_token_id": signed["nfc_token_id"], "reason": reason},
            )
        refreshed = self.get_full_product_view(unit_id=unit_id)
        assert refreshed is not None
        return refreshed

    def revoke_nfc_token(
        self,
        *,
        unit_id: int,
        actor_username: str = "admin",
        reason: str = "Revoked by administrator",
    ) -> bool:
        now = utc_now_iso()
        with self.db._connect() as conn:
            row = conn.execute(
                "SELECT nfc_card_id FROM nfc_assignments WHERE product_unit_id = ? AND status = 'active' LIMIT 1",
                (unit_id,),
            ).fetchone()
            if not row:
                return False
            conn.execute(
                "UPDATE nfc_cards SET nfc_token_status = 'revoked', updated_at = ? WHERE id = ?",
                (now, row["nfc_card_id"]),
            )
            conn.execute(
                "UPDATE nfc_token_history SET status = 'revoked', revoked_at = ?, reason = ? WHERE nfc_card_id = ? AND status = 'active'",
                (now, reason, row["nfc_card_id"]),
            )
            self._log_audit(
                conn,
                actor=actor_username,
                action="NFC_TOKEN_REVOKED",
                entity_type="nfc_card",
                entity_id=str(row["nfc_card_id"]),
                details={"reason": reason},
            )
            return True

    def resolve_nfc_token_url(
        self,
        raw_input: str,
        *,
        allowed_base_url: str = "https://pakbrandai.streamlit.app",
        increment_scan: bool = True,
    ) -> Dict[str, Any]:
        """
        Validate a compact N1.<token_id>.<sig> NFC URL opened from an iPhone 14 Pro (or pasted manually).
        Distinct from QR PB2 verification. Never claims hardware non-clonability for static URLs.
        """
        token_id = self.qr_service.parse_nfc_token_id(raw_input, allowed_base_url=allowed_base_url)
        if not token_id:
            return {
                "passed": False,
                "status": "invalid_format",
                "message": "NFC URL or token does not match the PakBrand AI N1 signed format.",
                "unit": None,
                "card": None,
                "scan_count": 0,
            }

        with self.db._connect() as conn:
            card_row = conn.execute(
                "SELECT * FROM nfc_cards WHERE nfc_token_id = ? LIMIT 1", (token_id,)
            ).fetchone()
            hist_row = None
            if not card_row:
                hist_row = conn.execute(
                    "SELECT * FROM nfc_token_history WHERE nfc_token_id = ? ORDER BY id DESC LIMIT 1",
                    (token_id,),
                ).fetchone()
                if hist_row:
                    return {
                        "passed": False,
                        "status": str(hist_row["status"]),
                        "message": f"This NFC verification URL token has been {str(hist_row['status']).upper()} and is no longer valid.",
                        "unit": None,
                        "card": None,
                        "scan_count": 0,
                    }
                return {
                    "passed": False,
                    "status": "not_found",
                    "message": "No registered NFC reference matches this verification URL token.",
                    "unit": None,
                    "card": None,
                    "scan_count": 0,
                }

            card = dict(card_row)
            assign_row = conn.execute(
                "SELECT product_unit_id FROM nfc_assignments WHERE nfc_card_id = ? AND status = 'active' LIMIT 1",
                (card["id"],),
            ).fetchone()
            if not assign_row:
                return {
                    "passed": False,
                    "status": "unassigned",
                    "message": "This NFC reference is no longer actively assigned to a product unit.",
                    "unit": None,
                    "card": card,
                    "scan_count": int(card.get("nfc_scan_count") or 0),
                }
            unit_id = int(assign_row["product_unit_id"])

        unit = self.get_full_product_view(unit_id=unit_id)
        if not unit:
            return {
                "passed": False,
                "status": "not_found",
                "message": "Associated product unit could not be found.",
                "unit": None,
                "card": card,
                "scan_count": 0,
            }

        # Verify Ed25519 signature strictly against authoritative DB record!
        sig_check = self.qr_service.verify_nfc_token_against_record(
            raw_input,
            nfc_ref=str(card.get("nfc_ref") or card["card_number"]),
            product_code=str(unit["product_code"]),
            serial_number=str(unit["serial_number"]),
            auth_id=str(unit["auth_id"]),
            allowed_base_url=allowed_base_url,
        )
        if not sig_check.valid:
            return {
                "passed": False,
                "status": "invalid_signature",
                "message": sig_check.message,
                "unit": None,
                "card": card,
                "qr_result": sig_check,
                "scan_count": int(card.get("nfc_scan_count") or 0),
            }

        if card.get("nfc_token_status") in ("revoked", "superseded"):
            return {
                "passed": False,
                "status": str(card["nfc_token_status"]),
                "message": f"This NFC verification token has been {str(card['nfc_token_status']).upper()}.",
                "unit": unit,
                "card": card,
                "qr_result": sig_check,
                "scan_count": int(card.get("nfc_scan_count") or 0),
            }

        if card.get("status") in ("revoked", "disabled"):
            return {
                "passed": False,
                "status": str(card["status"]),
                "message": f"NFC reference '{card.get('nfc_ref') or card['card_number']}' is {str(card['status']).upper()}.",
                "unit": unit,
                "card": card,
                "qr_result": sig_check,
                "scan_count": int(card.get("nfc_scan_count") or 0),
            }

        if unit.get("status") == "revoked":
            return {
                "passed": False,
                "status": "unit_revoked",
                "message": f"Product unit '{unit['serial_number']}' has been REVOKED in the registry.",
                "unit": unit,
                "card": card,
                "qr_result": sig_check,
                "scan_count": int(card.get("nfc_scan_count") or 0),
            }

        scan_count = int(card.get("nfc_scan_count") or 0)
        if increment_scan:
            now = utc_now_iso()
            with self.db._connect() as conn:
                conn.execute(
                    "UPDATE nfc_cards SET nfc_scan_count = nfc_scan_count + 1, nfc_last_scanned_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, card["id"]),
                )
                scan_count = int(
                    conn.execute("SELECT nfc_scan_count FROM nfc_cards WHERE id = ?", (card["id"],)).fetchone()[0]
                )
        return {
            "passed": True,
            "status": "valid",
            "message": (
                "Signed NDEF NFC URL verified against active registry record. "
                "Note: static URLs can be copied — this does NOT prove physical hardware authentication."
            ),
            "unit": unit,
            "card": card,
            "qr_result": sig_check,
            "scan_count": scan_count,
        }

    # ------------------------------------------------------------------
    # NFC Card Management (Assign, Replace, Unassign, Revoke, Lookup)
    # ------------------------------------------------------------------
    def assign_or_replace_nfc_card(
        self,
        *,
        unit_id: int,
        mode: str,
        card_number: str = "",
        card_uid: str = "",
        physical_uid: str = "",
        reader_name: str = "",
        base_url: str = "https://pakbrandai.streamlit.app",
        actor_username: str = "admin",
        reason: str = "Assigned / replaced NFC card",
    ) -> Dict[str, Any]:
        """Assign a new or available NFC card (incl. iphone_ndef) preserving previous assignment history."""
        if mode not in ("iphone_ndef", "physical", "manual", "simulated"):
            raise ValueError("Invalid NFC mode.")
        clean_phys_uid = ""
        if physical_uid and physical_uid.strip():
            ok_u, res_u = validate_physical_uid(physical_uid)
            if not ok_u:
                raise ValueError(res_u)
            clean_phys_uid = res_u

        now = utc_now_iso()
        with self.db._connect() as conn:
            unit_row = conn.execute(
                """
                SELECT u.id, u.serial_number, u.auth_id, p.product_code
                FROM product_units u JOIN products p ON p.id = u.product_id
                WHERE u.id = ?
                """,
                (unit_id,),
            ).fetchone()
            if not unit_row:
                raise ValueError("Product unit not found.")

            if mode == "iphone_ndef":
                r_seq = self._next_sequence(conn, "nfc_ref")
                clean_num = f"PKB-NFC-{r_seq:06d}"
                while conn.execute("SELECT 1 FROM nfc_cards WHERE card_number = ? OR nfc_ref = ?", (clean_num, clean_num)).fetchone():
                    r_seq = self._next_sequence(conn, "nfc_ref")
                    clean_num = f"PKB-NFC-{r_seq:06d}"
                uid_val = clean_phys_uid
                uid_src = "manual_nfc_tools" if clean_phys_uid else "none"
            elif mode == "simulated":
                n_seq = self._next_sequence(conn, "sim_nfc")
                clean_num = f"SIM-NFC-{n_seq:06d}"
                while conn.execute("SELECT 1 FROM nfc_cards WHERE card_number = ?", (clean_num,)).fetchone():
                    n_seq = self._next_sequence(conn, "sim_nfc")
                    clean_num = f"SIM-NFC-{n_seq:06d}"
                uid_val = ":".join(secrets.token_hex(7).upper()[i : i + 2] for i in range(0, 14, 2))
                uid_src = "simulated"
            else:
                ok, res = validate_nfc_number(card_number)
                if not ok:
                    raise ValueError(res)
                clean_num = res
                uid_val = (clean_phys_uid or card_uid or clean_num).strip().upper()
                uid_src = "pcsc_reader" if mode == "physical" else ("manual_nfc_tools" if clean_phys_uid else "none")

            if clean_phys_uid:
                dup_uid = conn.execute(
                    """
                    SELECT a.product_unit_id, c.card_number FROM nfc_cards c
                    JOIN nfc_assignments a ON a.nfc_card_id = c.id AND a.status = 'active'
                    WHERE c.physical_uid = ? COLLATE NOCASE LIMIT 1
                    """,
                    (clean_phys_uid,),
                ).fetchone()
                if dup_uid and int(dup_uid["product_unit_id"]) != int(unit_id):
                    raise ValueError(f"Physical NFC UID '{clean_phys_uid}' is already assigned to '{dup_uid['card_number']}'.")

            nfc_signed = self.qr_service.sign_nfc_token(
                nfc_ref=clean_num,
                product_code=str(unit_row["product_code"]),
                serial_number=str(unit_row["serial_number"]),
                auth_id=str(unit_row["auth_id"]),
                base_url=base_url,
            )

            existing_card = conn.execute(
                "SELECT id, status FROM nfc_cards WHERE card_number = ? COLLATE NOCASE", (clean_num,)
            ).fetchone()
            if existing_card:
                if existing_card["status"] in ("revoked", "disabled"):
                    raise ValueError(f"NFC card '{clean_num}' is {existing_card['status']}.")
                act = conn.execute(
                    "SELECT product_unit_id FROM nfc_assignments WHERE nfc_card_id = ? AND status = 'active'",
                    (existing_card["id"],),
                ).fetchone()
                if act and int(act["product_unit_id"]) != int(unit_id):
                    raise ValueError(f"NFC card '{clean_num}' is already assigned to another unit.")
                if act and int(act["product_unit_id"]) == int(unit_id):
                    return {"card_number": clean_num, "nfc_ref": clean_num, "mode": mode, "status": "assigned"}
                new_card_id = int(existing_card["id"])
                conn.execute(
                    """
                    UPDATE nfc_cards
                    SET status = 'assigned', nfc_ref = ?, physical_uid = ?, uid_source = ?,
                        nfc_token_id = ?, nfc_signed_token = ?, nfc_verification_url = ?,
                        nfc_token_status = 'active', nfc_token_issued_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        clean_num, clean_phys_uid, uid_src,
                        nfc_signed["nfc_token_id"], nfc_signed["nfc_signed_token"],
                        nfc_signed["nfc_verification_url"], now, now, new_card_id,
                    ),
                )
            else:
                cur_c = conn.execute(
                    """
                    INSERT INTO nfc_cards (
                        card_number, nfc_ref, card_uid, physical_uid, uid_source, mode, status,
                        assurance_level, reader_name, nfc_token_id, nfc_signed_token,
                        nfc_verification_url, nfc_token_status, nfc_token_issued_at,
                        nfc_scan_count, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'assigned', ?, ?, ?, ?, ?, 'active', ?, 0, ?, ?, ?)
                    """,
                    (
                        clean_num, clean_num, uid_val, clean_phys_uid, uid_src, mode,
                        assurance_for_mode(mode), reader_name,
                        nfc_signed["nfc_token_id"], nfc_signed["nfc_signed_token"],
                        nfc_signed["nfc_verification_url"], now, reason, now, now,
                    ),
                )
                new_card_id = int(cur_c.lastrowid)

            conn.execute(
                "INSERT INTO nfc_token_history (nfc_card_id, nfc_token_id, status, issued_at, reason) VALUES (?, ?, 'active', ?, ?)",
                (new_card_id, nfc_signed["nfc_token_id"], now, reason),
            )

            # Close any previous active assignment on this unit as 'replaced'
            prev = conn.execute(
                "SELECT id, nfc_card_id FROM nfc_assignments WHERE product_unit_id = ? AND status = 'active'",
                (unit_id,),
            ).fetchone()
            if prev:
                conn.execute(
                    "UPDATE nfc_assignments SET status = 'replaced', unassigned_at = ?, reason = ? WHERE id = ?",
                    (now, reason, prev["id"]),
                )
                conn.execute(
                    "UPDATE nfc_cards SET status = 'available', updated_at = ? WHERE id = ? AND status = 'assigned'",
                    (now, prev["nfc_card_id"]),
                )

            conn.execute(
                """
                INSERT INTO nfc_assignments (nfc_card_id, product_unit_id, status, assigned_by, assigned_at, reason)
                VALUES (?, ?, 'active', ?, ?, ?)
                """,
                (new_card_id, unit_id, actor_username, now, reason),
            )
            if mode == "simulated":
                conn.execute(
                    """
                    INSERT OR IGNORE INTO nfc_tags (tag_reference, product_unit_id, simulated_uid, status, is_simulated, notes, created_at)
                    VALUES (?, ?, ?, 'active', 1, ?, ?)
                    """,
                    (clean_num, unit_id, uid_val, reason, now),
                )
            self._log_audit(
                conn,
                actor=actor_username,
                action="NFC_REPLACED" if prev else "NFC_ASSIGNED",
                entity_type="nfc_card",
                entity_id=clean_num,
                details={"unit_id": unit_id, "serial": unit_row["serial_number"], "mode": mode},
            )
            return {"card_number": clean_num, "card_uid": uid_val, "mode": mode, "status": "assigned"}

    def unassign_nfc_card(
        self, *, unit_id: int, actor_username: str = "admin", reason: str = "Unassigned by administrator"
    ) -> bool:
        now = utc_now_iso()
        with self.db._connect() as conn:
            prev = conn.execute(
                "SELECT id, nfc_card_id FROM nfc_assignments WHERE product_unit_id = ? AND status = 'active'",
                (unit_id,),
            ).fetchone()
            if not prev:
                return False
            conn.execute(
                "UPDATE nfc_assignments SET status = 'unassigned', unassigned_at = ?, reason = ? WHERE id = ?",
                (now, reason, prev["id"]),
            )
            conn.execute(
                "UPDATE nfc_cards SET status = 'available', updated_at = ? WHERE id = ?",
                (now, prev["nfc_card_id"]),
            )
            self._log_audit(
                conn,
                actor=actor_username,
                action="NFC_UNASSIGNED",
                entity_type="nfc_card",
                entity_id=str(prev["nfc_card_id"]),
                details={"unit_id": unit_id, "reason": reason},
            )
            return True

    def set_nfc_card_status(
        self, *, card_number: str, new_status: str, actor_username: str = "admin", reason: str = ""
    ) -> bool:
        if new_status not in ("available", "assigned", "revoked", "disabled"):
            raise ValueError("Invalid NFC card status.")
        now = utc_now_iso()
        with self.db._connect() as conn:
            card = conn.execute(
                "SELECT id FROM nfc_cards WHERE card_number = ? COLLATE NOCASE", (card_number.strip(),)
            ).fetchone()
            if not card:
                return False
            conn.execute(
                "UPDATE nfc_cards SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, card["id"]),
            )
            if new_status in ("revoked", "disabled"):
                conn.execute(
                    "UPDATE nfc_assignments SET status = 'revoked', unassigned_at = ?, reason = ? WHERE nfc_card_id = ? AND status = 'active'",
                    (now, reason or f"Card marked {new_status}", card["id"]),
                )
            self._log_audit(
                conn,
                actor=actor_username,
                action=f"NFC_CARD_{new_status.upper()}",
                entity_type="nfc_card",
                entity_id=card_number.strip().upper(),
                details={"reason": reason},
            )
            return True

    def lookup_nfc_card(self, identifier: str) -> Dict[str, Any]:
        """Look up a scanned/entered NFC card number or UID across nfc_cards and legacy nfc_tags."""
        clean = (identifier or "").strip().upper()
        if not clean:
            return {"status": "empty", "message": "Enter or scan an NFC card number."}
        with self.db._connect() as conn:
            card = conn.execute(
                """
                SELECT * FROM nfc_cards
                WHERE card_number = ? COLLATE NOCASE
                   OR nfc_ref = ? COLLATE NOCASE
                   OR physical_uid = ? COLLATE NOCASE
                   OR card_uid = ? COLLATE NOCASE
                LIMIT 1
                """,
                (clean, clean, clean, clean),
            ).fetchone()
            if not card:
                # Fallback check against legacy simulated nfc_tags
                legacy = conn.execute(
                    "SELECT * FROM nfc_tags WHERE tag_reference = ? COLLATE NOCASE OR simulated_uid = ? COLLATE NOCASE LIMIT 1",
                    (clean, clean),
                ).fetchone()
                if legacy:
                    unit = self.get_full_product_view(unit_id=int(legacy["product_unit_id"]))
                    return {
                        "status": "registered" if legacy["status"] == "active" else legacy["status"],
                        "card": {
                            "card_number": legacy["tag_reference"],
                            "card_uid": legacy["simulated_uid"],
                            "mode": "simulated",
                            "status": legacy["status"],
                            "assurance_level": assurance_for_mode("simulated"),
                        },
                        "unit": unit,
                        "message": f"Matched simulated NFC tag '{legacy['tag_reference']}'.",
                    }
                return {
                    "status": "unregistered",
                    "card": None,
                    "unit": None,
                    "message": f"NFC card '{clean}' is not registered in PakBrand AI.",
                }

            card_dict = dict(card)
            if card_dict["status"] == "revoked":
                return {
                    "status": "revoked",
                    "card": card_dict,
                    "unit": None,
                    "message": f"NFC card '{card_dict['card_number']}' has been REVOKED.",
                }
            if card_dict["status"] == "disabled":
                return {
                    "status": "disabled",
                    "card": card_dict,
                    "unit": None,
                    "message": f"NFC card '{card_dict['card_number']}' is currently DISABLED.",
                }

            active_rows = conn.execute(
                "SELECT product_unit_id FROM nfc_assignments WHERE nfc_card_id = ? AND status = 'active'",
                (card_dict["id"],),
            ).fetchall()
            if len(active_rows) > 1:
                return {
                    "status": "duplicate_assignment",
                    "card": card_dict,
                    "unit": None,
                    "message": "Security warning: duplicate active assignments detected for this card.",
                }
            if len(active_rows) == 0:
                return {
                    "status": "unassigned",
                    "card": card_dict,
                    "unit": None,
                    "message": f"NFC card '{card_dict['card_number']}' exists but is not currently assigned to any unit.",
                }
            unit = self.get_full_product_view(unit_id=int(active_rows[0]["product_unit_id"]))
            return {
                "status": "registered",
                "card": card_dict,
                "unit": unit,
                "message": f"NFC card '{card_dict['card_number']}' is assigned to {unit['product_code'] if unit else 'unit'}.",
            }

    def list_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self.db._connect() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            ]
