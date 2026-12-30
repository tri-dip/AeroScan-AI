from __future__ import annotations

import logging
from typing import Any, Dict

from app.graph.state import ScanState
from app.services.ocr_service import OCRExtractionError, extract_document_data


logger = logging.getLogger(__name__)


async def extraction_node(state: ScanState) -> Dict[str, Any]:
    try:
        raw = await extract_document_data(state["image_bytes"])
    except OCRExtractionError as exc:
        logger.warning("%s", exc.public_message)
        return {
            "viz_data": None,
            "mrz_data": None,
            "errors": [exc.public_message],
            "flags": ["EXTRACTION_FAILED"],
            "node_trace": ["extraction_node"],
        }

    viz_data = {
        "first_name": raw.get("viz_first_name"),
        "last_name": raw.get("viz_last_name"),
        "document_number": raw.get("viz_document_number"),
        "dob": raw.get("viz_dob"),
        "expiry": raw.get("viz_expiry"),
        "sex": raw.get("viz_sex"),
    }
    mrz_data = {
        "mrz_line1": raw.get("mrz_line1"),
        "mrz_line2": raw.get("mrz_line2"),
    }

    return {
        "viz_data": viz_data,
        "mrz_data": mrz_data,
        "node_trace": ["extraction_node"],
    }
