from app.documents.passport.handler import PassportHandler
from app.graph.assessment import assess_risk
from app.graph.state import ScanState


def supervisor_node(state: ScanState) -> ScanState:
    if state["input"].document_type != PassportHandler.document_type:
        raise ValueError("No assessment policy for document type.")
    checks = state["validation"]
    match = state["biometrics"].match
    assessment = assess_risk(
        mrz_checksum_valid=checks.checksum.outcome,
        field_cross_check_passed=checks.comparison.outcome,
        face_match_verified=match.outcome,
        face_match_score=match.measurement,
        tampering_score=state["forensics"].ela.measurement,
        flags=state["flags"],
    )
    return {"assessment": assessment, "node_trace": ["supervisor_node"]}
