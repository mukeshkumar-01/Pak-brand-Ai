"""Clearly labelled NFC Simulation Mode service backed by SQLite."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from services.database import DatabaseService

SIMULATION_BANNER = "NFC Simulation Mode — Software demonstration only (not physical hardware authentication)."


@dataclass
class NFCVerificationResult:
    """Result from a simulated NFC tag check."""

    status: str  # Simulated NFC Match | Simulated Invalid Tag | Simulated Product Mismatch | Simulated Tag Revoked | Unavailable | Not Used
    matched: bool
    is_simulated: bool
    tag_reference: str
    message: str
    tag_record: Optional[Dict[str, Any]] = None


class NFCSimulationService:
    """Software simulation of NFC tag binding and verification for academic demonstration."""

    def __init__(self, db: DatabaseService) -> None:
        self.db = db

    @staticmethod
    def generate_tag_reference() -> str:
        return f"NFC-SIM-{secrets.token_hex(3).upper()}"

    @staticmethod
    def generate_simulated_uid() -> str:
        # 7-byte colon-separated simulated UID format for realism in demo
        raw = secrets.token_hex(7).upper()
        return ":".join(raw[i : i + 2] for i in range(0, len(raw), 2))

    def register_simulated_tag(
        self,
        *,
        product_unit_id: int,
        tag_reference: Optional[str] = None,
        status: str = "active",
        notes: str = "",
    ) -> Dict[str, Any]:
        ref = (tag_reference or self.generate_tag_reference()).strip().upper()
        uid = self.generate_simulated_uid()
        nfc_id = self.db.register_nfc_tag(
            product_unit_id=product_unit_id,
            tag_reference=ref,
            simulated_uid=uid,
            status=status,
            notes=notes or "Registered via NFC Simulation Mode",
        )
        rec = self.db.get_nfc_tag_by_reference(ref)
        assert rec is not None
        rec["nfc_id"] = nfc_id
        return rec

    def verify_simulated_tag(
        self,
        *,
        tag_reference: str,
        scenario: str = "normal",
        expected_class: Optional[str] = None,
        expected_serial: Optional[str] = None,
    ) -> NFCVerificationResult:
        """
        Evaluate a simulated NFC tap.

        scenario:
          - "normal": check tag in SQLite honestly
          - "invalid": simulate an unrecognized/corrupted NFC tag
          - "mismatch": simulate a tag bound to a different product
          - "unavailable": simulate absent hardware / unreadable NFC tag
        """
        ref = (tag_reference or "").strip().upper()

        if scenario == "unavailable":
            return NFCVerificationResult(
                status="Unavailable",
                matched=False,
                is_simulated=True,
                tag_reference=ref or "N/A",
                message="NFC Simulation Mode: NFC tag/reader marked unavailable.",
            )

        if scenario == "invalid":
            return NFCVerificationResult(
                status="Simulated Invalid Tag",
                matched=False,
                is_simulated=True,
                tag_reference=ref or "INVALID-SIM-TAG",
                message="NFC Simulation Mode: Simulated invalid or unauthenticated NFC tag response.",
            )

        if scenario == "mismatch":
            return NFCVerificationResult(
                status="Simulated Product Mismatch",
                matched=False,
                is_simulated=True,
                tag_reference=ref or "MISMATCH-SIM-TAG",
                message="NFC Simulation Mode: Simulated tag references a different registered product line.",
            )

        if not ref:
            return NFCVerificationResult(
                status="Not Used",
                matched=False,
                is_simulated=True,
                tag_reference="",
                message="NFC Simulation Mode: No tag reference supplied.",
            )

        record = self.db.get_nfc_tag_by_reference(ref)
        if not record:
            return NFCVerificationResult(
                status="Simulated Invalid Tag",
                matched=False,
                is_simulated=True,
                tag_reference=ref,
                message=f"NFC Simulation Mode: Tag reference '{ref}' was not found in the registry.",
            )

        if record["nfc_tag_status"] == "unavailable":
            return NFCVerificationResult(
                status="Unavailable",
                matched=False,
                is_simulated=True,
                tag_reference=ref,
                message=f"NFC Simulation Mode: Tag '{ref}' is currently marked unavailable.",
                tag_record=record,
            )

        if record["nfc_tag_status"] == "revoked" or record["unit_status"] == "revoked":
            return NFCVerificationResult(
                status="Simulated Tag Revoked",
                matched=False,
                is_simulated=True,
                tag_reference=ref,
                message=f"NFC Simulation Mode: Tag '{ref}' or bound serial '{record['serial_number']}' is revoked.",
                tag_record=record,
            )

        if expected_serial and record["serial_number"].upper() != expected_serial.strip().upper():
            return NFCVerificationResult(
                status="Simulated Product Mismatch",
                matched=False,
                is_simulated=True,
                tag_reference=ref,
                message=(
                    f"NFC Simulation Mode: Tag '{ref}' is bound to serial '{record['serial_number']}', "
                    f"not '{expected_serial}'."
                ),
                tag_record=record,
            )

        if expected_class and expected_class != "Unknown Product" and record["ai_class_name"] != expected_class:
            return NFCVerificationResult(
                status="Simulated Product Mismatch",
                matched=False,
                is_simulated=True,
                tag_reference=ref,
                message=(
                    f"NFC Simulation Mode: Tag '{ref}' is bound to '{record['ai_class_name']}', "
                    f"which does not match AI detection '{expected_class}'."
                ),
                tag_record=record,
            )

        self.db.touch_nfc_verified(ref)
        return NFCVerificationResult(
            status="Simulated NFC Match",
            matched=True,
            is_simulated=True,
            tag_reference=ref,
            message=(
                f"NFC Simulation Mode: Tag '{ref}' matches registered unit "
                f"{record['serial_number']} ({record['ai_class_name']}). "
                "Note: this is a software simulation, not hardware proof."
            ),
            tag_record=record,
        )

    def list_tags(self) -> List[Dict[str, Any]]:
        return self.db.list_nfc_tags()
