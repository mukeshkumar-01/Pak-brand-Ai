"""Product Registry — searchable table, sort, filters, mobile cards, and Authentication Cards tab."""

from __future__ import annotations

import html
import math
from typing import Callable, Dict

import streamlit as st

from services.database import DatabaseService
from services.identity_service import IdentityService
from services.pcsc_nfc import mask_nfc_number
from services.qr_service import QRAuthService
from ui.components import render_badge, render_empty_state, render_page_header, thumbnail_html
from ui.pages.digital_cards import render_digital_cards
from ui.theme import html_block


def render_product_registry(
    db: DatabaseService,
    qr_service: QRAuthService,
    palette: Dict[str, str],
    identity: IdentityService | None = None,
    navigate_to: Callable[[str], None] | None = None,
    open_product_page: Callable[[str], None] | None = None,
) -> None:
    if identity is None:
        identity = IdentityService(db, qr_service)
    is_admin = bool(st.session_state.get("auth_user") and st.session_state["auth_user"].get("role") == "admin")

    render_page_header("Product Registry", "Search registered products, inspect identities, and export authentication cards.")

    tab_list, tab_cards = st.tabs(["Products", "Authentication Cards"])

    with tab_cards:
        if open_product_page:
            render_digital_cards(identity, palette, open_product_page, embedded=True)
        else:
            render_empty_state("No cards available", "Add a product first.", "credit_card")

    with tab_list:
        c_s, c_b, c_c, c_st, c_ai, c_so, c_add = st.columns([1.65, 0.85, 0.85, 0.8, 0.85, 0.85, 0.85])
        with c_s:
            search = st.text_input("Search", placeholder="ID, name, serial, batch, NFC", key="reg_search", label_visibility="collapsed")
        with c_b:
            brands = ["all"] + identity.get_distinct_brands()
            brand_filter = st.selectbox("Brand", brands, format_func=lambda x: "All brands" if x == "all" else x, key="reg_brand", label_visibility="collapsed")
        with c_c:
            cats = ["all"] + identity.get_distinct_categories()
            cat_filter = st.selectbox("Category", cats, format_func=lambda x: "All categories" if x == "all" else x, key="reg_cat", label_visibility="collapsed")
        with c_st:
            status_filter = st.selectbox("Status", ["all", "active", "revoked"], format_func=lambda x: "All status" if x == "all" else x.title(), key="reg_status", label_visibility="collapsed")
        with c_ai:
            ai_filter = st.selectbox("AI", ["all", "supported", "unsupported"], format_func=lambda x: {"all": "All AI", "supported": "AI supported", "unsupported": "Not trained"}[x], key="reg_ai_filter", label_visibility="collapsed")
        with c_so:
            sort_by = st.selectbox(
                "Sort order",
                ["Newest first", "Oldest first", "Name A–Z", "Name Z–A"],
                key="reg_sort",
                label_visibility="collapsed",
            )
        with c_add:
            if navigate_to and st.button("Add Product", type="primary", width="stretch", key="reg_add_btn"):
                navigate_to("Add Product")

        view_mode = st.radio("View", ["Table", "Grid"], horizontal=True, key="reg_view_mode", label_visibility="collapsed")

        page_size = 12 if view_mode == "Grid" else 10
        curr_page = int(st.session_state.get("reg_page", 1))
        if ai_filter == "all":
            units, total_count = identity.list_registry_units(
                search=search,
                brand_filter=brand_filter,
                category_filter=cat_filter,
                status_filter=status_filter,
                page=curr_page,
                page_size=page_size,
            )
        else:
            all_filtered, _ = identity.list_registry_units(
                search=search,
                brand_filter=brand_filter,
                category_filter=cat_filter,
                status_filter=status_filter,
                page=1,
                page_size=5000,
            )
            want_ai = 1 if ai_filter == "supported" else 0
            all_filtered = [u for u in all_filtered if int(u.get("ai_supported") or 0) == want_ai]
            total_count = len(all_filtered)
            start = (curr_page - 1) * page_size
            units = all_filtered[start : start + page_size]

        total_pages = max(1, math.ceil(total_count / page_size))
        if curr_page > total_pages:
            curr_page = total_pages
            st.session_state["reg_page"] = curr_page
            if ai_filter == "all":
                units, total_count = identity.list_registry_units(
                    search=search,
                    brand_filter=brand_filter,
                    category_filter=cat_filter,
                    status_filter=status_filter,
                    page=curr_page,
                    page_size=page_size,
                )
            else:
                start = (curr_page - 1) * page_size
                units = all_filtered[start : start + page_size]

        if sort_by == "Oldest first":
            units = sorted(units, key=lambda x: str(x.get("registered_at") or ""))
        elif sort_by == "Name A–Z":
            units = sorted(units, key=lambda x: str(x.get("product_name") or "").lower())
        elif sort_by == "Name Z–A":
            units = sorted(units, key=lambda x: str(x.get("product_name") or "").lower(), reverse=True)

        if not units:
            render_empty_state(
                "No products found",
                "Register a product to generate its signed QR code, NFC identity, and passport card.",
                "package",
            )
            return

        rows_html = []
        mobile_cards_html = []
        for u in units:
            pcode = html.escape(str(u.get("product_code")))
            pname = html.escape(str(u["product_name"]))
            brand = html.escape(str(u["brand_name"]))
            serial = html.escape(str(u["serial_number"]))
            batch = html.escape(str(u.get("batch_number") or "—"))
            nfc_raw = u.get("nfc_card_number") or ""
            nfc_disp = html.escape(nfc_raw if (is_admin and nfc_raw) else mask_nfc_number(nfc_raw))
            qr_st = str(u.get("qr_status") or "active")
            qr_b = render_badge(qr_st.title(), "success" if qr_st == "active" else "danger")
            st_b = render_badge(str(u["status"]).title(), "success" if u["status"] == "active" else "danger")
            reg_d = html.escape(str(u["registered_at"])[:10])
            thumb = thumbnail_html(str(u.get("primary_image_path") or ""), str(u["product_name"]), size=40)

            is_demo = str(u.get("product_code", "")).startswith("PKB-DEMO-")
            demo_chip = f" {render_badge('Demo', 'info')}" if is_demo else ""
            rows_html.append(
                f"<tr>"
                f"<td><div style='display:flex;align-items:center;gap:0.7rem;'>{thumb}"
                f"<div><a href='?product_id={pcode}' target='_self' style='font-weight:600;color:var(--pb-text);'>{pname}</a>{demo_chip}"
                f"<div style='font-size:0.76rem;color:var(--pb-muted);'>{brand} · <span class='pb-mono'>{pcode}</span></div></div></div></td>"
                f"<td class='pb-mono' style='white-space:nowrap;'>{serial}</td>"
                f"<td class='pb-mono' style='color:var(--pb-muted);white-space:nowrap;'>{batch}</td>"
                f"<td class='pb-mono' style='white-space:nowrap;'>{nfc_disp}</td>"
                f"<td>{qr_b}</td>"
                f"<td>{st_b}</td>"
                f"<td class='pb-num' style='color:var(--pb-muted);white-space:nowrap;'>{reg_d}</td>"
                f"<td style='text-align:right;'><a href='?product_id={pcode}' target='_self'>Open</a></td>"
                f"</tr>"
            )

            mobile_cards_html.append(
                f"<div class='pb-reg-card'>"
                f"<div style='display:flex;justify-content:space-between;align-items:center;gap:0.5rem;'>"
                f"<div style='display:flex;align-items:center;gap:0.65rem;min-width:0;'>{thumb}"
                f"<div style='min-width:0;'><div style='font-weight:600;font-size:0.92rem;overflow-wrap:anywhere;'>{pname}</div>"
                f"<div style='font-size:0.77rem;color:var(--pb-muted);'>{brand} · <span class='pb-mono'>{pcode}</span></div></div></div>"
                f"{st_b}</div>"
                f"<div class='pb-reg-card-foot'><span class='pb-mono'>{serial}</span>"
                f"<a class='pb-link' href='?product_id={pcode}' target='_self'>Open Passport</a></div>"
                f"</div>"
            )

        if view_mode == "Grid":
            grid_cols = st.columns(3)
            for idx, u in enumerate(units):
                with grid_cols[idx % 3]:
                    with st.container(border=True):
                        pcode = html.escape(str(u.get("product_code")))
                        pname = html.escape(str(u["product_name"]))
                        brand = html.escape(str(u["brand_name"]))
                        serial = html.escape(str(u["serial_number"]))
                        is_demo = str(u.get("product_code", "")).startswith("PKB-DEMO-")
                        ai_ok = int(u.get("ai_supported") or 0) == 1
                        demo_tag = f" {render_badge('Demo', 'info')}" if is_demo else ""
                        ai_tag = render_badge("AI Ready" if ai_ok else "Not trained", "success" if ai_ok else "neutral")
                        st_b = render_badge(str(u["status"]).title(), "success" if u["status"] == "active" else "danger")
                        thumb = thumbnail_html(str(u.get("primary_image_path") or ""), str(u["product_name"]), size=56)
                        st.markdown(
                            html_block(
                                f"<div style='display:flex;gap:0.75rem;align-items:center;'>{thumb}"
                                f"<div style='min-width:0;'><div style='font-weight:600;font-size:0.94rem;color:var(--pb-text);'>{pname}</div>"
                                f"<div style='font-size:0.77rem;color:var(--pb-muted);'>{brand} · <span class='pb-mono'>{pcode}</span></div>"
                                f"<div style='margin-top:0.35rem;display:flex;gap:0.3rem;flex-wrap:wrap;'>{st_b}{ai_tag}{demo_tag}</div></div></div>"
                                f"<div style='margin-top:0.65rem;display:flex;justify-content:space-between;align-items:center;font-size:0.78rem;color:var(--pb-muted);'>"
                                f"<span class='pb-mono'>{serial}</span>"
                                f"<a href='?product_id={pcode}' target='_self' style='font-weight:600;'>Open</a></div>"
                            ),
                            unsafe_allow_html=True,
                        )
        else:
            st.markdown(
                html_block(
                    f"""
                    <div class="pb-desktop-table pb-table-wrap">
                        <table class="pb-table">
                            <thead>
                                <tr><th>Product</th><th>Serial</th><th>Batch</th><th>NFC</th><th>QR</th><th>Status</th><th>Registered</th><th></th></tr>
                            </thead>
                            <tbody>{"".join(rows_html)}</tbody>
                        </table>
                    </div>
                    <div class="pb-mobile-cards">{"".join(mobile_cards_html)}</div>
                    """
                ),
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
        p_l, p_m, p_r, p_e = st.columns([0.85, 1.5, 0.85, 1], vertical_alignment="center")
        with p_l:
            if st.button("Previous", disabled=(curr_page <= 1), key="reg_prev", width="stretch"):
                st.session_state["reg_page"] = curr_page - 1
                st.rerun()
        with p_m:
            st.caption(f"Page {curr_page} of {total_pages} · {total_count} product(s)")
        with p_r:
            if st.button("Next", disabled=(curr_page >= total_pages), key="reg_next", width="stretch"):
                st.session_state["reg_page"] = curr_page + 1
                st.rerun()
        with p_e:
            all_rows, _ = identity.list_registry_units(
                search=search, brand_filter=brand_filter, category_filter=cat_filter, status_filter=status_filter, page=1, page_size=5000
            )
            export_rows = [
                {
                    "product_code": r.get("product_code"),
                    "product_name": r.get("product_name"),
                    "brand_name": r.get("brand_name"),
                    "serial_number": r.get("serial_number"),
                    "batch_number": r.get("batch_number"),
                    "nfc_card": r.get("nfc_card_number") if is_admin else mask_nfc_number(r.get("nfc_card_number") or ""),
                    "qr_status": r.get("qr_status"),
                    "status": r.get("status"),
                    "registered_at": r.get("registered_at"),
                }
                for r in all_rows
            ]
            st.download_button("Export CSV", db.export_table_csv(export_rows).encode("utf-8"), "pakbrand_registry.csv", "text/csv", width="stretch")

        with st.expander("Quick actions"):
            lbl_map = {f"{u['product_code']} — {u['product_name']}": u for u in units}
            sel = lbl_map[st.selectbox("Select product", list(lbl_map.keys()), key="reg_pick")]
            assets = identity.generate_and_store_card_assets(sel)
            a1, a2, a3, a4 = st.columns(4)
            with a1:
                if open_product_page and st.button("Open Passport", type="primary", width="stretch", key="reg_open"):
                    open_product_page(sel["product_code"])
            with a2:
                st.download_button("Card PDF", assets["card_pdf"], f"PakBrand_Card_{sel['product_code']}.pdf", "application/pdf", width="stretch")
            with a3:
                st.download_button("QR PNG", assets["qr_png"], f"PakBrand_QR_{sel['product_code']}.png", "image/png", width="stretch")
            with a4:
                if is_admin:
                    if sel["status"] == "active":
                        with st.container(key="reg_revoke_wrap"):
                            if st.button("Revoke", width="stretch", key="reg_rev"):
                                db.update_unit_status(
                                    int(sel["unit_id"]),
                                    "revoked",
                                    reason="Registry revocation",
                                    actor_username=str(st.session_state["auth_user"]["username"]),
                                )
                                st.rerun()
                    else:
                        if st.button("Reactivate", width="stretch", key="reg_react"):
                            db.update_unit_status(
                                int(sel["unit_id"]),
                                "active",
                                actor_username=str(st.session_state["auth_user"]["username"]),
                            )
                            st.rerun()
