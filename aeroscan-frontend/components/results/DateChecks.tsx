import type { PassportValidation, ValidationFinding } from "@/lib/types";
import { fullDate } from "@/lib/scan-transform";
import Status from "./Status";

const dateLabels: Record<string, string> = {
  birth_calendar: "Printed birth date",
  issue_calendar: "Printed issue date",
  expiry_calendar: "Printed expiry date",
  mrz_birth_calendar: "MRZ birth date",
  mrz_expiry_calendar: "MRZ expiry date",
  birth_not_future: "Birth date on or before today",
  issue_not_future: "Issue date on or before today",
  issue_after_birth: "Issue on or after birth",
  expiry_after_issue: "Expiry on or after issue",
};

const messages: Record<string, string> = {
  DATE_UNAVAILABLE: "Missing or unreadable",
  DATE_FORMAT_UNKNOWN: "Unrecognized format",
  INVALID_DATE: "Invalid calendar date",
  CENTURY_UNKNOWN: "Century needed for leap year",
  VALID_MONTH_DAY: "Month and day only",
  FULL_DATE_REQUIRED: "Full dates needed",
  PRINTED_DATES_CONFLICT: "Printed readings conflict",
};

export function Finding({ value }: { value: ValidationFinding }) {
  if (value.status === "PASS") return <Status status="pass" />;
  if (value.status === "FAIL") return <Status status="fail" />;
  return <Status status="unavailable" label={value.status === "NOT_RUN" ? "Not run" : "Inconclusive"} />;
}

export function Expiration({ review }: { review: PassportValidation }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div><h3 className="text-sm">Passport expiration</h3>
        <p className="muted">As of {fullDate(review.reference_date)} · {fullDate(review.expiry_date) ?? "Full expiry date unavailable"}</p>
      </div>
      {review.expiration === "EXPIRED" ? <Status status="warn" label="Expired" /> :
        review.expiration === "NOT_EXPIRED" ? <Status status="pass" label="Not expired" /> :
          <Status status="unavailable" label="Inconclusive" />}
    </div>
  );
}

export default function DateChecks({ review }: { review: PassportValidation }) {
  return (
    <section className="panel pad">
      <h2 className="mb-4">Dates and chronology</h2>
      <Expiration review={review} />
      <p className="muted mt-2">Expiration alone does not indicate forgery. Two-digit years cannot establish a century.</p>
      <dl className="mt-5 grid gap-x-6 sm:grid-cols-2">
        {Object.entries(review.date_checks).map(([key, value]) =>
          <div key={key} className="flex flex-wrap items-center justify-between gap-2 border-t py-3 text-sm">
            <dt>{dateLabels[key] ?? key}
              {key === "issue_calendar" && review.issue_date && <p className="muted">{fullDate(review.issue_date)}</p>}
              {messages[value.code] && <p className="muted">{messages[value.code]}</p>}
            </dt>
            <dd><Finding value={value} /></dd>
          </div>)}
      </dl>
    </section>
  );
}
