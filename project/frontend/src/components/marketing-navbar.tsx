"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { ArrowRight, LayoutDashboard, LogOut, Menu, UserRound, X } from "lucide-react"
import { useAuth } from "@/components/auth-provider"
import { BrandMark } from "@/components/brand-mark"

const navigation = [
  { label: "Platform", href: "#platform" },
  { label: "Architecture", href: "#workflow" },
  { label: "Security", href: "#security" },
]

const roleHome = {
  user: "/workspace",
  systems_engineer: "/systems/orchestration",
  hr: "/hr/reviews",
  hr_reviewer: "/hr/documents",
  admin: "/admin/overview",
} as const

export function MarketingBrand() {
  return (
    <Link href="/" className="group flex items-center gap-2.5" aria-label="AEGIS AI home">
      <span className="grid size-10 place-items-center overflow-hidden rounded-lg bg-white transition group-hover:scale-105"><BrandMark className="size-10" priority /></span>
      <span className="text-[19px] font-bold tracking-[-0.035em] text-slate-950">
        AEGIS <span className="text-primary">AI</span>
      </span>
    </Link>
  )
}

export function MarketingNavbar() {
  const [menuOpen, setMenuOpen] = useState(false)
  const { account, loading, logout } = useAuth()
  const workspaceHref = account ? roleHome[account.role] : "/login"

  useEffect(() => {
    document.body.style.overflow = menuOpen ? "hidden" : ""
    return () => { document.body.style.overflow = "" }
  }, [menuOpen])

  return (
    <header className="fixed inset-x-0 top-0 z-50 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex h-17 max-w-7xl items-center justify-between px-5 sm:px-8">
        <MarketingBrand />

        <nav className="hidden items-center gap-1 md:flex" aria-label="Main navigation">
          {navigation.map((item) => (
            <a key={item.href} href={item.href} className="rounded-lg px-3.5 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-950">
              {item.label}
            </a>
          ))}
        </nav>

        <div className="hidden min-w-[210px] items-center justify-end gap-2 sm:flex">
          {!loading && !account && <>
            <Link href="/login" className="rounded-lg px-4 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 hover:text-slate-950">
              Sign in
            </Link>
            <Link href={workspaceHref} className="inline-flex h-10 items-center gap-2 rounded-lg bg-slate-950 px-4.5 text-sm font-semibold text-white transition-colors hover:bg-primary">Get started<ArrowRight className="size-3.5" /></Link>
          </>}
          {!loading && account && <details className="group relative">
            <summary className="flex cursor-pointer list-none items-center gap-2 rounded-lg border border-slate-200 bg-white p-1.5 pr-3 transition hover:border-violet-300 hover:bg-violet-50/40"><span className="grid size-8 place-items-center rounded-md bg-slate-950 text-[10px] font-bold uppercase text-white">{account.email.slice(0, 2)}</span><span className="max-w-32 truncate text-xs font-semibold text-slate-800">{account.email.split("@")[0]}</span></summary>
            <div className="absolute right-0 top-12 w-64 border border-slate-200 bg-white p-2 shadow-xl shadow-slate-900/10"><div className="border-b border-slate-100 p-3"><p className="truncate text-xs font-semibold text-slate-900">{account.email}</p><p className="mt-1 text-[9px] font-bold uppercase tracking-wider text-violet-700">{account.role.replaceAll("_", " ")}</p></div><Link href={workspaceHref} className="mt-2 flex items-center gap-3 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"><LayoutDashboard className="size-4 text-violet-600" />Open dashboard</Link><button onClick={logout} className="flex w-full items-center gap-3 px-3 py-2.5 text-left text-xs font-semibold text-red-700 hover:bg-red-50"><LogOut className="size-4" />Sign out</button></div>
          </details>}
        </div>

        <button
          type="button"
          className="grid size-10 place-items-center rounded-lg border border-slate-200 bg-white text-slate-700 transition hover:bg-slate-50 sm:hidden"
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={menuOpen}
          aria-controls="mobile-navigation"
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </div>

      {menuOpen && (
        <div className="fixed inset-x-0 top-17 h-[calc(100dvh-4.25rem)] border-t border-slate-200 bg-white sm:hidden" id="mobile-navigation">
          <nav className="flex h-full flex-col px-5 py-6" aria-label="Mobile navigation">
            <div className="space-y-1">
              {navigation.map((item) => (
                <a key={item.href} href={item.href} onClick={() => setMenuOpen(false)} className="flex items-center justify-between rounded-xl px-3 py-3.5 text-base font-semibold text-slate-800 transition hover:bg-slate-50">
                  {item.label}<ArrowRight className="size-4 text-slate-400" />
                </a>
              ))}
            </div>
            <div className="mt-auto space-y-3 border-t border-slate-200 pt-6">
              {!loading && !account && <><Link href="/login" onClick={() => setMenuOpen(false)} className="flex h-12 items-center justify-center rounded-xl border border-slate-200 text-sm font-semibold text-slate-800">Sign in</Link><Link href={workspaceHref} onClick={() => setMenuOpen(false)} className="flex h-12 items-center justify-center gap-2 rounded-xl bg-slate-950 text-sm font-semibold text-white">Get started<ArrowRight className="size-4" /></Link></>}
              {!loading && account && <div className="border border-slate-200 p-3"><div className="flex items-center gap-3"><span className="grid size-10 place-items-center rounded-lg bg-slate-950 text-xs font-bold uppercase text-white"><UserRound className="size-4" /></span><div className="min-w-0"><p className="truncate text-xs font-semibold">{account.email}</p><p className="mt-1 text-[9px] uppercase text-violet-700">{account.role.replaceAll("_", " ")}</p></div></div><Link href={workspaceHref} onClick={() => setMenuOpen(false)} className="mt-3 flex h-11 items-center justify-center gap-2 bg-slate-950 text-xs font-semibold text-white"><LayoutDashboard className="size-4" />Open dashboard</Link><button onClick={logout} className="mt-2 flex h-10 w-full items-center justify-center gap-2 text-xs font-semibold text-red-700"><LogOut className="size-4" />Sign out</button></div>}
              <p className="text-center text-xs leading-5 text-slate-500">Verified answers. Authorized access. Complete traceability.</p>
            </div>
          </nav>
        </div>
      )}
    </header>
  )
}
