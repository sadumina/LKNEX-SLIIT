# AEGIS AI Repository Guide

This file is the shared instruction source for coding agents working anywhere in this repository. It applies to both `project/backend` and `project/frontend`.

## Project overview

AEGIS AI (AI Evidence Guard for Integrity and Security) is a role-aware, multi-agent verification and security platform. It evaluates an AI-generated draft before it is released to a user. The platform extracts factual claims, retrieves only authorized evidence, verifies every claim, assesses security risk, and applies deterministic policy rules to approve, correct, block, or hold the response for human review.

The product includes:

- A public product site and authentication experience.
- Employee, HR reviewer, systems engineer, and administrator workspaces.
- A verified employee chatbot with claim and citation traces.
- Human-review queues for responses that cannot be released automatically.
- Administrative dashboards for verification runs, orchestration, audit events, and system health.

## Non-negotiable system invariants

Every change must preserve these rules:

1. Default deny: a request is denied unless an explicit role and resource rule permits it.
2. Authorization happens before retrieval. Unauthorized records must never enter retrieval results, prompts, model context, logs, or frontend responses.
3. Frontend role checks improve navigation only; backend authorization remains authoritative.
4. An answer is not released unless verification, security assessment, and policy checks permit it.
5. A corrected answer must return through verification before release.
6. High-risk security findings are blocked. Uncertain, incomplete, or failed checks are routed to human review.
7. Every decision must remain traceable through structured state, citations, policy reasons, and audit events.
8. The Policy Decision Engine is deterministic backend code, not an LLM agent.
9. Never expose `.env` values, API keys, signup codes, bearer tokens, passwords, private HR data, or restricted evidence.
10. Demo data must be visibly identified as demo or synthetic and must not silently enter production paths.

## End-to-end architecture

The intended request flow is:

```text
User request
  -> authentication and role authorization
  -> draft generation
  -> Supervisor / shared workflow state
  -> Claim Extraction Agent
  -> Evidence Retrieval Agent (authorized sources only)
  -> Fact Verification Agent
  -> Security Assessment Agent
  -> deterministic Policy Decision Engine
  -> APPROVE | CORRECT | BLOCK | HUMAN_REVIEW
  -> persistence, audit trace, and role-appropriate UI
```

Fact verification and security assessment contribute independent results to the policy decision. A correction is evidence-grounded and re-enters verification. A human reviewer may approve, correct and release, or block a held response; that action must be persisted and audited.

## Component responsibilities

### Supervisor and orchestration

- LangGraph orchestration is in `project/backend/app/orchestration`.
- `AgentState` in `orchestration/state.py` is the contract shared by workflow components.
- The Supervisor coordinates execution, retries, errors, and state updates. It must not invent specialist results.
- State keys have owners. Update only the keys owned by the current component and preserve unrelated state.
- Workflow failures must fail closed and become structured `WorkflowError` data or human-review outcomes, not silently approved responses.

### Claim Extraction Agent

- Location: `project/backend/app/agents/claim_extraction.py`.
- Converts a draft into atomic, independently verifiable claims.
- Produces typed claim objects with stable identifiers.
- Must not retrieve evidence or issue the final policy decision.

### Evidence Retrieval Agent

- Agent: `project/backend/app/agents/evidence_retrieval.py`.
- Knowledge-base implementation: `project/backend/app/knowledge_base`.
- Uses authorized organizational content, semantic/vector retrieval, and keyword retrieval.
- Preserves document, version, section, page, and chunk provenance for citations.
- Access scope must be applied before results are returned or sent to an LLM.

### Fact Verification Agent

- Location: `project/backend/app/agents/fact_verification.py`.
- Compares each atomic claim with retrieved evidence.
- Uses the classifications `supported`, `contradicted`, and `insufficient_evidence` defined by the schemas.
- Returns structured verdicts and evidence references; it does not decide whether a response is released.

### Security Assessment Agent

- Location: `project/backend/app/agents/security_assessment.py`.
- Checks the draft and retrieved content for prompt injection, suspicious instructions, sensitive disclosure, and related risk.
- Returns structured findings and a low, medium, or high risk classification.
- Redaction or safe handling must not remove the evidence needed to audit the finding.

### Policy Decision Engine

- Location: `project/backend/app/decision/policy_engine.py`.
- Combines access, verification, security, correction, and workflow-error state using deterministic rules.
- Produces `approve`, `correct`, `block`, or `human_review`.
- High security risk and access denial take precedence over factual success.
- Do not replace policy rules with model prompting or allow the frontend to override a decision.

### Correction and human review

- Correction code is in `project/backend/app/decision/correction.py` and must respect retry limits.
- Review API code is in `project/backend/app/api/routes/reviews.py`.
- Only authenticated HR and admin accounts may manage held responses.
- Reviewer actions, corrected content, reviewer identity, notes, and resolution time must remain auditable.

## Repository map

```text
LKNEX-SLIIT/
|-- AGENTS.md                         # Shared instructions for the whole repository
|-- README.md                         # Product and architecture documentation
|-- docs/                             # Project proposals and supporting documentation
`-- project/
    |-- backend/
    |   |-- app/
    |   |   |-- agents/               # Four specialist agents
    |   |   |-- api/                  # Dependencies and FastAPI routes
    |   |   |-- core/                 # Configuration, LLM client, security, tracing
    |   |   |-- database/             # SQLite connection, schema, persistence
    |   |   |-- decision/             # Policy engine and correction
    |   |   |-- evaluation/           # Benchmarks and evaluation helpers
    |   |   |-- knowledge_base/       # Ingestion, embeddings, ChromaDB, BM25 retrieval
    |   |   |-- orchestration/         # LangGraph state, supervisor, routing, workflow
    |   |   |-- schemas/               # Pydantic API and workflow contracts
    |   |   `-- services/              # End-to-end verification and draft chatbot services
    |   `-- tests/                     # Unit, integration, role matrix, and pipeline tests
    `-- frontend/
        |-- src/app/                   # Next.js routes and layouts
        |-- src/components/            # Product, dashboard, workflow, and shared UI
        |-- src/components/ui/         # Reusable UI primitives
        |-- src/hooks/                 # React hooks
        |-- src/lib/api.ts             # Typed API client and shared API types
        `-- public/                     # Static visual assets
```

## Backend conventions

- Backend stack: Python, FastAPI, Pydantic, SQLite, LangGraph, ChromaDB, BM25, PyMuPDF, Groq/Gemini-compatible LLM clients, and pytest.
- Keep routes thin. Put workflow and business behavior in agents, decision components, orchestration, or services.
- Use Pydantic schemas in `app/schemas`; do not pass loosely shaped dictionaries across public boundaries when a typed contract exists.
- Extend `AgentState` deliberately and document which component owns every new key.
- Use dependency-based authentication and authorization from `app/api/dependencies.py`.
- Use parameterized SQL and existing database helpers. Never build SQL from user-controlled strings.
- Persist the run, claims, evidence/citations, agent events, security result, policy decision, and review outcome when applicable.
- Keep external LLM calls behind `app/core/llm_client.py`; preserve test fakes and deterministic dependency injection.
- Handle missing native libraries using the existing supported fallback paths. Do not broadly catch errors in a way that converts failures into approvals.
- Keep secrets in environment variables. Do not add real secrets or local databases to Git.
- Preserve API compatibility unless the task explicitly authorizes a breaking change; update the frontend client and tests together when a contract changes.

### Backend API areas

- `/api/auth`: signup, login, current account, logout.
- Verification and chatbot routes: user-facing verified-response pipeline.
- `/api/reviews`: HR/admin review queue and resolution actions.
- Audit routes: systems engineer/admin operational traces, with supported API-key compatibility where implemented.
- `/api/health`: service health.

Do not infer a role from frontend state or request payloads. The backend derives the current role from the authenticated account and its approved email-domain mapping.

## Frontend conventions

- Frontend stack: Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn-style primitives, Lucide/Hugeicons, Motion, Recharts, React Flow, React Joyride, and Sonner.
- This Next.js version may differ from older training knowledge. Before changing framework APIs, read the applicable guide under `project/frontend/node_modules/next/dist/docs/` and follow its current deprecations and conventions.
- Routes live in `project/frontend/src/app`; reusable behavior belongs in `src/components`, `src/hooks`, or `src/lib`.
- Use `src/lib/api.ts` for backend requests and shared response types. Do not create isolated fetch logic that bypasses token handling or established error behavior.
- Keep server and client components explicit. Add `"use client"` only when hooks, browser APIs, or interactions require it.
- Reuse components in `src/components/ui` and existing design tokens before introducing new dependencies or duplicate primitives.
- Maintain the established technical-security visual language: square or restrained borders, strong hierarchy, compact operational typography, violet/blue primary accents, emerald success, amber review, and red block/high-risk states.
- Use animation to explain state changes, handoffs, progress, and successful actions. Respect `prefers-reduced-motion` and avoid decorative animation that obscures data.
- Every data view needs loading, error, empty, and populated states.
- Clearly label synthetic dashboard content. Do not present invented metrics as live backend data.
- Keep layouts responsive and keyboard accessible. Interactive controls require visible focus, accessible names, correct semantics, and adequate contrast.
- Role-aware navigation may hide inaccessible pages, but it must never be treated as security enforcement.

### Role-oriented frontend areas

- Public: landing page, login, and signup.
- Employee: workspace overview, verified chatbot, and personal activity.
- HR/Admin: human review workspace.
- Systems engineer/Admin: system runs, run traces, and orchestration views.
- Admin: operational overview and privileged administration views.

## Authentication and data handling

- Passwords are processed only by the authentication API and stored using the existing salted PBKDF2 scheme.
- Sessions use bearer tokens with server-side hashed session storage and expiry.
- Privileged signup domains require their configured signup codes.
- Never log credentials, raw bearer tokens, signup codes, API keys, or full restricted records.
- Do not weaken CORS, token validation, role/domain checks, or signup-code requirements for convenience.
- Avoid persisting sensitive client state beyond what the established authentication provider requires.

## Change workflow for coding agents

1. Read this file and the relevant implementation, schemas, tests, and documentation before editing.
2. Check `git status` and preserve unrelated user changes. Never reset, overwrite, or delete work merely to obtain a clean tree.
3. Trace the full path affected by the change: frontend UI -> API client -> route/dependency -> service/workflow -> persistence -> response.
4. Reuse existing types, services, UI components, and tests before adding new abstractions.
5. Make the smallest coherent change that completes the requested behavior.
6. Add or update tests for behavior, authorization boundaries, failure states, and regressions.
7. Run validation proportional to the changed surface.
8. Report changed files, behavior, validation results, and any remaining risk. Do not claim a test passed unless it was actually run.

## Testing and validation

Use the Python interpreter from the backend environment that actually contains the project dependencies. On Windows, the usual commands are:

```powershell
cd project\backend
.\venv\Scripts\python.exe -m pytest -v
```

If the active repository environment is at the root instead, use its interpreter explicitly; do not assume the `(venv)` prompt points to the correct environment. For a targeted backend change, run the closest test first, then the complete suite when practical.

Frontend validation:

```powershell
cd project\frontend
npm run lint
npm run build
```

Relevant backend coverage includes:

- Agent unit tests in `tests/test_agents`.
- Policy tests in `tests/test_decision`.
- Orchestration tests in `tests/test_orchestration` and `tests/test_workflow.py`.
- Retrieval tests in `tests/test_knowledge_base`.
- Service and full-pipeline tests in `tests/test_services`.
- Authentication/authorization coverage in `tests/test_role_security_matrix.py`.
- Human-review API coverage in `tests/test_review_api.py`.

Do not solve failing tests by weakening assertions, bypassing authorization, replacing real behavior with unconditional mocks, or deleting coverage.

## Files and generated data

- Do not commit `.env`, SQLite databases, ChromaDB indexes, caches, logs, test output, uploaded private documents, or generated synthetic datasets unless the repository explicitly tracks a safe fixture.
- Treat files under data directories as potentially sensitive. Inspect scope and `.gitignore` rules before adding them.
- Do not modify virtual environments, `node_modules`, build output, or generated framework files.
- Prefer repository-relative paths and existing configuration helpers over machine-specific absolute paths.

## Definition of done

A feature is complete only when:

- It works through the intended frontend and backend path, not only in isolated mock data.
- Backend role and record-scope authorization is enforced and tested.
- Verification, security, and deterministic policy invariants remain intact.
- Relevant state and decisions are persisted and auditable.
- Loading, error, empty, denied, success, and review-required states are handled appropriately.
- Types and API contracts agree across frontend and backend.
- Relevant tests, frontend lint, and build checks pass, or unrun/blocked checks are clearly reported.
- Documentation is updated when behavior, configuration, roles, routes, or architecture changes.

