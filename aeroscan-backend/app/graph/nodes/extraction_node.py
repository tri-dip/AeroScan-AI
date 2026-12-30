import logging

from app.documents.base import Document
from app.documents.registry import resolve
from app.graph.state import ScanState
from app.services.ocr_service import OCRExtractionError

logger = logging.getLogger(__name__)


async def extraction_node(state: ScanState) -> ScanState:
    request = state["input"]
    handler = resolve(request.document_type)
    try:
        document = handler.normalize(await handler.extract(request.image_bytes))
    except OCRExtractionError as exc:
        logger.warning("%s", exc.public_message)
        return {
            "document": Document(None, None, status="error"),
            "errors": [exc.public_message],
            "flags": ["EXTRACTION_FAILED"],
            "node_trace": ["extraction_node"],
        }
    return {"document": document, "node_trace": ["extraction_node"]}
