"""Reusable UI components for PakBrand AI — clean, accessible, zero-leak HTML."""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path
from typing import Dict, Optional, Sequence

import streamlit as st
import streamlit.components.v1 as components

from config.settings import APP_NAME
from services.database import DatabaseService
from ui.theme import BRAND_LOGO_SVG, ICONS, html_block

_DECISION_LABEL_MAP: Dict[str, str] = {
    "CHECKS_PASSED": "Checks Passed",
    "VISUAL_ANOMALY": "Visual Anomaly",
    "INVALID_QR": "Invalid QR",
    "INVALID_NFC_URL": "NFC Rejected",
    "INVALID_NFC_SIM": "Invalid NFC (Sim)",
    "REVOKED_SERIAL": "Revoked",
    "PRODUCT_MISMATCH": "Mismatch",
    "UNKNOWN_PRODUCT": "Unsupported",
    "INCOMPLETE_NFC_FALLBACK": "Incomplete (NFC)",
    "INCOMPLETE": "Incomplete",
}


def format_decision_short(decision_code: str, fallback_label: str = "") -> str:
    """Return a concise scannable status label (fixes legacy long-sentence DB rows)."""
    code = str(decision_code or "").strip().upper()
    if code in _DECISION_LABEL_MAP:
        return _DECISION_LABEL_MAP[code]
    clean = str(fallback_label or "").strip()
    if not clean:
        return "Unknown"
    return clean if len(clean) <= 24 else clean[:22].rstrip() + "…"


def short_uid(uid: str) -> str:
    """Shorten long verification UIDs for compact tables while keeping full value in title."""
    clean = str(uid or "").strip()
    if len(clean) <= 14:
        return clean
    return f"{clean[:4]}…{clean[-6:]}"


from services.product_image_service import get_image_mime_type, resolve_image_path

def thumbnail_html(img_path: str, alt: str, size: int = 40) -> str:
    """Return crisp product thumbnail HTML using portable cross-platform path resolution."""
    resolved = resolve_image_path(img_path)
    if resolved is not None and resolved.is_file():
        try:
            raw = resolved.read_bytes()
            mime = get_image_mime_type(resolved)
            b64 = base64.b64encode(raw).decode("ascii")
            return (
                f"<img class='pb-thumb' style='width:{size}px;height:{size}px;' "
                f"src='data:{mime};base64,{b64}' alt='{html.escape(alt)}'/>"
            )
        except OSError:
            pass
    return (
        f"<span class='pb-thumb-placeholder' style='width:{size}px;height:{size}px;' "
        f"aria-hidden='true'>{ICONS['package']}</span>"
    )


def render_public_bar(subtitle: str = "Product Verification") -> None:
    """Minimal consumer-facing header bar without admin navigation."""
    st.markdown(
        html_block(
            f"""
            <div class="pb-public-bar">
                <div class="pb-public-brand">
                    <span class="pb-mark">{BRAND_LOGO_SVG}</span>
                    <span>{html.escape(APP_NAME)}</span>
                </div>
                <span style="font-size:0.78rem;font-weight:500;color:var(--pb-muted);">{html.escape(subtitle)}</span>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str = "",
    badge_text: str = "",
    badge_kind: str = "neutral",
) -> None:
    sub_html = f'<p class="pb-page-sub">{html.escape(subtitle)}</p>' if subtitle else ""
    badge_html = f'<div>{render_badge(badge_text, badge_kind)}</div>' if badge_text else ""
    st.markdown(
        html_block(
            f'<div class="pb-page-header"><div><h1 class="pb-page-title">{html.escape(title)}</h1>{sub_html}</div>{badge_html}</div>'
        ),
        unsafe_allow_html=True,
    )


def render_step_indicator(steps: Sequence[str], active_index: int) -> None:
    """Clean horizontal progress rail (0-indexed active_index)."""
    parts = []
    for idx, label in enumerate(steps):
        if idx < active_index:
            cls = "pb-rail-step is-done"
            prefix = "&#10003;"
        elif idx == active_index:
            cls = "pb-rail-step is-active"
            prefix = str(idx + 1)
        else:
            cls = "pb-rail-step"
            prefix = str(idx + 1)
        parts.append(
            f'<div class="{cls}"><div class="pb-rail-bar"></div>'
            f'<div class="pb-rail-label"><span>{prefix}</span><span>{html.escape(label)}</span></div></div>'
        )
    st.markdown(html_block(f'<div class="pb-rail" role="list">{"".join(parts)}</div>'), unsafe_allow_html=True)


def render_empty_state(title: str, description: str = "", icon_name: str = "package") -> None:
    icon = ICONS.get(icon_name, ICONS["package"])
    desc_html = f'<p class="pb-empty-desc">{html.escape(description)}</p>' if description else ""
    st.markdown(
        html_block(
            f'<div class="pb-empty"><div class="pb-empty-icon">{icon}</div>'
            f'<div class="pb-empty-title">{html.escape(title)}</div>{desc_html}</div>'
        ),
        unsafe_allow_html=True,
    )


def render_metrics_strip(items: Sequence[Dict[str, str]]) -> None:
    """Render a clean, restrained 4-column horizontal operational metric strip."""
    cells = []
    for item in items:
        label = html.escape(item.get("label", ""))
        value = html.escape(item.get("value", "0"))
        note = html.escape(item.get("note", ""))
        tone = item.get("tone", "")
        val_cls = f"pb-metric-value is-{tone}" if tone in ("success", "danger") else "pb-metric-value"
        icon = ICONS.get(item.get("icon", ""), "")
        note_html = f'<div class="pb-metric-note">{note}</div>' if note else ""
        cells.append(
            f'<div class="pb-metric-cell">'
            f'<div class="pb-metric-label">{icon}<span>{label}</span></div>'
            f'<div class="{val_cls}">{value}</div>{note_html}</div>'
        )
    st.markdown(html_block(f'<div class="pb-metrics-strip">{"".join(cells)}</div>'), unsafe_allow_html=True)


def render_kpi_card(
    label: str,
    value: str,
    footnote: str = "",
    icon_name: str = "package",
    tone: str = "neutral",
) -> None:
    """Exact TailAdmin V2.0 MetricCard: 48x48 icon tile, label, bold Outfit figure, pill badge."""
    icon = ICONS.get(icon_name, ICONS["package"])
    pill_cls = f"pb-kpi-foot pb-kpi-foot-{tone}" if tone in ("neutral", "danger", "warning") else "pb-kpi-foot"
    foot_html = f'<span class="{pill_cls}">{html.escape(footnote)}</span>' if footnote else ""
    st.markdown(
        html_block(
            f'<div class="pb-kpi-card">'
            f'<div class="ta-kpi-icon-box">{icon}</div>'
            f'<div><div class="pb-kpi-label">{html.escape(label)}</div>'
            f'<div class="ta-kpi-bottom"><div class="pb-kpi-value">{html.escape(value)}</div>{foot_html}</div></div>'
            f'</div>'
        ),
        unsafe_allow_html=True,
    )


def render_factor_card(title: str, value: str, detail: str = "", status: str = "neutral") -> None:
    tone = status if status in ("success", "warning", "danger", "info") else "neutral"
    tone_cls = f"pb-factor-{tone}" if tone != "neutral" else ""
    detail_html = f'<div class="pb-factor-detail">{html.escape(detail)}</div>' if detail else ""
    st.markdown(
        html_block(
            f'<div class="pb-factor-card {tone_cls}">'
            f'<div class="pb-factor-title">{html.escape(title)}</div>'
            f'<div class="pb-factor-value">{html.escape(value)}</div>'
            f'{detail_html}</div>'
        ),
        unsafe_allow_html=True,
    )


def render_badge(text: str, kind: str = "neutral") -> str:
    cls = kind if kind in ("success", "warning", "danger", "info", "neutral") else "neutral"
    return f'<span class="pb-badge pb-badge-{cls}">{html.escape(text)}</span>'


def render_verification_checklist(
    rows: Sequence[Dict[str, object]],
    header_title: str = "Verification Factors",
    header_badge: str = "",
    header_badge_kind: str = "neutral",
) -> None:
    """Render a unified bordered checklist panel (no nested cards, optional threshold meter)."""
    h_badge = render_badge(header_badge, header_badge_kind) if header_badge else ""
    body = []
    for r in rows:
        label = html.escape(str(r.get("label", "")))
        val = html.escape(str(r.get("value", "—")))
        detail = html.escape(str(r.get("detail", "")))
        b_text = str(r.get("badge", ""))
        b_kind = str(r.get("badge_kind", "neutral"))
        meter_html = ""
        sim_val = r.get("similarity")
        thr_val = r.get("threshold")
        if isinstance(sim_val, (int, float)) and isinstance(thr_val, (int, float)):
            fill_pct = max(0.0, min(100.0, float(sim_val) * 100.0))
            thr_pct = max(0.0, min(100.0, float(thr_val) * 100.0))
            bar_color = "var(--pb-success)" if sim_val >= thr_val else "var(--pb-danger)"
            meter_html = (
                f'<div class="pb-sim-bar-wrap" aria-label="Similarity {fill_pct:.1f}% vs threshold {thr_pct:.1f}%">'
                f'<div class="pb-sim-bar-track">'
                f'<div class="pb-sim-bar-fill" style="width:{fill_pct:.1f}%;background:{bar_color};"></div>'
                f'<div class="pb-sim-bar-marker" style="left:{thr_pct:.1f}%;" title="Threshold {thr_val:.4f}"></div>'
                f'</div></div>'
            )
        detail_html = f'<div class="pb-check-detail">{detail}</div>' if detail else ""
        badge_html = render_badge(b_text, b_kind) if b_text else ""
        body.append(
            f'<div class="pb-check-row">'
            f'<div class="pb-check-left">'
            f'<div class="pb-check-label">{label}</div>'
            f'<div class="pb-check-value">{val}</div>'
            f'{detail_html}{meter_html}'
            f'</div>'
            f'<div>{badge_html}</div>'
            f'</div>'
        )
    st.markdown(
        html_block(
            f'<div class="pb-checklist">'
            f'<div class="pb-check-head"><span class="pb-check-head-title">{html.escape(header_title)}</span>{h_badge}</div>'
            f'{"".join(body)}</div>'
        ),
        unsafe_allow_html=True,
    )


def render_kv_list(pairs: Sequence[tuple[str, str, bool]]) -> None:
    """Render clean key-value metadata rows. Tuple: (key, value, is_mono)."""
    rows = []
    for key, val, is_mono in pairs:
        cls = "pb-kv-val pb-mono" if is_mono else "pb-kv-val"
        rows.append(
            f'<div class="pb-kv-row"><span class="pb-kv-key">{html.escape(str(key))}</span>'
            f'<span class="{cls}">{html.escape(str(val))}</span></div>'
        )
    st.markdown(html_block(f'<div class="pb-kv-list">{"".join(rows)}</div>'), unsafe_allow_html=True)


def render_decision_banner(label: str, body: str, severity: str = "info", code: str = "") -> None:
    sev = severity if severity in ("success", "warning", "danger", "info") else "info"
    icon = (
        ICONS["check_circle"]
        if sev == "success"
        else ICONS["x_circle"]
        if sev == "danger"
        else ICONS["alert"]
        if sev == "warning"
        else ICONS["info"]
    )
    badge_html = render_badge(code, sev) if code else ""
    st.markdown(
        html_block(
            f'<div class="pb-decision-banner pb-decision-{sev}" role="status">'
            f'<div class="pb-decision-icon">{icon}</div>'
            f'<div><div class="pb-decision-meta"><h2 class="pb-decision-title">{html.escape(label)}</h2>{badge_html}</div>'
            f'<p class="pb-decision-body">{html.escape(body)}</p></div></div>'
        ),
        unsafe_allow_html=True,
    )


def render_copy_button(
    text: str,
    label: str = "Copy Link",
    bg_color: str = "#465FFF",
    text_color: str = "#FFFFFF",
    secondary: bool = False,
    border_color: str = "#E4E7EC",
) -> None:
    """One-click clipboard copy button with fallback for non-HTTPS LAN contexts."""
    safe_json = json.dumps(text)
    safe_lbl = html.escape(label)
    safe_lbl_json = json.dumps(label)
    border_css = f"1px solid {border_color}" if secondary else f"1px solid {bg_color}"
    components.html(
        html_block(
            f"""
            <div style="font-family:Outfit,-apple-system,BlinkMacSystemFont,sans-serif;margin:0;padding:0;">
              <button id="cpbtn" onclick="copyText()" style="
                background:{bg_color};color:{text_color};border:{border_css};border-radius:10px;
                min-height:44px;height:44px;padding:0 16px;font-size:14px;font-weight:500;cursor:pointer;
                width:100%;display:flex;align-items:center;justify-content:center;gap:6px;
                transition:opacity 140ms ease;">
                {safe_lbl}
              </button>
            </div>
            <script>
              function copyText() {{
                const txt = {safe_json};
                const btn = document.getElementById('cpbtn');
                const done = () => {{
                  btn.innerText = 'Copied';
                  setTimeout(() => {{ btn.innerText = {safe_lbl_json}; }}, 1600);
                }};
                if (navigator.clipboard && window.isSecureContext) {{
                  navigator.clipboard.writeText(txt).then(done).catch(() => fallback(txt, done, btn));
                }} else {{
                  fallback(txt, done, btn);
                }}
              }}
              function fallback(txt, done, btn) {{
                const ta = document.createElement('textarea');
                ta.value = txt;
                ta.style.position = 'fixed';
                ta.style.opacity = '0';
                document.body.appendChild(ta);
                ta.select();
                try {{ document.execCommand('copy'); done(); }}
                catch (e) {{ btn.innerText = 'Copy manually'; }}
                document.body.removeChild(ta);
              }}
            </script>
            """
        ),
        height=46,
    )


def render_iphone_nfc_instructions() -> None:
    with st.expander("Write URL to NFC tag (iPhone NFC Tools)"):
        st.markdown(
            """
            1. Open **NFC Tools** → **Write** → **Add a record** → **URL / URI**.
            2. Paste the copied LAN NFC URL (avoid `localhost`).
            3. Tap **Write** and hold the top edge of the phone near the tag.
            4. Optional: record the tag serial UID via **Read** before assigning.

            Static NDEF URLs can be copied. Combine with QR verification and visual inspection.
            """
        )


def render_nfc_simulation_banner() -> None:
    st.markdown(
        html_block(
            f'<div class="pb-sim-banner" role="note">{ICONS["nfc"]}'
            f'<span><strong>Simulated NFC</strong> — software identifier only, not a physical tag read.</span></div>'
        ),
        unsafe_allow_html=True,
    )


def render_section_title(title: str, icon_name: str = "") -> None:
    icon = ICONS.get(icon_name, "")
    st.markdown(
        html_block(f'<div class="pb-section-title">{icon}<span>{html.escape(title)}</span></div>'),
        unsafe_allow_html=True,
    )


def render_admin_auth_gate(db: DatabaseService, key_prefix: str = "auth") -> Optional[dict]:
    user = st.session_state.get("auth_user")
    if user and user.get("role") == "admin":
        return user

    _, col_c, _ = st.columns([0.8, 1.8, 0.8])
    with col_c:
        st.markdown(
            html_block(
                f'<div style="display:flex;align-items:center;gap:0.5rem;margin:0.5rem 0 0.85rem 0;">'
                f'{ICONS["lock"]}<strong style="font-size:1rem;color:var(--pb-text);">Administrator sign-in</strong></div>'
            ),
            unsafe_allow_html=True,
        )
        if not db.has_admin():
            with st.form(f"{key_prefix}_setup_form"):
                full_name = st.text_input("Full name", value="Administrator")
                username = st.text_input("Username", value="admin")
                email = st.text_input("Email", placeholder="admin@company.com")
                pw1 = st.text_input("Password (min. 8 chars)", type="password")
                pw2 = st.text_input("Confirm password", type="password")
                if st.form_submit_button("Create account", type="primary", width="stretch"):
                    if len(username.strip()) < 3:
                        st.error("Username must be at least 3 characters.")
                    elif len(pw1) < 8:
                        st.error("Password must be at least 8 characters.")
                    elif pw1 != pw2:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            db.create_user(
                                username=username,
                                full_name=full_name or "Administrator",
                                email=email,
                                role="admin",
                                password=pw1,
                            )
                            st.session_state["auth_user"] = db.authenticate_user(username, pw1)
                            st.rerun()
                        except Exception:
                            st.error("Could not create administrator account.")
        else:
            with st.form(f"{key_prefix}_login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("Sign in", type="primary", width="stretch"):
                    auth_user = db.authenticate_user(username, password)
                    if auth_user and auth_user.get("role") == "admin":
                        st.session_state["auth_user"] = auth_user
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")
    return None
