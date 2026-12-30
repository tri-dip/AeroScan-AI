import type { ScanApiResponse } from "@/lib/types";
import { buildForensicsFactor, buildRiskFactors, checkStatus, mapDecision } from "@/lib/scan-transform";
import { Expiration } from "./DateChecks";
import Status from "./Status";

const decisions = { approve: "Approve", inspect: "Manual review", reject: "Reject" };
const levels = { LOW: "Low", MEDIUM: "Medium", HIGH: "High", CRITICAL: "Critical" };

export function Summary({ result }: { result: ScanApiResponse }) {
  const decision = mapDecision(result.final_decision);
  return (
    <section className="panel pad">
      <h2>Review summary</h2>
      <dl className="my-5 grid gap-4 rounded-xl bg-slate-50 p-4 sm:grid-cols-2">
        <div><dt className="muted">Prototype risk score</dt>
          <dd className="mt-1 font-semibold">{result.risk_score == null ? "Unavailable" : result.risk_score + " / 100"}
            {result.risk_level && " · " + levels[result.risk_level]}</dd></div>
        <div><dt className="muted">Legacy recommendation</dt>
          <dd className="mt-1 font-semibold">{decision ? decisions[decision] : "Unavailable"}</dd></div>
      </dl>
      <p className="muted">The legacy score excludes name, nationality, personal number, expiration and date plausibility findings. Review the checks separately. These estimates cannot establish authenticity or authorize a decision.</p>
      {result.passport_validation && <div className="mt-4 border-y py-4"><Expiration review={result.passport_validation} /></div>}
      <ul className="mt-3 divide-y">
        {buildRiskFactors(result).map(factor =>
          <li key={factor.label} className="flex flex-wrap items-center justify-between gap-3 py-4 last:pb-0">
            <div className="min-w-[55%] flex-1"><h3 className="text-sm">{factor.label}</h3><p className="muted">{factor.detail}</p></div>
            <Status status={factor.status} label={factor.statusLabel} />
          </li>)}
      </ul>
    </section>
  );
}

export function Biometrics({ result, selfie }: { result: ScanApiResponse; selfie?: string }) {
  return (
    <section className="panel pad stack">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2>Face comparison</h2>
        <Status status={checkStatus(result.face_match_verified)}
          label={result.face_match_verified == null ? "Unavailable" : result.face_match_verified ? "Match" : "Mismatch"} />
      </div>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={selfie} className="h-60 w-full rounded-xl bg-slate-100 object-contain" alt="Submitted selfie" />
      <p>Comparison score · {result.face_match_score == null ? "Unavailable" : result.face_match_score + " / 100"}</p>
      <p>Cosine similarity · {result.face_match_similarity ?? "Unavailable"}</p>
      <p className="muted">This one-to-one comparison measures similarity between the document portrait and selfie. It cannot establish liveness or prove identity.</p>
    </section>
  );
}

export function Forensics({ result }: { result: ScanApiResponse }) {
  const finding = buildForensicsFactor(result);
  return (
    <section className="panel pad stack">
      <h2>Document forensics</h2>
      <div><p className="muted">Image anomaly score</p>
        <p className="mt-1 text-2xl font-semibold">{result.tampering_score == null ? "Unavailable" : result.tampering_score + " / 100"}</p></div>
      <p>{finding.detail}</p>
      <p className="muted">Error level analysis (ELA) highlights differences after JPEG recompression. Editing, capture conditions and ordinary compression can affect the image. The score measures image anomalies. It cannot tell you the probability of fraud.</p>
      <p className="muted">The portrait outline appears only for a reported portrait anomaly with usable coordinates.</p>
    </section>
  );
}
