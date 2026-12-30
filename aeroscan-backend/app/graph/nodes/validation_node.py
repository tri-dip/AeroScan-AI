from __future__ import annotations

from typing import Any, Dict

from app.graph.state import ScanState
from app.services.mrz_service import (
    cross_verify_viz_and_mrz,
    decode_mrz,
    validate_mrz_checksums,
)

_CHECKSUM_FLAG_BY_FIELD = {
    "document_number": "MRZ_DOCUMENT_NUMBER_CHECKSUM_INVALID",
    "date_of_birth": "MRZ_DATE_OF_BIRTH_CHECKSUM_INVALID",
    "expiry_date": "MRZ_EXPIRY_DATE_CHECKSUM_INVALID",
    "composite": "MRZ_COMPOSITE_CHECKSUM_INVALID",
}


def validation_node(state: ScanState) -> Dict[str, Any]:
    viz_data = state.get("viz_data") or {}
    mrz = state.get("mrz_data") or {}
    first, second = mrz.get("mrz_line1"), mrz.get("mrz_line2")
    decoded = decode_mrz(first, second) if first and second else None
    if not decoded or decoded["error"]:
        reason = decoded["error"] if decoded else "MRZ transcription incomplete."
        extraction_failed = "EXTRACTION_FAILED" in state.get("flags", [])
        return {
            "mrz_decoded": None,
            "mrz_checksum_valid": None,
            "mrz_checksum_results": None,
            "cross_check_mismatches": None,
            "field_cross_check_results": None,
            "field_cross_check_passed": None,
            "flags": ["MRZ_MALFORMED" if decoded else "MRZ_UNAVAILABLE"],
            "errors": [] if extraction_failed else [f"{reason} Checksums and field comparisons skipped."],
            "node_trace": ["validation_node"],
        }

    checksum = validate_mrz_checksums(second)
    flags = [
        _CHECKSUM_FLAG_BY_FIELD[name]
        for name, passed in (checksum["checks"] or {}).items()
        if not passed
    ]
    if checksum["error"]:
        flags.append("MRZ_CHECKSUM_ERROR")

    results = cross_verify_viz_and_mrz(viz_data, decoded)
    mismatches = [f"MISMATCH: {name}" for name, passed in results.items() if passed is False]
    flags.extend(mismatches)
    if not any(viz_data.values()):
        flags.append("VIZ_UNAVAILABLE")
    incomplete = None in results.values()
    if incomplete:
        flags.append("FIELD_CROSS_CHECK_INCOMPLETE")

    # A known disagreement survives even if another field could not be checked.
    passed = None if incomplete else True
    if mismatches:
        passed = False
    return {
        "mrz_decoded": decoded,
        "mrz_checksum_valid": checksum["mrz_valid"],
        "mrz_checksum_results": checksum["checks"],
        "cross_check_mismatches": mismatches,
        "field_cross_check_results": results,
        "field_cross_check_passed": passed,
        "flags": flags,
        "node_trace": ["validation_node"],
    }
