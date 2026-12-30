import Link from "next/link";
import { ArrowRight, BookOpenCheck, FileScan, ScanFace, ScanLine, ImageIcon, ListChecks, ShieldAlert } from "lucide-react";
import PassportArt from "@/components/PassportArt";

const capabilities = [
  { title: "Data extraction", icon: FileScan, color: "bg-cyan-50 text-cyan-700", detail: "Read printed fields and the machine-readable zone (MRZ)." },
  { title: "Document validation", icon: ListChecks, color: "bg-blue-50 text-blue-700", detail: "Compare passport fields and check dates and MRZ digits." },
  { title: "Face comparison", icon: ScanFace, color: "bg-violet-50 text-violet-700", detail: "Compare the passport portrait with a selfie." },
  { title: "Image forensics", icon: ImageIcon, color: "bg-teal-50 text-teal-700", detail: "Inspect compression, noise and portrait boundaries." },
];

export default function Overview() {
  return (
    <div className="space-y-6">
      <section className="panel flex flex-col-reverse items-center bg-gradient-to-r from-white via-white to-[#def4fa] sm:flex-row sm:justify-between">
        <div className="px-6 pb-8 sm:py-9 sm:pr-0 lg:pl-10">
          <p className="eyebrow flex items-center gap-2 text-accent"><ScanLine size={18} /> Analysis workspace</p>
          <h1 className="mt-3 text-[1.8rem] leading-tight xl:text-[2.35rem]">Document verification</h1>
          <p className="mt-3 max-w-[30rem] leading-relaxed text-slate-600">Review passport data, compare a selfie and inspect image anomalies in one scan.</p>
          <Link href="/scan" className="btn primary mt-6 gap-3">New Scan <ArrowRight size={18} /></Link>
        </div>
        <PassportArt />
      </section>
      <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr]">
        <section className="panel pad">
          <h2>Analysis capabilities</h2>
          <ul className="mt-2 divide-y divide-slate-100">
            {capabilities.map(({ title, detail, icon: Icon, color }) =>
              <li key={title} className="flex items-center gap-4 py-4 last:pb-0">
                <span className={"icon-box " + color}><Icon size={22} /></span>
                <div><h3 className="text-[15px]">{title}</h3><p className="muted mt-0.5">{detail}</p></div>
              </li>)}
          </ul>
        </section>
        <section className="panel pad">
          <h2>Supported documents</h2>
          <div className="my-5 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <BookOpenCheck className="text-accent" /><div className="mr-auto"><h3>Passport</h3><p className="muted">TD3 format</p></div>
            <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">Supported</span>
          </div>
          <h3 className="eyebrow mb-2">What you’ll need</h3>
          <dl className="divide-y divide-slate-100 text-sm">
            {[["Document", "Passport photo page"], ["Selfie", "Camera or upload"], ["File format", "JPEG or PNG"], ["Size limit", "10 MiB per image"]].map(([key, value]) =>
              <div key={key} className="flex flex-wrap justify-between gap-2 py-3"><dt className="text-slate-600">{key}</dt><dd className="font-medium">{value}</dd></div>)}
          </dl>
        </section>
      </div>
      <aside className="notice"><ShieldAlert size={21} className="mt-0.5 text-blue-700" />
        <p><strong>Human review required.</strong> This prototype cannot confirm identity or prove fraud. Only use authorized images. Gemini processes the passport image for text extraction.</p>
      </aside>
    </div>
  );
}
