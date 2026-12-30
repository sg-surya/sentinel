<div align="center">

# SENTINEL

### The Release Engineering Team for your coding agent.

**Build with AI. Ship with evidence.**

Turn a full-stack web application into a structured, evidence-based production-readiness audit — before you deploy.

[![Tests](https://github.com/sg-surya/sentinel/actions/workflows/tests.yml/badge.svg)](https://github.com/sg-surya/sentinel/actions/workflows/tests.yml)
[![Version: 1.3.0-rc.1](https://img.shields.io/badge/version-1.3.0--rc.1-2563eb)](RELEASE_STATUS.md)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB)](#quick-start)
[![Agent Skills](https://img.shields.io/badge/format-Agent%20Skills-0d9488)](https://agentskills.io/)

**8 engineering domains · 32 checks · up to 15 Markdown reports · 1 HTML dashboard**

[Quick start](#quick-start) · [What it audits](#what-sentinel-audits) · [Example](#example-output) · [How it works](#how-it-works) · [Roadmap](ROADMAP.md)

</div>

---

## Why SENTINEL?

AI coding agents make it easy to build an application. Knowing whether that application is ready for real users is a different engineering problem.

SENTINEL is a portable [Agent Skill](https://agentskills.io/) that guides your coding agent through the release-engineering process. It combines a local Python diagnostic engine with structured review instructions, evidence validation, coverage tracking, reporting and release gates.

- **Understand the application first:** map routes, endpoints, dependencies, integrations and data models before evaluating readiness.
- **Audit instead of guessing:** require evidence for assessed checks and explicitly report what remains unverified.
- **Prioritize the work:** separate confirmed release blockers from recommendations and incomplete coverage.
- **Preserve your code:** diagnosis is the default; no automatic code changes, deployments or dependency installation.

> [!IMPORTANT]
> SENTINEL is a **release candidate (v1.3.0-rc.1)**, not a production safety certification or an autonomous penetration-testing tool. The agent reviews the inventory, gathers permitted evidence and completes the assessment. Static candidates alone are not confirmed defects. New audits require current-run source inspection receipts for source-based claims. Credential triage is scanner-only and browser review is restricted to authorized synthetic local fixtures. Redaction is heuristic, and the independent skills.sh/Snyk reassessment is pending.

## Quick start

**Requirements:** An Agent Skills-compatible coding agent, Python 3.9+ for the diagnostic engine, and Node.js/npm if using the Skills CLI. The core Python engine uses only the standard library.

### 1. Install in your project

Open a terminal in the application you want to audit:

```bash
npx skills add sg-surya/sentinel
```

Choose your agent in the installation menu. For an explicit installation target:

| Agent | Install command | Invoke |
| :--- | :--- | :--- |
| Claude Code | `npx skills add sg-surya/sentinel --skill sentinel -a claude-code -y` | `/sentinel` |
| Codex | `npx skills add sg-surya/sentinel --skill sentinel -a codex -y` | `$sentinel` or select the skill |
| Antigravity | `npx skills add sg-surya/sentinel --skill sentinel -a antigravity -y` | `/sentinel` where supported |

For user-wide installation rather than a single project, add `-g` to the Skills CLI command.

Review any skill before installing it. Skills run with the permissions of your agent. See the [official Skills CLI](https://github.com/vercel-labs/skills) for installation and update options, and [compatibility notes](COMPATIBILITY.md) for tested layouts and validation limits.

### 2. Ask your agent to run SENTINEL

Open the target application in your agent and type **SENTINEL** (or `/sentinel` where the host supports it). The skill directs the agent to begin immediately, execute its internal steps, give milestone updates, and deliver the dashboard without asking you to run Python or fill JSON. For a more explicit request:

```text
Use SENTINEL to audit this application for production readiness.
Run in diagnostic mode. Map the application, investigate the
eight engineering domains, and produce an evidence-based dashboard
with prioritized recommendations. Do not modify application code.
```

Use the invocation style supported by your installed agent. Allow only actions appropriate to your project; permissions may be needed for builds, runtime testing or browser measurements.

### 3. Open the report

The agent should return the generated report directory. Open `dashboard.html` in your browser to view scores, coverage, blockers, findings and links to all reports.

New in v1.2: operation-level database/HTTP call-site inventory, workload modeling with explicit assumptions, file/line inspection coverage, opt-in npm script receipts and a separate detailed risk register. No separate dashboard server is required. A fixed, bundled dashboard template is used for every run; raw evidence stays in JSON rather than being duplicated in the human reports. Unneeded domains are excluded only after justified scope confirmation by the agent.

<details>
<summary><strong>Alternative: install from a local clone</strong></summary>

If the direct Skills CLI installation fails, clone or download the repository, then install from its local path:

```bash
git clone https://github.com/sg-surya/sentinel.git
npx skills add ./sentinel --skill sentinel
```

Alternatively, from the cloned repository:

```bash
python tools/install.py --host claude --project /path/to/app
python tools/install.py --host codex --project /path/to/app
```

Install only once for Codex and Antigravity if they share the project-level `.agents/skills/sentinel` folder. You can also copy the inner `sentinel/` skill directory manually into the appropriate agent skill directory. The Python installer refuses to overwrite an existing installation.

</details>

## What SENTINEL audits

Discovery is performed before the eight engineering domains. SENTINEL collects candidate application structure, page routes, server endpoints, dependency manifests, database entities, SDK integrations, HTTP calls, resolved local imports and existing tests. The agent reconciles these candidates with the actual application.

| Domain | Engineering focus |
| :--- | :--- |
| **01 · Code Quality & Architecture** | Source organization, duplication, reuse, circular imports, maintainability and dependency usage. |
| **02 · Database Engineering** | Schema, relationships, integrity constraints, query bounds, indexes, transactions and migration/recovery evidence. |
| **03 · Security & Authentication** | Authentication and authorization, tenant isolation, redacted secret candidates, session and request protections. |
| **04 · UI/UX & Accessibility** | Responsive routes, forms, accessible markup, navigation and loading/error states. |
| **05 · Performance & Resource Efficiency** | Resource and rendering review; optional measurements in an authorized local browser environment. |
| **06 · Functionality & Feature Integrity** | Feature journeys, placeholders, mock behavior, persistence and failure handling evidence. |
| **07 · API, AI Integration & Cost** | External APIs, AI providers, response validation, timeout/retry handling and assumption-based token-cost estimation. |
| **08 · Deployment, Testing & Reliability** | Test, build, deployment, rollback, monitoring and recovery evidence. |

The [check registry](sentinel/assets/checks.json) defines 32 checks. Domain-specific review instructions live in [references](sentinel/references/).

## How it works

```mermaid
flowchart TD
    A["Invoke SENTINEL"] --> B["Discover application structure"]
    B --> C["Reconcile pages, APIs, features and data"]
    C --> D["Review eight engineering domains"]
    D --> E["Record evidence and unknowns"]
    E --> F["Validate assessment and apply release gates"]
    F --> G["Generate HTML, Markdown and JSON reports"]
    G --> H["Return blockers and prioritized recommendations"]
```

### Evidence before scores

The Python engine finds static candidates and validates the assessment format. Your coding agent interprets the project, reviews relevant evidence and assigns appropriate check statuses.

| Status | Meaning |
| :--- | :--- |
| `PASS` | The check is assessed and recorded as satisfied. |
| `FAIL` | Evidence indicates a failed check. |
| `PARTIAL` | The check is assessed but not fully satisfied. |
| `NOT_VERIFIED` | There is insufficient evidence. |
| `BLOCKED` | A required action or environment is unavailable. |
| `NOT_APPLICABLE` | The agent justifies why the check does not apply. |

The health index and verification coverage are separate. Domain health scores use assessed checks only (PASS = 1, PARTIAL = 0.5, FAIL = 0). Overall health is the mean of scored domains; coverage is the fraction of applicable checks that have been assessed. No health score is assigned when no checks have been assessed.

### Release gates

| Verdict | Interpretation |
| :--- | :--- |
| **NO-GO** | A mandatory check failed or a critical failure was recorded. |
| **INCONCLUSIVE** | Mandatory, discovery or feature evidence is missing, or no checks were assessed. |
| **REVIEW REQUIRED** | Other assessment gaps or non-blocking failures remain. |
| **GO CANDIDATE** | Configured checks and required coverage meet the diagnostic gate; human approval is still needed. |

A high score cannot override a release blocker. SENTINEL does not certify that an application is secure or production-ready.

## Example output

The following is an **actual engine result from a small synthetic fixture**, not a production application audit. The fixture includes a React route, Express endpoint, SQL table, image missing alternative text and a TODO. No application was started and no check evidence was supplied.

```text
Route candidates       1
Endpoint candidates    1
Database entities      1
Missing image alt      1 candidate
Placeholder            1 candidate

Release verdict        INCONCLUSIVE
Health index           Unscored
Verification coverage  0%
Unassessed checks      32
```

This is intentional: finding source patterns does not prove that the rest of the application works or is safe. The agent must reconcile the discovery and complete the assessment before scores can be assigned.

### Report bundle

Each run writes a fresh local directory, preserving previous audit runs:

```text
.sentinel/
└── runs/
    └── <run-id>/
        ├── inventory.json
        ├── assessment.json
        └── report-<id>/
            ├── dashboard.html
            ├── scores.json
            ├── findings.json
            └── reports/
                ├── 00-project-discovery.md
                ├── 01-code-quality.md
                ├── 02-database-engineering.md
                ├── 03-security-audit.md
                ├── 04-ui-ux-audit.md
                ├── 05-performance-audit.md
                ├── 06-functionality-audit.md
                ├── 07-api-ai-cost-audit.md
                ├── 08-production-readiness.md
                ├── 09-executive-summary.md
                └── 10-recommendations.md
```

The HTML dashboard uses the bundled design template and is self-contained with status, severity and text filters, per-domain scores and coverage, project inventory, findings and report links. JSON output supports follow-up analysis; Markdown output is suitable for an engineering review.

## Architecture

SENTINEL separates the agent workflow from the deterministic engine and its reference material. The agent loads only the relevant domain guides when needed.

```text
sentinel/
├── SKILL.md           # Agent entry point and safety contract
├── assets/
│   ├── checks.json   # Engineering checks and mandatory gates
│   └── dashboard.html # Fixed offline report template
├── references/       # Discovery, scoring and domain playbooks
└── scripts/
    ├── sentinel.py   # Inventory, validation, scoring and reporting
    ├── discovery.py  # Application structure and integration cues
    ├── scope.py      # Conservative project profile
    ├── dashboard.py  # Safe template rendering
    ├── quality.py    # Duplication and import graph metrics
    ├── database.py   # Schema and query candidates
    ├── security.py   # Redacted static security cues
    ├── safe_source.py   # Bounded, redacted source excerpts
    ├── browser_probe.py # Optional local browser measurements
    └── features.py   # Feature and API/AI review cues
```

<details>
<summary><strong>Advanced: standalone Python engine</strong></summary>

From the repository root, initialize the inventory and assessment:

```bash
python sentinel/scripts/sentinel.py init --root /path/to/app
```

Review the paths printed by the command and complete the generated `assessment.json` using verified evidence. Then generate the reports for that run ID:

```bash
python sentinel/scripts/sentinel.py report --root /path/to/app --run RUN_ID
```

Replace `RUN_ID` with the ID emitted during initialization. When installed as a skill, use the corresponding installed script path. A source fingerprint helps detect stale assessments; changed source requires a new audit. Rendering an unassessed template produces an INCONCLUSIVE verdict.

The optional `verify`, `browser` and `cost` subcommands are documented by `python sentinel/scripts/sentinel.py --help`. Verification runs existing reviewed root npm scripts only in authorized, independently isolated disposable workspaces; it is not a sandbox. Browser measurements require a disposable local synthetic fixture without external/user-submitted content, explicit authorization and separately available Playwright/Chromium; cost estimates require user-supplied figures and are not live provider prices.

</details>

## Compatibility and verification

| Environment | Installation | Agent activation |
| :--- | :--- | :--- |
| Claude Code | Local Skills CLI smoke test passed | Not verified end-to-end |
| Codex | Local Skills CLI smoke test passed | Attempt blocked by read-only state initialization |
| Antigravity | Local Skills CLI smoke test passed | Not verified end-to-end |

**Verified release-candidate evidence:**

- **32 local tests passed**, with one optional browser test skipped (1.2 RC).
- **5/5 GitHub Actions jobs passed for 1.0 RC**: four Windows/Linux and Python version combinations, plus actual Playwright Chromium integration ([CI run](https://github.com/sg-surya/sentinel/actions/runs/52703360282)).
- **12/12 expected inventory assertions passed** across two synthetic fixtures; source preservation, redaction and release gates also covered by regressions.
- Skills CLI **1.13.1** discovered the skill and installed it from a local repository for all three agents; the installed engine generated an HTML dashboard.
- Direct installation from GitHub was attempted but blocked by the test environment's TLS certificate chain; it has not yet been verified from that environment.

These checks establish specific tested behaviors, not comprehensive accuracy across frameworks or actual host activation. See [release evidence](RELEASE_STATUS.md) and [compatibility details](COMPATIBILITY.md) for scope.

## Safety, privacy and limitations

- **Diagnostic by default:** no application edits, deployment, dependency installation or optimization without a separate authorized workflow.
- **Evidence is local:** audit outputs may contain project paths and sensitive architectural details. Keep `.sentinel/` out of public repositories and review reports before sharing.
- **Redaction:** secret candidates are recorded without literal values where supported. Treat generated reports as potentially sensitive; redaction is not a guarantee.
- **Static analysis is heuristic:** distinguish candidates from verified findings. SENTINEL does not perform live database queries, full dependency-advisory scanning, penetration tests or comprehensive accessibility conformance checks.
- **Runtime actions require permission:** builds, local services and browser tests can execute application code; use an authorized, disposable test environment.
- **No certification:** assess the findings with the responsible engineering team before releasing real software.

## Development

```bash
git clone https://github.com/sg-surya/sentinel.git
cd sentinel
python -m unittest discover -s tests -v
```

The standard regression suite has no third-party Python dependency. Optional browser integration is exercised in CI with Playwright and Chromium. For changes to the skill, keep the entry point concise, reference paths portable, and preserve evidence requirements and release gates.

| Resource | Purpose |
| :--- | :--- |
| [SKILL.md](sentinel/SKILL.md) | Agent workflow and permissions contract |
| [Compatibility](COMPATIBILITY.md) | Installation and validation guidance |
| [Release status](RELEASE_STATUS.md) | Engineering verification and remaining gates |
| [Changelog](CHANGELOG.md) | Version history |
| [Roadmap](ROADMAP.md) | Completed milestones and stable-release requirements |
| [GitHub Actions](https://github.com/sg-surya/sentinel/actions) | Automated test results |

For bug reports, include the host version, project stack, sanitized reproduction steps, observed behavior and expected behavior. Never attach credentials or unreviewed private project reports.

## Release and licensing

Route-level operation intelligence now traces explicit root TypeScript/JavaScript path aliases and bounded transitive imports. Reachable call sites are not executed calls or billing measurements. Prior completed runs are preserved and automatically compared; cross-engine score deltas are withheld.

Current release candidate: **v1.3.0-rc.1** on the main branch. Real-world application validation and complete cross-host activation remain stable-release gates. The repository is public; an explicit redistribution license has not yet been selected.

---

<div align="center">

**SENTINEL** · Built for developers who want to ship with confidence, not assumptions.

[Repository](https://github.com/sg-surya/sentinel) · [Issues](https://github.com/sg-surya/sentinel/issues) · [Roadmap](ROADMAP.md)

</div>
