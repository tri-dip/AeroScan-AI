from dataclasses import asdict, dataclass, field

from app.documents.base import Document, PrintedFields, Validation
from app.documents.passport.schema import DocumentExtraction, EXTRACTION_PROMPT
from app.evidence import Evidence, Status, outcome_status
from app.services.ocr_service import extract_structured
from app.services.mrz_service import (
    cross_verify_viz_and_mrz,
    decode_mrz,
    MRZDecodedFields,
    MRZChecksumResults,
    validate_mrz_checksums,
)

_CHECKSUM_FLAG_BY_FIELD = {
    "document_number": "MRZ_DOCUMENT_NUMBER_CHECKSUM_INVALID",
    "date_of_birth": "MRZ_DATE_OF_BIRTH_CHECKSUM_INVALID",
    "expiry_date": "MRZ_EXPIRY_DATE_CHECKSUM_INVALID",
    "composite": "MRZ_COMPOSITE_CHECKSUM_INVALID",
}


@dataclass(frozen=True)
class PassportChecks:
    checksum: Evidence
    comparison: Evidence
    decoded: MRZDecodedFields | None = field(default=None, repr=False)
    digits: MRZChecksumResults | None = None
    fields: dict[str, Evidence] | None = None

    @property
    def mismatches(self) -> list[str] | None:
        if self.fields is None:
            return None
        return [f"MISMATCH: {key}" for key, check in self.fields.items() if check.outcome is False]


def _check(name: str, status: Status, code: str) -> Evidence:
    return Evidence(name, "validation", status, "mrz_service", code)


class PassportHandler:
    document_type = "passport"
    applicable_checks = frozenset({"checksum", "comparison", "face_match", "portrait", "ela"})

    async def extract(self, image: bytes) -> DocumentExtraction:
        return await extract_structured(image, EXTRACTION_PROMPT, DocumentExtraction)

    def normalize(self, raw: DocumentExtraction) -> Document[DocumentExtraction]:
        printed = PrintedFields(
            raw.viz_first_name, raw.viz_last_name, raw.viz_document_number,
            raw.viz_dob, raw.viz_expiry, raw.viz_sex,
        )
        return Document(printed, raw)

    def validate(self, document: Document[DocumentExtraction]) -> Validation[PassportChecks]:
        raw = document.payload
        first = raw.mrz_line1 if raw else None
        second = raw.mrz_line2 if raw else None
        decoded = decode_mrz(first, second) if first and second else None
        if not decoded or decoded["error"]:
            reason = decoded["error"] if decoded else "MRZ transcription incomplete."
            code = "MRZ_MALFORMED" if decoded else "MRZ_UNAVAILABLE"
            errors = [] if document.status == "error" else [f"{reason} Checksums and field comparisons skipped."]
            checks = PassportChecks(
                _check("checksum", Status.NOT_RUN, code),
                _check("comparison", Status.NOT_RUN, code),
            )
            return Validation(checks, [code], errors)

        viz_data = asdict(document.printed) if document.printed else {}
        assert second is not None  # Successful decode requires both lines.
        checksum = validate_mrz_checksums(second)
        flags = [
            _CHECKSUM_FLAG_BY_FIELD[name]
            for name, passed in (checksum["checks"] or {}).items()
            if not passed
        ]
        if checksum["error"]:
            flags.append("MRZ_CHECKSUM_ERROR")

        results = cross_verify_viz_and_mrz(viz_data, decoded)

        fields = {
            name: _check(f"comparison.{name}", outcome_status(value), "VIZ_MRZ_COMPARISON")
            for name, value in results.items()
        }
        incomplete = None in results.values()
        agreement = False if False in results.values() else (None if incomplete else True)
        checks = PassportChecks(
            _check("checksum", Status.ERROR if checksum["error"] else outcome_status(checksum["mrz_valid"]),
                   "MRZ_CHECKSUM_ERROR" if checksum["error"] else "TD3_CHECKSUM"),
            _check("comparison", outcome_status(agreement), "VIZ_MRZ_COMPARISON"),
            decoded, checksum["checks"], fields,
        )
        flags.extend(checks.mismatches or [])
        if not any(viz_data.values()):
            flags.append("VIZ_UNAVAILABLE")
        if incomplete:
            flags.append("FIELD_CROSS_CHECK_INCOMPLETE")
        return Validation(checks, flags, [])
