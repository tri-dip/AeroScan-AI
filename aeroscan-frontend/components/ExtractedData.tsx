import { FieldComparison } from "@/lib/types";
import { cx } from "@/lib/utils";
import { AlertTriangle, CheckCircle2, FileScan } from "lucide-react";

export default function ExtractedData({
  fields,
  extractionFailed,
}: {
  fields: FieldComparison[];
  extractionFailed: boolean;
}) {
  const mismatchCount = fields.filter((f) => f.status === "Mismatched").length;

  return (
    <div className="flex h-full flex-col rounded-lg border border-slate-200 bg-white shadow-panel">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <FileScan className="h-4 w-4 text-slate-500" />
          <h2 className="text-sm font-semibold text-slate-900">Data Cross-Check</h2>
        </div>
        {fields.length === 0 ? (
          <span className="flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-500 ring-1 ring-inset ring-slate-500/20">
            <AlertTriangle className="h-3 w-3" />
            {extractionFailed ? "Extraction unavailable" : "No data extracted"}
          </span>
        ) : mismatchCount > 0 ? (
          <span className="flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-[11px] font-medium text-red-600 ring-1 ring-inset ring-red-600/20">
            <AlertTriangle className="h-3 w-3" />
            {mismatchCount} mismatch{mismatchCount > 1 ? "es" : ""}
          </span>
        ) : fields.some((field) => field.status === "Unavailable") ? (
          <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] text-amber-700">
            Comparison incomplete
          </span>
        ) : (
          <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
            <CheckCircle2 className="h-3 w-3" />
            4 checked fields match
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 border-b border-slate-200 bg-slate-50 px-4 py-2 text-[11px] font-medium uppercase tracking-wide text-slate-400">
        <span>VIZ · Printed</span>
        <span>MRZ · Machine Read</span>
      </div>

      <div className="scrollbar-thin flex-1 divide-y divide-slate-100 overflow-y-auto">
        {fields.length === 0 && (
          <p className="px-4 py-6 text-center text-xs text-slate-400">
            {extractionFailed
              ? "Field comparison skipped. See the extraction error above."
              : "No VIZ or MRZ fields could be extracted from this document."}
          </p>
        )}
        {fields.map((field) => (
          <div
            key={field.field}
            className={cx(
              "grid grid-cols-2 px-4 py-3 text-sm",
              field.status === "Mismatched" && "bg-red-50/60"
            )}
          >
            <div className="pr-3">
              <p className="text-[11px] text-slate-400">{field.field}</p>
              <p
                className={cx(
                  "font-mono text-[13px]",
                  field.status === "Mismatched" ? "font-semibold text-red-600" : "text-slate-800"
                )}
              >
                {field.viz}
              </p>
            </div>
            <div className="flex flex-wrap items-start justify-between gap-x-1 pl-3">
              <div>
                <p className="text-[11px] text-slate-400">{field.field}</p>
                <p
                  className={cx(
                    "font-mono text-[13px]",
                    field.status === "Mismatched" ? "font-semibold text-red-600" : "text-slate-800"
                  )}
                >
                  {field.mrz}
                </p>
              </div>
              <span
                className={cx(
                  "text-[11px]",
                  field.status === "Matched" && "text-emerald-700",
                  field.status === "Mismatched" && "text-red-600",
                  field.status === "Unavailable" && "text-amber-700",
                  field.status === "Unexamined" && "text-slate-500"
                )}
              >
                {field.status}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
