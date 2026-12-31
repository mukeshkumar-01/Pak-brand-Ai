"""Exact TailAdmin V2.0 Design System for PakBrand AI (Outfit font, #465FFF Brand Blue, Light & Dark)."""

from __future__ import annotations

import streamlit as st

# Exact TailAdmin V2.0 brand mark (from public/images/logo/logo-icon.svg)
BRAND_LOGO_SVG = (
    '<svg width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M0 8.42105C0 3.77023 3.77023 0 8.42105 0H23.5789C28.2298 0 32 3.77023 32 8.42105V23.5789'
    'C32 28.2298 28.2298 32 23.5789 32H8.42105C3.77023 32 0 28.2298 0 23.5789V8.42105Z" fill="#465FFF"/>'
    '<path d="M8.42 8.42C8.42 7.49 9.18 6.74 10.11 6.74C11.04 6.74 11.79 7.49 11.79 8.42V23.58'
    'C11.79 24.51 11.04 25.26 10.11 25.26C9.18 25.26 8.42 24.51 8.42 23.58V8.42Z" fill="white"/>'
    '<path d="M14.74 15.16C14.74 14.23 15.50 13.47 16.43 13.47C17.36 13.47 18.11 14.23 18.11 15.16V23.58'
    'C18.11 24.51 17.36 25.26 16.43 25.26C15.50 25.26 14.74 24.51 14.74 23.58V15.16Z" fill="white" fill-opacity="0.9"/>'
    '<path d="M21.05 10.95C21.05 10.02 21.81 9.26 22.74 9.26C23.67 9.26 24.42 10.02 24.42 10.95V23.58'
    'C24.42 24.51 23.67 25.26 22.74 25.26C21.81 25.26 21.05 24.51 21.05 23.58V10.95Z" fill="white" fill-opacity="0.72"/>'
    '</svg>'
)

ICONS: dict[str, str] = {
    "shield": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
    "dashboard": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/></svg>',
    "scan": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><line x1="7" y1="12" x2="17" y2="12"/></svg>',
    "plus": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
    "check_circle": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>',
    "alert": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    "qr": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="3" height="3"/><path d="M21 14h-3v3"/><path d="M21 21h-3v-3"/><path d="M17 21h-3"/></svg>',
    "nfc": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8.32a7.43 7.43 0 0 1 0 7.36"/><path d="M9.46 6.21a11.76 11.76 0 0 1 0 11.58"/><path d="M12.91 4.1a15.91 15.91 0 0 1 .01 15.8"/><path d="M16.37 2a20.16 20.16 0 0 1 0 20"/></svg>',
    "package": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>',
    "database": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/></svg>',
    "history": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/></svg>',
    "chart": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
    "settings": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.604.852.997 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
    "eye": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
    "lock": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
    "cpu": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/></svg>',
    "credit_card": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>',
    "search": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',
    "x_circle": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
    "info": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
}


def html_block(raw: str) -> str:
    """Strip indentation and blank lines so Markdown never treats HTML fragments as code blocks."""
    return "".join(line.strip() for line in raw.splitlines() if line.strip())


def get_palette(theme_mode: str = "light") -> dict[str, str]:
    """Exact TailAdmin V2.0 Light & Dark palettes extracted from src/index.css."""
    if theme_mode == "dark":
        return {
            "mode": "dark",
            "bg": "#101828",                      # Tailwind gray-900 (TailAdmin dark canvas)
            "header_bg": "#101828",               # TailAdmin AppHeader dark:bg-gray-900
            "sidebar_bg": "#101828",              # TailAdmin AppSidebar dark:bg-gray-900
            "sidebar_border": "#1D2939",          # gray-800
            "sidebar_text": "#D0D5DD",            # gray-300
            "sidebar_muted": "#98A2B3",           # gray-400
            "sidebar_hover": "rgba(255,255,255,0.05)",
            "sidebar_active_bg": "rgba(70, 95, 255, 0.14)",  # brand-500/14
            "sidebar_active_text": "#7592FF",     # brand-400
            "card_bg": "#171F2E",                 # TailAdmin index.css dark surface
            "card_subtle": "#1E2640",             # TailAdmin monthly-target dark track
            "icon_tile_bg": "#1F2A37",            # gray-800
            "icon_tile_color": "#F2F4F7",         # white/90
            "border": "#262D3C",                  # TailAdmin dark border
            "text": "#F2F4F7",                    # white/90
            "text_2": "#D0D5DD",                  # gray-300
            "muted": "#98A2B3",                   # gray-400
            "brand": "#7592FF",                   # TailAdmin brand-400 (5.72:1 AA on #171F2E dark cards!)
            "brand_hover": "#9CB9FF",             # TailAdmin brand-300
            "brand_btn_text": "#101828",          # 6.18:1 AA on #7592FF!
            "brand_soft": "rgba(70, 95, 255, 0.15)",
            "brand_border": "rgba(117, 146, 255, 0.35)",
            "brand_track": "#1E2640",
            "brand_light": "#9CB9FF",             # brand-300 (TailAdmin gauge gradient start)
            "accent": "#465FFF",
            "accent_soft": "rgba(70, 95, 255, 0.15)",
            "accent_border": "rgba(117, 146, 255, 0.35)",
            "secondary": "#38BDF8",               # sky-400 (AA+ on dark card)
            "secondary_soft": "rgba(11, 165, 236, 0.15)",
            "secondary_border": "rgba(11, 165, 236, 0.35)",
            "success": "#12B76A",                 # TailAdmin green-500
            "success_soft": "rgba(18, 183, 106, 0.15)",
            "success_border": "rgba(18, 183, 106, 0.34)",
            "warning": "#F79009",                 # TailAdmin amber/orange-500
            "warning_soft": "rgba(247, 144, 9, 0.15)",
            "warning_border": "rgba(247, 144, 9, 0.35)",
            "danger": "#F97066",                  # TailAdmin red-400 (AA+ on #171F2E)
            "danger_soft": "rgba(240, 68, 56, 0.15)",
            "danger_border": "rgba(240, 68, 56, 0.36)",
            "info": "#0BA5EC",
            "info_soft": "rgba(11, 165, 236, 0.15)",
            "placeholder": "#667085",
            "shadow": "0px 1px 2px 0px rgba(0, 0, 0, 0.28)",
            "shadow_hover": "0px 4px 12px -2px rgba(0, 0, 0, 0.40)",
            "plotly_template": "plotly_dark",
            "chart_grid": "#1F2937",
            "focus_ring": "0px 0px 0px 4px rgba(70, 95, 255, 0.22)",
            "color_scheme": "dark",
        }
    return {
        "mode": "light",
        "bg": "#F9FAFB",                          # Tailwind gray-50 (TailAdmin body bg)
        "header_bg": "#FFFFFF",                   # TailAdmin AppHeader bg-white
        "sidebar_bg": "#FFFFFF",                  # TailAdmin AppSidebar bg-white
        "sidebar_border": "#E4E7EC",              # gray-200
        "sidebar_text": "#344054",                # gray-700
        "sidebar_muted": "#667085",               # gray-500
        "sidebar_hover": "#F2F4F7",               # gray-100
        "sidebar_active_bg": "#ECF3FF",           # TailAdmin brand-50
        "sidebar_active_text": "#465FFF",         # TailAdmin brand-500
        "card_bg": "#FFFFFF",                     # bg-white
        "card_subtle": "#F2F4F7",                 # TailAdmin monthly-target outer gray-100
        "icon_tile_bg": "#F2F4F7",                # bg-gray-100
        "icon_tile_color": "#1D2939",             # text-gray-800
        "border": "#E4E7EC",                      # border-gray-200
        "text": "#1D2939",                        # text-gray-800
        "text_2": "#344054",                      # gray-700
        "muted": "#475467",                       # gray-600 (AA+ on both white & gray-100)
        "brand": "#465FFF",                       # TailAdmin brand-500
        "brand_hover": "#3641F5",                 # TailAdmin brand-600
        "brand_btn_text": "#FFFFFF",              # 4.71:1 AA on #465FFF!
        "brand_soft": "#ECF3FF",                  # brand-50
        "brand_border": "#C2D6FF",                # brand-200
        "brand_track": "#E4E7EC",                 # gray-200
        "brand_light": "#9CB9FF",                 # brand-300
        "accent": "#465FFF",
        "accent_soft": "#ECF3FF",
        "accent_border": "#C2D6FF",
        "secondary": "#026AA2",                   # sky-700 (AA+ on white)
        "secondary_soft": "#F0F9FF",
        "secondary_border": "#B9E6FE",
        "success": "#027A48",                     # green-700 (5.40:1 AA on white & green-50)
        "success_soft": "#ECFDF3",                # green-50
        "success_border": "#ABEFC6",
        "warning": "#B54708",                     # amber-700 (5.43:1 AA on white & amber-50)
        "warning_soft": "#FFFAEB",                # amber-50
        "warning_border": "#FEDF89",
        "danger": "#D92D20",                      # red-600
        "danger_soft": "#FEF3F2",                 # red-50
        "danger_border": "#FECDCA",
        "info": "#026AA2",                        # sky-700
        "info_soft": "#F0F9FF",                   # sky-50
        "placeholder": "#98A2B3",                 # gray-400
        "shadow": "0px 1px 2px 0px rgba(16, 24, 40, 0.05)",
        "shadow_hover": "0px 4px 8px -2px rgba(16, 24, 40, 0.10), 0px 2px 4px -2px rgba(16, 24, 40, 0.06)",
        "plotly_template": "plotly_white",
        "chart_grid": "#F2F4F7",                  # TailAdmin apexcharts-gridline gray-100
        "focus_ring": "0px 0px 0px 4px rgba(70, 95, 255, 0.12)",
        "color_scheme": "light",
    }


def apply_theme(theme_mode: str = "light", hide_sidebar: bool = False) -> dict[str, str]:
    """Inject faithful TailAdmin V2.0 CSS across Streamlit & BaseWeb widgets (Light & Dark)."""
    p = get_palette(theme_mode)
    hide_sb_css = (
        """
        section[data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapseButton"] {
            display: none !important;
        }
        """
        if hide_sidebar
        else ""
    )

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {{
        color-scheme: {p['color_scheme']};
        --ta-bg: {p['bg']};
        --ta-header-bg: {p['header_bg']};
        --ta-sidebar: {p['sidebar_bg']};
        --ta-sidebar-border: {p['sidebar_border']};
        --ta-sidebar-text: {p['sidebar_text']};
        --ta-sidebar-muted: {p['sidebar_muted']};
        --ta-sidebar-hover: {p['sidebar_hover']};
        --ta-sidebar-active-bg: {p['sidebar_active_bg']};
        --ta-sidebar-active-text: {p['sidebar_active_text']};
        --pb-card: {p['card_bg']};
        --pb-subtle: {p['card_subtle']};
        --ta-icon-bg: {p['icon_tile_bg']};
        --ta-icon-color: {p['icon_tile_color']};
        --pb-border: {p['border']};
        --pb-text: {p['text']};
        --pb-muted: {p['muted']};
        --ta-brand: {p['brand']};
        --ta-brand-hover: {p['brand_hover']};
        --ta-brand-btn-text: {p['brand_btn_text']};
        --ta-brand-soft: {p['brand_soft']};
        --ta-brand-border: {p['brand_border']};
        --pb-secondary: {p['secondary']};
        --pb-secondary-soft: {p['secondary_soft']};
        --pb-secondary-border: {p['secondary_border']};
        --pb-success: {p['success']};
        --pb-success-soft: {p['success_soft']};
        --pb-success-border: {p['success_border']};
        --pb-warning: {p['warning']};
        --pb-warning-soft: {p['warning_soft']};
        --pb-warning-border: {p['warning_border']};
        --pb-danger: {p['danger']};
        --pb-danger-soft: {p['danger_soft']};
        --pb-danger-border: {p['danger_border']};
        --pb-info: {p['info']};
        --pb-info-soft: {p['info_soft']};
        --pb-placeholder: {p['placeholder']};
        --ta-shadow: {p['shadow']};
        --ta-shadow-hover: {p['shadow_hover']};
        --ta-focus-ring: {p['focus_ring']};
    }}

    {hide_sb_css}

    html, body, [class*="css"] {{
        font-family: 'Outfit', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        -webkit-font-smoothing: antialiased;
    }}

    #MainMenu, footer, .stAppDeployButton, [data-testid="stAppDeployButton"], [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
        display: none !important;
        visibility: hidden !important;
        height: 0 !important;
    }}
    header[data-testid="stHeader"] {{
        background: transparent;
    }}
    header[data-testid="stHeader"] button,
    [data-testid="collapsedControl"],
    [data-testid="collapsedControl"] button,
    [data-testid="stSidebarCollapseButton"] button {{
        color: var(--pb-text) !important;
        background: var(--pb-card) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 10px !important;
    }}
    header[data-testid="stHeader"] button *,
    [data-testid="collapsedControl"] *,
    [data-testid="stSidebarCollapseButton"] button * {{
        color: var(--pb-text) !important;
        fill: var(--pb-text) !important;
        stroke: var(--pb-text) !important;
    }}

    .stApp, [data-testid="stAppViewContainer"] {{
        background-color: var(--ta-bg) !important;
        color: var(--pb-text) !important;
        overflow-x: clip;
    }}

    .block-container {{
        padding: 1rem 1.75rem 2.5rem 1.75rem;
        max-width: 1440px;
        width: 100%;
    }}

    /* TailAdmin V2.0 Top Header Bar (AppHeader) */
    .ta-topbar {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        background: var(--ta-header-bg);
        border: 1px solid var(--pb-border);
        border-radius: 16px;
        padding: 0.65rem 1rem;
        margin-bottom: 1.25rem;
        box-shadow: var(--ta-shadow);
        flex-wrap: wrap;
    }}
    .ta-topbar-search {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        border: 1px solid var(--pb-border);
        background: var(--ta-bg);
        border-radius: 10px;
        padding: 0.42rem 0.7rem;
        min-width: 240px;
        max-width: 380px;
        flex: 1;
        color: var(--pb-muted);
        font-size: 0.85rem;
    }}
    .ta-topbar-kbd {{
        font-family: 'Outfit', sans-serif;
        font-size: 0.72rem;
        font-weight: 500;
        color: var(--pb-muted);
        border: 1px solid var(--pb-border);
        background: var(--pb-card);
        border-radius: 6px;
        padding: 0.1rem 0.4rem;
    }}
    .ta-topbar-right {{
        display: flex;
        align-items: center;
        gap: 0.7rem;
    }}
    .ta-status-chip {{
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        font-size: 0.76rem;
        font-weight: 500;
        padding: 0.28rem 0.65rem;
        border-radius: 999px;
        border: 1px solid var(--pb-border);
        background: var(--pb-card);
        color: var(--pb-text);
    }}
    .ta-user-pill {{
        display: flex;
        align-items: center;
        gap: 0.55rem;
        font-size: 0.84rem;
        font-weight: 500;
        color: var(--pb-text);
    }}
    .ta-avatar {{
        width: 34px;
        height: 34px;
        border-radius: 999px;
        background: var(--ta-brand-soft);
        color: var(--ta-sidebar-active-text);
        border: 1px solid var(--ta-brand-border);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 0.78rem;
        font-weight: 700;
    }}

    /* Safe media scaling & white QR quiet zones */
    [data-testid="stImage"] img {{
        max-width: 100%;
        height: auto;
        object-fit: contain;
        border-radius: 10px;
    }}
    .pb-qr-surface,
    .st-key-qr_box_settings [data-testid="stImage"],
    .st-key-qr_box_dp [data-testid="stImage"],
    .st-key-qr_box_scan [data-testid="stImage"],
    .st-key-qr_box_verify [data-testid="stImage"],
    .st-key-qr_box_nfc [data-testid="stImage"] {{
        background: #FFFFFF !important;
        padding: 10px;
        border-radius: 12px;
        border: 1px solid #E4E7EC;
        display: inline-block;
        max-width: 100%;
    }}
    .st-key-qr_box_settings [data-testid="StyledFullScreenButton"],
    .st-key-qr_box_dp [data-testid="StyledFullScreenButton"] {{
        display: none !important;
    }}
    .st-key-qr_box_settings [data-testid="stImageCaption"],
    .st-key-qr_box_settings [data-testid="stImageCaption"] *,
    .st-key-qr_box_settings [data-testid="stCaptionContainer"],
    .st-key-qr_box_settings [data-testid="stCaptionContainer"] *,
    .st-key-qr_box_dp [data-testid="stImageCaption"],
    .st-key-qr_box_dp [data-testid="stImageCaption"] *,
    .st-key-qr_box_scan [data-testid="stImageCaption"],
    .st-key-qr_box_scan [data-testid="stImageCaption"] *,
    .st-key-qr_box_verify [data-testid="stImageCaption"],
    .st-key-qr_box_verify [data-testid="stImageCaption"] *,
    .st-key-qr_box_nfc [data-testid="stImageCaption"],
    .st-key-qr_box_nfc [data-testid="stImageCaption"] * {{
        color: #475467 !important;
        font-weight: 500 !important;
    }}

    /* ------------------------------------------------------------------ */
    /* TAILADMIN SIDEBAR                                                  */
    /* ------------------------------------------------------------------ */
    section[data-testid="stSidebar"] {{
        background-color: var(--ta-sidebar) !important;
        border-right: 1px solid var(--ta-sidebar-border) !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
        gap: 0.16rem;
    }}
    .pb-brand {{
        display: flex;
        align-items: center;
        gap: 0.7rem;
        padding: 0.35rem 0.25rem 0.95rem 0.25rem;
        margin-bottom: 0.4rem;
    }}
    .pb-brand-name {{
        font-size: 1.25rem;
        font-weight: 700;
        color: var(--pb-text) !important;
        letter-spacing: -0.025em;
        line-height: 1.1;
    }}
    .ta-menu-heading {{
        display: block;
        font-size: 0.72rem;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--ta-sidebar-muted) !important;
        padding: 0.75rem 0.75rem 0.35rem 0.75rem;
        margin-bottom: 0.12rem;
    }}
    section[data-testid="stSidebar"] .st-key-sb_nav [data-testid="stVerticalBlock"] {{
        gap: 0.28rem;
    }}
    section[data-testid="stSidebar"] .stButton > button {{
        justify-content: flex-start !important;
        text-align: left !important;
        padding: 0.48rem 0.78rem !important;
        border-radius: 8px !important;
        font-size: 0.875rem !important;
        font-weight: 500 !important;
        min-height: 2.35rem !important;
        box-shadow: none !important;
    }}
    section[data-testid="stSidebar"] .stButton > button > div {{
        justify-content: flex-start !important;
        width: 100% !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="secondary"] {{
        background-color: transparent !important;
        border: 1px solid transparent !important;
        color: var(--ta-sidebar-text) !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="secondary"] p,
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="secondary"] span {{
        color: var(--ta-sidebar-text) !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="secondary"]:hover {{
        background-color: var(--ta-sidebar-hover) !important;
        color: var(--pb-text) !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="primary"] {{
        background-color: var(--ta-sidebar-active-bg) !important;
        border: 1px solid transparent !important;
        color: var(--ta-sidebar-active-text) !important;
        font-weight: 600 !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="primary"] p,
    section[data-testid="stSidebar"] .st-key-sb_nav .stButton > button[kind="primary"] span {{
        color: var(--ta-sidebar-active-text) !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_footer .stButton > button {{
        justify-content: center !important;
        background-color: var(--pb-card) !important;
        color: var(--pb-text) !important;
        border: 1px solid var(--pb-border) !important;
    }}
    section[data-testid="stSidebar"] .st-key-sb_footer .stButton > button p {{
        color: var(--pb-text) !important;
    }}

    /* ------------------------------------------------------------------ */
    /* TYPOGRAPHY & TAILADMIN COMPONENTS                                  */
    /* ------------------------------------------------------------------ */
    .pb-page-header {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.75rem;
        margin-bottom: 1.15rem;
    }}
    .pb-page-title {{
        font-size: 1.5rem;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: var(--pb-text);
        margin: 0;
        line-height: 1.25;
        overflow-wrap: anywhere;
    }}
    .pb-page-sub {{
        font-size: 0.875rem;
        color: var(--pb-muted);
        margin: 0.15rem 0 0 0;
    }}
    .pb-section-title {{
        font-size: 1.08rem;
        font-weight: 600;
        color: var(--pb-text);
        margin: 0.25rem 0 0.65rem 0;
        display: flex;
        align-items: center;
        gap: 0.45rem;
    }}
    .pb-section-title svg {{ color: var(--ta-brand); flex-shrink: 0; }}
    .pb-divider {{ height: 1px; background: var(--pb-border); margin: 1.25rem 0; }}
    .pb-mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 0.8125rem; overflow-wrap: anywhere; }}

    /* TailAdmin Card (rounded-2xl border-gray-200 bg-white p-5/6) */
    .pb-card {{
        background: var(--pb-card);
        border: 1px solid var(--pb-border);
        border-radius: 16px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1rem;
        box-shadow: var(--ta-shadow);
        overflow-wrap: anywhere;
    }}

    /* Exact TailAdmin MetricCard (src/pages/main/dashboard/ecommerce/components/metrics/metric-card.tsx) */
    .pb-kpi-card {{
        background: var(--pb-card);
        border: 1px solid var(--pb-border);
        border-radius: 16px;
        padding: 1.25rem;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        transition: border-color 0.14s ease, box-shadow 0.14s ease;
    }}
    .pb-kpi-card:hover {{
        border-color: var(--ta-brand-border);
        box-shadow: var(--ta-shadow-hover);
    }}
    .ta-kpi-icon-box {{
        width: 48px;
        height: 48px;
        border-radius: 12px;
        background: var(--ta-icon-bg);
        color: var(--ta-icon-color);
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 1.15rem;
    }}
    .pb-kpi-label {{
        font-size: 0.875rem;
        font-weight: 400;
        color: var(--pb-muted);
        margin-bottom: 0.35rem;
    }}
    .ta-kpi-bottom {{
        display: flex;
        align-items: flex-end;
        justify-content: space-between;
        gap: 0.5rem;
        flex-wrap: wrap;
    }}
    .pb-kpi-value {{
        font-size: 1.85rem;
        font-weight: 700;
        color: var(--pb-text);
        letter-spacing: -0.02em;
        line-height: 1.1;
        font-variant-numeric: tabular-nums;
    }}
    .pb-kpi-foot {{
        display: inline-flex;
        align-items: center;
        gap: 0.2rem;
        font-size: 0.78rem;
        font-weight: 500;
        color: var(--pb-success);
        background: var(--pb-success-soft);
        padding: 0.22rem 0.62rem;
        border-radius: 999px;
        white-space: nowrap;
    }}
    .pb-kpi-foot-neutral {{ color: var(--pb-muted); background: var(--ta-icon-bg); }}
    .pb-kpi-foot-danger  {{ color: var(--pb-danger); background: var(--pb-danger-soft); }}
    .pb-kpi-foot-warning {{ color: var(--pb-warning); background: var(--pb-warning-soft); }}

    /* TailAdmin MonthlyTarget-style nested gauge card shell */
    .ta-target-shell {{
        background: var(--pb-subtle);
        border: 1px solid var(--pb-border);
        border-radius: 16px;
        overflow: hidden;
    }}
    .ta-target-inner {{
        background: var(--pb-card);
        border-radius: 15px;
        padding: 1.25rem 1.35rem 0.75rem 1.35rem;
        border-bottom: 1px solid var(--pb-border);
    }}
    .ta-target-stats {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        padding: 1rem 0.75rem;
        text-align: center;
    }}
    .ta-target-stat-lbl {{ font-size: 0.78rem; color: var(--pb-muted); margin-bottom: 0.2rem; }}
    .ta-target-stat-val {{ font-size: 1.12rem; font-weight: 700; color: var(--pb-text); }}
    .ta-target-sep {{ border-right: 1px solid var(--pb-border); }}

    /* TailAdmin Light Badges (components/ui/badge.tsx) */
    .pb-badge {{
        display: inline-flex;
        align-items: center;
        gap: 0.28rem;
        padding: 0.2rem 0.62rem;
        border-radius: 8px;
        font-size: 0.75rem;
        font-weight: 500;
        white-space: nowrap;
    }}
    .pb-badge-success {{ background: var(--pb-success-soft); color: var(--pb-success); }}
    .pb-badge-warning {{ background: var(--pb-warning-soft); color: var(--pb-warning); }}
    .pb-badge-danger  {{ background: var(--pb-danger-soft);  color: var(--pb-danger); }}
    .pb-badge-info    {{ background: var(--ta-brand-soft);   color: var(--ta-sidebar-active-text); }}
    .pb-badge-neutral {{ background: var(--ta-icon-bg);      color: var(--pb-muted); }}

    /* Stepper */
    .pb-stepper {{ display: flex; align-items: center; gap: 0.5rem; margin: 0 0 1.2rem 0; flex-wrap: wrap; }}
    .pb-step {{
        display: inline-flex; align-items: center; gap: 0.45rem;
        padding: 0.35rem 0.8rem; border-radius: 999px;
        border: 1px solid var(--pb-border); background: var(--pb-card);
        font-size: 0.82rem; font-weight: 500; color: var(--pb-muted);
    }}
    .pb-step-active {{ border-color: var(--ta-brand-border); background: var(--ta-brand-soft); color: var(--ta-sidebar-active-text); font-weight: 600; }}
    .pb-step-done {{ border-color: var(--pb-success-border); color: var(--pb-success); }}
    .pb-step-num {{
        width: 20px; height: 20px; border-radius: 999px;
        display: inline-flex; align-items: center; justify-content: center;
        font-size: 0.72rem; font-weight: 700;
        background: var(--ta-icon-bg); color: var(--pb-text);
    }}
    .pb-step-active .pb-step-num {{ background: var(--ta-brand); color: #FFFFFF; }}
    .pb-step-done .pb-step-num {{ background: var(--pb-success-soft); color: var(--pb-success); }}

    /* Empty State */
    .pb-empty {{
        background: var(--pb-card);
        border: 1px dashed var(--pb-border);
        border-radius: 16px;
        padding: 2rem 1.5rem;
        text-align: center;
    }}
    .pb-empty-icon {{
        width: 44px; height: 44px; border-radius: 12px;
        background: var(--ta-icon-bg); color: var(--pb-muted);
        display: inline-flex; align-items: center; justify-content: center;
        margin-bottom: 0.65rem;
    }}
    .pb-empty-title {{ font-size: 0.96rem; font-weight: 600; color: var(--pb-text); margin-bottom: 0.25rem; }}
    .pb-empty-desc {{ font-size: 0.84rem; color: var(--pb-muted); margin: 0; }}

    /* Factor Cards & Decision Banner */
    .pb-factor-card {{
        background: var(--pb-card);
        border: 1px solid var(--pb-border);
        border-left: 3px solid var(--pb-border);
        border-radius: 14px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 0.65rem;
        overflow-wrap: anywhere;
    }}
    .pb-factor-success {{ border-left-color: var(--pb-success); }}
    .pb-factor-warning {{ border-left-color: var(--pb-warning); }}
    .pb-factor-danger  {{ border-left-color: var(--pb-danger); }}
    .pb-factor-info    {{ border-left-color: var(--ta-brand); }}
    .pb-factor-title {{ font-size: 0.72rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--pb-muted); margin-bottom: 0.2rem; }}
    .pb-factor-value {{ font-size: 1.02rem; font-weight: 600; color: var(--pb-text); }}
    .pb-factor-detail {{ font-size: 0.8rem; color: var(--pb-muted); margin-top: 0.14rem; }}

    .pb-decision-banner {{ border-radius: 16px; padding: 1.15rem 1.35rem; border: 1px solid var(--pb-border); margin: 0.85rem 0 1rem 0; }}
    .pb-decision-success {{ background: var(--pb-success-soft); border-color: var(--pb-success-border); }}
    .pb-decision-warning {{ background: var(--pb-warning-soft); border-color: var(--pb-warning-border); }}
    .pb-decision-danger  {{ background: var(--pb-danger-soft);  border-color: var(--pb-danger-border); }}
    .pb-decision-info    {{ background: var(--ta-brand-soft);   border-color: var(--ta-brand-border); }}
    .pb-decision-title {{ font-size: 1.18rem; font-weight: 600; color: var(--pb-text); margin: 0.3rem 0 0.2rem 0; }}
    .pb-decision-body {{ font-size: 0.88rem; color: var(--pb-text); margin: 0; line-height: 1.5; }}

    .pb-sim-banner {{
        background: var(--pb-warning-soft);
        border: 1px solid var(--pb-warning-border);
        border-left: 3px solid var(--pb-warning);
        border-radius: 12px;
        padding: 0.7rem 1rem;
        color: var(--pb-text);
        font-size: 0.84rem;
        margin-bottom: 0.85rem;
        display: flex;
        align-items: center;
        gap: 0.55rem;
    }}

    /* ------------------------------------------------------------------ */
    /* TAILADMIN BUTTONS (components/ui/button.tsx)                       */
    /* ------------------------------------------------------------------ */
    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primaryFormSubmit"],
    .stDownloadButton > button[kind="primary"] {{
        background-color: #465FFF !important;
        border: 1px solid #465FFF !important;
        color: #FFFFFF !important;
        font-weight: 500 !important;
        border-radius: 10px !important;
        min-height: 2.55rem !important;
        padding: 0.5rem 1rem !important;
        box-shadow: var(--ta-shadow) !important;
        white-space: normal !important;
        line-height: 1.2 !important;
    }}
    .stButton > button[kind="primary"] p,
    .stButton > button[kind="primary"] span,
    .stFormSubmitButton > button[kind="primary"] p,
    .stFormSubmitButton > button[kind="primary"] span,
    .stFormSubmitButton > button[kind="primaryFormSubmit"] p,
    .stFormSubmitButton > button[kind="primaryFormSubmit"] span,
    .stDownloadButton > button[kind="primary"] p,
    .stDownloadButton > button[kind="primary"] span {{
        color: #FFFFFF !important;
    }}
    .stButton > button[kind="primary"]:not(:disabled):hover,
    .stFormSubmitButton > button[kind="primary"]:not(:disabled):hover,
    .stFormSubmitButton > button[kind="primaryFormSubmit"]:not(:disabled):hover,
    .stDownloadButton > button[kind="primary"]:hover {{
        background-color: #3641F5 !important;
        border-color: #3641F5 !important;
        box-shadow: var(--ta-focus-ring) !important;
    }}
    .stButton > button[kind="primary"]:disabled,
    .stFormSubmitButton > button[kind="primary"]:disabled,
    .stFormSubmitButton > button[kind="primaryFormSubmit"]:disabled {{
        opacity: 0.45 !important;
        cursor: not-allowed !important;
    }}

    .stButton > button[kind="secondary"],
    .stFormSubmitButton > button[kind="secondary"],
    .stFormSubmitButton > button[kind="secondaryFormSubmit"],
    .stDownloadButton > button[kind="secondary"],
    .stDownloadButton > button:not([kind="primary"]) {{
        background-color: var(--pb-card) !important;
        color: var(--pb-text) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 10px !important;
        min-height: 2.55rem !important;
        font-weight: 500 !important;
        white-space: normal !important;
        line-height: 1.2 !important;
        box-shadow: var(--ta-shadow) !important;
    }}
    .stButton > button[kind="secondary"] p,
    .stFormSubmitButton > button[kind="secondary"] p,
    .stFormSubmitButton > button[kind="secondaryFormSubmit"] p,
    .stDownloadButton > button[kind="secondary"] p,
    .stDownloadButton > button:not([kind="primary"]) p {{
        color: var(--pb-text) !important;
    }}
    .stButton > button[kind="secondary"]:hover,
    .stDownloadButton > button:not([kind="primary"]):hover {{
        background-color: var(--ta-sidebar-hover) !important;
        border-color: var(--ta-brand-border) !important;
    }}
    button:focus-visible, input:focus-visible, textarea:focus-visible {{
        outline: none !important;
        box-shadow: var(--ta-focus-ring) !important;
    }}

    /* ------------------------------------------------------------------ */
    /* ALL STREAMLIT & BASEWEB FORM CONTROLS                              */
    /* ------------------------------------------------------------------ */
    [data-testid="stMain"] .stRadio label,
    [data-testid="stMain"] .stRadio label p,
    [data-testid="stMain"] .stCheckbox label,
    [data-testid="stMain"] .stCheckbox label p,
    [data-testid="stMain"] .stCheckbox span,
    [data-testid="stMain"] .stToggle label p,
    [data-testid="stMain"] [data-baseweb="radio"] div,
    [data-testid="stMain"] [data-baseweb="radio"] span,
    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] label {{
        color: var(--pb-text) !important;
    }}
    .stCaption,
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p {{
        color: var(--pb-muted) !important;
    }}

    .stApp input,
    .stApp textarea,
    .stApp [data-baseweb="input"],
    .stApp [data-baseweb="base-input"],
    .stApp [data-baseweb="textarea"] {{
        background-color: var(--pb-card) !important;
        color: var(--pb-text) !important;
        border-color: var(--pb-border) !important;
    }}
    .stApp input::placeholder,
    .stApp textarea::placeholder {{
        color: var(--pb-placeholder) !important;
        opacity: 1 !important;
    }}
    .stApp [data-testid="stNumberInput"] button {{
        background-color: var(--pb-subtle) !important;
        color: var(--pb-text) !important;
        border-color: var(--pb-border) !important;
    }}

    /* Selectbox + popup menu (verified dark chevron fix!) */
    .stApp [data-testid="stSelectbox"] > div,
    .stApp [data-testid="stSelectbox"] div[data-baseweb="select"],
    .stApp [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
    .stApp [data-testid="stSelectbox"] button,
    .stApp [data-baseweb="select"] > div {{
        background-color: var(--pb-card) !important;
        color: var(--pb-text) !important;
        border-color: var(--pb-border) !important;
    }}
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div > div *,
    .stApp [data-testid="stSelectbox"] span,
    .stApp [data-baseweb="select"] span,
    .stApp [data-baseweb="select"] svg {{
        background-color: transparent !important;
        color: var(--pb-text) !important;
    }}
    .stApp [data-testid="stSelectbox"] svg,
    .stApp [data-baseweb="select"] svg {{
        fill: var(--pb-text) !important;
        color: var(--pb-text) !important;
        background: transparent !important;
    }}
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] button {{
        background-color: var(--pb-card) !important;
        border: none !important;
    }}
    div[data-baseweb="popover"],
    div[data-baseweb="popover"] > div,
    ul[data-baseweb="menu"],
    div[data-baseweb="menu"],
    [data-testid="stVirtualDropdown"],
    ul[role="listbox"],
    div[role="listbox"],
    div[data-baseweb="calendar"],
    div[data-baseweb="datepicker"],
    [data-testid="stTooltipContent"],
    [data-testid="stDialog"] {{
        background-color: var(--pb-card) !important;
        border: 1px solid var(--pb-border) !important;
        color: var(--pb-text) !important;
        box-shadow: var(--ta-shadow-hover) !important;
    }}
    div[data-baseweb="calendar"] *,
    div[data-baseweb="datepicker"] *,
    [data-testid="stTooltipContent"] * {{
        color: var(--pb-text) !important;
    }}
    li[role="option"],
    li[data-baseweb="menu-item"],
    div[role="option"] {{
        background-color: var(--pb-card) !important;
        color: var(--pb-text) !important;
    }}
    li[role="option"] *,
    li[data-baseweb="menu-item"] *,
    div[role="option"] * {{
        color: var(--pb-text) !important;
    }}
    li[role="option"]:hover,
    li[role="option"][aria-selected="true"],
    li[data-baseweb="menu-item"]:hover,
    div[role="option"]:hover,
    div[role="option"][aria-selected="true"] {{
        background-color: var(--ta-brand-soft) !important;
        color: var(--ta-sidebar-active-text) !important;
    }}
    li[role="option"]:hover *,
    li[role="option"][aria-selected="true"] *,
    div[role="option"]:hover *,
    div[role="option"][aria-selected="true"] * {{
        color: var(--ta-sidebar-active-text) !important;
    }}

    /* Uploader & Camera */
    .stApp [data-testid="stFileUploaderDropzone"] {{
        background-color: var(--pb-card) !important;
        border: 1.5px dashed var(--pb-border) !important;
        border-radius: 14px !important;
        color: var(--pb-text) !important;
    }}
    .stApp [data-testid="stFileUploaderDropzone"] * {{ color: var(--pb-muted) !important; }}
    .stApp [data-testid="stFileUploaderDropzone"] button {{
        background-color: var(--pb-subtle) !important;
        color: var(--pb-text) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 10px !important;
    }}
    .stApp [data-testid="stCameraInput"] > div {{
        background-color: var(--pb-card) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 14px !important;
    }}
    .stApp [data-testid="stCameraInput"] button {{
        background-color: var(--pb-subtle) !important;
        color: var(--pb-text) !important;
        border: 1px solid var(--pb-border) !important;
    }}

    /* Forms, Tabs, Expanders, Bordered Containers */
    .stApp [data-testid="stForm"],
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: var(--pb-card) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 16px !important;
        box-shadow: var(--ta-shadow) !important;
    }}
    .stApp [data-testid="stForm"] {{ padding: 1.25rem !important; }}
    .stTabs [data-baseweb="tab-list"] {{
        gap: 0.25rem;
        border-bottom: 1px solid var(--pb-border);
        overflow-x: auto;
        flex-wrap: nowrap;
    }}
    .stTabs [data-baseweb="tab"] {{
        padding: 0.52rem 0.9rem;
        font-size: 0.875rem;
        font-weight: 500;
        color: var(--pb-muted) !important;
        white-space: nowrap;
    }}
    .stTabs [data-baseweb="tab"][aria-selected="true"] {{
        color: var(--ta-sidebar-active-text) !important;
        font-weight: 600 !important;
    }}
    .stTabs [data-baseweb="tab-highlight"] {{ background-color: var(--ta-brand) !important; }}

    [data-testid="stExpander"] {{
        background: var(--pb-card) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 14px !important;
        box-shadow: var(--ta-shadow);
    }}
    [data-testid="stExpander"] details > summary,
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary:hover {{
        background-color: var(--pb-subtle) !important;
        color: var(--pb-text) !important;
        border-radius: 14px !important;
    }}
    [data-testid="stExpander"] details[open] > summary {{
        border-bottom: 1px solid var(--pb-border) !important;
        border-radius: 14px 14px 0 0 !important;
    }}
    [data-testid="stExpander"] summary *,
    [data-testid="stExpander"] summary svg {{
        color: var(--pb-text) !important;
        fill: var(--pb-text) !important;
    }}
    [data-testid="stCodeBlock"] pre,
    [data-testid="stCode"] pre {{
        background-color: var(--pb-subtle) !important;
        color: var(--pb-text) !important;
        border: 1px solid var(--pb-border) !important;
        border-radius: 10px !important;
        overflow-x: auto !important;
    }}

    /* Clean single-layer Alerts */
    [data-testid="stAlert"] {{ border: none !important; background: transparent !important; padding: 0 !important; }}
    [data-testid="stAlert"] > div {{
        background-color: var(--pb-subtle) !important;
        color: var(--pb-text) !important;
        border: 1px solid var(--pb-border) !important;
        border-left: 3px solid var(--ta-brand) !important;
        border-radius: 12px !important;
    }}
    [data-testid="stAlert"] div[role="alert"],
    [data-testid="stAlert"] div[role="alert"] div {{
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) > div {{
        background-color: var(--pb-warning-soft) !important;
        border-color: var(--pb-warning-border) !important;
        border-left: 3px solid var(--pb-warning) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) > div {{
        background-color: var(--pb-success-soft) !important;
        border-color: var(--pb-success-border) !important;
        border-left: 3px solid var(--pb-success) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) > div {{
        background-color: var(--pb-danger-soft) !important;
        border-color: var(--pb-danger-border) !important;
        border-left: 3px solid var(--pb-danger) !important;
    }}
    [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) > div {{
        background-color: var(--ta-brand-soft) !important;
        border-color: var(--ta-brand-border) !important;
        border-left: 3px solid var(--ta-brand) !important;
    }}
    [data-testid="stAlert"] p,
    [data-testid="stAlert"] span,
    [data-testid="stAlert"] strong,
    [data-testid="stAlert"] svg {{
        color: var(--pb-text) !important;
        fill: currentColor !important;
    }}

    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] strong,
    [data-testid="stMarkdownContainer"] li,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p {{
        color: var(--pb-text);
    }}
    [data-testid="stMarkdownContainer"] code {{
        background-color: var(--pb-subtle);
        color: var(--pb-text);
        border: 1px solid var(--pb-border);
        padding: 0.08rem 0.35rem;
        border-radius: 6px;
    }}

    /* TailAdmin Tables & Mobile Cards */
    .pb-table-wrap {{
        width: 100%;
        border: 1px solid var(--pb-border);
        border-radius: 16px;
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
        background: var(--pb-card);
    }}
    .pb-table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
    .pb-table:has(thead) {{ min-width: 760px; }}
    .pb-table td.pb-mono, .pb-table td {{ vertical-align: middle; }}
    .pb-table td:nth-child(2) {{ white-space: nowrap; }}
    .pb-table th {{
        text-align: left;
        padding: 0.72rem 1rem;
        color: var(--pb-muted);
        font-weight: 500;
        font-size: 0.75rem;
        border-bottom: 1px solid var(--pb-border);
        background: var(--pb-card);
        white-space: nowrap;
    }}
    .pb-table td {{
        padding: 0.78rem 1rem;
        border-bottom: 1px solid var(--pb-border);
        color: var(--pb-text);
        overflow-wrap: anywhere;
    }}
    .pb-table tr:last-child td {{ border-bottom: none; }}
    .pb-table .pb-badge {{ white-space: normal; line-height: 1.25; }}

    .pb-mobile-cards {{ display: none; }}
    .pb-reg-card {{
        background: var(--pb-card);
        border: 1px solid var(--pb-border);
        border-radius: 16px;
        padding: 1rem;
        margin-bottom: 0.75rem;
    }}

    /* Shared TailAdmin-styled helpers used across sub-pages */
    .pb-sb-sep {{ height: 1px; background: var(--ta-sidebar-border); margin: 0.7rem 0 0.55rem 0; }}
    .pb-sb-account {{ display: flex; justify-content: space-between; align-items: center; padding: 0.2rem 0.35rem 0.55rem 0.35rem; font-size: 0.8rem; }}
    .pb-sb-user {{ color: var(--pb-text); font-weight: 600; }}
    .pb-sb-role {{ color: var(--ta-sidebar-muted); }}
    .pb-public-bar {{ display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; padding: 0.75rem 1rem; border-radius: 14px; background: var(--pb-card); border: 1px solid var(--pb-border); margin-bottom: 1rem; }}
    .pb-rail {{ display: flex; gap: 0.65rem; margin-bottom: 1.25rem; flex-wrap: wrap; }}
    .pb-rail-step {{ flex: 1; min-width: 110px; }}
    .pb-rail-bar {{ height: 4px; border-radius: 999px; background: var(--pb-border); margin-bottom: 0.4rem; }}
    .pb-rail-step.is-active .pb-rail-bar {{ background: var(--ta-brand); }}
    .pb-rail-step.is-done .pb-rail-bar {{ background: var(--pb-success); }}
    .pb-rail-label {{ display: flex; align-items: center; gap: 0.35rem; font-size: 0.79rem; color: var(--pb-muted); font-weight: 500; }}
    .pb-rail-step.is-active .pb-rail-label {{ color: var(--ta-sidebar-active-text); font-weight: 600; }}
    .pb-rail-step.is-done .pb-rail-label {{ color: var(--pb-success); }}
    .pb-metrics-strip {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 0.9rem; margin-bottom: 1.1rem; }}
    .pb-metric-cell {{ background: var(--pb-card); border: 1px solid var(--pb-border); border-radius: 16px; padding: 1rem 1.15rem; }}
    .pb-metric-label {{ display: flex; align-items: center; gap: 0.4rem; font-size: 0.8rem; color: var(--pb-muted); margin-bottom: 0.3rem; }}
    .pb-metric-value {{ font-size: 1.5rem; font-weight: 700; color: var(--pb-text); }}
    .pb-metric-value.is-success {{ color: var(--pb-success); }}
    .pb-metric-value.is-danger {{ color: var(--pb-danger); }}
    .pb-metric-note {{ font-size: 0.75rem; color: var(--pb-muted); margin-top: 0.15rem; }}
    .pb-checklist {{ background: var(--pb-card); border: 1px solid var(--pb-border); border-radius: 16px; overflow: hidden; margin-bottom: 0.9rem; }}
    .pb-check-head {{ display: flex; justify-content: space-between; align-items: center; padding: 0.85rem 1.1rem; border-bottom: 1px solid var(--pb-border); background: var(--pb-subtle); }}
    .pb-check-head-title {{ font-weight: 600; font-size: 0.9rem; color: var(--pb-text); }}
    .pb-check-row {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 0.75rem; padding: 0.8rem 1.1rem; border-bottom: 1px solid var(--pb-border); }}
    .pb-check-row:last-child {{ border-bottom: none; }}
    .pb-check-label {{ font-size: 0.74rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--pb-muted); }}
    .pb-check-value {{ font-size: 0.95rem; font-weight: 600; color: var(--pb-text); margin-top: 0.12rem; }}
    .pb-check-detail {{ font-size: 0.8rem; color: var(--pb-muted); margin-top: 0.12rem; }}
    .pb-sim-bar-wrap {{ margin-top: 0.4rem; max-width: 260px; }}
    .pb-sim-bar-track {{ position: relative; height: 6px; border-radius: 999px; background: var(--pb-border); }}
    .pb-sim-bar-fill {{ height: 100%; border-radius: 999px; }}
    .pb-sim-bar-marker {{ position: absolute; top: -3px; width: 2px; height: 12px; background: var(--pb-text); }}
    .pb-kv-list {{ background: var(--pb-card); border: 1px solid var(--pb-border); border-radius: 16px; overflow: hidden; margin-bottom: 0.85rem; }}
    .pb-kv-row {{ display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; padding: 0.7rem 1rem; border-bottom: 1px solid var(--pb-border); font-size: 0.85rem; }}
    .pb-kv-row:last-child {{ border-bottom: none; }}
    .pb-kv-key {{ color: var(--pb-muted); }}
    .pb-kv-val {{ color: var(--pb-text); font-weight: 500; text-align: right; overflow-wrap: anywhere; }}
    .pb-decision-banner {{ display: flex; gap: 0.9rem; align-items: flex-start; }}
    .pb-decision-icon {{ flex-shrink: 0; margin-top: 0.15rem; }}
    .pb-decision-meta {{ display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }}

    .js-plotly-plot, .plotly, .plot-container {{ max-width: 100% !important; }}
    [data-testid="stDataFrame"], [data-testid="stTable"] {{ max-width: 100%; overflow-x: auto; }}

    /* Responsive Breakpoints */
    @media (max-width: 1024px) {{
        .block-container {{ padding: 1rem 1.15rem 2rem 1.15rem; }}
        .ta-topbar-search {{ min-width: 180px; }}
    }}
    @media (max-width: 768px) {{
        .block-container {{ padding: 0.9rem 0.9rem 2rem 0.9rem !important; }}
        .pb-page-title {{ font-size: 1.35rem; }}
        .pb-card, .pb-kpi-card {{ padding: 1rem !important; }}
        .ta-topbar {{ margin-top: 2.35rem !important; }}
        .ta-topbar-search {{ display: none !important; }}
        .stButton > button,
        .stButton > button[kind="primary"],
        .stButton > button[kind="secondary"],
        .stDownloadButton > button,
        .stDownloadButton > button[kind="primary"],
        .stDownloadButton > button[kind="secondary"],
        .stDownloadButton > button:not([kind="primary"]),
        .stFormSubmitButton > button,
        .stFormSubmitButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primaryFormSubmit"],
        .stFormSubmitButton > button[kind="secondary"],
        .stApp input,
        .stApp textarea,
        .stApp [data-baseweb="select"] > div,
        .stApp [data-testid="stFileUploaderDropzone"] button {{
            min-height: 44px !important;
        }}
        .stApp input, .stApp textarea {{ font-size: 16px !important; }}
        [data-testid="stHorizontalBlock"] {{ gap: 0.75rem !important; }}
    }}
    @media (max-width: 640px) {{
        .pb-desktop-table {{ display: none !important; }}
        .pb-mobile-cards {{ display: block !important; }}
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)
    return p


def style_plotly_fig(fig, palette: dict[str, str]):
    """Match TailAdmin ApexCharts typography, crisp horizontal gridlines, and hover tooltips."""
    fig.update_layout(
        template=palette["plotly_template"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=palette["text"], family="Outfit, sans-serif", size=12),
        title_font=dict(color=palette["text"], size=14),
        legend=dict(font=dict(color=palette["muted"], size=11)),
        hoverlabel=dict(
            bgcolor=palette["card_bg"],
            font=dict(color=palette["text"]),
            bordercolor=palette["border"],
        ),
    )
    fig.update_xaxes(
        title_font=dict(color=palette["muted"], size=11),
        tickfont=dict(color=palette["muted"], size=11),
        gridcolor="rgba(0,0,0,0)",
        linecolor=palette["border"],
        zerolinecolor=palette["chart_grid"],
    )
    fig.update_yaxes(
        title_font=dict(color=palette["muted"], size=11),
        tickfont=dict(color=palette["muted"], size=11),
        gridcolor=palette["chart_grid"],
        linecolor="rgba(0,0,0,0)",
        zerolinecolor=palette["chart_grid"],
    )
    return fig
