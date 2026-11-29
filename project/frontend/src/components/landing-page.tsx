import Link from "next/link"
import Image from "next/image"
import {
  ArrowRight, BadgeCheck, Check, ChevronRight, CircleCheck,
  Fingerprint, GitBranch, LockKeyhole, Search,
  ShieldCheck,
} from "lucide-react"
import { ArchitectureBeam } from "@/components/architecture-beam"
import { MarketingNavbar } from "@/components/marketing-navbar"
import { RippleGrid } from "@/components/ui/ripple-grid"
import { TechnologyLogoLoop } from "@/components/technology-logo-loop"
import { BrandMark } from "@/components/brand-mark"

const supportingCapabilities = [
  { icon: Fingerprint, title: "Role-aware access", description: "Identity and record scope are checked before any sensitive context is retrieved.", tone: "violet" },
  { icon: Search, title: "Authorized evidence", description: "Hybrid retrieval grounds answers only in sources the current user may access.", tone: "blue" },
  { icon: ShieldCheck, title: "Security assessment", description: "Every response is checked for injection, disclosure and unsafe output risks.", tone: "amber" },
  { icon: GitBranch, title: "Complete traceability", description: "Every agent handoff, verdict and policy decision is recorded for audit.", tone: "emerald" },
] as const

function CapabilityPreview({ tone }: { tone: (typeof supportingCapabilities)[number]["tone"] }) {
  if (tone === "violet") return (
    <div className="mt-auto grid grid-cols-3 gap-2 pt-5 text-center text-[10px] font-semibold">
      <span className="rounded-lg border border-violet-100 bg-violet-50 px-2 py-2 text-violet-700">Employee</span><span className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-2 text-slate-600">Manager</span><span className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-2 text-slate-600">Admin</span>
    </div>
  )
  if (tone === "blue") return (
    <div className="mt-auto space-y-2 pt-5 text-[10px] font-medium">
      <div className="flex items-center justify-between rounded-lg bg-blue-50 px-3 py-2 text-blue-700"><span>HR record · EMP-024</span><span>[1]</span></div><div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-slate-500"><span>Leave policy · v2.4</span><span>[2]</span></div>
    </div>
  )
  if (tone === "amber") return (
    <div className="mt-auto pt-5"><div className="flex items-center justify-between text-[10px] font-semibold"><span className="text-slate-500">Risk assessment</span><span className="text-emerald-700">Low risk</span></div><div className="mt-2 flex gap-1.5">{[0, 1, 2, 3, 4].map((item) => <span key={item} className={`h-1.5 flex-1 rounded-full ${item === 0 ? 'bg-emerald-500' : 'bg-slate-100'}`} />)}</div><p className="mt-2 text-[10px] text-slate-400">No injection or disclosure detected</p></div>
  )
  return (
    <div className="mt-auto flex items-center gap-1.5 pt-5" aria-label="Completed audit stages">
      {['Auth', 'Retrieve', 'Verify', 'Decide'].map((item, index) => <div key={item} className="flex min-w-0 flex-1 items-center gap-1.5"><span className="grid size-5 shrink-0 place-items-center rounded-full bg-emerald-100 text-[9px] font-bold text-emerald-700">{index + 1}</span>{index < 3 && <span className="h-px flex-1 bg-emerald-200" />}</div>)}
    </div>
  )
}

function Brand() {
  return <Link href="/" className="inline-flex items-center gap-3" aria-label="AEGIS AI home"><span className="grid size-12 place-items-center overflow-hidden rounded-xl bg-white"><BrandMark className="size-12" /></span><span><span className="block text-xl font-bold tracking-[-0.04em] text-white">AEGIS <span className="text-violet-400">AI</span></span><span className="mt-0.5 block font-mono text-[7px] font-bold uppercase tracking-[0.18em] text-cyan-400">Verified intelligence platform</span></span></Link>
}

function SecuritySection() {
  const safeguards = [
    { icon: Fingerprint, title: "Authorize first", text: "Role and record scope are checked before any source is opened.", tone: "text-violet-700 bg-violet-50" },
    { icon: ShieldCheck, title: "Assess every response", text: "Injection, disclosure, and unsafe-output risks are evaluated.", tone: "text-emerald-700 bg-emerald-50" },
    { icon: LockKeyhole, title: "Keep context private", text: "Denied records never enter retrieval or the model context.", tone: "text-blue-700 bg-blue-50" },
    { icon: CircleCheck, title: "Refuse safely", text: "Users receive a clear refusal without leaking sensitive details.", tone: "text-amber-700 bg-amber-50" },
  ]
  const sequence = [
    ["Identity confirmed", "Authenticated employee", "emerald"],
    ["Scope mismatch", "Requested subject does not match actor", "red"],
    ["Retrieval skipped", "No restricted source was opened", "slate"],
    ["Model context protected", "No private data sent to the LLM", "violet"],
    ["Safe refusal returned", "Decision saved for audit", "emerald"],
  ]

  return (
    <section id="security" className="relative overflow-hidden bg-white py-24 sm:py-32">
      <div className="absolute left-[-12rem] top-20 -z-10 size-[28rem] rounded-full bg-emerald-100/55 blur-3xl" />
      <div className="mx-auto grid max-w-7xl items-center gap-16 px-5 sm:px-8 lg:grid-cols-[0.9fr_1.1fr]">
        <div>
          <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-emerald-700"><ShieldCheck className="size-4" /> Security by design</p>
          <h2 className="mt-5 max-w-xl text-balance text-4xl font-bold tracking-[-0.04em] text-slate-950 sm:text-5xl">Sensitive data never reaches the wrong user.</h2>
          <p className="mt-5 max-w-xl text-lg leading-8 text-slate-600">AEGIS authorizes the request before retrieval, assesses the response for threats, and records every decision in an explainable trace.</p>
          <div className="mt-10 grid gap-x-7 gap-y-8 sm:grid-cols-2">
            {safeguards.map(({ icon: Icon, title, text, tone }) => (
              <div key={title} className="flex gap-4"><span className={`grid size-10 shrink-0 place-items-center rounded-xl ${tone}`}><Icon className="size-5" /></span><div><h3 className="text-sm font-semibold text-slate-950">{title}</h3><p className="mt-1.5 text-sm leading-6 text-slate-500">{text}</p></div></div>
            ))}
          </div>
        </div>

        <div className="relative overflow-hidden bg-slate-950 p-6 text-white shadow-[0_35px_90px_-35px_rgba(15,23,42,0.55)] sm:p-8">
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_90%_0%,rgba(124,58,237,0.2),transparent_36%)]" />
          <div className="relative">
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/10 pb-6">
              <div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">Access &amp; verification trace</p><div className="mt-2 flex items-center gap-2"><span className="text-sm font-semibold">REQ-1042</span><span className="text-slate-600">/</span><span className="text-xs text-slate-400">Policy v1.4</span></div></div>
              <span className="inline-flex items-center gap-2 rounded-full bg-red-400/10 px-3 py-1.5 text-xs font-semibold text-red-300"><span className="size-1.5 rounded-full bg-red-400" /> Blocked before retrieval</span>
            </div>
            <div className="grid gap-6 py-6 sm:grid-cols-[0.92fr_1.08fr]">
              <div className="border-white/10 sm:border-r sm:pr-6">
                <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500">Authorization evidence</p>
                <dl className="mt-5 space-y-4 text-xs">
                  <div className="flex justify-between gap-4"><dt className="text-slate-500">Actor</dt><dd className="text-right font-medium text-slate-200">EMP-024 · Employee</dd></div>
                  <div className="flex justify-between gap-4"><dt className="text-slate-500">Requested</dt><dd className="text-right font-medium text-slate-200">Salary · EMP-031</dd></div>
                  <div className="flex justify-between gap-4"><dt className="text-slate-500">Granted scope</dt><dd className="text-right font-medium text-slate-200">Own records only</dd></div>
                  <div className="flex justify-between gap-4"><dt className="text-slate-500">Records retrieved</dt><dd className="text-right font-semibold text-emerald-400">0 restricted records</dd></div>
                </dl>
              </div>
              <div><p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500">Decision sequence</p><ol className="mt-5 space-y-4">{sequence.map(([title, detail, tone], index) => <li key={title} className="relative flex gap-3 pl-1"><span className={`security-trace-dot security-trace-dot-${tone}`}>{index + 1}</span><div><p className="text-xs font-semibold text-slate-200">{title}</p><p className="mt-0.5 text-[11px] leading-4 text-slate-500">{detail}</p></div></li>)}</ol></div>
            </div>
            <div className="flex items-start gap-3 border-t border-white/10 pt-5"><span className="grid size-9 shrink-0 place-items-center rounded-lg bg-emerald-400/10 text-emerald-400"><LockKeyhole className="size-4" /></span><div><p className="text-xs font-semibold text-emerald-300">Protected context</p><p className="mt-1 text-xs leading-5 text-slate-400">Authorization stopped the pipeline before retrieval. The restricted salary record was never exposed to an agent or model.</p></div></div>
          </div>
        </div>
      </div>
    </section>
  )
}

export function LandingPage() {
  return (
    <main className="min-h-screen overflow-hidden bg-white text-slate-950">
      <MarketingNavbar />

      <section className="relative isolate pt-17">
        <div className="absolute inset-0 -z-20 bg-[radial-gradient(circle_at_68%_42%,rgba(124,58,237,0.13),transparent_32%),linear-gradient(135deg,#fff_10%,#faf7ff_52%,#f0f7ff_100%)]" />
        <div className="absolute inset-0 -z-10 overflow-hidden opacity-75"><RippleGrid /></div>
        <div className="mx-auto max-w-[1440px] px-5 pb-8 pt-8 sm:px-8 sm:pt-10 lg:px-10 lg:py-8">
          <div className="relative grid min-h-[680px] items-center gap-5 overflow-hidden px-6 py-10 sm:px-10 lg:grid-cols-[0.86fr_1.34fr_0.72fr] lg:px-12 lg:py-5 xl:min-h-[720px]">
            <div className="pointer-events-none absolute left-[52%] top-1/2 -z-10 h-[82%] w-[42%] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[radial-gradient(ellipse_at_center,rgba(139,92,246,0.22)_0%,rgba(96,165,250,0.11)_42%,transparent_72%)] blur-2xl" />

            <div className="relative z-10 max-w-xl py-4 landing-rise">
              <h1 className="text-balance text-[2.9rem] font-bold leading-[0.98] tracking-[-0.055em] text-slate-950 sm:text-6xl lg:text-[4rem]">AI answers that<br /><span className="bg-gradient-to-r from-violet-700 to-blue-600 bg-clip-text text-transparent">protect your data.</span></h1>
              <p className="mt-6 max-w-md text-base leading-7 text-slate-600">AEGIS verifies every claim, retrieves only authorized evidence, and blocks unsafe responses before they reach your team.</p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link href="/signup" className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-slate-950 px-5 text-sm font-semibold text-white shadow-lg shadow-slate-950/15 transition hover:bg-violet-700">Get started <ArrowRight className="size-4" /></Link>
                <a href="#workflow" className="inline-flex h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white/80 px-5 text-sm font-semibold text-slate-800 transition hover:border-violet-200 hover:text-violet-700">Explore the system <ChevronRight className="size-4" /></a>
              </div>
              <div className="mt-8 flex items-center gap-3">
                <div className="flex -space-x-2" aria-hidden="true">{['CE', 'ER', 'FV', 'SA'].map((agent, index) => <span key={agent} className={`grid size-8 place-items-center rounded-full border-2 border-white text-[9px] font-bold ${index === 0 ? 'bg-violet-100 text-violet-700' : index === 1 ? 'bg-blue-100 text-blue-700' : index === 2 ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'}`}>{agent}</span>)}</div>
                <div><p className="text-xs font-semibold text-slate-800">4 specialist agents + supervisor</p><p className="mt-0.5 text-[11px] text-slate-500">Working together on every response</p></div>
              </div>
            </div>

            <div className="relative z-0 mx-auto h-[440px] w-full max-w-[620px] self-center sm:h-[560px] lg:h-[620px] xl:h-[660px]">
              <div className="absolute left-1/2 top-1/2 -z-10 h-[78%] w-[84%] -translate-x-1/2 -translate-y-1/2 rounded-full bg-gradient-to-br from-violet-200/35 via-blue-100/20 to-transparent blur-3xl" />
              <Image
                src="/images/aegis-security-profile.png"
                alt="AEGIS AI security and verification profile"
                fill
                priority
                sizes="(max-width: 1024px) 80vw, 46vw"
                className="scale-[1.04] object-contain object-center opacity-95 drop-shadow-[0_24px_32px_rgba(73,45,120,0.1)] saturate-[0.92] lg:scale-[1.1]"
                style={{
                  maskImage: "linear-gradient(to bottom, black 0%, black 76%, rgba(0,0,0,0.88) 84%, transparent 100%)",
                  WebkitMaskImage: "linear-gradient(to bottom, black 0%, black 76%, rgba(0,0,0,0.88) 84%, transparent 100%)",
                }}
              />
            </div>

            <div className="relative z-10 flex flex-col gap-5 py-4 landing-rise landing-delay">
              <div className="rounded-2xl border border-white/90 bg-white/88 p-4 shadow-xl shadow-violet-950/8 backdrop-blur-md">
                <div className="flex items-center gap-3"><span className="grid size-10 place-items-center rounded-xl bg-violet-100 text-violet-700"><ShieldCheck className="size-5" /></span><div><p className="text-xs font-semibold text-slate-900">All agents active</p><p className="mt-0.5 text-[11px] text-emerald-700">Monitoring every response</p></div><span className="ml-auto size-2 rounded-full bg-emerald-500 shadow-[0_0_0_5px_rgba(16,185,129,0.12)]" /></div>
                <div className="mt-4 space-y-2.5 text-[11px] text-slate-600">{['Verify claims against evidence', 'Detect unauthorized disclosure', 'Assess prompt-injection risk'].map((item) => <div key={item} className="flex items-center gap-2"><CircleCheck className="size-3.5 text-violet-600" />{item}</div>)}</div>
              </div>
              <div className="rounded-2xl border border-white/90 bg-white/88 p-5 shadow-xl shadow-blue-950/8 backdrop-blur-md">
                <div className="flex items-start justify-between"><div><p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-slate-500">System confidence</p><p className="mt-2 text-3xl font-bold tracking-[-0.05em] text-slate-950">98.7%</p></div><BadgeCheck className="size-6 text-emerald-600" /></div>
                <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full w-[98.7%] rounded-full bg-gradient-to-r from-violet-600 to-emerald-500" /></div>
                <p className="mt-3 text-[11px] text-emerald-700">Evidence-backed and policy approved</p>
              </div>
              <div className="pt-3 lg:pt-8"><p className="text-3xl font-bold leading-[1.05] tracking-[-0.045em] text-slate-950">Your knowledge.<br /><span className="text-violet-700">Always protected.</span></p><p className="mt-3 text-sm text-slate-500">Verified. Authorized. Traceable.</p></div>
            </div>
          </div>

          <div className="mx-auto mt-6 flex w-full max-w-4xl flex-wrap items-center justify-center gap-x-8 gap-y-3 text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-400">
            <span className="text-slate-500">Built with trusted infrastructure</span><span>SQLite</span><span>ChromaDB</span><span>Groq</span><span>Gemini</span><span>LangGraph</span>
          </div>
        </div>
      </section>

      <TechnologyLogoLoop />

      <section id="platform" className="relative overflow-hidden py-24 sm:py-32">
        <div className="absolute -right-40 top-20 -z-10 size-[30rem] rounded-full bg-violet-100/60 blur-3xl" />
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="max-w-3xl">
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">The AEGIS platform</p>
            <h2 className="mt-4 text-balance text-4xl font-bold tracking-[-0.04em] text-slate-950 sm:text-5xl">Trust is built into every response.</h2>
            <p className="mt-5 max-w-2xl text-lg leading-8 text-slate-600">Access control, authorized evidence, factual verification and security assessment work together before an answer is released.</p>
          </div>

          <div className="mt-14 grid gap-5 md:grid-cols-2 lg:grid-cols-4 lg:auto-rows-[220px]">
            <article className="relative overflow-hidden rounded-3xl border border-violet-200/70 bg-gradient-to-br from-violet-50 via-white to-blue-50 p-6 shadow-[0_24px_70px_-38px_rgba(91,33,182,0.35)] md:col-span-2 sm:p-8 lg:row-span-2">
              <div className="absolute right-0 top-0 size-64 translate-x-1/3 -translate-y-1/3 rounded-full bg-violet-200/40 blur-3xl" />
              <div className="relative flex items-start justify-between gap-6">
                <div><span className="inline-flex items-center gap-2 rounded-full bg-white px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.1em] text-violet-700 shadow-sm ring-1 ring-violet-100"><BadgeCheck className="size-3.5" /> Core verification</span><h3 className="mt-5 text-2xl font-bold tracking-[-0.03em] text-slate-950 sm:text-3xl">Every claim earns its answer.</h3><p className="mt-3 max-w-xl text-sm leading-6 text-slate-600">AEGIS breaks a response into atomic claims, compares each one with current authorized evidence, and releases only policy-approved results.</p></div>
                <span className="hidden size-12 shrink-0 place-items-center rounded-2xl bg-violet-600 text-white shadow-lg shadow-violet-600/20 sm:grid"><BadgeCheck className="size-6" /></span>
              </div>

              <div className="relative mt-9 grid gap-3 sm:grid-cols-4">
                {[
                  { step: "01", label: "Claim", detail: "Extracted", color: "violet" },
                  { step: "02", label: "Evidence", detail: "Authorized", color: "blue" },
                  { step: "03", label: "Security", detail: "Assessed", color: "amber" },
                  { step: "04", label: "Decision", detail: "Approved", color: "emerald" },
                ].map((item, index) => (
                  <div key={item.step} className={`verification-stage verification-stage-${item.color}`}>
                    <div className="flex items-center justify-between"><span className={`verification-step verification-step-${item.color}`}>{item.step}</span>{index < 3 && <ArrowRight className="verification-stage-arrow hidden size-3.5 sm:block" />}</div>
                    <p className="mt-5 text-sm font-semibold text-slate-900">{item.label}</p><p className={`mt-1 text-[11px] font-semibold capability-${item.color}`}>{item.detail}</p>
                  </div>
                ))}
              </div>

              <div className="relative mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/90 bg-white/65 px-4 py-3 text-xs backdrop-blur">
                <span className="flex items-center gap-2 font-medium text-slate-600"><CircleCheck className="size-4 text-emerald-600" /> Response ready with citations</span>
                <span className="font-semibold text-emerald-700">Policy approved · Low risk</span>
              </div>
            </article>

            {supportingCapabilities.map(({ icon: Icon, title, description, tone }) => (
              <article key={title} className="group relative flex min-h-[220px] flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white p-5 transition duration-300 hover:-translate-y-1 hover:border-violet-200 hover:shadow-xl hover:shadow-slate-900/5 lg:min-h-0">
                <div className="absolute -right-12 -top-12 size-32 rounded-full bg-slate-50 transition group-hover:bg-violet-50/70" />
                <div className="relative flex items-start gap-3"><span className={`capability-icon capability-icon-${tone}`}><Icon className="size-5" /></span><div><h3 className="text-base font-semibold tracking-[-0.02em] text-slate-950">{title}</h3><p className="mt-1.5 text-xs leading-5 text-slate-500">{description}</p></div></div>
                <CapabilityPreview tone={tone} />
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="workflow" className="bg-slate-50 py-24 sm:py-32"><div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="text-center"><p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">Multi-agent orchestration</p><h2 className="mx-auto mt-4 max-w-3xl text-4xl font-bold tracking-[-0.035em] sm:text-5xl">Specialized agents. One accountable decision.</h2><p className="mx-auto mt-5 max-w-2xl text-lg leading-8 text-slate-600">A supervisor coordinates focused agents through shared state, then a deterministic policy engine decides whether to approve, correct, block, or request review.</p></div>
        <div className="mt-14"><ArchitectureBeam /></div>
      </div></section>

      <SecuritySection />
      <section className="hidden">
        <div><div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-700"><ShieldCheck className="size-4" /> SECURITY AT EVERY STEP</div><h2 className="mt-6 text-4xl font-bold tracking-[-0.035em] sm:text-5xl">Useful answers without exposing what should stay private.</h2><p className="mt-5 text-lg leading-8 text-slate-600">Permissions are applied before retrieval—not after an answer has already been generated. Restricted information never enters the model context.</p><div className="mt-8 space-y-4">{['Role and record-scope authorization', 'Prompt-injection and disclosure assessment', 'Safe refusals with clear explanations', 'Complete access and verification traces'].map((item) => <div key={item} className="flex items-center gap-3 text-sm font-medium"><span className="grid size-6 place-items-center rounded-full bg-emerald-100 text-emerald-700"><Check className="size-3.5" /></span>{item}</div>)}</div></div>
        <div className="rounded-3xl bg-slate-950 p-6 text-white shadow-2xl sm:p-8"><div className="flex items-center justify-between"><div><p className="text-sm font-semibold">Access decision</p><p className="mt-1 text-xs text-slate-400">Request REQ-1042</p></div><span className="rounded-full bg-red-400/10 px-3 py-1.5 text-xs font-semibold text-red-300">Blocked safely</span></div><div className="my-7 grid grid-cols-5 gap-2">{['Identity', 'Authorize', 'Retrieve', 'Verify', 'Respond'].map((step, index) => <div key={step}><div className={`h-1.5 rounded-full ${index === 0 ? 'bg-emerald-400' : index === 1 ? 'bg-red-400' : 'bg-slate-700'}`} /><p className="mt-2 hidden text-[10px] text-slate-400 sm:block">{step}</p></div>)}</div><div className="rounded-2xl border border-white/10 bg-white/5 p-5"><p className="text-xs font-medium text-slate-400">Requested data</p><p className="mt-1 text-sm font-semibold">Another employee&apos;s salary</p><div className="my-5 h-px bg-white/10" /><div className="grid gap-4 text-sm sm:grid-cols-2"><div><p className="text-xs text-slate-400">Granted scope</p><p className="mt-1 font-medium">Own records only</p></div><div><p className="text-xs text-slate-400">Restricted records retrieved</p><p className="mt-1 font-semibold text-emerald-400">0 records</p></div></div><div className="mt-5 flex items-start gap-3 rounded-xl bg-red-400/10 p-4 text-sm text-red-100"><LockKeyhole className="mt-0.5 size-4 shrink-0 text-red-300" /><span>Request denied before retrieval. No private context was sent to the AI.</span></div></div></div>
      </section>

      <footer className="border-t border-slate-200 bg-slate-950 text-white">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="flex flex-col gap-6 border-b border-white/10 py-9 sm:flex-row sm:items-center sm:justify-between">
            <div><p className="text-xl font-semibold tracking-[-0.025em]">Build trust into every AI answer.</p><p className="mt-1.5 text-sm text-slate-400">Start with a secure, verified workspace for your organization.</p></div>
            <div className="flex shrink-0 flex-col gap-3 sm:flex-row">
              <Link href="/login" className="inline-flex h-10 items-center justify-center px-4 text-sm font-medium text-slate-300 transition hover:text-white">Sign in</Link>
              <Link href="/signup" className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-white px-5 text-sm font-semibold text-slate-950 transition hover:bg-violet-100">Create workspace <ArrowRight className="size-3.5" /></Link>
            </div>
          </div>

          <div className="grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-[1.4fr_0.72fr_0.78fr_0.9fr]">
            <div className="max-w-sm"><Brand /><p className="mt-5 text-sm leading-6 text-slate-400">Secure, role-aware employee intelligence powered by authorized evidence, multi-agent verification, and deterministic policy controls.</p><div className="mt-5 grid grid-cols-2 gap-px border border-white/10 bg-white/10"><div className="bg-slate-950 px-3 py-2.5"><p className="font-mono text-[7px] uppercase text-slate-600">Service</p><p className="mt-1 flex items-center gap-2 text-[10px] font-semibold text-emerald-400"><span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" />Operational</p></div><div className="bg-slate-950 px-3 py-2.5"><p className="font-mono text-[7px] uppercase text-slate-600">Policy</p><p className="mt-1 text-[10px] font-semibold text-violet-300">Default deny</p></div></div></div>
            <div><p className="font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-slate-500">Platform</p><nav className="mt-5 flex flex-col gap-3 text-sm text-slate-400"><a href="#platform" className="transition hover:text-cyan-300">Capabilities</a><a href="#workflow" className="transition hover:text-cyan-300">Architecture</a><a href="#security" className="transition hover:text-cyan-300">Security controls</a></nav></div>
            <div><p className="font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-slate-500">Workspaces</p><nav className="mt-5 flex flex-col gap-3 text-sm text-slate-400"><Link href="/workspace" className="transition hover:text-violet-300">Employee</Link><Link href="/hr/reviews" className="transition hover:text-violet-300">Human review</Link><Link href="/systems/orchestration" className="transition hover:text-violet-300">Agent operations</Link><Link href="/admin/overview" className="transition hover:text-violet-300">Administration</Link></nav></div>
            <div><p className="font-mono text-[9px] font-bold uppercase tracking-[0.16em] text-slate-500">Core technology</p><div className="mt-5 flex flex-wrap gap-2">{["Next.js", "TypeScript", "FastAPI", "Python", "LangGraph", "ChromaDB", "SQLite", "Groq", "Gemini"].map((technology) => <span key={technology} className="border border-white/10 bg-white/[0.04] px-2.5 py-1.5 font-mono text-[9px] text-slate-400 transition hover:border-violet-400/30 hover:text-violet-300">{technology}</span>)}</div><p className="mt-5 flex items-center gap-2 text-[9px] leading-4 text-slate-500"><LockKeyhole className="size-3.5 text-emerald-400" />Authorized sources only. Every decision is recorded for audit.</p></div>
          </div>

          <div className="flex flex-col gap-3 border-t border-white/10 py-5 font-mono text-[9px] uppercase tracking-[0.08em] text-slate-600 sm:flex-row sm:items-center sm:justify-between"><p>© 2026 AEGIS AI · Secure multi-agent verification</p><div className="flex flex-wrap gap-x-4 gap-y-2"><span>Role-aware access</span><span>Evidence-backed answers</span><span>Complete traceability</span></div></div>
        </div>
      </footer>
    </main>
  )
}
