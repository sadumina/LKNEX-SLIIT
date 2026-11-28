"use client"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Activity, Bot, ClipboardCheck, Gauge, LogOut, Menu, ShieldCheck, Users, Workflow } from "lucide-react"
import { useAuth } from "@/components/auth-provider"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet"
import { cn } from "@/lib/utils"

const labels = { user: "Employee", systems_engineer: "Systems Engineer", hr: "HR Reviewer", admin: "Administrator" }
export function AppShell({ children }: { children: React.ReactNode }) {
  const { account, loading, logout } = useAuth(); const pathname = usePathname()
  if (loading || !account) return <div className="grid min-h-screen place-items-center text-sm text-slate-500">Loading secure workspace…</div>
  const links = [
    ["/workspace", "Overview", Gauge, ["user", "systems_engineer", "hr", "admin"]], ["/workspace/chat", "Verified chatbot", Bot, ["user", "systems_engineer", "hr", "admin"]], ["/workspace/activity", "My activity", Activity, ["user", "systems_engineer", "hr", "admin"]], ["/systems/orchestration", "Agent orchestration", Workflow, ["systems_engineer", "admin"]], ["/systems/runs", "Verification runs", ClipboardCheck, ["systems_engineer", "admin"]], ["/hr/reviews", "Human review", Users, ["hr", "admin"]], ["/admin/overview", "Admin overview", ShieldCheck, ["admin"]],
  ].filter((item) => (item[3] as string[]).includes(account.role)) as [string, string, typeof Gauge, string[]][]
  const nav = <><div className="flex items-center gap-3 px-4 py-6"><div className="grid size-10 place-items-center rounded-xl bg-indigo-600 text-white"><ShieldCheck /></div><div><div className="text-xl font-bold">AEGIS <span className="text-xs text-indigo-600">AI</span></div><div className="text-xs text-slate-500">Trust every response.</div></div></div><div className="mx-3 mb-5 rounded-xl border bg-slate-50 p-3 text-xs"><div className="font-semibold">Enterprise workspace</div><div className="mt-1 text-slate-500">Verified knowledge · Live</div></div><nav className="space-y-1 px-3">{links.map(([href, label, Icon]) => <Link key={href} href={href} className={cn("flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-600 hover:bg-indigo-50", pathname === href && "bg-indigo-50 font-semibold text-indigo-700")}><Icon className="size-4" />{label}</Link>)}</nav><div className="mt-auto border-t p-4"><div className="truncate text-sm font-semibold">{account.email}</div><div className="mb-3 text-xs text-slate-500">{labels[account.role]}</div><Button variant="outline" className="w-full justify-start" onClick={logout}><LogOut className="mr-2 size-4" />Sign out</Button></div></>
  return <div className="min-h-screen bg-[#f5f7fb]"><aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r bg-white lg:flex">{nav}</aside><header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b bg-white/95 px-5 lg:ml-64"><Sheet><SheetTrigger render={<Button className="lg:hidden" size="icon" variant="ghost" />}><Menu /></SheetTrigger><SheetContent side="left" className="flex w-72 flex-col p-0">{nav}</SheetContent></Sheet><div className="text-sm text-slate-500">Secure employee intelligence</div><div className="rounded-lg border px-3 py-2 text-sm">{labels[account.role]}</div></header><main className="p-5 lg:ml-64 lg:p-8">{children}</main></div>
}
