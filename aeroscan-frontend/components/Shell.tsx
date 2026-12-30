"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import clsx from "clsx";
import { ChevronRight, FlaskConical, LayoutGrid, PanelLeft, RefreshCw, ScanLine } from "lucide-react";
import { checkHealth } from "@/lib/api";

const navigation = [
  { href: "/", title: "Overview", icon: LayoutGrid },
  { href: "/scan", title: "New Scan", icon: ScanLine },
];

function Connectivity() {
  const [status, setStatus] = useState("Checking API");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 6000);
    let active = true;
    setStatus("Checking API");
    checkHealth(controller.signal).then(ok => {
      if (active) setStatus(ok ? "API connected" : "API unavailable");
    }).finally(() => clearTimeout(timer));
    return () => { active = false; clearTimeout(timer); controller.abort(); };
  }, [refresh]);

  return (
    <button className="flex items-center gap-2 rounded-lg p-2 text-xs font-medium text-slate-600 hover:bg-slate-100 sm:text-sm"
      title="Check API connectivity again. This only checks the server process."
      aria-label={status + ". Recheck API connectivity"} onClick={() => setRefresh(n => n + 1)}>
      <span className={clsx("h-2 w-2 rounded-full", status === "API connected" ? "bg-emerald-500" :
        status === "Checking API" ? "bg-slate-400" : "bg-amber-500")} />
      <span role="status">{status}</span><RefreshCw size={14} />
    </button>
  );
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  // Reopening New Scan on its own route must discard the current in-memory session.
  const [scanKey, setScanKey] = useState(0);
  const [collapsed, setCollapsed] = useState(false);
  return (
    <div className="min-h-screen md:flex">
      <a href="#workspace" className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:bg-white focus:p-4">Skip to workspace</a>
      <aside className={clsx("flex shrink-0 flex-col bg-[#0b1c34] text-white md:sticky md:top-0 md:h-screen md:overflow-y-auto", collapsed ? "md:w-20" : "md:w-56 xl:w-60")}>
        <div className="flex h-16 items-center gap-2.5 border-b border-white/10 px-5 md:h-[72px]">
          <svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
            <path fill="#30d7ed" d="M1 34 18 4h6L8 34zM18 31l4-7h8l4 7z"/>
            <path fill="white" d="m25 8 14 26h-8L21 15z"/>
          </svg>
          <span className={clsx("text-[21px] font-bold tracking-tight", collapsed && "md:sr-only")}>AeroScan <span className="text-cyan-300">AI</span></span>
          <span className="ml-auto text-xs text-slate-300 md:hidden">Prototype</span>
        </div>
        <nav aria-label="Workspace" className="flex gap-2 p-3 md:flex-col md:px-4 md:pt-8">
          {!collapsed && <p className="eyebrow mb-2 hidden px-3 text-slate-400 md:block">Workspace</p>}
          {navigation.map(({ href, title, icon: Icon }) =>
            <Link key={href} href={href}
              onClick={event => {
                if (path === "/scan" && href === path && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
                  event.preventDefault();
                  setScanKey(key => key + 1);
                }
              }} title={title} aria-current={path === href ? "page" : undefined}
              className={clsx("flex min-h-11 flex-1 items-center justify-center gap-3 rounded-lg px-3 text-sm font-medium md:justify-start",
                path === href ? "bg-[#123b52] text-cyan-300" : "text-slate-300 hover:bg-white/10")}>
              <Icon size={20} /><span className={collapsed ? "md:sr-only" : ""}>{title}</span>
            </Link>)}
        </nav>
        <div className="mx-5 mt-auto hidden items-start gap-3 border-t border-white/10 py-6 text-slate-400 md:flex">
          <FlaskConical className="mt-0.5" size={19} />
          <div className={collapsed ? "sr-only" : ""}><strong className="text-sm font-medium text-slate-200">Prototype</strong>
            <p className="mt-1 text-xs leading-5">For human review only</p></div>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex min-h-14 items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 md:h-[72px] md:px-8 xl:px-10">
          <div className="flex items-center gap-3 text-sm font-semibold">
            <button title="Toggle sidebar" aria-label="Toggle sidebar" aria-expanded={!collapsed}
              onClick={() => setCollapsed(!collapsed)} className="-ml-2 hidden rounded-md p-2 text-slate-600 hover:bg-slate-100 md:block">
              <PanelLeft size={19} />
            </button>
            <span className="hidden items-center gap-3 border-l pl-5 font-normal text-slate-500 sm:flex">Workspace <ChevronRight size={14} /></span>
            {navigation.find(item => item.href === path)?.title}
          </div>
          <Connectivity />
        </header>
        <main key={scanKey} id="workspace" tabIndex={-1} className="mx-auto max-w-[1380px] px-4 py-6 focus:outline-none sm:px-6 md:p-8 xl:p-10">{children}</main>
      </div>
    </div>
  );
}
