/* Local object URLs and inline PNGs must stay out of the Next image optimizer. */
/* eslint-disable @next/next/no-img-element */
import { useState } from "react";
import { Layers, ZoomIn, ZoomOut } from "lucide-react";
import { buildTamperedRegions } from "@/lib/scan-transform";
import type { ScanApiResponse } from "@/lib/types";

export default function ImageViewer({ src, result, forensic = false }: {
  src?: string; result: ScanApiResponse; forensic?: boolean;
}) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [overlay, setOverlay] = useState(false);
  const [zoom, setZoom] = useState(false);
  const [broken, setBroken] = useState(false);
  const heatmap = result.ela_heatmap_base64?.startsWith("data:image/png;base64,") && !broken
    ? result.ela_heatmap_base64 : null;
  const regions = forensic ? buildTamperedRegions(result, size) : [];
  return (
    <section className="panel self-start overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 p-4">
        <h2>Passport image</h2>
        <div className="flex items-center gap-2">
          {forensic && heatmap && <button aria-pressed={overlay} className="btn px-3 aria-pressed:bg-cyan-50 aria-pressed:text-accent"
            onClick={() => setOverlay(!overlay)}><Layers size={16} /> ELA heatmap</button>}
          <button aria-label={zoom ? "Fit image" : "Zoom in"} className="btn px-3" onClick={() => setZoom(!zoom)}>
            {zoom ? <ZoomOut size={17} /> : <ZoomIn size={17} />}
          </button>
        </div>
      </div>
      <div className="max-h-[60vh] overflow-auto bg-slate-100 p-4" tabIndex={0} role="region" aria-label="Scrollable passport preview">
        <div className="relative mx-auto" style={{ width: zoom ? "200%" : "100%" }}>
          <img className="block w-full" src={src} alt="Submitted passport" onLoad={({ currentTarget }) =>
            setSize({ width: currentTarget.naturalWidth, height: currentTarget.naturalHeight })} />
          {overlay && heatmap && <img src={heatmap} alt="Error level analysis heatmap"
            onError={() => setBroken(true)} className="absolute inset-0 h-full w-full opacity-60" />}
          {regions.map(r => <div key={r.id} className="absolute border-2 border-amber-500"
            style={{ left: r.left+"%", top: r.top+"%", width: r.width+"%", height: r.height+"%" }} />)}
        </div>
      </div>
      <div className="muted p-4">
        <p>{result.file_name}</p>
        {forensic && !heatmap && <p>Heatmap unavailable.</p>}
        {regions.map(r => <p key={r.id} className="mt-2 text-amber-900"><strong>{r.label}</strong> · {r.detail}</p>)}
      </div>
    </section>
  );
}
