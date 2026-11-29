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
  fromColor?: string
  toColor?: string
  className?: string
}

export function AnimatedBeam({
  containerRef,
  fromRef,
  toRef,
  curvature = 0,
  delay = 0,
  reverse = false,
  fromColor = "#7c3aed",
  toColor = "#10b981",
  className = "",
}: AnimatedBeamProps) {
  const [from, setFrom] = useState<Point>({ x: 0, y: 0 })
  const [to, setTo] = useState<Point>({ x: 0, y: 0 })
  const id = useId().replaceAll(":", "")

  const updatePath = useCallback(() => {
    const container = containerRef.current?.getBoundingClientRect()
    const fromNode = fromRef.current?.getBoundingClientRect()
    const toNode = toRef.current?.getBoundingClientRect()
    if (!container || !fromNode || !toNode) return

    const fromCenter = fromNode.left + fromNode.width / 2
    const toCenter = toNode.left + toNode.width / 2
    const travelsRight = toCenter >= fromCenter
    setFrom({ x: (travelsRight ? fromNode.right : fromNode.left) - container.left, y: fromNode.top - container.top + fromNode.height / 2 })
    setTo({ x: (travelsRight ? toNode.left : toNode.right) - container.left, y: toNode.top - container.top + toNode.height / 2 })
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
    <svg className={`pointer-events-none absolute inset-0 size-full overflow-visible transition-opacity duration-200 ${className}`} aria-hidden="true">
      <defs>
        <linearGradient id={id} gradientUnits="userSpaceOnUse" x1={from.x} y1={from.y} x2={to.x} y2={to.y}>
          <stop stopColor={fromColor} />
          <stop offset="0.5" stopColor="#3b82f6" />
          <stop offset="1" stopColor={toColor} />
        </linearGradient>
        <marker id={`${id}arrow`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill={toColor} />
        </marker>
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
        markerEnd={`url(#${id}arrow)`}
      />
    </svg>
  )
}
