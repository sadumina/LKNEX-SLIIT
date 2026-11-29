"use client"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Activity, Bot, ChevronDown, ClipboardCheck, FolderKanban, Gauge, LogOut, Menu, ShieldCheck, Users, Workflow } from "lucide-react"
import { useAuth } from "@/components/auth-provider"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

const labels = { user: "Employee", systems_engineer: "Systems Engineer", hr: "HR Reviewer", admin: "Administrator" }
const workspaceNames = { user: "Employee workspace", systems_engineer: "Systems workspace", hr: "Review workspace", admin: "Administration workspace" }

export function AppShell({ children }: { children: React.ReactNode }) {
  const { account, loading, logout } = useAuth(); const pathname = usePathname()
  if (loading || !account) return <div className="grid min-h-screen place-items-center bg-slate-50"><div className="flex items-center gap-3 text-sm text-slate-500"><span className="size-4 animate-spin rounded-full border-2 border-violet-200 border-t-violet-600" />Loading secure workspace…</div></div>

  const allLinks = [
    { href: "/workspace", label: "Overview", icon: Gauge, roles: ["user", "systems_engineer", "hr", "admin"], group: "core" },
    { href: "/workspace/chat", label: "Verified chatbot", icon: Bot, roles: ["user", "systems_engineer", "hr", "admin"], group: "core" },
    { href: "/workspace/activity", label: "My activity", icon: Activity, roles: ["user", "systems_engineer", "hr", "admin"], group: "core" },
    { href: "/systems/orchestration", label: "Agent orchestration", icon: Workflow, roles: ["systems_engineer", "admin"], group: "operations" },
    { href: "/systems/runs", label: "Verification runs", icon: ClipboardCheck, roles: ["systems_engineer", "admin"], group: "operations" },
    { href: "/hr/reviews", label: "Human review", icon: Users, roles: ["hr", "admin"], group: "operations" },
    { href: "/admin/overview", label: "Admin overview", icon: ShieldCheck, roles: ["admin"], group: "operations" },
  ].filter((item) => item.roles.includes(account.role))
  const currentLabel = allLinks.find((item) => item.href === pathname)?.label ?? "Workspace"

  const renderLinks = (group: string) => <nav className="mt-2">{allLinks.filter((item) => item.group === group).map(({ href, label, icon: Icon }) => { const active = pathname === href; return <Link key={href} href={href} className={cn("relative flex h-11 items-center gap-3 border-l-2 border-transparent px-5 text-sm font-medium text-slate-600 transition hover:bg-slate-50 hover:text-slate-950", active && "border-violet-600 bg-violet-50/70 text-violet-800")}><Icon className={cn("size-4 text-slate-400", active && "text-violet-700")} /><span className="flex-1">{label}</span>{active && <span className="size-1.5 rounded-full bg-violet-600" />}</Link> })}</nav>

  const nav = <>
    <div className="flex h-17 items-center border-b border-slate-200 px-5"><Link href="/" className="flex items-center gap-3"><span className="grid size-9 place-items-center bg-slate-950 text-white"><ShieldCheck className="size-[18px]" /></span><div><div className="text-lg font-bold tracking-[-0.04em] text-slate-950">AEGIS <span className="text-violet-600">AI</span></div><div className="text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-400">Verification console</div></div></Link></div>
    <div className="p-4"><div className="border border-slate-200 bg-slate-50 p-3"><div className="flex items-start gap-3"><span className="grid size-8 shrink-0 place-items-center border border-slate-200 bg-white text-slate-500"><FolderKanban className="size-4" /></span><div className="min-w-0 flex-1"><p className="truncate text-xs font-semibold text-slate-900">{workspaceNames[account.role]}</p><div className="mt-1 flex items-center gap-1.5 text-[10px] text-slate-500"><span className="size-1.5 rounded-full bg-emerald-500" />Production</div></div><ChevronDown className="size-3.5 text-slate-400" /></div></div></div>
    <div className="px-5 pt-2 text-[9px] font-bold uppercase tracking-[0.16em] text-slate-400">Workspace</div>{renderLinks("core")}
    {allLinks.some((item) => item.group === "operations") && <><div className="mt-6 px-5 text-[9px] font-bold uppercase tracking-[0.16em] text-slate-400">Operations</div>{renderLinks("operations")}</>}
    <div className="mt-auto p-4"><div className="border border-slate-200 bg-slate-50 p-3"><div className="flex items-center gap-2 text-[10px] font-semibold text-slate-700"><span className="size-1.5 rounded-full bg-emerald-500 shadow-[0_0_0_3px_rgba(16,185,129,0.1)]" />Authentication service online</div><p className="mt-2 text-[9px] leading-4 text-slate-400">Role filtering and audit logging active</p></div><div className="mt-3 flex items-center gap-3 border-t border-slate-200 pt-4"><span className="grid size-9 shrink-0 place-items-center bg-slate-900 text-xs font-bold uppercase text-white">{account.email.slice(0, 2)}</span><div className="min-w-0 flex-1"><p className="truncate text-xs font-semibold text-slate-900">{account.email}</p><p className="mt-0.5 text-[9px] text-slate-500">{labels[account.role]}</p></div><Button variant="ghost" size="icon-sm" className="text-slate-400 hover:bg-red-50 hover:text-red-700" onClick={logout} aria-label="Sign out"><LogOut className="size-4" /></Button></div></div>
  </>

  return <div className="min-h-screen bg-[#f6f7fb]"><aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-slate-200 bg-white lg:flex">{nav}</aside><header className="sticky top-0 z-20 flex h-17 items-center justify-between border-b border-slate-200 bg-white/95 px-5 backdrop-blur lg:ml-64 lg:px-7"><div className="flex items-center gap-3"><Sheet><SheetTrigger render={<Button className="lg:hidden" size="icon" variant="ghost" />}><Menu /></SheetTrigger><SheetContent side="left" className="flex w-72 flex-col gap-0 p-0">{nav}</SheetContent></Sheet><div className="hidden items-center gap-2 text-[11px] text-slate-400 sm:flex"><span>{workspaceNames[account.role]}</span><span>/</span><span className="font-medium text-slate-800">{currentLabel}</span></div></div><div className="flex items-center gap-4"><span className="hidden items-center gap-2 text-[10px] text-slate-500 sm:flex"><ShieldCheck className="size-3.5 text-emerald-600" />Default-deny policy active</span><span className="border border-slate-200 bg-white px-3 py-2 text-[10px] font-semibold text-slate-700">{labels[account.role]}</span></div></header><main className="p-5 sm:p-7 lg:ml-64 lg:p-7 xl:p-8">{children}</main></div>
}
