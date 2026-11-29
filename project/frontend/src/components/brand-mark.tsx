import Image from "next/image"
import { cn } from "@/lib/utils"

export function BrandMark({ className, priority = false }: { className?: string; priority?: boolean }) {
  return <Image src="/aegis-logo-mark-v1.png" alt="AEGIS AI" width={64} height={64} priority={priority} className={cn("object-contain", className)} />
}
