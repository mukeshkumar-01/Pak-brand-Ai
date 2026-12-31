"""Central configuration and path management for PakBrand AI."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
ASSETS_DIR: Path = PROJECT_ROOT / "assets"
MODELS_DIR: Path = ASSETS_DIR / "models"
REPORTS_DIR: Path = ASSETS_DIR / "reports"
FINAL_EVAL_DIR: Path = REPORTS_DIR / "Final_Evaluation"

DATA_DIR: Path = PROJECT_ROOT / "data"
UPLOADS_DIR: Path = DATA_DIR / "uploads"
PRODUCT_IMAGES_DIR: Path = DATA_DIR / "product_images"
QR_EXPORTS_DIR: Path = DATA_DIR / "qr_exports"
CARDS_EXPORT_DIR: Path = DATA_DIR / "cards"
KEYS_DIR: Path = PROJECT_ROOT / "keys"

CUSTOM_AI_CLASS_LABEL = "Custom / Unsupported (AI Unavailable)"
DEFAULT_APP_BASE_URL = "https://pakbrandai.streamlit.app"

YOLO_MODEL_PATH: Path = MODELS_DIR / "best.pt"
MOBILENET_WEIGHTS_PATH: Path = MODELS_DIR / "mobilenet_features.pt"
REFERENCE_FEATURES_PATH: Path = MODELS_DIR / "reference_features.pt"
THRESHOLDS_PATH: Path = MODELS_DIR / "thresholds.json"
MODEL_CONFIG_PATH: Path = ASSETS_DIR / "config.json"

PRIVATE_KEY_PATH: Path = KEYS_DIR / "ed25519_private.pem"
PUBLIC_KEY_PATH: Path = KEYS_DIR / "ed25519_public.pem"

APP_NAME = "PakBrand AI"
APP_TAGLINE = "Verify with Confidence."
PROJECT_TITLE = "A Secure AI-Based Multi-Factor Framework for Brand Authentication"
UNIVERSITY_NAME = "Iqra University"
DEVELOPER_NAME = "Muhammad Saad"
VERSION = "1.0.0"

SUPPORTED_IMAGE_EXTENSIONS = ("jpg", "jpeg", "png", "webp")
MAX_UPLOAD_MB = 15

# Default categories mapped to supported Pakistani FMCG product classes
DEFAULT_CLASS_CATEGORIES: Dict[str, str] = {
    "Fresher Guava": "Beverages",
    "Islamabad Tea": "Tea & Hot Beverages",
    "Kolson Slanty": "Snacks",
    "LU Candi": "Biscuits & Confectionery",
    "LU Prince": "Biscuits & Confectionery",
    "Meezan Ultra Rich Tea": "Tea & Hot Beverages",
    "Shezan Apple": "Beverages",
    "Sooper": "Biscuits & Confectionery",
    "Super Crisp": "Snacks",
    "Supreme Tea": "Tea & Hot Beverages",
    "Tapal Danedar": "Tea & Hot Beverages",
}

DEFAULT_CLASS_BRANDS: Dict[str, str] = {
    "Fresher Guava": "Fresher",
    "Islamabad Tea": "Islamabad Tea",
    "Kolson Slanty": "Kolson",
    "LU Candi": "LU (Continental Biscuits)",
    "LU Prince": "LU (Continental Biscuits)",
    "Meezan Ultra Rich Tea": "Meezan",
    "Shezan Apple": "Shezan",
    "Sooper": "Peek Freans (EBM)",
    "Super Crisp": "Super Crisp",
    "Supreme Tea": "Brooke Bond Supreme",
    "Tapal Danedar": "Tapal Tea",
}


def ensure_runtime_dirs() -> None:
    """Create local runtime directories safely if missing."""
    for directory in (DATA_DIR, UPLOADS_DIR, PRODUCT_IMAGES_DIR, QR_EXPORTS_DIR, CARDS_EXPORT_DIR, KEYS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def get_lan_ip() -> str:
    """Best-effort local LAN IP detection for mobile Wi-Fi QR testing."""
    import socket

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = str(sock.getsockname()[0])
        sock.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_app_base_url(db: Any = None) -> str:
    """Resolve configurable APP_BASE_URL from env/secrets, SQLite setting, or localhost default."""
    env_url = get_secret_or_env("APP_BASE_URL")
    if env_url:
        return env_url.strip().rstrip("/")
    if db is not None:
        try:
            saved = db.get_setting("app_base_url", "").strip()
            if saved:
                return saved.rstrip("/")
        except Exception:
            pass
    return DEFAULT_APP_BASE_URL


def get_secret_or_env(key: str, default: str | None = None) -> str | None:
    """Read configuration from environment variables or Streamlit secrets without crashing."""
    env_val = os.environ.get(key)
    if env_val is not None and env_val != "":
        return env_val
    try:
        import streamlit as st

        if hasattr(st, "secrets") and key in st.secrets:
            val = st.secrets[key]
            if val is not None and str(val) != "":
                return str(val)
    except Exception:
        pass
    return default


def get_db_path() -> Path:
    """Return active SQLite database path."""
    override = get_secret_or_env("PAKBRAND_DB_PATH")
    if override:
        p = Path(override)
        return p if p.is_absolute() else (PROJECT_ROOT / p)
    return DATA_DIR / "pakbrand.db"


def load_model_config() -> Dict[str, Any]:
    """Load the supplied assets/config.json file."""
    if not MODEL_CONFIG_PATH.is_file():
        raise FileNotFoundError(f"Model configuration not found: {MODEL_CONFIG_PATH}")
    with MODEL_CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_thresholds() -> Dict[str, float]:
    """Load full-precision per-class similarity thresholds from assets/models/thresholds.json."""
    if not THRESHOLDS_PATH.is_file():
        raise FileNotFoundError(f"Thresholds file not found: {THRESHOLDS_PATH}")
    with THRESHOLDS_PATH.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)
    return {str(k): float(v) for k, v in raw.items()}


def get_supported_classes() -> List[str]:
    """Return ordered class names from assets/config.json."""
    cfg = load_model_config()
    classes = cfg.get("classes", [])
    return [str(c) for c in classes]
