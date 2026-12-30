from dataclasses import asdict, dataclass, field
from datetime import date

from app.documents.base import Document, PrintedFields, Validation
from app.documents.passport.comparisons import additional_fields, summarize
from app.documents.passport.dates import DateReview, review_dates
from app.documents.passport.schema import DocumentExtraction, EXTRACTION_PROMPT
from app.evidence import Evidence, Status, outcome_status
from app.services.ocr_service import extract_structured
from app.services.mrz_service import (
    cross_verify_viz_and_mrz,
    decode_mrz,
    LEGACY_COMPARISONS,
    name_field_full,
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
    comparison: Evidence  # Legacy four-field projection for scoring and older clients.
    structure: Evidence
    dates: DateReview
    fields: dict[str, Evidence]
    decoded: MRZDecodedFields | None = field(default=None, repr=False)
    digits: MRZChecksumResults | None = None
    legacy_fields: dict[str, bool | None] | None = None

    @property
    def overall(self) -> Status:
        return summarize(self.fields)

    @property
    def mismatches(self) -> list[str] | None:
        if self.legacy_fields is None:
            return None
        return [f"MISMATCH: {key}" for key, passed in self.legacy_fields.items() if passed is False]


def _check(name: str, status: Status, code: str) -> Evidence:
    return Evidence(name, "validation", status, "mrz_service", code)


class PassportHandler:
    document_type = "passport"
    applicable_checks = frozenset({
        "mrz_structure", "checksum", "comparison", "expiration", "dates", "face_match", "portrait", "ela",
    })

    async def extract(self, image: bytes) -> DocumentExtraction:
        return await extract_structured(image, EXTRACTION_PROMPT, DocumentExtraction)

    def normalize(self, raw: DocumentExtraction) -> Document[DocumentExtraction]:
        printed = PrintedFields(
            raw.viz_first_name, raw.viz_last_name, raw.viz_document_number,
            raw.viz_dob, raw.viz_expiry, raw.viz_sex,
            raw.viz_nationality, raw.viz_personal_number,
        )
        return Document(printed, raw)

    def validate(
        self, document: Document[DocumentExtraction], *, reference_date: date | None = None,
    ) -> Validation[PassportChecks]:
        reference = reference_date or date.today()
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
                _check("mrz_structure", Status.FAIL if decoded else Status.INCONCLUSIVE, code),
                review_dates(raw, None, reference),
                {key: _check(f"comparison.{key}", Status.NOT_RUN, code)
                 for key in (*LEGACY_COMPARISONS, "last_name", "first_name", "nationality", "personal_number")},
            )
            return Validation(checks, [code], errors)

        assert first and second and document.printed  # Both lines came from successful extraction.
        viz_data = asdict(document.printed)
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
        legacy_status = summarize(fields)
        dates = review_dates(raw, decoded, reference)
        # Compare only printed observations. Never resolve a short year from the MRZ.
        # A conflict within the printed zone cannot establish agreement.
        for key, calendar, value, mrz in (
            ("dob", "birth_calendar", dates.birth, decoded["date_of_birth"]),
            ("expiry", "expiry_calendar", dates.expiry, decoded["date_of_expiry"]),
        ):
            if dates.checks[calendar].code == "PRINTED_DATES_CONFLICT":
                fields[key] = _check(f"comparison.{key}", Status.INCONCLUSIVE, "PRINTED_DATES_CONFLICT")
            elif not viz_data[key] and value and mrz:
                status = outcome_status(value.strftime("%y%m%d") == mrz)
                fields[key] = _check(f"comparison.{key}", status, "PRINTED_FULL_DATE")
        fields.update(additional_fields(document.printed, decoded, name_field_full(first)))
        checks = PassportChecks(
            _check("checksum", Status.ERROR if checksum["error"] else outcome_status(checksum["mrz_valid"]),
                   "MRZ_CHECKSUM_ERROR" if checksum["error"] else "TD3_CHECKSUM"),
            _check("comparison", legacy_status, "VIZ_MRZ_COMPARISON"),
            _check("mrz_structure", Status.PASS, "TD3_STRUCTURE"),
            dates=dates,
            fields=fields,
            decoded=decoded,
            digits=checksum["checks"],
            legacy_fields=results,
        )
        flags.extend(checks.mismatches or [])
        if not any(viz_data.values()):
            flags.append("VIZ_UNAVAILABLE")
        if incomplete:
            flags.append("FIELD_CROSS_CHECK_INCOMPLETE")
        return Validation(checks, flags, [])
