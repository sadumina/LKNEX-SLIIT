"use client"

import { useEffect, useRef } from "react"
import { Mesh, Program, Renderer, Triangle } from "ogl"
import { cn } from "@/lib/utils"

const vertex = `
  attribute vec2 uv;
  attribute vec2 position;
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position, 0.0, 1.0);
  }
`

const fragment = `
  precision highp float;
  uniform float uTime;
  uniform float uOpacity;
  uniform vec2 uMouse;
  uniform vec2 uResolution;
  varying vec2 vUv;

  void main() {
    vec2 uv = vUv;
    float aspect = uResolution.x / max(uResolution.y, 1.0);
    vec2 point = uv;
    point.x *= aspect;
    vec2 mouse = uMouse;
    mouse.x *= aspect;

    vec2 delta = point - mouse;
    float distanceToMouse = length(delta);
    float influence = 1.0 - smoothstep(0.0, 0.72, distanceToMouse);
    float wave = sin(distanceToMouse * 34.0 - uTime * 1.35) * influence;
    vec2 direction = distanceToMouse > 0.001 ? delta / distanceToMouse : vec2(0.0);
    uv += direction * wave * 0.012;

    vec2 cells = vec2(19.0, 13.0);
    vec2 grid = abs(fract(uv * cells) - 0.5);
    float line = 1.0 - smoothstep(0.455, 0.5, max(grid.x, grid.y));
    float node = 1.0 - smoothstep(0.055, 0.13, length(grid));
    float pattern = max(line * 0.26, node);

    float edge = smoothstep(0.0, 0.16, uv.x) * smoothstep(0.0, 0.16, 1.0 - uv.x);
    edge *= smoothstep(0.0, 0.12, uv.y) * smoothstep(0.0, 0.12, 1.0 - uv.y);
    vec3 color = mix(vec3(0.49, 0.23, 0.93), vec3(0.23, 0.51, 0.96), uv.y);
    gl_FragColor = vec4(color, pattern * edge * uOpacity);
  }
`

export function RippleGrid({ className }: { className?: string }) {
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    const smallScreen = window.matchMedia("(max-width: 640px)").matches
    const renderer = new Renderer({
      alpha: true,
      antialias: false,
      depth: false,
      dpr: Math.min(window.devicePixelRatio, smallScreen ? 1 : 1.5),
    })
    const gl = renderer.gl
    gl.canvas.className = "size-full"
    container.appendChild(gl.canvas)

    const program = new Program(gl, {
      vertex,
      fragment,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        uTime: { value: 0 },
        uOpacity: { value: 0.34 },
        uMouse: { value: [0.58, 0.48] },
        uResolution: { value: [1, 1] },
      },
    })
    const mesh = new Mesh(gl, { geometry: new Triangle(gl), program })

    const resize = () => {
      const rect = container.getBoundingClientRect()
      renderer.setSize(Math.max(rect.width, 1), Math.max(rect.height, 1))
      program.uniforms.uResolution.value = [rect.width, rect.height]
    }
    const observer = new ResizeObserver(resize)
    observer.observe(container)
    resize()

    const move = (event: PointerEvent) => {
      if (smallScreen) return
      const rect = container.getBoundingClientRect()
      program.uniforms.uMouse.value = [
        (event.clientX - rect.left) / rect.width,
        1 - (event.clientY - rect.top) / rect.height,
      ]
    }
    container.addEventListener("pointermove", move)

    let frame = 0
    const start = performance.now()
    const render = (now: number) => {
      program.uniforms.uTime.value = (now - start) / 1000
      renderer.render({ scene: mesh })
      if (!reducedMotion) frame = requestAnimationFrame(render)
    }
    frame = requestAnimationFrame(render)

    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      container.removeEventListener("pointermove", move)
      container.removeChild(gl.canvas)
      gl.getExtension("WEBGL_lose_context")?.loseContext()
    }
  }, [])

  return <div ref={containerRef} className={cn("pointer-events-auto absolute inset-0 overflow-hidden", className)} aria-hidden="true" />
}
