from __future__ import annotations

import logging

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.documents.registry import resolve
from app.graph.state import ScanInput, ScanState
from app.graph.workflow import scan_graph
from app.schemas.api_models import ScanResponse
from app.schemas.response_adapter import to_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/scan", tags=["scan"])

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png"}
MAX_FILE_SIZE_MB = 10


async def _read_validated_upload(file: UploadFile, *, label: str) -> bytes:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported {label} file type. Use JPEG or PNG.",
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(status_code=400, detail=f"Uploaded {label} file is empty.")

    if len(image_bytes) > MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413, detail=f"{label.capitalize()} file exceeds {MAX_FILE_SIZE_MB}MB limit."
        )

    return image_bytes


@router.post("/", response_model=ScanResponse)
async def scan_document(
    request: Request,
    file: UploadFile = File(..., description="The passport/ID document image."),
    selfie: UploadFile = File(
        ..., description="A live/real-time capture of the user's face, taken on the platform."
    ),
    document_type: str | None = Form(
        None, description="Optional passport type. Unsupported values return HTTP 422."
    ),
    station_id: str | None = Form(
        None, description="Optional caller-supplied audit/traceability tag (e.g. kiosk or checkpoint ID). Echoed back unmodified; not validated or interpreted by the backend."
    ),
) -> ScanResponse:
    """Run the passport review workflow without returning raw uploads."""
    image_bytes = await _read_validated_upload(file, label="document")
    selfie_bytes = await _read_validated_upload(selfie, label="selfie")

    # FastAPI converts an empty optional form field to None. Only omission defaults.
    if document_type is None and "document_type" in await request.form():
        document_type = ""
    try:
        handler = resolve(document_type)
    except ValueError:
        raise HTTPException(status_code=422, detail="Unsupported document type.") from None

    initial_state: ScanState = {
        "input": ScanInput(
            file_name=file.filename or "unknown",
            image_bytes=image_bytes,
            selfie_image_bytes=selfie_bytes,
            document_type=handler.document_type,
            requested_type=document_type,
            station_id=station_id,
        ),
    }
    try:
        return to_response(await scan_graph.ainvoke(initial_state))
    except Exception:
        logger.error("Scan graph execution failed")
        raise HTTPException(status_code=500, detail="Scan processing failed.") from None
