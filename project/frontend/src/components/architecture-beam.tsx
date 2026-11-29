"use client"

import { forwardRef, useRef, useState } from "react"
import {
  BadgeCheck, Ban, Check, Database, FileCheck2, GitBranch, LockKeyhole,
  RefreshCw, Search, ShieldCheck, UserRoundCheck, Waypoints,
} from "lucide-react"
import { AnimatedBeam } from "@/components/ui/animated-beam"
import { cn } from "@/lib/utils"

type NodeProps = {
  icon: React.ElementType
  eyebrow?: string
  title: string
  detail: string
  className?: string
  iconClassName?: string
  status?: boolean
  compact?: boolean
  onMouseEnter?: () => void
  onMouseLeave?: () => void
}

const ArchitectureNode = forwardRef<HTMLDivElement, NodeProps>(({ icon: Icon, eyebrow, title, detail, className, iconClassName, status = true, compact = false, onMouseEnter, onMouseLeave }, ref) => (
  <div ref={ref} onMouseEnter={onMouseEnter} onMouseLeave={onMouseLeave} className={cn("relative z-10 border border-slate-200 bg-white p-4 shadow-[0_10px_28px_-20px_rgba(15,23,42,0.35)] transition duration-200", compact ? "rounded-xl" : "rounded-2xl", className)}>
    {compact ? (
      <><div className="flex items-center justify-between"><span className={cn("grid size-9 shrink-0 place-items-center rounded-lg bg-violet-50 text-violet-700", iconClassName)}><Icon className="size-[17px]" /></span>{eyebrow && <p className="ml-2 text-[8px] font-bold uppercase tracking-[0.1em] text-slate-400">{eyebrow}</p>}{status && <span className="ml-auto size-2 shrink-0 rounded-full bg-emerald-500 shadow-[0_0_0_4px_rgb(16_185_129/0.1)]" />}</div><p className="mt-3 text-[13px] font-semibold leading-4 text-slate-900">{title}</p><p className="mt-1.5 text-[10px] leading-4 text-slate-500">{detail}</p></>
    ) : (
      <div className="flex items-start gap-3"><span className={cn("grid size-10 shrink-0 place-items-center rounded-xl bg-violet-50 text-violet-700", iconClassName)}><Icon className="size-[18px]" /></span><div className="min-w-0 flex-1">{eyebrow && <p className="text-[9px] font-bold uppercase tracking-[0.12em] text-slate-400">{eyebrow}</p>}<p className="mt-0.5 text-sm font-semibold text-slate-900">{title}</p><p className="mt-1 text-[11px] leading-4 text-slate-500">{detail}</p></div>{status && <span className="mt-1 size-2 shrink-0 rounded-full bg-emerald-500 shadow-[0_0_0_4px_rgb(16_185_129/0.1)]" />}</div>
    )}
  </div>
))
ArchitectureNode.displayName = "ArchitectureNode"

const OutcomeNode = forwardRef<HTMLDivElement, { icon: React.ElementType; label: string; detail: string; tone: string }>(({ icon: Icon, label, detail, tone }, ref) => (
  <div ref={ref} className={cn("relative z-10 flex items-center gap-3 rounded-xl border px-3 py-2.5", `architecture-outcome-${tone}`)}>
    <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-white/70"><Icon className="size-3.5" /></span><div><p className="text-xs font-semibold">{label}</p><p className="mt-0.5 text-[9px] opacity-70">{detail}</p></div>
  </div>
))
OutcomeNode.displayName = "OutcomeNode"

export function ArchitectureBeam() {
  const [focusedAgent, setFocusedAgent] = useState<"claim" | "evidence" | "fact" | "security" | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const gatewayRef = useRef<HTMLDivElement>(null)
  const supervisorRef = useRef<HTMLDivElement>(null)
  const claimRef = useRef<HTMLDivElement>(null)
  const evidenceRef = useRef<HTMLDivElement>(null)
  const factRef = useRef<HTMLDivElement>(null)
  const securityRef = useRef<HTMLDivElement>(null)
  const policyRef = useRef<HTMLDivElement>(null)
  const approveRef = useRef<HTMLDivElement>(null)
  const correctRef = useRef<HTMLDivElement>(null)
  const blockRef = useRef<HTMLDivElement>(null)
  const reviewRef = useRef<HTMLDivElement>(null)
  const beamClass = (...agents: Array<typeof focusedAgent>) => focusedAgent && !agents.includes(focusedAgent) ? "opacity-15" : "opacity-100"

  return (
    <div className="overflow-hidden bg-transparent">
      <div className="flex flex-col gap-4 px-1 pb-5 sm:flex-row sm:items-center sm:justify-between">
        <div><p className="text-sm font-semibold text-slate-900">Verification workflow</p><p className="mt-1 text-xs text-slate-500">Authenticated request to traceable policy outcome</p></div>
        <div className="flex flex-wrap items-center gap-3 text-[10px] font-medium text-slate-500"><span className="flex items-center gap-1.5"><span className="size-2 rounded-full bg-emerald-500" />5 agents online</span><span className="h-3 w-px bg-slate-200" /><span>Shared state · LangGraph</span></div>
      </div>

      <div ref={containerRef} className="architecture-canvas relative hidden gap-8 overflow-hidden px-1 py-8 sm:px-3 lg:grid lg:min-h-[520px] lg:grid-cols-[minmax(0,0.7fr)_minmax(0,0.78fr)_minmax(0,2.15fr)_minmax(0,0.78fr)_minmax(0,0.95fr)] lg:items-center lg:gap-7 xl:gap-10">
        <span className="absolute left-[13%] top-[48%] z-20 hidden -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border border-slate-200 bg-slate-50/95 px-2 py-1 text-[8px] font-bold text-slate-500 xl:block">Authenticated request</span>
        <span className="absolute left-[28%] top-[42%] z-20 hidden -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border border-slate-200 bg-slate-50/95 px-2 py-1 text-[8px] font-bold text-slate-500 xl:block">Task delegation</span>
        <span className="absolute left-[72%] top-[43%] z-20 hidden -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border border-slate-200 bg-slate-50/95 px-2 py-1 text-[8px] font-bold text-slate-500 xl:block">Agent reports</span>
        <span className="absolute left-[86%] top-[45%] z-20 hidden -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border border-slate-200 bg-slate-50/95 px-2 py-1 text-[8px] font-bold text-slate-500 xl:block">Policy decision</span>
        <div className="relative z-10 lg:col-start-1 lg:row-start-1">
          <p className="architecture-stage-label">01 · Intake</p>
          <ArchitectureNode ref={gatewayRef} icon={LockKeyhole} title="API gateway" detail="Authenticate identity and enforce role access" className="border-blue-100 bg-blue-50/70" iconClassName="bg-blue-100 text-blue-700" compact />
        </div>

        <div className="relative z-10 lg:col-start-2 lg:row-start-1">
          <p className="architecture-stage-label">02 · Coordinate</p>
          <ArchitectureNode ref={supervisorRef} icon={GitBranch} title="Supervisor" detail="Delegate tasks, manage retries and shared state" className="border-violet-200 bg-violet-50/90" iconClassName="bg-violet-600 text-white" compact />
        </div>

        <div className="relative z-10 rounded-2xl border border-dashed border-violet-200 bg-white/55 p-3 sm:p-4 lg:col-start-3 lg:row-start-1">
          <div className="mb-3 flex items-center justify-between"><p className="architecture-stage-label mb-0">03 · Specialist agents</p><span className="rounded-full bg-violet-100 px-2.5 py-1 text-[9px] font-semibold text-violet-700">Shared state</span></div>
          <div className="grid gap-3 sm:grid-cols-3">
            <ArchitectureNode ref={claimRef} icon={FileCheck2} eyebrow="Agent 01" title="Claim extraction" detail="Parse response into atomic claims" className={cn("border-violet-100 bg-violet-50/65", focusedAgent === "claim" && "-translate-y-1 ring-2 ring-violet-200")} iconClassName="bg-violet-100 text-violet-700" compact onMouseEnter={() => setFocusedAgent("claim")} onMouseLeave={() => setFocusedAgent(null)} />
            <ArchitectureNode ref={evidenceRef} icon={Search} eyebrow="Agent 02" title="Evidence retrieval" detail="Search only authorized sources" className={cn("border-blue-100 bg-blue-50/65", focusedAgent === "evidence" && "-translate-y-1 ring-2 ring-blue-200")} iconClassName="bg-blue-100 text-blue-700" compact onMouseEnter={() => setFocusedAgent("evidence")} onMouseLeave={() => setFocusedAgent(null)} />
            <ArchitectureNode ref={factRef} icon={BadgeCheck} eyebrow="Agent 03" title="Fact verification" detail="Compare every claim with evidence" className={cn("border-emerald-100 bg-emerald-50/65", focusedAgent === "fact" && "-translate-y-1 ring-2 ring-emerald-200")} iconClassName="bg-emerald-100 text-emerald-700" compact onMouseEnter={() => setFocusedAgent("fact")} onMouseLeave={() => setFocusedAgent(null)} />
            <ArchitectureNode ref={securityRef} icon={ShieldCheck} eyebrow="Parallel agent · 04" title="Security assessment" detail="Checks injection, disclosure and unsafe-output risk alongside the verification lane" className={cn("border-amber-100 bg-amber-50/65 sm:col-span-3", focusedAgent === "security" && "-translate-y-1 ring-2 ring-amber-200")} iconClassName="bg-amber-100 text-amber-700" onMouseEnter={() => setFocusedAgent("security")} onMouseLeave={() => setFocusedAgent(null)} />
          </div>
          <div className="mt-3 rounded-xl border border-violet-100 bg-violet-50/70 px-3 py-2.5">
            <div className="flex items-center gap-2 text-[9px] font-bold uppercase tracking-[0.1em] text-violet-700"><Database className="size-3.5" />Shared agent state</div>
            <div className="mt-2 flex flex-wrap gap-1.5">{['Claims', 'Evidence', 'Verdicts', 'Risk', 'Retries'].map((item) => <span key={item} className="rounded-md bg-white px-2 py-1 text-[8px] font-medium text-slate-500 ring-1 ring-violet-100">{item}</span>)}</div>
          </div>
        </div>

        <div className="relative z-10 lg:col-start-4 lg:row-start-1">
          <p className="architecture-stage-label">04 · Decide</p>
          <ArchitectureNode ref={policyRef} icon={Waypoints} title="Policy engine" detail="Rules combine factual confidence and security risk" className="border-indigo-900 bg-gradient-to-br from-slate-950 to-indigo-950 [&_p]:text-white [&_p:last-child]:text-slate-300" iconClassName="bg-violet-500/20 text-violet-200" status={false} compact />
        </div>

        <div className="relative z-10 space-y-2.5 lg:col-start-5 lg:row-start-1">
          <p className="architecture-stage-label">05 · Route</p>
          <OutcomeNode ref={approveRef} icon={Check} label="Approve" detail="Release with citations" tone="approve" />
          <OutcomeNode ref={correctRef} icon={RefreshCw} label="Correct" detail="Rewrite and re-verify" tone="correct" />
          <OutcomeNode ref={blockRef} icon={Ban} label="Block" detail="Safe refusal" tone="block" />
          <OutcomeNode ref={reviewRef} icon={UserRoundCheck} label="Human review" detail="Hold for an evaluator" tone="review" />
        </div>

        <div className="contents">
          <AnimatedBeam containerRef={containerRef} fromRef={gatewayRef} toRef={supervisorRef} className={focusedAgent ? "opacity-15" : "opacity-100"} />
          <AnimatedBeam containerRef={containerRef} fromRef={supervisorRef} toRef={claimRef} curvature={-12} delay={0.12} className={beamClass("claim")} />
          <AnimatedBeam containerRef={containerRef} fromRef={claimRef} toRef={evidenceRef} delay={0.28} className={beamClass("claim", "evidence")} />
          <AnimatedBeam containerRef={containerRef} fromRef={evidenceRef} toRef={factRef} delay={0.44} className={beamClass("evidence", "fact")} />
          <AnimatedBeam containerRef={containerRef} fromRef={supervisorRef} toRef={securityRef} curvature={18} delay={0.36} className={beamClass("security")} />
          <AnimatedBeam containerRef={containerRef} fromRef={factRef} toRef={policyRef} curvature={-8} delay={0.62} className={beamClass("fact")} />
          <AnimatedBeam containerRef={containerRef} fromRef={securityRef} toRef={policyRef} curvature={10} delay={0.76} className={beamClass("security")} />
          <AnimatedBeam containerRef={containerRef} fromRef={policyRef} toRef={approveRef} curvature={-18} delay={0.9} fromColor="#475569" toColor="#10b981" />
          <AnimatedBeam containerRef={containerRef} fromRef={policyRef} toRef={correctRef} curvature={-6} delay={1.02} fromColor="#475569" toColor="#7c3aed" />
          <AnimatedBeam containerRef={containerRef} fromRef={policyRef} toRef={blockRef} curvature={6} delay={1.14} fromColor="#475569" toColor="#ef4444" />
          <AnimatedBeam containerRef={containerRef} fromRef={policyRef} toRef={reviewRef} curvature={18} delay={1.26} fromColor="#475569" toColor="#d97706" />
        </div>
      </div>

      <ol className="relative space-y-3 py-4 lg:hidden">
        <span className="absolute bottom-10 left-[1.15rem] top-10 w-px bg-gradient-to-b from-blue-200 via-violet-200 to-emerald-200" aria-hidden="true" />
        {[
          { icon: LockKeyhole, title: "Authenticate request", detail: "Identity and role access are checked", tone: "bg-blue-100 text-blue-700" },
          { icon: GitBranch, title: "Supervisor coordinates", detail: "Tasks and shared state are delegated", tone: "bg-violet-100 text-violet-700" },
          { icon: FileCheck2, title: "Extract claims", detail: "The response is separated into atomic claims", tone: "bg-violet-100 text-violet-700" },
          { icon: Search, title: "Retrieve evidence", detail: "Only authorized sources are searched", tone: "bg-blue-100 text-blue-700" },
          { icon: BadgeCheck, title: "Verify and assess security", detail: "Factual and security checks are completed", tone: "bg-emerald-100 text-emerald-700" },
          { icon: Waypoints, title: "Apply policy", detail: "Deterministic rules select the safe outcome", tone: "bg-slate-900 text-white" },
          { icon: Check, title: "Release or review", detail: "Approve, correct, block or hold for review", tone: "bg-amber-100 text-amber-700" },
        ].map(({ icon: Icon, title, detail, tone }, index) => <li key={title} className="relative flex gap-4 pl-0"><span className={cn("relative z-10 grid size-9 shrink-0 place-items-center rounded-xl", tone)}><Icon className="size-4" /></span><div className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-3"><p className="text-[9px] font-bold uppercase tracking-[0.1em] text-slate-400">Step {index + 1}</p><p className="mt-1 text-sm font-semibold text-slate-900">{title}</p><p className="mt-1 text-xs text-slate-500">{detail}</p></div></li>)}
      </ol>

      <div className="flex flex-col gap-2 px-1 pt-4 text-[10px] text-slate-500 sm:flex-row sm:items-center sm:justify-between"><span className="flex items-center gap-2"><RefreshCw className="size-3.5 text-violet-600" />Corrections return to fact verification before release.</span><span>Agent failures and uncertain decisions are routed safely to human review.</span></div>
    </div>
  )
}
