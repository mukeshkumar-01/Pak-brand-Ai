"""Digital Authentication Cards gallery (ISO/IEC 7810 ID-1) — embedded in Product Registry."""

from __future__ import annotations

import base64
from typing import Callable, Dict

import streamlit as st

from services.card_service import generate_printable_html
from services.identity_service import IdentityService
from ui.components import render_badge, render_empty_state, render_page_header


def _b64(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def render_digital_cards(
    identity: IdentityService,
    palette: Dict[str, str],
    open_product_page: Callable[[str], None],
    embedded: bool = False,
) -> None:
    if not embedded:
        render_page_header("Authentication Cards")

    units, total = identity.list_registry_units(page=1, page_size=200)
    if not units:
        render_empty_state("No cards yet", "Add a product to generate its ID-1 card.", "credit_card")
        return

    search = st.text_input("Search", placeholder="Product ID, name, or serial", label_visibility="collapsed", key="dc_q")
    if search.strip():
        q = search.strip().lower()
        units = [
            u for u in units
            if q in str(u.get("product_code", "")).lower()
            or q in str(u.get("product_name", "")).lower()
            or q in str(u.get("serial_number", "")).lower()
        ]
    if not units:
        render_empty_state("No matching cards", "", "credit_card")
        return

    label_map = {f"{u['product_code']} — {u['product_name']}": u for u in units}
    unit = label_map[st.selectbox("Product card", list(label_map.keys()), key="dc_picker")]
    assets = identity.generate_and_store_card_assets(unit)

    cf, cb = st.columns(2)
    with cf:
        st.image(assets["front_png"], caption="Front", width="stretch")
    with cb:
        st.image(assets["back_png"], caption="Back", width="stretch")

    d1, d2, d3, d4, d5 = st.columns(5)
    with d1:
        st.download_button("PDF", assets["card_pdf"], f"PakBrand_Card_{unit['product_code']}.pdf", "application/pdf", type="primary", width="stretch")
    with d2:
        st.download_button("Front PNG", assets["front_png"], f"{unit['product_code']}_Front.png", "image/png", width="stretch")
    with d3:
        st.download_button("Back PNG", assets["back_png"], f"{unit['product_code']}_Back.png", "image/png", width="stretch")
    with d4:
        st.download_button("QR SVG", assets["qr_svg"], f"PakBrand_QR_{unit['product_code']}.svg", "image/svg+xml", width="stretch")
    with d5:
        html_bytes = generate_printable_html(
            title=f"PakBrand Card — {unit['product_code']}",
            image_data_urls=[("Front", _b64(assets["front_png"])), ("Back", _b64(assets["back_png"]))],
        )
        st.download_button("Print", html_bytes, f"Print_{unit['product_code']}.html", "text/html", width="stretch")

    st.markdown(f"Status: {render_badge(unit['status'].title(), 'success' if unit['status'] == 'active' else 'danger')} · {len(units)} of {total} card(s)", unsafe_allow_html=True)
    if st.button("Open Product Passport", key="dc_open_p"):
        open_product_page(unit["product_code"])
