"use client";

import { useRef, useState } from "react";
import { ArrowRight, UploadCloud } from "lucide-react";
import { imageError, useImageUrl } from "@/lib/images";

export default function DocumentUpload({ initial, onNext, onBack }: {
  initial?: File;
  onNext: (document: File) => void;
  onBack: () => void;
}) {
  const picker = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState(initial);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const url = useImageUrl(file);

  function select(next?: File) {
    if (!next || next === file) return;
    const message = imageError(next);
    setError(message);
    setReady(false);
    setFile(message ? undefined : next);
  }

  return (
    <>
      <h2>Upload your passport</h2>
      <p className="muted mb-6 mt-1">Include all four corners of the photo page and both lines at the bottom. Avoid glare.</p>
      <input hidden type="file" accept="image/jpeg,image/png" ref={picker}
        onChange={e => { select(e.target.files?.[0]); e.target.value = ""; }} />
      <button className={"flex min-h-64 w-full flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-5 hover:border-accent " +
        (dragging ? "border-accent bg-cyan-50" : "border-slate-300 bg-slate-50")}
        onClick={() => picker.current?.click()}
        onDragOver={e => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={e => { e.preventDefault(); setDragging(false); select(e.dataTransfer.files[0]); }}>
        {file && url ? <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url} alt="Passport preview" className="max-h-72 rounded-md object-contain"
            onLoad={() => setReady(true)} onError={() => { setError("Cannot preview this image. Try another file."); setFile(undefined); }} />
          <span className="max-w-full truncate text-sm">{file.name}</span>
          <span className="btn">Replace image</span>
        </> : <>
          <span className="icon-box bg-white shadow-sm"><UploadCloud /></span>
          <strong>Drop your image here</strong>
          <span className="muted">JPEG or PNG · Up to 10 MiB</span>
          <span className="btn">Choose file</span>
        </>}
      </button>
      {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
      <div className="actions">
        <button className="btn" onClick={onBack}>Back</button>
        <button className="btn primary" disabled={!file || !ready} onClick={() => file && onNext(file)}>Continue to selfie <ArrowRight size={16} /></button>
      </div>
    </>
  );
}
