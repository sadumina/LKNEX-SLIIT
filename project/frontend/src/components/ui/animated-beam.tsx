"use client"

import { RefObject, useCallback, useEffect, useId, useState } from "react"

type Point = { x: number; y: number }

type AnimatedBeamProps = {
  containerRef: RefObject<HTMLElement | null>
  fromRef: RefObject<HTMLElement | null>
  toRef: RefObject<HTMLElement | null>
  curvature?: number
  delay?: number
  reverse?: boolean
}

export function AnimatedBeam({
  containerRef,
  fromRef,
  toRef,
  curvature = 0,
  delay = 0,
  reverse = false,
}: AnimatedBeamProps) {
  const [from, setFrom] = useState<Point>({ x: 0, y: 0 })
  const [to, setTo] = useState<Point>({ x: 0, y: 0 })
  const id = useId().replaceAll(":", "")

  const updatePath = useCallback(() => {
    const container = containerRef.current?.getBoundingClientRect()
    const fromNode = fromRef.current?.getBoundingClientRect()
    const toNode = toRef.current?.getBoundingClientRect()
    if (!container || !fromNode || !toNode) return

    setFrom({
      x: fromNode.left - container.left + fromNode.width / 2,
      y: fromNode.top - container.top + fromNode.height / 2,
    })
    setTo({
      x: toNode.left - container.left + toNode.width / 2,
      y: toNode.top - container.top + toNode.height / 2,
    })
  }, [containerRef, fromRef, toRef])

  useEffect(() => {
    updatePath()
    const observer = new ResizeObserver(updatePath)
    const nodes = [containerRef.current, fromRef.current, toRef.current]
    nodes.forEach((node) => node && observer.observe(node))
    window.addEventListener("resize", updatePath)
    return () => {
      observer.disconnect()
      window.removeEventListener("resize", updatePath)
    }
  }, [containerRef, fromRef, toRef, updatePath])

  const controlX = (from.x + to.x) / 2
  const path = `M ${from.x},${from.y} C ${controlX},${from.y + curvature} ${controlX},${to.y + curvature} ${to.x},${to.y}`

  return (
    <svg className="pointer-events-none absolute inset-0 size-full overflow-visible" aria-hidden="true">
      <defs>
        <linearGradient id={id} gradientUnits="userSpaceOnUse" x1={from.x} y1={from.y} x2={to.x} y2={to.y}>
          <stop stopColor="#7c3aed" />
          <stop offset="0.5" stopColor="#3b82f6" />
          <stop offset="1" stopColor="#10b981" />
        </linearGradient>
      </defs>
      <path d={path} fill="none" stroke="rgb(203 213 225 / 0.65)" strokeWidth="1.5" />
      <path
        d={path}
        fill="none"
        stroke={`url(#${id})`}
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray="7 18"
        className={reverse ? "animated-beam animated-beam-reverse" : "animated-beam"}
        style={{ animationDelay: `${delay}s` }}
      />
    </svg>
  )
}
