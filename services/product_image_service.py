"""Centralized ProductImageService for deployment-safe image storage, resolution, compression, and fallbacks."""

from __future__ import annotations

import base64
import html
import io
import mimetypes
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageOps

from config.settings import MAX_UPLOAD_MB, PRODUCT_IMAGES_DIR, PROJECT_ROOT, SUPPORTED_IMAGE_EXTENSIONS

DEMO_CATALOG_IMAGES_REL = "assets/products/demo"
ALLOWED_EXTENSIONS = tuple(ext.lower() for ext in SUPPORTED_IMAGE_EXTENSIONS)
ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}
MAX_IMAGE_BYTES = MAX_UPLOAD_MB * 1024 * 1024


def to_portable_path(raw_path: str | Path | None) -> str:
    """
    Convert any absolute or relative path inside the project into a portable POSIX relative path.
    Example: 'C:\\...\\assets\\products\\demo\\lays_masala.webp' -> 'assets/products/demo/lays_masala.webp'.
    """
    if not raw_path:
        return ""
    text = str(raw_path).strip().replace("\\", "/")
    if not text:
        return ""
    # Already a clean project-relative path?
    if not (text.startswith("/") or (len(text) >= 2 and text[1] == ":")):
        return text.lstrip("./")
    # Try exact relative_to PROJECT_ROOT
    try:
        rel = Path(str(raw_path)).resolve().relative_to(PROJECT_ROOT.resolve())
        return rel.as_posix()
    except Exception:
        pass
    # Handle legacy Windows paths migrated to Linux containers
    for marker in ("assets/products/demo/", "data/product_images/", "data/uploads/", "assets/brand/"):
        idx = text.lower().find(marker)
        if idx >= 0:
            return text[idx:]
    return text


def resolve_image_path(raw_path: str | Path | None) -> Optional[Path]:
    """
    Resolve a stored image path safely across Windows/Linux deployments.
    Tries direct path, PROJECT_ROOT relative path, legacy marker extraction, and case-insensitive filename lookup.
    """
    if not raw_path:
        return None
    raw_str = str(raw_path).strip()
    if not raw_str:
        return None

    direct = Path(raw_str)
    if direct.is_file():
        return direct

    portable = to_portable_path(raw_str)
    if portable:
        candidate = PROJECT_ROOT / portable
        if candidate.is_file():
            return candidate
        # Case-insensitive fallback inside the target directory
        parent = candidate.parent
        target_low = candidate.name.lower()
        if parent.is_dir():
            for child in parent.iterdir():
                if child.is_file() and child.name.lower() == target_low:
                    return child
        # Fallback to demo catalog folder by filename only
        demo_dir = PROJECT_ROOT / DEMO_CATALOG_IMAGES_REL
        if demo_dir.is_dir():
            for child in demo_dir.iterdir():
                if child.is_file() and child.name.lower() == target_low:
                    return child
    return None


def get_image_mime_type(path: Path) -> str:
    """Return canonical MIME type for PNG, JPEG, or WebP images."""
    ext = path.suffix.lower()
    if ext == ".webp":
        return "image/webp"
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "image/png"


class ProductImageService:
    """Manages upload validation, compression, thumbnails, galleries, replacement, and safe rendering."""

    def __init__(self, storage_dir: Optional[Path] = None) -> None:
        self.storage_dir = Path(storage_dir) if storage_dir else PRODUCT_IMAGES_DIR
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_image_bytes(data: bytes, filename: str = "") -> Tuple[bool, str]:
        if not data:
            return False, "Image file is empty."
        if len(data) > MAX_IMAGE_BYTES:
            return False, f"Image exceeds maximum allowed size ({MAX_UPLOAD_MB} MB)."
        if filename:
            ext = Path(filename).suffix.lstrip(".").lower()
            if ext and ext not in ALLOWED_EXTENSIONS:
                return False, f"Unsupported format '.{ext}'. Use PNG, JPEG, or WebP."
        try:
            with Image.open(io.BytesIO(data)) as im:
                fmt = (im.format or "").upper()
                if fmt not in ("PNG", "JPEG", "WEBP"):
                    return False, f"Unsupported image encoding ({fmt or 'unknown'}). Use PNG, JPEG, or WebP."
                im.verify()
        except Exception:
            return False, "File could not be decoded as a valid image."
        return True, "OK"

    @staticmethod
    def compress_to_webp(
        data: bytes,
        *,
        max_size: int = 1024,
        square_pad: bool = False,
        quality: int = 86,
    ) -> bytes:
        """Normalize orientation, optionally pad to square, and compress to WebP."""
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA") and not square_pad:
                out_im = im.convert("RGBA")
            else:
                out_im = im.convert("RGB")
            out_im = ImageOps.contain(out_im, (max_size, max_size), Image.Resampling.LANCZOS)
            if square_pad:
                canvas = Image.new("RGB", (max_size, max_size), (255, 255, 255))
                ox = (max_size - out_im.width) // 2
                oy = (max_size - out_im.height) // 2
                canvas.paste(out_im, (ox, oy))
                out_im = canvas
            buf = io.BytesIO()
            out_im.save(buf, format="WEBP", quality=quality, method=6)
            return buf.getvalue()

    def save_uploaded_image(
        self,
        data: bytes,
        *,
        original_filename: str,
        product_code: str,
        role: str = "front",
        compress: bool = True,
    ) -> Dict[str, str]:
        """Validate, compress, store under data/product_images/, and return a portable relative path."""
        ok, msg = self.validate_image_bytes(data, filename=original_filename)
        if not ok:
            raise ValueError(msg)

        safe_code = "".join(c for c in product_code.upper() if c.isalnum() or c in ("-", "_")) or "PRODUCT"
        safe_role = "".join(c for c in role.lower() if c.isalnum() or c == "_") or "image"
        token = uuid.uuid4().hex[:8]
        target_dir = self.storage_dir / safe_code
        target_dir.mkdir(parents=True, exist_ok=True)

        if compress:
            payload = self.compress_to_webp(data, max_size=1024, square_pad=(safe_role == "front"), quality=86)
            out_name = f"{safe_role}_{token}.webp"
        else:
            ext = Path(original_filename).suffix.lower() or ".png"
            payload = data
            out_name = f"{safe_role}_{token}{ext}"

        out_path = target_dir / out_name
        out_path.write_bytes(payload)
        return {
            "role": safe_role,
            "file_path": to_portable_path(out_path),
            "original_filename": Path(original_filename).name[:120],
            "mime_type": get_image_mime_type(out_path),
        }

    @staticmethod
    def get_image_bytes(raw_path: str | Path | None) -> Optional[Tuple[bytes, str]]:
        """Read image bytes and MIME type safely from any stored path."""
        resolved = resolve_image_path(raw_path)
        if resolved is None or not resolved.is_file():
            return None
        try:
            return resolved.read_bytes(), get_image_mime_type(resolved)
        except Exception:
            return None

    @staticmethod
    def get_thumbnail_data_uri(raw_path: str | Path | None, size: int = 128) -> Optional[str]:
        """Generate a lightweight base64 WebP thumbnail data URI for crisp HTML cards & tables."""
        resolved = resolve_image_path(raw_path)
        if resolved is None or not resolved.is_file():
            return None
        try:
            with Image.open(resolved) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im = ImageOps.contain(im, (size, size), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="WEBP", quality=82)
            encoded = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/webp;base64,{encoded}"
        except Exception:
            return None

    @staticmethod
    def render_neutral_fallback_svg(label: str = "Product", size: int = 48) -> str:
        """Return a clean, accessible neutral vector fallback when a photograph is not yet uploaded."""
        safe = html.escape((label or "P").strip()[:1].upper() or "P")
        return (
            f"<span role='img' aria-label='{html.escape(label)}' "
            f"style='display:inline-flex;align-items:center;justify-content:center;"
            f"width:{size}px;height:{size}px;border-radius:10px;"
            f"background:var(--pb-surface-2,#EEF2F6);border:1px solid var(--pb-border,#E4E7EC);"
            f"color:var(--pb-muted,#667085);font-weight:600;font-size:{max(12, size // 3)}px;"
            f"flex-shrink:0;'>{safe}</span>"
        )

    @staticmethod
    def select_front_image(images: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not images:
            return None
        for img in images:
            if str(img.get("image_role") or "").lower() == "front" and resolve_image_path(img.get("file_path")):
                return img
        for img in images:
            if resolve_image_path(img.get("file_path")):
                return img
        return None
