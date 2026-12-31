"""Digital Product Identity Passport — featured ID-1 card, QR/NFC metadata, and admin controls."""

from __future__ import annotations

import base64
from datetime import date
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import pandas as pd
import streamlit as st

from config.settings import get_app_base_url
from services.card_service import generate_printable_html
from services.database import DatabaseService
from services.identity_service import IdentityService
from services.pcsc_nfc import get_reader_status, mask_nfc_number, scan_physical_card
from services.qr_service import QRAuthService
from ui.components import (
    render_copy_button,
    render_empty_state,
    render_iphone_nfc_instructions,
    render_kv_list,
    render_page_header,
    render_section_title,
)


def _b64_png(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def render_digital_product_page(
    *,
    db: DatabaseService,
    identity: IdentityService,
    qr_service: QRAuthService,
    palette: Dict[str, str],
    navigate_to: Callable[[str], None],
    product_code: Optional[str] = None,
    verify_context: Optional[Dict[str, Any]] = None,
    is_public_mode: bool = False,
) -> None:
    if not product_code and verify_context and verify_context.get("unit"):
        product_code = verify_context["unit"]["product_code"]

    unit = identity.get_full_product_view(product_code=product_code) if product_code else None
    if unit is None:
        render_empty_state("Product not found", "Check the verification link, product ID, or serial number.", "alert")
        if st.button("Verify Product", type="primary"):
            st.query_params.clear()
            navigate_to("Verify Product")
        return

    auth_user = st.session_state.get("auth_user")
    is_admin = bool(auth_user and auth_user.get("role") == "admin") and not is_public_mode
    base_url = get_app_base_url(db)
    product_url = f"{base_url}/?product_id={unit['product_code']}"
    ver_url = unit.get("verification_url") or product_url
    card_assets = identity.generate_and_store_card_assets(unit)

    if st.session_state.pop("just_registered_code", None) == unit["product_code"]:
        st.success(f"Registered {unit['product_code']}. Digital authentication card and signed QR are ready.")

    if verify_context:
        tok_status = verify_context.get("token_status", {})
        if verify_context.get("passed"):
            st.success("QR signature is valid. Complete a visual check to inspect packaging.")
        else:
            st.error(str(verify_context.get("message", "Verification failed.")))
        if tok_status.get("scan_count", 0) > 1:
            st.warning(f"Repeated scan (#{tok_status['scan_count']}). Inspect packaging carefully.")

    status_kind = "success" if unit["status"] == "active" else "danger"
    status_lbl = "Registered · Active" if unit["status"] == "active" else "Revoked"
    render_page_header(
        str(unit["product_name"]),
        f"{unit['brand_name']} · {unit['product_code']}",
        badge_text=status_lbl,
        badge_kind=status_kind,
    )

    # Signature focal artifact: ISO/IEC 7810 ID-1 Dark Navy Authentication Card + Record Summary
    col_card, col_meta = st.columns([1.22, 1], gap="large")
    with col_card:
        st.image(card_assets["front_png"], width="stretch")
        with st.expander("View card back & product gallery"):
            st.image(card_assets["back_png"], caption="Back side", width="stretch")
            gallery = [i for i in unit.get("images", []) if Path(i["file_path"]).is_file()]
            if gallery:
                gcols = st.columns(min(4, len(gallery)))
                for idx, gi in enumerate(gallery):
                    with gcols[idx % len(gcols)]:
                        st.image(gi["file_path"], caption=str(gi.get("role", "")).title(), width="stretch")
            else:
                st.caption("No additional product photos uploaded.")

    with col_meta:
        nfc_raw = unit.get("nfc_card_number") or ""
        nfc_disp = nfc_raw if (is_admin and nfc_raw) else mask_nfc_number(nfc_raw)
        nfc_mode = (unit.get("nfc_mode") or "none").replace("_", " ").title()
        render_kv_list(
            [
                ("Serial Number", str(unit["serial_number"]), True),
                ("Product ID", str(unit["product_code"]), True),
                ("Manufacturer", str(unit["manufacturer_name"]), False),
                ("Batch Number", str(unit["batch_number"]), True),
                ("Manufactured", str(unit["manufacturing_date"]), True),
                ("Expiry", str(unit.get("expiry_date") or "—"), True),
                ("NFC Identity", nfc_disp, True),
                ("NFC Mode", nfc_mode, False),
                ("QR Scans Recorded", str(int(unit.get("scan_count") or 0)), True),
            ]
        )
        st.caption("Registry status confirms the database record only — not physical authenticity.")

        # Primary verification & share row
        p1, p2 = st.columns(2)
        with p1:
            if st.button("Verify Packaging", type="primary", width="stretch", key="dp_go_verify"):
                st.session_state["prefill_verify_qr_token"] = ver_url
                st.query_params.clear()
                navigate_to("Verify Product")
        with p2:
            render_copy_button(
                ver_url,
                "Copy URL",
                bg_color=palette["card_bg"],
                text_color=palette["text"],
                secondary=True,
                border_color=palette["border"],
            )

    st.markdown("<div style='height:0.85rem'></div>", unsafe_allow_html=True)

    # Export / Download actions strip
    a1, a2, a3, a4, a5 = st.columns(5)
    with a1:
        st.download_button("Download PDF", card_assets["card_pdf"], f"PakBrand_Card_{unit['product_code']}.pdf", "application/pdf", width="stretch")
    with a2:
        st.download_button("Download PNG", card_assets["front_png"], f"{unit['product_code']}_Front.png", "image/png", width="stretch")
    with a3:
        st.download_button("Download QR", card_assets["qr_png"], f"PakBrand_QR_{unit['product_code']}.png", "image/png", width="stretch")
    with a4:
        print_html = generate_printable_html(
            title=f"PakBrand Card — {unit['product_code']}",
            image_data_urls=[("Front", _b64_png(card_assets["front_png"])), ("Back", _b64_png(card_assets["back_png"]))],
        )
        st.download_button("Print Label", print_html, f"Print_{unit['product_code']}.html", "text/html", width="stretch")
    with a5:
        if not is_public_mode:
            if st.button("Registry", width="stretch", key="dp_back_reg"):
                st.query_params.clear()
                navigate_to("Product Registry")

    with st.expander("Scannable QR preview"):
        qc, qm = st.columns([0.8, 2])
        with qc:
            with st.container(key="qr_box_dp"):
                st.image(card_assets["qr_png"], caption="Signed QR", width=180)
        with qm:
            st.code(ver_url, language="text")
            if unit.get("nfc_verification_url") and is_admin:
                st.caption("iPhone NDEF NFC URL")
                st.code(str(unit["nfc_verification_url"]), language="text")
                render_copy_button(
                    str(unit["nfc_verification_url"]),
                    "Copy NFC URL",
                    bg_color=palette["brand"],
                    text_color=palette["brand_btn_text"],
                )
                render_iphone_nfc_instructions()

    # Admin management section (strictly hidden on public shell)
    if is_admin:
        st.markdown("<div class='pb-divider'></div>", unsafe_allow_html=True)
        render_section_title("Manage Identity", "lock")
        t_edit, t_nfc, t_qr, t_status = st.tabs(["Edit Details", "NFC Identity", "QR Lifecycle", "Status"])

        with t_edit:
            with st.form("dp_edit_form"):
                e1, e2 = st.columns(2)
                with e1:
                    e_name = st.text_input("Name", value=unit["product_name"])
                    e_brand = st.text_input("Brand", value=unit["brand_name"])
                    e_mfr = st.text_input("Manufacturer", value=unit["manufacturer_name"])
                    e_cat = st.text_input("Category", value=unit["category"])
                with e2:
                    e_weight = st.text_input("Weight / volume", value=unit.get("weight_volume") or "")
                    e_price = st.number_input("Price", min_value=0.0, value=float(unit.get("price") or 0.0), step=10.0)
                    e_sku = st.text_input("SKU", value=unit.get("sku") or "")
                    e_batch = st.text_input("Batch", value=unit["batch_number"])
                e_mfg = st.date_input("Manufacturing date", value=date.fromisoformat(str(unit["manufacturing_date"])[:10]))
                e_exp_val = date.fromisoformat(str(unit["expiry_date"])[:10]) if unit.get("expiry_date") else None
                e_has_exp = st.checkbox("Has expiry date", value=e_exp_val is not None)
                e_exp = st.date_input("Expiry date", value=e_exp_val or date.today()) if e_has_exp else None
                if st.form_submit_button("Save changes", type="primary"):
                    identity.update_product_and_unit(
                        unit_id=int(unit["unit_id"]),
                        product_name=e_name,
                        brand_name=e_brand,
                        manufacturer_name=e_mfr,
                        category=e_cat,
                        description=unit.get("description") or "",
                        country_of_origin=unit.get("country_of_origin") or "Pakistan",
                        weight_volume=e_weight,
                        price=e_price if e_price > 0 else None,
                        currency=unit.get("currency") or "PKR",
                        sku=e_sku,
                        batch_number=e_batch,
                        manufacturing_date=e_mfg.isoformat(),
                        expiry_date=e_exp.isoformat() if e_exp else None,
                        actor_username=str(auth_user["username"]),
                    )
                    st.success("Changes saved.")
                    st.rerun()

        with t_nfc:
            n_map = {"iPhone URL": "iphone_ndef", "Simulated": "simulated", "Manual": "manual", "PC/SC": "physical"}
            n_mode = n_map[st.radio("Mode", list(n_map.keys()), horizontal=True, key="dp_nfc_m")]
            n_num, n_uid, n_phys, n_r = "", "", "", ""
            if n_mode == "iphone_ndef":
                n_phys = st.text_input("Physical UID (optional)", key="dp_nfc_pu")
            elif n_mode == "manual":
                n_num = st.text_input("Card number", key="dp_nfc_cn")
            elif n_mode == "physical":
                rstat = get_reader_status()
                if rstat.connected and st.button("Scan card"):
                    out = scan_physical_card()
                    if out.ok:
                        st.session_state["dp_pn"] = out.card_number or ""
                        st.session_state["dp_pu"] = out.card_uid or ""
                        st.session_state["dp_pr"] = out.reader_name
                n_num = st.text_input("Card number", value=st.session_state.get("dp_pn", ""))
                n_uid = st.session_state.get("dp_pu", "")
                n_phys = n_uid
                n_r = st.session_state.get("dp_pr", "")
            nc1, nc2, nc3, nc4 = st.columns(4)
            with nc1:
                if st.button("Assign", type="primary", width="stretch"):
                    try:
                        identity.assign_or_replace_nfc_card(
                            unit_id=int(unit["unit_id"]),
                            mode=n_mode,
                            card_number=n_num,
                            card_uid=n_uid,
                            physical_uid=n_phys,
                            reader_name=n_r,
                            base_url=base_url,
                            actor_username=str(auth_user["username"]),
                            reason="Updated",
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            with nc2:
                if st.button("Reissue URL", width="stretch", disabled=not unit.get("nfc_card_id")):
                    identity.reissue_nfc_token(unit_id=int(unit["unit_id"]), base_url=base_url, actor_username=str(auth_user["username"]))
                    st.rerun()
            with nc3:
                if st.button("Revoke URL", width="stretch", disabled=not unit.get("nfc_card_id")):
                    identity.revoke_nfc_token(unit_id=int(unit["unit_id"]), actor_username=str(auth_user["username"]))
                    st.rerun()
            with nc4:
                if st.button("Unassign", width="stretch", disabled=not unit.get("nfc_card_number")):
                    identity.unassign_nfc_card(unit_id=int(unit["unit_id"]), actor_username=str(auth_user["username"]))
                    st.rerun()
            if unit.get("nfc_history"):
                st.dataframe(pd.DataFrame(unit["nfc_history"]), width="stretch", hide_index=True)

        with t_qr:
            qc1, qc2 = st.columns(2)
            with qc1:
                if st.button("Reissue QR", type="primary", width="stretch"):
                    identity.reissue_qr_code(unit_id=int(unit["unit_id"]), base_url=base_url, actor_username=str(auth_user["username"]))
                    st.rerun()
            with qc2:
                if st.button("Revoke QR", width="stretch"):
                    identity.revoke_qr_code(unit_id=int(unit["unit_id"]), reason="Revoked", actor_username=str(auth_user["username"]))
                    st.rerun()
            if unit.get("qr_history"):
                st.dataframe(pd.DataFrame(unit["qr_history"]), width="stretch", hide_index=True)

        with t_status:
            if unit["status"] == "active":
                rev_reason = st.text_input("Revocation reason", value="Batch recall", key="dp_rev_r")
                confirm_rev = st.checkbox("I confirm this unit should be revoked from passing verification.", key="dp_rev_confirm")
                with st.container(key="dp_revoke_wrap"):
                    if st.button("Revoke Product", disabled=not confirm_rev, key="dp_rev_btn"):
                        db.update_unit_status(
                            int(unit["unit_id"]),
                            "revoked",
                            reason=rev_reason,
                            actor_username=str(auth_user["username"]),
                        )
                        st.rerun()
            else:
                if st.button("Reactivate Product", type="primary", key="dp_react_btn"):
                    db.update_unit_status(int(unit["unit_id"]), "active", actor_username=str(auth_user["username"]))
                    st.rerun()
