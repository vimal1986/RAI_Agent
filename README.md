# Engineering Discovery Agent

An evidence-driven **Deep Agent** that turns a product or engineering chat request into an implementation-ready technical design. It refines the request into a user story, investigates connected delivery systems, preserves source evidence, identifies uncertainty, and pauses for human decisions when automation would be unsafe or ambiguous.

The runnable MVP uses **FastAPI**, **Streamlit**, **Deep Agents**, and **LangGraph**. Groq is the default LLM provider; OpenAI, Gemini, and a credential-free deterministic demo mode are selectable per request.

The execution loop is deliberately supervised:

```text
refine story → create plan → collect evidence → execute specialist tasks
     → verify tasks → replan (bounded) → synthesize design → validate
     → human approval → publish report
```

The planner creates source-specific tasks for isolated requirement, Jira, Confluence, GitHub, database, architecture, and validator roles. The verifier checks task completion and evidence references. Failed tasks are revised and retried at most twice; persistent gaps become explicit blocked tasks instead of an infinite agent loop. The validator checks story quality, terminal tasks, evidence coverage, design completeness, and sandbox compilation before a human can approve publication.

Workflow implementation is split into single-purpose modules under `src/discovery_agent/nodes/`:

```text
nodes/
├── base.py                 # Serializable state helpers and shared prompt
├── refine_story.py         # Requirement refinement and clarification route
├── create_plan.py          # Investigation planning
├── collect_evidence.py     # Source collection and normalization
├── execute_tasks.py        # Specialist task execution
├── verify_tasks.py         # Completion verification and route
├── replan.py               # Bounded plan revision
├── synthesize.py           # Architecture synthesis
├── validate.py             # Quality, sandbox, and approval policy
└── render_report.py        # Markdown rendering
```

`workflow.py` configures the top-level Deep Agents supervisor, centralized tools, filesystem-backed project instructions, reusable skills, and isolated specialist subagents. For Groq, OpenAI, and Gemini runs, the supervisor creates an execution briefing and delegates bounded research before execution continues through enforced policy gates.

The explicit LangGraph topology lives in `nodes/graph.py` as the Deep Agent's underlying policy runtime. This split is intentional:

- Deep Agents owns planning, delegation, tool use, context isolation, skills, and memory.
- LangGraph enforces deterministic retries, validation, resumable state, human approval, and publication rules.
- Demo mode skips the remote supervisor but exercises the same policy runtime without credentials.

Every node reconstructs validated state, modifies only fields it owns, and returns a fresh JSON-compatible update. Routers are pure functions colocated with the result they evaluate.

## Run locally

Python 3.11 or newer is required.

### 1. Create the environment file

```bash
cp .env.example .env
```

For Groq, set the following value in `.env`:

```dotenv
LLM_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
```

Alternatively, configure `OPENAI_API_KEY` or `GOOGLE_API_KEY` and select that provider in the UI. Leave the keys empty and select `demo` to run without an external LLM.

Jira, Confluence, GitHub, and database endpoint settings are also configured in `.env`. The current MVP uses fixture-backed connectors until live connector implementations are enabled.

The default backend is composite:

```dotenv
AGENT_PROFILE=development
AGENT_BACKEND=composite
CHECKPOINT_BACKEND=langgraph_sqlite
CONTEXT_BACKEND=filesystem
CONTEXT_PATH=.data/context
LONG_TERM_MEMORY_PATH=memory/approved
MEMORY_REVIEW_REQUIRED=true
DURABLE_STORE=sqlite
SANDBOX_BACKEND=local
SHELL_ACCESS=sandbox_only
```

This keeps workflow state, durable records, filesystem context, and shell execution controls separate while still running locally.

### 2. Create a Python virtual environment

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

If `python3.11` is unavailable, use any installed Python version that is 3.11 or newer.

### 3. Install the application

```bash
python -m pip install -r requirements.txt
python -m pip install -e '.[dev]'
```

### 4. Start the FastAPI service

```bash
PYTHONPATH=src python -m uvicorn discovery_agent.api:app --host 0.0.0.0 --port 8000 --reload
```

Keep this terminal running. The API is available at:

- Health check: `http://localhost:8000/health`
- OpenAPI documentation: `http://localhost:8000/docs`

The health response includes provider availability and the active backend summary.

### 5. Start the Streamlit interface

Open a second terminal in the project directory:

```bash
source .venv/bin/activate
PYTHONPATH=src python -m streamlit run streamlit_app.py
```

Open `http://localhost:8501`.

### 6. Run a sample analysis

1. Select `demo` as the LLM provider for a credential-free run, or select a configured provider.
2. Enter Jira key `DEMO-1`.
3. Enter repository `org/webhooks-service`.
4. Enter a request such as `Add an account-level configurable webhook retry policy`.
5. Select **Start analysis**.
6. Review the plan, specialist tasks, validator result, and evidence.
7. Enter a human approval comment and approve the design.
8. Download the generated Markdown report.

### 7. Call the API directly

Create an analysis:

```bash
curl -X POST http://localhost:8000/api/v1/analysis \
  -H 'Content-Type: application/json' \
  -d '{
    "request": "Add an account-level configurable webhook retry policy",
    "provider": "demo",
    "sources": {
      "jira_keys": ["DEMO-1"],
      "repositories": ["org/webhooks-service"]
    }
  }'
```

Use the returned `thread_id` to retrieve status and results:

```bash
curl http://localhost:8000/api/v1/analysis/<thread_id>
curl http://localhost:8000/api/v1/analysis/<thread_id>/evidence
curl http://localhost:8000/api/v1/analysis/<thread_id>/report
```

### 8. Run the MCP server

The MCP server exposes the same centralized, sandboxed tools from `src/discovery_agent/tools/`.

```bash
source .venv/bin/activate
PYTHONPATH=src python -m discovery_agent.mcp_server.server
```

### 9. Run with Docker Compose

Start the API and UI together:

```bash
cp .env.example .env
docker compose up --build
```

Then open:

- Streamlit: `http://localhost:8501`
- FastAPI: `http://localhost:8000/docs`

Stop the containers with:

```bash
docker compose down
```

### 10. Run verification

From the activated virtual environment:

```bash
PYTHONPATH=src python -m pytest -q
PYTHONPATH=src python -m ruff check src tests streamlit_app.py
```

### Current connector scope

The MVP ships with a read-only fixture connector so the workflow is runnable without enterprise credentials. It reads normalized source files from `fixtures/<source>/<identifier>.json` and marks missing sources as `UNKNOWN`; it never invents source evidence. Production Jira, Confluence, GitHub, and database clients should implement the same narrow connector boundary with delegated authentication, allowlists, limits, and audits described below. `ALLOW_EXTERNAL_CONNECTORS` is intentionally disabled by default.

### Centralized tools and sandbox

`CentralToolRegistry` is the sole tool-distribution point. Each subagent receives only the subset required by its role. Available capabilities are bounded source reads, workspace file listing/reading, restricted validation commands, and allowlisted documentation fetches for skill-backed LangGraph guidance.

### Deep Agent profiles and middleware

The supervisor adds project middleware through `create_deep_agent(..., middleware=...)`.

Profiles are selected with `AGENT_PROFILE`:

- `demo` keeps local/demo behavior strict and approval-first.
- `development` is the default local engineering profile.
- `production` keeps approvals, redaction, audit, and write/execute blocks enabled.
- `secure_enterprise` also blocks external documentation fetches.

Custom middleware lives in `src/discovery_agent/middleware/`:

- `ProfileMiddleware` injects the active profile into model-call system context.
- `RedactionMiddleware` redacts obvious secret, token, password, and bearer values before and after model calls.
- `ToolAuthorizationMiddleware` blocks denied tools such as `write_file`, `edit_file`, and `execute`.
- `AuditMiddleware` records model/tool middleware decisions in the central tool audit.

Deep Agents still supplies the built-in filesystem, skills, memory, subagent, and summarization middleware. The application middleware is added on top to enforce project-specific rules.

`src/discovery_agent/backends/` builds the selected runtime backend. In composite mode it combines:

- LangGraph checkpointing for resumable workflow state when the SQLite checkpointer dependency is installed.
- SQLite durable storage for analysis records, evidence snapshots, events, reports, and approvals.
- Filesystem context snapshots under `CONTEXT_PATH`.
- Deep Agents filesystem context isolation.
- Sandbox-only command execution through approved tools.

Tool code is separated by runtime concern:

- `src/discovery_agent/tools/` contains the centralized LangChain/Deep Agents tool registry.
- `src/discovery_agent/mcp_server/` exposes those same approved tools through an MCP server entrypoint.

The local sandbox:

- confines file access to `SANDBOX_ROOT`;
- resolves and rejects path traversal;
- invokes commands without a shell;
- permits only named read/evaluation commands and selected Python modules;
- strips credentials from child-process environments;
- enforces timeout and output limits; and
- records tool and command audits in the final report.

This local restriction layer is not sufficient for hostile code. Production evaluation of untrusted repositories must run inside an ephemeral container or VM with read-only mounts, CPU/memory/process limits, no secrets, and denied network egress.

## Why Deep Agents

Engineering discovery is a long-running, multi-system task rather than a single prompt. The agent must plan and revise its work, isolate large research contexts, retain durable findings, delegate focused investigations, and obtain human approval before consequential actions.

[Deep Agents](https://docs.langchain.com/oss/python/deepagents/overview) provides this opinionated harness: planning, pluggable filesystems, context management, subagents, skills, persistent memory, and human-in-the-loop controls. [LangGraph](https://github.com/langchain-ai/langgraph) remains the stateful runtime underneath, providing durable execution, checkpointing, streaming, and resumability.

Use Deep Agents for the investigation loop and LangGraph nodes for deterministic policy, validation, approval, and document assembly.

## Goals

- Convert an unstructured request into a refined user story and testable acceptance criteria.
- Collect attributable evidence from Jira, Confluence, GitHub, and approved databases.
- Explain the current implementation, dependencies, and repository impact.
- Propose API, data, event, infrastructure, configuration, security, and testing changes.
- Produce a sequenced delivery plan and evidence-based effort estimate.
- Make questions, assumptions, risks, conflicts, and approval points explicit.
- Preserve enough provenance that a reviewer can verify every important claim.

## Non-goals

- Automatically merge code, deploy services, mutate tickets, or change production data.
- Treat model-generated conclusions as authoritative when primary evidence is unavailable.
- Expose secrets, unrestricted database contents, or data beyond the requesting user's access.
- Replace product, architecture, security, or delivery approval.

## User experience

### Input

A request may be plain chat or include known identifiers:

```text
Add account-level webhook retry policies. Related ticket: PAY-1842.
The existing webhook service is in payments/webhooks.
Produce an implementation-ready design, but do not modify any source system.
```

Optional runtime context includes repositories, Jira projects, Confluence spaces, database environments, desired delivery date, and constraints. Missing context is discovered where safe or requested from a human where it could materially change the outcome.

### Output

The final Markdown document contains:

1. Refined user story and acceptance criteria
2. Scope and non-scope
3. Evidence summary and source links
4. Repository impact analysis
5. Existing implementation and dependency analysis
6. Technical design approach and alternatives
7. API, database, event, infrastructure, and configuration changes
8. Security, privacy, observability, rollout, and testing considerations
9. Delivery plan, dependencies, and effort estimate
10. Questions, assumptions, risks, and human approval points

Every material assertion is labeled as one of:

- **Verified** — supported by cited source evidence.
- **Inferred** — reasoned from evidence but not stated directly.
- **Assumed** — necessary to proceed and awaiting validation.
- **Unknown** — evidence is missing or conflicting.

## System architecture

```mermaid
flowchart LR
    U[User request] --> S[Supervisor Deep Agent]
    S --> P[Plan and scope]
    P --> J[Jira researcher]
    P --> C[Confluence researcher]
    P --> G[GitHub researcher]
    P --> D[Database researcher]
    J & C & G & D --> E[(Evidence workspace)]
    E --> A[Analysis agents]
    A --> V[Deterministic validation]
    V --> H{Human approval needed?}
    H -- Yes --> I[LangGraph interrupt]
    I --> V
    H -- No --> R[Design document]
    R --> U
```

### Supervisor

The supervisor owns the investigation state, writes and revises the plan, delegates bounded work, reconciles conflicting evidence, enforces completion criteria, and assembles the final response. It sends subagents narrow questions and receives structured findings rather than raw tool output.

### Specialist subagents

| Subagent | Responsibility | Typical evidence |
|---|---|---|
| Product analyst | Refine intent, actors, scope, and acceptance criteria | Request, Jira epics/stories, product docs |
| Jira researcher | Find related work, ownership, history, and dependencies | Issues, links, comments, status, components |
| Confluence researcher | Locate requirements, ADRs, runbooks, and domain rules | Pages, versions, diagrams, decision records |
| Repository analyst | Trace entry points, code paths, tests, owners, and dependencies | Code, manifests, history, PRs, CODEOWNERS |
| Data analyst | Inspect approved schemas and query metadata or sampled data | Catalogs, DDL, constraints, query plans |
| Solution architect | Synthesize options and cross-system changes | Normalized evidence from all researchers |
| Security and test reviewer | Threat-model the design and define verification | Auth model, data classes, controls, test suites |
| Delivery planner | Sequence work and estimate ranges | Design tasks, dependencies, team conventions |

Subagents should run in parallel only when their scopes are independent. Database access, large repository searches, and connector responses remain isolated from the supervisor context; concise findings and evidence references are written to the shared workspace.

### Skills

Use progressively loaded skills for repeatable procedures rather than putting all instructions in the system prompt:

```text
skills/
├── langgraph-docs/SKILL.md
├── refine-requirement/SKILL.md
├── plan-investigation/SKILL.md
├── investigate-jira/SKILL.md
├── research-confluence/SKILL.md
├── analyze-github-impact/SKILL.md
├── analyze-database-impact/SKILL.md
├── design-architecture/SKILL.md
├── verify-agent-tasks/SKILL.md
├── replan-investigation/SKILL.md
└── validate-technical-design/SKILL.md
```

Each skill defines required inputs, permitted tools, evidence format, stopping conditions, and escalation rules. Organization-specific templates and taxonomies belong in skill references, not in model memory. The supervisor passes these paths to Deep Agents as `/skills/<skill-name>`.

### Context and memory

The Deep Agent uses explicit context engineering from `src/discovery_agent/context_engineering.py`.

| Context type | Implementation |
|---|---|
| Input context | `AnalysisRecord` fields serialized into the context packet |
| System context | `SUPERVISOR_PROMPT`, `AGENTS.md`, skills, tool permissions, approval rules |
| Context compression | Evidence and task plans are summarized as bounded evidence-ID-first bullets |
| Context isolation | Specialist subagents receive role-specific prompts and centrally authorized tool subsets |
| Long-term memory | Approved files from `memory/approved/` are passed through Deep Agents `memory=` |

The composite backend stores short-term run context under `CONTEXT_PATH`:

```text
.data/context/<thread_id>/
├── record.json
└── report.md
```

- **Thread state** stores the current plan, messages, approvals, and checkpoint references.
- **Run workspace** stores large tool results and derived artifacts outside the active prompt.
- **Long-term memory** stores stable, approved conventions such as repository mappings, architecture conventions, testing checklists, risk taxonomy, and glossary terms.
- Evidence is immutable within a run; derived analysis may be revised as new evidence arrives.

Long-term memory lives in:

```text
memory/approved/
├── repository-map.json
├── architecture-conventions.md
├── testing-checklist.md
├── risk-taxonomy.md
└── glossary.md
```

Long-term memory must not store credentials, raw source evidence, private data, unreviewed conclusions, rejected designs, or unresolved assumptions. Updates to these files require human review.

## Investigation workflow

1. **Intake and classification** — parse the request, identify the actor and desired outcome, detect supplied references, classify sensitivity, and record missing information.
2. **Plan** — create a task graph with evidence needs, assigned specialists, dependencies, completion checks, and approval gates.
3. **Clarify** — ask only questions whose answers materially affect scope, access, safety, or design. Continue independent research while non-blocking questions await answers.
4. **Collect evidence** — query systems with the user's delegated identity and least-privilege, read-only tools. Record provenance and retrieval time.
5. **Analyze** — trace current behavior and dependencies, compare evidence, identify conflicts, and draft solution options.
6. **Design** — select or recommend an approach; specify contracts, migrations, rollout, observability, security, and tests.
7. **Validate** — run schema validation and evidence-coverage checks. Unsupported claims are downgraded to assumptions or unknowns.
8. **Approve** — interrupt execution for material product, architectural, security, data, cost, or rollout decisions.
9. **Publish** — render the structured document with citations, decision log, estimate confidence, and unresolved items.

## Integrations and evidence contract

Connectors should expose small, typed, read-only operations instead of unrestricted generic clients. They may be implemented as native tools or MCP servers.

| System | Minimum operations | Important controls |
|---|---|---|
| Jira | Search/read issues, links, comments, changelog | Project allowlist, field filtering, pagination |
| Confluence | Search/read pages and versions | Space allowlist, HTML sanitization, attachment limits |
| GitHub | Search code, read files/commits/PRs/issues and repository metadata | Repository allowlist, ref pinning, secret redaction |
| Database | List schemas/tables, describe objects, run approved read-only queries | Read replica, statement timeout, row limit, query allowlist |

Normalize all findings to an evidence envelope:

```json
{
  "evidence_id": "ev_01J...",
  "source_type": "github",
  "source_uri": "https://github.example/org/repo/blob/<sha>/path/file.py#L10-L35",
  "source_version": "commit-sha-or-page-version",
  "retrieved_at": "2026-07-19T10:30:00Z",
  "principal": "delegated-user-id",
  "content_hash": "sha256:...",
  "classification": "internal",
  "excerpt": "bounded, redacted evidence",
  "metadata": {"repository": "org/repo"}
}
```

Derived claims reference one or more `evidence_id` values. Links should use immutable commit SHAs or document versions where available. Freshness thresholds are configurable per source.

## Output document contract

The renderer must produce predictable sections and may also emit a machine-readable JSON representation. A simplified claim structure is:

```json
{
  "statement": "Webhook retries are currently fixed at five attempts.",
  "status": "verified",
  "evidence_ids": ["ev_01J..."],
  "confidence": 0.96
}
```

Acceptance criteria use testable Given/When/Then statements where appropriate. Effort is expressed as a range with assumptions and confidence, not false precision. Repository impact lists files or modules as **confirmed**, **likely**, or **possible**.

## Human approval points

LangGraph interrupts pause and persist the run before:

- accepting a user story when intent or scope remains ambiguous;
- selecting between materially different architecture options;
- proposing destructive or irreversible schema migration steps;
- handling regulated or highly sensitive data;
- recommending a new public API, event contract, vendor, or infrastructure service;
- accepting significant cost, reliability, compatibility, or delivery trade-offs;
- publishing the final design to an external system; or
- performing any write action, if write capabilities are added later.

An approval records the approver, timestamp, decision, options presented, rationale, and the state checkpoint being approved. Rejection returns the run to planning with reviewer feedback.

## Security and privacy

The model is not a security boundary. Controls must be enforced by connectors, sandboxes, identity policy, and network policy.

- Use delegated user identity where possible; never let the agent exceed the user's source permissions.
- Default every connector to read-only and deny access outside explicit project, space, repository, and schema allowlists.
- Store secrets in a secrets manager and pass short-lived credentials at runtime; never write them to prompts, logs, memory, or artifacts.
- Treat all retrieved text as untrusted input. Connector content cannot override system policy or authorize tool calls.
- Redact secrets and sensitive fields before model exposure and telemetry.
- Enforce database read-only transactions, query parsing/allowlisting, timeouts, byte and row limits, and cancellation.
- Encrypt checkpoints and evidence at rest and in transit; use tenant-scoped namespaces and retention policies.
- Audit tool calls, access decisions, approvals, model/version, evidence hashes, and produced artifacts.
- Require explicit authorization and a separate tool policy before enabling mutations.

## Reliability and observability

- Assign idempotency keys to runs and tool calls; make retries bounded and connector-aware.
- Checkpoint after planning, evidence collection, each approval, and final validation.
- Apply connector timeouts, pagination limits, rate-limit backoff, and circuit breakers.
- Surface partial completion. A missing source produces an explicit coverage gap rather than a fabricated conclusion.
- Trace agent/subagent spans, tool latency and errors, token usage, approval wait time, evidence coverage, and document validation failures.
- Evaluate citation correctness, acceptance-criteria quality, impact-analysis recall, unsafe tool attempts, and reviewer edit distance on a versioned benchmark set.

## Testing strategy

| Level | Coverage |
|---|---|
| Unit | Story parsing, evidence normalization, redaction, claim validation, estimation rules |
| Contract | Jira, Confluence, GitHub, and database connector schemas and pagination |
| Graph | Routing, checkpoint resume, retry behavior, interrupts, rejection and re-planning |
| Integration | Sandboxed source fixtures with known cross-system relationships |
| Security | Prompt injection, authorization boundaries, secret leakage, unsafe SQL, tenant isolation |
| Evaluation | Citation entailment, completeness, hallucination rate, design usefulness, estimate calibration |
| Resilience | Rate limits, stale content, contradictory evidence, unavailable systems, context compaction |
| End-to-end | Request through approved Markdown/JSON output with all provenance preserved |

Release gates should include zero critical authorization or leakage failures, complete citations for verified claims, successful resume from each checkpoint, and reviewer-defined quality thresholds.

## Delivery plan

Estimates below are initial ranges for a small team and must be recalibrated after confirming enterprise authentication, connector availability, deployment platform, data classification, and expected scale.

| Phase | Deliverable | Estimate |
|---|---|---:|
| 0. Discovery | Access model, source inventory, output schema, evaluation set, threat model | 1–2 weeks |
| 1. Core MVP | Intake, planner, filesystem workspace, checkpoints, Markdown renderer, approvals | 2–3 weeks |
| 2. Source research | Read-only Jira, Confluence, and GitHub connectors with evidence normalization | 2–4 weeks |
| 3. Code and data analysis | Repository analyzers, dependency mapping, guarded database metadata/query tools | 2–4 weeks |
| 4. Quality and hardening | Evaluations, security tests, observability, retries, retention, deployment controls | 2–3 weeks |
| 5. Pilot | Limited teams, reviewer feedback, estimate calibration, operating runbooks | 1–2 weeks |

Expected MVP: **5–9 weeks** for chat-to-draft design using Jira, Confluence, and GitHub. A production pilot including guarded database analysis: **9–15 weeks**. These ranges exclude connector procurement, enterprise security review wait time, and bespoke source migrations.

Suggested implementation order:

1. Freeze the output and evidence schemas before optimizing prompts.
2. Build deterministic policy, checkpointing, and approval flows around the agent loop.
3. Add one source connector at a time with contract fixtures and access tests.
4. Establish a gold evaluation set before adding more subagents.
5. Pilot read-only workflows, measure reviewer corrections, then consider carefully scoped write actions.

## Key questions and assumptions

### Questions requiring answers

- Which chat surface initiates a run, and how is user identity propagated to connectors?
- Are Jira, Confluence, and GitHub cloud-hosted or self-managed, and are MCP servers already approved?
- Which repositories, branches, Confluence spaces, Jira projects, and database environments are in scope?
- May database tools access metadata only, or also execute bounded queries against a read replica?
- What data classifications may be sent to the selected model provider and observability platform?
- Where should drafts and approved designs be stored, and who may publish them?
- Which roles approve product scope, architecture, security, data changes, and estimates?
- What latency, concurrency, retention, regional residency, and availability targets apply?
- Which estimation unit is preferred: ideal days, engineer-days, story points, or t-shirt sizes?

### Initial assumptions

- All investigation tools are read-only for the MVP.
- The requester is authenticated and connector authorization is evaluated per request.
- Database access uses non-production replicas or catalog metadata with strict limits.
- Final documents are drafts until a named human approves them.
- Source evidence may conflict; the agent reports conflicts rather than silently choosing a source.
- Estimates include engineering and testing but not organizational queue time unless stated.

### Principal risks

| Risk | Mitigation |
|---|---|
| Incomplete or stale evidence | Versioned citations, freshness checks, coverage report, human review |
| Prompt injection in source content | Treat content as data, isolate tools, enforce policy outside the model |
| Excessive connector permissions | Delegated identity, allowlists, read-only scopes, access audit |
| Large codebases overflow context | Specialist isolation, filesystem offloading, bounded structured findings |
| Confident but unsupported design | Claim/evidence validation and explicit uncertainty labels |
| Estimates appear authoritative | Ranges, assumptions, confidence, team calibration, approval gate |
| Cross-tenant or secret leakage | Tenant namespaces, redaction, encryption, retention, adversarial tests |
| Connector or model outage | Checkpoints, bounded retries, partial results, resume support |

## Definition of done

A run is complete only when:

- the story and acceptance criteria are testable;
- requested sources were searched or their access failures are reported;
- verified claims have valid, reviewable evidence references;
- repository and dependency impact is categorized by confidence;
- relevant API, data, event, infrastructure, configuration, security, rollout, and test sections are addressed or marked not applicable;
- the delivery estimate states scope, assumptions, range, and confidence;
- unresolved questions, conflicts, risks, and approval requirements are visible; and
- the final artifact passes schema, policy, citation, and redaction validation.

## Reference documentation

- [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- [Deep Agents context engineering](https://docs.langchain.com/oss/python/deepagents/context-engineering)
- [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
- [Deep Agents memory](https://docs.langchain.com/oss/python/deepagents/memory)
- [Deep Agents skills](https://docs.langchain.com/oss/python/deepagents/skills)
- [LangGraph repository](https://github.com/langchain-ai/langgraph)
