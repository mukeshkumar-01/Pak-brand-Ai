"""Ed25519 cryptographically signed QR code generation, verification, and decoding service."""

from __future__ import annotations

import base64
import hashlib
import io
import ipaddress
import json
import os
import re
import secrets
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import qrcode
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from PIL import Image

from config.settings import (
    PRIVATE_KEY_PATH,
    PUBLIC_KEY_PATH,
    ensure_runtime_dirs,
    get_secret_or_env,
)

PAYLOAD_PREFIX = "PB1"
PAYLOAD_PREFIX_V2 = "PB2"
NFC_TOKEN_PREFIX = "N1"
PAYLOAD_VERSION = 1
PAYLOAD_VERSION_V2 = 2
PAYLOAD_TYPE = "PAKBRAND_AUTH"
URL_PATTERN = re.compile(r"^\s*(https?|ftp|javascript|data|file):", re.IGNORECASE)


def build_nfc_verification_url(token: str, base_url: str = "https://pakbrandai.streamlit.app") -> str:
    """Build a short NDEF-friendly verification URL carrying the separate N1 NFC signed token."""
    base = (base_url or "https://pakbrandai.streamlit.app").strip().rstrip("/")
    encoded = urllib.parse.quote(token, safe=".-_")
    return f"{base}/?nfc={encoded}"


def estimate_ndef_uri_bytes(url: str) -> int:
    """
    Estimate exact NFC Forum NDEF URI record byte length.
    Standard prefix compression replaces 'http://' (0x03) or 'https://' (0x04) with 1 byte.
    NDEF short record header + type ('U') + prefix byte ~= 5 bytes overhead.
    """
    text = (url or "").strip()
    if text.lower().startswith("https://"):
        body_len = len(text) - len("https://")
    elif text.lower().startswith("http://"):
        body_len = len(text) - len("http://")
    else:
        body_len = len(text)
    return 5 + len(text[:body_len].encode("utf-8")) if body_len == 0 else (5 + body_len)


def nfc_tag_compatibility(ndef_bytes: int) -> str:
    """Return honest physical NFC tag family compatibility based on NDEF usable memory."""
    if ndef_bytes <= 137:
        return "NTAG213 (144B) ✓ · NTAG215 (504B) ✓ · NTAG216 (888B) ✓"
    if ndef_bytes <= 492:
        return "NTAG215 (504B) ✓ · NTAG216 (888B) ✓ (too long for NTAG213 144B)"
    if ndef_bytes <= 868:
        return "NTAG216 (888B) ✓ (too long for NTAG213 / NTAG215)"
    return "Exceeds standard NTAG216 capacity — shorten APP_BASE_URL"


def extract_nfc_token_from_url(raw_text: str, allowed_base_url: Optional[str] = None) -> Optional[str]:
    """Safely extract ?nfc=N1... token ONLY from trusted/LAN/localhost URLs (never opens URLs)."""
    text = (raw_text or "").strip()
    if not text.lower().startswith(("http://", "https://")):
        return None
    try:
        parsed = urllib.parse.urlparse(text)
    except Exception:
        return None
    if not _is_trusted_verification_host(parsed.hostname or "", allowed_base_url=allowed_base_url):
        return None
    params = urllib.parse.parse_qs(parsed.query)
    candidates = params.get("nfc", [])
    if not candidates:
        return None
    token = candidates[0].strip()
    return token if token.startswith(f"{NFC_TOKEN_PREFIX}.") else None


def _is_trusted_verification_host(hostname: str, allowed_base_url: Optional[str] = None) -> bool:
    """Allow URL token extraction ONLY for configured APP_BASE_URL, localhost, or private LAN."""
    host = (hostname or "").lower().strip()
    if not host:
        return False
    if host in ("localhost", "127.0.0.1", "::1"):
        return True
    if allowed_base_url:
        try:
            allowed_host = (urllib.parse.urlparse(allowed_base_url).hostname or "").lower().strip()
            if allowed_host and host == allowed_host:
                return True
        except Exception:
            pass
    try:
        ip_obj = ipaddress.ip_address(host)
        return ip_obj.is_private or ip_obj.is_loopback
    except ValueError:
        return False


def build_verification_url(token: str, base_url: str = "https://pakbrandai.streamlit.app") -> str:
    """Build a configurable verification URL carrying the signed QR token."""
    base = (base_url or "https://pakbrandai.streamlit.app").strip().rstrip("/")
    encoded = urllib.parse.quote(token, safe=".-_")
    return f"{base}/?verify={encoded}"


def extract_token_from_url(raw_text: str, allowed_base_url: Optional[str] = None) -> Optional[str]:
    """
    If raw_text is a trusted PakBrand verification URL (?verify=PB1./PB2.), return ONLY the token.
    Returns None for untrusted external URLs or URLs lacking a PB token (never opens URLs).
    """
    text = (raw_text or "").strip()
    if not text.lower().startswith(("http://", "https://")):
        return None
    try:
        parsed = urllib.parse.urlparse(text)
    except Exception:
        return None
    if not _is_trusted_verification_host(parsed.hostname or "", allowed_base_url=allowed_base_url):
        return None
    params = urllib.parse.parse_qs(parsed.query)
    candidates = params.get("verify", [])
    if not candidates:
        return None
    token = candidates[0].strip()
    if token.startswith((f"{PAYLOAD_PREFIX}.", f"{PAYLOAD_PREFIX_V2}.")):
        return token
    return None


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


@dataclass
class QRVerificationResult:
    """Structured result from Ed25519 QR verification."""

    valid: bool
    status: str  # Valid Signed QR | Invalid QR Signature | Malformed QR Payload | External URL Blocked | Unreadable QR
    message: str
    payload: Optional[Dict[str, Any]] = None
    raw_text: str = ""
    signature_b64: str = ""
    key_fingerprint: str = ""
    is_url_blocked: bool = False


class QRAuthService:
    """Handles Ed25519 key lifecycle, signing, verification, QR image generation, and OpenCV scanning."""

    def __init__(
        self,
        private_key_path: Optional[Path] = None,
        public_key_path: Optional[Path] = None,
        ephemeral: bool = False,
    ) -> None:
        self.private_key_path = Path(private_key_path) if private_key_path else PRIVATE_KEY_PATH
        self.public_key_path = Path(public_key_path) if public_key_path else PUBLIC_KEY_PATH
        self.ephemeral = ephemeral
        self._private_key: Ed25519PrivateKey
        self._public_key: Ed25519PublicKey
        self._key_source: str = "file"
        self._load_or_create_keys()

    def _load_or_create_keys(self) -> None:
        """Load Ed25519 keys from secrets/env first, else disk, else generate cleanly."""
        if self.ephemeral:
            self._private_key = Ed25519PrivateKey.generate()
            self._public_key = self._private_key.public_key()
            self._key_source = "ephemeral_test"
            return

        env_priv = get_secret_or_env("ED25519_PRIVATE_KEY_PEM") or get_secret_or_env("ED25519_PRIVATE_KEY")
        env_pub = get_secret_or_env("ED25519_PUBLIC_KEY_PEM") or get_secret_or_env("ED25519_PUBLIC_KEY")
        if env_priv:
            # Normalize escaped newlines from single-line env/TOML strings
            norm_priv = env_priv.replace("\\n", "\n").strip()
            priv_obj = serialization.load_pem_private_key(norm_priv.encode("utf-8"), password=None)
            if not isinstance(priv_obj, Ed25519PrivateKey):
                raise TypeError("Configured ED25519_PRIVATE_KEY_PEM is not an Ed25519 private key.")
            self._private_key = priv_obj
            if env_pub:
                norm_pub = env_pub.replace("\\n", "\n").strip()
                pub_obj = serialization.load_pem_public_key(norm_pub.encode("utf-8"))
                if not isinstance(pub_obj, Ed25519PublicKey):
                    raise TypeError("Configured ED25519_PUBLIC_KEY_PEM is not an Ed25519 public key.")
                self._public_key = pub_obj
            else:
                self._public_key = priv_obj.public_key()
            self._key_source = "secrets_or_env"
            return

        ensure_runtime_dirs()
        self.private_key_path.parent.mkdir(parents=True, exist_ok=True)

        if self.private_key_path.is_file() and self.public_key_path.is_file():
            priv_obj = serialization.load_pem_private_key(self.private_key_path.read_bytes(), password=None)
            pub_obj = serialization.load_pem_public_key(self.public_key_path.read_bytes())
            if not isinstance(priv_obj, Ed25519PrivateKey) or not isinstance(pub_obj, Ed25519PublicKey):
                raise TypeError("Persisted key files are not valid Ed25519 keys.")
            self._private_key = priv_obj
            self._public_key = pub_obj
            self._key_source = "local_keystore"
            return

        # Generate new keypair and persist with restrictive permissions
        self._private_key = Ed25519PrivateKey.generate()
        self._public_key = self._private_key.public_key()
        priv_bytes = self._private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        pub_bytes = self._public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.private_key_path.write_bytes(priv_bytes)
        try:
            os.chmod(self.private_key_path, 0o600)
        except OSError:
            pass
        self.public_key_path.write_bytes(pub_bytes)
        self._key_source = "local_keystore_created"

    @property
    def key_source(self) -> str:
        return self._key_source

    def get_public_key_pem(self) -> str:
        return self._public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")

    def get_public_key_fingerprint(self) -> str:
        raw_pub = self._public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return hashlib.sha256(raw_pub).hexdigest()[:16].upper()

    def sign_product_identity(
        self,
        *,
        serial_number: str,
        product_id: int,
        ai_class_name: str,
        batch_number: str,
        manufacturing_date: str,
        expiry_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build and sign a compact, versioned, URL-free identity payload."""
        nonce = secrets.token_hex(6).upper()
        issued_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload = {
            "v": PAYLOAD_VERSION,
            "typ": PAYLOAD_TYPE,
            "serial": serial_number.strip().upper(),
            "pid": int(product_id),
            "cls": ai_class_name,
            "batch": batch_number.strip(),
            "mfg": manufacturing_date,
            "exp": expiry_date or "",
            "iat": issued_at,
            "nonce": nonce,
        }
        canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        signature = self._private_key.sign(canonical)
        payload_b64 = _b64url_encode(canonical)
        sig_b64 = _b64url_encode(signature)
        token = f"{PAYLOAD_PREFIX}.{payload_b64}.{sig_b64}"
        return {
            "payload": payload,
            "payload_version": PAYLOAD_VERSION,
            "nonce": nonce,
            "payload_string": token,
            "signature_b64": sig_b64,
            "public_key_fingerprint": self.get_public_key_fingerprint(),
        }

    def sign_product_identity_v2(
        self,
        *,
        product_code: str,
        serial_number: str,
        auth_id: str,
        ai_class_name: str = "",
        batch_number: str = "",
        base_url: str = "https://pakbrandai.streamlit.app",
        product_id_num: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Build and sign a compact v2 (PB2) identity token and verification URL.
        Carries minimal authoritative identity claims so QR codes remain low-density and reliably scannable.
        """
        nonce = secrets.token_hex(6).upper()
        issued_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload: Dict[str, Any] = {
            "v": PAYLOAD_VERSION_V2,
            "pid": product_code.strip().upper(),
            "serial": serial_number.strip().upper(),
            "auth_id": auth_id.strip().upper(),
            "iat": issued_at,
            "nonce": nonce,
        }
        canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        signature = self._private_key.sign(canonical)
        payload_b64 = _b64url_encode(canonical)
        sig_b64 = _b64url_encode(signature)
        token = f"{PAYLOAD_PREFIX_V2}.{payload_b64}.{sig_b64}"
        ver_url = build_verification_url(token, base_url=base_url)
        return {
            "payload": payload,
            "payload_version": PAYLOAD_VERSION_V2,
            "nonce": nonce,
            "token_id": nonce,
            "payload_string": token,
            "verification_url": ver_url,
            "signature_b64": sig_b64,
            "public_key_fingerprint": self.get_public_key_fingerprint(),
        }

    def sign_nfc_token(
        self,
        *,
        nfc_ref: str,
        product_code: str,
        serial_number: str,
        auth_id: str,
        base_url: str = "https://pakbrandai.streamlit.app",
    ) -> Dict[str, Any]:
        """
        Create a SHORT, separate domain-separated Ed25519 signed NFC token (N1.<id>.<sig>).
        Designed specifically to fit NDEF URL records on iPhone-readable NTAG213 (144B) / NTAG215 / NTAG216 tags.
        NOTE: Static NDEF URLs can be copied; this signature binds the URL to the registry record,
        not to non-cloneable hardware silicon.
        """
        token_id = _b64url_encode(secrets.token_bytes(6))  # 8 crisp URL-safe chars
        canonical = (
            f"{NFC_TOKEN_PREFIX}|{token_id}|{nfc_ref.strip().upper()}|"
            f"{product_code.strip().upper()}|{serial_number.strip().upper()}|{auth_id.strip().upper()}"
        ).encode("utf-8")
        signature = self._private_key.sign(canonical)
        sig_b64 = _b64url_encode(signature)  # 86 chars
        token = f"{NFC_TOKEN_PREFIX}.{token_id}.{sig_b64}"  # 98 chars total
        url = build_nfc_verification_url(token, base_url=base_url)
        ndef_bytes = estimate_ndef_uri_bytes(url)
        return {
            "nfc_token_id": token_id,
            "nfc_signed_token": token,
            "nfc_signature_b64": sig_b64,
            "nfc_verification_url": url,
            "ndef_bytes": ndef_bytes,
            "tag_compatibility": nfc_tag_compatibility(ndef_bytes),
            "public_key_fingerprint": self.get_public_key_fingerprint(),
        }

    def verify_nfc_token_against_record(
        self,
        raw_input: str,
        *,
        nfc_ref: str,
        product_code: str,
        serial_number: str,
        auth_id: str,
        allowed_base_url: Optional[str] = None,
    ) -> QRVerificationResult:
        """
        Verify a compact N1.<token_id>.<sig> NFC token (or trusted /?nfc=N1... URL)
        against authoritative SQLite record fields using the trusted Ed25519 public key.
        """
        extracted = extract_nfc_token_from_url(raw_input, allowed_base_url=allowed_base_url)
        token = (extracted if extracted is not None else (raw_input or "").strip())
        if URL_PATTERN.match(token):
            return QRVerificationResult(
                valid=False,
                status="External URL Blocked",
                message="Untrusted external URL blocked. Only valid PakBrand N1 NFC URLs are accepted.",
                raw_text=token[:120],
                is_url_blocked=True,
            )
        parts = token.split(".")
        if len(parts) != 3 or parts[0] != NFC_TOKEN_PREFIX:
            return QRVerificationResult(
                valid=False,
                status="Malformed NFC Token",
                message="NFC token does not match the PakBrand AI N1 signed format.",
                raw_text=token[:120],
            )
        _, token_id, sig_b64 = parts
        try:
            signature = _b64url_decode(sig_b64)
            # Enforce canonical base64url encoding (reject malleable trailing padding bits)
            if _b64url_encode(signature) != sig_b64:
                return QRVerificationResult(
                    valid=False,
                    status="Invalid NFC Signature",
                    message="NFC token signature encoding is non-canonical or modified.",
                    raw_text=token[:120],
                    key_fingerprint=self.get_public_key_fingerprint(),
                )
        except Exception:
            return QRVerificationResult(
                valid=False,
                status="Malformed NFC Token",
                message="NFC token signature encoding is corrupted.",
                raw_text=token[:120],
            )
        canonical = (
            f"{NFC_TOKEN_PREFIX}|{token_id}|{nfc_ref.strip().upper()}|"
            f"{product_code.strip().upper()}|{serial_number.strip().upper()}|{auth_id.strip().upper()}"
        ).encode("utf-8")
        try:
            self._public_key.verify(signature, canonical)
        except InvalidSignature:
            return QRVerificationResult(
                valid=False,
                status="Invalid NFC Signature",
                message=(
                    "Ed25519 signature verification FAILED for this NFC URL. "
                    "The link may be modified, forged, or signed with a different key."
                ),
                raw_text=token[:120],
                signature_b64=sig_b64,
                key_fingerprint=self.get_public_key_fingerprint(),
            )
        except Exception:
            return QRVerificationResult(
                valid=False,
                status="Invalid NFC Signature",
                message="NFC signature structure is invalid for Ed25519.",
                raw_text=token[:120],
                key_fingerprint=self.get_public_key_fingerprint(),
            )
        return QRVerificationResult(
            valid=True,
            status="Valid Signed NFC URL",
            message="Ed25519 signature verified for the registered NFC verification reference.",
            payload={
                "v": "N1",
                "token_id": token_id,
                "nfc_ref": nfc_ref,
                "pid": product_code,
                "serial": serial_number,
                "auth_id": auth_id,
            },
            raw_text=token,
            signature_b64=sig_b64,
            key_fingerprint=self.get_public_key_fingerprint(),
        )

    @staticmethod
    def parse_nfc_token_id(raw_input: str, allowed_base_url: Optional[str] = None) -> Optional[str]:
        """Parse ONLY the 8-char token_id from an N1 token or trusted /?nfc= URL before DB lookup."""
        extracted = extract_nfc_token_from_url(raw_input, allowed_base_url=allowed_base_url)
        token = extracted if extracted is not None else (raw_input or "").strip()
        parts = token.split(".")
        if len(parts) == 3 and parts[0] == NFC_TOKEN_PREFIX and parts[1]:
            return parts[1].strip()
        return None

    def verify_qr_input(self, raw_text: str, allowed_base_url: Optional[str] = None) -> QRVerificationResult:
        """
        Verify either a raw PB1/PB2 token OR a trusted PakBrand verification URL (?verify=TOKEN).
        Arbitrary external URLs remain strictly blocked and are never opened.
        """
        token = extract_token_from_url(raw_text, allowed_base_url=allowed_base_url)
        if token is not None:
            return self.verify_payload_string(token)
        return self.verify_payload_string(raw_text)

    def verify_payload_string(self, raw_text: str) -> QRVerificationResult:
        """Verify a scanned PB1/PB2 QR token using the trusted Ed25519 public key. Never opens URLs."""
        if not raw_text or not raw_text.strip():
            return QRVerificationResult(
                valid=False,
                status="Unreadable QR",
                message="No QR payload content could be read.",
            )

        token = raw_text.strip()
        if URL_PATTERN.match(token):
            return QRVerificationResult(
                valid=False,
                status="External URL Blocked",
                message=(
                    "The scanned QR code contains an external URL or executable URI scheme. "
                    "For security, PakBrand AI never opens QR URLs automatically."
                ),
                raw_text=token[:120],
                is_url_blocked=True,
            )

        parts = token.split(".")
        if len(parts) != 3 or parts[0] not in (PAYLOAD_PREFIX, PAYLOAD_PREFIX_V2):
            return QRVerificationResult(
                valid=False,
                status="Malformed QR Payload",
                message="QR payload does not match the PakBrand AI PB1/PB2 signed token format.",
                raw_text=token[:120],
            )

        prefix, payload_b64, sig_b64 = parts
        try:
            canonical = _b64url_decode(payload_b64)
            signature = _b64url_decode(sig_b64)
            if _b64url_encode(signature) != sig_b64 or _b64url_encode(canonical) != payload_b64:
                return QRVerificationResult(
                    valid=False,
                    status="Invalid QR Signature",
                    message="QR token base64url encoding is non-canonical or modified.",
                    raw_text=token[:120],
                    key_fingerprint=self.get_public_key_fingerprint(),
                )
        except Exception:
            return QRVerificationResult(
                valid=False,
                status="Malformed QR Payload",
                message="QR token encoding is corrupted or invalid base64url.",
                raw_text=token[:120],
            )

        # Verify cryptographic signature BEFORE trusting any payload fields
        try:
            self._public_key.verify(signature, canonical)
        except InvalidSignature:
            return QRVerificationResult(
                valid=False,
                status="Invalid QR Signature",
                message=(
                    "Ed25519 digital signature verification FAILED. This QR code may be forged, "
                    "tampered with, or signed by an untrusted key."
                ),
                raw_text=token[:120],
                signature_b64=sig_b64,
                key_fingerprint=self.get_public_key_fingerprint(),
            )
        except Exception:
            return QRVerificationResult(
                valid=False,
                status="Invalid QR Signature",
                message="Signature length or structure is invalid for Ed25519.",
                raw_text=token[:120],
                key_fingerprint=self.get_public_key_fingerprint(),
            )

        try:
            payload = json.loads(canonical.decode("utf-8"))
        except Exception:
            return QRVerificationResult(
                valid=False,
                status="Malformed QR Payload",
                message="Signed payload could not be parsed as valid UTF-8 JSON.",
            )

        if prefix == PAYLOAD_PREFIX:
            required_v1 = {"v", "typ", "serial", "pid", "cls", "batch", "mfg", "iat", "nonce"}
            valid_shape = (
                isinstance(payload, dict)
                and payload.get("v") == PAYLOAD_VERSION
                and payload.get("typ") == PAYLOAD_TYPE
                and required_v1.issubset(payload.keys())
            )
        else:
            required_v2 = {"v", "pid", "serial", "auth_id", "iat", "nonce"}
            valid_shape = (
                isinstance(payload, dict)
                and payload.get("v") == PAYLOAD_VERSION_V2
                and required_v2.issubset(payload.keys())
            )

        if not valid_shape:
            return QRVerificationResult(
                valid=False,
                status="Malformed QR Payload",
                message="Signed payload version, type, or required fields do not match specification.",
            )

        return QRVerificationResult(
            valid=True,
            status="Valid Signed QR",
            message=f"Ed25519 digital signature (v{payload.get('v')}) verified against trusted PakBrand AI public key.",
            payload=payload,
            raw_text=token,
            signature_b64=sig_b64,
            key_fingerprint=self.get_public_key_fingerprint(),
        )

    def generate_qr_image(self, payload_string: str, box_size: int = 8, border: int = 4) -> Image.Image:
        """Render a crisp, high-error-correction QR PIL image."""
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=box_size,
            border=border,
        )
        qr.add_data(payload_string)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0B1120", back_color="#FFFFFF")
        return img.convert("RGB")

    def generate_qr_png_bytes(self, payload_string: str, box_size: int = 8, border: int = 4) -> bytes:
        img = self.generate_qr_image(payload_string, box_size=box_size, border=border)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def decode_qr_from_image(self, image: Image.Image) -> Optional[str]:
        """Decode QR payload from a PIL image using OpenCV with multi-pass preprocessing."""
        rgb = np.array(image.convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

        detector = cv2.QRCodeDetector()
        candidates: List[np.ndarray] = [bgr, gray]

        # Upscale small QR images to help OpenCV locate finder patterns
        h, w = gray.shape[:2]
        if max(h, w) < 900:
            scale = 2.0
            candidates.append(cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC))
        else:
            # High-res cards or photos often contain a smaller dense QR region:
            # add upscaled full-frame and right-half crop passes for reliable scanning.
            candidates.append(cv2.resize(gray, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC))
            right_half = gray[:, int(w * 0.45) :]
            if right_half.size > 0:
                candidates.append(right_half)
                candidates.append(cv2.resize(right_half, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC))
                _, rh_otsu = cv2.threshold(right_half, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                candidates.append(rh_otsu)
                candidates.append(cv2.resize(rh_otsu, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_NEAREST))

        # Thresholded variants for glare/shadows
        _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        candidates.append(otsu)
        adaptive = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 7
        )
        candidates.append(adaptive)

        for candidate in candidates:
            try:
                data, _pts, _ = detector.detectAndDecode(candidate)
                if data and data.strip():
                    return data.strip()
            except cv2.error:
                continue
            try:
                ok, decoded_info, _pts, _ = detector.detectAndDecodeMulti(candidate)
                if ok and decoded_info:
                    for item in decoded_info:
                        if item and item.strip():
                            return item.strip()
            except cv2.error:
                continue

        # Optional pyzbar fallback if available in the host environment
        try:
            from pyzbar.pyzbar import decode as zbar_decode  # type: ignore

            for candidate in (gray, otsu):
                results = zbar_decode(candidate)
                if results:
                    text = results[0].data.decode("utf-8", errors="replace").strip()
                    if text:
                        return text
        except Exception:
            pass

        return None
