"use client";

import { useState } from "react";
import DocumentUpload from "@/components/DocumentUpload";
import SelfieCapture from "@/components/SelfieCapture";
import ScanningState from "@/components/ScanningState";
import Results from "@/components/results/Results";
import { scanDocument, ScanApiError } from "@/lib/api";
import { ScanApiResponse, WorkflowState } from "@/lib/types";
import { AlertTriangle } from "lucide-react";

export default function ScanPage() {
  const [state, setState] = useState<WorkflowState>("idle");
  const [documentFile, setDocumentFile] = useState<File | null>(null);
  const [selfieFile, setSelfieFile] = useState<Blob | null>(null);
  const [result, setResult] = useState<ScanApiResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  function handleFileSelected(file: File | null) {
    if (!file) return;
    setDocumentFile(file);
    setErrorMessage(null);
    setState("selfie");
  }

  async function handleSelfieCaptured(selfie: Blob) {
    if (!documentFile) return;
    setResult(null);
    setErrorMessage(null);
    setSelfieFile(selfie);
    setState("scanning");

    try {
      const response = await scanDocument(documentFile, selfie);
      setResult(response);
      setState("results");
    } catch (err) {
      setErrorMessage(
        err instanceof ScanApiError ? err.message : "Unexpected error while scanning the document."
      );
      setState("error");
    }
  }

  function reset() {
    setState("idle");
    setDocumentFile(null);
    setSelfieFile(null);
    setResult(null);
    setErrorMessage(null);
  }

  return (
    <>
      <h1>New Scan</h1>
      <div className="flex-1 p-6">
        {state === "idle" && (
          <div className="h-[calc(100vh-8.5rem)] rounded-lg border border-slate-200 bg-white shadow-panel">
            <DocumentUpload onFileSelected={handleFileSelected} />
          </div>
        )}

        {state === "selfie" && (
          <div className="h-[calc(100vh-8.5rem)] rounded-lg border border-slate-200 bg-white shadow-panel">
            <SelfieCapture onCaptured={handleSelfieCaptured} onBack={reset} />
          </div>
        )}

        {state === "scanning" && (
          <div className="h-[calc(100vh-8.5rem)]">
            <ScanningState />
          </div>
        )}

        {state === "error" && (
          <div className="flex h-[calc(100vh-8.5rem)] flex-col items-center justify-center gap-4 rounded-lg border border-slate-200 bg-white p-10 text-center shadow-panel">
            <AlertTriangle className="h-10 w-10 text-red-500" />
            <p className="text-sm font-semibold text-slate-900">Scan failed</p>
            <p className="max-w-sm text-xs text-slate-500">{errorMessage}</p>
            <button
              onClick={reset}
              className="rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800"
            >
              Try again
            </button>
          </div>
        )}

        {state === "results" && result && documentFile && selfieFile && (
          <Results result={result} document={documentFile} selfie={selfieFile} />
        )}
      </div>
    </>
  );
}
