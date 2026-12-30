import clsx from "clsx";
import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import type { RiskFactor } from "@/lib/types";

const styles = {
  pass: [CheckCircle2, "bg-emerald-50 text-emerald-800", "Passed"],
  warn: [AlertTriangle, "bg-amber-50 text-amber-900", "Review"],
  fail: [XCircle, "bg-rose-50 text-rose-800", "Failed"],
  unavailable: [MinusCircle, "bg-slate-100 text-slate-600", "Unavailable"],
} as const;

export default function Status({ status, label }: { status: RiskFactor["status"]; label?: string }) {
  const [Icon, color, title] = styles[status];
  return <span className={clsx("inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold", color)}>
    <Icon size={14} />{label ?? title}
  </span>;
}
