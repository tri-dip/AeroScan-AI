import { useState } from "react";
import { AlertTriangle, FileCheck2, LayoutGrid, ScanFace, ScanSearch } from "lucide-react";
import clsx from "clsx";
import { useImageUrl } from "@/lib/images";
import type { ScanApiResponse } from "@/lib/types";
import { Biometrics, Forensics, Summary } from "./Analysis";
import DocumentChecks from "./DocumentChecks";
import ImageViewer from "./ImageViewer";

const sections = [
  ["Overview", LayoutGrid], ["Document validation", FileCheck2],
  ["Biometrics", ScanFace], ["Document forensics", ScanSearch],
] as const;

export default function Results({ result, document, selfie }: { result: ScanApiResponse; document: File; selfie: Blob }) {
  const [view, setView] = useState<typeof sections[number][0]>("Overview");
  const src = useImageUrl(document);
  const photo = useImageUrl(selfie);
  return (
    <div className="stack">
      {result.errors.length > 0 && <div role="alert" className="notice border-amber-200 bg-amber-50 text-amber-900">
        <AlertTriangle size={19} /><div><strong>Processing issues</strong>
          {result.errors.map((error, i) => <p key={i}>{error}</p>)}</div>
      </div>}
      <div className="panel grid grid-cols-2 gap-1 p-1.5 lg:grid-cols-4" role="group" aria-label="Analysis sections">
        {sections.map(([name, Icon]) =>
          <button className={clsx("flex min-h-11 items-center justify-center gap-2 rounded-xl p-2 text-sm font-semibold",
            view === name ? "bg-navy text-white" : "text-slate-600 hover:bg-slate-100")}
            key={name} onClick={() => setView(name)} aria-pressed={view === name}><Icon size={17} />{name}</button>)}
      </div>
      {view === "Document validation" ? <DocumentChecks result={result} /> :
        <div className="grid gap-5 lg:grid-cols-2">
          <ImageViewer key={view} src={src} result={result} forensic={view === "Document forensics"} />
          {view === "Overview" && <Summary result={result} />}
          {view === "Biometrics" && <Biometrics result={result} selfie={photo} />}
          {view === "Document forensics" && <Forensics result={result} />}
        </div>}
      <details className="panel pad muted">
        <summary className="text-navy">Technical details · {result.flags.length} flags</summary>
        <div className="mt-4 space-y-2">
          <p>Document type · {result.document_type || "Passport (default)"}</p>
          {result.station_id && <p>Station ID · {result.station_id}</p>}
          <p>Legacy scoring summary · {result.risk_brief || "Unavailable"}</p>
          <p>Flags · {result.flags.join(", ") || "None reported"}</p>
          <p>Portrait coordinates (pixels) · {result.face_match_bbox?.join(", ") || "Unavailable"}</p>
          <p>Processing trace · {result.node_trace.join(", ") || "Unavailable"}</p>
        </div>
      </details>
    </div>
  );
}
