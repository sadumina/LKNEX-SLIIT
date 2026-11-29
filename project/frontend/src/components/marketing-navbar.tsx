"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { ArrowRight, Menu, ShieldCheck, X } from "lucide-react"
import { useAuth } from "@/components/auth-provider"

const navigation = [
  { label: "Platform", href: "#platform" },
  { label: "Architecture", href: "#workflow" },
  { label: "Security", href: "#security" },
]

const roleHome = {
  user: "/workspace",
  systems_engineer: "/systems/orchestration",
  hr: "/hr/reviews",
  admin: "/admin/overview",
} as const

export function MarketingBrand() {
  return (
    <Link href="/" className="group flex items-center gap-2.5" aria-label="AEGIS AI home">
      <span className="grid size-9 place-items-center rounded-lg bg-slate-950 text-white transition group-hover:bg-primary">
        <ShieldCheck className="size-[18px]" strokeWidth={2} />
      </span>
      <span className="text-[19px] font-bold tracking-[-0.035em] text-slate-950">
        AEGIS <span className="text-primary">AI</span>
      </span>
    </Link>
  )
}

export function MarketingNavbar() {
  const [menuOpen, setMenuOpen] = useState(false)
  const { account, loading } = useAuth()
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
          {!loading && !account && (
            <Link href="/login" className="rounded-lg px-4 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 hover:text-slate-950">
              Sign in
            </Link>
          )}
          <Link
            href={workspaceHref}
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-slate-950 px-4.5 text-sm font-semibold text-white transition-colors hover:bg-primary"
          >
            {account ? "Open workspace" : "Get started"}
            <ArrowRight className="size-3.5" />
          </Link>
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
              {!loading && !account && <Link href="/login" onClick={() => setMenuOpen(false)} className="flex h-12 items-center justify-center rounded-xl border border-slate-200 text-sm font-semibold text-slate-800">Sign in</Link>}
              <Link href={workspaceHref} onClick={() => setMenuOpen(false)} className="flex h-12 items-center justify-center gap-2 rounded-xl bg-slate-950 text-sm font-semibold text-white">
                {account ? "Open workspace" : "Get started"}<ArrowRight className="size-4" />
              </Link>
              <p className="text-center text-xs leading-5 text-slate-500">Verified answers. Authorized access. Complete traceability.</p>
            </div>
          </nav>
        </div>
      )}
    </header>
  )
}
