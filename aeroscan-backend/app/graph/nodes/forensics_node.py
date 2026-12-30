from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.graph.state import ScanState
from app.services.ela_services import ELAAnalysisError, analyze_tampering
from app.services.face_service import (
    FaceServiceError,
    compare_faces,
    detect_primary_face_bbox,
)


logger = logging.getLogger(__name__)


async def forensics_node(state: ScanState) -> Dict[str, Any]:
    """Compare the faces, then use the document coordinates for ELA when available."""
    flags: List[str] = []
    errors: List[str] = []

    document_bytes = state.get("image_bytes", b"")
    selfie_bytes = state.get("selfie_image_bytes", b"")

    face_match_score: Optional[float] = None
    face_match_similarity: Optional[float] = None
    face_match_verified: Optional[bool] = None
    document_face_bbox: Optional[List[int]] = None

    if not selfie_bytes:
        flags.append("SELFIE_UNAVAILABLE")
        errors.append("Face match skipped: no live/selfie image was provided.")
    else:
        try:
            face_result = await compare_faces(document_bytes, selfie_bytes)
            face_match_score = face_result.score
            face_match_similarity = face_result.cosine_similarity
            face_match_verified = face_result.verified
            document_face_bbox = face_result.document_face_bbox
            if not face_result.verified:
                flags.append("FACE_MATCH_FAILED")
        except FaceServiceError:
            logger.warning("Face comparison unavailable")
            flags.append("FACE_MATCH_ERROR")
            errors.append("Face comparison unavailable. Check that both faces are visible.")

    if document_face_bbox is None:
        try:
            document_face_bbox = await detect_primary_face_bbox(document_bytes)
        except FaceServiceError:
            logger.info("Document portrait location unavailable")

    tampering_score: Optional[float] = None
    heatmap_base64: Optional[str] = None

    try:
        ela_result = await analyze_tampering(document_bytes, face_bbox=document_face_bbox)
        tampering_score = ela_result["tampering_score"]
        heatmap_base64 = ela_result["heatmap_base64"]
        flags.extend(ela_result["tampering_flags"])
    except ELAAnalysisError:
        logger.warning("Document forensics unavailable")
        flags.append("ELA_ANALYSIS_ERROR")
        errors.append("Document forensics unavailable. Image analysis could not finish.")

    return {
        "tampering_score": tampering_score,
        "ela_heatmap_base64": heatmap_base64,
        "face_match_score": face_match_score,
        "face_match_similarity": face_match_similarity,
        "face_match_verified": face_match_verified,
        "face_match_bbox": document_face_bbox,
        "flags": flags,
        "errors": errors,
        "node_trace": ["forensics_node"],
    }
