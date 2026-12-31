"""TailAdmin V2.0 Dashboard — exact 7/12 (2x2 MetricCards + Bar Chart) & 5/12 (Radial Target Gauge) layout."""

from __future__ import annotations

import html
from typing import Any, Callable, Dict, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from services.database import DatabaseService
from ui.components import (
    render_badge,
    render_empty_state,
    render_kpi_card,
    render_section_title,
)
from ui.theme import style_plotly_fig


def render_dashboard(
    db: DatabaseService,
    palette: Dict[str, str],
    ai_health: Optional[Dict[str, Any]],
    ai_error: Optional[str],
    navigate_to: Callable[[str], None],
) -> None:
    stats = db.get_dashboard_stats()

    # Exact TailAdmin top 12-col split: 7/12 (2x2 MetricCards + Activity Chart) | 5/12 (Radial Gauge Target Card)
    col_l, col_r = st.columns([7, 5])

    with col_l:
        r1c1, r1c2 = st.columns(2)
        with r1c1:
            render_kpi_card(
                "Registered Products",
                f"{stats['total_registered_products']:,}",
                f"{stats['active_units']} active",
                "package",
                tone="neutral",
            )
        with r1c2:
            render_kpi_card(
                "Total Verifications",
                f"{stats['total_verifications']:,}",
                f"{stats['success_rate']:.0f}% pass" if stats["total_verifications"] else "0%",
                "scan",
                tone="success" if stats["passed_verifications"] > 0 else "neutral",
            )

        st.markdown("<div style='height:0.85rem'></div>", unsafe_allow_html=True)

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            render_kpi_card(
                "Checks Passed",
                f"{stats['passed_verifications']:,}",
                "Verified",
                "check_circle",
                tone="success" if stats["passed_verifications"] > 0 else "neutral",
            )
        with r2c2:
            susp_total = int(stats["suspicious_products"]) + int(stats["visual_anomalies"])
            render_kpi_card(
                "Suspicious Scans",
                f"{susp_total:,}",
                "Review" if susp_total > 0 else "Clear",
                "alert",
                tone="danger" if susp_total > 0 else "neutral",
            )

        st.markdown("<div style='height:0.95rem'></div>", unsafe_allow_html=True)

        # TailAdmin MonthlySalesChart-style rounded bar chart card
        with st.container(border=True):
            render_section_title("Verification Activity", "chart")
            if stats["trend"]:
                df_t = pd.DataFrame(stats["trend"])
                fig = go.Figure()
                fig.add_trace(
                    go.Bar(
                        x=df_t["date"],
                        y=df_t["total"],
                        name="Total",
                        marker_color=palette["brand"],
                        marker_line_width=0,
                        width=0.38,
                    )
                )
                fig.add_trace(
                    go.Bar(
                        x=df_t["date"],
                        y=df_t["passed"],
                        name="Passed",
                        marker_color=palette["success"],
                        marker_line_width=0,
                        width=0.38,
                    )
                )
                fig.add_trace(
                    go.Bar(
                        x=df_t["date"],
                        y=df_t["suspicious"],
                        name="Suspicious",
                        marker_color=palette["danger"],
                        marker_line_width=0,
                        width=0.38,
                    )
                )
                fig.update_layout(
                    barmode="group",
                    height=245,
                    margin=dict(l=8, r=8, t=34, b=8),
                    legend=dict(orientation="h", yanchor="bottom", y=1.06, xanchor="left", x=0),
                    xaxis=dict(type="category"),
                    yaxis=dict(rangemode="tozero", dtick=1),
                )
                st.plotly_chart(style_plotly_fig(fig, palette), width="stretch", config={"displayModeBar": False})
            else:
                render_empty_state("No activity yet", "Verify a product to view trends.", "chart")

    with col_r:
        # Exact TailAdmin MonthlyTarget card: inline SVG gradient semi-circle gauge INSIDE the white card above the 3-stat footer
        import math

        rate = max(0.0, min(100.0, float(stats["success_rate"])))
        badge_tone = "success" if rate >= 70 else ("warning" if stats["total_verifications"] > 0 else "neutral")
        badge_lbl = f"{rate:.1f}% Pass Rate" if stats["total_verifications"] > 0 else "No Scans Yet"
        passed_n = int(stats["passed_verifications"])
        anom_n = int(stats["visual_anomalies"])
        susp_n = int(stats["suspicious_products"])

        arc_len = math.pi * 88.0  # radius 88 semicircle
        dash_offset = arc_len * (1.0 - rate / 100.0)
        track_clr = palette["brand_track"]
        text_clr = palette["text"]
        # Use slight visible stub only when rate > 0
        progress_svg = (
            f'<path d="M 22 112 A 88 88 0 0 1 198 112" fill="none" stroke="url(#taGaugeGrad)" '
            f'stroke-width="16" stroke-linecap="round" '
            f'stroke-dasharray="{arc_len:.2f}" stroke-dashoffset="{dash_offset:.2f}" />'
            if rate > 0
            else ""
        )
        gauge_svg = (
            f'<svg viewBox="0 0 220 128" style="width:100%;max-width:255px;height:auto;display:block;margin:0.35rem auto 0.25rem auto;">'
            f'<defs><linearGradient id="taGaugeGrad" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="0%" stop-color="#9CB9FF"/><stop offset="100%" stop-color="#465FFF"/></linearGradient></defs>'
            f'<path d="M 22 112 A 88 88 0 0 1 198 112" fill="none" stroke="{track_clr}" stroke-width="16" stroke-linecap="round"/>'
            f'{progress_svg}'
            f'<text x="110" y="102" text-anchor="middle" font-family="Outfit, sans-serif" font-size="34" font-weight="700" fill="{text_clr}">{rate:.0f}%</text>'
            f'</svg>'
        )

        st.markdown(
            f'<div class="ta-target-shell">'
            f'<div class="ta-target-inner">'
            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">'
            f'<div><div style="font-size:1.12rem;font-weight:600;color:var(--pb-text);">Verification Rate</div>'
            f'<div style="font-size:0.84rem;color:var(--pb-muted);margin-top:0.1rem;">Live pass ratio from SQLite logs</div></div>'
            f'{render_badge(badge_lbl, badge_tone)}</div>'
            f'{gauge_svg}'
            f'<div style="text-align:center;font-size:0.82rem;color:var(--pb-muted);padding-bottom:0.55rem;">'
            f'{passed_n} passed out of {int(stats["total_verifications"])} total verification(s)</div>'
            f'</div>'
            f'<div class="ta-target-stats">'
            f'<div class="ta-target-sep"><div class="ta-target-stat-lbl">Passed</div><div class="ta-target-stat-val" style="color:var(--pb-success);">{passed_n}</div></div>'
            f'<div class="ta-target-sep"><div class="ta-target-stat-lbl">Anomalies</div><div class="ta-target-stat-val" style="color:var(--pb-warning);">{anom_n}</div></div>'
            f'<div><div class="ta-target-stat-lbl">Suspicious</div><div class="ta-target-stat-val" style="color:var(--pb-danger);">{susp_n}</div></div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:0.85rem'></div>", unsafe_allow_html=True)

        # Primary & Secondary Actions (TailAdmin rounded-[10px] #465FFF)
        with st.container(border=True):
            render_section_title("Quick Actions", "shield")
            c_a1, c_a2 = st.columns(2)
            with c_a1:
                if st.button("+ Add Product", type="primary", width="stretch", key="dash_add_btn"):
                    navigate_to("Add Product")
            with c_a2:
                if st.button("Verify Product", type="secondary", width="stretch", key="dash_verify_btn"):
                    navigate_to("Verify Product")
            c_a3, c_a4 = st.columns(2)
            with c_a3:
                if st.button("QR Scanner", width="stretch", key="dash_qa_qr"):
                    navigate_to("QR Scanner")
            with c_a4:
                if st.button("NFC Scanner", width="stretch", key="dash_qa_nfc"):
                    navigate_to("NFC Scanner")
            if not ai_health:
                st.warning(ai_error or "Verification engine unavailable.")

    st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)

    # Bottom: TailAdmin RecentOrders-style Recent Verifications table
    render_section_title("Recent Verifications", "history")
    if stats["recent_logs"]:
        rows_html = []
        for row in stats["recent_logs"][:8]:
            uid_txt = html.escape(str(row["verification_uid"]))
            cls_txt = html.escape(str(row["detected_class"]))
            serial_txt = html.escape(str(row["serial_number"] or "—"))
            ts_txt = html.escape(str(row["created_at"])[:16].replace("T", " "))
            tone = row["severity"] if row["severity"] in ("success", "warning", "danger", "info") else "neutral"
            badge = render_badge(str(row["decision_label"]), tone)
            rows_html.append(
                f"<tr>"
                f"<td class='pb-mono'>{uid_txt}</td>"
                f"<td><strong>{cls_txt}</strong></td>"
                f"<td class='pb-mono'>{serial_txt}</td>"
                f"<td>{badge}</td>"
                f"<td style='color:var(--pb-muted);white-space:nowrap;'>{ts_txt}</td>"
                f"</tr>"
            )
        st.markdown(
            f'<div class="pb-table-wrap"><table class="pb-table">'
            f'<thead><tr><th>ID</th><th>Product</th><th>Serial</th><th>Status</th><th>Time</th></tr></thead>'
            f'<tbody>{"".join(rows_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )
    else:
        render_empty_state("No verifications yet", "Start with Verify Product, QR Scanner, or NFC Scanner.", "scan")
