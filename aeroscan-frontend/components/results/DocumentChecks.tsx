import type { ScanApiResponse } from "@/lib/types";
import { buildFieldComparisons, checkStatus, comparisonBadge } from "@/lib/scan-transform";
import DateChecks, { Finding } from "./DateChecks";
import Status from "./Status";

const digits = [
  ["document_number", "Document number"], ["date_of_birth", "Date of birth"],
  ["expiry_date", "Expiry date"], ["composite", "Composite"],
];

export default function DocumentChecks({ result }: { result: ScanApiResponse }) {
  const review = result.passport_validation;
  const comparison = comparisonBadge(review?.comparison_status);
  const rows = buildFieldComparisons(result);
  return (
    <div className="stack">
      <section className="panel pad">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2>MRZ structure</h2>{review ? <Finding value={review.mrz_structure} /> : <Status status="unavailable" />}
        </div>
        <p className="muted mt-1">Machine-readable zone (MRZ) type · {result.mrz_decoded?.document_type || "Unavailable"} · Issuing country · {result.mrz_decoded?.issuing_country || "Unavailable"}</p>
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <h2>MRZ checksums</h2><Status status={checkStatus(result.mrz_checksum_valid)} />
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {digits.map(([key, label]) => <div key={key} className="rounded-lg border p-4">
            <h3 className="mb-2 text-sm">{label}</h3><Status status={checkStatus(result.mrz_checksum_results?.[key])} />
          </div>)}
        </div>
      </section>
      <section className="panel pad">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2>Printed and decoded fields</h2>
          <Status status={comparison.status} label={comparison.statusLabel} />
        </div>
        <p className="muted mb-5 mt-2">The server compares printed fields with the MRZ. Short dates use YYMMDD. Missing or uncertain readings require review.</p>
        {!review && result.cross_check_mismatches?.map(message => <p key={message} className="mb-3 text-sm text-rose-800">{message}</p>)}
        {!rows.length ? <p>Document fields unavailable.</p> :
          <div className="divide-y text-sm">
            <div className="hidden grid-cols-4 gap-3 bg-slate-50 p-3 font-semibold sm:grid">
              <span>Field</span><span>Printed</span><span>MRZ</span><span>Comparison</span>
            </div>
            {rows.map(row => <div key={row.field} className="grid items-center gap-2 py-4 sm:grid-cols-4 sm:gap-3 sm:px-3">
              <h3>{row.field}</h3>
              <p><span className="mr-2 text-slate-500 sm:sr-only">Printed</span>{row.viz}</p>
              <p><span className="mr-2 text-slate-500 sm:sr-only">MRZ</span>{row.mrz}</p>
              <div><Status status={row.status === "Matched" ? "pass" : row.status === "Mismatched" ? "fail" : "unavailable"} label={row.status} />
                {row.detail && <p className="muted mt-1">{row.detail}</p>}
              </div>
            </div>)}
          </div>}
      </section>
      {review && <DateChecks review={review} />}
    </div>
  );
}
