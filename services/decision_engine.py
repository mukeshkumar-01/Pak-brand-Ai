"""Deterministic, explainable multi-factor brand authentication decision engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

DISCLAIMER = (
    "Important: PakBrand AI combines visual packaging analysis, Ed25519 QR verification, "
    "database checks, and optional simulated NFC. A copied QR code, visual similarity score, "
    "or simulated NFC event alone is NOT conclusive proof of physical authenticity."
)


@dataclass
class DecisionInput:
    """Inputs supplied to the multi-factor decision engine."""

    detected_class: str  # product name or "Unknown Product"
    visual_status: str  # "Visual Match" | "Visual Anomaly" | "Unknown Product"
    qr_status: str  # "Valid Signed QR" | "Invalid QR Signature" | "Malformed QR Payload" | "External URL Blocked" | "Unreadable QR" | "Not Provided"
    qr_class: str = ""  # ai_class_name claimed in signed QR payload
    nfc_status: str = "Not Used"  # "Simulated NFC Match" | "Simulated Invalid Tag" | "Simulated Product Mismatch" | "Simulated Tag Revoked" | "Unavailable" | "Not Used"
    nfc_class: str = ""
    database_status: str = "Not Checked"  # "Active Record" | "Revoked" | "Not Found" | "Not Checked"
    is_duplicate_scan: bool = False
    scan_number: int = 0


@dataclass
class DecisionResult:
    """Structured output returned by the deterministic decision engine."""

    decision_code: str
    decision_label: str
    severity: str  # "success" | "warning" | "danger" | "info"
    explanation: str
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    disclaimer: str = DISCLAIMER


def evaluate_verification(inp: DecisionInput) -> DecisionResult:
    """
    Apply deterministic priority-ordered rules.

    Priority ensures security failures (forged QR, revoked serial, mismatch, visual anomaly)
    are NEVER masked by passing secondary factors.
    """
    reasons: List[str] = []
    warnings: List[str] = []

    if inp.is_duplicate_scan and inp.scan_number > 1:
        warnings.append(
            f"Duplicate scan warning: this serial has now been scanned {inp.scan_number} times. "
            "Review verification history to check for possible QR copying."
        )

    # 1. Invalid / forged / tampered QR or blocked URL
    if inp.qr_status in ("Invalid QR Signature", "Malformed QR Payload", "External URL Blocked"):
        reasons.append(f"QR verification failed with status: {inp.qr_status}.")
        if inp.visual_status == "Visual Anomaly":
            reasons.append("Packaging also failed the visual similarity threshold.")
        return DecisionResult(
            decision_code="INVALID_QR",
            decision_label="Suspicious Verification Attempt",
            severity="danger",
            explanation=(
                "Cryptographic QR validation failed. Do not trust this package without manufacturer "
                "investigation; verify packaging source and inspect verification history."
            ),
            reasons=reasons,
            warnings=warnings,
        )

    # 2. Revoked serial number
    if inp.database_status == "Revoked" or inp.nfc_status == "Simulated Tag Revoked":
        reasons.append("The registered serial number or linked tag has been revoked by an administrator.")
        return DecisionResult(
            decision_code="REVOKED_SERIAL",
            decision_label="Verification Rejected — Revoked Serial",
            severity="danger",
            explanation="This unit is marked as revoked in the registry and is rejected from passing verification.",
            reasons=reasons,
            warnings=warnings,
        )

    # 3. Unknown / unsupported product
    if inp.visual_status == "Unknown Product" or inp.detected_class == "Unknown Product":
        reasons.append("No supported product line was detected above the YOLOv8n confidence threshold.")
        if inp.qr_status == "Valid Signed QR":
            reasons.append("A valid signed QR code was supplied, but visual product confirmation could not be performed.")
        return DecisionResult(
            decision_code="UNKNOWN_PRODUCT",
            decision_label="Unsupported Product",
            severity="info",
            explanation=(
                "The image does not contain a supported product from the 11 trained PakBrand AI classes. "
                "Retake with clearer framing/lighting or verify if the product is supported."
            ),
            reasons=reasons,
            warnings=warnings,
        )

    # 4. Product mismatch between registered identity (QR / NFC) and AI detection
    if inp.qr_status == "Valid Signed QR" and inp.qr_class and inp.qr_class != inp.detected_class:
        reasons.append(
            f"Product mismatch: AI detected '{inp.detected_class}', whereas the signed QR code is registered to '{inp.qr_class}'."
        )
        return DecisionResult(
            decision_code="PRODUCT_MISMATCH",
            decision_label="Product Mismatch",
            severity="danger",
            explanation=(
                "The product detected visually does not match the product identity bound to the signed QR code. "
                "This may indicate label swapping or repackaging."
            ),
            reasons=reasons,
            warnings=warnings,
        )

    if inp.nfc_status == "Simulated Product Mismatch":
        reasons.append(
            f"NFC Simulation Mode reported a product mismatch against AI detection '{inp.detected_class}'."
        )
        return DecisionResult(
            decision_code="PRODUCT_MISMATCH",
            decision_label="Product Mismatch",
            severity="danger",
            explanation="The simulated NFC record does not match the visually detected product.",
            reasons=reasons,
            warnings=warnings,
        )

    if inp.nfc_status == "Simulated Invalid Tag":
        reasons.append("NFC Simulation Mode reported an invalid or unrecognized tag.")
        return DecisionResult(
            decision_code="INVALID_NFC_SIM",
            decision_label="Suspicious Verification Attempt (Simulated NFC)",
            severity="danger",
            explanation="The simulated NFC check failed validation. Manual review is recommended.",
            reasons=reasons,
            warnings=warnings,
        )

    # 5. AI Visual Anomaly
    if inp.visual_status == "Visual Anomaly":
        reasons.append(
            f"Packaging similarity for '{inp.detected_class}' fell below the calibrated fifth-percentile threshold."
        )
        if inp.qr_status == "Valid Signed QR":
            reasons.append("Although the QR signature is valid, copied QR codes can be attached to altered packaging.")
        return DecisionResult(
            decision_code="VISUAL_ANOMALY",
            decision_label="Suspicious Packaging — Manual Review Required",
            severity="danger",
            explanation=(
                "Visual feature similarity is below the expected range for authentic reference packaging. "
                "Inspect the Explainable AI heatmap and perform manual verification."
            ),
            reasons=reasons,
            warnings=warnings,
        )

    # 6. Full pass: AI Match + Valid Signed QR + Active matching DB record
    if (
        inp.visual_status == "Visual Match"
        and inp.qr_status == "Valid Signed QR"
        and inp.database_status == "Active Record"
        and (not inp.qr_class or inp.qr_class == inp.detected_class)
    ):
        reasons.append(f"Visual packaging matched '{inp.detected_class}' above its calibrated threshold.")
        reasons.append("Ed25519 QR digital signature verified against the trusted public key.")
        reasons.append("Database record is active and matches the detected product line.")
        if inp.nfc_status == "Simulated NFC Match":
            reasons.append("Optional NFC Simulation Mode tag check also matched (software demo only).")
        label = "Visual and QR Checks Passed"
        severity = "warning" if warnings else "success"
        explanation = (
            "Visual, cryptographic QR, and active registry checks passed."
            + (" Review the duplicate scan warning in Verification History." if warnings else "")
            + " Note: physical authenticity still requires supply-chain assurance."
        )
        return DecisionResult(
            decision_code="CHECKS_PASSED",
            decision_label=label,
            severity=severity,
            explanation=explanation,
            reasons=reasons,
            warnings=warnings,
        )

    # 7. Valid QR signature, but serial missing from registry
    if inp.visual_status == "Visual Match" and inp.qr_status == "Valid Signed QR" and inp.database_status == "Not Found":
        reasons.append("QR signature is valid, but no matching serial record was found in the current database.")
        return DecisionResult(
            decision_code="INCOMPLETE",
            decision_label="Verification Incomplete",
            severity="warning",
            explanation="The serial number from the signed QR payload is not present in the local registry.",
            reasons=reasons,
            warnings=warnings,
        )

    # 8. AI Match + unreadable QR + matching simulated NFC fallback
    if (
        inp.visual_status == "Visual Match"
        and inp.qr_status in ("Unreadable QR", "Not Provided")
        and inp.nfc_status == "Simulated NFC Match"
    ):
        reasons.append(f"Visual packaging matched '{inp.detected_class}'.")
        reasons.append(f"QR status: {inp.qr_status}.")
        reasons.append("Simulated NFC fallback matched the registered unit (NFC Simulation Mode).")
        return DecisionResult(
            decision_code="INCOMPLETE_NFC_FALLBACK",
            decision_label="Incomplete Verification with Simulated Fallback",
            severity="warning",
            explanation=(
                "Visual packaging passed and the simulated NFC fallback matched, but QR verification was not "
                "completed. Because NFC is simulated in software, this cannot replace signed QR verification."
            ),
            reasons=reasons,
            warnings=warnings,
        )

    # 9. Missing evidence (e.g., AI match only, no QR/NFC)
    reasons.append(f"Visual status: {inp.visual_status}.")
    reasons.append(f"QR status: {inp.qr_status}.")
    if inp.nfc_status != "Not Used":
        reasons.append(f"NFC status (simulated): {inp.nfc_status}.")
    return DecisionResult(
        decision_code="INCOMPLETE",
        decision_label="Verification Incomplete",
        severity="warning",
        explanation=(
            "Sufficient multi-factor evidence was not provided. Provide a signed QR code alongside the "
            "product image to complete multi-factor verification."
        ),
        reasons=reasons,
        warnings=warnings,
    )
