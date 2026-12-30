from dataclasses import asdict

from app.documents.passport.handler import PassportChecks
from app.evidence import Evidence, Status
from app.graph.state import ScanState
from app.schemas.api_models import (
    ComparisonStatus, FieldResult, PassportFields, PassportValidation, ScanResponse, ValidationFinding,
)

_COMPARISON: dict[Status, ComparisonStatus] = {
    Status.PASS: "MATCHED",
    Status.FAIL: "MISMATCHED",
    Status.INCONCLUSIVE: "INCONCLUSIVE",
    Status.NOT_APPLICABLE: "NOT_APPLICABLE",
    Status.NOT_RUN: "NOT_RUN",
    Status.ERROR: "NOT_RUN",  # Processing errors remain separate in errors.
}


def _finding(check: Evidence) -> ValidationFinding:
    return ValidationFinding(status=check.status.value, code=check.code)


def _passport_validation(checks: PassportChecks) -> PassportValidation:
    dates = checks.dates
    fields = {
        name: FieldResult(status=_COMPARISON[check.status], code=check.code)
        for name, check in checks.fields.items()
    }
    expiration = {Status.PASS: "NOT_EXPIRED", Status.FAIL: "EXPIRED"}
    return PassportValidation(
        fields=PassportFields(**fields),
        comparison_status=_COMPARISON[checks.overall],
        mrz_structure=_finding(checks.structure),
        expiration=expiration.get(dates.expiration.status, "INCONCLUSIVE"),
        reference_date=dates.reference,
        birth_date=dates.birth,
        issue_date=dates.issue,
        expiry_date=dates.expiry,
        date_checks={key: _finding(check) for key, check in dates.checks.items()},
    )


def to_response(state: ScanState) -> ScanResponse:
    request = state["input"]
    printed = state["document"].printed
    checks = state["validation"]
    face = state["biometrics"]
    image = state["forensics"]
    assessment = state["assessment"]
    return ScanResponse(
        file_name=request.file_name,
        document_type=request.requested_type,
        station_id=request.station_id,
        viz_data=asdict(printed) if printed else None,
        mrz_data=None,
        mrz_decoded=checks.decoded,
        mrz_checksum_valid=checks.checksum.outcome,
        mrz_checksum_results=checks.digits,
        cross_check_mismatches=checks.mismatches,
        field_cross_check_results=checks.legacy_fields,
        passport_validation=_passport_validation(checks),
        field_cross_check_passed=checks.comparison.outcome,
        tampering_score=image.ela.measurement,
        ela_heatmap_base64=image.heatmap,
        face_match_score=face.match.measurement,
        face_match_similarity=face.similarity,
        face_match_verified=face.match.outcome,
        face_match_bbox=face.bbox,
        risk_level=assessment["risk_level"],
        risk_score=assessment["risk_score"],
        risk_brief=assessment["risk_brief"],
        final_decision=assessment["final_decision"],
        flags=state["flags"],
        errors=state["errors"],
        # The legacy trace groups face and image work under forensics.
        node_trace=[node for node in state["node_trace"] if node != "biometrics_node"],
    )
