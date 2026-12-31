"""PakBrand AI — Secure Multi-Factor Brand Authentication Platform."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from config.settings import APP_NAME, PROJECT_ROOT, ensure_runtime_dirs, get_app_base_url
from services.ai_engine import PakBrandAIEngine
from services.database import DatabaseService
from services.identity_service import IdentityService
from services.nfc_service import NFCSimulationService
from services.qr_service import QRAuthService
from ui.components import render_empty_state, render_public_bar
from ui.pages.add_product import render_add_product
from ui.pages.ai_analytics import render_ai_analytics
from ui.pages.dashboard import render_dashboard
from ui.pages.digital_product_page import render_digital_product_page
from ui.pages.nfc_scanner import render_nfc_scanner
from ui.pages.nfc_verify_page import render_nfc_verify_page
from ui.pages.product_registry import render_product_registry
from ui.pages.qr_scanner import render_qr_scanner
from ui.pages.settings_page import render_settings_page
from ui.pages.verification_history import render_verification_history
from ui.pages.verify_product import render_verify_product
from ui.theme import BRAND_LOGO_SVG, ICONS, apply_theme, html_block

NAV_GROUPS = [
    ("OVERVIEW", ["Dashboard"]),
    ("VERIFICATION", ["Verify Product", "QR Scanner", "NFC Scanner"]),
    ("PRODUCTS", ["Add Product", "Product Registry"]),
    ("ACTIVITY", ["Verification History", "AI Analytics"]),
    ("SYSTEM", ["Settings"]),
]
NAV_ITEMS = [item for _, items in NAV_GROUPS for item in items]
NAV_ICONS = {
    "Dashboard": ":material/dashboard:",
    "Verify Product": ":material/document_scanner:",
    "QR Scanner": ":material/qr_code_scanner:",
    "NFC Scanner": ":material/contactless:",
    "Add Product": ":material/add_box:",
    "Product Registry": ":material/inventory_2:",
    "Verification History": ":material/history:",
    "AI Analytics": ":material/bar_chart:",
    "Settings": ":material/settings:",
}

_FAVICON_PATH = PROJECT_ROOT / "assets" / "brand" / "favicon.png"
_PAGE_ICON = str(_FAVICON_PATH) if _FAVICON_PATH.is_file() else ":material/verified_user:"

st.set_page_config(
    page_title=APP_NAME,
    page_icon=_PAGE_ICON,
    layout="wide",
    initial_sidebar_state="auto",
)


@st.cache_resource(show_spinner=False)
def get_database_service() -> DatabaseService:
    ensure_runtime_dirs()
    return DatabaseService()


@st.cache_resource(show_spinner=False)
def get_qr_service() -> QRAuthService:
    ensure_runtime_dirs()
    return QRAuthService()


@st.cache_resource(show_spinner=False)
def get_nfc_service(_db: DatabaseService) -> NFCSimulationService:
    return NFCSimulationService(_db)


@st.cache_resource(show_spinner=False)
def get_identity_service(_db: DatabaseService, _qr: QRAuthService) -> IdentityService:
    return IdentityService(_db, _qr)


@st.cache_resource(show_spinner="Initializing demonstration catalogue...")
def auto_bootstrap_demo_if_empty(_db: DatabaseService, _qr: QRAuthService) -> dict:
    """Populate missing demo records ONLY when the SQLite database is empty (e.g. cloud cold start)."""
    try:
        from scripts.init_demo_db import init_demo_database

        return init_demo_database(
            base_url=get_app_base_url(_db),
            only_if_empty=True,
            include_scenarios=True,
            create_backup=False,
            db=_db,
            qr_service=_qr,
        )
    except Exception as exc:
        return {"error": str(exc)}


@st.cache_resource(show_spinner="Loading verification engine...")
def load_ai_engine() -> tuple[PakBrandAIEngine | None, str | None]:
    try:
        return PakBrandAIEngine(), None
    except Exception:
        return None, "Verification engine unavailable. Check model files in Settings."


def _navigate_to(page_name: str) -> None:
    if page_name in NAV_ITEMS:
        st.query_params.clear()
        st.session_state["active_nav_target"] = page_name
        st.rerun()


def _open_product_page(product_code: str) -> None:
    st.query_params.clear()
    st.query_params["product_id"] = product_code.strip().upper()
    st.session_state["active_page"] = "Digital Product Identity"
    st.rerun()


def _resolve_verify_query_param(
    db: DatabaseService,
    identity: IdentityService,
    qr_service: QRAuthService,
    raw_token: str,
) -> dict:
    qr_res = qr_service.verify_qr_input(raw_token, allowed_base_url=get_app_base_url(db))
    unit = None
    tok_info: dict = {}
    passed = False
    message = qr_res.message

    if qr_res.valid and qr_res.payload:
        tok_id = str(qr_res.payload.get("nonce", ""))
        tok_info = identity.check_qr_token_status(tok_id)
        serial_val = str(qr_res.payload.get("serial", ""))
        pid_val = str(qr_res.payload.get("pid", ""))
        unit = identity.get_full_product_view(serial_number=serial_val) or (
            identity.get_full_product_view(product_code=pid_val) if pid_val.startswith("PKB-") else None
        )
        if tok_info.get("found") and tok_info.get("status") == "superseded":
            message = "This QR code has been replaced by a newer code."
        elif tok_info.get("found") and tok_info.get("status") == "revoked":
            message = "This QR code has been revoked."
        elif unit is None:
            message = "No matching product record found."
        elif unit["status"] == "revoked":
            message = "This product has been revoked."
        else:
            passed = True
            if st.session_state.get("last_qp_verify_token") != raw_token:
                scan_no = db.increment_qr_scan(int(unit["unit_id"]))
                tok_info["scan_count"] = scan_no
                db.log_verification(
                    {
                        "product_unit_id": int(unit["unit_id"]),
                        "serial_number": unit["serial_number"],
                        "detected_class": "Not Scanned",
                        "visual_status": "Not Scanned",
                        "qr_status": qr_res.status,
                        "nfc_status": "Not Used",
                        "database_status": "Active Record",
                        "decision_code": "INCOMPLETE",
                        "decision_label": "Incomplete",
                        "severity": "warning",
                        "explanation": "Opened via signed QR verification link. Visual packaging check still pending.",
                        "is_duplicate_scan": scan_no > 1,
                        "scan_number": scan_no,
                        "verified_by": "qr_url_link",
                    }
                )
                st.session_state["last_qp_verify_token"] = raw_token
            else:
                tok_info["scan_count"] = int(unit.get("scan_count") or 1)

    return {
        "passed": passed,
        "qr_result": qr_res,
        "token_status": tok_info,
        "unit": unit,
        "message": message,
    }


def _page_slug(page_name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in page_name.lower()).strip("_")


def main() -> None:
    db = get_database_service()
    qr_service = get_qr_service()
    auto_bootstrap_demo_if_empty(db, qr_service)
    nfc_service = get_nfc_service(db)
    identity = get_identity_service(db, qr_service)

    if "theme_mode" not in st.session_state:
        st.session_state["theme_mode"] = db.get_setting("theme_mode", "light")

    # Sync direct ?page=<route> URL navigation cleanly
    qp_page = st.query_params.get("page")
    if qp_page:
        slug_map = {item.lower().replace(" ", "-"): item for item in NAV_ITEMS}
        if qp_page.lower() in slug_map:
            st.session_state["active_page"] = slug_map[qp_page.lower()]

    if "active_nav_target" in st.session_state:
        st.session_state["active_page"] = st.session_state.pop("active_nav_target")
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Dashboard"

    qp_nfc = st.query_params.get("nfc")
    qp_verify = st.query_params.get("verify")
    qp_product_id = st.query_params.get("product_id")

    is_public_route = bool(qp_nfc or qp_verify or qp_product_id)
    auth_user = st.session_state.get("auth_user")
    is_admin = bool(auth_user and auth_user.get("role") == "admin")
    hide_sidebar = bool(is_public_route and not is_admin)

    if qp_nfc:
        st.session_state["active_page"] = "NFC URL Verification"
    elif qp_verify or qp_product_id:
        st.session_state["active_page"] = "Digital Product Identity"
    elif st.session_state["active_page"] not in NAV_ITEMS:
        st.session_state["active_page"] = "Dashboard"

    palette = apply_theme(st.session_state["theme_mode"], hide_sidebar=hide_sidebar)

    ai_engine, ai_error = load_ai_engine()
    ai_health = ai_engine.health_report if ai_engine is not None else None
    selected_page = st.session_state["active_page"]

    if not hide_sidebar:
        with st.sidebar:
            st.markdown(
                html_block(
                    f"""
                    <div class="pb-brand">
                        <div style="flex-shrink:0;display:flex;align-items:center;">{BRAND_LOGO_SVG}</div>
                        <div class="pb-brand-name">PakBrand AI</div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

            with st.container(key="sb_nav"):
                for group_label, items in NAV_GROUPS:
                    st.markdown(
                        html_block(f'<div class="ta-menu-heading">{html.escape(group_label)}</div>'),
                        unsafe_allow_html=True,
                    )
                    for item in items:
                        is_active = selected_page == item
                        if st.button(
                            item,
                            key=f"nav_{_page_slug(item)}",
                            icon=NAV_ICONS.get(item),
                            type="primary" if is_active else "secondary",
                            width="stretch",
                        ):
                            st.query_params.clear()
                            st.session_state["active_page"] = item
                            st.rerun()

            st.markdown(html_block('<div class="pb-sb-sep"></div>'), unsafe_allow_html=True)

            with st.container(key="sb_footer"):
                user_name = html.escape(str(auth_user["username"])) if auth_user else "Guest"
                user_role = html.escape(str(auth_user["role"]).title()) if auth_user else "Public"
                st.markdown(
                    html_block(
                        f'<div class="pb-sb-account">'
                        f'<span class="pb-sb-user">{user_name}</span>'
                        f'<span class="pb-sb-role">{user_role}</span></div>'
                    ),
                    unsafe_allow_html=True,
                )
                c_t, c_a = st.columns(2)
                with c_t:
                    next_lbl = "Dark" if st.session_state["theme_mode"] == "light" else "Light"
                    if st.button(next_lbl, width="stretch", key="sb_theme_toggle"):
                        next_mode = "dark" if st.session_state["theme_mode"] == "light" else "light"
                        st.session_state["theme_mode"] = next_mode
                        db.set_setting("theme_mode", next_mode)
                        st.rerun()
                with c_a:
                    if auth_user:
                        if st.button("Sign Out", width="stretch", key="sb_logout"):
                            st.session_state.pop("auth_user", None)
                            st.rerun()
                    else:
                        if st.button("Sign In", width="stretch", key="sb_admin_nav"):
                            _navigate_to("Settings")

    # TailAdmin V2.0 Top Header Bar (AppHeader) on all admin/internal screens
    if not hide_sidebar:
        u_name = html.escape(str(auth_user["username"])) if auth_user else "Guest"
        u_role = html.escape(str(auth_user["role"]).title()) if auth_user else "Public"
        initials = (u_name[:2] if len(u_name) >= 2 else u_name).upper()
        dot_clr = palette["success"] if ai_health else palette["danger"]
        dot_lbl = "AI Online" if ai_health else "AI Offline"
        st.markdown(
            html_block(
                f'<div class="ta-topbar">'
                f'<div class="ta-topbar-search"><span style="display:flex;align-items:center;gap:0.45rem;">{ICONS["search"]}<span>{html.escape(selected_page)}</span></span><span class="ta-topbar-kbd">⌘ K</span></div>'
                f'<div class="ta-topbar-right">'
                f'<span class="ta-status-chip"><span style="width:7px;height:7px;border-radius:50%;background:{dot_clr};display:inline-block;"></span>{dot_lbl}</span>'
                f'<div class="ta-user-pill"><span class="ta-avatar">{initials}</span><span>{u_name}</span><span style="color:var(--pb-muted);font-size:0.76rem;">{u_role}</span></div>'
                f'</div></div>'
            ),
            unsafe_allow_html=True,
        )

    # Keyed route container prevents stale DOM nodes flashing across page transitions
    with st.container(key=f"route_{_page_slug(selected_page)}"):
        if selected_page == "NFC URL Verification":
            if hide_sidebar:
                render_public_bar("NFC Verification")
            raw_nfc = str(qp_nfc or "")
            already_logged = st.session_state.get("last_qp_nfc_token") == raw_nfc
            nfc_res = identity.resolve_nfc_token_url(
                raw_nfc,
                allowed_base_url=get_app_base_url(db),
                increment_scan=(not already_logged),
            )
            if not already_logged:
                u_obj = nfc_res.get("unit")
                c_obj = nfc_res.get("card") or {}
                db.log_verification(
                    {
                        "product_unit_id": int(u_obj["unit_id"]) if u_obj else None,
                        "serial_number": u_obj["serial_number"] if u_obj else "",
                        "detected_class": "Not Scanned",
                        "visual_status": "Not Scanned",
                        "qr_status": "Not Provided",
                        "nfc_status": "Valid Signed NFC URL" if nfc_res["passed"] else f"NFC {nfc_res['status'].title()}",
                        "database_status": "Active Record" if (u_obj and u_obj["status"] == "active") else ("Revoked" if u_obj else "Not Found"),
                        "decision_code": "INCOMPLETE" if nfc_res["passed"] else "INVALID_NFC_URL",
                        "decision_label": "NFC URL Valid" if nfc_res["passed"] else "NFC Rejected",
                        "severity": "warning" if nfc_res["passed"] else "danger",
                        "explanation": str(nfc_res["message"]),
                        "is_duplicate_scan": int(nfc_res.get("scan_count") or 0) > 1,
                        "scan_number": int(nfc_res.get("scan_count") or 0),
                        "verified_by": f"iphone_ndef_url ({c_obj.get('nfc_ref', 'unknown')})",
                    }
                )
                st.session_state["last_qp_nfc_token"] = raw_nfc
            render_nfc_verify_page(result=nfc_res, palette=palette, navigate_to=_navigate_to, open_product_page=_open_product_page)
        elif selected_page == "Digital Product Identity":
            if hide_sidebar:
                render_public_bar("Product Passport")
            if qp_verify:
                v_ctx = _resolve_verify_query_param(db, identity, qr_service, str(qp_verify))
                if v_ctx.get("unit"):
                    render_digital_product_page(
                        db=db,
                        identity=identity,
                        qr_service=qr_service,
                        palette=palette,
                        navigate_to=_navigate_to,
                        verify_context=v_ctx,
                        is_public_mode=hide_sidebar,
                    )
                else:
                    render_empty_state(
                        "Invalid verification link",
                        str(v_ctx.get("message") or "The QR signature could not be verified."),
                        "alert",
                    )
                    if st.button("Verify Product", type="primary"):
                        _navigate_to("Verify Product")
            else:
                render_digital_product_page(
                    db=db,
                    identity=identity,
                    qr_service=qr_service,
                    palette=palette,
                    navigate_to=_navigate_to,
                    product_code=str(qp_product_id or ""),
                    is_public_mode=hide_sidebar,
                )
        elif selected_page == "Dashboard":
            render_dashboard(db, palette, ai_health, ai_error, _navigate_to)
        elif selected_page == "Verify Product":
            render_verify_product(db, qr_service, nfc_service, ai_engine, ai_error, palette)
        elif selected_page == "Add Product":
            render_add_product(db, identity, palette, _open_product_page)
        elif selected_page == "Product Registry":
            render_product_registry(db, qr_service, palette, identity=identity, navigate_to=_navigate_to, open_product_page=_open_product_page)
        elif selected_page == "QR Scanner":
            render_qr_scanner(db, identity, qr_service, ai_engine, palette, _navigate_to, _open_product_page)
        elif selected_page == "NFC Scanner":
            render_nfc_scanner(db, identity, palette, _open_product_page, nfc_service=nfc_service, ai_engine=ai_engine)
        elif selected_page == "Verification History":
            render_verification_history(db, palette)
        elif selected_page == "AI Analytics":
            render_ai_analytics(palette)
        elif selected_page == "Settings":
            render_settings_page(db, qr_service, ai_health, palette)


if __name__ == "__main__":
    main()
