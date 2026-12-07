"use client"

import Link from "next/link"
import Image from "next/image"
import { FormEvent, useState } from "react"
import { useRouter } from "next/navigation"
import { ArrowLeft, ArrowRight, Check, CircleAlert, Eye, EyeOff, Fingerprint, KeyRound, LockKeyhole, Mail, Settings, ShieldCheck, User, Users } from "lucide-react"
import { api, Account, Role } from "@/lib/api"
import { useAuth } from "@/components/auth-provider"
import { BrandMark } from "@/components/brand-mark"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

const roleHome: Record<Role, string> = { user: "/workspace", systems_engineer: "/systems/orchestration", hr: "/hr/documents", hr_reviewer: "/hr/documents", admin: "/admin/overview" }
const roleLabels: Record<Role, string> = { user: "Employee workspace", systems_engineer: "Systems engineering workspace", hr: "HR workspace", hr_reviewer: "HR review workspace", admin: "Administration workspace" }
const passwordChecks = [
  { label: "8–128 characters", test: (value: string) => value.length >= 8 && value.length <= 128 },
  { label: "Uppercase letter", test: (value: string) => /[A-Z]/.test(value) },
  { label: "Lowercase letter", test: (value: string) => /[a-z]/.test(value) },
  { label: "Number", test: (value: string) => /\d/.test(value) },
]

function SecurityVisual({ mode, detectedRole, hasEmail }: { mode: "login" | "signup"; detectedRole: Role; hasEmail: boolean }) {
  const routes = [
    { role: "user" as const, icon: User, label: "Employee", detail: "Verified knowledge" },
    { role: "hr" as const, icon: Users, label: "HR reviewer", detail: "Review queue" },
    { role: "systems_engineer" as const, icon: Settings, label: "Systems engineer", detail: "Agent orchestration" },
    { role: "admin" as const, icon: ShieldCheck, label: "Administrator", detail: "Platform oversight" },
  ]
  return <section className={`${mode === "login" ? "auth-panel-enter-right lg:order-2" : "auth-panel-enter lg:order-1"} relative hidden min-h-screen overflow-hidden bg-slate-950 px-12 py-10 text-white lg:flex lg:flex-col xl:px-16`}>
    <div className="auth-grid absolute inset-0 opacity-45" /><div className="absolute -left-32 top-1/3 size-96 rounded-full bg-violet-600/20 blur-[110px]" /><div className="absolute -right-20 bottom-16 size-80 rounded-full bg-cyan-500/10 blur-[100px]" />
    <div className={`auth-background-portrait pointer-events-none absolute inset-y-[7%] w-[68%] ${mode === "login" ? "left-[-5%]" : "right-[-5%]"}`}><div className="absolute inset-[20%] rounded-full bg-violet-500/15 blur-[90px]" /><Image src="/images/aegis-secure-identity.png" alt="" fill priority sizes="34vw" className="object-contain opacity-[0.22] saturate-75" style={{ maskImage: "linear-gradient(to bottom, transparent 0%, black 18%, black 74%, transparent 100%)", WebkitMaskImage: "linear-gradient(to bottom, transparent 0%, black 18%, black 74%, transparent 100%)" }} /></div>
    <Link href="/" className="relative z-10 flex w-fit items-center gap-3"><span className="grid size-11 place-items-center overflow-hidden rounded-xl bg-white shadow-lg shadow-violet-600/25"><BrandMark className="size-11" priority /></span><span className="text-xl font-bold tracking-[-0.03em]">AEGIS <span className="text-violet-400">AI</span></span></Link>
    <div className="relative z-10 my-auto grid items-center gap-10 py-10 xl:grid-cols-[0.78fr_1.22fr]">
      <div><p className="text-xs font-bold uppercase tracking-[0.2em] text-violet-400">Role-aware access</p><h1 className="mt-5 text-balance text-5xl font-bold leading-[1.04] tracking-[-0.045em]">Your identity.<br /><span className="bg-gradient-to-r from-violet-400 to-cyan-300 bg-clip-text text-transparent">One permitted path.</span></h1><p className="mt-6 max-w-md text-base leading-7 text-slate-400">{mode === "login" ? "AEGIS authenticates your identity and opens only the workspace assigned to your role." : "Your organization email determines the access policy applied to your new account."}</p><div className="mt-8 border-l border-violet-400/40 pl-5"><p className="text-sm font-medium text-slate-200">Default-deny by design</p><p className="mt-1.5 text-xs leading-5 text-slate-500">Every other route remains unavailable until explicitly authorized.</p></div></div>
      <div className="auth-access-map relative mx-auto w-full max-w-lg">
        <div className="relative mx-auto flex w-fit items-center gap-3 rounded-xl border border-violet-400/25 bg-slate-950/65 px-4 py-3 backdrop-blur-md"><span className="grid size-9 place-items-center rounded-lg bg-violet-500/20 text-violet-300"><Fingerprint className="size-4" /></span><div><p className="text-xs font-semibold text-white">Authenticated identity</p><p className="mt-0.5 text-[10px] text-slate-400">{hasEmail ? "Domain classified · policy ready" : "Enter an email to preview access"}</p></div></div>
        <div className="mx-auto h-9 w-px bg-gradient-to-b from-violet-400/70 to-blue-400/30" />
        <div className="relative grid grid-cols-2 gap-3 before:absolute before:-top-3 before:left-1/4 before:right-1/4 before:h-px before:bg-blue-400/25">{routes.map(({ role, icon: Icon, label, detail }, index) => { const active = hasEmail && detectedRole === role; return <div key={role} className={`auth-role-route relative border px-4 py-4 transition-all duration-500 ${active ? "border-cyan-300/50 bg-cyan-300/10 shadow-[0_0_32px_-12px_rgba(34,211,238,0.65)]" : "border-white/10 bg-white/[0.035] opacity-55"}`}><span className={`grid size-8 place-items-center rounded-lg ${active ? "bg-cyan-300/15 text-cyan-300" : "bg-white/5 text-slate-500"}`}><Icon className="size-4" /></span><p className={`mt-3 text-xs font-semibold ${active ? "text-white" : "text-slate-400"}`}>{label}</p><p className="mt-1 text-[10px] text-slate-500">{detail}</p>{active && <span className="absolute right-3 top-3 flex items-center gap-1.5 text-[9px] font-bold uppercase tracking-wider text-emerald-300"><span className="size-1.5 rounded-full bg-emerald-300" /> Selected</span>}<span className={`absolute -top-3 h-3 w-px bg-blue-400/25 ${index % 2 === 0 ? "left-1/2" : "right-1/2"}`} /></div> })}</div>
        <div className="mt-5 grid grid-cols-3 gap-2 border-t border-white/10 pt-4 text-center"><div><p className="text-[9px] uppercase tracking-wider text-slate-600">Policy</p><p className="mt-1 text-[11px] font-medium text-emerald-300">Default deny</p></div><div><p className="text-[9px] uppercase tracking-wider text-slate-600">Audit</p><p className="mt-1 text-[11px] font-medium text-slate-300">Enabled</p></div><div><p className="text-[9px] uppercase tracking-wider text-slate-600">Data scope</p><p className="mt-1 text-[11px] font-medium text-slate-300">Role filtered</p></div></div>
      </div>
    </div>
    <div className="relative z-10 flex items-center justify-between border-t border-white/10 pt-5 text-[11px] text-slate-500"><span className="flex items-center gap-2"><span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_0_4px_rgba(52,211,153,0.1)]" /> Authentication service online</span><span>Encrypted · Role-aware · Auditable</span></div>
  </section>
}

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [confirmation, setConfirmation] = useState("")
  const [code, setCode] = useState("")
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const router = useRouter()
  const { setSession } = useAuth()
  const isSignup = mode === "signup"
  const privileged = /@(admin|systemengineer|hr)\.com$/i.test(email.trim())
  const emailDomain = email.trim().toLowerCase().split("@")[1] ?? ""
  const detectedRole: Role = emailDomain === "admin.com" ? "admin" : emailDomain === "systemengineer.com" ? "systems_engineer" : emailDomain === "hr.com" ? "hr" : "user"
  const showRole = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())
  const passwordScore = passwordChecks.filter(({ test }) => test(password)).length
  const strengthLabel = passwordScore <= 1 ? "Weak" : passwordScore <= 3 ? "Developing" : "Strong"
  const passwordsMatch = confirmation.length > 0 && password === confirmation

  async function submit(event: FormEvent) {
    event.preventDefault(); setError("")
    if (isSignup && password !== confirmation) { setError("Passwords do not match."); return }
    if (isSignup && !passwordChecks.every(({ test }) => test(password))) { setError("Your password does not meet all security requirements."); return }
    setBusy(true)
    try {
      if (isSignup) await api<Account>("/api/auth/signup", { method: "POST", body: JSON.stringify({ email, password, ...(code ? { signup_code: code } : {}) }) })
      const result = await api<{ user: Account; access_token: string }>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) })
      setSession(result.access_token, result.user); router.replace(roleHome[result.user.role])
    } catch (err) { setError(err instanceof Error ? err.message : "Authentication failed. Please try again.") } finally { setBusy(false) }
  }

  return <div className="min-h-screen bg-[#f7f8fc] lg:grid lg:grid-cols-2">
    <SecurityVisual mode={mode} detectedRole={detectedRole} hasEmail={showRole} />
    <main className={`relative flex min-h-screen items-center justify-center overflow-hidden px-5 py-10 sm:px-8 lg:py-12 ${isSignup ? "lg:order-2" : "lg:order-1"}`}>
      <div className="absolute right-[-9rem] top-[-9rem] size-80 rounded-full bg-violet-100/70 blur-3xl" /><div className="absolute bottom-[-10rem] left-[-8rem] size-80 rounded-full bg-blue-100/60 blur-3xl" />
      <div className={`auth-form-enter relative w-full ${isSignup ? "max-w-[520px]" : "max-w-[480px]"}`}>
        <div className="mb-8 flex items-center justify-between lg:hidden"><Link href="/" className="flex items-center gap-2.5"><span className="grid size-10 place-items-center overflow-hidden rounded-lg bg-white"><BrandMark className="size-10" priority /></span><span className="text-lg font-bold tracking-[-0.03em]">AEGIS <span className="text-violet-600">AI</span></span></Link><Link href="/" className="flex items-center gap-1.5 text-xs font-medium text-slate-500"><ArrowLeft className="size-3.5" /> Home</Link></div>
        <Link href="/" className="mb-5 hidden w-fit items-center gap-1.5 text-xs font-medium text-slate-500 transition hover:text-slate-950 lg:flex"><ArrowLeft className="size-3.5" /> Back to home</Link>
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-[0_24px_70px_-38px_rgba(15,23,42,0.28)] sm:p-8">
          <nav className="mb-7 grid grid-cols-2 rounded-xl bg-slate-100 p-1" aria-label="Authentication mode"><Link href="/login" className={`flex h-9 items-center justify-center rounded-lg text-xs font-semibold transition-all ${!isSignup ? "bg-white text-slate-950 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}>Sign in</Link><Link href="/signup" className={`flex h-9 items-center justify-center rounded-lg text-xs font-semibold transition-all ${isSignup ? "bg-white text-slate-950 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}>Create account</Link></nav>
          <div key={`heading-${mode}`} className="auth-mode-enter mb-8"><span className="inline-flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.16em] text-violet-700"><LockKeyhole className="size-3.5" /> Secure workspace</span><h2 className="mt-4 text-3xl font-bold tracking-[-0.04em] text-slate-950 sm:text-4xl">{isSignup ? "Create your account" : "Welcome back"}</h2><p className="mt-2 text-sm leading-6 text-slate-500">{isSignup ? "Your organization email securely determines your workspace role." : "Enter your credentials to access your role-aware workspace."}</p></div>
          <form key={`form-${mode}`} onSubmit={submit} className="auth-mode-enter space-y-5">
            <label className="block text-sm font-semibold text-slate-800">Work email<div className="relative mt-2"><Mail className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><Input className="h-12 border-slate-200 bg-slate-50/60 pl-10 focus-visible:bg-white" type="email" autoComplete="email" placeholder="you@company.com" value={email} onChange={(event) => setEmail(event.target.value)} required /></div></label>
            {showRole && <div className="auth-disclosure flex items-center justify-between rounded-xl border border-violet-100 bg-violet-50/60 px-3.5 py-3"><div className="flex items-center gap-2.5"><span className="grid size-8 place-items-center rounded-lg bg-white text-violet-700 shadow-sm"><Fingerprint className="size-4" /></span><div><p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-violet-600">Detected access</p><p className="mt-0.5 text-xs font-semibold text-slate-800">{roleLabels[detectedRole]}</p></div></div><span className="text-[10px] font-medium text-slate-500">From email domain</span></div>}
            <label className="block text-sm font-semibold text-slate-800">Password<div className="relative mt-2"><KeyRound className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><Input className="h-12 border-slate-200 bg-slate-50/60 px-10 focus-visible:bg-white" type={showPassword ? "text" : "password"} autoComplete={isSignup ? "new-password" : "current-password"} placeholder="Enter your password" value={password} onChange={(event) => setPassword(event.target.value)} required /><button type="button" onClick={() => setShowPassword((visible) => !visible)} className="absolute right-3 top-1/2 grid size-7 -translate-y-1/2 place-items-center text-slate-400 hover:text-slate-700" aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}</button></div></label>
            {isSignup && <><div><div className="flex items-center justify-between text-[11px]"><span className="font-medium text-slate-500">Password strength</span><span className={passwordScore === 4 ? "font-semibold text-emerald-700" : "font-medium text-slate-500"}>{strengthLabel}</span></div><div className="mt-2 grid grid-cols-4 gap-1.5">{[1, 2, 3, 4].map((level) => <span key={level} className={`h-1.5 rounded-full transition-colors duration-300 ${passwordScore >= level ? passwordScore === 4 ? "bg-emerald-500" : "bg-violet-500" : "bg-slate-100"}`} />)}</div></div><div className="grid grid-cols-2 gap-x-3 gap-y-2">{passwordChecks.map(({ label, test }) => { const passed = test(password); return <span key={label} className={`flex items-center gap-1.5 text-[11px] ${passed ? "text-emerald-700" : "text-slate-400"}`}><span className={`grid size-3.5 place-items-center rounded-full ${passed ? "bg-emerald-100" : "bg-slate-100"}`}><Check className="size-2.5" /></span>{label}</span> })}</div><label className="block text-sm font-semibold text-slate-800">Confirm password<Input className={`mt-2 h-12 bg-slate-50/60 focus-visible:bg-white ${passwordsMatch ? "border-emerald-300" : "border-slate-200"}`} type={showPassword ? "text" : "password"} autoComplete="new-password" placeholder="Re-enter your password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} required />{confirmation && <span className={`mt-2 flex items-center gap-1.5 text-[11px] font-normal ${passwordsMatch ? "text-emerald-700" : "text-red-600"}`}>{passwordsMatch && <Check className="size-3.5" />}{passwordsMatch ? "Passwords match" : "Passwords do not match"}</span>}</label></>}
            {isSignup && privileged && <label className="auth-disclosure block text-sm font-semibold text-slate-800">Privileged signup code<Input className="mt-2 h-12 border-violet-200 bg-violet-50/50 focus-visible:bg-white" type="password" autoComplete="off" placeholder="Enter your organization code" value={code} onChange={(event) => setCode(event.target.value)} required /><span className="mt-2 block text-[11px] font-normal leading-4 text-slate-500">This email domain requires an administrator-issued code.</span></label>}
            {error && <div role="alert" className="flex items-start gap-2.5 border border-red-100 bg-red-50 px-3.5 py-3 text-sm leading-5 text-red-700"><CircleAlert className="mt-0.5 size-4 shrink-0" /><span>{error}</span></div>}
            {isSignup && <p className="text-[11px] leading-5 text-slate-500">By creating an account, you agree to use AEGIS only with organizational data you are authorized to access.</p>}
            <Button type="submit" className="h-12 w-full bg-slate-950 text-white shadow-lg shadow-slate-950/10 hover:bg-violet-700" disabled={busy}>{busy ? <><span className="size-4 animate-spin rounded-full border-2 border-white/30 border-t-white" /> Securing your session…</> : <>{isSignup ? "Create secure account" : "Sign in to workspace"}<ArrowRight className="size-4" /></>}</Button>
          </form>
          <div className="mt-6 flex items-center gap-3 text-[10px] font-medium uppercase tracking-[0.1em] text-slate-400"><span className="h-px flex-1 bg-slate-200" /><span>Protected authentication</span><span className="h-px flex-1 bg-slate-200" /></div>
          <p className="mt-6 text-center text-sm text-slate-500">{isSignup ? "Already registered?" : "New to AEGIS?"} <Link className="font-semibold text-violet-700 hover:text-violet-900" href={isSignup ? "/login" : "/signup"}>{isSignup ? "Sign in" : "Create an account"}</Link></p>
        </div>
        <p className="mt-5 flex items-center justify-center gap-2 text-center text-[11px] text-slate-400"><ShieldCheck className="size-3.5" /> Credentials are sent only to the AEGIS authentication API.</p>
      </div>
    </main>
  </div>
}
