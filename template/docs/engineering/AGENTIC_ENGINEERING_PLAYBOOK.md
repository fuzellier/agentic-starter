# @@PROJECT_NAME@@ — Agentic Engineering Playbook

**Version:** generic edition from agentic-starter @@KIT_VERSION@@, adopted @@BOOTSTRAP_DATE@@.  
**Status:** proposed development approach. Beyond the decisions marked Agreed in §1 and the current autonomy level in §9, nothing in this document implies that a tool or practice is already in place. Revise it as decisions are made.

## 1. Intent and principles

The development environment should enable delegation of increasingly substantial units of work, with verifiable quality and sufficient visibility. The goal is useful autonomy, not the maximum number of agents or automation for its own sake.

Principles:
- Start simple, then improve the environment based on real difficulties.
- Distinguish product intent, decisions, specifications, tasks and implementation.
- Give agents the context, tools and success criteria they need; favor deterministic checks over textual reminders whenever possible.
- Prefer small, demonstrable vertical changes to technical layers developed in isolation.
- Favor cohesive modules and simple interfaces, without premature architecture for future versions.
- Let agents make reversible local decisions; reserve important trade-offs and sensitive operations for human approval.
- Retain evidence of completed work and make uncertainties explicit. A report stating that everything works does not replace tests or a demonstration.
- Product quality includes domain quality, not just software quality.

### Language convention

**@@ARTIFACT_LANGUAGE@@ is the working language for all project artifacts**: documents, specifications, ADRs, glossary, tickets, pull requests, commit messages, code identifiers, comments, tests, scripts, agent instructions, skills, prompts, evaluation rubrics, reports and handoffs. The owner may communicate in another language; when such a discussion leads to a persistent artifact, write that artifact directly in @@ARTIFACT_LANGUAGE@@, once, without a parallel translation. Product content whose language is part of the product, language examples and source quotations keep their own language. Preserve upstream tool and skill identifiers.

### Decisions and hypotheses

| Status | Items |
| --- | --- |
| Agreed | Claude Code for development; the repository as shared reference; a progressive, non-overengineered approach; all project artifacts in @@ARTIFACT_LANGUAGE@@. Stack-independent engineering baseline from agentic-starter @@KIT_VERSION@@ (@@BOOTSTRAP_DATE@@): pre-commit hooks with gitleaks secret scanning, a minimal GitHub Actions CI, Dependabot, a fail-closed Claude Code git guardrail and permission rules; see `README.md`. Automated testing and CI as engineering principles. |
| Preferred, to confirm | Versioned Markdown, feature-oriented workflow, human validation at important gates. |
| Open | Product scope, stack, exact repository structure, hosting, data model, stack-specific test and CI tooling, costs, permissions beyond the baseline, publication arrangements and automation level beyond the current autonomy level (§9). |
| Outside initial commitment | Custom orchestrator, long-running autonomous loops, systematic multi-agent execution, distributed infrastructure and autonomous production deployment. |

## 2. Organization of work

| Actor | Mission |
| --- | --- |
| Human — Product & Engineering Lead | Vision, priorities, structural trade-offs, supervision, product acceptance and authorization of sensitive operations. |
| Claude — Advisor (optional) | High-level advice: next step, skill selection, architecture, trade-offs, validation strategy and harness improvement. Does not replace Claude Code for execution. |
| Claude Code — Builder | Repository exploration, specifications, tickets, local design, implementation, tests, diagnosis, review and integration within the authorized scope. |
| Optional subagents | Targeted tasks, research, isolated development or independent review, according to actual need. |

The repository, rather than chat histories, is the shared source of truth. An advisor outside the repository must not assume it has the latest files: provide a focused snapshot (commit, issue, ADR, diff, test results, question to resolve). Never transfer secrets or unnecessary user data.

Daily loop: reflect → make trade-offs → delegate to Claude Code → verify the result → capture lessons where useful. Once a process is sufficiently proven, integrate it into instructions, skills or the harness so that it does not need to be explained again.

## 3. Phase 0 — after the baseline

The engineering baseline is in place. Before full implementation, establish only what the first increment requires:

1. Clarify the product intent and the decisions the first increment needs. Use `wayfinder` if several decisions are interdependent, and `grill-with-docs` for a focused question. Record useful ADRs without turning future ideas into constraints.
2. Scaffold the stack once it is decided: minimal runnable application, locked dependencies, configuration, `.env.example` without secrets, demonstration data and initial tests.
3. Extend the harness to the stack: verifiable commands, lint/type checks, tests and CI.
4. Specify and build a first vertical slice, end to end.
5. Hold an initial retrospective on setup difficulties, context quality and avoidable human interventions.

A fresh clone must be preparable and runnable using verified instructions. Agents must know where to find the vision, decisions, backlog and verification commands. Do not create empty folders, a complex monorepo or multiple services to anticipate the roadmap.

## 4. Skills — a toolbox, not a mandatory checklist

The project-local skills come from https://github.com/mattpocock/skills at the revision recorded in `skills-lock.json`. Verify the `SKILL.md` files before relying on a skill; do not invent a command or assume a skill is installed. Respect invocation restrictions: user-invoked skills are typed by the human and are not chained automatically. `ask-matt` helps select the right skill.

### 4.1 Clarification and design

| Skill | Question addressed | Proposed use |
| --- | --- | --- |
| `setup-matt-pocock-skills` | How do we configure the repository to use these skills? | Once at startup, for task tracking and documentation conventions. |
| `wayfinder` | Which decisions must be resolved to tackle a complex problem? | Map interdependent decisions, often over several sessions. |
| `grill-me` / `grilling` | Is the idea clear and sufficiently mature? | In-depth interview without a specific domain documentation need. |
| `grill-with-docs` | Are we aligned on what we are building? | Interview with updates to domain references and structural decisions. |
| `domain-modeling` | Are concepts and their relationships coherent? | Shared vocabulary, glossary and ADRs where relevant. |
| `research` | What must we know to make a decision? | Documented research on options and constraints. |
| `prototype` | Does the hypothesis hold up in practice? | Rapid experimentation; prototype code is not production code. |
| `to-questionnaire` | What do we need from someone else? | A questionnaire aimed at the gap. |

### 4.2 Specification, decomposition and execution

| Skill | Responsibility | When to choose it |
| --- | --- | --- |
| `to-spec` | Expected behavior, acceptance criteria, decisions and exclusions. | A significant feature requiring agreement on the outcome. |
| `to-tickets` | Verifiable vertical slices and dependencies. | Work large enough for multiple tickets or sessions. |
| `implement` | Execute a unit of work with checks, tests, review and corrections. | Primary initial mode, single main agent. |
| `implement-spec` | Orchestrate a spec made of tickets and dependencies. | Large, parallelizable features, once the harness is proven. |
| `tdd` | Red → Green → Refactor around verifiable behavior. | Discipline used during implementation. |

`implement` and `implement-spec` are alternative execution modes; do not chain them mechanically. A trivial change may dispense with a spec and tickets.

### 4.3 Quality, maintenance and learning

| Skill | Focus |
| --- | --- |
| `codebase-design` | Modules that encapsulate complexity behind clear interfaces. |
| `code-review` | Changes, standards and compliance with the spec; independent review where possible. |
| `diagnosing-bugs` | Reproduce, hypothesize, fix the root cause, add a regression test. |
| `improve-codebase-architecture` | Occasional structural audit, not a redesign for every feature. |
| `retro` | Why a session struggled, and how to improve the agent environment. |
| `writing-for-agents` | Clear, usable instructions, skills and documentation. |
| `triage`, `handoff`, `pr`, `wizard`, `teach`, `wait-what` | Issue qualification, context transfer, PR evidence, human-only steps, learning, re-explaining. |

## 5. Feature lifecycle

```text
Human intent / priority
  → Clarification and exploration (if necessary)
  → Spec and tickets (according to size)
  → Gate 1: agreement on scope and acceptance criteria
  → Implementation ↔ tests ↔ diagnosis / corrections ↔ review
  → Gate 2: demonstration and product acceptance
  → Authorized integration / delivery
  → Retro when useful lessons emerge
```

| Phase | Agent work | Human involvement |
| --- | --- | --- |
| Intent | Restate the problem and check product alignment. | Define what, why and priority. |
| Discovery | `grill-with-docs`, focused research/prototype, explain alternatives. | Decide questions that materially affect the product. |
| Specification | `to-spec`: behavior, edge cases, test strategy, exclusions. | Validate scope and important criteria. |
| Decomposition | `to-tickets` if necessary: vertical slices, dependencies, checks. | Delegate details once scope is approved. |
| Implementation | `implement` or `implement-spec`, TDD, verification, correction and review. | On exception or substantial change. |
| Acceptance | Demonstration, diff, tests, limitations and residual risks. | Accept or request a correction. |
| Delivery | Integration, CI, documentation, authorized deployment. | Authorization according to risk; production under human control. |
| Learning | `retro` if useful; propose a concrete improvement. | Select improvements worth their cost. |

For a small, explicit change: brief/ticket → `implement` → appropriate checks and review → authorized integration. Do not multiply documents or approval meetings for a local fix.

## 6. Execution loops

### Loop 1 — Behavior (TDD)

Write a useful test that fails for the right reason, implement the minimum to make it pass, then refactor without changing behavior. Adapt the discipline for non-behavioral work.

### Loop 2 — Ticket

Read ticket and context → verify initial state → implement → run checks → diagnose and correct → review → report and update ticket state. Do not change a test or acceptance criterion merely to conceal a failure.

A loop must be bounded: define scope, budget (time/cost/attempts), permissions and stop conditions at launch. Stop when agreed criteria and checks are satisfied, or escalate a blocker after repeated failures, an unresolved structural decision, missing permissions or divergence from the spec.

### Loop 3 — Orchestrated feature

Once tickets are autonomous and verifiable, an orchestrator can select unblocked tickets, assign them to subagents with fresh context, use isolated worktrees, integrate results and rerun checks on the whole. Parallelize only sufficiently independent tasks. Local validation does not guarantee global coherence: run the relevant suite on the integrated branch.

### Loop 4 — Harness improvement

Execute → observe difficulties → identify the cause → choose a targeted improvement → experiment → verify its effect on subsequent sessions.

| Observation | Potential improvement |
| --- | --- |
| The agent forgets a check. | Mandatory check in CI or a `check` command. |
| A domain concept is misinterpreted. | Glossary or behavior example. |
| Files outside scope are modified. | Explicit boundaries and diff inspection. |
| An interface is declared functional without testing. | Browser access and an end-to-end test. |
| Context is lost between sessions. | Up-to-date ticket, handoff, versioned decision. |
| A design problem repeatedly occurs. | Targeted standard or architecture test if justified. |

## 7. Engineering harness: the useful minimum

Context = what an agent must know; skills = how to conduct a category of task; tools = what it can do; harness = how its execution is constrained and checked; evaluations = how results are assessed; CI/CD = how changes are reproducibly integrated and delivered. Skills do not replace these mechanisms.

Hooks, permission rules or scripts can enforce recurring checks; verify their current behavior before relying on them (`docs/engineering/harness-testing.md`). Do not broadly authorize all operations to facilitate autonomy. No real secrets in fixtures or logs; require approval for destructive operations, sensitive changes, unexpected spending, irreversible migrations, access to external systems or production. Review should not consist solely of an agent rereading its own output with the same context; favor independent review when risk justifies it.

Stack-specific commands (`setup`, `lint`, `typecheck`, `test`, `check`, …) are defined once the stack is chosen. Document prerequisites, expected outputs and errors. Do not claim to have performed a check that was not run.

### 7.2 Adaptable Definition of Done

- Approved acceptance criteria are satisfied; exclusions respected.
- Relevant tests exist and pass; required static checks and build/CI pass.
- User behavior is verified in a real environment when necessary, with proportionate evidence.
- Relevant errors, edge cases and regression risks are addressed.
- The diff remains within authorized scope; no concealed unrelated changes.
- Structural decisions and useful documentation changes are recorded.
- Necessary review is performed, blocking issues resolved; remaining risks and unperformed checks are disclosed.
- Domain-specific quality criteria, once defined, are verified. Passing software tests is not evidence of domain quality.

## 8. Domain quality

Not defined yet. When the product is defined, record here the domain quality criteria that software tests cannot establish, how they are evaluated (reference corpus, rubric, expert review) and any project-specific skills they justify. Write a skill only when repetition justifies it; prefer a test, script or CI rule to redundant instructions.

## 9. Autonomy trajectory and supervision

**Current level: 1 — Guided Agentic Coding** (since @@BOOTSTRAP_DATE@@). This line is the canonical record of the current level. Only the owner approves an increase; update this line when they do. Bypass-permissions mode is not used for ordinary development in the owner's personal environment; it is reserved for isolated environments. Reconsider OS-level sandboxing before real application secrets or unattended agent execution.

| Level | Proposed practice | Condition for advancement |
| --- | --- | --- |
| 1 — Guided Agentic Coding | One main agent, explicit skills, close supervision. | Reproducible setup and first validated slices. |
| 2 — Autonomous Ticket Execution | Approved tickets, autonomous implementation and fixes, review and evidence. | Sufficiently reliable acceptance criteria and checks. |
| 3 — Feature-level Orchestration | Subagents, worktrees, dependency graph, progressive integration. | Independent tickets and controlled integration. |
| 4 — Bounded Agent Loops | Longer executions, renewed context, budget and iteration limits. | Objective checks, persistent state, safe stop. |
| 5 — Continuous Improvement | Regular session evaluation and harness adaptation. | Improvements justified by results. |

Do not introduce long-running loops before establishing verifiable success conditions and spending/iteration limits; a loop that cannot recognize failure amplifies mistakes. Avoid writing a custom orchestrator if Claude Code and skills already cover the need. Increasing autonomy must not remove visibility into diffs, issues, checks and risks.
