from __future__ import annotations

import re
from typing import Any, Dict, Optional, TypedDict

_WEIGHTS = (7, 3, 1)

_DOC_NUMBER_SLICE = slice(0, 9)
_DOC_NUMBER_CHECK_POS = 9
_DOB_SLICE = slice(13, 19)
_DOB_CHECK_POS = 19
_EXPIRY_SLICE = slice(21, 27)
_EXPIRY_CHECK_POS = 27
_COMPOSITE_CHECK_POS = 43
_TD3_LINE_LENGTH = 44
_TD3_FIRST = (
    ("document type", slice(0, 2), r"P[A-Z<]"),
    ("issuing country", slice(2, 5), r"[A-Z<]{3}"),
    ("name", slice(5, 44), r"[A-Z<]{39}"),
)
_TD3_SECOND = (
    ("document number", _DOC_NUMBER_SLICE, r"[A-Z0-9<]{9}"),
    ("document number check digit", _DOC_NUMBER_CHECK_POS, r"[0-9]"),
    ("nationality", slice(10, 13), r"[A-Z<]{3}"),
    ("birth date", _DOB_SLICE, r"[0-9<]{6}"),
    ("birth date check digit", _DOB_CHECK_POS, r"[0-9]"),
    ("sex", 20, r"[MFX<]"),
    ("expiry date", _EXPIRY_SLICE, r"[0-9]{6}"),
    ("expiry check digit", _EXPIRY_CHECK_POS, r"[0-9]"),
    ("optional data", slice(28, 42), r"[A-Z0-9<]{14}"),
    ("optional check digit", 42, r"[0-9<]"),
    ("composite check digit", _COMPOSITE_CHECK_POS, r"[0-9]"),
)


def _normalize_mrz_line(line: str) -> str:
    # Ignore OCR spacing and ASCII case only. Never infer a missing symbol or digit.
    compact = "".join(line.split())
    return compact.upper() if compact.isascii() else compact


def _td3_line_error(line: str, number: int) -> str | None:
    if len(line) != _TD3_LINE_LENGTH:
        return f"OCR read {len(line)} characters on MRZ line {number}. Expected {_TD3_LINE_LENGTH}."
    fields = _TD3_FIRST if number == 1 else _TD3_SECOND
    for label, position, pattern in fields:
        if not re.fullmatch(pattern, line[position]):
            return f"MRZ line {number} has an unexpected character in the {label} field."
    return None


class MRZChecksumResults(TypedDict):
    document_number: bool
    date_of_birth: bool
    expiry_date: bool
    composite: bool


class MRZValidationResult(TypedDict):
    mrz_valid: Optional[bool]
    checks: Optional[MRZChecksumResults]
    error: Optional[str]


def _char_value(char: str) -> int:
    if char.isdigit():
        return int(char)
    if char == "<":
        return 0
    if "A" <= char <= "Z":
        return ord(char) - ord("A") + 10
    raise ValueError(f"Character {char!r} is not valid in an MRZ checksum field")


def _compute_check_digit(data: str) -> int:
    total = 0
    for i, char in enumerate(data):
        total += _char_value(char) * _WEIGHTS[i % 3]
    return total % 10


def _digit_matches(data: str, check_char: str) -> bool:
    return _compute_check_digit(data) == int(check_char)


def validate_mrz_checksums(line2: str) -> MRZValidationResult:
    line = _normalize_mrz_line(line2) if isinstance(line2, str) else ""
    error = _td3_line_error(line, 2)
    if error:
        return {"mrz_valid": None, "checks": None, "error": error}

    doc_number_ok = _digit_matches(line[_DOC_NUMBER_SLICE], line[_DOC_NUMBER_CHECK_POS])
    dob_ok = _digit_matches(line[_DOB_SLICE], line[_DOB_CHECK_POS])
    expiry_ok = _digit_matches(line[_EXPIRY_SLICE], line[_EXPIRY_CHECK_POS])

    composite_input = line[0:10] + line[13:20] + line[21:43]
    composite_ok = _digit_matches(composite_input, line[_COMPOSITE_CHECK_POS])

    checks: MRZChecksumResults = {
        "document_number": doc_number_ok,
        "date_of_birth": dob_ok,
        "expiry_date": expiry_ok,
        "composite": composite_ok,
    }

    return {"mrz_valid": all(checks.values()), "checks": checks, "error": None}


class MRZDecodedFields(TypedDict):
    document_type: Optional[str]
    issuing_country: Optional[str]
    surname: Optional[str]
    given_names: Optional[str]
    document_number: Optional[str]
    nationality: Optional[str]
    date_of_birth: Optional[str]
    sex: Optional[str]
    date_of_expiry: Optional[str]
    personal_number: Optional[str]
    error: Optional[str]


def _strip_filler(value: str) -> str:
    return value.replace("<", "").strip()


def _empty_decoded(error: Optional[str] = None) -> MRZDecodedFields:
    return {
        "document_type": None,
        "issuing_country": None,
        "surname": None,
        "given_names": None,
        "document_number": None,
        "nationality": None,
        "date_of_birth": None,
        "sex": None,
        "date_of_expiry": None,
        "personal_number": None,
        "error": error,
    }


def decode_mrz(line1: str, line2: str) -> MRZDecodedFields:
    if not isinstance(line1, str) or not isinstance(line2, str):
        return _empty_decoded("Both mrz_line1 and mrz_line2 must be strings.")

    line1 = _normalize_mrz_line(line1)
    line2 = _normalize_mrz_line(line2)
    error = _td3_line_error(line1, 1) or _td3_line_error(line2, 2)
    if error:
        return _empty_decoded(error)
    if not _strip_filler(line1[2:5]) or not _strip_filler(line1[5:]):
        return _empty_decoded("MRZ line 1 is missing the issuing country or name.")

    document_type = _strip_filler(line1[0:2]) or None
    issuing_country = line1[2:5]
    name_field = line1[5:44]

    if "<<" in name_field:
        surname_raw, given_raw = name_field.split("<<", 1)
    else:
        surname_raw, given_raw = name_field, ""

    surname = surname_raw.replace("<", " ").strip()
    given_names = given_raw.rstrip("<").replace("<", " ").strip()

    document_number = _strip_filler(line2[_DOC_NUMBER_SLICE])
    nationality = line2[10:13]
    # An unknown birth date still participates in checksums using its original fillers.
    date_of_birth = line2[_DOB_SLICE] if "<" not in line2[_DOB_SLICE] else None
    sex = _strip_filler(line2[20]) or None
    date_of_expiry = line2[_EXPIRY_SLICE]
    personal_number = _strip_filler(line2[28:42])

    return {
        "document_type": document_type,
        "issuing_country": issuing_country,
        "surname": surname,
        "given_names": given_names,
        "document_number": document_number,
        "nationality": nationality,
        "date_of_birth": date_of_birth,
        "sex": sex,
        "date_of_expiry": date_of_expiry,
        "personal_number": personal_number,
        "error": None,
    }


LEGACY_COMPARISONS = {
    "document_number": "document_number",
    "dob": "date_of_birth",
    "expiry": "date_of_expiry",
    "sex": "sex",
}


def _normalize_for_compare(value: Any) -> str:
    return re.sub(r"[\s-]", "", str(value or "")).upper()


def cross_verify_viz_and_mrz(
    viz_data: Dict[str, Any], mrz_data: MRZDecodedFields
) -> dict[str, bool | None]:
    results = {}
    for viz_key, mrz_key in LEGACY_COMPARISONS.items():
        printed = _normalize_for_compare(viz_data.get(viz_key))
        decoded = _normalize_for_compare(mrz_data.get(mrz_key))
        results[viz_key] = printed == decoded if printed and decoded else None
    return results


def name_field_full(line1: str) -> bool:
    """Only call for a structurally decoded TD3 line. Position 44 can signal truncation."""
    return _normalize_mrz_line(line1)[-1].isalpha()
