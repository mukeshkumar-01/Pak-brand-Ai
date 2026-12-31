"""Verify Product — flagship multi-factor scanning workspace with real YOLOv8n + MobileNetV3 inference."""

from __future__ import annotations

import hashlib
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

from config.settings import MAX_UPLOAD_MB, SUPPORTED_IMAGE_EXTENSIONS, UPLOADS_DIR, get_app_base_url
from services.ai_engine import PakBrandAIEngine
from services.database import DatabaseService
from services.decision_engine import DecisionInput, evaluate_verification
from services.identity_service import IdentityService
from services.nfc_service import NFCSimulationService
from services.qr_service import QRAuthService
from services.report_service import generate_verification_pdf
from ui.components import (
    render_decision_banner,
    render_empty_state,
    render_nfc_simulation_banner,
    render_page_header,
    render_step_indicator,
    render_verification_checklist,
)
from ui.theme import style_plotly_fig


def _save_evidence_image(img: Image.Image) -> str:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=88)
    raw = buf.getvalue()
    digest = hashlib.sha256(raw).hexdigest()[:12]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = UPLOADS_DIR / f"verify_{stamp}_{digest}.jpg"
    path.write_bytes(raw)
    return str(path)


def _clear_result() -> None:
    st.session_state.pop("last_verification", None)


def _reset_session() -> None:
    st.session_state["vp_session_nonce"] = int(st.session_state.get("vp_session_nonce", 0)) + 1
    for key in ("last_verification", "vp_current_img_digest", "vp_qr_text", "vp_nfc_ref"):
        st.session_state.pop(key, None)
    for k in list(st.session_state.keys()):
        if k.startswith("det_preview_"):
            st.session_state.pop(k, None)


def _qr_badge_kind(qr_status: str) -> str:
    if qr_status == "Valid Signed QR":
        return "success"
    if qr_status in ("Invalid QR Signature", "Malformed QR Payload", "External URL Blocked"):
        return "danger"
    if qr_status == "Unreadable QR":
        return "warning"
    return "neutral"


def _nfc_badge_kind(nfc_status: str) -> str:
    if nfc_status == "Simulated NFC Match":
        return "warning"
    if "Invalid" in nfc_status or "Mismatch" in nfc_status or "Revoked" in nfc_status:
        return "danger"
    if nfc_status == "Unavailable":
        return "warning"
    return "neutral"


def render_verify_product(
    db: DatabaseService,
    qr_service: QRAuthService,
    nfc_service: NFCSimulationService,
    ai_engine: Optional[PakBrandAIEngine],
    ai_error: Optional[str],
    palette: Dict[str, str],
) -> None:
    nonce = int(st.session_state.get("vp_session_nonce", 0))
    render_page_header("Verify Product", "Check packaging visuals alongside optional QR and NFC identity.")

    if ai_engine is None:
        st.error(ai_error or "Verification engine unavailable.")
        return

    prefill_tok = st.session_state.pop("prefill_verify_qr_token", "")
    if prefill_tok:
        st.session_state[f"vp_qr_mode_{nonce}"] = "Paste link / token"
        st.session_state[f"vp_qr_manual_{nonce}"] = prefill_tok

    res = st.session_state.get("last_verification")
    has_factor = bool(st.session_state.get(f"vp_qr_manual_{nonce}") or st.session_state.get(f"vp_use_nfc_{nonce}"))
    active_step = 2 if res else (1 if has_factor else 0)
    render_step_indicator(["Product Image", "QR / NFC Evidence", "Decision"], active_step)

    col_left, col_right = st.columns([1.08, 1], gap="large")

    product_pil: Optional[Image.Image] = None
    raw_digest = ""
    selected_box_idx = 0
    dets: List[Any] = []
    qr_pil: Optional[Image.Image] = None
    qr_mode = "None"
    qr_text_manual = ""
    qr_unreadable = False
    use_nfc = False
    nfc_ref_input = ""
    nfc_scenario = "normal"
    compute_gradcam = True
    conf_override = float(ai_engine.conf_threshold)

    with col_left:
        with st.container(border=True):
            src_mode = st.radio(
                "Input source",
                ["Upload image", "Camera"],
                horizontal=True,
                label_visibility="collapsed",
                key=f"vp_src_{nonce}",
            )
            uploaded = (
                st.file_uploader(
                    "Product image",
                    type=list(SUPPORTED_IMAGE_EXTENSIONS),
                    key=f"vp_img_{nonce}",
                )
                if src_mode == "Upload image"
                else st.camera_input("Capture product photo", key=f"vp_cam_{nonce}")
            )

            if uploaded is not None:
                raw_bytes = uploaded.getvalue()
                if len(raw_bytes) == 0:
                    st.error("Empty file uploaded. Choose a valid image.")
                elif len(raw_bytes) > MAX_UPLOAD_MB * 1024 * 1024:
                    st.error(f"Image exceeds {MAX_UPLOAD_MB} MB limit.")
                else:
                    raw_digest = hashlib.sha256(raw_bytes).hexdigest()
                    # Prevent stale results when user uploads a different product image
                    if st.session_state.get("vp_current_img_digest") not in (None, raw_digest):
                        _clear_result()
                    st.session_state["vp_current_img_digest"] = raw_digest
                    try:
                        product_pil = ai_engine.preprocess_image(Image.open(io.BytesIO(raw_bytes)))
                    except Exception:
                        st.error("Unreadable or corrupted image file.")

            if product_pil is not None:
                conf_val = float(st.session_state.get(f"vp_conf_{nonce}", ai_engine.conf_threshold))
                img_hash = hashlib.md5(
                    (raw_digest + f"|{product_pil.size}|{conf_val}").encode("utf-8")
                ).hexdigest()
                ck = f"det_preview_{img_hash}"
                if ck not in st.session_state:
                    with st.spinner("Scanning image for products..."):
                        st.session_state[ck] = ai_engine.detect_products(product_pil, conf_override=conf_val)
                dets = st.session_state[ck]

                if len(dets) > 1:
                    labels = [f"Box {d.index + 1}: {d.class_name} ({d.confidence * 100:.0f}%)" for d in dets]
                    pick = st.selectbox("Multiple products detected — choose one", labels, key=f"vp_box_{nonce}")
                    selected_box_idx = labels.index(pick)
                    if res and res.get("selected_box_idx") != selected_box_idx:
                        _clear_result()
                    st.image(
                        ai_engine.annotate_image(product_pil, dets, selected_index=selected_box_idx),
                        width="stretch",
                    )
                elif len(dets) == 1:
                    st.image(ai_engine.annotate_image(product_pil, dets, selected_index=0), width="stretch")
                else:
                    st.image(product_pil, width="stretch")
                    st.info("No supported product detected yet. You can still run verification or adjust Scan settings.")

            # Optional QR / NFC accordion
            with st.expander("Add QR or NFC evidence (optional)", expanded=bool(prefill_tok)):
                qr_mode = st.radio(
                    "QR code",
                    ["None", "Upload QR", "Camera QR", "Paste link / token"],
                    horizontal=True,
                    key=f"vp_qr_mode_{nonce}",
                )
                if qr_mode == "Upload QR":
                    qf = st.file_uploader("QR image", type=list(SUPPORTED_IMAGE_EXTENSIONS), key=f"vp_qr_up_{nonce}")
                    if qf is not None:
                        try:
                            qr_pil = Image.open(qf)
                            with st.container(key="qr_box_verify"):
                                st.image(qr_pil, width=150)
                        except Exception:
                            st.error("Invalid QR image.")
                elif qr_mode == "Camera QR":
                    qc = st.camera_input("Scan QR", key=f"vp_qr_cam_{nonce}")
                    if qc is not None:
                        try:
                            qr_pil = Image.open(qc)
                        except Exception:
                            st.error("Invalid camera capture.")
                elif qr_mode == "Paste link / token":
                    qr_text_manual = st.text_area(
                        "Signed URL or token",
                        height=68,
                        placeholder="https://.../?verify=...",
                        key=f"vp_qr_manual_{nonce}",
                    )
                qr_unreadable = st.checkbox("Mark QR as unreadable", key=f"vp_qr_unread_{nonce}")

                use_nfc = st.checkbox("Include simulated NFC check", key=f"vp_use_nfc_{nonce}")
                if use_nfc:
                    render_nfc_simulation_banner()
                    sim_tags = nfc_service.list_tags()
                    tag_opts = ["Enter manually"] + [f"{t['tag_reference']} — {t['ai_class_name']}" for t in sim_tags]
                    picked = st.selectbox("NFC tag", tag_opts, key=f"vp_nfc_pick_{nonce}")
                    if picked != "Enter manually":
                        nfc_ref_input = picked.split(" — ")[0].strip()
                    else:
                        nfc_ref_input = st.text_input("Tag reference", placeholder="NFC-SIM-001", key=f"vp_nfc_ref_{nonce}")
                    scen_map = {
                        "Normal": "normal",
                        "Invalid tag": "invalid",
                        "Mismatch": "mismatch",
                        "Unavailable": "unavailable",
                    }
                    nfc_scenario = scen_map[st.selectbox("Scenario", list(scen_map.keys()), key=f"vp_nfc_sc_{nonce}")]

            with st.expander("Scan settings"):
                compute_gradcam = st.checkbox("Compute Grad-CAM heatmap", value=True, key=f"vp_gc_{nonce}")
                conf_override = st.slider(
                    "Detection confidence threshold",
                    0.10,
                    0.90,
                    float(ai_engine.conf_threshold),
                    0.05,
                    key=f"vp_conf_{nonce}",
                )

            act_run, act_rep = st.columns([2, 1]) if product_pil is not None else (st.container(), None)
            with act_run:
                run_btn = st.button(
                    "Verify Product",
                    type="primary",
                    width="stretch",
                    disabled=(product_pil is None),
                    key=f"vp_run_{nonce}",
                )
            if act_rep is not None:
                with act_rep:
                    if st.button("Replace", type="secondary", width="stretch", key=f"vp_replace_{nonce}"):
                        _reset_session()
                        st.rerun()

    # Execute real inference (YOLOv8n + MobileNetV3 Large cosine kNN + optional Grad-CAM)
    if run_btn and product_pil is not None:
        with st.spinner("Running visual, QR, and registry checks..."):
            visual_res = ai_engine.verify_image(
                product_pil,
                selected_box_index=selected_box_idx,
                compute_gradcam=compute_gradcam,
                conf_override=conf_override,
            )

            qr_status = "Not Provided"
            qr_class = ""
            qr_serial = ""
            qr_message = "No QR code supplied."
            db_status = "Not Checked"
            unit_record: Optional[Dict[str, Any]] = None
            is_duplicate = False
            scan_number = 0

            raw_qr_text: Optional[str] = None
            if qr_unreadable:
                qr_status = "Unreadable QR"
                qr_message = "Marked unreadable."
            elif qr_mode == "Paste link / token" and qr_text_manual.strip():
                raw_qr_text = qr_text_manual.strip()
            elif qr_pil is not None:
                raw_qr_text = qr_service.decode_qr_from_image(qr_pil)
                if not raw_qr_text:
                    qr_status = "Unreadable QR"
                    qr_message = "No readable QR code found in image."

            if raw_qr_text:
                qr_res = qr_service.verify_qr_input(raw_qr_text, allowed_base_url=get_app_base_url(db))
                qr_status = qr_res.status
                qr_message = qr_res.message
                if qr_res.valid and qr_res.payload:
                    ident_svc = IdentityService(db, qr_service)
                    tok_info = ident_svc.check_qr_token_status(str(qr_res.payload.get("nonce", "")))
                    qr_serial = str(qr_res.payload.get("serial", ""))
                    qr_class = str(qr_res.payload.get("cls", ""))
                    if tok_info.get("found") and tok_info.get("status") in ("superseded", "revoked"):
                        qr_status = "Invalid QR Signature"
                        qr_message = f"QR token is {tok_info['status']}."
                    else:
                        unit_record = db.get_unit_by_serial(qr_serial)
                        if unit_record is None:
                            db_status = "Not Found"
                        else:
                            scan_number = db.increment_qr_scan(int(unit_record["unit_id"]))
                            is_duplicate = scan_number > 1
                            db_status = "Revoked" if unit_record["status"] == "revoked" else "Active Record"

            nfc_status = "Not Used"
            nfc_message = "Not checked."
            nfc_class = ""
            if use_nfc:
                nfc_res = nfc_service.verify_simulated_tag(
                    tag_reference=nfc_ref_input,
                    scenario=nfc_scenario,
                    expected_class=visual_res.detected_class,
                    expected_serial=qr_serial or None,
                )
                nfc_status = nfc_res.status
                nfc_message = nfc_res.message
                if nfc_res.tag_record:
                    nfc_class = str(nfc_res.tag_record.get("ai_class_name", ""))
                    if unit_record is None and nfc_status == "Simulated NFC Match":
                        qr_serial = qr_serial or str(nfc_res.tag_record.get("serial_number", ""))
                        db_status = "Active Record" if nfc_res.tag_record.get("unit_status") == "active" else "Revoked"

            decision = evaluate_verification(
                DecisionInput(
                    detected_class=visual_res.detected_class,
                    visual_status=visual_res.visual_status,
                    qr_status=qr_status,
                    qr_class=qr_class,
                    nfc_status=nfc_status,
                    nfc_class=nfc_class,
                    database_status=db_status,
                    is_duplicate_scan=is_duplicate,
                    scan_number=scan_number,
                )
            )

            evidence_path = _save_evidence_image(visual_res.annotated_image or product_pil)
            ts_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            actor = st.session_state.get("auth_user", {}).get("username", "public") if st.session_state.get("auth_user") else "public"
            _, ver_uid = db.log_verification(
                {
                    "product_unit_id": int(unit_record["unit_id"]) if unit_record else None,
                    "serial_number": qr_serial,
                    "detected_class": visual_res.detected_class,
                    "detection_confidence": visual_res.detection_confidence,
                    "visual_similarity": visual_res.similarity,
                    "threshold_used": visual_res.threshold,
                    "similarity_margin": visual_res.similarity_margin,
                    "visual_status": visual_res.visual_status,
                    "qr_status": qr_status,
                    "nfc_status": nfc_status,
                    "database_status": db_status,
                    "decision_code": decision.decision_code,
                    "decision_label": decision.decision_label,
                    "severity": decision.severity,
                    "explanation": decision.explanation,
                    "is_duplicate_scan": is_duplicate,
                    "scan_number": scan_number,
                    "top5_scores": visual_res.top5_scores,
                    "evidence_image_path": evidence_path,
                    "verified_by": actor,
                    "created_at": ts_iso,
                }
            )

            pdf_bytes = generate_verification_pdf(
                verification_uid=ver_uid,
                timestamp=ts_iso,
                detected_class=visual_res.detected_class,
                detection_confidence=visual_res.detection_confidence,
                visual_similarity=visual_res.similarity,
                threshold_used=visual_res.threshold,
                similarity_margin=visual_res.similarity_margin,
                visual_status=visual_res.visual_status,
                qr_status=qr_status,
                nfc_status=nfc_status,
                database_status=db_status,
                decision_label=decision.decision_label,
                severity=decision.severity,
                explanation=decision.explanation,
                reasons=decision.reasons,
                warnings=decision.warnings,
                serial_number=qr_serial,
                product_info=unit_record,
                product_image=visual_res.annotated_image or product_pil,
                heatmap_image=visual_res.gradcam_overlay,
                top5_scores=visual_res.top5_scores,
            )

            st.session_state["last_verification"] = {
                "ver_uid": ver_uid,
                "img_digest": raw_digest,
                "selected_box_idx": selected_box_idx,
                "timestamp": ts_iso,
                "visual_res": visual_res,
                "decision": decision,
                "qr_status": qr_status,
                "qr_message": qr_message,
                "qr_serial": qr_serial,
                "nfc_status": nfc_status,
                "nfc_message": nfc_message,
                "db_status": db_status,
                "scan_number": scan_number,
                "pdf_bytes": pdf_bytes,
                "orig_image": product_pil,
            }
            st.rerun()

    # Right column: Live structured verification checklist
    res = st.session_state.get("last_verification")
    with col_right:
        if not res:
            if product_pil is not None:
                det_summary = (
                    f"{dets[selected_box_idx].class_name} ({dets[selected_box_idx].confidence * 100:.0f}%)"
                    if dets
                    else "Awaiting scan"
                )
                render_verification_checklist(
                    header_title="Ready to Verify",
                    header_badge="Pending",
                    header_badge_kind="neutral",
                    rows=[
                        {"label": "Product Detection", "value": det_summary, "detail": "YOLOv8n localization", "badge": "Ready" if dets else "Check", "badge_kind": "info" if dets else "warning"},
                        {"label": "Packaging Similarity", "value": "Not run yet", "detail": "MobileNetV3 cosine k-NN (k=5)", "badge": "Pending", "badge_kind": "neutral"},
                        {"label": "QR Signature", "value": "Provided" if (qr_mode != "None" or qr_unreadable) else "Not provided", "detail": "Optional Ed25519 verification", "badge": "Optional", "badge_kind": "neutral"},
                        {"label": "NFC Identity", "value": "Simulation enabled" if use_nfc else "Not used", "detail": "Software simulation only", "badge": "Optional", "badge_kind": "neutral"},
                    ],
                )
            else:
                render_empty_state(
                    "Ready to scan",
                    "Upload a clear product photo or use the camera on the left, then click Verify Product.",
                    "scan",
                )
        else:
            vr = res["visual_res"]
            dec = res["decision"]
            vis_tone = "success" if vr.visual_status == "Visual Match" else "danger" if vr.visual_status == "Visual Anomaly" else "info"
            conf_str = f"Detection confidence: {vr.detection_confidence * 100:.1f}%" if vr.detection_confidence is not None else "No supported class detected"
            sim_val_str = f"{vr.similarity:.4f}" if vr.similarity is not None else "—"
            thr_detail = (
                f"Threshold {vr.threshold:.4f} · margin {vr.similarity_margin:+.4f}"
                if vr.threshold is not None and vr.similarity_margin is not None
                else "Not computed"
            )
            db_tone = "success" if res["db_status"] == "Active Record" else "danger" if res["db_status"] == "Revoked" else "neutral"

            render_verification_checklist(
                header_title="Verification Breakdown",
                header_badge=res["ver_uid"][-6:],
                header_badge_kind=dec.severity,
                rows=[
                    {
                        "label": "Detected Product",
                        "value": vr.detected_class,
                        "detail": conf_str,
                        "badge": vr.visual_status,
                        "badge_kind": vis_tone,
                    },
                    {
                        "label": "Packaging Similarity (k=5)",
                        "value": sim_val_str,
                        "detail": thr_detail,
                        "badge": "Above" if (vr.similarity_margin or -1) >= 0 else ("Below" if vr.similarity is not None else "—"),
                        "badge_kind": vis_tone if vr.similarity is not None else "neutral",
                        "similarity": vr.similarity,
                        "threshold": vr.threshold,
                    },
                    {
                        "label": "QR Signature (Ed25519)",
                        "value": res["qr_status"],
                        "detail": res["qr_message"],
                        "badge": "Valid" if res["qr_status"] == "Valid Signed QR" else ("Failed" if _qr_badge_kind(res["qr_status"]) == "danger" else "Missing"),
                        "badge_kind": _qr_badge_kind(res["qr_status"]),
                    },
                    {
                        "label": "Registry Record",
                        "value": res["db_status"],
                        "detail": f"Serial: {res['qr_serial']}" if res["qr_serial"] else "No serial linked",
                        "badge": "Active" if db_tone == "success" else ("Revoked" if db_tone == "danger" else "—"),
                        "badge_kind": db_tone,
                    },
                    {
                        "label": "NFC Check (Simulation)",
                        "value": res["nfc_status"],
                        "detail": res["nfc_message"],
                        "badge": "Sim" if res["nfc_status"] != "Not Used" else "Off",
                        "badge_kind": _nfc_badge_kind(res["nfc_status"]),
                    },
                ],
            )

    # Bottom Decision + actions + progressive disclosure
    if res:
        vr = res["visual_res"]
        dec = res["decision"]
        st.markdown("<div class='pb-divider'></div>", unsafe_allow_html=True)
        render_decision_banner(dec.decision_label, dec.explanation, dec.severity, res["ver_uid"])
        for warn in dec.warnings:
            st.warning(warn)

        a1, a2, _ = st.columns([1.2, 1, 2])
        with a1:
            st.download_button(
                "Download Report (PDF)",
                data=res["pdf_bytes"],
                file_name=f"PakBrand_Report_{res['ver_uid']}.pdf",
                mime="application/pdf",
                type="primary",
                width="stretch",
            )
        with a2:
            if st.button("Verify Another", type="secondary", width="stretch", key=f"vp_reset_{nonce}"):
                _reset_session()
                st.rerun()

        with st.expander("Explainability & Grad-CAM heatmap"):
            im1, im2, im3, im4 = st.columns(4)
            with im1:
                st.image(res["orig_image"], caption="Original", width="stretch")
            with im2:
                if vr.annotated_image is not None:
                    st.image(vr.annotated_image, caption="Detected", width="stretch")
            with im3:
                if vr.gradcam_heatmap is not None:
                    st.image(vr.gradcam_heatmap, caption="Heatmap", width="stretch")
                else:
                    st.caption(vr.gradcam_error or "Heatmap unavailable.")
            with im4:
                if vr.gradcam_overlay is not None:
                    st.image(vr.gradcam_overlay, caption="Overlay", width="stretch")
                else:
                    st.caption("Overlay unavailable.")

        if vr.top5_scores:
            with st.expander("Model details & similarity scores"):
                st.caption(dec.disclaimer)
                fig_t5 = go.Figure(
                    go.Bar(
                        x=[f"Neighbor {i + 1}" for i in range(len(vr.top5_scores))],
                        y=vr.top5_scores,
                        marker=dict(color=palette["brand"], cornerradius=5),
                        text=[f"{v:.3f}" for v in vr.top5_scores],
                        textposition="outside",
                    )
                )
                if vr.threshold is not None:
                    fig_t5.add_hline(
                        y=vr.threshold,
                        line_dash="dash",
                        line_color=palette["warning"],
                        annotation_text=f"Threshold ({vr.threshold:.3f})",
                    )
                fig_t5.update_layout(height=250, margin=dict(l=8, r=8, t=24, b=8), yaxis=dict(range=[0, 1.1]))
                st.plotly_chart(style_plotly_fig(fig_t5, palette), width="stretch", config={"displayModeBar": False})
                if vr.mean_top5_all_classes:
                    df_all = pd.DataFrame(
                        sorted(vr.mean_top5_all_classes.items(), key=lambda x: x[1], reverse=True),
                        columns=["Class", "Mean Top-5 Cosine Similarity"],
                    )
                    st.dataframe(df_all, width="stretch", hide_index=True)
