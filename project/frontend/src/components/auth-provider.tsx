"use client"
import { createContext, useContext, useEffect, useState } from "react"
import { usePathname, useRouter } from "next/navigation"
import { Account, api } from "@/lib/api"

type Value = { account: Account | null; loading: boolean; setSession: (token: string, account: Account) => void; logout: () => Promise<void> }
const AuthContext = createContext<Value | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [account, setAccount] = useState<Account | null>(null); const [loading, setLoading] = useState(true)
  const router = useRouter(); const pathname = usePathname()
  useEffect(() => { const token = sessionStorage.getItem("aegis_token"); if (!token) { queueMicrotask(() => setLoading(false)); return }; api<Account>("/api/auth/me").then(setAccount).catch(() => sessionStorage.removeItem("aegis_token")).finally(() => setLoading(false)) }, [])
  useEffect(() => {
    const handleUnauthorized = () => {
      setAccount(null)
      setLoading(false)
      router.replace("/login?reason=session-expired")
    }
    window.addEventListener("aegis:unauthorized", handleUnauthorized)
    return () => window.removeEventListener("aegis:unauthorized", handleUnauthorized)
  }, [router])
  useEffect(() => { if (!loading && !account && !["/", "/login", "/signup"].includes(pathname)) router.replace("/login") }, [account, loading, pathname, router])
  const setSession = (token: string, user: Account) => { sessionStorage.setItem("aegis_token", token); setAccount(user) }
  const logout = async () => { try { await api<void>("/api/auth/logout", { method: "POST" }) } catch {}; sessionStorage.removeItem("aegis_token"); setAccount(null); router.replace("/login") }
  return <AuthContext.Provider value={{ account, loading, setSession, logout }}>{children}</AuthContext.Provider>
}
export function useAuth() { const value = useContext(AuthContext); if (!value) throw new Error("Missing AuthProvider"); return value }
