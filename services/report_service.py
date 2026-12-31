"""ReportLab PDF generator for verification reports and printable signed QR labels."""

from __future__ import annotations

import html
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config.settings import APP_NAME, PROJECT_TITLE
from services.decision_engine import DISCLAIMER

NAVY = colors.HexColor("#101828")
SLATE = colors.HexColor("#475467")
MUTED = colors.HexColor("#596579")
EMERALD = colors.HexColor("#047857")
AMBER = colors.HexColor("#92400E")
RED = colors.HexColor("#B42318")
LIGHT_BG = colors.HexColor("#F5F7FA")
BORDER = colors.HexColor("#E4E7EC")


def _pil_to_rl_image(pil_img: Image.Image, max_width_mm: float, max_height_mm: float) -> RLImage:
    """Resize a PIL image proportionally into a ReportLab flowable PNG."""
    rgb = pil_img.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="PNG")
    buf.seek(0)
    w_px, h_px = rgb.size
    ratio = min((max_width_mm * mm) / max(w_px, 1), (max_height_mm * mm) / max(h_px, 1))
    return RLImage(buf, width=w_px * ratio, height=h_px * ratio)


def _severity_color(severity: str) -> colors.Color:
    if severity == "success":
        return EMERALD
    if severity == "danger":
        return RED
    if severity == "warning":
        return AMBER
    return colors.HexColor("#2563EB")


def generate_verification_pdf(
    *,
    verification_uid: str,
    timestamp: str,
    detected_class: str,
    detection_confidence: Optional[float],
    visual_similarity: Optional[float],
    threshold_used: Optional[float],
    similarity_margin: Optional[float],
    visual_status: str,
    qr_status: str,
    nfc_status: str,
    database_status: str,
    decision_label: str,
    severity: str,
    explanation: str,
    reasons: Optional[List[str]] = None,
    warnings: Optional[List[str]] = None,
    serial_number: str = "",
    product_info: Optional[Dict[str, Any]] = None,
    product_image: Optional[Image.Image] = None,
    heatmap_image: Optional[Image.Image] = None,
    top5_scores: Optional[List[float]] = None,
) -> bytes:
    """Build a crisp, graduate-defense-ready verification PDF report in memory."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{APP_NAME} Verification Report {verification_uid}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=NAVY, spaceAfter=2, leading=22
    )
    subtitle_style = ParagraphStyle(
        "SubtitleStyle", parent=styles["Normal"], fontSize=8.5, textColor=MUTED, spaceAfter=8
    )
    section_style = ParagraphStyle(
        "SectionStyle", parent=styles["Heading2"], fontSize=11, textColor=NAVY, spaceBefore=10, spaceAfter=5
    )
    body_style = ParagraphStyle(
        "BodyStyle", parent=styles["Normal"], fontSize=9.2, textColor=SLATE, leading=13
    )
    small_style = ParagraphStyle(
        "SmallStyle", parent=styles["Normal"], fontSize=8, textColor=MUTED, leading=11
    )

    story: List[Any] = []

    # Brand header bar
    header_data = [
        [
            Paragraph(f"<b>{APP_NAME}</b> &nbsp;·&nbsp; Brand Verification Report", title_style),
            Paragraph(
                f"<b>Report ID:</b> {verification_uid}<br/><b>Generated:</b> {timestamp}",
                ParagraphStyle("RightMeta", parent=small_style, alignment=2, textColor=SLATE),
            ),
        ]
    ]
    header_table = Table(header_data, colWidths=[112 * mm, 66 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(header_table)
    story.append(Paragraph(html.escape(PROJECT_TITLE), subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=EMERALD, spaceAfter=10))

    # Final Decision Banner
    badge_color = _severity_color(severity)
    decision_table = Table(
        [
            [
                Paragraph(
                    f"<font color='white' size='11'><b>FINAL DECISION: {html.escape(decision_label.upper())}</b></font><br/>"
                    f"<font color='#E2E8F0' size='8.5'>{html.escape(explanation)}</font>",
                    body_style,
                )
            ]
        ],
        colWidths=[178 * mm],
    )
    decision_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), badge_color),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("ROUNDEDCORNERS", [4, 4, 4, 4]),
            ]
        )
    )
    story.append(decision_table)
    story.append(Spacer(1, 8))

    # Evidence images
    if product_image is not None or heatmap_image is not None:
        story.append(Paragraph("Visual Evidence & Explainability", section_style))
        img_cells = []
        img_captions = []
        if product_image is not None:
            img_cells.append(_pil_to_rl_image(product_image, 82, 58))
            img_captions.append(Paragraph("Submitted / Detected Product Image", small_style))
        if heatmap_image is not None:
            img_cells.append(_pil_to_rl_image(heatmap_image, 82, 58))
            img_captions.append(Paragraph("MobileNetV3 Similarity Grad-CAM Overlay", small_style))
        col_widths = [89 * mm] * len(img_cells) if len(img_cells) == 2 else [178 * mm]
        img_table = Table([img_cells, img_captions], colWidths=col_widths)
        img_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BOX", (0, 0), (-1, 0), 0.5, BORDER),
                    ("INNERGRID", (0, 0), (-1, 0), 0.5, BORDER),
                    ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                    ("TOPPADDING", (0, 0), (-1, 0), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                    ("TOPPADDING", (0, 1), (-1, 1), 3),
                ]
            )
        )
        story.append(img_table)

    # AI & Multi-factor summary table
    story.append(Paragraph("Multi-Factor Verification Summary", section_style))
    fmt_conf = f"{detection_confidence * 100:.2f}%" if detection_confidence is not None else "N/A"
    fmt_sim = f"{visual_similarity:.4f}" if visual_similarity is not None else "N/A"
    fmt_thr = f"{threshold_used:.4f}" if threshold_used is not None else "N/A"
    fmt_margin = f"{similarity_margin:+.4f}" if similarity_margin is not None else "N/A"

    metrics_rows = [
        ["Verification Factor", "Recorded Value", "Factor Status"],
        ["Detected Product Class", detected_class, visual_status],
        ["YOLOv8n Detection Confidence", fmt_conf, "Object Localization"],
        ["MobileNetV3 Cosine Similarity (k=5)", fmt_sim, f"Threshold: {fmt_thr}"],
        ["Similarity Margin vs Threshold", fmt_margin, "Above >= 0" if (similarity_margin or -1) >= 0 else "Below < 0"],
        ["Signed QR Authentication (Ed25519)", serial_number or "Not Linked", qr_status],
        ["Database Registry Check", serial_number or "N/A", database_status],
        ["NFC Check (Simulation Only)", "Software Demonstration", nfc_status],
    ]
    if top5_scores:
        scores_str = ", ".join(f"{s:.4f}" for s in top5_scores)
        metrics_rows.append(["Top-5 Reference Similarities", scores_str, "k-NN Cosine"])

    m_table = Table(metrics_rows, colWidths=[64 * mm, 64 * mm, 50 * mm])
    m_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(m_table)

    # Product metadata if registered unit matched
    if product_info:
        story.append(Paragraph("Registered Product Record", section_style))
        p_rows = [
            ["Product Name", str(product_info.get("product_name", "N/A")), "Brand", str(product_info.get("brand_name", "N/A"))],
            ["Manufacturer", str(product_info.get("manufacturer_name", "N/A")), "Category", str(product_info.get("category", "N/A"))],
            ["Serial Number", str(product_info.get("serial_number", "N/A")), "Batch Number", str(product_info.get("batch_number", "N/A"))],
            ["Manufacturing Date", str(product_info.get("manufacturing_date", "N/A")), "Expiry Date", str(product_info.get("expiry_date") or "N/A")],
            ["Registry Status", str(product_info.get("status", "N/A")).title(), "Total QR Scans", str(product_info.get("scan_count", 0))],
        ]
        p_table = Table(p_rows, colWidths=[34 * mm, 55 * mm, 34 * mm, 55 * mm])
        p_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                    ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(p_table)

    # Reasons and warnings
    if reasons:
        story.append(Paragraph("Decision Rationale", section_style))
        for item in reasons:
            story.append(Paragraph(f"• {html.escape(str(item))}", body_style))

    if warnings:
        story.append(Paragraph("Security Warnings", section_style))
        warn_style = ParagraphStyle("WarnStyle", parent=body_style, textColor=AMBER)
        for item in warnings:
            story.append(Paragraph(f"• {html.escape(str(item))}", warn_style))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=BORDER, spaceAfter=6))
    story.append(Paragraph(f"<b>Disclaimer:</b> {DISCLAIMER}", small_style))
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            f"Generated by {APP_NAME} at "
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}.",
            small_style,
        )
    )

    doc.build(story)
    return buf.getvalue()


def generate_printable_qr_label_pdf(
    *,
    unit: Dict[str, Any],
    qr_png_bytes: bytes,
    public_key_fingerprint: str,
) -> bytes:
    """Create a print-ready signed product label PDF containing the QR code and serial metadata."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"PakBrand AI QR Label - {unit.get('serial_number', '')}",
    )
    styles = getSampleStyleSheet()
    story: List[Any] = []
    story.append(
        Paragraph(
            f"<b>{APP_NAME}</b> — Printable Signed Authentication Label",
            ParagraphStyle("LblTitle", parent=styles["Heading2"], textColor=NAVY, spaceAfter=6),
        )
    )
    story.append(
        Paragraph(
            "Cut along the outer border and affix to the registered physical unit. "
            "QR contains an Ed25519 signed PB1 identity payload (no external URLs).",
            ParagraphStyle("LblSub", parent=styles["Normal"], fontSize=8.5, textColor=MUTED, spaceAfter=12),
        )
    )

    qr_img = RLImage(io.BytesIO(qr_png_bytes), width=52 * mm, height=52 * mm)
    meta_text = Paragraph(
        f"<font size='13' color='#0B1120'><b>{html.escape(str(unit.get('product_name', '')))}</b></font><br/>"
        f"<font size='9.5' color='#059669'><b>{html.escape(str(unit.get('brand_name', '')))}</b> · {html.escape(str(unit.get('ai_class_name', '')))}</font><br/><br/>"
        f"<font size='8.5' color='#334155'>"
        f"<b>Manufacturer:</b> {html.escape(str(unit.get('manufacturer_name', '')))}<br/>"
        f"<b>Serial No:</b> {html.escape(str(unit.get('serial_number', '')))}<br/>"
        f"<b>Batch No:</b> {html.escape(str(unit.get('batch_number', '')))}<br/>"
        f"<b>Mfg Date:</b> {html.escape(str(unit.get('manufacturing_date', '')))}<br/>"
        f"<b>Expiry:</b> {html.escape(str(unit.get('expiry_date') or 'N/A'))}<br/>"
        f"<b>Key Fingerprint:</b> {html.escape(str(public_key_fingerprint))}<br/>"
        f"<b>Signature:</b> Ed25519 (PB1 v1)"
        f"</font>",
        ParagraphStyle("Meta", parent=styles["Normal"], leading=13),
    )

    label_box = Table([[qr_img, meta_text]], colWidths=[60 * mm, 92 * mm])
    label_box.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.4, NAVY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("BACKGROUND", (0, 0), (0, 0), colors.white),
                ("BACKGROUND", (1, 0), (1, 0), LIGHT_BG),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(label_box)
    doc.build(story)
    return buf.getvalue()
