"""Graceful PC/SC USB NFC reader service (optional pyscard) plus masking/validation helpers."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import List, Optional

# Standard PC/SC APDU command to retrieve card UID on ACR122U / compatible readers
GET_UID_APDU = [0xFF, 0xCA, 0x00, 0x00, 0x00]

NFC_NUMBER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9:\-]{3,47}$")


def validate_nfc_number(raw: str) -> tuple[bool, str]:
    """Validate manual NFC card number format safely."""
    clean = (raw or "").strip().upper()
    if not clean:
        return False, "NFC card number cannot be empty."
    if len(clean) < 4 or len(clean) > 48:
        return False, "NFC card number must be between 4 and 48 characters."
    if not NFC_NUMBER_PATTERN.match(clean):
        return False, "Only letters, digits, colons (:), and hyphens (-) are allowed."
    return True, clean


def mask_nfc_number(card_number: str) -> str:
    """Mask NFC card identifiers for public/back-of-card display."""
    clean = (card_number or "").strip()
    if not clean:
        return "Not Assigned"
    if len(clean) <= 4:
        return "*" * len(clean)
    prefix = clean[:4] if clean.startswith(("SIM-", "PKB-")) else ""
    tail = clean[-4:]
    if prefix:
        return f"{prefix}****{tail}"
    return f"****{tail}"


HEX_UID_PATTERN = re.compile(r"^[0-9A-F]{8,20}$")


def validate_physical_uid(raw: str) -> tuple[bool, str]:
    """
    Validate an optional physical NFC hardware UID read via NFC Tools (iPhone) or PC/SC.
    Accepts formats like '04:A2:3B:9C:12:4E:80', '04 A2 3B 9C 12 4E 80', or '04A23B9C124E80'.
    """
    clean = (raw or "").strip().upper()
    if not clean:
        return True, ""
    compact = re.sub(r"[:\-\s]", "", clean)
    if not HEX_UID_PATTERN.match(compact) or len(compact) % 2 != 0:
        return False, "Physical UID must be 4–10 hex bytes (e.g. 04:A2:3B:9C:12:4E:80)."
    formatted = ":".join(compact[i : i + 2] for i in range(0, len(compact), 2))
    return True, formatted


def assurance_for_mode(mode: str) -> str:
    """Return honest security assurance label for NFC assignment mode."""
    if mode == "iphone_ndef":
        return (
            "Static NDEF URL (iPhone Readable) — Signed token verifies the database record only. "
            "A static URL can be copied and does NOT prove cryptographic hardware authenticity."
        )
    if mode == "physical":
        return "Static UID Read (PC/SC) — Identifies card UID only; cannot alone prove authenticity."
    if mode == "manual":
        return "Manual Entry — Operator-asserted identifier; no hardware challenge-response."
    return "Simulated (Software Demo) — Generated identifier for academic demonstration only."


@dataclass
class NFCReaderStatus:
    """Current PC/SC NFC hardware availability snapshot."""

    pyscard_available: bool
    connected: bool
    readers: List[str] = field(default_factory=list)
    message: str = ""


@dataclass
class NFCScanOutcome:
    """Result from attempting to read a physical NFC card UID via PC/SC."""

    ok: bool
    status: str  # read_ok | reader_disconnected | unsupported_reader | timeout | library_unavailable | error
    card_uid: Optional[str] = None
    card_number: Optional[str] = None
    reader_name: str = ""
    message: str = ""


def get_reader_status() -> NFCReaderStatus:
    """Detect available PC/SC USB NFC readers safely without crashing."""
    try:
        from smartcard.System import readers as pcsc_readers  # type: ignore
    except ImportError:
        return NFCReaderStatus(
            pyscard_available=False,
            connected=False,
            readers=[],
            message=(
                "Optional package 'pyscard' is not installed on this system. "
                "Manual entry and NFC Simulation Mode remain fully functional."
            ),
        )
    except Exception as exc:
        return NFCReaderStatus(
            pyscard_available=False,
            connected=False,
            readers=[],
            message=f"PC/SC subsystem unavailable: {type(exc).__name__}: {exc}",
        )

    try:
        found = [str(r) for r in pcsc_readers()]
        if not found:
            return NFCReaderStatus(
                pyscard_available=True,
                connected=False,
                readers=[],
                message="PC/SC is active, but no physical USB NFC reader is currently connected.",
            )
        return NFCReaderStatus(
            pyscard_available=True,
            connected=True,
            readers=found,
            message=f"Detected {len(found)} PC/SC reader(s).",
        )
    except Exception as exc:
        return NFCReaderStatus(
            pyscard_available=True,
            connected=False,
            readers=[],
            message=f"Reader disconnected or PC/SC service stopped: {type(exc).__name__}: {exc}",
        )


def scan_physical_card(reader_index: int = 0, timeout_seconds: float = 8.0) -> NFCScanOutcome:
    """
    Wait up to timeout_seconds for a contactless card on a PC/SC USB reader and read its UID.
    Handles missing pyscard, disconnected readers, timeouts, and unsupported APDUs cleanly.
    """
    status = get_reader_status()
    if not status.pyscard_available:
        return NFCScanOutcome(
            ok=False,
            status="library_unavailable",
            message=status.message,
        )
    if not status.connected or not status.readers:
        return NFCScanOutcome(
            ok=False,
            status="reader_disconnected",
            message=status.message or "No USB NFC reader connected.",
        )

    try:
        from smartcard.Exceptions import (  # type: ignore
            CardConnectionException,
            NoCardException,
        )
        from smartcard.System import readers as pcsc_readers  # type: ignore

        reader_list = pcsc_readers()
        if reader_index < 0 or reader_index >= len(reader_list):
            reader_index = 0
        reader = reader_list[reader_index]
        reader_name = str(reader)

        deadline = time.monotonic() + max(1.0, float(timeout_seconds))
        last_err = ""
        while time.monotonic() < deadline:
            try:
                conn = reader.createConnection()
                conn.connect()
                try:
                    data, sw1, sw2 = conn.transmit(GET_UID_APDU)
                    if sw1 == 0x90 and sw2 == 0x00 and data:
                        uid_hex = ":".join(f"{b:02X}" for b in data)
                        compact = "".join(f"{b:02X}" for b in data)
                        return NFCScanOutcome(
                            ok=True,
                            status="read_ok",
                            card_uid=uid_hex,
                            card_number=f"NFC-{compact}",
                            reader_name=reader_name,
                            message=f"Successfully read card UID {uid_hex} from {reader_name}.",
                        )
                    return NFCScanOutcome(
                        ok=False,
                        status="unsupported_reader",
                        reader_name=reader_name,
                        message=(
                            f"Reader '{reader_name}' returned APDU status {sw1:02X} {sw2:02X}. "
                            "Card or reader may not support standard UID retrieval (FF CA 00 00 00)."
                        ),
                    )
                finally:
                    try:
                        conn.disconnect()
                    except Exception:
                        pass
            except NoCardException:
                time.sleep(0.25)
                continue
            except CardConnectionException as exc:
                last_err = str(exc)
                time.sleep(0.25)
                continue

        return NFCScanOutcome(
            ok=False,
            status="timeout",
            reader_name=reader_name,
            message=(
                f"Timed out after {int(timeout_seconds)}s waiting for an NFC card on '{reader_name}'."
                + (f" ({last_err})" if last_err else "")
            ),
        )
    except Exception as exc:
        return NFCScanOutcome(
            ok=False,
            status="error",
            message=f"NFC scan error: {type(exc).__name__}: {exc}",
        )
