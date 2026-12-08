"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { Activity, Bot, ChevronDown, ClipboardCheck, FileArchive, FolderKanban, Gauge, HelpCircle, Home, LibraryBig, LockKeyhole, LogOut, Menu, Radio, ShieldCheck, UserRound, Users, Workflow } from "lucide-react"
import { useAuth } from "@/components/auth-provider"
import { BrandMark } from "@/components/brand-mark"
import { RoleTour } from "@/components/role-tour"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

const labels = { user: "Employee", systems_engineer: "Systems Engineer", hr: "HR", hr_reviewer: "HR Reviewer", admin: "Administrator" }
const workspaceNames = { user: "Employee workspace", systems_engineer: "Systems workspace", hr: "HR workspace", hr_reviewer: "Review workspace", admin: "Administration workspace" }

export function AppShell({ children }: { children: React.ReactNode }) {
  const { account, loading, logout } = useAuth()
  const pathname = usePathname()

  if (loading || !account) return <div className="grid min-h-screen place-items-center bg-slate-950"><div className="flex items-center gap-3 text-sm text-slate-400"><span className="size-4 animate-spin rounded-full border-2 border-violet-900 border-t-violet-400" />Loading secure workspace…</div></div>

  const links = [
    { href: "/workspace", label: "Overview", icon: Gauge, roles: ["user", "systems_engineer", "hr", "hr_reviewer", "admin"], group: "core" },
    { href: "/workspace/chat", label: "Verified chatbot", icon: Bot, roles: ["user", "systems_engineer", "hr", "hr_reviewer", "admin"], group: "core" },
    { href: "/workspace/activity", label: "My activity", icon: Activity, roles: ["user", "systems_engineer", "hr", "hr_reviewer", "admin"], group: "core" },
    { href: "/workspace/documents", label: "Document library", icon: LibraryBig, roles: ["user", "systems_engineer", "hr", "hr_reviewer", "admin"], group: "core" },
    { href: "/systems/orchestration", label: "Agent orchestration", icon: Workflow, roles: ["systems_engineer", "admin"], group: "operations" },
    { href: "/systems/runs", label: "Verification runs", icon: ClipboardCheck, roles: ["systems_engineer", "admin"], group: "operations" },
    { href: "/hr/reviews", label: "Human review", icon: Users, roles: ["hr", "hr_reviewer", "admin"], group: "operations" },
    { href: "/hr/documents", label: "Document governance", icon: FileArchive, roles: ["hr", "hr_reviewer"], group: "operations" },
    { href: "/admin/overview", label: "Admin overview", icon: ShieldCheck, roles: ["admin"], group: "administration" },
  ].filter((item) => item.roles.includes(account.role))

  const isActive = (href: string) => pathname === href || (href !== "/workspace" && pathname.startsWith(`${href}/`))
  const currentLabel = links.find((item) => isActive(item.href))?.label ?? "Workspace"
  const tourTargets: Record<string, string> = { "/workspace": "nav-overview", "/workspace/chat": "nav-chat", "/workspace/activity": "nav-activity", "/workspace/documents": "nav-library", "/systems/orchestration": "nav-orchestration", "/systems/runs": "nav-runs", "/hr/reviews": "nav-reviews", "/hr/documents": "nav-documents", "/admin/overview": "nav-admin" }

  const renderLinks = (group: string) => <nav className="mt-2 space-y-1 px-3">{links.filter((item) => item.group === group).map(({ href, label, icon: Icon }) => {
    const active = isActive(href)
    return <Link key={href} href={href} data-tour={tourTargets[href]} className={cn("group relative flex h-11 items-center gap-3 border-l-2 border-transparent px-3 text-[13px] font-medium text-slate-400 transition duration-200 hover:bg-white/[0.045] hover:text-slate-100", active && "border-violet-400 bg-gradient-to-r from-violet-500/20 to-cyan-500/[0.04] text-white shadow-[inset_0_0_20px_rgba(124,58,237,0.08)]")}><span className={cn("grid size-7 place-items-center border border-white/[0.06] bg-white/[0.025] text-slate-500 transition group-hover:border-violet-400/30 group-hover:text-violet-300", active && "border-violet-400/40 bg-violet-500/15 text-violet-300 shadow-[0_0_14px_rgba(124,58,237,0.25)]")}><Icon className="size-3.5" /></span><span className="flex-1">{label}</span>{active && <span className="size-1.5 rounded-full bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.8)]" />}</Link>
  })}</nav>

  const sidebar = <div className="flex h-full flex-col bg-[#07101f] text-white">
    <div className="flex h-17 items-center border-b border-white/[0.08] px-5"><Link href="/" className="group flex items-center gap-3"><span className="grid size-10 place-items-center overflow-hidden border border-violet-400/30 bg-white shadow-[0_0_20px_rgba(124,58,237,0.3)] transition group-hover:shadow-[0_0_28px_rgba(124,58,237,0.45)]"><BrandMark className="size-10" priority /></span><div><div className="text-lg font-bold tracking-[-0.04em]">AEGIS <span className="text-violet-400">AI</span></div><div className="font-mono text-[7px] font-semibold uppercase tracking-[0.18em] text-cyan-400/80">Secure control plane</div></div></Link></div>

    <div className="p-4"><div data-tour="workspace-identity" className="border border-white/[0.08] bg-[#0b1628] p-3"><div className="flex items-start gap-3"><span className="grid size-8 shrink-0 place-items-center border border-cyan-400/20 bg-cyan-400/[0.06] text-cyan-300"><FolderKanban className="size-4" /></span><div className="min-w-0 flex-1"><p className="truncate text-xs font-semibold text-slate-100">{workspaceNames[account.role]}</p><div className="mt-1.5 flex items-center gap-1.5 font-mono text-[8px] uppercase text-emerald-400"><span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_7px_rgba(52,211,153,0.75)]" />Production</div></div><ChevronDown className="size-3.5 text-slate-600" /></div><div className="mt-3 flex items-center justify-between border-t border-white/[0.06] pt-3"><span className="font-mono text-[7px] uppercase tracking-wider text-slate-600">Access scope</span><span className="font-mono text-[7px] font-bold uppercase tracking-wider text-violet-300">{labels[account.role]}</span></div></div></div>

    <SidebarGroup label="Workspace" />{renderLinks("core")}
    {links.some((item) => item.group === "operations") && <><SidebarGroup label="Operations" />{renderLinks("operations")}</>}
    {links.some((item) => item.group === "administration") && <><SidebarGroup label="Administration" />{renderLinks("administration")}</>}

    <div className="mt-auto p-4"><div data-tour="system-status" className="border border-white/[0.08] bg-[#0b1628] p-3"><div className="flex items-center justify-between"><span className="font-mono text-[7px] font-bold uppercase tracking-[0.14em] text-slate-500">System status</span><Radio className="size-3 animate-pulse text-emerald-400" /></div><StatusRow icon={LockKeyhole} label="Authentication" value="Online" /><StatusRow icon={ShieldCheck} label="Policy mode" value="Default deny" /><StatusRow icon={Workflow} label="Agent network" value="Operational" /></div>
      <div className="mt-3 border-t border-white/[0.08] pt-4"><div className="flex items-center gap-3"><span className="grid size-9 shrink-0 place-items-center border border-violet-400/30 bg-violet-500/10 text-xs font-bold uppercase text-violet-200">{account.email.slice(0, 2)}</span><div className="min-w-0 flex-1"><p className="truncate text-xs font-semibold text-slate-200">{account.email}</p><p className="mt-1 font-mono text-[7px] uppercase tracking-wider text-slate-500">{labels[account.role]}</p></div><Button variant="ghost" size="icon-sm" className="text-slate-500 hover:bg-red-500/10 hover:text-red-400" onClick={logout} aria-label="Sign out"><LogOut className="size-4" /></Button></div></div>
    </div>
  </div>

  return <div className="min-h-screen overflow-x-clip bg-[#f6f7fb]">
    <RoleTour role={account.role} />
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-[272px] border-r border-slate-800 bg-[#07101f] lg:block">{sidebar}</aside>
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-3 backdrop-blur sm:px-5 lg:ml-[272px] lg:h-17 lg:px-7">
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        <Sheet>
          <SheetTrigger render={<Button className="shrink-0 lg:hidden" size="icon" variant="ghost" aria-label="Open workspace navigation" />}><Menu /></SheetTrigger>
          <SheetContent side="left" className="w-[min(88vw,300px)] max-w-none border-r-0 bg-[#07101f] p-0">{sidebar}</SheetContent>
        </Sheet>
        <div className="min-w-0 text-[11px]"><span className="hidden text-slate-400 sm:inline">{workspaceNames[account.role]} <span className="mx-2">/</span></span><span className="block truncate font-semibold text-slate-800 sm:inline">{currentLabel}</span></div>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <Link href="/" aria-label="Return to homepage" className="inline-flex size-9 items-center justify-center border border-slate-200 bg-white text-slate-700 transition hover:border-violet-300 hover:text-violet-700 sm:w-auto sm:gap-2 sm:px-3"><Home className="size-3.5" /><span className="hidden text-[10px] font-semibold sm:inline">Home</span></Link>
        <span className="hidden items-center gap-2 px-2 text-[10px] text-slate-500 xl:flex"><ShieldCheck className="size-3.5 text-emerald-600" />Default-deny policy active</span>
        <details className="group relative"><summary data-tour="profile-menu" aria-label="Open account menu" className="flex h-9 cursor-pointer list-none items-center gap-2 border border-slate-200 bg-white p-1 pr-2 transition hover:border-violet-300"><span className="grid size-7 place-items-center bg-slate-950 text-[9px] font-bold uppercase text-white">{account.email.slice(0, 2)}</span><span className="hidden text-[10px] font-semibold text-slate-700 sm:inline">{labels[account.role]}</span><ChevronDown className="size-3 text-slate-400" /></summary><div className="absolute right-0 top-11 w-[min(16rem,calc(100vw-1.5rem))] border border-slate-200 bg-white p-2 shadow-xl shadow-slate-900/10"><div className="border-b border-slate-100 p-3"><div className="flex items-center gap-3"><span className="grid size-9 place-items-center bg-violet-50 text-violet-700"><UserRound className="size-4" /></span><div className="min-w-0"><p className="truncate text-xs font-semibold text-slate-900">{account.email}</p><p className="mt-1 text-[8px] font-bold uppercase tracking-wider text-violet-700">{labels[account.role]}</p></div></div></div><Link href="/" className="mt-2 flex items-center gap-3 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"><Home className="size-4 text-violet-600" />Return to homepage</Link><button onClick={() => window.dispatchEvent(new Event("aegis:restart-tour"))} className="flex w-full items-center gap-3 px-3 py-2.5 text-left text-xs font-semibold text-slate-700 hover:bg-violet-50 hover:text-violet-700"><HelpCircle className="size-4" />Restart guided tour</button><button onClick={logout} className="flex w-full items-center gap-3 px-3 py-2.5 text-left text-xs font-semibold text-red-700 hover:bg-red-50"><LogOut className="size-4" />Sign out</button></div></details>
      </div>
    </header>
    <main className="min-w-0 p-3 sm:p-5 md:p-6 lg:ml-[272px] lg:p-7 xl:p-8">{children}</main>
  </div>
}

function SidebarGroup({ label }: { label: string }) {
  return <div className="mb-1 mt-5 px-5 font-mono text-[8px] font-bold uppercase tracking-[0.18em] text-slate-600">{label}</div>
}

function StatusRow({ icon: Icon, label, value }: { icon: typeof ShieldCheck; label: string; value: string }) {
  return <div className="mt-3 flex items-center gap-2"><Icon className="size-3 text-slate-600" /><span className="flex-1 text-[9px] text-slate-500">{label}</span><span className="flex items-center gap-1.5 font-mono text-[7px] uppercase text-emerald-400"><span className="size-1 rounded-full bg-emerald-400" />{value}</span></div>
}
