"use client"

import { ArrowDown, ArrowRight, Check, FileSearch, GitBranch, LockKeyhole, RefreshCw, Search, ShieldCheck, SlidersHorizontal, UserRoundCheck, X, Zap } from "lucide-react"

const stageOrder = ["gateway", "supervisor", "claim", "evidence", "verification", "security", "policy", "completed"]

function stageIndex(stage: string) {
  const normalized = stage.toLowerCase()
  if (normalized.includes("draft")) return 0
  if (normalized.includes("claim")) return 2
  if (normalized.includes("evidence")) return 3
  if (normalized.includes("verification") || normalized.includes("fact")) return 4
  if (normalized.includes("security")) return 5
  if (normalized.includes("policy") || normalized.includes("correction")) return 6
  if (normalized.includes("complete")) return 7
  return stageOrder.indexOf(normalized)
}

export function VerificationTopology({ activeStage = "idle" }: { activeStage?: string }) {
  const current = stageIndex(activeStage)
  const specialistActive = current >= 2 && current <= 5
  const complete = current >= 7

  return <div className="overflow-hidden border border-slate-200 bg-white">
    <header className="flex flex-col gap-3 border-b border-slate-200 bg-slate-50 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"><div><h3 className="text-xs font-semibold text-slate-900">Verification execution path</h3><p className="mt-1 text-[9px] text-slate-500">Identity → delegation → parallel analysis → policy-controlled release</p></div><div className="flex flex-wrap gap-3 font-mono text-[8px] uppercase text-slate-500"><Legend tone="bg-emerald-500" label="Complete" /><Legend tone="bg-violet-500" label="Active" /><Legend tone="bg-slate-300" label="Pending" /></div></header>

    <div className="topology-grid relative p-3 sm:p-7">
      <div className="relative z-10 grid gap-4 xl:grid-cols-[0.72fr_32px_0.8fr_32px_2.2fr_32px_0.9fr_32px_0.9fr] xl:items-center">
        <Node step="01 · Intake" title="API gateway" detail="Authenticate identity and enforce role scope" icon={LockKeyhole} state={stateFor(current, 0)} tone="blue" />
        <Connector active={current >= 1} />
        <Node step="02 · Coordinate" title="Supervisor" detail="Delegate work and synchronize shared state" icon={GitBranch} state={stateFor(current, 1)} tone="violet" />
        <Connector active={specialistActive || current > 5} />

        <section className={`border border-dashed p-3 transition ${specialistActive ? "border-violet-400 bg-violet-50/50 shadow-[0_0_0_3px_rgba(124,58,237,0.06)]" : current > 5 ? "border-emerald-300 bg-emerald-50/30" : "border-slate-300 bg-white/80"}`}>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div><p className="font-mono text-[8px] font-bold uppercase tracking-[0.12em] text-slate-500">03 · Parallel specialists</p><p className="mt-1 text-[9px] text-slate-400">Independent analysis lanes</p></div><span className={`px-2 py-1 font-mono text-[7px] font-bold uppercase ${specialistActive ? "bg-violet-100 text-violet-700" : current > 5 ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>{specialistActive ? "Executing" : current > 5 ? "Reported" : "Waiting"}</span></div>
          <div className="grid gap-2 sm:grid-cols-2"><Specialist title="Claim extraction" detail="Parse atomic claims" icon={FileSearch} tone="violet" state={stateFor(current, 2)} /><Specialist title="Evidence retrieval" detail="Search authorized sources" icon={Search} tone="cyan" state={stateFor(current, 3)} /><Specialist title="Fact verification" detail="Compare claims to evidence" icon={Check} tone="emerald" state={stateFor(current, 4)} /><Specialist title="Security assessment" detail="Check injection and disclosure" icon={ShieldCheck} tone="amber" state={stateFor(current, 5)} /></div>
          <div className="mt-3 flex items-center justify-between border border-slate-200 bg-white px-3 py-2"><div className="flex items-center gap-2"><Zap className="size-3 text-violet-600" /><span className="font-mono text-[8px] font-bold uppercase text-slate-600">Shared agent state</span></div><div className="flex gap-1"><StateChip label="Claims" /><StateChip label="Evidence" /><StateChip label="Risk" /></div></div>
        </section>

        <Connector active={current >= 6} />
        <Node step="04 · Decide" title="Policy engine" detail="Apply deterministic release rules" icon={SlidersHorizontal} state={stateFor(current, 6)} tone="slate" dark />
        <Connector active={complete} />

        <section className="space-y-2"><p className="mb-2 font-mono text-[8px] font-bold uppercase tracking-[0.12em] text-slate-500">05 · Route</p><Outcome icon={Check} label="Approve" detail="Release with citations" tone="emerald" active={complete} /><Outcome icon={RefreshCw} label="Correct" detail="Rewrite and re-verify" tone="violet" active={activeStage.includes("correction")} /><Outcome icon={X} label="Block" detail="Safe refusal" tone="red" active={false} /><Outcome icon={UserRoundCheck} label="Human review" detail="Hold for evaluator" tone="amber" active={false} /></section>
      </div>
    </div>

    <footer className="flex flex-col gap-2 border-t border-slate-200 bg-slate-50 px-5 py-3 font-mono text-[8px] uppercase text-slate-400 sm:flex-row sm:justify-between"><span>All specialist results return to supervisor state</span><span>Release requires policy approval</span></footer>
  </div>
}

type ExecutionState = "complete" | "active" | "pending"

function stateFor(current: number, node: number): ExecutionState {
  if (current > node) return "complete"
  if (current === node) return "active"
  return "pending"
}

function Node({ step, title, detail, icon: Icon, state, tone, dark = false }: { step: string; title: string; detail: string; icon: typeof LockKeyhole; state: ExecutionState; tone: string; dark?: boolean }) {
  const stateStyle = state === "active" ? `border-violet-400 ring-1 ring-violet-200 ${glowTone(tone, true)}` : state === "complete" ? "border-emerald-300 shadow-[0_0_18px_rgba(16,185,129,0.16)]" : `border-slate-200 ${glowTone(tone, false)}`
  return <article className={`${stateStyle} ${dark ? "bg-slate-950 text-white" : "bg-white text-slate-900"} relative min-h-36 border p-4 transition duration-300`}><div className="flex items-start justify-between"><span className={`grid size-9 place-items-center border ${nodeTone(tone, dark)}`}><Icon className="size-4" /></span><StateMark state={state} /></div><p className={`mt-4 font-mono text-[7px] font-bold uppercase tracking-[0.12em] ${dark ? "text-slate-500" : "text-slate-400"}`}>{step}</p><h4 className="mt-1 text-xs font-semibold">{title}</h4><p className={`mt-2 text-[9px] leading-4 ${dark ? "text-slate-400" : "text-slate-500"}`}>{detail}</p></article>
}

function Specialist({ title, detail, icon: Icon, tone, state }: { title: string; detail: string; icon: typeof Search; tone: string; state: ExecutionState }) {
  const stateStyle = state === "active" ? `border-violet-400 bg-white ${glowTone(tone, true)}` : state === "complete" ? "border-emerald-300 bg-emerald-50/40 shadow-[0_0_16px_rgba(16,185,129,0.16)]" : `border-slate-200 bg-white ${glowTone(tone, false)}`
  return <div className={`${stateStyle} min-h-24 border p-3 transition duration-300`}><div className="flex items-start justify-between"><span className={`grid size-7 place-items-center ${nodeTone(tone, false)}`}><Icon className="size-3.5" /></span><StateMark state={state} /></div><p className="mt-3 text-[10px] font-semibold text-slate-900">{title}</p><p className="mt-1 text-[8px] text-slate-500">{detail}</p></div>
}

function Connector({ active }: { active: boolean }) {
  return <div className="flex items-center justify-center py-1 xl:py-0"><ArrowDown className={`size-4 xl:hidden ${active ? "text-violet-600" : "text-slate-300"}`} /><div className="relative hidden h-px w-full bg-slate-200 xl:block"><span className={`absolute inset-y-0 left-0 transition-all duration-700 ${active ? "w-full bg-gradient-to-r from-violet-600 to-cyan-500" : "w-0"}`} /><ArrowRight className={`absolute -right-1.5 -top-1.5 size-3 ${active ? "text-cyan-600" : "text-slate-300"}`} /></div></div>
}

function Outcome({ icon: Icon, label, detail, tone, active }: { icon: typeof Check; label: string; detail: string; tone: string; active: boolean }) {
  return <div className={`flex items-center gap-3 border px-3 py-2.5 transition duration-300 ${outcomeTone(tone, active)} ${active ? glowTone(tone, true) : glowTone(tone, false)}`}><span className="grid size-6 place-items-center bg-white/70"><Icon className="size-3" /></span><div><p className="text-[9px] font-semibold">{label}</p><p className="mt-0.5 text-[7px] opacity-65">{detail}</p></div></div>
}

function StateMark({ state }: { state: ExecutionState }) {
  return <span className={`flex items-center gap-1 font-mono text-[7px] font-bold uppercase ${state === "complete" ? "text-emerald-700" : state === "active" ? "text-violet-700" : "text-slate-400"}`}><span className={`size-1.5 rounded-full ${state === "complete" ? "bg-emerald-500" : state === "active" ? "animate-pulse bg-violet-500" : "bg-slate-300"}`} />{state}</span>
}

function StateChip({ label }: { label: string }) {
  return <span className="hidden border border-slate-200 bg-slate-50 px-1.5 py-1 font-mono text-[6px] uppercase text-slate-500 sm:inline">{label}</span>
}

function Legend({ tone, label }: { tone: string; label: string }) {
  return <span className="flex items-center gap-1.5"><span className={`size-1.5 rounded-full ${tone}`} />{label}</span>
}

function nodeTone(tone: string, dark: boolean) {
  if (dark) return "border-white/10 bg-white/10 text-violet-300"
  const tones: Record<string, string> = { blue: "border-blue-200 bg-blue-50 text-blue-700", violet: "border-violet-200 bg-violet-50 text-violet-700", cyan: "border-cyan-200 bg-cyan-50 text-cyan-700", emerald: "border-emerald-200 bg-emerald-50 text-emerald-700", amber: "border-amber-200 bg-amber-50 text-amber-700" }
  return tones[tone] ?? "border-slate-200 bg-slate-50 text-slate-700"
}

function outcomeTone(tone: string, active: boolean) {
  if (!active) return "border-slate-200 bg-white text-slate-500"
  const tones: Record<string, string> = { emerald: "border-emerald-300 bg-emerald-50 text-emerald-800", violet: "border-violet-300 bg-violet-50 text-violet-800", red: "border-red-300 bg-red-50 text-red-800", amber: "border-amber-300 bg-amber-50 text-amber-800" }
  return tones[tone]
}

function glowTone(tone: string, strong: boolean) {
  const soft: Record<string, string> = {
    blue: "shadow-[0_0_14px_rgba(59,130,246,0.10)]",
    violet: "shadow-[0_0_14px_rgba(124,58,237,0.11)]",
    cyan: "shadow-[0_0_14px_rgba(6,182,212,0.11)]",
    emerald: "shadow-[0_0_14px_rgba(16,185,129,0.11)]",
    amber: "shadow-[0_0_14px_rgba(245,158,11,0.11)]",
    slate: "shadow-[0_0_14px_rgba(71,85,105,0.11)]",
    red: "shadow-[0_0_14px_rgba(239,68,68,0.11)]",
  }
  const vivid: Record<string, string> = {
    blue: "shadow-[0_0_24px_rgba(59,130,246,0.30)]",
    violet: "shadow-[0_0_24px_rgba(124,58,237,0.32)]",
    cyan: "shadow-[0_0_24px_rgba(6,182,212,0.30)]",
    emerald: "shadow-[0_0_24px_rgba(16,185,129,0.30)]",
    amber: "shadow-[0_0_24px_rgba(245,158,11,0.30)]",
    slate: "shadow-[0_0_24px_rgba(71,85,105,0.26)]",
    red: "shadow-[0_0_24px_rgba(239,68,68,0.30)]",
  }
  return (strong ? vivid : soft)[tone] ?? soft.violet
}
