"""QR Scanner — camera, upload, signed link paste, and serial lookup."""

from __future__ import annotations

import html
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Optional

import streamlit as st
from PIL import Image

from config.settings import SUPPORTED_IMAGE_EXTENSIONS, get_app_base_url
from services.ai_engine import PakBrandAIEngine
from services.database import DatabaseService
from services.identity_service import IdentityService
from services.qr_service import QRAuthService
from ui.components import render_badge, render_decision_banner, render_page_header
from ui.theme import html_block


def render_qr_scanner(
    db: DatabaseService,
    identity: IdentityService,
    qr_service: QRAuthService,
    ai_engine: Optional[PakBrandAIEngine],
    palette: Dict[str, str],
    navigate_to: Callable[[str], None],
    open_product_page: Callable[[str], None],
) -> None:
    render_page_header("QR Scanner", "Verify Ed25519-signed QR codes via image upload, camera, or link.")
    base_url = get_app_base_url(db)

    mode = st.radio(
        "Scan method",
        ["Upload image", "Camera", "Paste link / token", "Serial lookup"],
        horizontal=True,
        label_visibility="collapsed",
        key="qrs_mode",
    )

    qr_img: Optional[Image.Image] = None
    pasted = ""
    serial_in = ""

    with st.container(border=True):
        if mode == "Upload image":
            f = st.file_uploader("QR code image", type=list(SUPPORTED_IMAGE_EXTENSIONS), key="qrs_up")
            if f is not None:
                try:
                    qr_img = Image.open(f)
                    with st.container(key="qr_box_scan"):
                        st.image(qr_img, caption="QR Preview", width=200)
                except Exception:
                    st.error("Invalid image file.")
        elif mode == "Camera":
            cam = st.camera_input("Scan QR code", key="qrs_cam")
            if cam is not None:
                try:
                    qr_img = Image.open(cam)
                except Exception:
                    st.error("Invalid camera capture.")
        elif mode == "Paste link / token":
            pasted = st.text_area(
                "Verification URL or signed token",
                placeholder=f"{base_url}/?verify=...",
                height=80,
                key="qrs_paste",
            )
        else:
            st.caption("Registry lookup only — does not validate a cryptographic signature.")
            serial_in = st.text_input("Serial number or Product ID", placeholder="PKB-SN-2026-000001", key="qrs_serial")

        go = st.button(
            "Verify QR" if mode != "Serial lookup" else "Look up product",
            type="primary",
            width="stretch",
            key="qrs_go",
        )

    if go:
        if mode == "Serial lookup":
            q = serial_in.strip()
            if not q:
                st.warning("Enter a serial number or product ID.")
                return
            unit = identity.get_full_product_view(serial_number=q) or identity.get_full_product_view(product_code=q)
            if not unit:
                st.error("No matching product record found.")
                return
            st.session_state["qrs_result"] = {
                "kind": "lookup",
                "unit": unit,
                "message": "Registry lookup matched a record. Scan the signed QR code to validate its signature.",
            }
        else:
            raw = pasted.strip() if mode == "Paste link / token" else None
            if qr_img is not None:
                raw = qr_service.decode_qr_from_image(qr_img)
                if not raw:
                    st.error("No readable QR code found in the image.")
                    return
            if not raw:
                st.warning("Provide a QR image, camera capture, or verification link.")
                return

            qr_res = qr_service.verify_qr_input(raw, allowed_base_url=base_url)
            tok_info: Dict = {}
            unit = None
            passed = False
            msg = qr_res.message
            scan_no = 0
            if qr_res.valid and qr_res.payload:
                tok_info = identity.check_qr_token_status(str(qr_res.payload.get("nonce", "")))
                sv = str(qr_res.payload.get("serial", ""))
                pv = str(qr_res.payload.get("pid", ""))
                unit = identity.get_full_product_view(serial_number=sv) or (
                    identity.get_full_product_view(product_code=pv) if pv.startswith("PKB-") else None
                )
                if tok_info.get("found") and tok_info.get("status") == "superseded":
                    msg = "This QR code has been replaced by a newer code."
                elif tok_info.get("found") and tok_info.get("status") == "revoked":
                    msg = "This QR code has been revoked."
                elif unit is None:
                    msg = "No matching product record found in the registry."
                elif unit["status"] == "revoked":
                    msg = "This product record has been revoked."
                else:
                    passed = True
                    scan_no = db.increment_qr_scan(int(unit["unit_id"]))

            db.log_verification(
                {
                    "product_unit_id": int(unit["unit_id"]) if unit else None,
                    "serial_number": unit["serial_number"] if unit else str((qr_res.payload or {}).get("serial", "")),
                    "detected_class": "Not Scanned",
                    "visual_status": "Not Scanned",
                    "qr_status": qr_res.status if not tok_info.get("found") or tok_info.get("status") == "active" else f"QR {tok_info['status'].title()}",
                    "nfc_status": "Not Used",
                    "database_status": "Active Record" if (unit and unit["status"] == "active") else ("Revoked" if unit else "Not Found"),
                    "decision_code": "INVALID_QR" if not qr_res.valid else ("REVOKED_SERIAL" if (unit and unit["status"] == "revoked") or tok_info.get("status") in ("revoked", "superseded") else "INCOMPLETE"),
                    "decision_label": "QR Valid" if passed else "QR Rejected",
                    "severity": "success" if passed else "danger",
                    "explanation": msg,
                    "is_duplicate_scan": scan_no > 1,
                    "scan_number": scan_no,
                    "verified_by": "qr_scanner",
                }
            )
            st.session_state["qrs_result"] = {
                "kind": "qr",
                "passed": passed,
                "qr_res": qr_res,
                "unit": unit,
                "message": msg,
                "scan_no": scan_no,
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            }

    out = st.session_state.get("qrs_result")
    if out:
        unit = out.get("unit")
        if out["kind"] == "lookup":
            render_decision_banner("Record Found", out["message"], "warning", "Lookup Only")
        elif out["passed"]:
            render_decision_banner(
                "Valid Signed QR",
                "Ed25519 signature verified against the trusted key. Run a visual packaging check to complete verification.",
                "warning" if out.get("scan_no", 0) > 1 else "success",
                f"Scan #{out.get('scan_no', 1)}",
            )
            if out.get("scan_no", 0) > 1:
                st.warning(f"Repeated scan (#{out['scan_no']}). Inspect packaging carefully for possible QR copying.")
        else:
            render_decision_banner("QR Rejected", out["message"], "danger", "Invalid")

        if unit:
            with st.container(border=True):
                c1, c2 = st.columns([0.85, 2], vertical_alignment="center")
                with c1:
                    if unit.get("primary_image_path") and Path(unit["primary_image_path"]).is_file():
                        st.image(unit["primary_image_path"], width="stretch")
                with c2:
                    st.markdown(
                        html_block(
                            f'<div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.35rem;flex-wrap:wrap;">'
                            f'<strong style="font-size:1.05rem;color:var(--pb-text);">{html.escape(str(unit["product_name"]))}</strong>'
                            f'{render_badge(str(unit["status"]).title(), "success" if unit["status"] == "active" else "danger")}'
                            f'</div>'
                            f'<div class="pb-mono" style="font-size:0.8rem;color:var(--pb-muted);margin-bottom:0.85rem;">'
                            f'{html.escape(str(unit["product_code"]))} · {html.escape(str(unit["serial_number"]))}</div>'
                        ),
                        unsafe_allow_html=True,
                    )
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("Open Passport", type="primary", width="stretch", key="qrs_open"):
                            open_product_page(unit["product_code"])
                    with b2:
                        if st.button("Verify Packaging", width="stretch", key="qrs_ai"):
                            st.session_state["prefill_verify_qr_token"] = unit.get("verification_url") or ""
                            navigate_to("Verify Product")
