"""Settings — appearance, mobile LAN configuration, admin account, and system status."""

from __future__ import annotations

import html
from typing import Any, Dict, Optional

import streamlit as st

from config.settings import VERSION, get_app_base_url, get_db_path, get_lan_ip
from services.database import DatabaseService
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
    tab_gen, tab_acc, tab_sec = st.tabs(["General", "Account", "System & Security"])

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
