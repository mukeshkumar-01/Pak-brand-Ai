"""NFC Scanner — NDEF URL verification, manual lookup, simulation demo, and optional PC/SC reader."""

from __future__ import annotations

import html
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Optional

import streamlit as st

from config.settings import get_app_base_url
from services.ai_engine import PakBrandAIEngine
from services.database import DatabaseService
from services.identity_service import IdentityService
from services.nfc_service import NFCSimulationService
from services.pcsc_nfc import get_reader_status, mask_nfc_number, scan_physical_card
from ui.components import (
    render_badge,
    render_decision_banner,
    render_iphone_nfc_instructions,
    render_nfc_simulation_banner,
    render_page_header,
)
from ui.pages.nfc_verification import render_nfc_verification
from ui.theme import ICONS, html_block


def render_nfc_scanner(
    db: DatabaseService,
    identity: IdentityService,
    palette: Dict[str, str],
    open_product_page: Callable[[str], None],
    nfc_service: Optional[NFCSimulationService] = None,
    ai_engine: Optional[PakBrandAIEngine] = None,
) -> None:
    render_page_header("NFC Scanner", "Verify signed NDEF URLs, look up registered tags, or test simulation scenarios.")
    tab_scan, tab_sim = st.tabs(["Scan & Verify", "Simulation Mode"])
    with tab_sim:
        render_nfc_verification(db, nfc_service or NFCSimulationService(db), ai_engine, palette, embedded=True)
    with tab_scan:
        _render_scan_main(db, identity, palette, open_product_page)


def _render_scan_main(
    db: DatabaseService,
    identity: IdentityService,
    palette: Dict[str, str],
    open_product_page: Callable[[str], None],
) -> None:
    is_admin = bool(st.session_state.get("auth_user") and st.session_state["auth_user"].get("role") == "admin")
    mode_map = {
        "NFC URL (NDEF)": "iphone_ndef",
        "Manual lookup": "manual",
        "Simulated tag": "simulated",
        "USB reader": "physical",
    }
    scan_mode = mode_map[
        st.radio("Mode", list(mode_map.keys()), horizontal=True, label_visibility="collapsed", key="nfcs_m")
    ]

    prefill = st.session_state.pop("prefill_nfc_scan", "")
    if prefill:
        st.session_state["nfcs_man_in"] = prefill

    is_waiting = bool(st.session_state.get("nfcs_waiting", False))
    ring_cls = "pb-nfc-ring is-scanning" if is_waiting else "pb-nfc-ring"
    hero_title = (
        "iPhone NDEF URL Verification"
        if scan_mode == "iphone_ndef"
        else "Tag Reference Lookup"
        if scan_mode == "manual"
        else "Simulated Tag Check"
        if scan_mode == "simulated"
        else "USB PC/SC Reader"
    )
    hero_sub = (
        "Opening a signed NFC link checks the registry record only — the browser does not read a physical tag."
        if scan_mode == "iphone_ndef"
        else "Search registered NFC reference identifiers or recorded hardware UIDs."
        if scan_mode == "manual"
        else "Software demonstration mode only — never substitutes for hardware authentication."
        if scan_mode == "simulated"
        else "Requires an attached PC/SC contactless reader with optional pyscard driver."
    )
    st.markdown(
        html_block(
            f'<div class="pb-nfc-hero"><div class="{ring_cls}">{ICONS["nfc"]}</div>'
            f'<div><div style="font-weight:600;font-size:0.94rem;color:var(--pb-text);">{html.escape(hero_title)}</div>'
            f'<div style="font-size:0.81rem;color:var(--pb-muted);">{html.escape(hero_sub)}</div></div></div>'
        ),
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        if scan_mode == "iphone_ndef":
            url_in = st.text_input(
                "NFC verification URL or token",
                placeholder=f"{get_app_base_url(db)}/?nfc=...",
                key="nfcs_url_in",
            )
            if st.button("Verify NFC URL", type="primary", width="stretch", key="nfcs_url_btn"):
                if not url_in.strip():
                    st.warning("Paste a signed NFC URL or N1 token.")
                else:
                    v = identity.resolve_nfc_token_url(
                        url_in.strip(),
                        allowed_base_url=get_app_base_url(db),
                        increment_scan=True,
                    )
                    st.session_state["nfcs_url_res"] = v
                    u_obj = v.get("unit")
                    db.log_verification(
                        {
                            "product_unit_id": int(u_obj["unit_id"]) if u_obj else None,
                            "serial_number": u_obj["serial_number"] if u_obj else "",
                            "detected_class": "Not Scanned",
                            "visual_status": "Not Scanned",
                            "qr_status": "Not Provided",
                            "nfc_status": "Valid Signed NFC URL" if v["passed"] else f"NFC {v['status'].title()}",
                            "database_status": "Active Record" if (u_obj and u_obj["status"] == "active") else ("Revoked" if u_obj else "Not Found"),
                            "decision_code": "INCOMPLETE" if v["passed"] else "INVALID_NFC_URL",
                            "decision_label": "NFC URL Valid" if v["passed"] else "NFC Rejected",
                            "severity": "warning" if v["passed"] else "danger",
                            "explanation": str(v["message"]),
                            "is_duplicate_scan": int(v.get("scan_count") or 0) > 1,
                            "scan_number": int(v.get("scan_count") or 0),
                            "verified_by": "nfc_scanner_url",
                        }
                    )
            if st.session_state.get("nfcs_url_res"):
                ur = st.session_state["nfcs_url_res"]
                if ur["passed"] and ur.get("unit"):
                    render_decision_banner("NFC URL Valid", str(ur["message"]), "warning", "Registry Check")
                    if st.button("Open Passport", type="primary", key="nfcs_u_open"):
                        open_product_page(ur["unit"]["product_code"])
                else:
                    render_decision_banner("NFC URL Rejected", str(ur["message"]), "danger", "Invalid")
            render_iphone_nfc_instructions()

        elif scan_mode == "manual":
            mid = st.text_input("NFC reference or UID", placeholder="PKB-NFC-000001 or SIM-NFC-000001", key="nfcs_man_in")
            if st.button("Look up", type="primary", width="stretch", key="nfcs_man_btn"):
                st.session_state["nfcs_last_id"] = mid.strip()
                st.session_state["nfcs_last_ts"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        elif scan_mode == "simulated":
            render_nfc_simulation_banner()
            sim_rows = db.list_simulated_nfc_cards(limit=100)
            if sim_rows:
                opts = [f"{r['card_number']} ({r['status']})" for r in sim_rows]
                picked = st.selectbox("Simulated card", opts, key="nfcs_sim_p")
                if st.button("Simulate tap", type="primary", width="stretch", key="nfcs_sim_b"):
                    st.session_state["nfcs_last_id"] = picked.split(" (")[0].strip()
                    st.session_state["nfcs_last_ts"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            else:
                st.caption("No simulated NFC cards registered yet. Register one via Add Product or the Simulation Mode tab.")

        else:
            rs = get_reader_status()
            st.caption(f"Reader status: {'Connected' if rs.connected else 'Not connected'}")
            if rs.connected:
                r_idx = st.selectbox("Reader", range(len(rs.readers)), format_func=lambda i: rs.readers[i])
                if st.button("Wait for card tap", type="primary", width="stretch"):
                    st.session_state["nfcs_waiting"] = True
                    with st.spinner("Waiting for contactless card..."):
                        outcome = scan_physical_card(reader_index=r_idx, timeout_seconds=8.0)
                    st.session_state["nfcs_waiting"] = False
                    if outcome.ok:
                        st.session_state["nfcs_last_id"] = outcome.card_number or outcome.card_uid or ""
                        st.session_state["nfcs_last_ts"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                    else:
                        st.warning(outcome.message)
            else:
                st.info("No USB NFC reader attached. Use NFC URL or Manual lookup.")

    target_id = st.session_state.get("nfcs_last_id", "")
    if target_id and scan_mode != "iphone_ndef":
        res = identity.lookup_nfc_card(target_id)
        status, card, unit = res["status"], res.get("card"), res.get("unit")
        if status == "registered" and unit:
            with st.container(border=True):
                c1, c2 = st.columns([0.85, 2], vertical_alignment="center")
                with c1:
                    if unit.get("primary_image_path") and Path(unit["primary_image_path"]).is_file():
                        st.image(unit["primary_image_path"], width="stretch")
                with c2:
                    c_disp = card["card_number"] if is_admin else mask_nfc_number(card["card_number"])
                    st.markdown(
                        html_block(
                            f'<div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.35rem;">'
                            f'<strong style="font-size:1.02rem;color:var(--pb-text);">{html.escape(str(unit["product_name"]))}</strong>'
                            f'{render_badge(str(unit["status"]).title(), "success" if unit["status"] == "active" else "danger")}</div>'
                        ),
                        unsafe_allow_html=True,
                    )
                    st.caption(f"{unit['product_code']} · {c_disp} ({card['mode']})")
                    if st.button("Open Passport", type="primary", key="nfcs_res_open"):
                        open_product_page(unit["product_code"])
        elif status == "revoked":
            render_decision_banner("NFC Card Revoked", "This NFC identity has been revoked.", "danger", "Revoked")
        elif status == "disabled":
            render_decision_banner("NFC Card Disabled", "This NFC identity is currently disabled.", "warning", "Disabled")
        else:
            render_decision_banner("Tag Not Found", str(res["message"]), "danger", "Unrecognized")
