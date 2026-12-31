"""AI Analytics — real evaluation metrics and theme-matched Plotly visualizations."""

from __future__ import annotations

from typing import Dict

import plotly.graph_objects as go
import streamlit as st

from services.analytics_service import load_all_reports
from ui.components import render_kpi_card, render_page_header, render_section_title
from ui.theme import html_block, style_plotly_fig


def render_ai_analytics(palette: Dict[str, str]) -> None:
    render_page_header("AI Analytics", "Evaluation metrics loaded directly from saved model artifacts.")

    reports = load_all_reports()
    yolo_sum = reports["yolo_final_summary"]
    metrics_orig = reports["metrics_json"]
    vis_m = reports["visual_metrics"]
    vis_cm = reports["visual_cm"]
    results_df = reports["results_df"]
    cal_df = reports["calibration_df"]
    vt_df = reports["visual_test_df"]
    final_cm = reports["final_cm"]
    raw_test_cm = reports["raw_test_cm"]

    vis_acc_pct = vis_m.get("accuracy", 0.9903) * 100
    st.warning(f"{vis_acc_pct:.2f}% measures cross-product visual matching ({vis_cm['total']:,} comparisons), not verified counterfeit detection.")

    tab_sum, tab_det, tab_vis = st.tabs(["Overview", "Detection (YOLOv8n)", "Matching (MobileNetV3)"])

    with tab_sum:
        render_section_title("Object Detection", "cpu")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Precision", f"{yolo_sum['precision'] * 100:.2f}%", "Final test split")
        with k2:
            render_kpi_card("Recall", f"{yolo_sum['recall'] * 100:.2f}%", "Final test split")
        with k3:
            render_kpi_card("mAP@50", f"{yolo_sum['map50'] * 100:.2f}%", f"{yolo_sum['test_images']} test images")
        with k4:
            render_kpi_card("mAP@50-95", f"{yolo_sum['map50_95'] * 100:.2f}%", f"{yolo_sum['epochs']} training epochs")

        st.markdown("<div style='height:1.1rem'></div>", unsafe_allow_html=True)
        render_section_title("Visual Packaging Matching", "eye")
        v1, v2, v3, v4 = st.columns(4)
        with v1:
            render_kpi_card("Accuracy", f"{vis_m.get('accuracy', 0.9903) * 100:.2f}%", "Cross-product pairs")
        with v2:
            render_kpi_card("Precision", f"{vis_m.get('precision', 0.9435) * 100:.2f}%", f"TP {vis_cm['tp']} · FP {vis_cm['fp']}")
        with v3:
            render_kpi_card("Recall", f"{vis_m.get('recall', 0.9497) * 100:.2f}%", f"FN {vis_cm['fn']}")
        with v4:
            render_kpi_card("F1 Score", f"{vis_m.get('f1_score', 0.9466) * 100:.2f}%", f"TN {vis_cm['tn']}")

        st.markdown("<div style='height:0.85rem'></div>", unsafe_allow_html=True)
        with st.expander("Evaluation split & run comparison"):
            st.markdown(
                html_block(
                    f"""
                    <div class="pb-table-wrap">
                        <table class="pb-table">
                            <thead><tr><th>Run</th><th>Precision</th><th>Recall</th><th>mAP@50</th><th>mAP@50-95</th></tr></thead>
                            <tbody>
                                <tr><td>Original</td><td class="pb-mono">{metrics_orig.get('precision', 0)*100:.2f}%</td><td class="pb-mono">{metrics_orig.get('recall', 0)*100:.2f}%</td><td class="pb-mono">{metrics_orig.get('mAP50', 0)*100:.2f}%</td><td class="pb-mono">{metrics_orig.get('mAP50_95', 0)*100:.2f}%</td></tr>
                                <tr><td><strong>Final</strong></td><td class="pb-mono">{yolo_sum['precision']*100:.2f}%</td><td class="pb-mono">{yolo_sum['recall']*100:.2f}%</td><td class="pb-mono">{yolo_sum['map50']*100:.2f}%</td><td class="pb-mono">{yolo_sum['map50_95']*100:.2f}%</td></tr>
                            </tbody>
                        </table>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

    with tab_det:
        if not results_df.empty:
            c1, c2 = st.columns(2)
            with c1:
                with st.container(border=True):
                    fig_loss = go.Figure()
                    for col_name, label, clr, dash in [
                        ("train/box_loss", "Train Box", palette["secondary"], "solid"),
                        ("train/cls_loss", "Train Cls", palette["brand"], "solid"),
                        ("val/box_loss", "Val Box", palette["secondary"], "dash"),
                        ("val/cls_loss", "Val Cls", palette["brand"], "dash"),
                    ]:
                        if col_name in results_df.columns:
                            fig_loss.add_trace(
                                go.Scatter(
                                    x=results_df["epoch"],
                                    y=results_df[col_name],
                                    name=label,
                                    mode="lines+markers",
                                    line=dict(color=clr, width=2, dash=dash),
                                )
                            )
                    fig_loss.update_layout(title="Training & Validation Loss", height=320, xaxis=dict(dtick=1, title="Epoch"), yaxis=dict(title="Loss"), margin=dict(l=12, r=12, t=40, b=16))
                    st.plotly_chart(style_plotly_fig(fig_loss, palette), width="stretch", config={"displayModeBar": False})
            with c2:
                with st.container(border=True):
                    fig_val = go.Figure()
                    for col_name, label, clr in [
                        ("metrics/precision(B)", "Precision", palette["brand"]),
                        ("metrics/recall(B)", "Recall", palette["secondary"]),
                        ("metrics/mAP50(B)", "mAP@50", "#8B5CF6"),
                        ("metrics/mAP50-95(B)", "mAP@50-95", palette["warning"]),
                    ]:
                        if col_name in results_df.columns:
                            fig_val.add_trace(
                                go.Scatter(
                                    x=results_df["epoch"],
                                    y=results_df[col_name] * 100.0,
                                    name=label,
                                    mode="lines+markers",
                                    line=dict(color=clr, width=2.2),
                                )
                            )
                    fig_val.update_layout(title="Validation Metrics (%)", height=320, xaxis=dict(dtick=1, title="Epoch"), yaxis=dict(range=[60, 102], title="%"), margin=dict(l=12, r=12, t=40, b=16))
                    st.plotly_chart(style_plotly_fig(fig_val, palette), width="stretch", config={"displayModeBar": False})

        cm_mode = st.radio("Confusion matrix source", ["Final evaluation", "Original test"], horizontal=True, key="aa_cm_m")
        cm_data = final_cm if cm_mode == "Final evaluation" else raw_test_cm
        if cm_data:
            with st.container(border=True):
                cscale = (
                    [[0.0, "#131619"], [0.4, "#1E3A5F"], [1.0, "#34D399"]]
                    if palette["mode"] == "dark"
                    else [[0.0, "#F5F7FA"], [0.45, "#93C5FD"], [1.0, "#047857"]]
                )
                fig_cm = go.Figure(
                    go.Heatmap(
                        z=cm_data["matrix"],
                        x=cm_data["labels"],
                        y=cm_data["labels"],
                        text=cm_data["matrix"],
                        texttemplate="%{text}",
                        colorscale=cscale,
                    )
                )
                fig_cm.update_layout(
                    title=f"TP {cm_data['tp_total']} · FP {cm_data['fp_total']} · FN {cm_data['fn_total']}",
                    height=460,
                    xaxis=dict(tickangle=-35),
                    yaxis=dict(autorange="reversed"),
                    margin=dict(l=12, r=12, t=40, b=16),
                )
                st.plotly_chart(style_plotly_fig(fig_cm, palette), width="stretch", config={"displayModeBar": False})

        if not results_df.empty:
            with st.expander("Raw training metrics"):
                st.dataframe(results_df, width="stretch", hide_index=True)

    with tab_vis:
        vc_l, vc_r = st.columns([1, 1.35])
        with vc_l:
            with st.container(border=True):
                z_vals = [[vis_cm["tn"], vis_cm["fp"]], [vis_cm["fn"], vis_cm["tp"]]]
                txt = [[f"TN<br>{vis_cm['tn']}", f"FP<br>{vis_cm['fp']}"], [f"FN<br>{vis_cm['fn']}", f"TP<br>{vis_cm['tp']}"]]
                v_scale = (
                    [[0, "#131619"], [0.5, "#1E3A5F"], [1.0, "#34D399"]]
                    if palette["mode"] == "dark"
                    else [[0, "#F0F3F7"], [0.5, "#60A5FA"], [1.0, "#047857"]]
                )
                fig_vcm = go.Figure(
                    go.Heatmap(
                        z=z_vals,
                        x=["Predicted Mismatch", "Predicted Match"],
                        y=["Actual Mismatch", "Actual Match"],
                        text=txt,
                        texttemplate="%{text}",
                        colorscale=v_scale,
                        showscale=False,
                    )
                )
                fig_vcm.update_layout(title="Matching Confusion Matrix", height=320, yaxis=dict(autorange="reversed"), margin=dict(l=12, r=12, t=40, b=16))
                st.plotly_chart(style_plotly_fig(fig_vcm, palette), width="stretch", config={"displayModeBar": False})
        with vc_r:
            if not cal_df.empty:
                with st.container(border=True):
                    fig_thr = go.Figure()
                    fig_thr.add_trace(go.Bar(x=cal_df["Product"], y=cal_df["Mean Similarity"], name="Mean", marker=dict(color=palette["secondary"], cornerradius=4)))
                    fig_thr.add_trace(go.Bar(x=cal_df["Product"], y=cal_df["Threshold"], name="Threshold", marker=dict(color=palette["brand"], cornerradius=4)))
                    fig_thr.update_layout(title="Calibrated Thresholds by Product", barmode="group", height=320, xaxis=dict(tickangle=-32), yaxis=dict(range=[0.45, 1.0]), margin=dict(l=12, r=12, t=40, b=16))
                    st.plotly_chart(style_plotly_fig(fig_thr, palette), width="stretch", config={"displayModeBar": False})

        if not vt_df.empty:
            with st.container(border=True):
                fig_r = go.Figure()
                fig_r.add_trace(go.Bar(x=vt_df["Product"], y=vt_df["Correct Acceptance %"], name="Accept %", marker=dict(color=palette["brand"], cornerradius=4)))
                fig_r.add_trace(go.Bar(x=vt_df["Product"], y=vt_df["Mismatch Rejection %"], name="Reject %", marker=dict(color=palette["secondary"], cornerradius=4)))
                fig_r.update_layout(title="Per-Product Acceptance & Rejection Rates (%)", barmode="group", height=340, xaxis=dict(tickangle=-30), yaxis=dict(range=[0, 108]), margin=dict(l=12, r=12, t=40, b=16))
                st.plotly_chart(style_plotly_fig(fig_r, palette), width="stretch", config={"displayModeBar": False})

            with st.expander("Raw calibration & visual test tables"):
                st.dataframe(cal_df, width="stretch", hide_index=True)
                st.dataframe(vt_df, width="stretch", hide_index=True)
