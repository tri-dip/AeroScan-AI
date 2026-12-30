from dataclasses import asdict

from app.graph.state import ScanState
from app.schemas.api_models import ScanResponse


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
        field_cross_check_results=(
            {key: check.outcome for key, check in checks.fields.items()}
            if checks.fields is not None else None
        ),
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
