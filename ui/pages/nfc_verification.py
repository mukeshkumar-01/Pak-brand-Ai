"""NFC Simulation Mode demonstration tab (embedded inside NFC Scanner)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Optional

import pandas as pd
import streamlit as st
from PIL import Image

from config.settings import SUPPORTED_IMAGE_EXTENSIONS
from services.ai_engine import PakBrandAIEngine
from services.database import DatabaseService
from services.decision_engine import DecisionInput, evaluate_verification
from services.nfc_service import NFCSimulationService
from ui.components import (
    render_admin_auth_gate,
    render_decision_banner,
    render_empty_state,
    render_factor_card,
    render_nfc_simulation_banner,
    render_page_header,
)


def render_nfc_verification(
    db: DatabaseService,
    nfc_service: NFCSimulationService,
    ai_engine: Optional[PakBrandAIEngine],
    palette: Dict[str, str],
    embedded: bool = False,
) -> None:
    if not embedded:
        render_page_header("NFC Simulation")
    render_nfc_simulation_banner()

    tab_eval, tab_reg, tab_list = st.tabs(["Test Scenario", "Register Tag (Admin)", "Registered Tags"])

    with tab_eval:
        tags = nfc_service.list_tags()
        tag_opts = ["Enter manually"] + [f"{t['tag_reference']} — {t['ai_class_name']}" for t in tags]
        picked = st.selectbox("Tag", tag_opts, key="nfc_pick")
        tag_ref = picked.split(" — ")[0].strip() if picked != "Enter manually" else st.text_input("Tag reference", placeholder="NFC-SIM-001", key="nfc_manual_ref")
        scen_map = {
            "Normal lookup": "normal",
            "Invalid tag": "invalid",
            "Mismatched product": "mismatch",
            "Unavailable reader": "unavailable",
        }
        scenario = scen_map[st.selectbox("Scenario", list(scen_map.keys()), key="nfc_sim_scenario")]
        qr_unreadable = st.checkbox("Simulate unreadable QR", value=True, key="nfc_qr_unreadable")
        ai_photo = st.file_uploader("Optional product photo", type=list(SUPPORTED_IMAGE_EXTENSIONS), key="nfc_ai_photo")

        if st.button("Run simulation", type="primary", width="stretch"):
            visual_status, detected_class = "Unknown Product", "Unknown Product"
            det_conf = sim_score = thr_used = margin = None
            if ai_photo is not None and ai_engine is not None:
                try:
                    vr = ai_engine.verify_image(Image.open(ai_photo), compute_gradcam=False)
                    visual_status, detected_class = vr.visual_status, vr.detected_class
                    det_conf, sim_score, thr_used, margin = vr.detection_confidence, vr.similarity, vr.threshold, vr.similarity_margin
                except Exception:
                    st.error("Invalid product image.")
                    return

            nfc_res = nfc_service.verify_simulated_tag(
                tag_reference=tag_ref,
                scenario=scenario,
                expected_class=detected_class if ai_photo is not None else None,
            )
            qr_status = "Unreadable QR" if qr_unreadable else "Not Provided"
            db_status = "Not Checked"
            serial_val, unit_id = "", None
            if nfc_res.tag_record:
                serial_val = str(nfc_res.tag_record["serial_number"])
                unit_id = int(nfc_res.tag_record["product_unit_id"])
                db_status = "Active Record" if nfc_res.tag_record["unit_status"] == "active" else "Revoked"

            eff_class = detected_class if ai_photo is not None else (nfc_res.tag_record["ai_class_name"] if nfc_res.tag_record else "Unknown Product")
            dec = evaluate_verification(
                DecisionInput(
                    detected_class=eff_class,
                    visual_status=visual_status if ai_photo is not None else "Unknown Product",
                    qr_status=qr_status,
                    nfc_status=nfc_res.status,
                    database_status=db_status,
                )
            )
            _, ver_uid = db.log_verification(
                {
                    "product_unit_id": unit_id,
                    "serial_number": serial_val,
                    "detected_class": detected_class if ai_photo is not None else "Not Scanned",
                    "detection_confidence": det_conf,
                    "visual_similarity": sim_score,
                    "threshold_used": thr_used,
                    "similarity_margin": margin,
                    "visual_status": visual_status if ai_photo is not None else "Not Scanned",
                    "qr_status": qr_status,
                    "nfc_status": nfc_res.status,
                    "database_status": db_status,
                    "decision_code": dec.decision_code,
                    "decision_label": dec.decision_label,
                    "severity": dec.severity,
                    "explanation": dec.explanation,
                    "verified_by": "nfc_simulation",
                    "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
            )
            render_decision_banner(dec.decision_label, dec.explanation, dec.severity, f"SIM · {ver_uid}")
            c1, c2 = st.columns(2)
            with c1:
                render_factor_card("NFC (Simulated)", nfc_res.status, nfc_res.message, "warning" if nfc_res.matched else "danger")
            with c2:
                render_factor_card("QR Fallback", qr_status, "", "warning" if qr_unreadable else "neutral")

    with tab_reg:
        admin_user = render_admin_auth_gate(db, key_prefix="nfc_reg")
        if admin_user is not None:
            units = db.list_registered_units(limit=200)
            if not units:
                render_empty_state("No products yet", "Add a product first.", "package")
            else:
                with st.form("nfc_bind_form"):
                    u_map = {f"{u['serial_number']} — {u['product_name']}": int(u["unit_id"]) for u in units}
                    chosen = st.selectbox("Product unit", list(u_map.keys()))
                    custom_ref = st.text_input("Tag reference (optional)", placeholder="NFC-SIM-001")
                    tag_st = st.selectbox("Status", ["active", "unavailable", "revoked"])
                    if st.form_submit_button("Register tag", type="primary"):
                        try:
                            rec = nfc_service.register_simulated_tag(product_unit_id=u_map[chosen], tag_reference=custom_ref.strip() or None, status=tag_st)
                            st.success(f"Registered `{rec['tag_reference']}`.")
                        except Exception as exc:
                            st.error(str(exc))

    with tab_list:
        tags = nfc_service.list_tags()
        if not tags:
            render_empty_state("No simulated tags", "", "nfc")
        else:
            df = pd.DataFrame(tags)[["tag_reference", "serial_number", "product_name", "nfc_tag_status"]]
            st.dataframe(df, width="stretch", hide_index=True)
