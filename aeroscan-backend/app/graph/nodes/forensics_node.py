import logging

from app.documents.registry import resolve
from app.evidence import Evidence, Status
from app.graph.state import Forensics, ScanState
from app.services.ela_services import ELAAnalysisError, analyze_tampering

logger = logging.getLogger(__name__)


def _check(name: str, status: Status, code: str, score: float | None = None) -> Evidence:
    return Evidence(name, "forensics", status, "ela_services", code, score)


async def forensics_node(state: ScanState) -> ScanState:
    request = state["input"]
    checks = resolve(request.document_type).applicable_checks
    bbox = state["biometrics"].bbox if "portrait" in checks else None
    errors: list[str] = []
    heatmap = None
    try:
        result = await analyze_tampering(request.image_bytes, face_bbox=bbox)
        heatmap = result["heatmap_base64"]
        flags = result["tampering_flags"]
        score = result["tampering_score"]
        # Only availability has a binary criterion. The score itself has no cutoff.
        measurement = _check("ela_available", Status.PASS if score is not None else Status.INCONCLUSIVE,
                             "ELA_MEASUREMENT", score)
        skipped = bbox is None or "PHOTO_SPLICE_CHECK_SKIPPED" in flags
        portrait = _check("portrait_region_available", Status.NOT_RUN if skipped else Status.PASS,
                          "PHOTO_SPLICE_CHECK_SKIPPED" if skipped else "PORTRAIT_REGION_USED")
        anomalies = tuple(
            _check(code.lower(), Status.FAIL, code)
            for code in flags if code != "PHOTO_SPLICE_CHECK_SKIPPED"
        )
    except ELAAnalysisError:
        logger.warning("Document forensics unavailable")
        flags = ["ELA_ANALYSIS_ERROR"]
        errors.append("Document forensics unavailable. Image analysis could not finish.")
        measurement = _check("ela_available", Status.ERROR, "ELA_ANALYSIS_ERROR")
        portrait = _check("portrait_region_available", Status.ERROR, "ELA_ANALYSIS_ERROR")
        anomalies = ()

    if "portrait" not in checks:
        portrait = _check("portrait_region_available", Status.NOT_APPLICABLE, "NO_PORTRAIT")
    return {
        "forensics": Forensics(measurement, portrait, anomalies, heatmap),
        "flags": flags,
        "errors": errors,
        "node_trace": ["forensics_node"],
    }
