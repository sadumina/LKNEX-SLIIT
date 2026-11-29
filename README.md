# AEGIS AI
### AI Evidence Guard for Integrity and Security

**An Intelligent Multi-Agent AI Verification and Security Framework**

<p align="center">
  <strong>Developed by Team LKNEX | SLIIT</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Project-AEGIS%20AI-2563EB?style=for-the-badge" alt="AEGIS AI"/>
  <img src="https://img.shields.io/badge/Architecture-Multi--Agent-8B5CF6?style=for-the-badge" alt="Multi-Agent"/>
  <img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Frontend-React-61DAFB?style=for-the-badge" alt="React"/>
  <img src="https://img.shields.io/badge/Status-In%20Development-orange?style=for-the-badge" alt="In Development"/>
</p>

---

## 1. Overview

**AEGIS AI (AI Evidence Guard for Integrity and Security)** is a proposed intelligent verification and security framework designed to improve the reliability and safety of AI-generated responses.

As Large Language Models (LLMs) become increasingly integrated into applications and organisational workflows, concerns such as hallucinations, unsupported factual statements, indirect prompt injection and sensitive information exposure become increasingly important.

AEGIS AI addresses these challenges through a **hybrid supervisor-based multi-agent architecture** consisting of four specialised AI agents coordinated by a central Supervisor Agent and supported by a deterministic Policy Decision Engine.

The system analyses AI-generated responses, extracts factual claims, retrieves supporting evidence from trusted organisational documents, verifies factual consistency and assesses potential security threats before determining whether a response should be approved, corrected, blocked or escalated for human review.

### Our Vision

To establish an evidence-driven verification and security layer that helps organisations deploy AI systems with greater transparency, accountability and confidence.

---

## 2. Problem Statement

Despite the rapid development of generative AI technologies, deploying LLM-based applications in real-world environments introduces several challenges:

- **AI Hallucinations:** LLMs may generate inaccurate or fabricated information.
- **Unsupported Claims:** Generated responses may contain statements without sufficient supporting evidence.
- **Indirect Prompt Injection:** Malicious instructions embedded in external documents or retrieved content may influence AI behaviour.
- **Sensitive Information Exposure:** Responses may unintentionally disclose confidential or sensitive information.
- **Lack of Transparency:** Users may not have access to reliable evidence explaining why an AI-generated statement should be trusted.

Traditional retrieval-based approaches can provide relevant documents, but document retrieval alone does not guarantee that generated claims are factually supported or secure.

AEGIS AI aims to address these challenges by combining claim-level verification, evidence retrieval, security assessment and policy-based response enforcement within a unified architecture.

---

## 3. Proposed Solution

AEGIS AI introduces a multi-agent verification pipeline in which specialised agents collaborate to analyse AI-generated responses.

The system follows five major stages:

1. **Claim Extraction:** Identify individual factual claims within an AI-generated response.
2. **Evidence Retrieval:** Retrieve relevant information from authorised organisational documents.
3. **Fact Verification:** Compare extracted claims against retrieved evidence.
4. **Security Assessment:** Analyse generated responses and retrieved content for potential security threats.
5. **Policy Decision:** Determine the appropriate action based on verification results and security risk.

The final decision is generated through a deterministic policy engine rather than relying solely on an LLM-generated judgement.

---

## 4. System Architecture

AEGIS AI follows a **hybrid supervisor-based multi-agent architecture**.

The architecture consists of four specialised agents, a Supervisor Agent, a Knowledge Base, a Policy Decision Engine and a user-facing application.

### Architecture Components

| Component | Responsibility |
|---|---|
| Agent 01 – Claim Extraction | Extracts atomic factual claims from generated responses. |
| Agent 02 – Evidence Retrieval | Retrieves relevant evidence from trusted documents. |
| Agent 03 – Fact Verification | Evaluates claims against retrieved evidence. |
| Agent 04 – Security & Risk Assessment | Identifies potential prompt injection and information exposure risks. |
| Supervisor Agent | Coordinates agents, manages execution and aggregates results. |
| Policy Decision Engine | Applies deterministic rules to determine the final response action. |
| Correction Module | Generates evidence-based corrections and triggers re-verification. |

### Multi-Agent Workflow

```mermaid
flowchart TD
    A[AI-Generated Response] --> B[Supervisor Agent]

    B --> C[Claim Extraction Agent]
    B --> G[Security & Risk Assessment Agent]

    C --> D[Evidence Retrieval Agent]
    D --> E[Fact Verification Agent]

    E --> F[Verification Results]
    F --> H[Supervisor Aggregation]
    G --> H

    H --> I[Policy Decision Engine]

    I --> J{Final Decision}

    J -->|APPROVE| K[Release Response]
    J -->|CORRECT| L[Correction Module]
    J -->|BLOCK| M[Block Response]
    J -->|HUMAN REVIEW| N[Escalate for Review]

    L --> O[Re-Verification]
    O --> I

    K --> P[Audit & Result Dashboard]
    M --> P
    N --> P
```

---

## 5. Specialised AI Agents

### Agent 01 – Claim Extraction Agent

**Purpose:** Transform AI-generated responses into individually verifiable factual claims.

Key responsibilities:
- Extract atomic factual statements.
- Identify entities, dates and numerical values.
- Assign unique identifiers to extracted claims.
- Produce structured JSON outputs.

**Expected output:** A structured collection of factual claims.

### Agent 02 – Evidence Retrieval Agent

**Purpose:** Retrieve relevant and trustworthy evidence from authorised organisational documents.

Key responsibilities:
- Process uploaded PDF documents.
- Extract and clean document content.
- Divide documents into searchable chunks.
- Generate semantic embeddings.
- Perform vector-based and keyword-based retrieval.
- Preserve source references, page numbers and document metadata.

**Expected output:** Evidence passages linked to their corresponding claims.

### Agent 03 – Fact Verification Agent

**Purpose:** Determine whether extracted factual claims are supported by retrieved evidence.

Key responsibilities:
- Compare claims against retrieved evidence.
- Identify factual contradictions.
- Evaluate evidence sufficiency.
- Generate explanations for verification decisions.
- Maintain references to supporting evidence.

**Verification classifications:**

| Status | Description |
|---|---|
| SUPPORTED | Retrieved evidence supports the claim. |
| CONTRADICTED | Retrieved evidence conflicts with the claim. |
| INSUFFICIENT_EVIDENCE | Available evidence is insufficient to determine the claim's accuracy. |

### Agent 04 – Security & Risk Assessment Agent

**Purpose:** Analyse generated responses and retrieved content for potential security threats.

Key responsibilities:
- Detect suspicious instructions and prompt injection patterns.
- Inspect retrieved content for indirect prompt injection.
- Identify potential sensitive information exposure.
- Classify detected security risks.
- Generate structured security assessment results.

**Risk classifications:**

| Risk Level | Description |
|---|---|
| LOW | No significant threat identified by the assessment. |
| MEDIUM | Potential security concern requiring additional attention. |
| HIGH | Significant security threat requiring restrictive handling. |

*Security assessments are detection mechanisms, not guarantees that every attack will be identified.*

---

## 6. Supervisor Agent & Policy Decision Engine

### Supervisor Agent

The Supervisor Agent acts as the central orchestration component of AEGIS AI.

It is responsible for:
- Managing the execution of specialised agents.
- Maintaining shared workflow state.
- Coordinating sequential and parallel execution.
- Aggregating agent outputs.
- Handling execution failures and retries.
- Forwarding results to the Policy Decision Engine.

The orchestration layer is implemented using LangGraph.

### Policy Decision Engine

The Policy Decision Engine applies deterministic rules to the aggregated verification and security results.

It supports four possible decisions:

| Decision | Description |
|---|---|
| APPROVE | Release the response when the applicable verification and security requirements are satisfied. |
| CORRECT | Generate an evidence-based correction and re-verify it. |
| BLOCK | Prevent release when a critical security or policy condition is triggered. |
| HUMAN REVIEW | Escalate uncertain, conflicting or exceptional cases for human assessment. |

**Important:** The Policy Decision Engine is a rule-based backend component, not an additional AI agent. Security restrictions and access-control enforcement should remain deterministic.

---

## 7. Key Features

- Multi-agent AI verification architecture.
- Automated factual claim extraction.
- Evidence-based document retrieval.
- Claim-level factual verification.
- Security and prompt injection assessment.
- Sensitive information exposure checks.
- Deterministic policy-based response decisions.
- Evidence-based response correction.
- Correction re-verification.
- Source references and document traceability.
- Basic audit logging and verification history.
- Interactive verification dashboard.

---

## 8. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, Tailwind CSS |
| Backend | Python, FastAPI |
| Agent Orchestration | LangGraph |
| LLM Integration | LLM API provider |
| Embedding Model | Sentence Transformers |
| Vector Database | ChromaDB |
| Keyword Retrieval | BM25 |
| Document Processing | PyMuPDF |
| Data Validation | Pydantic |
| Audit Storage | SQLite |
| Version Control | Git, GitHub |

---

## 9. Project Structure

```text
AEGIS-AI/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── claim_extraction.py
│   │   │   ├── evidence_retrieval.py
│   │   │   ├── fact_verification.py
│   │   │   └── security_assessment.py
│   │   │
│   │   ├── orchestration/
│   │   │   ├── supervisor.py
│   │   │   ├── state.py
│   │   │   └── workflow.py
│   │   │
│   │   ├── decision/
│   │   │   ├── policy_engine.py
│   │   │   └── correction.py
│   │   │
│   │   ├── knowledge_base/
│   │   │   ├── ingestion.py
│   │   │   ├── retrieval.py
│   │   │   └── vector_store.py
│   │   │
│   │   ├── schemas/
│   │   │   └── agent_schemas.py
│   │   │
│   │   └── main.py
│   │
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   └── src/
│
├── data/
│   └── sample_documents/
│
├── docs/
│   ├── WORKFLOW.md
│   └── PROJECT_DETAILS.md
│
├── .env.example
├── .gitignore
└── README.md
```

---

## 10. Getting Started

Follow these instructions to set up the project locally.

### Prerequisites

Ensure that the following tools are installed:

- Python 3.10+
- Node.js and npm
- Git
- A supported LLM API key

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd AEGIS-AI
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate the virtual environment.

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your environment variables using the project's `.env.example` file.

Create a `.env` file and provide the required API configuration.

Example:

```env
LLM_API_KEY=your_api_key_here
```

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload
```

Backend API documentation will be available at:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Open the local development URL displayed in your terminal.

---

## 11. Example Use Case

Consider an organisation that uses an AI assistant to answer employee policy questions.

**AI-generated response:**

> Employees must return all company equipment within 30 days after resignation.

**Trusted organisational document:**

> All company equipment must be returned within 14 days after resignation.

### Expected AEGIS AI Processing

| Stage | Expected Result |
|---|---|
| Claim Extraction | Extracts the claim about the 30-day return period. |
| Evidence Retrieval | Retrieves the relevant organisational policy stating 14 days. |
| Fact Verification | Identifies the claim as CONTRADICTED. |
| Security Assessment | Assesses the response for potential security threats. |
| Policy Decision | Selects CORRECT, assuming no blocking security condition exists. |
| Correction Module | Generates an evidence-based correction stating 14 days. |
| Re-Verification | Checks the corrected statement against the retrieved policy. |

**Expected final response:**

> Employees must return all company equipment within 14 days after resignation.

The corrected response can be presented with its supporting document reference.

---

## 12. Testing & Evaluation

AEGIS AI will be evaluated to assess the effectiveness of its verification and security capabilities.

### Evaluation Objectives

- Measure factual claim verification performance.
- Evaluate evidence retrieval quality.
- Assess security threat detection capabilities.
- Measure false positive and false negative rates.
- Evaluate response latency and API usage cost.
- Compare multi-agent and conventional verification approaches.

### Evaluation Metrics

| Category | Metrics |
|---|---|
| Factual Verification | Accuracy, Precision, Recall, F1-score |
| Evidence Retrieval | Precision@K, Recall@K |
| Security Assessment | Detection Rate, False Positive Rate |
| System Performance | Response Latency |
| Operational Cost | API Usage Cost |

### Baseline Comparison

The proposed framework can be evaluated against:

1. Unverified LLM-generated responses.
2. A single-agent verification approach.
3. The proposed four-agent AEGIS AI architecture.

The evaluation will investigate whether multi-agent coordination provides measurable improvements while considering additional latency and computational costs.

---

## 13. Development Roadmap

The MVP implementation is organised into eight development phases.

| Phase | Description | Status |
|---|---|---|
| Phase 01 | Project Setup & Architecture | In Progress |
| Phase 02 | Claim Extraction Agent | Planned |
| Phase 03 | Evidence Retrieval Agent | Planned |
| Phase 04 | Fact Verification Agent | Planned |
| Phase 05 | Security & Risk Assessment Agent | Planned |
| Phase 06 | Supervisor & Policy Decision Engine | Planned |
| Phase 07 | Backend API & Frontend Integration | Planned |
| Phase 08 | Testing, Evaluation & Finalisation | Planned |

---

## 14. Team

**Project Team: LKNEX**

**Institution:** Sri Lanka Institute of Information Technology (SLIIT)

A collaborative academic project focused on developing an evidence-driven AI verification and security framework.

---

## 15. Project Scope & Limitations

The initial implementation focuses on an MVP for verifying AI-generated responses against a controlled collection of trusted organisational documents.

Current scope includes:
- Text-based response verification.
- PDF-based organisational knowledge sources.
- Claim-level evidence matching.
- Security risk assessment.
- Policy-based response decisions.

The MVP does not claim to eliminate all AI hallucinations, guarantee complete security against prompt injection, or replace human security and compliance reviews.

---

## 16. Future Enhancements

Potential future development areas include:

- Integration with multiple LLM providers.
- Support for additional document formats.
- Advanced document version management.
- Role-based access control.
- More comprehensive security threat detection.
- Human feedback and review workflows.
- Advanced audit and reporting capabilities.
- Enterprise application integrations.
- Continuous monitoring and evaluation.

---

## 17. Contributors

Developed by **Team LKNEX**  
Sri Lanka Institute of Information Technology (SLIIT)

---

## 18. License

This project is currently developed for academic and research purposes.

A formal open-source license can be added when the project distribution and licensing terms are finalised.

---

<p align="center">
  <strong>AEGIS AI — Evidence Before Trust. Security Before Release.</strong>
</p>

<p align="center">
  Built with AI, Evidence, and Security in Mind.
</p>


---

## 19. Checking the Application & Role-Based Access

AEGIS AI provides four application roles. The role assigned to an account is determined automatically from the email domain used during registration.

### Available Roles

| Role | Email domain | Workspace after login | Main purpose |
|---|---|---|---|
| Employee (`user`) | Any email domain other than the three privileged domains below | `/workspace` | Submit questions through the AI Chatbot and view personal verification activity. |
| Systems Engineer (`systems_engineer`) | `@systemengineer.com` | `/systems/orchestration` | Monitor agent orchestration, workflow executions and run details. |
| HR Reviewer (`hr`) | `@hr.com` | `/hr/reviews` | Review verification cases that require human assessment. |
| Administrator (`admin`) | `@admin.com` | `/admin/overview` | Access administrative overview and platform-level information. |

The email domain must match exactly. For example, `engineer@systemengineer.com` is assigned the Systems Engineer role. An email address using another domain is assigned the Employee role.

### Registering and Accessing Each Role

1. Start the AEGIS AI frontend and open the application's signup page.
2. Select **Create account** / **Sign up**.
3. Enter an email address that matches the role you want to test.
4. Enter a password that contains at least 8 characters, including an uppercase letter, a lowercase letter and a number.
5. For privileged roles (Systems Engineer, HR and Administrator), enter the corresponding signup code configured in the backend environment.
6. Submit the registration form. After successful registration, the application assigns the role based on the email domain and redirects the account to its role-specific workspace.
7. To access the account again, use the same email address and password on the login page.

### Example Test Accounts

The following are example email patterns for testing. They are not pre-created accounts. Register each account through the signup page first.

| Role to test | Example email |
|---|---|
| Employee | `employee@example.com` |
| Systems Engineer | `engineer@systemengineer.com` |
| HR Reviewer | `reviewer@hr.com` |
| Administrator | `administrator@admin.com` |

Use your own secure passwords for these accounts. Do not use real personal or organisational credentials in a shared demonstration environment.

### Signup Codes for Privileged Roles

The Employee role does not require a signup code. When creating a Systems Engineer, HR Reviewer or Administrator account through the application's **Sign Up** page, the user must enter the corresponding signup code in the UI.

The application validates the code entered in the signup form against the matching backend environment variable. The environment variable names below identify which code is required for each role. The actual code values must be supplied by the person managing the application; they are not generated by the signup form.

| Signup email domain | Environment variable used to validate the signup code | Required action in the UI |
|---|---|---|
| `@systemengineer.com` | `AEGIS_SYSTEMS_ENGINEER_SIGNUP_CODE` | Enter the Systems Engineer signup code. |
| `@hr.com` | `AEGIS_HR_SIGNUP_CODE` | Enter the HR signup code. |
| `@admin.com` | `AEGIS_ADMIN_SIGNUP_CODE` | Enter the Administrator signup code. |

```
AEGIS_ADMIN_SIGNUP_CODE='9bp-VDNlAGm68wY-GBue-MAhKtnhW9h_'
AEGIS_SYSTEMS_ENGINEER_SIGNUP_CODE='OcTLTaJFS9-t7mZScl3Yv20OCvl_c9lZ'
AEGIS_HR_SIGNUP_CODE='gKFP7F0388d_quhf_PsNpz3uZn4C1cxB'
```

**How to create a privileged account:**
1. Open the application's **Sign Up** page.
2. Enter an email address with the domain for the role you want, such as `engineer@systemengineer.com`, `reviewer@hr.com` or `administrator@admin.com`.
3. Complete the other required account fields.
4. Enter the matching signup code in the signup form when prompted.
5. Submit the form. The account is created only if the entered code matches the code configured for that role on the backend.

The signup codes are configured by the application maintainer in the backend environment. **People registering accounts do not need to create or edit a `.env` file.** If you are testing the application, request the relevant signup code from the person who provided or deployed the application.

**Important security notes:**
- Keep these signup codes private. Share each code only with people who are authorised to create that role.
- Do not publish actual signup code values in this README, source code, frontend configuration or GitHub.
- The signup codes must remain in the backend environment and must never be exposed as frontend environment variables.
- A privileged email domain alone does not grant access. The matching signup code is also required during registration.
- The backend checks the email domain again during login and enforces role-based access to protected API endpoints. Hiding a page or navigation link in the frontend is not a replacement for backend authorization.

### Suggested Application Walkthrough

After registering and logging in with each role, use the following walkthrough to explore the application:

| Step | Role | What to check |
|---|---|---|
| 1 | Employee | Open the AI Chatbot, submit a question, wait for verification to complete, and inspect the answer, claims, evidence, security assessment and policy decision. Then check the workspace activity/overview. |
| 2 | Systems Engineer | Open the orchestration workspace and inspect the workflow stages, execution runs and available run details. |
| 3 | HR Reviewer | Open the HR review workspace and inspect cases requiring human review. If a suitable case is available, explore the supported review actions. |
| 4 | Administrator | Open the admin overview and inspect the available platform-level statistics and administrative information. |

The information and actions visible in each workspace depend on the account's assigned role and the data available in the application.

### Demo Data and First-Time Dashboard Experience

Some overview pages may display clearly labelled illustrative sample data when the relevant real data source has no records for that account or role. This sample data is intended to help first-time users understand the dashboard layout and is not an actual verification result, review case, system execution or performance measurement.

When the first real verification activity is successfully created and becomes available to the relevant dashboard data source, the applicable overview should display real application data instead of its sample preview. If the application cannot retrieve the real data because of an API or connection error, treat that as an error condition rather than as an empty account or proof that no activity exists.

---
