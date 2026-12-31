"""SQLite persistence layer with parameterized SQL, foreign keys, PBKDF2 auth, and audit logs."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

from config.settings import ensure_runtime_dirs, get_db_path, get_secret_or_env

PBKDF2_ITERATIONS = 260_000


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_password(password: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 128-bit salt."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return digest.hex(), salt.hex()


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    """Verify a password in constant time."""
    if not password or not stored_hash or not salt_hex:
        return False
    try:
        salt = bytes.fromhex(salt_hex)
        expected = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS).hex()
        return hmac.compare_digest(expected, stored_hash)
    except (ValueError, TypeError):
        return False


def generate_serial_number(prefix: str = "PB") -> str:
    """Generate a collision-resistant unique serial number for a physical unit."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    token = secrets.token_hex(4).upper()
    return f"{prefix}-{stamp}-{token}"


class DatabaseService:
    """Thread-safe SQLite database service for PakBrand AI."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        ensure_runtime_dirs()
        self.db_path = Path(db_path) if db_path else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_schema()
        self._bootstrap_admin_from_env()

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize_schema(self) -> None:
        """Create all 9 required tables and indexes."""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            full_name TEXT NOT NULL,
            email TEXT DEFAULT '',
            role TEXT NOT NULL CHECK (role IN ('admin', 'operator')),
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            last_login_at TEXT
        );

        CREATE TABLE IF NOT EXISTS manufacturers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            country TEXT NOT NULL DEFAULT 'Pakistan',
            contact_email TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            brand_name TEXT NOT NULL,
            manufacturer_id INTEGER NOT NULL,
            ai_class_name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT DEFAULT '',
            created_by INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (manufacturer_id) REFERENCES manufacturers(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS product_units (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            serial_number TEXT NOT NULL UNIQUE,
            batch_number TEXT NOT NULL,
            manufacturing_date TEXT NOT NULL,
            expiry_date TEXT,
            image_path TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
            revocation_reason TEXT DEFAULT '',
            revoked_at TEXT,
            registered_by INTEGER,
            registered_at TEXT NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT,
            FOREIGN KEY (registered_by) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS qr_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_unit_id INTEGER NOT NULL UNIQUE,
            payload_version INTEGER NOT NULL DEFAULT 1,
            nonce TEXT NOT NULL,
            payload_string TEXT NOT NULL,
            signature_b64 TEXT NOT NULL,
            public_key_fingerprint TEXT NOT NULL,
            qr_image_path TEXT DEFAULT '',
            scan_count INTEGER NOT NULL DEFAULT 0,
            last_scanned_at TEXT,
            issued_at TEXT NOT NULL,
            FOREIGN KEY (product_unit_id) REFERENCES product_units(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS nfc_tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tag_reference TEXT NOT NULL UNIQUE,
            product_unit_id INTEGER NOT NULL,
            simulated_uid TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked', 'unavailable')),
            is_simulated INTEGER NOT NULL DEFAULT 1,
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            last_verified_at TEXT,
            FOREIGN KEY (product_unit_id) REFERENCES product_units(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS verification_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            verification_uid TEXT NOT NULL UNIQUE,
            product_unit_id INTEGER,
            serial_number TEXT DEFAULT '',
            detected_class TEXT NOT NULL DEFAULT 'Unknown Product',
            detection_confidence REAL,
            visual_similarity REAL,
            threshold_used REAL,
            similarity_margin REAL,
            visual_status TEXT NOT NULL,
            qr_status TEXT NOT NULL,
            nfc_status TEXT NOT NULL,
            database_status TEXT NOT NULL,
            decision_code TEXT NOT NULL,
            decision_label TEXT NOT NULL,
            severity TEXT NOT NULL,
            explanation TEXT NOT NULL,
            is_duplicate_scan INTEGER NOT NULL DEFAULT 0,
            scan_number INTEGER DEFAULT 0,
            top5_scores_json TEXT DEFAULT '[]',
            evidence_image_path TEXT DEFAULT '',
            verified_by TEXT DEFAULT 'public_user',
            created_at TEXT NOT NULL,
            FOREIGN KEY (product_unit_id) REFERENCES product_units(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS suspicious_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            verification_log_id INTEGER,
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
            serial_number TEXT DEFAULT '',
            detected_class TEXT DEFAULT '',
            description TEXT NOT NULL,
            metadata_json TEXT DEFAULT '{}',
            resolved INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (verification_log_id) REFERENCES verification_logs(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS system_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_units_serial ON product_units(serial_number);
        CREATE INDEX IF NOT EXISTS idx_units_status ON product_units(status);
        CREATE INDEX IF NOT EXISTS idx_logs_created ON verification_logs(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_logs_decision ON verification_logs(decision_code);
        CREATE INDEX IF NOT EXISTS idx_logs_serial ON verification_logs(serial_number);
        CREATE INDEX IF NOT EXISTS idx_suspicious_created ON suspicious_activity(created_at DESC);
        """
        with self._connect() as conn:
            conn.executescript(schema_sql)
            self._run_migrations(conn)
            defaults = {
                "theme_mode": "light",
                "duplicate_scan_warning_enabled": "true",
                "auto_log_suspicious": "true",
                "default_confidence_override": "",
                "app_base_url": "https://pakbrandai.streamlit.app",
                "organization_name": "Iqra University — PakBrand AI Lab",
            }
            now = utc_now_iso()
            for key, val in defaults.items():
                conn.execute(
                    "INSERT OR IGNORE INTO system_settings (setting_key, setting_value, updated_at) VALUES (?, ?, ?)",
                    (key, val, now),
                )
            # Upgrade legacy localhost default automatically while preserving custom LAN/domain settings
            conn.execute(
                """
                UPDATE system_settings
                SET setting_value = ?, updated_at = ?
                WHERE setting_key = 'app_base_url'
                  AND setting_value IN ('', 'http://localhost:8501', 'http://localhost:8501/')
                """,
                ("https://pakbrandai.streamlit.app", now),
            )

    @staticmethod
    def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return {str(r[1]) for r in rows}

    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        """Non-destructive additive SQLite migrations preserving all existing records."""
        # 1. Extend products table
        prod_cols = self._table_columns(conn, "products")
        prod_additions = [
            ("product_code", "TEXT"),
            ("country_of_origin", "TEXT DEFAULT 'Pakistan'"),
            ("weight_volume", "TEXT DEFAULT ''"),
            ("price", "REAL"),
            ("currency", "TEXT DEFAULT 'PKR'"),
            ("sku", "TEXT DEFAULT ''"),
            ("ai_supported", "INTEGER NOT NULL DEFAULT 1"),
            ("updated_at", "TEXT"),
        ]
        for col_name, col_def in prod_additions:
            if col_name not in prod_cols:
                conn.execute(f"ALTER TABLE products ADD COLUMN {col_name} {col_def}")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_products_code ON products(product_code) WHERE product_code IS NOT NULL AND product_code != ''"
        )

        # Backfill product_code for any legacy rows missing it
        missing_codes = conn.execute(
            "SELECT id FROM products WHERE product_code IS NULL OR product_code = ''"
        ).fetchall()
        for row in missing_codes:
            code = f"PKB-{int(row[0]):06d}"
            conn.execute("UPDATE products SET product_code = ? WHERE id = ?", (code, row[0]))

        # 2. Extend product_units table
        unit_cols = self._table_columns(conn, "product_units")
        unit_additions = [
            ("auth_id", "TEXT"),
            ("public_token", "TEXT"),
            ("updated_at", "TEXT"),
        ]
        for col_name, col_def in unit_additions:
            if col_name not in unit_cols:
                conn.execute(f"ALTER TABLE product_units ADD COLUMN {col_name} {col_def}")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_units_auth_id ON product_units(auth_id) WHERE auth_id IS NOT NULL AND auth_id != ''"
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_units_public_token ON product_units(public_token) WHERE public_token IS NOT NULL AND public_token != ''"
        )
        missing_auth = conn.execute(
            "SELECT id FROM product_units WHERE auth_id IS NULL OR auth_id = ''"
        ).fetchall()
        for row in missing_auth:
            auth_val = f"AUTH-{secrets.token_hex(4).upper()}"
            pub_tok = secrets.token_urlsafe(12)
            conn.execute(
                "UPDATE product_units SET auth_id = ?, public_token = ? WHERE id = ?",
                (auth_val, pub_tok, row[0]),
            )

        # 3. Rebuild qr_codes non-destructively if legacy UNIQUE(product_unit_id) exists
        qr_cols = self._table_columns(conn, "qr_codes")
        qr_ddl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='qr_codes'"
        ).fetchone()
        qr_ddl = str(qr_ddl_row[0]) if qr_ddl_row else ""
        needs_qr_rebuild = ("is_current" not in qr_cols) or ("product_unit_id INTEGER NOT NULL UNIQUE" in qr_ddl)
        if needs_qr_rebuild:
            conn.execute("PRAGMA foreign_keys = OFF;")
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS qr_codes_v2 (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        product_unit_id INTEGER NOT NULL,
                        payload_version INTEGER NOT NULL DEFAULT 2,
                        nonce TEXT NOT NULL,
                        token_id TEXT NOT NULL,
                        payload_string TEXT NOT NULL,
                        verification_url TEXT DEFAULT '',
                        signature_b64 TEXT NOT NULL,
                        public_key_fingerprint TEXT NOT NULL,
                        qr_image_path TEXT DEFAULT '',
                        status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked', 'superseded')),
                        is_current INTEGER NOT NULL DEFAULT 1,
                        scan_count INTEGER NOT NULL DEFAULT 0,
                        last_scanned_at TEXT,
                        revoked_at TEXT,
                        revocation_reason TEXT DEFAULT '',
                        issued_at TEXT NOT NULL,
                        FOREIGN KEY (product_unit_id) REFERENCES product_units(id) ON DELETE CASCADE
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO qr_codes_v2 (
                        id, product_unit_id, payload_version, nonce, token_id,
                        payload_string, verification_url, signature_b64, public_key_fingerprint,
                        qr_image_path, status, is_current, scan_count, last_scanned_at, issued_at
                    )
                    SELECT
                        id, product_unit_id, payload_version, nonce, nonce,
                        payload_string, '', signature_b64, public_key_fingerprint,
                        qr_image_path, 'active', 1, scan_count, last_scanned_at, issued_at
                    FROM qr_codes
                    """
                )
                conn.execute("DROP TABLE qr_codes")
                conn.execute("ALTER TABLE qr_codes_v2 RENAME TO qr_codes")
            finally:
                conn.execute("PRAGMA foreign_keys = ON;")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_qr_unit_current ON qr_codes(product_unit_id, is_current)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_qr_token_id ON qr_codes(token_id)")

        # 4. New entity tables for Digital Product Identity, Images, NFC Cards, Assignments, Audit & ID Sequences
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS product_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                product_unit_id INTEGER,
                image_role TEXT NOT NULL,
                file_path TEXT NOT NULL,
                original_filename TEXT DEFAULT '',
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                FOREIGN KEY (product_unit_id) REFERENCES product_units(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS nfc_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_number TEXT NOT NULL UNIQUE COLLATE NOCASE,
                card_uid TEXT DEFAULT '',
                mode TEXT NOT NULL CHECK (mode IN ('physical', 'manual', 'simulated')),
                status TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'assigned', 'revoked', 'disabled')),
                assurance_level TEXT NOT NULL,
                reader_name TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS nfc_assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nfc_card_id INTEGER NOT NULL,
                product_unit_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'unassigned', 'replaced', 'revoked')),
                assigned_by TEXT DEFAULT 'admin',
                assigned_at TEXT NOT NULL,
                unassigned_at TEXT,
                reason TEXT DEFAULT '',
                FOREIGN KEY (nfc_card_id) REFERENCES nfc_cards(id) ON DELETE CASCADE,
                FOREIGN KEY (product_unit_id) REFERENCES product_units(id) ON DELETE CASCADE
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_nfc_active_card
                ON nfc_assignments(nfc_card_id) WHERE status = 'active';
            CREATE UNIQUE INDEX IF NOT EXISTS idx_nfc_active_unit
                ON nfc_assignments(product_unit_id) WHERE status = 'active';

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                details_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS id_sequences (
                seq_key TEXT PRIMARY KEY,
                next_val INTEGER NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_images_product ON product_images(product_id);
            CREATE INDEX IF NOT EXISTS idx_nfc_card_num ON nfc_cards(card_number);
            CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC);
            """
        )

        # 5. Extend nfc_cards non-destructively for iPhone 14 Pro NDEF URL tokens + distinct physical UID
        nfc_cols = self._table_columns(conn, "nfc_cards")
        nfc_ddl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='nfc_cards'"
        ).fetchone()
        nfc_ddl = str(nfc_ddl_row[0]) if nfc_ddl_row else ""
        if ("iphone_ndef" not in nfc_ddl) or ("nfc_token_id" not in nfc_cols):
            conn.execute("PRAGMA foreign_keys = OFF;")
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS nfc_cards_v2 (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        card_number TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        nfc_ref TEXT UNIQUE COLLATE NOCASE,
                        card_uid TEXT DEFAULT '',
                        physical_uid TEXT DEFAULT '',
                        uid_source TEXT NOT NULL DEFAULT 'none' CHECK (uid_source IN ('none', 'manual_nfc_tools', 'pcsc_reader', 'simulated')),
                        mode TEXT NOT NULL CHECK (mode IN ('iphone_ndef', 'physical', 'manual', 'simulated')),
                        status TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'assigned', 'revoked', 'disabled')),
                        assurance_level TEXT NOT NULL,
                        reader_name TEXT DEFAULT '',
                        nfc_token_id TEXT,
                        nfc_signed_token TEXT DEFAULT '',
                        nfc_verification_url TEXT DEFAULT '',
                        nfc_token_status TEXT NOT NULL DEFAULT 'active' CHECK (nfc_token_status IN ('active', 'revoked', 'superseded')),
                        nfc_token_issued_at TEXT,
                        nfc_scan_count INTEGER NOT NULL DEFAULT 0,
                        nfc_last_scanned_at TEXT,
                        notes TEXT DEFAULT '',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO nfc_cards_v2 (
                        id, card_number, nfc_ref, card_uid, physical_uid, uid_source,
                        mode, status, assurance_level, reader_name, notes, created_at, updated_at
                    )
                    SELECT
                        id, card_number, card_number, card_uid,
                        CASE WHEN mode = 'physical' THEN card_uid ELSE '' END,
                        CASE WHEN mode = 'physical' THEN 'pcsc_reader'
                             WHEN mode = 'simulated' THEN 'simulated'
                             ELSE 'none' END,
                        mode, status, assurance_level, reader_name, notes, created_at, updated_at
                    FROM nfc_cards
                    """
                )
                conn.execute("DROP TABLE nfc_cards")
                conn.execute("ALTER TABLE nfc_cards_v2 RENAME TO nfc_cards")
            finally:
                conn.execute("PRAGMA foreign_keys = ON;")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_nfc_token_id ON nfc_cards(nfc_token_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_nfc_ref ON nfc_cards(nfc_ref)")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS nfc_token_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nfc_card_id INTEGER NOT NULL,
                nfc_token_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('active', 'revoked', 'superseded')),
                issued_at TEXT NOT NULL,
                revoked_at TEXT,
                reason TEXT DEFAULT '',
                FOREIGN KEY (nfc_card_id) REFERENCES nfc_cards(id) ON DELETE CASCADE
            )
            """
        )

    def _bootstrap_admin_from_env(self) -> None:
        """Optionally create initial admin when explicitly supplied via env or Streamlit secrets."""
        if self.has_admin():
            return
        username = get_secret_or_env("ADMIN_BOOTSTRAP_USER")
        password = get_secret_or_env("ADMIN_BOOTSTRAP_PASSWORD")
        if username and password and len(password) >= 8:
            try:
                self.create_user(
                    username=username.strip(),
                    full_name="System Administrator",
                    email="",
                    role="admin",
                    password=password,
                )
            except sqlite3.IntegrityError:
                pass

    # ------------------------------------------------------------------
    # Users & Auth
    # ------------------------------------------------------------------
    def has_admin(self) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM users WHERE role = 'admin' AND is_active = 1 LIMIT 1"
            ).fetchone()
            return row is not None

    def create_user(
        self,
        username: str,
        full_name: str,
        password: str,
        role: str = "operator",
        email: str = "",
    ) -> int:
        username = username.strip()
        full_name = full_name.strip()
        if not username or len(username) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if role not in ("admin", "operator"):
            raise ValueError("Role must be 'admin' or 'operator'.")
        pw_hash, pw_salt = hash_password(password)
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (username, full_name, email, role, password_hash, password_salt, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (username, full_name, email.strip(), role, pw_hash, pw_salt, now),
            )
            return int(cur.lastrowid)

    def authenticate_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        username = (username or "").strip()
        if not username or not password:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, username, full_name, email, role, password_hash, password_salt, is_active, created_at, last_login_at
                FROM users WHERE username = ? LIMIT 1
                """,
                (username,),
            ).fetchone()
            if not row or not row["is_active"]:
                return None
            if not verify_password(password, row["password_hash"], row["password_salt"]):
                return None
            now = utc_now_iso()
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
            return {
                "id": row["id"],
                "username": row["username"],
                "full_name": row["full_name"],
                "email": row["email"],
                "role": row["role"],
                "last_login_at": now,
            }

    def change_user_password(self, user_id: int, current_password: str, new_password: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT password_hash, password_salt FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if not row or not verify_password(current_password, row["password_hash"], row["password_salt"]):
                return False
            new_hash, new_salt = hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
                (new_hash, new_salt, user_id),
            )
            return True

    def list_users(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, username, full_name, email, role, is_active, created_at, last_login_at FROM users ORDER BY id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Manufacturers, Products & Physical Units
    # ------------------------------------------------------------------
    def get_or_create_manufacturer(
        self, name: str, country: str = "Pakistan", contact_email: str = ""
    ) -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Manufacturer name is required.")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM manufacturers WHERE name = ? COLLATE NOCASE", (clean_name,)
            ).fetchone()
            if row:
                return int(row["id"])
            cur = conn.execute(
                "INSERT INTO manufacturers (name, country, contact_email, created_at) VALUES (?, ?, ?, ?)",
                (clean_name, country.strip() or "Pakistan", contact_email.strip(), utc_now_iso()),
            )
            return int(cur.lastrowid)

    def register_product_unit(
        self,
        *,
        product_name: str,
        brand_name: str,
        manufacturer_name: str,
        ai_class_name: str,
        category: str,
        serial_number: str,
        batch_number: str,
        manufacturing_date: str,
        expiry_date: Optional[str] = None,
        image_path: str = "",
        description: str = "",
        status: str = "active",
        registered_by: Optional[int] = None,
    ) -> Dict[str, Any]:
        if status not in ("active", "revoked"):
            raise ValueError("Status must be 'active' or 'revoked'.")
        serial_clean = serial_number.strip().upper()
        if not serial_clean:
            raise ValueError("Serial number is required.")
        manufacturer_id = self.get_or_create_manufacturer(manufacturer_name)
        now = utc_now_iso()
        with self._connect() as conn:
            existing_prod = conn.execute(
                """
                SELECT id FROM products
                WHERE product_name = ? COLLATE NOCASE
                  AND brand_name = ? COLLATE NOCASE
                  AND manufacturer_id = ?
                  AND ai_class_name = ?
                LIMIT 1
                """,
                (product_name.strip(), brand_name.strip(), manufacturer_id, ai_class_name),
            ).fetchone()
            if existing_prod:
                product_id = int(existing_prod["id"])
            else:
                cur_prod = conn.execute(
                    """
                    INSERT INTO products (product_name, brand_name, manufacturer_id, ai_class_name, category, description, created_by, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        product_name.strip(),
                        brand_name.strip(),
                        manufacturer_id,
                        ai_class_name,
                        category.strip(),
                        description.strip(),
                        registered_by,
                        now,
                    ),
                )
                product_id = int(cur_prod.lastrowid)

            cur_unit = conn.execute(
                """
                INSERT INTO product_units (
                    product_id, serial_number, batch_number, manufacturing_date, expiry_date,
                    image_path, status, registered_by, registered_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    serial_clean,
                    batch_number.strip(),
                    manufacturing_date,
                    expiry_date or None,
                    image_path,
                    status,
                    registered_by,
                    now,
                ),
            )
            unit_id = int(cur_unit.lastrowid)
        return self.get_unit_by_id(unit_id)  # type: ignore[return-value]

    def attach_qr_code(
        self,
        *,
        product_unit_id: int,
        payload_version: int,
        nonce: str,
        payload_string: str,
        signature_b64: str,
        public_key_fingerprint: str,
        qr_image_path: str = "",
        verification_url: str = "",
        token_id: Optional[str] = None,
        status: str = "active",
    ) -> int:
        now = utc_now_iso()
        tok = (token_id or nonce).strip()
        with self._connect() as conn:
            # Supersede any prior active QR tokens for this physical unit
            conn.execute(
                "UPDATE qr_codes SET is_current = 0, status = 'superseded' WHERE product_unit_id = ? AND is_current = 1",
                (product_unit_id,),
            )
            cur = conn.execute(
                """
                INSERT INTO qr_codes (
                    product_unit_id, payload_version, nonce, token_id, payload_string,
                    verification_url, signature_b64, public_key_fingerprint, qr_image_path,
                    status, is_current, scan_count, issued_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?)
                """,
                (
                    product_unit_id,
                    payload_version,
                    nonce,
                    tok,
                    payload_string,
                    verification_url,
                    signature_b64,
                    public_key_fingerprint,
                    qr_image_path,
                    status,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def _unit_select_sql(self) -> str:
        return """
            SELECT
                u.id AS unit_id,
                u.product_id,
                u.serial_number,
                u.auth_id,
                u.public_token,
                u.batch_number,
                u.manufacturing_date,
                u.expiry_date,
                u.image_path,
                u.status,
                u.revocation_reason,
                u.revoked_at,
                u.registered_at,
                p.product_code,
                p.product_name,
                p.brand_name,
                p.ai_class_name,
                p.ai_supported,
                p.category,
                p.description,
                p.country_of_origin,
                p.weight_volume,
                p.price,
                p.currency,
                p.sku,
                m.name AS manufacturer_name,
                m.country AS manufacturer_country,
                q.id AS qr_id,
                q.token_id AS qr_token_id,
                q.payload_version AS qr_payload_version,
                q.payload_string,
                q.verification_url,
                q.signature_b64,
                q.public_key_fingerprint,
                q.qr_image_path,
                q.status AS qr_status,
                q.scan_count,
                q.last_scanned_at,
                q.issued_at AS qr_issued_at
            FROM product_units u
            JOIN products p ON p.id = u.product_id
            JOIN manufacturers m ON m.id = p.manufacturer_id
            LEFT JOIN qr_codes q ON q.product_unit_id = u.id AND q.is_current = 1
        """

    def get_unit_by_id(self, unit_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(self._unit_select_sql() + " WHERE u.id = ?", (unit_id,)).fetchone()
            return dict(row) if row else None

    def get_unit_by_serial(self, serial_number: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                self._unit_select_sql() + " WHERE u.serial_number = ? COLLATE NOCASE",
                (serial_number.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def list_registered_units(
        self,
        search: str = "",
        status_filter: str = "all",
        class_filter: str = "all",
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        conditions: List[str] = []
        params: List[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            conditions.append(
                "(u.serial_number LIKE ? OR p.product_name LIKE ? OR p.brand_name LIKE ? OR m.name LIKE ? OR u.batch_number LIKE ?)"
            )
            params.extend([like, like, like, like, like])
        if status_filter in ("active", "revoked"):
            conditions.append("u.status = ?")
            params.append(status_filter)
        if class_filter and class_filter != "all":
            conditions.append("p.ai_class_name = ?")
            params.append(class_filter)

        sql = self._unit_select_sql()
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY u.registered_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def update_unit_status(
        self, unit_id: int, new_status: str, reason: str = "", actor_username: str = "admin"
    ) -> bool:
        if new_status not in ("active", "revoked"):
            raise ValueError("Invalid status.")
        now = utc_now_iso()
        with self._connect() as conn:
            if new_status == "revoked":
                cur = conn.execute(
                    "UPDATE product_units SET status = 'revoked', revocation_reason = ?, revoked_at = ? WHERE id = ?",
                    (reason.strip() or "Revoked by administrator", now, unit_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE product_units SET status = 'active', revocation_reason = '', revoked_at = NULL WHERE id = ?",
                    (unit_id,),
                )
            updated = cur.rowcount > 0
            if updated and new_status == "revoked":
                unit = conn.execute("SELECT serial_number FROM product_units WHERE id = ?", (unit_id,)).fetchone()
                serial = unit["serial_number"] if unit else ""
                conn.execute(
                    """
                    INSERT INTO suspicious_activity (event_type, severity, serial_number, description, metadata_json, created_at)
                    VALUES ('serial_revoked', 'medium', ?, ?, ?, ?)
                    """,
                    (
                        serial,
                        f"Product unit {serial} revoked by {actor_username}. Reason: {reason.strip() or 'Not specified'}",
                        json.dumps({"actor": actor_username}),
                        now,
                    ),
                )
            return updated

    def increment_qr_scan(self, product_unit_id: int) -> int:
        """Increment current QR scan count atomically and return the updated count."""
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE qr_codes SET scan_count = scan_count + 1, last_scanned_at = ? WHERE product_unit_id = ? AND is_current = 1",
                (now, product_unit_id),
            )
            row = conn.execute(
                "SELECT scan_count FROM qr_codes WHERE product_unit_id = ? AND is_current = 1",
                (product_unit_id,),
            ).fetchone()
            return int(row["scan_count"]) if row else 0

    # ------------------------------------------------------------------
    # NFC Simulation Tags
    # ------------------------------------------------------------------
    def register_nfc_tag(
        self,
        *,
        product_unit_id: int,
        tag_reference: str,
        simulated_uid: str,
        status: str = "active",
        notes: str = "",
    ) -> int:
        if status not in ("active", "revoked", "unavailable"):
            raise ValueError("Invalid NFC tag status.")
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO nfc_tags (tag_reference, product_unit_id, simulated_uid, status, is_simulated, notes, created_at)
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (tag_reference.strip().upper(), product_unit_id, simulated_uid.strip().upper(), status, notes.strip(), now),
            )
            return int(cur.lastrowid)

    def get_nfc_tag_by_reference(self, tag_reference: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    n.id AS nfc_id, n.tag_reference, n.product_unit_id, n.simulated_uid,
                    n.status AS nfc_tag_status, n.is_simulated, n.notes, n.created_at, n.last_verified_at,
                    u.serial_number, u.status AS unit_status, u.batch_number,
                    p.product_name, p.brand_name, p.ai_class_name, m.name AS manufacturer_name
                FROM nfc_tags n
                JOIN product_units u ON u.id = n.product_unit_id
                JOIN products p ON p.id = u.product_id
                JOIN manufacturers m ON m.id = p.manufacturer_id
                WHERE n.tag_reference = ? COLLATE NOCASE
                LIMIT 1
                """,
                (tag_reference.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def list_nfc_tags(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    n.id AS nfc_id, n.tag_reference, n.simulated_uid, n.status AS nfc_tag_status,
                    n.is_simulated, n.notes, n.created_at, n.last_verified_at,
                    u.id AS unit_id, u.serial_number, u.status AS unit_status,
                    p.product_name, p.ai_class_name, p.brand_name
                FROM nfc_tags n
                JOIN product_units u ON u.id = n.product_unit_id
                JOIN products p ON p.id = u.product_id
                ORDER BY n.created_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def update_nfc_tag_status(self, nfc_id: int, status: str) -> bool:
        if status not in ("active", "revoked", "unavailable"):
            raise ValueError("Invalid NFC status.")
        with self._connect() as conn:
            cur = conn.execute("UPDATE nfc_tags SET status = ? WHERE id = ?", (status, nfc_id))
            return cur.rowcount > 0

    def touch_nfc_verified(self, tag_reference: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE nfc_tags SET last_verified_at = ? WHERE tag_reference = ? COLLATE NOCASE",
                (utc_now_iso(), tag_reference.strip()),
            )

    # ------------------------------------------------------------------
    # Verification Logs & Suspicious Activity
    # ------------------------------------------------------------------
    def log_verification(self, record: Dict[str, Any]) -> Tuple[int, str]:
        verification_uid = record.get("verification_uid") or f"VER-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3).upper()}"
        now = record.get("created_at") or utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO verification_logs (
                    verification_uid, product_unit_id, serial_number, detected_class,
                    detection_confidence, visual_similarity, threshold_used, similarity_margin,
                    visual_status, qr_status, nfc_status, database_status,
                    decision_code, decision_label, severity, explanation,
                    is_duplicate_scan, scan_number, top5_scores_json,
                    evidence_image_path, verified_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    verification_uid,
                    record.get("product_unit_id"),
                    record.get("serial_number", ""),
                    record.get("detected_class", "Unknown Product"),
                    record.get("detection_confidence"),
                    record.get("visual_similarity"),
                    record.get("threshold_used"),
                    record.get("similarity_margin"),
                    record.get("visual_status", "Unknown Product"),
                    record.get("qr_status", "Not Provided"),
                    record.get("nfc_status", "Not Used"),
                    record.get("database_status", "Not Checked"),
                    record.get("decision_code", "INCOMPLETE"),
                    record.get("decision_label", "Verification Incomplete"),
                    record.get("severity", "warning"),
                    record.get("explanation", ""),
                    1 if record.get("is_duplicate_scan") else 0,
                    int(record.get("scan_number") or 0),
                    json.dumps(record.get("top5_scores", [])),
                    record.get("evidence_image_path", ""),
                    record.get("verified_by", "public_user"),
                    now,
                ),
            )
            log_id = int(cur.lastrowid)

            # Record suspicious activity when warranted
            decision_code = record.get("decision_code", "")
            suspicious_map = {
                "VISUAL_ANOMALY": ("visual_anomaly", "high"),
                "INVALID_QR": ("invalid_qr_signature", "critical"),
                "REVOKED_SERIAL": ("revoked_serial_scan", "high"),
                "PRODUCT_MISMATCH": ("product_class_mismatch", "high"),
            }
            if decision_code in suspicious_map:
                evt_type, sev = suspicious_map[decision_code]
                conn.execute(
                    """
                    INSERT INTO suspicious_activity (
                        verification_log_id, event_type, severity, serial_number, detected_class, description, metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        log_id,
                        evt_type,
                        sev,
                        record.get("serial_number", ""),
                        record.get("detected_class", ""),
                        record.get("explanation", ""),
                        json.dumps({"verification_uid": verification_uid, "decision_code": decision_code}),
                        now,
                    ),
                )
            elif record.get("is_duplicate_scan"):
                conn.execute(
                    """
                    INSERT INTO suspicious_activity (
                        verification_log_id, event_type, severity, serial_number, detected_class, description, metadata_json, created_at
                    ) VALUES (?, 'duplicate_qr_scan', 'medium', ?, ?, ?, ?, ?)
                    """,
                    (
                        log_id,
                        record.get("serial_number", ""),
                        record.get("detected_class", ""),
                        f"Repeat scan #{record.get('scan_number', 0)} detected for serial {record.get('serial_number', '')}.",
                        json.dumps({"verification_uid": verification_uid, "scan_number": record.get("scan_number", 0)}),
                        now,
                    ),
                )
        return log_id, verification_uid

    def list_verification_logs(
        self,
        search: str = "",
        decision_filter: str = "all",
        class_filter: str = "all",
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        conditions: List[str] = []
        params: List[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            conditions.append("(verification_uid LIKE ? OR serial_number LIKE ? OR detected_class LIKE ? OR decision_label LIKE ?)")
            params.extend([like, like, like, like])
        if decision_filter and decision_filter != "all":
            conditions.append("decision_code = ?")
            params.append(decision_filter)
        if class_filter and class_filter != "all":
            conditions.append("detected_class = ?")
            params.append(class_filter)
        sql = "SELECT * FROM verification_logs"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def list_suspicious_activity(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM suspicious_activity ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def export_table_csv(self, rows: List[Dict[str, Any]]) -> str:
        """Convert query rows cleanly to CSV text."""
        if not rows:
            return ""
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue()

    # ------------------------------------------------------------------
    # Live Dashboard Statistics (100% SQLite-derived, zero fabrication)
    # ------------------------------------------------------------------
    def get_dashboard_stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            total_units = conn.execute("SELECT COUNT(*) FROM product_units").fetchone()[0]
            active_units = conn.execute("SELECT COUNT(*) FROM product_units WHERE status = 'active'").fetchone()[0]
            revoked_units = conn.execute("SELECT COUNT(*) FROM product_units WHERE status = 'revoked'").fetchone()[0]
            total_nfc_tags = conn.execute("SELECT COUNT(*) FROM nfc_tags").fetchone()[0]

            total_verifications = conn.execute("SELECT COUNT(*) FROM verification_logs").fetchone()[0]
            passed_verifications = conn.execute(
                "SELECT COUNT(*) FROM verification_logs WHERE decision_code = 'CHECKS_PASSED'"
            ).fetchone()[0]
            suspicious_count = conn.execute(
                """
                SELECT COUNT(*) FROM verification_logs
                WHERE decision_code IN (
                    'INVALID_QR', 'INVALID_NFC_URL', 'INVALID_NFC_SIM',
                    'REVOKED_SERIAL', 'PRODUCT_MISMATCH', 'VISUAL_ANOMALY'
                )
                """
            ).fetchone()[0]
            visual_anomalies = conn.execute(
                "SELECT COUNT(*) FROM verification_logs WHERE visual_status = 'Visual Anomaly'"
            ).fetchone()[0]
            suspicious_events = conn.execute("SELECT COUNT(*) FROM suspicious_activity").fetchone()[0]

            class_dist = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT p.ai_class_name AS product_class, COUNT(u.id) AS count
                    FROM product_units u
                    JOIN products p ON p.id = u.product_id
                    GROUP BY p.ai_class_name
                    ORDER BY count DESC
                    """
                ).fetchall()
            ]
            verification_class_dist = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT detected_class AS product_class, COUNT(*) AS count
                    FROM verification_logs
                    GROUP BY detected_class
                    ORDER BY count DESC
                    """
                ).fetchall()
            ]
            trend = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        substr(created_at, 1, 10) AS date,
                        COUNT(*) AS total,
                        SUM(CASE WHEN decision_code = 'CHECKS_PASSED' THEN 1 ELSE 0 END) AS passed,
                        SUM(CASE WHEN decision_code IN (
                            'INVALID_QR', 'INVALID_NFC_URL', 'INVALID_NFC_SIM',
                            'REVOKED_SERIAL', 'PRODUCT_MISMATCH', 'VISUAL_ANOMALY'
                        ) THEN 1 ELSE 0 END) AS suspicious
                    FROM verification_logs
                    GROUP BY substr(created_at, 1, 10)
                    ORDER BY date ASC
                    LIMIT 30
                    """
                ).fetchall()
            ]
            recent_logs = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT v.verification_uid, v.serial_number, v.detected_class,
                           v.visual_similarity, v.decision_code, v.decision_label,
                           v.severity, v.created_at,
                           COALESCE(
                               (SELECT pi.file_path FROM product_images pi
                                JOIN product_units pu2 ON pu2.product_id = pi.product_id
                                WHERE pu2.id = v.product_unit_id
                                ORDER BY CASE WHEN pi.image_role = 'front' THEN 0 ELSE 1 END, pi.id ASC LIMIT 1),
                               u.image_path,
                               ''
                           ) AS thumbnail_path
                    FROM verification_logs v
                    LEFT JOIN product_units u ON u.id = v.product_unit_id
                    ORDER BY v.created_at DESC
                    LIMIT 10
                    """
                ).fetchall()
            ]
            incomplete_verifications = conn.execute(
                """
                SELECT COUNT(*) FROM verification_logs
                WHERE decision_code IN ('INCOMPLETE', 'INCOMPLETE_NFC_FALLBACK', 'UNKNOWN_PRODUCT')
                """
            ).fetchone()[0]

        success_rate = (passed_verifications / total_verifications * 100.0) if total_verifications > 0 else 0.0
        return {
            "total_registered_products": int(total_units),
            "active_units": int(active_units),
            "revoked_units": int(revoked_units),
            "total_nfc_tags": int(total_nfc_tags),
            "total_verifications": int(total_verifications),
            "passed_verifications": int(passed_verifications),
            "suspicious_products": int(suspicious_count),
            "visual_anomalies": int(visual_anomalies),
            "incomplete_verifications": int(incomplete_verifications),
            "suspicious_events": int(suspicious_events),
            "success_rate": round(success_rate, 1),
            "class_distribution": class_dist,
            "verification_class_distribution": verification_class_dist,
            "trend": trend,
            "recent_logs": recent_logs,
        }

    def list_simulated_nfc_cards(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Return simulated NFC cards cleanly without exposing private connection helpers."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT card_number, status, mode, created_at
                FROM nfc_cards
                WHERE mode = 'simulated'
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # System Settings
    # ------------------------------------------------------------------
    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT setting_value FROM system_settings WHERE setting_key = ?", (key,)
            ).fetchone()
            return str(row["setting_value"]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO system_settings (setting_key, setting_value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET
                    setting_value = excluded.setting_value,
                    updated_at = excluded.updated_at
                """,
                (key, str(value), utc_now_iso()),
            )
