"use client";

import { useEffect, useRef, useState } from "react";
import { AlertTriangle, BookOpenCheck, Check, ChevronRight, LoaderCircle, RotateCcw, ScanLine } from "lucide-react";
import clsx from "clsx";
import DocumentUpload from "@/components/DocumentUpload";
import SelfieCapture from "@/components/SelfieCapture";
import Results from "@/components/results/Results";
import { scanDocument, ScanApiError } from "@/lib/api";
import type { ScanApiResponse } from "@/lib/types";
import { useImageUrl } from "@/lib/images";

type Images = { document: File; selfie: Blob };
type Step =
  | { stage: "type" }
  | { stage: "upload"; document?: File }
  | { stage: "selfie"; document: File }
  | ({ stage: "preview" | "processing" } & Images)
  | ({ stage: "error"; message: string } & Images)
  | ({ stage: "results"; result: ScanApiResponse } & Images);

const steps = ["Document type", "Upload", "Selfie", "Processing", "Results"];
const stepIndex = { type: 0, upload: 1, selfie: 2, preview: 2, processing: 3, error: 3, results: 4 };

function Progress({ stage }: { stage: Step["stage"] }) {
  const current = stepIndex[stage];
  return (
    <ol aria-label="Scan steps" className="mb-7 flex items-center justify-between gap-1 sm:gap-3">
      {steps.map((label, i) => (
        <li key={label} aria-current={current === i ? "step" : undefined}
          className={clsx("flex items-center gap-2 text-sm font-medium", i < steps.length - 1 && "flex-1", current < i ? "text-slate-500" : "text-accent")}>
          <span className={clsx("grid h-7 w-7 shrink-0 place-items-center rounded-full border text-xs font-semibold",
            current === i ? "border-accent bg-accent text-white" : current > i ? "border-cyan-200 bg-cyan-50" : "border-slate-300 bg-white")}>
            {i < current ? <Check size={15} /> : i + 1}
          </span>
          <span className={clsx("whitespace-nowrap", i === current ? "sr-only sm:not-sr-only" : "sr-only lg:not-sr-only")}>{label}</span>
          {i < steps.length - 1 && <span className="h-px flex-1 bg-slate-300" />}
        </li>
      ))}
    </ol>
  );
}

function Preview({ images, retake, submit }: { images: Images; retake: () => void; submit: () => void }) {
  const selfie = useImageUrl(images.selfie);
  const document = useImageUrl(images.document);
  const [valid, setValid] = useState<boolean>();
  return (
    <>
      <h2>Review your images</h2>
      <p className="muted mb-5 mt-1">Make sure the text is legible and both faces are clear.</p>
      <div className="grid gap-4 sm:grid-cols-[3fr_2fr]">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="h-56 w-full rounded-lg bg-slate-100 object-contain" alt="Passport preview" src={document} />
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="h-56 w-full rounded-lg bg-slate-100 object-contain" alt="Selfie preview" src={selfie}
          onLoad={() => setValid(true)} onError={() => setValid(false)} />
      </div>
      {valid === false && <p className="mt-4 text-red-700" role="alert">Cannot preview this selfie. Choose another image.</p>}
      <p className="notice mt-5">Only submit authorized images. Both go to the analysis API. Gemini receives the passport image for text extraction.</p>
      <div className="actions">
        <button className="btn" onClick={retake}>Change selfie</button>
        <button className="btn primary" disabled={!valid} onClick={submit}><ScanLine size={18} /> Run analysis</button>
      </div>
    </>
  );
}

export default function ScanPage() {
  const [step, setStep] = useState<Step>({ stage: "type" });
  const heading = useRef<HTMLHeadingElement>(null);
  const request = useRef<AbortController>();
  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [step.stage]);

  async function submit({ document, selfie }: Images) {
    const controller = new AbortController();
    request.current = controller;
    setStep({ stage: "processing", document, selfie });
    try {
      const result = await scanDocument(document, selfie, controller.signal);
      if (!controller.signal.aborted) setStep({ stage: "results", document, selfie, result });
    } catch (err) {
      if (!controller.signal.aborted) setStep({
        stage: "error", document, selfie,
        message: err instanceof ScanApiError ? err.message : "Unable to read the scan response.",
      });
    }
  }

  function reset() {
    request.current?.abort();
    request.current = undefined;
    setStep({ stage: "type" });
  }

  return (
    <div className={step.stage !== "results" ? "mx-auto max-w-4xl" : ""}>
      <div className="mb-7 flex flex-wrap items-center justify-between gap-3">
        <h1 ref={heading} tabIndex={-1} className="focus:outline-none">
          {step.stage === "results" ? "Analysis results" : "New Scan"}
          <span className="sr-only"> — {steps[stepIndex[step.stage]]}</span>
        </h1>
        {step.stage !== "type" && <button onClick={reset} className="btn"><RotateCcw size={16} />
          {step.stage === "results" ? "New Scan" : "Start over"}</button>}
      </div>
      <Progress stage={step.stage} />
      {step.stage === "results" ? <Results result={step.result} document={step.document} selfie={step.selfie} /> :
        <section className="panel pad">
          {step.stage === "type" && <>
            <h2>Select document type</h2>
            <p className="muted mt-1">Choose a supported document to begin.</p>
            <button onClick={() => setStep({ stage: "upload" })}
              className="my-6 flex w-full items-center gap-4 rounded-xl border border-cyan-600 bg-cyan-50/50 p-5 text-left hover:bg-cyan-50">
              <span className="icon-box bg-navy text-white"><BookOpenCheck /></span>
              <span className="flex-1"><strong>Passport</strong><span className="muted block">TD3 · Photo page with two MRZ lines</span></span>
              <ChevronRight className="text-accent" />
            </button>
            <p className="muted">You’ll need a passport image and a selfie. Use a camera or upload a photo. Each file must be JPEG or PNG, up to 10 MiB.</p>
          </>}
          {step.stage === "upload" && <DocumentUpload initial={step.document} onBack={reset}
            onNext={document => setStep({ stage: "selfie", document })} />}
          {step.stage === "selfie" && <SelfieCapture onBack={() => setStep({ stage: "upload", document: step.document })}
            onCaptured={selfie => setStep({ stage: "preview", selfie, document: step.document })} />}
          {step.stage === "preview" && <Preview images={step} submit={() => submit(step)}
            retake={() => setStep({ stage: "selfie", document: step.document })} />}
          {step.stage === "processing" && <div className="space-y-3 py-16 text-center" role="status">
            <LoaderCircle size={36} className="mx-auto text-accent motion-safe:animate-spin" />
            <h2>Analyzing images…</h2><p className="muted">Waiting for the server response. Starting over stops waiting but may leave processing running on the server.</p>
          </div>}
          {step.stage === "error" && <div className="stack py-10 text-center" role="alert">
            <AlertTriangle className="mx-auto text-amber-600" size={32} />
            <h2>Scan failed</h2><p className="muted">{step.message}</p>
            <div className="flex flex-wrap justify-center gap-3">
              <button className="btn" onClick={() => setStep({ stage: "upload" })}>Replace images</button>
              <button className="btn primary" onClick={() => submit(step)}>Retry scan</button>
            </div>
          </div>}
        </section>}
    </div>
  );
}
