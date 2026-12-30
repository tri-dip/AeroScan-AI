"use client";

import { useEffect, useRef, useState } from "react";
import { imageError } from "@/lib/images";
import { Camera, UploadCloud } from "lucide-react";

interface SelfieCaptureProps {
  onCaptured: (photo: Blob) => void;
  onBack: () => void;
}

export default function SelfieCapture({ onCaptured, onBack }: SelfieCaptureProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const unavailable = "Camera unavailable. Upload a selfie photo instead.";
    if (!navigator.mediaDevices?.getUserMedia) {
      setError(unavailable);
      return;
    }
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: "user" }, audio: false })
      .then((stream) => {
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
      })
      .catch(() => {
        if (!cancelled) setError(unavailable);
      });

    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  function capture() {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (videoRef.current === video) {
        if (blob) accept(blob);
        else setFileError("Could not capture the selfie. Try uploading a photo.");
      }
    }, "image/jpeg", 0.92);
  }


  function accept(photo: Blob) {
    const message = imageError(photo);
    setFileError(message);
    if (!message) onCaptured(photo);
  }

  return (
    <div className="text-center">
      <h2>Capture a selfie</h2>
      <p className="muted mt-1">Face the camera in even light, or upload a clear photo.</p>
      <div className="relative mx-auto mt-6 aspect-[4/3] max-w-sm overflow-hidden rounded-xl bg-navy">
        <video ref={videoRef} aria-label="Camera preview" autoPlay playsInline muted
          onCanPlay={() => setReady(true)} className="h-full w-full scale-x-[-1] object-contain" />
        {!ready && <div role="status" className="absolute inset-0 grid place-items-center p-6 text-sm text-slate-200">
          {error ?? "Requesting camera access…"}
        </div>}
      </div>
      {fileError && <p role="alert" className="mt-3 text-sm text-red-700">{fileError}</p>}
      <div className="actions">
        <button onClick={onBack} className="btn">Back</button>
        <div className="flex flex-wrap gap-3">
          <button onClick={() => fileInputRef.current?.click()} className="btn"><UploadCloud size={17} /> Upload selfie</button>
          <button onClick={capture} disabled={!ready} className="btn primary"><Camera size={17} /> Capture selfie</button>
        </div>
        <input ref={fileInputRef} type="file" accept="image/jpeg,image/png" hidden
          onChange={e => { const file = e.target.files?.[0]; if (file) accept(file); e.target.value = ""; }} />
      </div>
    </div>
  );
}
