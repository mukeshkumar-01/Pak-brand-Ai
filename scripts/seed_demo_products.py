"""Idempotent CLI script to seed 30 Pakistani FMCG demo products & generate deliverable bundles."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import ensure_runtime_dirs, get_app_base_url
from services.database import DatabaseService
from services.demo_service import (
    export_catalogue_xlsx_bytes,
    export_demo_cards_zip_bytes,
    export_demo_product_list_pdf_bytes,
    export_demo_qr_zip_bytes,
    remove_demo_data,
    repair_missing_images,
    seed_demo_products,
    seed_demo_verification_scenarios,
)
from services.identity_service import IdentityService
from services.qr_service import QRAuthService


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed PakBrand AI 30-product demo catalogue safely.")
    parser.add_argument("--base-url", default="", help="Override APP_BASE_URL for QR/NFC URLs.")
    parser.add_argument("--scenarios", action="store_true", help="Also insert synthetic demo verification scenarios.")
    parser.add_argument("--export-all", action="store_true", help="Generate XLSX, ZIPs, and PDF in project root.")
    parser.add_argument("--remove-demo", action="store_true", help="Remove ONLY demo data records.")
    parser.add_argument("--no-backup", action="store_true", help="Skip pre-seed SQLite backup.")
    args = parser.parse_args()

    ensure_runtime_dirs()
    db = DatabaseService()
    qr = QRAuthService()
    identity = IdentityService(db, qr)

    if args.remove_demo:
        res = remove_demo_data(db)
        print("REMOVED DEMO DATA:", res)
        return 0

    base_url = args.base_url.strip() or get_app_base_url(db)
    summary = seed_demo_products(db, identity, base_url=base_url, create_backup=not args.no_backup)
    repaired = repair_missing_images(db, identity)
    print(f"SEED SUMMARY (base_url={summary['base_url']}):")
    print(f"  Created:        {summary['created_count']}")
    print(f"  Skipped (dup):  {summary['skipped_count']}")
    print(f"  Failed:         {summary['failed_count']}")
    print(f"  Images repaired:{repaired}")
    print(f"  Missing images: {len(summary['missing_images'])}")
    print(f"  Cards created:  {summary['cards_generated']}")
    if summary["backup_path"]:
        print(f"  DB backup:      {summary['backup_path']}")
    if summary["failed"]:
        for f in summary["failed"]:
            print("  [ERROR]", f)

    if args.scenarios:
        n_sc = seed_demo_verification_scenarios(db, identity)
        print(f"  Demo scenarios inserted: {n_sc}")

    if args.export_all:
        xlsx = export_catalogue_xlsx_bytes(identity)
        (PROJECT_ROOT / "PakBrand_Demo_Catalogue.xlsx").write_bytes(xlsx)
        qr_zip = export_demo_qr_zip_bytes(identity)
        (PROJECT_ROOT / "PakBrand_Demo_QR_Codes.zip").write_bytes(qr_zip)
        cards_zip = export_demo_cards_zip_bytes(identity)
        (PROJECT_ROOT / "PakBrand_Digital_Cards.zip").write_bytes(cards_zip)
        pdf = export_demo_product_list_pdf_bytes(identity)
        (PROJECT_ROOT / "Demo_Product_List.pdf").write_bytes(pdf)
        print("EXPORTS WRITTEN:")
        for fn in ("PakBrand_Demo_Catalogue.xlsx", "PakBrand_Demo_QR_Codes.zip", "PakBrand_Digital_Cards.zip", "Demo_Product_List.pdf"):
            print(f"  {fn}: {(PROJECT_ROOT / fn).stat().st_size:,} bytes")

    return 1 if summary["failed_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
