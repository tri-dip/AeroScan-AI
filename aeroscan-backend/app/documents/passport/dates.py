"""Calendar checks do not interpret a two-digit year as a particular century."""
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date

from app.documents.passport.schema import DocumentExtraction
from app.evidence import Evidence, Status, outcome_status
from app.services.mrz_service import MRZDecodedFields


@dataclass(frozen=True)
class DateReview:
    reference: date
    birth: date | None
    issue: date | None
    expiry: date | None
    expiration: Evidence
    checks: dict[str, Evidence]


def _check(key: str, status: Status, code: str) -> Evidence:
    return Evidence(key, "validation", status, "passport_dates", code)


def _calendar(key: str, value: str | None) -> tuple[date | None, Evidence]:
    text = (value or "").strip()
    if not text or "<" in text:
        return None, _check(key, Status.INCONCLUSIVE, "DATE_UNAVAILABLE")
    if re.fullmatch(r"[0-9]{6}", text):
        yy, month, day = int(text[:2]), int(text[2:4]), int(text[4:])
        # The leap rule repeats for non-century years. Year 00 is exceptional.
        if (yy, month, day) == (0, 2, 29):
            return None, _check(key, Status.INCONCLUSIVE, "CENTURY_UNKNOWN")
        if 1 <= month <= 12 and 1 <= day <= monthrange(2000 + yy, month)[1]:
            return None, _check(key, Status.PASS, "VALID_MONTH_DAY")
    elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{8}", text):
        try:
            parsed = date.fromisoformat(text)
        except ValueError:
            pass
        else:
            return parsed, _check(key, Status.PASS, "VALID_DATE")
    else:
        return None, _check(key, Status.INCONCLUSIVE, "DATE_FORMAT_UNKNOWN")
    return None, _check(key, Status.FAIL, "INVALID_DATE")


def _ordered(key: str, earlier: date | None, later: date | None) -> Evidence:
    if earlier is None or later is None:
        return _check(key, Status.INCONCLUSIVE, "FULL_DATE_REQUIRED")
    return _check(key, outcome_status(earlier <= later), "DATE_ORDER")


def review_dates(
    raw: DocumentExtraction | None, decoded: MRZDecodedFields | None, reference: date,
) -> DateReview:
    checks: dict[str, Evidence] = {}

    def printed(key: str, full: str | None, short: str | None = None) -> date | None:
        short = (short or "").strip()
        parsed, checks[key] = _calendar(key, (full or "").strip() or short)
        if parsed and short and parsed.strftime("%y%m%d") != short:
            checks[key] = _check(key, Status.INCONCLUSIVE, "PRINTED_DATES_CONFLICT")
            return None
        return parsed

    birth = printed("birth_calendar", raw.viz_dob_full if raw else None, raw.viz_dob if raw else None)
    issue = printed("issue_calendar", raw.viz_issue_date if raw else None)
    expiry = printed("expiry_calendar", raw.viz_expiry_full if raw else None, raw.viz_expiry if raw else None)
    for key, field in (("mrz_birth_calendar", "date_of_birth"), ("mrz_expiry_calendar", "date_of_expiry")):
        if decoded:
            _, checks[key] = _calendar(key, decoded[field])
        else:
            checks[key] = _check(key, Status.NOT_RUN, "MRZ_UNAVAILABLE")

    checks["birth_not_future"] = _ordered("birth_not_future", birth, reference)
    checks["issue_not_future"] = _ordered("issue_not_future", issue, reference)
    checks["issue_after_birth"] = _ordered("issue_after_birth", birth, issue)
    checks["expiry_after_issue"] = _ordered("expiry_after_issue", issue, expiry)
    expiration = _ordered("expiration", reference, expiry)
    return DateReview(reference, birth, issue, expiry, expiration, checks)
