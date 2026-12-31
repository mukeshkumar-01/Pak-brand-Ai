"""Mobile-first public NFC NDEF URL verification view (/?nfc=N1.<id>.<sig>)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

import streamlit as st

from ui.components import render_decision_banner, render_kv_list


def render_nfc_verify_page(
    *,
    result: Dict[str, Any],
    palette: Dict[str, str],
    navigate_to: Callable[[str], None],
    open_product_page: Callable[[str], None],
) -> None:
    passed = bool(result.get("passed"))
    status = str(result.get("status", "invalid"))
    unit = result.get("unit")
    card = result.get("card") or {}
    scan_count = int(result.get("scan_count") or 0)

    tone = "warning" if passed else ("warning" if status in ("unassigned", "disabled") else "danger")
    headline = (
        "Valid NFC URL"
        if passed
        else (
            "NFC Link Replaced"
            if status == "superseded"
            else ("Product Revoked" if status in ("revoked", "unit_revoked") else "Invalid NFC Link")
        )
    )
    code_lbl = "Registry Check" if passed else ("Superseded" if status == "superseded" else "Rejected")

    render_decision_banner(headline, str(result.get("message", "")), tone, code_lbl)
    st.info("Opening a signed NFC link checks the registry record only — it does not prove physical tag hardware authenticity.")

    if passed and scan_count > 1:
        st.warning(f"Repeat tap recorded (#{scan_count}). Visually inspect packaging before trusting.")

    if unit:
        with st.container(border=True):
            img_p = unit.get("primary_image_path", "")
            if img_p and Path(img_p).is_file():
                st.image(img_p, width="stretch")

            nfc_ref = str(card.get("nfc_ref") or card.get("card_number") or "—")
            phys_uid = str(card.get("physical_uid") or "")
            render_kv_list(
                [
                    ("Product", str(unit.get("product_name", "")), False),
                    ("Brand", str(unit.get("brand_name", "")), False),
                    ("Manufacturer", str(unit.get("manufacturer_name", "")), False),
                    ("Serial Number", str(unit.get("serial_number", "")), True),
                    ("NFC Reference", nfc_ref, True),
                    ("Recorded Hardware UID", phys_uid if phys_uid else "Not recorded", True),
                    ("Registry Status", str(unit.get("status", "")).title(), False),
                    ("Taps Recorded", str(scan_count), True),
                ]
            )

        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Verify Packaging", type="primary", width="stretch", key="nfcv_go_ai"):
                st.session_state["prefill_verify_qr_token"] = unit.get("verification_url") or ""
                st.query_params.clear()
                navigate_to("Verify Product")
        with b2:
            if st.button("Open Passport", width="stretch", key="nfcv_open_dp"):
                open_product_page(unit["product_code"])
    else:
        if st.button("Open NFC Scanner", type="primary", width="stretch"):
            st.query_params.clear()
            navigate_to("NFC Scanner")
