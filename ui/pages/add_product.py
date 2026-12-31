"""Add Product — 4-step registration wizard with inline validation, XSS escaping, and idempotent submit."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, List

import streamlit as st

from config.settings import (
    CUSTOM_AI_CLASS_LABEL,
    DEFAULT_CLASS_BRANDS,
    DEFAULT_CLASS_CATEGORIES,
    SUPPORTED_IMAGE_EXTENSIONS,
    get_app_base_url,
    get_supported_classes,
)
from services.database import DatabaseService
from services.identity_service import IdentityService, save_uploaded_product_image
from services.pcsc_nfc import (
    assurance_for_mode,
    get_reader_status,
    scan_physical_card,
    validate_nfc_number,
    validate_physical_uid,
)
from ui.components import (
    render_admin_auth_gate,
    render_iphone_nfc_instructions,
    render_kv_list,
    render_page_header,
    render_step_indicator,
)

IMAGE_SLOTS = [
    ("front", "Front"),
    ("back", "Back"),
    ("logo", "Brand logo"),
    ("packaging", "Packaging"),
    ("label", "Label"),
]

STEP_LABELS = ["Details", "Images", "QR & NFC", "Review"]


def _init_draft() -> Dict[str, Any]:
    if "ap_draft" not in st.session_state:
        first_cls = get_supported_classes()[0] if get_supported_classes() else CUSTOM_AI_CLASS_LABEL
        st.session_state["ap_draft"] = {
            "ai_class": first_cls,
            "product_name": first_cls if first_cls != CUSTOM_AI_CLASS_LABEL else "",
            "brand_name": DEFAULT_CLASS_BRANDS.get(first_cls, ""),
            "manufacturer_name": DEFAULT_CLASS_BRANDS.get(first_cls, ""),
            "category": DEFAULT_CLASS_CATEGORIES.get(first_cls, "FMCG"),
            "country": "Pakistan",
            "weight_volume": "",
            "price": 0.0,
            "currency": "PKR",
            "sku": "",
            "batch_number": f"BATCH-{datetime.now(timezone.utc).strftime('%Y%m')}-01",
            "mfg_date": date.today(),
            "has_expiry": True,
            "exp_date": date(date.today().year + 1, date.today().month, min(date.today().day, 28)),
            "status": "active",
            "description": "",
            "nfc_mode": "iphone_ndef",
            "nfc_card_num": "",
            "nfc_card_uid": "",
            "phys_uid": "",
            "nfc_reader_name": "",
        }
    if "add_prod_images" not in st.session_state:
        st.session_state["add_prod_images"] = {}
    if "add_prod_extra_images" not in st.session_state:
        st.session_state["add_prod_extra_images"] = []
    if "ap_step" not in st.session_state:
        st.session_state["ap_step"] = 0
    if "ap_submit_token" not in st.session_state:
        st.session_state["ap_submit_token"] = uuid.uuid4().hex
    return st.session_state["ap_draft"]


def _validate_details(d: Dict[str, Any]) -> List[str]:
    errs = []
    if not str(d.get("product_name", "")).strip():
        errs.append("Product name is required.")
    if not str(d.get("brand_name", "")).strip():
        errs.append("Brand name is required.")
    if not str(d.get("manufacturer_name", "")).strip():
        errs.append("Manufacturer name is required.")
    if not str(d.get("batch_number", "")).strip():
        errs.append("Batch number is required.")
    if d.get("has_expiry") and d.get("exp_date") and d["exp_date"] < d["mfg_date"]:
        errs.append("Expiry date cannot precede manufacturing date.")
    return errs


def _validate_nfc(d: Dict[str, Any]) -> List[str]:
    errs = []
    if d.get("nfc_mode") in ("physical", "manual"):
        ok_fmt, fmt_err = validate_nfc_number(str(d.get("nfc_card_num", "")))
        if not ok_fmt:
            errs.append(fmt_err)
    if str(d.get("phys_uid", "")).strip():
        ok_u, uid_err = validate_physical_uid(str(d["phys_uid"]))
        if not ok_u:
            errs.append(uid_err)
    return errs


def _clear_draft() -> None:
    for k in ("ap_draft", "add_prod_images", "add_prod_extra_images", "ap_step", "ap_submit_token", "ap_last_done_token"):
        st.session_state.pop(k, None)


def render_add_product(
    db: DatabaseService,
    identity: IdentityService,
    palette: Dict[str, str],
    open_product_page: Callable[[str], None],
) -> None:
    render_page_header("Add Product", "Register product details, reference images, and signed QR / NFC identity.")

    admin_user = render_admin_auth_gate(db, key_prefix="add_prod_auth")
    if admin_user is None:
        return

    draft = _init_draft()
    step = int(st.session_state["ap_step"])
    base_url = get_app_base_url(db)
    ai_options = get_supported_classes() + [CUSTOM_AI_CLASS_LABEL]

    render_step_indicator(STEP_LABELS, step)

    if step == 0:
        with st.container(border=True):
            idx_cls = ai_options.index(draft["ai_class"]) if draft["ai_class"] in ai_options else 0
            ai_class = st.selectbox("Model class *", ai_options, index=idx_cls, key="ap_w_cls")
            is_custom = ai_class == CUSTOM_AI_CLASS_LABEL
            if is_custom:
                st.caption("Custom products receive signed QR and NFC identities, while visual AI matching stays unavailable.")

            if ai_class != draft["ai_class"]:
                draft["ai_class"] = ai_class
                if not is_custom:
                    draft["product_name"] = ai_class
                    draft["brand_name"] = DEFAULT_CLASS_BRANDS.get(ai_class, "")
                    draft["manufacturer_name"] = DEFAULT_CLASS_BRANDS.get(ai_class, "")
                    draft["category"] = DEFAULT_CLASS_CATEGORIES.get(ai_class, "FMCG")
                else:
                    draft["product_name"] = ""
                    draft["brand_name"] = ""
                    draft["manufacturer_name"] = ""

            c1, c2, c3 = st.columns(3)
            with c1:
                draft["product_name"] = st.text_input("Product name *", value=draft["product_name"])
                draft["brand_name"] = st.text_input("Brand *", value=draft["brand_name"])
                draft["manufacturer_name"] = st.text_input("Manufacturer *", value=draft["manufacturer_name"])
                draft["category"] = st.text_input("Category *", value=draft["category"])
                draft["country"] = st.text_input("Country of origin *", value=draft["country"])
            with c2:
                draft["weight_volume"] = st.text_input("Weight / volume", value=draft["weight_volume"], placeholder="50g")
                draft["price"] = st.number_input("Price", min_value=0.0, value=float(draft["price"]), step=10.0)
                cur_list = ["PKR", "USD", "EUR", "GBP", "AED", "SAR"]
                draft["currency"] = st.selectbox("Currency", cur_list, index=cur_list.index(draft["currency"]))
                draft["sku"] = st.text_input("SKU", value=draft["sku"], placeholder="KOL-SL-050")
                draft["batch_number"] = st.text_input("Batch number *", value=draft["batch_number"])
            with c3:
                draft["mfg_date"] = st.date_input("Manufacturing date *", value=draft["mfg_date"])
                draft["has_expiry"] = st.checkbox("Include expiry date", value=bool(draft["has_expiry"]))
                if draft["has_expiry"]:
                    draft["exp_date"] = st.date_input("Expiry date", value=draft["exp_date"])
                st_opts = ["active", "revoked"]
                draft["status"] = st.selectbox("Initial status *", st_opts, index=st_opts.index(draft["status"]), format_func=lambda s: s.title())

            draft["description"] = st.text_area("Description (optional)", value=draft["description"], height=68)

        _, n_col = st.columns([3, 1])
        with n_col:
            if st.button("Next: Images", type="primary", width="stretch", key="ap_next_0"):
                errs = _validate_details(draft)
                if errs:
                    for e in errs:
                        st.error(e)
                else:
                    st.session_state["ap_step"] = 1
                    st.rerun()

    elif step == 1:
        with st.container(border=True):
            imgs = st.session_state["add_prod_images"]
            cols = st.columns(3)
            for idx, (role, lbl) in enumerate(IMAGE_SLOTS):
                with cols[idx % 3]:
                    vk = st.session_state.get(f"ap_ver_{role}", 0)
                    up = st.file_uploader(lbl, type=list(SUPPORTED_IMAGE_EXTENSIONS), key=f"ap_up_{role}_{vk}")
                    if up is not None:
                        imgs[role] = {"bytes": up.getvalue(), "name": up.name}
                    if role in imgs:
                        st.image(imgs[role]["bytes"], caption=lbl, width="stretch")
                        if st.button("Remove", key=f"ap_rm_{role}", width="stretch"):
                            imgs.pop(role, None)
                            st.session_state[f"ap_ver_{role}"] = vk + 1
                            st.rerun()

            extra_ver = st.session_state.get("ap_extra_ver", 0)
            extras = st.file_uploader(
                "Additional photos",
                type=list(SUPPORTED_IMAGE_EXTENSIONS),
                accept_multiple_files=True,
                key=f"ap_extra_{extra_ver}",
            )
            if extras:
                seen = {(x["name"], len(x["bytes"])) for x in st.session_state["add_prod_extra_images"]}
                for xf in extras:
                    raw = xf.getvalue()
                    if (xf.name, len(raw)) not in seen:
                        st.session_state["add_prod_extra_images"].append({"bytes": raw, "name": xf.name})
            if st.session_state["add_prod_extra_images"]:
                ec = st.columns(min(4, len(st.session_state["add_prod_extra_images"])))
                for i, item in enumerate(list(st.session_state["add_prod_extra_images"])):
                    with ec[i % len(ec)]:
                        st.image(item["bytes"], caption=item["name"], width="stretch")
                        if st.button("Remove", key=f"ap_rm_x_{i}", width="stretch"):
                            st.session_state["add_prod_extra_images"].pop(i)
                            st.session_state["ap_extra_ver"] = extra_ver + 1
                            st.rerun()

        b1, _, b2 = st.columns([1, 2, 1])
        with b1:
            if st.button("Back", width="stretch", key="ap_back_1"):
                st.session_state["ap_step"] = 0
                st.rerun()
        with b2:
            if st.button("Next: QR & NFC", type="primary", width="stretch", key="ap_next_1"):
                st.session_state["ap_step"] = 2
                st.rerun()

    elif step == 2:
        with st.container(border=True):
            mode_map = {
                "iPhone NFC URL (NDEF)": "iphone_ndef",
                "Manual NFC entry": "manual",
                "Simulated NFC": "simulated",
                "USB PC/SC reader": "physical",
                "Skip NFC": "none",
            }
            inv = {v: k for k, v in mode_map.items()}
            lbls = list(mode_map.keys())
            cur_idx = lbls.index(inv.get(draft["nfc_mode"], lbls[0]))
            picked = st.radio("NFC identity method", lbls, index=cur_idx, horizontal=True, key="ap_w_nfc_mode")
            draft["nfc_mode"] = mode_map[picked]

            if draft["nfc_mode"] == "iphone_ndef":
                st.caption(f"Next reference: `{identity.preview_next_nfc_ref()}` · Base URL: `{base_url}`")
                draft["phys_uid"] = st.text_input(
                    "Physical tag UID (optional)",
                    value=draft["phys_uid"],
                    placeholder="04:A2:3B:9C:12:4E:80",
                )
                if draft["phys_uid"].strip():
                    ok_u, msg_u = validate_physical_uid(draft["phys_uid"])
                    if not ok_u:
                        st.error(msg_u)
                render_iphone_nfc_instructions()

            elif draft["nfc_mode"] == "manual":
                draft["nfc_card_num"] = st.text_input(
                    "NFC card number *",
                    value=draft["nfc_card_num"],
                    placeholder="NFC-04A2B1C3D4",
                )
                if draft["nfc_card_num"].strip():
                    ok_f, msg_f = validate_nfc_number(draft["nfc_card_num"])
                    if not ok_f:
                        st.error(msg_f)

            elif draft["nfc_mode"] == "simulated":
                st.warning("Simulation mode — software demo identifier, not a physical NFC card read.")
                st.caption(f"Assigned ID on save: `{identity.preview_next_sim_nfc_number()}`")

            elif draft["nfc_mode"] == "physical":
                rstat = get_reader_status()
                if rstat.connected:
                    r_idx = st.selectbox(
                        "Reader",
                        range(len(rstat.readers)),
                        format_func=lambda i: rstat.readers[i],
                    )
                    if st.button("Scan NFC Card", key="ap_w_scan"):
                        with st.spinner("Waiting for card..."):
                            outcome = scan_physical_card(reader_index=r_idx, timeout_seconds=8.0)
                        if outcome.ok:
                            draft["nfc_card_num"] = outcome.card_number or ""
                            draft["nfc_card_uid"] = outcome.card_uid or ""
                            draft["nfc_reader_name"] = outcome.reader_name
                            st.success("Card detected.")
                        else:
                            st.warning(outcome.message)
                else:
                    st.info("No USB reader connected. Choose another method above.")
                draft["nfc_card_num"] = st.text_input("Card number *", value=draft["nfc_card_num"])

            st.caption(f"Assurance: {assurance_for_mode(draft['nfc_mode'])}")

        b1, _, b2 = st.columns([1, 2, 1])
        with b1:
            if st.button("Back", width="stretch", key="ap_back_2"):
                st.session_state["ap_step"] = 1
                st.rerun()
        with b2:
            if st.button("Next: Review", type="primary", width="stretch", key="ap_next_2"):
                errs = _validate_nfc(draft)
                if errs:
                    for e in errs:
                        st.error(e)
                else:
                    st.session_state["ap_step"] = 3
                    st.rerun()

    else:
        total_imgs = len(st.session_state["add_prod_images"]) + len(st.session_state["add_prod_extra_images"])
        # Safe HTML-escaped key-value review summary (fixes prior XSS flaw)
        render_kv_list(
            [
                ("Product Name", str(draft["product_name"]), False),
                ("Brand", str(draft["brand_name"]), False),
                ("Manufacturer", str(draft["manufacturer_name"]), False),
                ("Model Class", str(draft["ai_class"]), False),
                ("Batch Number", str(draft["batch_number"]), True),
                ("Manufacturing Date", str(draft["mfg_date"]), True),
                ("Expiry Date", str(draft["exp_date"]) if draft["has_expiry"] else "Not set", True),
                ("Reference Images", f"{total_imgs} attached", False),
                ("NFC Method", str(draft["nfc_mode"]).replace("_", " ").title(), False),
                ("QR Code Signing", "Ed25519 (auto-issued on registration)", False),
            ]
        )

        st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)
        b1, b_cancel, b2 = st.columns([1, 1, 1.4])
        with b1:
            if st.button("Back", width="stretch", key="ap_back_3"):
                st.session_state["ap_step"] = 2
                st.rerun()
        with b_cancel:
            if st.button("Discard Draft", type="secondary", width="stretch", key="ap_discard"):
                _clear_draft()
                st.rerun()
        with b2:
            if st.button("Register Product", type="primary", width="stretch", key="ap_register_btn"):
                token = st.session_state.get("ap_submit_token")
                if token and st.session_state.get("ap_last_done_token") == token:
                    st.info("Already registered.")
                    return

                errs = _validate_details(draft) + _validate_nfc(draft)
                if errs:
                    for e in errs:
                        st.error(e)
                    return

                try:
                    saved_images: List[Dict[str, str]] = []
                    for role, meta in st.session_state["add_prod_images"].items():
                        fp = save_uploaded_product_image(meta["bytes"], role=role, original_name=meta["name"])
                        saved_images.append({"role": role, "file_path": fp, "original_filename": meta["name"]})
                    for meta in st.session_state["add_prod_extra_images"]:
                        fp = save_uploaded_product_image(meta["bytes"], role="reference", original_name=meta["name"])
                        saved_images.append({"role": "reference", "file_path": fp, "original_filename": meta["name"]})

                    created = identity.register_complete_product(
                        product_name=draft["product_name"],
                        brand_name=draft["brand_name"],
                        manufacturer_name=draft["manufacturer_name"],
                        category=draft["category"],
                        description=draft["description"],
                        country_of_origin=draft["country"],
                        weight_volume=draft["weight_volume"],
                        price=float(draft["price"]) if float(draft["price"]) > 0 else None,
                        currency=draft["currency"],
                        sku=draft["sku"],
                        batch_number=draft["batch_number"],
                        manufacturing_date=draft["mfg_date"].isoformat(),
                        expiry_date=draft["exp_date"].isoformat() if (draft["has_expiry"] and draft["exp_date"]) else None,
                        status=draft["status"],
                        ai_class_name=draft["ai_class"],
                        uploaded_images=saved_images,
                        nfc_mode=draft["nfc_mode"],
                        nfc_card_number=draft["nfc_card_num"],
                        nfc_card_uid=draft["nfc_card_uid"],
                        physical_uid=draft["phys_uid"],
                        nfc_reader_name=draft["nfc_reader_name"],
                        base_url=base_url,
                        registered_by_id=int(admin_user["id"]),
                        actor_username=str(admin_user["username"]),
                    )
                    st.session_state["ap_last_done_token"] = token
                    pcode = created["product_code"]
                    _clear_draft()
                    st.session_state["just_registered_code"] = pcode
                    open_product_page(pcode)
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("Registration failed. Check for duplicate serial or NFC values and try again.")
