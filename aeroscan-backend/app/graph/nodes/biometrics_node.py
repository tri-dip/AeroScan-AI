import logging

from app.documents.registry import resolve
from app.evidence import Evidence, Status, outcome_status
from app.graph.state import Biometrics, ScanState
from app.services.face_service import (
    FaceServiceError,
    compare_faces,
    detect_primary_face_bbox,
)


logger = logging.getLogger(__name__)


async def biometrics_node(state: ScanState) -> ScanState:
    request = state["input"]
    checks = resolve(request.document_type).applicable_checks
    flags: list[str] = []
    errors: list[str] = []
    score = similarity = bbox = None

    if "face_match" not in checks:
        status = Status.NOT_APPLICABLE
    elif not request.selfie_image_bytes:
        status = Status.NOT_RUN
        flags.append("SELFIE_UNAVAILABLE")
        errors.append("Face match skipped: no live/selfie image was provided.")
    else:
        try:
            result = await compare_faces(request.image_bytes, request.selfie_image_bytes)
            score, similarity = result.score, result.cosine_similarity
            bbox = result.document_face_bbox
            status = outcome_status(result.verified)
            if status == Status.FAIL:
                flags.append("FACE_MATCH_FAILED")
        except FaceServiceError:
            logger.warning("Face comparison unavailable")
            status = Status.ERROR
            flags.append("FACE_MATCH_ERROR")
            errors.append("Face comparison unavailable. Check that both faces are visible.")

    if bbox is None and "portrait" in checks:
        try:
            bbox = await detect_primary_face_bbox(request.image_bytes)
        except FaceServiceError:
            logger.info("Document portrait location unavailable")

    match = Evidence("face_match", "biometrics", status, "face_service",
                     flags[0] if flags else "FACE_COMPARISON", score)
    return {
        "biometrics": Biometrics(match, similarity, bbox),
        "flags": flags,
        "errors": errors,
        "node_trace": ["biometrics_node"],
    }
