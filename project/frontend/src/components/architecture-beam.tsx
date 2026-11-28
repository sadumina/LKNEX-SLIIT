"use client"

import { forwardRef, useRef } from "react"
import { BadgeCheck, FileCheck2, GitBranch, LockKeyhole, Search, ShieldCheck } from "lucide-react"
import { AnimatedBeam } from "@/components/ui/animated-beam"
import { cn } from "@/lib/utils"

const ArchitectureNode = forwardRef<HTMLDivElement, {
  icon: React.ElementType
  title: string
  detail: string
  className?: string
  iconClassName?: string
}>(({ icon: Icon, title, detail, className, iconClassName }, ref) => (
  <div ref={ref} className={cn("relative z-10 flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm", className)}>
    <span className={cn("grid size-10 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary", iconClassName)}><Icon className="size-5" /></span>
    <div className="min-w-0"><p className="text-sm font-semibold text-slate-900">{title}</p><p className="mt-0.5 text-xs leading-5 text-slate-500">{detail}</p></div>
    <span className="ml-auto size-2 shrink-0 rounded-full bg-emerald-500 shadow-[0_0_0_4px_rgb(16_185_129/0.1)]" />
  </div>
))
ArchitectureNode.displayName = "ArchitectureNode"

export function ArchitectureBeam() {
  const containerRef = useRef<HTMLDivElement>(null)
  const supervisorRef = useRef<HTMLDivElement>(null)
  const claimRef = useRef<HTMLDivElement>(null)
  const evidenceRef = useRef<HTMLDivElement>(null)
  const factRef = useRef<HTMLDivElement>(null)
  const securityRef = useRef<HTMLDivElement>(null)
  const policyRef = useRef<HTMLDivElement>(null)

  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-4 shadow-xl shadow-slate-900/5 sm:p-8">
      <div ref={containerRef} className="relative grid min-h-[360px] items-center gap-10 overflow-hidden rounded-2xl bg-slate-50/80 p-5 sm:p-8 lg:grid-cols-[0.8fr_2fr_0.8fr] lg:gap-20">
        <ArchitectureNode ref={supervisorRef} icon={GitBranch} title="Supervisor" detail="Delegates tasks and manages shared state" className="border-primary/25 bg-violet-50/90" iconClassName="bg-primary text-white" />

        <div className="relative z-10 grid gap-4 sm:grid-cols-2">
          <ArchitectureNode ref={claimRef} icon={FileCheck2} title="Claim extraction" detail="Atomic claim parsing" iconClassName="bg-violet-50 text-violet-700" />
          <ArchitectureNode ref={evidenceRef} icon={Search} title="Evidence retrieval" detail="Authorized hybrid search" iconClassName="bg-blue-50 text-blue-700" />
          <ArchitectureNode ref={factRef} icon={BadgeCheck} title="Fact verification" detail="Claim-to-evidence checks" iconClassName="bg-emerald-50 text-emerald-700" />
          <ArchitectureNode ref={securityRef} icon={ShieldCheck} title="Security & risk" detail="Injection and exposure checks" iconClassName="bg-amber-50 text-amber-700" />
        </div>

        <ArchitectureNode ref={policyRef} icon={LockKeyhole} title="Policy engine" detail="Approve, correct, block, or review" className="border-slate-700 bg-slate-950 text-white [&_p:first-child]:text-white [&_p:last-child]:text-slate-400" iconClassName="bg-white/10 text-white" />

        <AnimatedBeam containerRef={containerRef} fromRef={supervisorRef} toRef={claimRef} curvature={-12} />
        <AnimatedBeam containerRef={containerRef} fromRef={supervisorRef} toRef={evidenceRef} curvature={-4} delay={0.18} />
        <AnimatedBeam containerRef={containerRef} fromRef={supervisorRef} toRef={factRef} curvature={4} delay={0.36} />
        <AnimatedBeam containerRef={containerRef} fromRef={supervisorRef} toRef={securityRef} curvature={12} delay={0.54} />
        <AnimatedBeam containerRef={containerRef} fromRef={claimRef} toRef={policyRef} curvature={12} delay={0.7} />
        <AnimatedBeam containerRef={containerRef} fromRef={evidenceRef} toRef={policyRef} curvature={4} delay={0.88} />
        <AnimatedBeam containerRef={containerRef} fromRef={factRef} toRef={policyRef} curvature={-4} delay={1.06} />
        <AnimatedBeam containerRef={containerRef} fromRef={securityRef} toRef={policyRef} curvature={-12} delay={1.24} />
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-center gap-2 text-xs font-medium">
        <span className="rounded-full bg-emerald-50 px-3 py-1.5 text-emerald-700">Approve</span>
        <span className="rounded-full bg-violet-50 px-3 py-1.5 text-violet-700">Correct & re-verify</span>
        <span className="rounded-full bg-red-50 px-3 py-1.5 text-red-700">Block</span>
        <span className="rounded-full bg-amber-50 px-3 py-1.5 text-amber-700">Human review</span>
      </div>
    </div>
  )
}
