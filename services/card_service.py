"""ISO/IEC 7810 ID-1 (85.60mm x 53.98mm) Digital Product Authentication Card & QR SVG generator."""

from __future__ import annotations

import html
import io
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import qrcode
import qrcode.image.svg
from PIL import Image, ImageDraw, ImageFont, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

from config.settings import APP_NAME
from services.decision_engine import DISCLAIMER
from services.pcsc_nfc import mask_nfc_number
from services.product_image_service import resolve_image_path

# Exact ISO/IEC 7810 ID-1 bank card size: 85.60 mm x 53.98 mm at 300 DPI
CARD_WIDTH_MM = 85.60
CARD_HEIGHT_MM = 53.98
CARD_W_PX = 1011
CARD_H_PX = 638


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        candidates = [
            "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        ]
    else:
        candidates = (
            ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
            if bold
            else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
        )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _make_navy_gradient_canvas(width: int = CARD_W_PX, height: int = CARD_H_PX) -> Image.Image:
    """Create a deep midnight navy canvas with subtle geometric dot-grid texture."""
    import numpy as np

    y = np.linspace(0, 1, height)[:, None]
    x = np.linspace(0, 1, width)[None, :]
    t = 0.58 * x + 0.42 * y
    # Subtle radial emerald tint bottom-left for tactile hardware-card depth
    glow = np.exp(-(((x - 0.12) ** 2) / 0.14 + ((y - 0.88) ** 2) / 0.20))
    r = np.clip(10 + t * 9 + glow * 2, 0, 255)
    g = np.clip(15 + t * 18 + glow * 16, 0, 255)
    b = np.clip(28 + t * 34 + glow * 12, 0, 255)
    arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(img)
    grid_col = (26, 40, 66)
    for gx in range(36, width, 44):
        for gy in range(36, height, 44):
            draw.ellipse([gx - 1, gy - 1, gx + 1, gy + 1], fill=grid_col)
    return img


def _draw_rounded_card(img: Image.Image, radius: int = 34) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=radius, fill=255)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.paste(img.convert("RGBA"), (0, 0), mask)
    return out


def _draw_contactless_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: Tuple[int, int, int]) -> None:
    """Draw a minimal vector contactless NFC wave icon."""
    for rad in (11, 20, 29):
        draw.arc([cx - rad, cy - rad, cx + rad, cy + rad], start=-52, end=52, fill=color, width=3)


def _truncate(text: str, max_chars: int) -> str:
    clean = (text or "").strip()
    return clean if len(clean) <= max_chars else clean[: max_chars - 1] + "…"


def _generate_high_contrast_qr(qr_data: str, max_px: int = 330) -> Image.Image:
    """Generate a razor-sharp integer-scaled QR image with mandatory quiet zone (border=4)."""
    probe = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=1,
        border=4,
    )
    probe.add_data(qr_data)
    probe.make(fit=True)
    modules_with_border = len(probe.modules) + 8
    box_size = max(2, max_px // modules_with_border)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=box_size,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#000000", back_color="#FFFFFF").convert("RGB")
    return img


def generate_qr_svg_bytes(qr_data: str) -> bytes:
    """Generate a crisp scalable vector SVG QR code with quiet zone."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue()


def render_card_front_png(
    *,
    unit: Dict[str, Any],
    qr_data: str,
    product_image_path: Optional[str] = None,
    rounded: bool = True,
) -> bytes:
    """Render front side of ISO/IEC 7810 ID-1 card (1011x638px, 300 DPI) as PNG bytes."""
    base = _make_navy_gradient_canvas()
    draw = ImageDraw.Draw(base)

    emerald = (16, 185, 129)
    emerald_soft = (20, 74, 62)
    white = (248, 250, 252)
    slate = (148, 163, 184)
    line_col = (44, 62, 94)

    # Top emerald accent bar
    draw.rectangle([0, 0, CARD_W_PX, 10], fill=emerald)
    # Subtle outer frame
    draw.rounded_rectangle([14, 18, CARD_W_PX - 15, CARD_H_PX - 15], radius=24, outline=line_col, width=2)

    # Brand mark (scan frame + shield + check) & title
    draw.rounded_rectangle([40, 38, 86, 84], radius=12, fill=emerald)
    draw.line([(49, 53), (49, 46), (56, 46)], fill=(255, 255, 255), width=2)
    draw.line([(70, 46), (77, 46), (77, 53)], fill=(255, 255, 255), width=2)
    draw.line([(77, 69), (77, 76), (70, 76)], fill=(255, 255, 255), width=2)
    draw.line([(56, 76), (49, 76), (49, 69)], fill=(255, 255, 255), width=2)
    draw.polygon([(63, 49), (74, 53), (72, 66), (63, 72), (54, 66), (52, 53)], outline=white, width=2)
    draw.line([(58, 60), (62, 64), (69, 56)], fill=white, width=3)
    draw.text((102, 36), APP_NAME, font=_load_font(31, bold=True), fill=white)
    draw.text((102, 71), "PRODUCT AUTHENTICATION CARD", font=_load_font(14, bold=True), fill=(110, 231, 183))

    # Status pill + NFC contactless waves top-right
    status_txt = str(unit.get("status", "active")).upper()
    badge_label = "REGISTERED" if status_txt == "ACTIVE" else "REVOKED"
    badge_fill = emerald_soft if status_txt == "ACTIVE" else (105, 28, 28)
    badge_text = (110, 231, 183) if status_txt == "ACTIVE" else (252, 165, 165)
    badge_x1, badge_y1, badge_x2, badge_y2 = CARD_W_PX - 238, 42, CARD_W_PX - 92, 82
    draw.rounded_rectangle([badge_x1, badge_y1, badge_x2, badge_y2], radius=20, fill=badge_fill, outline=badge_text, width=2)
    b_font = _load_font(17, bold=True)
    bb = draw.textbbox((0, 0), badge_label, font=b_font)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    bx = badge_x1 + ((badge_x2 - badge_x1) - bw) // 2
    by = badge_y1 + ((badge_y2 - badge_y1) - bh) // 2 - 2
    draw.text((bx, by), badge_label, font=b_font, fill=badge_text)
    _draw_contactless_icon(draw, CARD_W_PX - 76, 62, emerald)

    # Divider
    draw.line([40, 106, CARD_W_PX - 40, 106], fill=line_col, width=2)

    # Left: Product Photo Card (190x215)
    photo_box = (40, 132, 230, 347)
    draw.rounded_rectangle(photo_box, radius=16, fill=(241, 245, 249))
    resolved_thumb = resolve_image_path(product_image_path)
    if resolved_thumb and resolved_thumb.is_file():
        try:
            thumb = ImageOps.exif_transpose(Image.open(resolved_thumb)).convert("RGB")
            thumb = ImageOps.fit(thumb, (182, 207), method=Image.Resampling.LANCZOS)
            base.paste(thumb, (44, 136))
        except Exception:
            draw.text((82, 226), "NO IMAGE", font=_load_font(16, bold=True), fill=(100, 116, 139))
    else:
        draw.text((66, 226), "PACKAGING", font=_load_font(18, bold=True), fill=(100, 116, 139))

    # Middle: Product & Identity Details
    x_mid = 258
    draw.text((x_mid, 130), _truncate(str(unit.get("brand_name", "")), 28).upper(), font=_load_font(17, bold=True), fill=emerald)
    draw.text((x_mid, 155), _truncate(str(unit.get("product_name", "")), 24), font=_load_font(31, bold=True), fill=white)
    draw.text((x_mid, 196), _truncate(str(unit.get("category", "")), 32), font=_load_font(18), fill=slate)

    draw.text((x_mid, 248), "PRODUCT ID", font=_load_font(13, bold=True), fill=slate)
    draw.text((x_mid, 268), str(unit.get("product_code") or f"PKB-{int(unit.get('product_id', 0)):06d}"), font=_load_font(22, bold=True, mono=True), fill=white)

    draw.text((x_mid, 314), "SERIAL NUMBER", font=_load_font(13, bold=True), fill=slate)
    draw.text((x_mid, 334), _truncate(str(unit.get("serial_number", "")), 24), font=_load_font(20, bold=True, mono=True), fill=(226, 232, 240))

    # Right: Large high-contrast integer-scaled scannable QR code on pure white quiet zone
    qr_img = _generate_high_contrast_qr(qr_data, max_px=356)
    qr_w, qr_h = qr_img.size
    qx, qy = CARD_W_PX - qr_w - 34, 108
    draw.rounded_rectangle([qx - 10, qy - 10, qx + qr_w + 10, qy + qr_h + 10], radius=14, fill=(255, 255, 255))
    base.paste(qr_img, (qx, qy))
    lbl_font = _load_font(15, bold=True)
    lb = draw.textbbox((0, 0), "SCAN TO VERIFY", font=lbl_font)
    lbl_x = qx + max(0, (qr_w - (lb[2] - lb[0])) // 2)
    draw.text((lbl_x, qy + qr_h + 14), "SCAN TO VERIFY", font=lbl_font, fill=(110, 231, 183))

    # Bottom metallic-dark strip with Auth / NFC mode / ID-1 mark
    draw.line([40, 495, CARD_W_PX - 40, 495], fill=line_col, width=2)
    nfc_card = unit.get("nfc_ref") or unit.get("nfc_card_number") or "Not Assigned"
    nfc_mode_raw = str(unit.get("nfc_mode") or "")
    nfc_mode_lbl = (
        "NDEF" if nfc_mode_raw == "iphone_ndef"
        else nfc_mode_raw.title()
    )
    nfc_disp = f"{mask_nfc_number(str(nfc_card))}" + (f" ({nfc_mode_lbl})" if nfc_mode_lbl else "")

    draw.text((40, 514), "AUTHENTICATION ID", font=_load_font(13, bold=True), fill=slate)
    draw.text((40, 536), str(unit.get("auth_id") or "—"), font=_load_font(20, bold=True, mono=True), fill=white)

    draw.text((380, 514), "NFC IDENTITY", font=_load_font(13, bold=True), fill=slate)
    draw.text((380, 536), _truncate(nfc_disp, 26), font=_load_font(19, bold=True, mono=True), fill=(110, 231, 183) if nfc_card != "Not Assigned" else slate)

    draw.text((CARD_W_PX - 235, 518), "ISO/IEC 7810 ID-1", font=_load_font(14, bold=True), fill=slate)
    draw.text((CARD_W_PX - 235, 540), "Ed25519 Signed QR", font=_load_font(15), fill=emerald)

    draw.text((40, 588), "Registration does not independently prove physical authenticity. Always verify QR + packaging.", font=_load_font(13), fill=slate)

    out = _draw_rounded_card(base, radius=32) if rounded else base
    buf = io.BytesIO()
    out.save(buf, format="PNG", dpi=(300, 300))
    return buf.getvalue()


def render_card_back_png(
    *,
    unit: Dict[str, Any],
    verification_url: str,
    rounded: bool = True,
) -> bytes:
    """Render back side of ISO/IEC 7810 ID-1 card (1011x638px, 300 DPI) as PNG bytes."""
    base = _make_navy_gradient_canvas()
    draw = ImageDraw.Draw(base)

    emerald = (16, 185, 129)
    white = (248, 250, 252)
    slate = (148, 163, 184)
    line_col = (44, 62, 94)

    # Top magnetic-style dark band
    draw.rectangle([0, 36, CARD_W_PX, 102], fill=(4, 8, 18))
    draw.rectangle([0, 102, CARD_W_PX, 108], fill=emerald)

    # Left column: Manufacturer & Traceability Metadata
    lx = 46
    draw.text((lx, 134), "MANUFACTURER & TRACEABILITY", font=_load_font(15, bold=True), fill=emerald)
    rows = [
        ("Manufacturer", _truncate(str(unit.get("manufacturer_name", "—")), 34)),
        ("Batch Number", _truncate(str(unit.get("batch_number", "—")), 30)),
        ("Mfg / Expiry", f"{unit.get('manufacturing_date', '—')}  /  {unit.get('expiry_date') or 'N/A'}"),
        ("Registered (UTC)", _truncate(str(unit.get("registered_at", "—")).replace("T", " "), 26)),
        ("Authentication ID", str(unit.get("auth_id") or "—")),
        ("NFC Ref (Masked)", mask_nfc_number(str(unit.get("nfc_ref") or unit.get("nfc_card_number") or ""))),
        ("Physical UID", mask_nfc_number(str(unit.get("physical_uid") or "")) if unit.get("physical_uid") else "Not Recorded"),
    ]
    y = 166
    for label, val in rows:
        draw.text((lx, y), label.upper(), font=_load_font(12, bold=True), fill=slate)
        draw.text((lx + 210, y - 2), val, font=_load_font(16, bold=True, mono=(label in ("Batch Number", "Authentication ID", "NFC Ref (Masked)", "Physical UID"))), fill=white)
        y += 38

    # Right column: Verification Steps box
    rx = 595
    draw.rounded_rectangle([rx, 132, CARD_W_PX - 44, 412], radius=16, fill=(15, 27, 51), outline=line_col, width=2)
    draw.text((rx + 22, 152), "VERIFICATION INSTRUCTIONS", font=_load_font(15, bold=True), fill=emerald)
    steps = [
        "1. Scan the front QR code using",
        "   PakBrand AI QR Scanner.",
        "2. Confirm Ed25519 signature &",
        "   matching active registry record.",
        "3. Run AI packaging verification",
        "   on the physical unit photo.",
        "4. Tap/check NFC identity if",
        "   available (note sim assurance).",
    ]
    sy = 188
    for line in steps:
        draw.text((rx + 22, sy), line, font=_load_font(16), fill=(226, 232, 240))
        sy += 26

    # Verification URL strip
    draw.rounded_rectangle([46, 456, CARD_W_PX - 44, 524], radius=12, fill=(10, 18, 34), outline=emerald, width=1)
    draw.text((64, 468), "VERIFICATION URL", font=_load_font(12, bold=True), fill=(110, 231, 183))
    draw.text((64, 490), _truncate(verification_url, 82), font=_load_font(14, mono=True), fill=white)

    # Footer Security Disclaimer
    draw.text((46, 540), "SECURITY DISCLAIMER", font=_load_font(13, bold=True), fill=slate)
    draw.text((46, 562), "A copied QR code, static NFC UID, or visual score alone is NOT conclusive proof of authenticity.", font=_load_font(14), fill=slate)
    draw.text((46, 586), f"{APP_NAME} · Multi-Factor Brand Authentication Platform", font=_load_font(14, bold=True), fill=(110, 231, 183))

    out = _draw_rounded_card(base, radius=32) if rounded else base
    buf = io.BytesIO()
    out.save(buf, format="PNG", dpi=(300, 300))
    return buf.getvalue()


def generate_card_pdf_bytes(
    *,
    front_png: bytes,
    back_png: bytes,
    unit: Dict[str, Any],
) -> bytes:
    """Create a print-ready A4 PDF showing Front and Back at exact 85.60mm × 53.98mm physical size."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"PakBrand AI Digital Product Card - {unit.get('product_code', '')}",
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(
            f"<b>{APP_NAME}</b> — Printable Digital Product Authentication Card",
            ParagraphStyle("H", parent=styles["Heading2"], textColor=colors.HexColor("#0B1120"), spaceAfter=4),
        ),
        Paragraph(
            f"Product ID: <b>{html.escape(str(unit.get('product_code', '')))}</b> &nbsp;|&nbsp; "
            f"Serial: <b>{html.escape(str(unit.get('serial_number', '')))}</b> &nbsp;|&nbsp; "
            "Print at <b>100% scale</b> (actual size) for exact ISO/IEC 7810 ID-1 dimensions: <b>85.60 mm × 53.98 mm</b>.",
            ParagraphStyle("Sub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), spaceAfter=14),
        ),
    ]

    f_img = RLImage(io.BytesIO(front_png), width=CARD_WIDTH_MM * mm, height=CARD_HEIGHT_MM * mm)
    b_img = RLImage(io.BytesIO(back_png), width=CARD_WIDTH_MM * mm, height=CARD_HEIGHT_MM * mm)

    grid = Table(
        [
            [
                Paragraph("<b>FRONT SIDE (85.60 × 53.98 mm)</b>", ParagraphStyle("C1", fontSize=8, textColor=colors.HexColor("#475569"))),
                Paragraph("<b>BACK SIDE (85.60 × 53.98 mm)</b>", ParagraphStyle("C2", fontSize=8, textColor=colors.HexColor("#475569"))),
            ],
            [f_img, b_img],
        ],
        colWidths=[91 * mm, 91 * mm],
    )
    grid.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 1), (-1, 1), 4),
            ]
        )
    )
    story.append(grid)
    story.append(Spacer(1, 16))
    story.append(
        Paragraph(
            f"<b>Security Notice:</b> {html.escape(DISCLAIMER)}",
            ParagraphStyle("Disc", parent=styles["Normal"], fontSize=7.8, textColor=colors.HexColor("#64748B"), leading=11),
        )
    )
    doc.build(story)
    return buf.getvalue()


def generate_printable_html(
    *,
    title: str,
    image_data_urls: list[Tuple[str, str]],
) -> bytes:
    """Generate a self-contained print-friendly HTML file that invokes browser print cleanly."""
    blocks = []
    for label, data_url in image_data_urls:
        blocks.append(
            f"<div class='item'><div class='lbl'>{html.escape(label)}</div>"
            f"<img src='{data_url}' alt='{html.escape(label)}'/></div>"
        )
    doc_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<style>
  body {{ font-family: Arial, sans-serif; background: #f8fafc; margin: 24px; color: #0f172a; }}
  .bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; }}
  button {{ background: #047857; color: #fff; border: none; padding: 10px 18px; border-radius: 8px; cursor: pointer; font-weight: 600; min-height: 44px; }}
  .grid {{ display: flex; flex-wrap: wrap; gap: 20px; }}
  .item {{ background: #fff; border: 1px dashed #94a3b8; border-radius: 10px; padding: 12px; }}
  .lbl {{ font-size: 11px; color: #64748b; margin-bottom: 8px; font-weight: 700; text-transform: uppercase; }}
  img {{ width: 85.6mm; height: auto; display: block; }}
  @media print {{ .bar {{ display: none; }} body {{ background: #fff; margin: 0; }} .item {{ border: 1px dashed #cbd5e1; }} }}
</style>
</head>
<body>
  <div class="bar"><div><strong>{html.escape(title)}</strong><br/><small>Print at 100% scale (85.60mm × 53.98mm).</small></div>
  <button onclick="window.print()">Print Now</button></div>
  <div class="grid">{''.join(blocks)}</div>
</body>
</html>"""
    return doc_html.encode("utf-8")
