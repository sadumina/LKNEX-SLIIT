"use client"

import { useEffect, useMemo, useState } from "react"
import { Joyride, STATUS, type EventData, type Step } from "react-joyride"
import { Role } from "@/lib/api"

const roleStep: Record<Role, Step> = {
  user: { target: '[data-tour="nav-chat"]', title: "Verified chatbot", content: "Ask questions here. Every answer passes evidence, fact, security, and policy checks before release.", placement: "right" },
  hr: { target: '[data-tour="nav-reviews"]', title: "Human review queue", content: "Inspect responses held by policy controls, then approve, correct, or block them with an auditable decision.", placement: "right" },
  hr_reviewer: { target: '[data-tour="nav-documents"]', title: "Document review", content: "Claim pending document versions, compare their changes, and make an auditable activation decision.", placement: "right" },
  systems_engineer: { target: '[data-tour="nav-orchestration"]', title: "Agent orchestration", content: "Monitor supervisor handoffs, specialist agents, shared state, and live execution progress.", placement: "right" },
  admin: { target: '[data-tour="nav-admin"]', title: "Administration overview", content: "Review fleet-wide health, security risk, policy outcomes, latency, and reviewer workload.", placement: "right" },
}

export function RoleTour({ role }: { role: Role }) {
  const [run, setRun] = useState(false)
  const storageKey = `aegis_tour_completed_${role}`
  const steps = useMemo<Step[]>(() => [
    { target: '[data-tour="workspace-identity"]', title: "Your secure workspace", content: "Your role determines which tools, records, and operational views are available throughout AEGIS.", placement: "right" },
    { target: '[data-tour="nav-overview"]', title: "Workspace overview", content: "Start here to understand verification activity, decisions, risk, latency, and recent requests.", placement: "right" },
    roleStep[role],
    { target: '[data-tour="nav-activity"]', title: "Trace your activity", content: "Review your persisted requests and policy outcomes. Technical roles can open complete execution traces.", placement: "right" },
    { target: '[data-tour="system-status"]', title: "Security posture", content: "These indicators confirm authentication, default-deny policy, and the agent network are operational.", placement: "right" },
    { target: '[data-tour="profile-menu"]', title: "Profile and navigation", content: "Use your profile to return home, restart this tour, or securely sign out.", placement: "bottom-end" },
  ], [role])

  useEffect(() => {
    const start = window.setTimeout(() => {
      if (window.localStorage.getItem(storageKey) !== "true") setRun(true)
    }, 700)
    const restart = () => {
      window.localStorage.removeItem(storageKey)
      setRun(false)
      window.setTimeout(() => setRun(true), 50)
    }
    window.addEventListener("aegis:restart-tour", restart)
    return () => {
      window.clearTimeout(start)
      window.removeEventListener("aegis:restart-tour", restart)
    }
  }, [storageKey])

  function handleEvent(data: EventData) {
    if (data.status === STATUS.FINISHED || data.status === STATUS.SKIPPED) {
      window.localStorage.setItem(storageKey, "true")
      setRun(false)
    }
  }

  return <Joyride
    run={run}
    steps={steps}
    continuous
    scrollToFirstStep
    onEvent={handleEvent}
    locale={{ back: "Back", close: "Close", last: "Finish", next: "Next", nextWithProgress: "Next · {current}/{total}", skip: "Skip tour" }}
    options={{
      buttons: ["back", "skip", "primary"],
      primaryColor: "#7c3aed",
      backgroundColor: "#07101f",
      arrowColor: "#07101f",
      overlayColor: "rgba(2, 6, 23, 0.72)",
      textColor: "#e2e8f0",
      showProgress: true,
      spotlightPadding: 6,
      spotlightRadius: 4,
      scrollDuration: typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 300,
      zIndex: 10000,
    }}
  />
}
