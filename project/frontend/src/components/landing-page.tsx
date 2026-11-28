import Link from "next/link"
import {
  ArrowRight, BadgeCheck, Bot, Check, ChevronRight, CircleCheck,
  Fingerprint, GitBranch, LockKeyhole, Menu, MessagesSquare, Search,
  ShieldCheck, Sparkles, UserCheck,
} from "lucide-react"
import { ArchitectureBeam } from "@/components/architecture-beam"

const capabilities = [
  { icon: Fingerprint, title: "Identity-aware access", description: "Every request is evaluated against the user's role and record scope before sensitive context is retrieved." },
  { icon: Search, title: "Grounded retrieval", description: "Answers are built from authorized organizational sources, with citations that make evidence easy to inspect." },
  { icon: BadgeCheck, title: "Claim-level verification", description: "Each factual claim is compared with current evidence before the response is approved or corrected." },
  { icon: ShieldCheck, title: "Security by design", description: "Prompt injection, unauthorized disclosure, and unsafe output patterns are assessed throughout the workflow." },
  { icon: GitBranch, title: "Traceable decisions", description: "The supervisor records every handoff, verdict, policy decision, correction, and release outcome." },
  { icon: UserCheck, title: "Human review when needed", description: "Uncertain or high-risk cases are held safely and routed to the right reviewer instead of being guessed." },
]

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-3" aria-label="AEGIS AI home">
      <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground shadow-lg shadow-primary/20"><ShieldCheck className="size-5" /></span>
      <span className="text-xl font-bold tracking-tight">AEGIS <span className="text-primary">AI</span></span>
    </Link>
  )
}

export function LandingPage() {
  return (
    <main className="min-h-screen overflow-hidden bg-white text-slate-950">
      <header className="fixed inset-x-0 top-0 z-50 border-b border-slate-200/70 bg-white/85 backdrop-blur-xl">
        <div className="mx-auto flex h-18 max-w-7xl items-center justify-between px-5 sm:px-8">
          <Brand />
          <nav className="hidden items-center gap-8 text-sm font-medium text-slate-600 md:flex" aria-label="Main navigation">
            <a href="#platform" className="transition hover:text-slate-950">Platform</a>
            <a href="#workflow" className="transition hover:text-slate-950">How it works</a>
            <a href="#security" className="transition hover:text-slate-950">Security</a>
          </nav>
          <div className="hidden items-center gap-3 sm:flex">
            <Link href="/login" className="rounded-lg px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100">Sign in</Link>
            <Link href="/signup" className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-semibold text-white shadow-lg shadow-primary/20 transition hover:-translate-y-0.5 hover:bg-primary/90">Get started <ArrowRight className="size-4" /></Link>
          </div>
          <Link href="/login" className="grid size-10 place-items-center rounded-lg border border-slate-200 sm:hidden" aria-label="Open sign in"><Menu className="size-5" /></Link>
        </div>
      </header>

      <section className="relative isolate pt-18">
        <div className="landing-grid absolute inset-0 -z-20" />
        <div className="absolute left-1/2 top-10 -z-10 h-[520px] w-[760px] -translate-x-1/2 rounded-full bg-violet-300/25 blur-3xl" />
        <div className="mx-auto grid max-w-7xl items-center gap-16 px-5 py-20 sm:px-8 sm:py-28 lg:grid-cols-[1fr_0.95fr] lg:py-32">
          <div className="max-w-2xl landing-rise">
            <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-primary/15 bg-primary/5 px-3.5 py-2 text-xs font-semibold text-primary"><Sparkles className="size-3.5" /> Verified intelligence for every team</div>
            <h1 className="text-balance text-5xl font-bold leading-[1.04] tracking-[-0.045em] sm:text-6xl lg:text-7xl">The right answer.<br /><span className="text-primary">Only the right access.</span></h1>
            <p className="mt-7 max-w-xl text-lg leading-8 text-slate-600 sm:text-xl">AEGIS connects your people to trusted organizational knowledge while every claim is verified, every permission is enforced, and every decision stays traceable.</p>
            <div className="mt-9 flex flex-col gap-3 sm:flex-row">
              <Link href="/signup" className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-primary px-6 text-sm font-semibold text-white shadow-xl shadow-primary/20 transition hover:-translate-y-0.5 hover:bg-primary/90">Create your workspace <ArrowRight className="size-4" /></Link>
              <a href="#workflow" className="inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-6 text-sm font-semibold text-slate-800 shadow-sm transition hover:border-slate-300 hover:bg-slate-50">See how it works <ChevronRight className="size-4" /></a>
            </div>
            <div className="mt-8 flex flex-wrap gap-x-6 gap-y-3 text-sm text-slate-500">
              {['Role-aware by default', 'Evidence-backed answers', 'Full audit trail'].map((item) => <span key={item} className="flex items-center gap-2"><CircleCheck className="size-4 text-emerald-600" />{item}</span>)}
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-xl landing-rise landing-delay">
            <div className="absolute -inset-5 -z-10 rounded-[2rem] bg-gradient-to-br from-primary/20 via-blue-200/20 to-emerald-200/30 blur-2xl" />
            <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-2xl shadow-slate-900/10">
              <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
                <div className="flex items-center gap-3"><span className="grid size-9 place-items-center rounded-lg bg-primary/10 text-primary"><Bot className="size-4" /></span><div><p className="text-sm font-semibold">AEGIS assistant</p><p className="text-xs text-slate-500">Access-aware verification</p></div></div>
                <span className="flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1.5 text-[11px] font-semibold text-emerald-700"><span className="size-1.5 rounded-full bg-emerald-500" />Protected</span>
              </div>
              <div className="space-y-5 bg-slate-50/70 p-5 sm:p-6">
                <div className="ml-auto max-w-[82%] rounded-2xl rounded-tr-sm bg-primary px-4 py-3 text-sm leading-6 text-white shadow-sm">How many annual leave days do I have remaining?</div>
                <div className="max-w-[92%] rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-emerald-700"><BadgeCheck className="size-4" /> VERIFIED ANSWER</div>
                  <p className="font-semibold text-slate-900">You have 12 days of annual leave remaining.</p>
                  <p className="mt-2 text-sm leading-6 text-slate-600">Your annual allowance is 20 days, and you have used 8 days.</p>
                  <div className="mt-4 flex flex-wrap gap-2 text-[11px] font-medium"><span className="rounded-md bg-blue-50 px-2.5 py-1.5 text-blue-700">[1] Your HR record</span><span className="rounded-md bg-emerald-50 px-2.5 py-1.5 text-emerald-700">Access allowed</span></div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5"><div className="flex items-center justify-between text-xs"><span className="font-semibold text-slate-700">Verification trace</span><span className="text-emerald-700">Completed in 1.18s</span></div><div className="mt-3 flex items-center gap-1.5">{['Identity', 'Retrieve', 'Verify', 'Secure', 'Release'].map((step) => <span key={step} className="h-1.5 flex-1 rounded-full bg-emerald-500" title={step} />)}</div></div>
              </div>
            </div>
            <div className="absolute -bottom-5 -left-5 hidden items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 pr-5 shadow-xl sm:flex"><span className="grid size-9 place-items-center rounded-lg bg-emerald-50 text-emerald-700"><LockKeyhole className="size-4" /></span><div><p className="text-xs font-semibold">Private by design</p><p className="text-[11px] text-slate-500">Only permitted records retrieved</p></div></div>
          </div>
        </div>
      </section>

      <section className="border-y border-slate-200 bg-slate-950 text-white"><div className="mx-auto grid max-w-7xl gap-6 px-5 py-7 text-sm sm:grid-cols-3 sm:px-8"><div className="flex items-center gap-3"><Check className="size-4 text-emerald-400" /><span><strong>Default-deny</strong> access policy</span></div><div className="flex items-center gap-3"><Check className="size-4 text-emerald-400" /><span><strong>Claim-level</strong> factual verification</span></div><div className="flex items-center gap-3"><Check className="size-4 text-emerald-400" /><span><strong>End-to-end</strong> decision traceability</span></div></div></section>

      <section id="platform" className="mx-auto max-w-7xl px-5 py-24 sm:px-8 sm:py-32">
        <div className="max-w-2xl"><p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">One trusted platform</p><h2 className="mt-4 text-4xl font-bold tracking-[-0.035em] sm:text-5xl">Confidence built into every response.</h2><p className="mt-5 text-lg leading-8 text-slate-600">AEGIS combines access control, verified evidence, and security assessment so your teams can move quickly without losing control.</p></div>
        <div className="mt-14 grid gap-4 md:grid-cols-2 lg:grid-cols-3">{capabilities.map(({ icon: Icon, title, description }) => <article key={title} className="group rounded-2xl border border-slate-200 bg-white p-6 transition duration-300 hover:-translate-y-1 hover:border-primary/25 hover:shadow-xl hover:shadow-slate-900/5"><span className="grid size-11 place-items-center rounded-xl bg-primary/8 text-primary transition group-hover:bg-primary group-hover:text-white"><Icon className="size-5" /></span><h3 className="mt-5 text-lg font-semibold">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{description}</p></article>)}</div>
      </section>

      <section id="workflow" className="bg-slate-50 py-24 sm:py-32"><div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="text-center"><p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">Multi-agent orchestration</p><h2 className="mx-auto mt-4 max-w-3xl text-4xl font-bold tracking-[-0.035em] sm:text-5xl">Specialized agents. One accountable decision.</h2><p className="mx-auto mt-5 max-w-2xl text-lg leading-8 text-slate-600">A supervisor coordinates focused agents through shared state, then a deterministic policy engine decides whether to approve, correct, block, or request review.</p></div>
        <div className="mt-14"><ArchitectureBeam /></div>
      </div></section>

      <section id="security" className="mx-auto grid max-w-7xl items-center gap-14 px-5 py-24 sm:px-8 sm:py-32 lg:grid-cols-2">
        <div><div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-700"><ShieldCheck className="size-4" /> SECURITY AT EVERY STEP</div><h2 className="mt-6 text-4xl font-bold tracking-[-0.035em] sm:text-5xl">Useful answers without exposing what should stay private.</h2><p className="mt-5 text-lg leading-8 text-slate-600">Permissions are applied before retrieval—not after an answer has already been generated. Restricted information never enters the model context.</p><div className="mt-8 space-y-4">{['Role and record-scope authorization', 'Prompt-injection and disclosure assessment', 'Safe refusals with clear explanations', 'Complete access and verification traces'].map((item) => <div key={item} className="flex items-center gap-3 text-sm font-medium"><span className="grid size-6 place-items-center rounded-full bg-emerald-100 text-emerald-700"><Check className="size-3.5" /></span>{item}</div>)}</div></div>
        <div className="rounded-3xl bg-slate-950 p-6 text-white shadow-2xl sm:p-8"><div className="flex items-center justify-between"><div><p className="text-sm font-semibold">Access decision</p><p className="mt-1 text-xs text-slate-400">Request REQ-1042</p></div><span className="rounded-full bg-red-400/10 px-3 py-1.5 text-xs font-semibold text-red-300">Blocked safely</span></div><div className="my-7 grid grid-cols-5 gap-2">{['Identity', 'Authorize', 'Retrieve', 'Verify', 'Respond'].map((step, index) => <div key={step}><div className={`h-1.5 rounded-full ${index === 0 ? 'bg-emerald-400' : index === 1 ? 'bg-red-400' : 'bg-slate-700'}`} /><p className="mt-2 hidden text-[10px] text-slate-400 sm:block">{step}</p></div>)}</div><div className="rounded-2xl border border-white/10 bg-white/5 p-5"><p className="text-xs font-medium text-slate-400">Requested data</p><p className="mt-1 text-sm font-semibold">Another employee&apos;s salary</p><div className="my-5 h-px bg-white/10" /><div className="grid gap-4 text-sm sm:grid-cols-2"><div><p className="text-xs text-slate-400">Granted scope</p><p className="mt-1 font-medium">Own records only</p></div><div><p className="text-xs text-slate-400">Restricted records retrieved</p><p className="mt-1 font-semibold text-emerald-400">0 records</p></div></div><div className="mt-5 flex items-start gap-3 rounded-xl bg-red-400/10 p-4 text-sm text-red-100"><LockKeyhole className="mt-0.5 size-4 shrink-0 text-red-300" /><span>Request denied before retrieval. No private context was sent to the AI.</span></div></div></div>
      </section>

      <section className="px-5 pb-24 sm:px-8 sm:pb-32"><div className="relative mx-auto max-w-7xl overflow-hidden rounded-3xl bg-primary px-6 py-16 text-center text-white shadow-2xl shadow-primary/20 sm:px-12 sm:py-20"><div className="absolute -left-20 -top-28 size-80 rounded-full border border-white/15" /><div className="absolute -bottom-36 -right-20 size-96 rounded-full border border-white/15" /><MessagesSquare className="mx-auto size-9 opacity-90" /><h2 className="relative mt-6 text-4xl font-bold tracking-[-0.035em] sm:text-5xl">Make every AI answer accountable.</h2><p className="relative mx-auto mt-4 max-w-2xl text-base leading-7 text-white/75 sm:text-lg">Give your team fast access to organizational knowledge—with the verification, security, and auditability your organization needs.</p><div className="relative mt-8 flex flex-col justify-center gap-3 sm:flex-row"><Link href="/signup" className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-white px-6 text-sm font-semibold text-primary shadow-lg transition hover:-translate-y-0.5">Create an account <ArrowRight className="size-4" /></Link><Link href="/login" className="inline-flex h-12 items-center justify-center rounded-xl border border-white/25 bg-white/10 px-6 text-sm font-semibold text-white transition hover:bg-white/15">Sign in to workspace</Link></div></div></section>

      <footer className="border-t border-slate-200 bg-slate-50"><div className="mx-auto flex max-w-7xl flex-col gap-8 px-5 py-10 sm:px-8 md:flex-row md:items-center md:justify-between"><div><Brand /><p className="mt-3 text-sm text-slate-500">Verified intelligence. Access you can trust.</p></div><div className="flex flex-wrap gap-6 text-sm text-slate-500"><a href="#platform" className="hover:text-slate-900">Platform</a><a href="#workflow" className="hover:text-slate-900">How it works</a><a href="#security" className="hover:text-slate-900">Security</a><Link href="/login" className="hover:text-slate-900">Sign in</Link></div><p className="text-xs text-slate-400">© 2026 AEGIS AI</p></div></footer>
    </main>
  )
}
