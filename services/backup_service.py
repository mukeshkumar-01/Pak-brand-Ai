"""Safe, administrator-only SQLite + product image backup and restore service (never includes private keys)."""

from __future__ import annotations

import io
import json
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import (
    DEFAULT_APP_BASE_URL,
    PRODUCT_IMAGES_DIR,
    PROJECT_ROOT,
    UPLOADS_DIR,
    VERSION,
    get_app_base_url,
    get_db_path,
)
from services.database import DatabaseService

FORBIDDEN_BACKUP_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".toml")
REQUIRED_SQLITE_TABLES = ("products", "product_units", "verification_logs")


def _safe_zip_member(name: str) -> bool:
    """Reject absolute paths, parent-directory traversal, and sensitive secret/key files."""
    normalized = name.replace("\\", "/").strip()
    if not normalized or normalized.startswith("/") or ":" in normalized:
        return False
    parts = [p for p in normalized.split("/") if p]
    if any(p in ("..", ".") for p in parts):
        return False
    low = normalized.lower()
    if low.endswith(FORBIDDEN_BACKUP_SUFFIXES) or "secrets" in low or "private_key" in low:
        return False
    return True


def _snapshot_sqlite_bytes(db_path: Path) -> bytes:
    """Take a consistent online backup of SQLite using sqlite3.Connection.backup()."""
    if not db_path.is_file():
        raise FileNotFoundError(f"Database file not found: {db_path}")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        src = sqlite3.connect(str(db_path))
        dst = sqlite3.connect(str(tmp_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return tmp_path.read_bytes()
    finally:
        tmp_path.unlink(missing_ok=True)


def get_backup_summary(db: DatabaseService) -> Dict[str, Any]:
    """Return live row counts and image counts for the admin backup panel."""
    with db._connect() as conn:
        products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        demo_products = conn.execute(
            "SELECT COUNT(*) FROM products WHERE product_code LIKE 'PKB-DEMO-%'"
        ).fetchone()[0]
        units = conn.execute("SELECT COUNT(*) FROM product_units").fetchone()[0]
        logs = conn.execute("SELECT COUNT(*) FROM verification_logs").fetchone()[0]
    img_count = 0
    for d in (PRODUCT_IMAGES_DIR, UPLOADS_DIR):
        if d.is_dir():
            img_count += sum(1 for p in d.rglob("*") if p.is_file())
    db_size = db.db_path.stat().st_size if db.db_path.is_file() else 0
    return {
        "products": int(products),
        "demo_products": int(demo_products),
        "custom_products": int(products) - int(demo_products),
        "units": int(units),
        "verification_logs": int(logs),
        "product_images": int(img_count),
        "db_size_kb": round(db_size / 1024.0, 1),
    }


def create_backup_zip_bytes(
    db: DatabaseService,
    *,
    key_fingerprint: str = "",
    extra_image_dirs: Optional[List[Path]] = None,
) -> bytes:
    """
    Create a self-contained backup ZIP containing:
      - pakbrand.db (consistent SQLite snapshot)
      - product_images/... (uploaded/registered product images)
      - manifest.json (metadata & row counts)

    SECURITY: Never includes Ed25519 private keys, .pem/.key/.toml files, or secrets.
    """
    db_bytes = _snapshot_sqlite_bytes(db.db_path)
    summary = get_backup_summary(db)
    manifest = {
        "format": "pakbrand_backup_v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "app_version": VERSION,
        "base_url": get_app_base_url(db) or DEFAULT_APP_BASE_URL,
        "public_key_fingerprint": key_fingerprint,
        "includes_private_keys": False,
        "summary": summary,
    }

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("pakbrand.db", db_bytes)
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))

        image_dirs = extra_image_dirs if extra_image_dirs is not None else [PRODUCT_IMAGES_DIR, UPLOADS_DIR]
        for folder in image_dirs:
            if not folder.is_dir():
                continue
            for file_path in sorted(folder.rglob("*")):
                if not file_path.is_file():
                    continue
                if file_path.suffix.lower() in FORBIDDEN_BACKUP_SUFFIXES:
                    continue
                try:
                    rel = file_path.relative_to(PROJECT_ROOT).as_posix()
                except ValueError:
                    rel = f"product_images/{file_path.name}"
                if _safe_zip_member(rel):
                    zf.write(file_path, arcname=rel)
    return buf.getvalue()


def _validate_sqlite_snapshot(sqlite_bytes: bytes) -> None:
    if not sqlite_bytes.startswith(b"SQLite format 3\x00"):
        raise ValueError("Uploaded backup does not contain a valid SQLite 3 database.")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp.write(sqlite_bytes)
        tmp_path = Path(tmp.name)
    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            tables = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            missing = [t for t in REQUIRED_SQLITE_TABLES if t not in tables]
            if missing:
                raise ValueError(f"Backup database is missing required tables: {', '.join(missing)}")
        finally:
            conn.close()
    finally:
        tmp_path.unlink(missing_ok=True)


def restore_backup_zip(
    zip_bytes: bytes,
    target_db: DatabaseService,
    *,
    mode: str = "merge",
    target_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Restore a PakBrand AI backup ZIP safely.

    Modes:
      - 'merge' (default): Inserts only missing records by natural keys (never overwrites or deletes existing data).
      - 'replace': Replaces the target SQLite file ONLY after creating a timestamped safety backup.
    """
    if mode not in ("merge", "replace"):
        raise ValueError("Restore mode must be 'merge' or 'replace'.")

    root = Path(target_root) if target_root else PROJECT_ROOT
    safety_backup = ""
    if target_db.db_path.is_file():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_dest = target_db.db_path.parent / f"{target_db.db_path.stem}_pre_restore_{stamp}.db"
        backup_dest.write_bytes(_snapshot_sqlite_bytes(target_db.db_path))
        safety_backup = str(backup_dest)

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise ValueError(f"Backup archive integrity check failed at: {bad}")
        names = zf.namelist()
        if "pakbrand.db" not in names:
            raise ValueError("Backup ZIP is missing pakbrand.db.")
        for n in names:
            if not _safe_zip_member(n):
                raise ValueError(f"Backup ZIP contains disallowed or unsafe path: {n}")

        db_payload = zf.read("pakbrand.db")
        _validate_sqlite_snapshot(db_payload)

        # Restore images safely (skip existing files in merge mode)
        images_restored = 0
        for n in names:
            norm = n.replace("\\", "/")
            if norm.startswith(("data/product_images/", "data/uploads/", "product_images/")) and not norm.endswith("/"):
                rel_target = Path(norm)
                if norm.startswith("product_images/"):
                    dest = root / "data" / rel_target
                else:
                    dest = root / rel_target
                dest.parent.mkdir(parents=True, exist_ok=True)
                if mode == "merge" and dest.is_file():
                    continue
                dest.write_bytes(zf.read(n))
                images_restored += 1

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp.write(db_payload)
        src_db_path = Path(tmp.name)

    rows_merged = 0
    try:
        if mode == "replace":
            target_db.db_path.parent.mkdir(parents=True, exist_ok=True)
            src = sqlite3.connect(str(src_db_path))
            dst = sqlite3.connect(str(target_db.db_path))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            target_db._init_schema()
        else:
            # Safe merge: copy missing rows without deleting or overwriting existing records
            src = sqlite3.connect(str(src_db_path))
            src.row_factory = sqlite3.Row
            try:
                with target_db._connect() as dst:
                    merge_tables = [
                        "manufacturers",
                        "products",
                        "product_units",
                        "product_images",
                        "qr_codes",
                        "nfc_cards",
                        "nfc_assignments",
                        "verification_logs",
                        "suspicious_activity",
                        "settings",
                    ]
                    dst_tables = {
                        r[0]
                        for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    }
                    src_tables = {
                        r[0]
                        for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    }
                    for tbl in merge_tables:
                        if tbl not in dst_tables or tbl not in src_tables:
                            continue
                        dst_cols = [r[1] for r in dst.execute(f"PRAGMA table_info({tbl})").fetchall()]
                        src_cols = [r[1] for r in src.execute(f"PRAGMA table_info({tbl})").fetchall()]
                        common = [c for c in src_cols if c in dst_cols]
                        if not common:
                            continue
                        col_sql = ", ".join(common)
                        q_sql = ", ".join("?" for _ in common)
                        rows = src.execute(f"SELECT {col_sql} FROM {tbl}").fetchall()
                        for r in rows:
                            cur = dst.execute(
                                f"INSERT OR IGNORE INTO {tbl} ({col_sql}) VALUES ({q_sql})",
                                tuple(r[c] for c in common),
                            )
                            rows_merged += int(cur.rowcount or 0)
            finally:
                src.close()
    finally:
        src_db_path.unlink(missing_ok=True)

    return {
        "mode": mode,
        "images_restored": images_restored,
        "rows_merged": rows_merged,
        "safety_backup": safety_backup,
        "post_summary": get_backup_summary(target_db),
    }
