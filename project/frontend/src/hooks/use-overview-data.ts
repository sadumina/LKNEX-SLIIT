"use client"

import { useEffect, useState } from "react"
import { useAuth } from "@/components/auth-provider"
import { api, Run } from "@/lib/api"
import { DEMO_OVERVIEW_RUNS } from "@/data/demo/overview-runs"

/**
 * Determines whether the current role has real overview activity.
 * HR activity is represented by actual review cases; other roles use their
 * role-scoped verification run history. Demo mode is never enabled on API errors.
 */
export function useOverviewData() {
  const { account } = useAuth()
  const [runs, setRuns] = useState<Run[]>([])
  const [hasHrReviews, setHasHrReviews] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  useEffect(() => {
    let cancelled = false

    async function load() {
      if (!account) {
        if (!cancelled) setLoading(false)
        return
      }
      try {
        if (account?.role === "hr" || account?.role === "hr_reviewer") {
          const [pending, resolved] = await Promise.all([
            api<unknown[]>("/api/reviews?status=pending"),
            api<unknown[]>("/api/reviews?status=resolved"),
          ])
          if (!cancelled) {
            setHasHrReviews(pending.length + resolved.length > 0)
            setError(false)
          }
        } else {
          const result = await api<Run[]>("/api/runs?limit=100")
          if (!cancelled) {
            setRuns(result)
            setError(false)
          }
        }
      } catch {
        if (!cancelled) setError(true)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void load()
    const timer = window.setInterval(() => void load(), 5_000)

    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [account])

  const hasRealActivity = account?.role === "hr" || account?.role === "hr_reviewer" ? hasHrReviews : runs.length > 0
  const isDemoMode = !loading && !error && !hasRealActivity

  return {
    runs,
    displayRuns: isDemoMode ? DEMO_OVERVIEW_RUNS : runs,
    loading,
    error,
    isDemoMode,
  }
}
