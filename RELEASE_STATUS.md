# 1.3.0-rc.1 — Route intelligence

Release candidate. Root JSON alias resolution, bounded route import graph and historical comparison are implemented. Real-world targeted validation uses a partial authorized snapshot; not a full application runtime audit. No claim of live database savings or full host compatibility. Independent security reassessment pending.

# SENTINEL release candidates — engineering report

## 1.2.0-rc.1 deep audit update

Adds deterministic operation-site inventory, explicit workload assumptions and forecasts, direct route/source coverage, opt-in existing root npm script receipts and individual risk register. 32 local tests passed (one optional browser skip), including actual successful and failing synthetic npm tests, workload arithmetic and known call-site fixtures. Local Chromium launch was attempted but the wrapper lacked its installed executable; the expanded browser fixture is covered by GitHub Actions. No production database access or live billing measurement, no actual Arena source available in this workspace, and no independent Snyk re-audit or live host activation verified.

## 1.1.1-rc.1 safety and freshness update

26 local tests passed; 1 optional browser test skipped. Four new tests cover recognized secret masking, sensitive path refusal, missing/out-of-range receipts and stale assessment/receipt rejection. The changes address the two reported Snyk concerns (W007 and W011); no independent rescanning result is claimed. Receipts are local audit metadata, not tamper-proof attestation, and masking is heuristic. The Arena application itself was not re-audited here. Runtime access and real host activation remain unverified.

## 1.1.0-rc.1 update

The adaptive workflow preserves the existing engine and adds invocation-first instructions, project scope, milestone progress, concise human reports and a bundled HTML template. Local suite: 22 passed, 1 optional browser test skipped. Synthetic tests verify frontend database exclusion, refusal to exclude detected database indicators, exclusion of installed agent folders, Next.js cookie path correction and rejection of static-only runtime claims. Host activation and full real-app runtime testing remain unverified.

The section below records the historical 1.0 RC validation; it is not a claim that the new milestone passed those same remote jobs.


Date: 2026-12-30. Status: 1.0.0-rc.1 on main; not a stable/certified release.
Original application scope: full-stack web apps, diagnostic only.

## Milestone history

| Version | Delivered | Local passing tests (optional browser skipped where applicable) | GitHub commit |
|---|---|---:|---|
| 0.3 | bounded quality metrics | baseline | a0287c7122030dbc3659b933b36817448b06b3ed |
| 0.4 | database cues and CI matrix correction | 8 | b70cc0ea07ea7c0123ff6a6651ca674685c5b798 |
| 0.5 | redacted security cues | 10 | 95ea91b1384a867f9275d1963da27652982356a0 |
| 0.6 | UI cues and authorized loopback browser probe | 12 | 3a8921f1871e816c9714afee6f3a4f9be9393c6a |
| 0.7 | feature, API/AI cues and cost calculator | 14 | 8138d2b18c5a44ad54d8a8dedb143198401eb013 |
| 0.8 | offline filtered dashboard and findings JSON | 15 | 3703795b107e4d05a6538ad31fa8d01233ef345a |
| 0.9 | portable installer and stricter release gate | 17 | eb53977782042baf87a104a2514d03f9c0108d55 |
| 1.0 RC | paired oracle and verdict regression tests | 19 | main |

All listed milestones were independently committed and published after local
regressions. GitHub Actions runs for 0.4–0.9 reported success. v0.8 had five
successful jobs including the Playwright Chromium fixture:
https://github.com/sg-surya/sentinel/actions/runs/52702923173
Local Chromium launch was blocked by a missing executable; the dedicated
remote browser job installed Chromium and reported success. The 1.0 RC local suite
ran 20 tests: 19 passed, 1 optional browser test skipped.

## What the deterministic benchmark tests

Two synthetic projects with a known route, server endpoint, SQL table; the
flawed fixture additionally has a secret literal, missing image alt and TODO.
Six independent assertions per fixture (12 total), source hash equality after
init/report, redaction, and INCONCLUSIVE without assessed evidence. The release
gate test separately supplies explicitly simulated evidence records, checks
unknown runtime -> INCONCLUSIVE, resolved fictional fixture -> GO CANDIDATE,
critical FAIL -> NO-GO, and rejects malformed evidence.

These are not real application security audits, not LLM accuracy evaluations,
and do not measure market superiority, recall across frameworks, or production
safety. No fabricated performance metrics or provider prices.

## Known limitations and stable release gates

- Heuristic static analysis, not AST/data-flow analysis; false positives and
  false negatives are expected. Scope excludes sensitive files and generated folders.
- Agent must reconcile inventory, run authorized tests and populate assessment.
  Structured evidence validation does not prove the evidence is true.
- Browser measures two viewports, no authenticated workflow or full accessibility
  conformance; local test only, constrained requests, no network sandbox guarantee.
- No live database query, dependency advisory lookup, active security scanning,
  automated deployment or code optimization. No actual pricing quotes.
- Codex CLI 0.172.0-alpha.2 was present. A smoke attempt on a disposable project
  using the installed skill and read-only sandbox failed during app-server state
  initialization (read-only filesystem). No agent response or activation was verified.
  Claude Code and Antigravity executables were unavailable.
- All three hosts need explicit activation and end-to-end evaluations in their
  installed versions. See COMPATIBILITY.md. Representative real applications,
  larger repositories and framework coverage remain pending.
- Existing public repository has no explicit license file. Public visibility is
  not equivalent to open-source licensing; owner must choose a license before
  granting redistribution rights.

See README.md for usage, ROADMAP.md, CHANGELOG.md, and
https://github.com/sg-surya/sentinel/actions for the current CI status.
