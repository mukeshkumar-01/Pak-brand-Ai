"""Verification History — searchable audit log, detail inspection, mobile cards, and PDF export."""

from __future__ import annotations

import html
import json
from typing import Dict

import pandas as pd
import streamlit as st

from config.settings import get_supported_classes
from services.database import DatabaseService
from services.report_service import generate_verification_pdf
from ui.components import (
    format_decision_short,
    render_badge,
    render_empty_state,
    render_kv_list,
    render_page_header,
    short_uid,
)
from ui.theme import html_block


def render_verification_history(db: DatabaseService, palette: Dict[str, str]) -> None:
    render_page_header("Verification History", "Inspect past scans, filter outcomes, and download PDF reports.")
    tab_logs, tab_susp = st.tabs(["All Scans", "Suspicious Events"])

    with tab_logs:
        c1, c2, c3, c4, c5 = st.columns([1.8, 1.1, 1.0, 0.9, 0.9])
        with c1:
            search = st.text_input("Search", placeholder="ID, serial, product", key="hist_q", label_visibility="collapsed")
        with c2:
            dec_filter = st.selectbox(
                "Decision",
                [
                    "all",
                    "CHECKS_PASSED",
                    "VISUAL_ANOMALY",
                    "INVALID_QR",
                    "INVALID_NFC_URL",
                    "REVOKED_SERIAL",
                    "PRODUCT_MISMATCH",
                    "UNKNOWN_PRODUCT",
                    "INCOMPLETE_NFC_FALLBACK",
                    "INCOMPLETE",
                ],
                format_func=lambda x: "All outcomes" if x == "all" else format_decision_short(x),
                key="hist_dec",
                label_visibility="collapsed",
            )
        with c3:
            cls_filter = st.selectbox(
                "Product",
                ["all"] + get_supported_classes() + ["Unknown Product", "Not Scanned"],
                format_func=lambda x: "All products" if x == "all" else x,
                key="hist_cls",
                label_visibility="collapsed",
            )
        with c4:
            src_filter = st.selectbox(
                "Records",
                ["all", "real", "demo"],
                format_func=lambda x: {"all": "All records", "real": "Live scans", "demo": "Automated checks"}[x],
                key="hist_src_filter",
                label_visibility="collapsed",
            )
        logs = db.list_verification_logs(search=search, decision_filter=dec_filter, class_filter=cls_filter, limit=500)
        if src_filter == "demo":
            logs = [r for r in logs if str(r.get("verified_by") or "") == "demo_scenario"]
        elif src_filter == "real":
            logs = [r for r in logs if str(r.get("verified_by") or "") != "demo_scenario"]
        with c5:
            if logs:
                st.download_button(
                    "Export CSV",
                    db.export_table_csv(logs).encode("utf-8"),
                    "verification_history.csv",
                    "text/csv",
                    width="stretch",
                )

        if not logs:
            render_empty_state("No matching scans", "Completed verifications will appear here.", "history")
        else:
            rows = []
            mobile_cards = []
            for r in logs[:60]:
                full_uid = str(r["verification_uid"])
                disp_uid = html.escape(short_uid(full_uid))
                prod = html.escape(str(r["detected_class"]))
                serial = html.escape(str(r["serial_number"] or "—"))
                sim_txt = f"{r['visual_similarity']:.3f}" if r["visual_similarity"] is not None else "—"
                methods = []
                if r.get("visual_status") not in ("Not Scanned", "", None):
                    methods.append("AI")
                if r.get("qr_status") not in ("Not Provided", "", None):
                    methods.append("QR")
                if r.get("nfc_status") not in ("Not Used", "", None):
                    methods.append("NFC")
                methods_txt = html.escape(" · ".join(methods) or "—")
                tone = r["severity"] if r["severity"] in ("success", "warning", "danger", "info") else "neutral"
                short_lbl = format_decision_short(str(r.get("decision_code", "")), str(r.get("decision_label", "")))
                badge = render_badge(short_lbl, tone)
                ts = html.escape(str(r["created_at"])[:16].replace("T", " "))

                rows.append(
                    f"<tr>"
                    f"<td class='pb-mono' title='{html.escape(full_uid)}' style='white-space:nowrap;'>{disp_uid}</td>"
                    f"<td style='font-weight:500;'>{prod}</td>"
                    f"<td class='pb-mono' style='color:var(--pb-muted);white-space:nowrap;'>{serial}</td>"
                    f"<td style='color:var(--pb-text-2);white-space:nowrap;'>{methods_txt}</td>"
                    f"<td class='pb-mono'>{sim_txt}</td>"
                    f"<td>{badge}</td>"
                    f"<td class='pb-num' style='color:var(--pb-muted);white-space:nowrap;text-align:right;'>{ts}</td>"
                    f"</tr>"
                )
                mobile_cards.append(
                    f"<div class='pb-reg-card'>"
                    f"<div style='display:flex;justify-content:space-between;align-items:center;gap:0.5rem;'>"
                    f"<div><div style='font-weight:600;font-size:0.9rem;'>{prod}</div>"
                    f"<div class='pb-mono' style='font-size:0.74rem;color:var(--pb-muted);'>{disp_uid} · {methods_txt}</div></div>"
                    f"{badge}</div>"
                    f"<div class='pb-reg-card-foot'><span class='pb-mono'>Sim: {sim_txt}</span><span class='pb-num'>{ts}</span></div>"
                    f"</div>"
                )

            st.markdown(
                html_block(
                    f"""
                    <div class="pb-desktop-table pb-table-wrap">
                        <table class="pb-table">
                            <thead>
                                <tr><th>ID</th><th>Product</th><th>Serial</th><th>Checks</th><th>Similarity</th><th>Result</th><th style="text-align:right;">Time (UTC)</th></tr>
                            </thead>
                            <tbody>{"".join(rows)}</tbody>
                        </table>
                    </div>
                    <div class="pb-mobile-cards">{"".join(mobile_cards)}</div>
                    """
                ),
                unsafe_allow_html=True,
            )

            st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
            with st.expander("Inspect record & download PDF report"):
                l_map = {f"{r['verification_uid']} — {r['detected_class']}": r for r in logs}
                rec = l_map[st.selectbox("Verification record", list(l_map.keys()), key="hist_pick")]
                render_kv_list(
                    [
                        ("Verification ID", str(rec["verification_uid"]), True),
                        ("Timestamp (UTC)", str(rec["created_at"]).replace("T", " "), True),
                        ("Visual Status", str(rec["visual_status"]), False),
                        ("QR Status", str(rec["qr_status"]), False),
                        ("NFC Status", str(rec["nfc_status"]), False),
                        ("Registry Status", str(rec["database_status"]), False),
                        ("Similarity / Threshold", f"{rec['visual_similarity']:.4f} / {rec['threshold_used']:.4f}" if rec["visual_similarity"] is not None and rec["threshold_used"] is not None else "—", True),
                        ("Source", str(rec.get("verified_by") or "—"), True),
                    ]
                )
                st.caption(str(rec.get("explanation") or ""))
                p_info = db.get_unit_by_serial(rec["serial_number"]) if rec.get("serial_number") else None
                try:
                    top5 = json.loads(rec.get("top5_scores_json") or "[]")
                except Exception:
                    top5 = []
                pdf = generate_verification_pdf(
                    verification_uid=rec["verification_uid"],
                    timestamp=rec["created_at"],
                    detected_class=rec["detected_class"],
                    detection_confidence=rec["detection_confidence"],
                    visual_similarity=rec["visual_similarity"],
                    threshold_used=rec["threshold_used"],
                    similarity_margin=rec["similarity_margin"],
                    visual_status=rec["visual_status"],
                    qr_status=rec["qr_status"],
                    nfc_status=rec["nfc_status"],
                    database_status=rec["database_status"],
                    decision_label=format_decision_short(str(rec.get("decision_code", "")), str(rec.get("decision_label", ""))),
                    severity=rec["severity"],
                    explanation=rec["explanation"],
                    serial_number=rec["serial_number"] or "",
                    product_info=p_info,
                    top5_scores=top5,
                )
                st.download_button(
                    "Download PDF Report",
                    pdf,
                    f"PakBrand_Report_{rec['verification_uid']}.pdf",
                    "application/pdf",
                    type="primary",
                )

    with tab_susp:
        alerts = db.list_suspicious_activity(limit=200)
        if not alerts:
            render_empty_state("No suspicious events", "Flagged anomalies, revoked scans, and rejected signatures appear here.", "check_circle")
        else:
            st.download_button("Export CSV", db.export_table_csv(alerts).encode("utf-8"), "suspicious_events.csv", "text/csv")
            df_s = pd.DataFrame(alerts)[["created_at", "event_type", "severity", "serial_number", "detected_class", "description"]]
            st.dataframe(df_s, width="stretch", hide_index=True)
