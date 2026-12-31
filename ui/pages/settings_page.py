"""Settings — appearance, mobile LAN configuration, admin account, and system status."""

from __future__ import annotations

import html
from typing import Any, Dict, Optional

import streamlit as st

from config.settings import VERSION, get_app_base_url, get_db_path, get_lan_ip
from services.backup_service import create_backup_zip_bytes, get_backup_summary, restore_backup_zip
from services.database import DatabaseService
from services.demo_service import (
    export_catalogue_xlsx_bytes,
    export_demo_cards_zip_bytes,
    export_demo_product_list_pdf_bytes,
    export_demo_qr_zip_bytes,
    list_demo_units,
    regenerate_demo_qr_codes,
    regenerate_missing_nfc,
    remove_demo_data,
    repair_missing_images,
    seed_demo_products,
    seed_demo_verification_scenarios,
)
from services.identity_service import IdentityService
from services.pcsc_nfc import get_reader_status
from services.qr_service import QRAuthService
from ui.components import render_admin_auth_gate, render_badge, render_copy_button, render_kv_list, render_page_header
from ui.theme import html_block


def render_settings_page(
    db: DatabaseService,
    qr_service: QRAuthService,
    ai_health: Optional[Dict[str, Any]],
    palette: Dict[str, str],
) -> None:
    render_page_header("Settings", "Manage appearance, public mobile links, administrator security, and system status.")
    is_admin = bool(st.session_state.get("auth_user") and st.session_state["auth_user"].get("role") == "admin")
    tab_gen, tab_acc, tab_sec, tab_demo = st.tabs(["General", "Account", "System & Security", "Catalog & Backup"])

    with tab_gen:
        with st.container(border=True):
            cur = st.session_state.get("theme_mode", db.get_setting("theme_mode", "light"))
            sel_mode = st.radio(
                "Appearance",
                ["light", "dark"],
                index=0 if cur == "light" else 1,
                format_func=lambda m: "Light" if m == "light" else "Dark",
                horizontal=True,
                key="set_theme",
            )
            lan_url = f"http://{get_lan_ip()}:8501"
            base_url = st.text_input(
                "Public application URL",
                value=get_app_base_url(db),
                help="Use your Wi-Fi LAN IP when testing QR codes or iPhone NFC links on mobile.",
            )
            c1, c2 = st.columns([2, 1], vertical_alignment="center")
            with c1:
                st.caption(f"Detected Wi-Fi LAN URL: `{lan_url}`")
            with c2:
                if st.button("Use LAN URL", width="stretch", key="set_lan"):
                    db.set_setting("app_base_url", lan_url)
                    st.success("Base URL updated.")
                    st.rerun()

            dup_warn = st.checkbox(
                "Warn on duplicate QR/NFC scans",
                value=db.get_setting("duplicate_scan_warning_enabled", "true") == "true",
            )

            if st.button("Save changes", type="primary", key="set_save"):
                db.set_setting("theme_mode", sel_mode)
                db.set_setting("app_base_url", base_url.strip().rstrip("/") or "https://pakbrandai.streamlit.app")
                db.set_setting("duplicate_scan_warning_enabled", "true" if dup_warn else "false")
                st.session_state["theme_mode"] = sel_mode
                st.success("Preferences saved.")
                st.rerun()

        st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
        with st.expander("Mobile connection test (QR)"):
            mc1, mc2 = st.columns([0.85, 2], vertical_alignment="center")
            with mc1:
                with st.container(key="qr_box_settings"):
                    st.image(qr_service.generate_qr_png_bytes(lan_url, box_size=8, border=4), caption="Scan with phone", width=180)
            with mc2:
                st.code(lan_url, language="text")
                render_copy_button(lan_url, "Copy LAN URL", bg_color=palette["brand"], text_color=palette["brand_btn_text"])
                st.caption("Connect your phone to the same Wi-Fi network. Allow inbound TCP port 8501 if blocked.")

    with tab_acc:
        user = st.session_state.get("auth_user")
        if user:
            with st.container(border=True):
                st.markdown(
                    html_block(
                        f'<div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap;">'
                        f'<strong style="font-size:1rem;color:var(--pb-text);">{html.escape(str(user["full_name"]))}</strong>'
                        f'{render_badge(str(user["role"]).title(), "success")}</div>'
                    ),
                    unsafe_allow_html=True,
                )
                st.caption(str(user["username"]))
                if st.button("Sign out", key="set_logout"):
                    st.session_state.pop("auth_user", None)
                    st.rerun()

            st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
            with st.expander("Change password"):
                with st.form("set_pw_form"):
                    cp = st.text_input("Current password", type="password")
                    np1 = st.text_input("New password", type="password")
                    np2 = st.text_input("Confirm password", type="password")
                    if st.form_submit_button("Update password", type="primary"):
                        if np1 != np2:
                            st.error("Passwords do not match.")
                        elif len(np1) < 8:
                            st.error("Password must be at least 8 characters.")
                        elif db.change_user_password(int(user["id"]), cp, np1):
                            st.success("Password updated.")
                        else:
                            st.error("Incorrect current password.")

            if user.get("role") == "admin":
                with st.expander("Add operator / admin account"):
                    with st.form("set_new_u"):
                        nu = st.text_input("Username")
                        nf = st.text_input("Full name")
                        nr = st.selectbox("Role", ["operator", "admin"])
                        npw = st.text_input("Password (min. 8 chars)", type="password")
                        if st.form_submit_button("Create account", type="primary"):
                            try:
                                db.create_user(username=nu, full_name=nf or nu, email="", role=nr, password=npw)
                                st.success("Account created.")
                            except Exception:
                                st.error("Could not create account. Username may already exist.")
                st.dataframe(db.list_users(), width="stretch", hide_index=True)
        else:
            render_admin_auth_gate(db, key_prefix="settings_auth")

    with tab_sec:
        db_p = get_db_path()
        kb = (db_p.stat().st_size / 1024.0) if db_p.is_file() else 0.0
        rs = get_reader_status()
        render_kv_list(
            [
                ("Application Version", VERSION, True),
                ("Signing Algorithm", f"Ed25519 ({qr_service.get_public_key_fingerprint()})", True),
                ("Private Key Status", "Protected locally (never displayed)", False),
                ("Database Status", f"Connected ({kb:.1f} KB)", True),
                ("AI Engine Status", "Online (CPU)" if ai_health else "Offline", False),
                ("USB NFC Reader", f"Connected ({len(rs.readers)})" if rs.connected else "Not connected", False),
            ]
        )
        st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
        with st.expander("Public verification key (PEM)"):
            st.code(qr_service.get_public_key_pem(), language="text")
        if ai_health:
            with st.expander("Model health diagnostics"):
                st.json(ai_health)

    with tab_demo:
        if not is_admin:
            st.info("Sign in as an administrator in the Account tab to manage the product catalog and backups.")
            render_admin_auth_gate(db, key_prefix="demo_mgmt_auth")
        else:
            identity = IdentityService(db, qr_service)
            demo_units = list_demo_units(identity)
            with st.container(border=True):
                st.markdown("**Catalog Management**")
                st.caption(
                    f"{len(demo_units)} catalog product(s) registered. "
                    "Actions never delete or modify custom registered records."
                )
                d1, d2, d3, d4 = st.columns(4)
                with d1:
                    if st.button("Initialize Catalog", type="primary", width="stretch", key="dm_seed"):
                        with st.spinner("Initializing product catalog..."):
                            res = seed_demo_products(db, identity, actor_username=str(st.session_state["auth_user"]["username"]))
                            sc = seed_demo_verification_scenarios(db, identity)
                        st.success(
                            f"Added {res['created_count']}, skipped {res['skipped_count']}, "
                            f"failed {res['failed_count']}, records added {sc}."
                        )
                        st.rerun()
                with d2:
                    if st.button("Repair Missing Images", width="stretch", key="dm_img"):
                        fixed = repair_missing_images(db, identity)
                        st.success(f"Repaired {fixed} product image(s).")
                        st.rerun()
                with d3:
                    if st.button("Regenerate QR Codes", width="stretch", key="dm_qr"):
                        with st.spinner("Reissuing signed QR codes..."):
                            updated = regenerate_demo_qr_codes(db, identity)
                        st.success(f"Regenerated {updated} signed QR code(s).")
                        st.rerun()
                with d4:
                    if st.button("Generate Missing NFC", width="stretch", key="dm_nfc"):
                        fixed_nfc = regenerate_missing_nfc(db, identity)
                        st.success(f"Assigned {fixed_nfc} missing NFC reference(s).")
                        st.rerun()

                st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
                if demo_units:
                    e1, e2, e3, e4 = st.columns(4)
                    with e1:
                        st.download_button(
                            "Catalogue (.xlsx)",
                            export_catalogue_xlsx_bytes(identity),
                            "PakBrand_Demo_Catalogue.xlsx",
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            width="stretch",
                            key="dm_dl_xlsx",
                        )
                    with e2:
                        st.download_button(
                            "All QR Codes (.zip)",
                            export_demo_qr_zip_bytes(identity),
                            "PakBrand_Demo_QR_Codes.zip",
                            "application/zip",
                            width="stretch",
                            key="dm_dl_qr",
                        )
                    with e3:
                        st.download_button(
                            "All Digital Cards (.zip)",
                            export_demo_cards_zip_bytes(identity),
                            "PakBrand_Digital_Cards.zip",
                            "application/zip",
                            width="stretch",
                            key="dm_dl_cards",
                        )
                    with e4:
                        st.download_button(
                            "Product List (.pdf)",
                            export_demo_product_list_pdf_bytes(identity),
                            "Demo_Product_List.pdf",
                            "application/pdf",
                            width="stretch",
                            key="dm_dl_pdf",
                        )

            st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
            with st.expander("Reset Catalog Records (destructive)"):
                st.warning("Removes seeded catalog products (`PKB-DEMO-*`), their simulated NFC references, and automated check logs.")
                confirm_rm = st.checkbox("I confirm I want to reset seeded catalog records", key="dm_rm_confirm")
                if st.button("Reset Catalog Records", disabled=not confirm_rm, key="dm_rm_btn"):
                    stats = remove_demo_data(db)
                    st.success(
                        f"Removed {stats['products_removed']} catalog product(s), "
                        f"{stats['nfc_removed']} simulated NFC tag(s), and {stats['logs_removed']} automated log(s)."
                    )
                    st.rerun()

            st.markdown("<div style='height:0.85rem'></div>", unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("**Backup & Recovery (SQLite Persistence)**")
                st.warning(
                    "Streamlit Community Cloud uses ephemeral local storage. Demo products are automatically "
                    "re-initialized after a restart when the database is empty, **but newly registered products "
                    "require regular backups**. Backup ZIPs never include Ed25519 private keys."
                )
                bs = get_backup_summary(db)
                st.caption(
                    f"Database: **{bs['db_size_kb']} KB** · Products: **{bs['products']}** "
                    f"({bs['demo_products']} demo, {bs['custom_products']} custom) · "
                    f"Logs: **{bs['verification_logs']}** · Images: **{bs['product_images']}** · "
                    f"Signing key source: **`{qr_service.key_source}`**"
                )
                if qr_service.key_source != "secrets_or_env":
                    st.info(
                        "Configure `ED25519_PRIVATE_KEY_PEM` in Streamlit Secrets so previously issued "
                        "QR and NFC signatures stay verifiable across cloud restarts."
                    )
                st.download_button(
                    "Download Backup ZIP",
                    create_backup_zip_bytes(db, key_fingerprint=qr_service.get_public_key_fingerprint()),
                    "PakBrand_SQLite_Backup.zip",
                    "application/zip",
                    type="primary",
                    key="bk_download_zip",
                )
                st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
                with st.expander("Restore from Backup ZIP"):
                    up_zip = st.file_uploader("Upload PakBrand backup ZIP", type=["zip"], key="bk_restore_file")
                    r_mode = st.radio(
                        "Restore mode",
                        ["merge", "replace"],
                        format_func=lambda m: "Merge (safe — preserve existing registrations)" if m == "merge" else "Replace (creates pre-restore safety backup)",
                        key="bk_restore_mode",
                    )
                    confirm_rst = st.checkbox("I confirm I want to restore from this backup archive", key="bk_restore_confirm")
                    if st.button("Restore Backup", disabled=(up_zip is None or not confirm_rst), key="bk_restore_btn"):
                        try:
                            out = restore_backup_zip(up_zip.getvalue(), db, mode=r_mode)
                            st.success(
                                f"Restore complete ({out['mode']}): merged {out['rows_merged']} row(s), "
                                f"restored {out['images_restored']} image(s). Total products: {out['post_summary']['products']}."
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Restore failed: {exc}")
