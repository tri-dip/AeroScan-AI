from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, Optional

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError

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


class DocumentExtraction(BaseModel):
    viz_first_name: str | None = Field(
        None,
        description="Given name(s) exactly as printed on the visual data page (NOT read from the MRZ).",
    )
    viz_last_name: str | None = Field(
        None,
        description="Surname exactly as printed on the visual data page (NOT read from the MRZ).",
    )
    viz_document_number: str | None = Field(
        None,
        description="Document/passport number exactly as printed on the visual data page (NOT read from the MRZ).",
    )
    viz_dob: str | None = Field(
        None,
        description="Date of birth as printed on the visual data page, converted to YYMMDD format. Read from the printed date, NOT from the MRZ.",
    )
    viz_expiry: str | None = Field(
        None,
        description="Expiry date as printed on the visual data page, converted to YYMMDD format. Read from the printed date, NOT from the MRZ.",
    )
    viz_sex: str | None = Field(
        None,
        description="Sex exactly as printed on the visual data page: 'M', 'F', or 'X'. NOT read from the MRZ.",
    )
    mrz_line1: str | None = Field(
        None,
        description="Exact first line of the Machine Readable Zone (MRZ), transcribed character-for-character including every '<' filler character. 44 characters for a TD3 (passport) document.",
    )
    mrz_line2: str | None = Field(
        None,
        description="Exact second line of the Machine Readable Zone (MRZ), transcribed character-for-character including every '<' filler character. 44 characters for a TD3 (passport) document.",
    )


_EXTRACTION_PROMPT = (
    "You are analyzing a scanned identity document (passport or national ID) for a "
    "border-security screening system. This system's core function is cross-checking "
    "the printed data page against the Machine Readable Zone (MRZ) to detect tampering "
    "- so you MUST read both zones INDEPENDENTLY AND FAITHFULLY, even if they appear to "
    "disagree with each other.\n\n"
    "1) VISUAL INSPECTION ZONE (VIZ): Read the printed, human-readable fields on the "
    "data page - given name(s), surname, document number, date of birth, expiry date, "
    "and sex. Convert both dates to YYMMDD format. Read these values from the printed "
    "text itself - do NOT copy or infer them from the MRZ.\n\n"
    "2) MACHINE READABLE ZONE (MRZ): Transcribe the 2-line MRZ printed at the bottom of "
    "the document EXACTLY as printed, character for character, including every '<' "
    "filler character. Put each line in its own field without spaces or line breaks. "
    "For a TD3 passport, check both 44-character rows against the image, especially "
    "repeated '<' characters and final check digits. Never invent padding or digits. "
    "Do NOT correct, normalize, or reconcile it with the VIZ fields - "
    "transcribe exactly what is visually present, even if it looks like it contains an "
    "error.\n\n"
    "Return null for unreadable fields or missing lines. Keep all other readable fields.\n\n"
    "CRITICAL: If the VIZ and MRZ appear inconsistent with each other (different dates, "
    "different names, different numbers), transcribe BOTH exactly as printed anyway. Do "
    "NOT silently correct one zone to match the other. A disagreement between the two "
    "zones is exactly the kind of tampering this system exists to catch - 'fixing' it in "
    "your transcription would hide the fraud instead of surfacing it."
)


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


async def extract_document_data(image_bytes: bytes) -> Dict[str, Any]:
    if not image_bytes:
        raise OCRExtractionError("Received empty image bytes - nothing to analyze.")

    mime_type = _guess_mime_type(image_bytes)

    try:
        client = _get_client()
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=GEMINI_MODEL,
                contents=[
                    _EXTRACTION_PROMPT,
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                ],
                config=types.GenerateContentConfig(
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    response_mime_type="application/json",
                    response_schema=DocumentExtraction,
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

    result = _parse_and_validate(response)
    return result.model_dump()


def _parse_and_validate(response: Any) -> DocumentExtraction:
    parsed: Optional[Any] = getattr(response, "parsed", None)

    if parsed is None:
        raise OCRExtractionError("Document extraction returned no structured data.")

    try:
        return DocumentExtraction.model_validate(parsed)
    except ValidationError as exc:
        raise OCRExtractionError("Document extraction returned invalid fields.") from exc
