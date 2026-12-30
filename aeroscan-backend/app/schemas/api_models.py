from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


ComparisonStatus = Literal["MATCHED", "MISMATCHED", "INCONCLUSIVE", "NOT_APPLICABLE", "NOT_RUN"]


class FieldResult(BaseModel):
    status: ComparisonStatus
    code: str


class PassportFields(BaseModel):
    last_name: FieldResult
    first_name: FieldResult
    document_number: FieldResult
    nationality: FieldResult
    dob: FieldResult
    sex: FieldResult
    expiry: FieldResult
    personal_number: FieldResult


class ValidationFinding(BaseModel):
    status: Literal["PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN"]
    code: str


class PassportValidation(BaseModel):
    fields: PassportFields
    comparison_status: ComparisonStatus
    mrz_structure: ValidationFinding
    expiration: Literal["EXPIRED", "NOT_EXPIRED", "INCONCLUSIVE"]
    reference_date: date
    birth_date: date | None
    issue_date: date | None
    expiry_date: date | None
    date_checks: dict[str, ValidationFinding]


class ScanResponse(BaseModel):
    """
    Public API contract returned to the Next.js frontend.

    The response adapter allowlists public fields and omits raw uploads.
    """

    model_config = {"extra": "ignore"}  # tolerate extra internal state keys defensively

    file_name: str
    document_type: Optional[str] = None
    station_id: Optional[str] = None

    viz_data: Optional[Dict[str, Any]] = None       # {first_name, last_name, document_number, dob, expiry, sex, nationality, personal_number}
    mrz_data: Optional[Dict[str, Any]] = None       # reserved, raw lines stay internal
    mrz_decoded: Optional[Dict[str, Any]] = None    # decode_mrz() output

    mrz_checksum_valid: Optional[bool] = None
    mrz_checksum_results: Optional[Dict[str, bool]] = None
    cross_check_mismatches: Optional[List[str]] = None
    field_cross_check_results: Optional[Dict[str, Optional[bool]]] = None
    field_cross_check_passed: Optional[bool] = None
    passport_validation: PassportValidation | None = None

    tampering_score: Optional[float] = None
    ela_heatmap_base64: Optional[str] = None
    face_match_score: Optional[float] = None
    face_match_similarity: Optional[float] = None
    face_match_verified: Optional[bool] = None
    face_match_bbox: Optional[List[int]] = None     # [x1,y1,x2,y2] document photo face location

    risk_level: Optional[str] = None
    risk_score: Optional[float] = None
    risk_brief: Optional[str] = None
    final_decision: Optional[str] = None

    flags: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    node_trace: List[str] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    detail: str
