"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { FlaskConical, History, LayoutDashboard, PlusCircle, Settings, BookOpen } from "lucide-react";

const nav = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/research/new", label: "New Research", icon: PlusCircle },
  { href: "/history", label: "History", icon: History },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children, title, action }: { children: React.ReactNode; title: string; action?: React.ReactNode }) {
  const path = usePathname();
  return (
    <div className="min-h-screen bg-ink-50">
      <div className="flex min-h-screen">
        <aside className="hidden w-64 shrink-0 border-r border-ink-200 bg-white lg:flex lg:flex-col">
          <div className="px-6 py-6 border-b border-ink-200">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-700 text-white">
                <FlaskConical size={20} />
              </div>
              <div>
                <div className="text-sm font-semibold text-ink-900 leading-tight">Deep Research</div>
                <div className="text-xs text-ink-500">Autonomous AI Agent</div>
              </div>
            </div>
          </div>
          <nav className="p-3 space-y-1">
            {nav.map((item) => {
              const Icon = item.icon;
              const active = path === item.href || (item.href !== "/" && path.startsWith(item.href));
              return (
                <Link key={item.href} href={item.href} className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${active ? "bg-brand-50 text-brand-700 font-medium" : "text-ink-700 hover:bg-ink-50"}`}>
                  <Icon size={17} /> {item.label}
                </Link>
              );
            })}
          </nav>
          <div className="mt-auto p-4 border-t border-ink-200">
            <div className="rounded-xl bg-ink-50 p-4">
              <div className="flex items-center gap-2 text-sm font-medium text-ink-800"><BookOpen size={15} /> Evidence-first</div>
              <p className="mt-2 text-xs leading-5 text-ink-500">Every claim is tied to a retrieved source passage. No invented citations.</p>
            </div>
          </div>
        </aside>
        <main className="flex-1 min-w-0">
          <header className="sticky top-0 z-10 border-b border-ink-200 bg-white/90 backdrop-blur">
            <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
              <div>
                <h1 className="text-xl font-semibold tracking-tight text-ink-900">{title}</h1>
              </div>
              <div className="flex items-center gap-3">{action}</div>
            </div>
          </header>
          <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</div>
        </main>
      </div>
    </div>
  );
}

export function StatCard({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-panel">
      <div className="text-sm text-ink-500">{label}</div>
      <div className="mt-2 text-2xl font-semibold text-ink-900">{value}</div>
      {hint && <div className="mt-2 text-xs text-ink-500">{hint}</div>}
    </div>
  );
}

export function Badge({ children, tone = "gray" }: { children: React.ReactNode; tone?: "gray"|"green"|"amber"|"red"|"blue" }) {
  const map: any = { gray: "bg-ink-100 text-ink-700", green: "bg-emerald-50 text-emerald-700", amber: "bg-amber-50 text-amber-700", red: "bg-rose-50 text-rose-700", blue: "bg-sky-50 text-sky-700" };
  return <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ${map[tone]}`}>{children}</span>;
}

export function statusTone(s: string): any {
  if (s === "completed") return "green";
  if (s === "running" || s === "queued") return "blue";
  if (s === "failed") return "red";
  if (s === "completed_no_sources") return "amber";
  return "gray";
}
