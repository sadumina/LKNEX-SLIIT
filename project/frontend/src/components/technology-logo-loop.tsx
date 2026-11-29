import {
  SiFastapi,
  SiGooglegemini,
  SiLanggraph,
  SiNextdotjs,
  SiPydantic,
  SiPython,
  SiReact,
  SiSqlite,
  SiTailwindcss,
  SiTypescript,
} from "react-icons/si"

const technologies = [
  { name: "Next.js", icon: SiNextdotjs, color: "#111827" },
  { name: "React", icon: SiReact, color: "#087ea4" },
  { name: "TypeScript", icon: SiTypescript, color: "#3178c6" },
  { name: "Tailwind CSS", icon: SiTailwindcss, color: "#06b6d4" },
  { name: "FastAPI", icon: SiFastapi, color: "#009688" },
  { name: "Python", icon: SiPython, color: "#3776ab" },
  { name: "LangGraph", icon: SiLanggraph, color: "#111827" },
  { name: "SQLite", icon: SiSqlite, color: "#0f80cc" },
  { name: "Gemini", icon: SiGooglegemini, color: "#6d5ce7" },
  { name: "Pydantic", icon: SiPydantic, color: "#e92063" },
]

function TechnologySet({ hidden = false }: { hidden?: boolean }) {
  return (
    <ul className="technology-loop-list" aria-hidden={hidden || undefined}>
      {technologies.map(({ name, icon: Icon, color }) => (
        <li key={name} className="technology-loop-item" title={name} aria-label={hidden ? undefined : name}>
          <Icon aria-hidden="true" style={{ color }} />
          {!hidden && <span className="sr-only">{name}</span>}
        </li>
      ))}
    </ul>
  )
}

export function TechnologyLogoLoop() {
  return (
    <section className="border-y border-slate-200 bg-white/90 py-5" aria-label="Technologies powering AEGIS">
      <div className="technology-loop" role="region" aria-label="AEGIS technology stack">
        <div className="technology-loop-track">
          <TechnologySet />
          <TechnologySet hidden />
          <TechnologySet hidden />
          <TechnologySet hidden />
        </div>
      </div>
    </section>
  )
}
