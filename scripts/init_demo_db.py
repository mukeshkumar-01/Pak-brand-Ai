"""Idempotent demo database initializer for local and Streamlit Community Cloud restarts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import DEFAULT_APP_BASE_URL, ensure_runtime_dirs, get_app_base_url
from services.database import DatabaseService
from services.demo_catalog import get_demo_catalog
from services.demo_service import seed_demo_products, seed_demo_verification_scenarios
from services.identity_service import IdentityService
from services.qr_service import QRAuthService

DEMO_SEED_JSON_PATH = PROJECT_ROOT / "assets" / "demo_seed.json"


def write_demo_seed_json(base_url: str = DEFAULT_APP_BASE_URL) -> Path:
    """Export the stable 30-product catalogue metadata to assets/demo_seed.json (no secrets)."""
    catalog = get_demo_catalog()
    payload = {
        "schema_version": "1.0",
        "production_base_url": base_url.strip().rstrip("/"),
        "notes": (
            "Authoritative demo product seed metadata for PakBrand AI. "
            "Contains no private keys, passwords, or real user data. "
            "Images reside under assets/products/demo/."
        ),
        "products": catalog,
    }
    DEMO_SEED_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEMO_SEED_JSON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return DEMO_SEED_JSON_PATH


def init_demo_database(
    *,
    base_url: str | None = None,
    only_if_empty: bool = False,
    include_scenarios: bool = True,
    create_backup: bool = False,
    db: DatabaseService | None = None,
    qr_service: QRAuthService | None = None,
) -> dict:
    """
    Idempotently initialize missing demo records without overwriting or deleting existing registrations.
    Safe to run automatically on Streamlit Community Cloud cold starts.
    """
    ensure_runtime_dirs()
    db_svc = db or DatabaseService()
    qr_svc = qr_service or QRAuthService()
    identity = IdentityService(db_svc, qr_svc)
    resolved_url = (base_url or get_app_base_url(db_svc) or DEFAULT_APP_BASE_URL).strip().rstrip("/")

    if only_if_empty:
        with db_svc._connect() as conn:
            cnt = int(conn.execute("SELECT COUNT(*) FROM products").fetchone()[0])
        if cnt > 0:
            return {"skipped_non_empty": True, "existing_products": cnt, "created_count": 0, "skipped_count": cnt}

    res = seed_demo_products(
        db_svc,
        identity,
        base_url=resolved_url,
        create_backup=create_backup,
        actor_username="demo_auto_init",
    )
    scenarios_added = seed_demo_verification_scenarios(db_svc, identity) if include_scenarios else 0
    res["scenarios_added"] = scenarios_added
    res["skipped_non_empty"] = False
    return res


def main() -> int:
    parser = argparse.ArgumentParser(description="Idempotently initialize PakBrand AI demo SQLite database.")
    parser.add_argument("--base-url", default=DEFAULT_APP_BASE_URL, help="Production verification base URL.")
    parser.add_argument("--only-if-empty", action="store_true", help="Only seed when products table is empty.")
    parser.add_argument("--write-json", action="store_true", help="Regenerate assets/demo_seed.json first.")
    parser.add_argument("--no-scenarios", action="store_true", help="Skip synthetic demo verification logs.")
    parser.add_argument("--backup", action="store_true", help="Create a timestamped DB backup before seeding.")
    args = parser.parse_args()

    if args.write_json:
        p = write_demo_seed_json(base_url=args.base_url)
        print(f"Wrote seed JSON: {p}")

    summary = init_demo_database(
        base_url=args.base_url,
        only_if_empty=args.only_if_empty,
        include_scenarios=not args.no_scenarios,
        create_backup=args.backup,
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary.get("failed_count", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
