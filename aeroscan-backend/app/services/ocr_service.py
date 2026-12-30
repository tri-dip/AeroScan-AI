from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, Optional

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

GEMINI_MODEL = "gemini-3.5-flash"
REQUEST_TIMEOUT_SECONDS = 60


class OCRExtractionError(Exception):
    # Only these fixed messages may leave the service. Provider exceptions can
    # contain request data and credentials.
    public_message = "Document extraction unavailable."


class OCRConfigurationError(OCRExtractionError):
    public_message = "Document extraction unavailable. Check the Gemini API key on the backend."


class OCRTimeoutError(OCRExtractionError):
    public_message = "Document extraction timed out. Please retry the scan."


def _get_client() -> genai.Client:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise OCRConfigurationError()
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=REQUEST_TIMEOUT_SECONDS * 1000,  # SDK timeout is in milliseconds.
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _key_rejected(exc: errors.APIError) -> bool:
    if exc.code == 401:
        return True
    if not isinstance(exc.details, dict):
        return False
    error = exc.details.get("error", exc.details)
    if not isinstance(error, dict):
        return False
    return any(
        isinstance(detail, dict) and detail.get("reason") in ("API_KEY_INVALID", "API_KEY_EXPIRED")
        for detail in error.get("details") or []
    )


def _guess_mime_type(image_bytes: bytes) -> str:
    if image_bytes[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


async def extract_structured[T: BaseModel](image_bytes: bytes, prompt: str, schema: type[T]) -> T:
    if not image_bytes:
        raise OCRExtractionError("Received empty image bytes - nothing to analyze.")

    mime_type = _guess_mime_type(image_bytes)

    try:
        client = _get_client()
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=GEMINI_MODEL,
                contents=[
                    prompt,
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                ],
                config=types.GenerateContentConfig(
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0.0,
                ),
            ),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except OCRExtractionError:
        raise
    except asyncio.TimeoutError as exc:
        raise OCRTimeoutError() from exc
    except errors.APIError as exc:
        if exc.code in (408, 504):
            raise OCRTimeoutError() from exc
        if _key_rejected(exc):
            raise OCRConfigurationError() from exc
        raise OCRExtractionError() from exc
    except Exception as exc:
        raise OCRExtractionError("Document extraction unavailable.") from exc

    parsed: Optional[Any] = getattr(response, "parsed", None)

    if parsed is None:
        raise OCRExtractionError("Document extraction returned no structured data.")

    try:
        return schema.model_validate(parsed)
    except ValidationError as exc:
        raise OCRExtractionError("Document extraction returned invalid fields.") from exc


async def extract_document_data(image_bytes: bytes) -> Dict[str, Any]:
    """Compatibility entry point for the original passport service."""
    from app.documents.passport.schema import DocumentExtraction, EXTRACTION_PROMPT

    return (await extract_structured(image_bytes, EXTRACTION_PROMPT, DocumentExtraction)).model_dump()
