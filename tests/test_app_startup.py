"""Smoke test confirming app.py and all UI modules compile and import cleanly."""

from __future__ import annotations

import py_compile
from pathlib import Path


def test_all_python_modules_compile() -> None:
    root = Path(__file__).resolve().parent.parent
    py_files = [
        p for p in root.rglob("*.py")
        if ".venv" not in p.parts and "__pycache__" not in p.parts
    ]
    assert len(py_files) >= 15
    for py_file in py_files:
        py_compile.compile(str(py_file), doraise=True)


def test_app_imports_cleanly() -> None:
    import app as pakbrand_app

    assert hasattr(pakbrand_app, "main")
    assert len(pakbrand_app.NAV_ITEMS) == 9
    assert len(set(pakbrand_app.NAV_ITEMS)) == len(pakbrand_app.NAV_ITEMS), "Duplicate nav items!"
    assert "Research & Methodology" not in pakbrand_app.NAV_ITEMS
    assert [g[0] for g in pakbrand_app.NAV_GROUPS] == [
        "OVERVIEW",
        "VERIFICATION",
        "PRODUCTS",
        "ACTIVITY",
        "SYSTEM",
    ]
    for required in (
        "Dashboard",
        "Verify Product",
        "Add Product",
        "Product Registry",
        "QR Scanner",
        "NFC Scanner",
        "Verification History",
        "AI Analytics",
        "Settings",
    ):
        assert required in pakbrand_app.NAV_ITEMS
