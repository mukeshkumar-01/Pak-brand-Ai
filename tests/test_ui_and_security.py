"""Design-system, security, encapsulation, and UI-helper regression tests."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ui.components import format_decision_short, short_uid, thumbnail_html
from ui.theme import get_palette, html_block


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def _chan(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * _chan(r) + 0.7152 * _chan(g) + 0.0722 * _chan(b)


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_palette_wcag_aa_contrast(mode: str) -> None:
    p = get_palette(mode)
    pairs = [
        ("text on bg", p["text"], p["bg"]),
        ("text on card", p["text"], p["card_bg"]),
        ("text_2 on card", p["text_2"], p["card_bg"]),
        ("text_2 on subtle", p["text_2"], p["card_subtle"]),
        ("muted on card", p["muted"], p["card_bg"]),
        ("muted on subtle", p["muted"], p["card_subtle"]),
        ("brand_btn_text on brand", p["brand_btn_text"], p["brand"]),
        ("brand on card", p["brand"], p["card_bg"]),
        ("secondary on card", p["secondary"], p["card_bg"]),
        ("warning on card", p["warning"], p["card_bg"]),
        ("danger on card", p["danger"], p["card_bg"]),
    ]
    for label, fg, bg in pairs:
        ratio = _contrast(fg, bg)
        assert ratio >= 4.5, f"{mode} {label} failed WCAG AA ({ratio:.2f}:1 for {fg} on {bg})"


def test_html_block_strips_indented_lines() -> None:
    raw = """
        <div class="box">
            <span>Hi</span>

            </div>
        </div>
    """
    out = html_block(raw)
    assert "\n" not in out
    assert "    " not in out
    assert out == '<div class="box"><span>Hi</span></div></div>'


def test_format_decision_short_handles_legacy_sentences() -> None:
    assert format_decision_short("INVALID_NFC_URL", "No registered NFC reference matches this verification URL token.") == "NFC Rejected"
    assert format_decision_short("CHECKS_PASSED", "Visual and QR Checks Passed") == "Checks Passed"
    assert len(format_decision_short("CUSTOM", "A" * 80)) <= 24


def test_short_uid_compacts_safely() -> None:
    assert short_uid("VER-20261230210131-266BC0") == "VER-…266BC0"
    assert short_uid("SHORT-1") == "SHORT-1"


def test_thumbnail_html_escapes_xss() -> None:
    out = thumbnail_html("", '"><script>alert(1)</script>')
    assert "<script>" not in out


def test_no_private_db_access_or_academic_leaks_in_ui() -> None:
    root = Path(__file__).resolve().parent.parent
    targets = [root / "app.py"] + list((root / "ui").rglob("*.py"))
    forbidden = re.compile(r"\._connect\(|UNIVERSITY_NAME|DEVELOPER_NAME|Research & Methodology|Iqra University|Muhammad Saad")
    for fp in targets:
        text = fp.read_text(encoding="utf-8")
        assert not forbidden.search(text), f"Forbidden reference found in {fp.name}"


def test_simulated_nfc_cards_public_api(temp_db) -> None:
    assert temp_db.list_simulated_nfc_cards() == []


def test_card_and_report_exclude_university_name() -> None:
    root = Path(__file__).resolve().parent.parent
    for rel in ("services/card_service.py", "services/report_service.py"):
        text = (root / rel).read_text(encoding="utf-8")
        assert "UNIVERSITY_NAME" not in text
        assert "#465FFF" not in text


def test_brand_assets_exist() -> None:
    root = Path(__file__).resolve().parent.parent
    for name in ("logo-mark.svg", "logo-light.svg", "logo-dark.svg", "favicon.svg", "favicon.png"):
        assert (root / "assets" / "brand" / name).is_file(), f"Missing brand asset: {name}"
