# Deep audit protocol

The 32 checks are score buckets, not the limit of the audit. Audit each applicable risk, not one finding per bucket.

## Plan and investigate

1. Read candidate counts, source file list, operation hotspots, route/endpoint list, integration details and declared scripts. Do not load all raw inventory into the model if the host can query JSON locally. Inspect relevant bounded excerpts of each route/handler and its important shared dependencies. Trace public/auth/admin boundaries, input -> API -> database/SDK -> response and critical error paths. Record direct file evidence per route; a shared layout alone is not route proof. Mark uninspected routes and untested journeys separately.
2. Prioritize by risk and actual code: large modules, duplicated windows, cycles, unresolved imports, unsafe sinks, unbounded query candidates, writes/read-modify-write loops, listeners, cache and retries, API timeout candidates, TODOs and fallback responses. Review related file and line evidence before confirming. Investigate secondary components and cross-cutting services rather than only entry points.
3. Use the operation inventory (deep_operations) to triage database and HTTP call sites by file, scope and direct route association. Review each operation-heavy file: call graph, query shape and bounds, per-document vs query count, request fan-out, listeners and unsubscribe, transactions, repeated expressions, cache invalidation and tenant isolation. Distinguish application-or-unknown from tests and operational scripts. For SQL check joins, indexes and actual query plans only in permitted disposable fixtures. For Firestore include initial/reconnect listener snapshots, SDK cache behavior, document count, transaction retries and write amplification; never equate one SDK call to one billed read or write.
4. Trace resource-heavy user journeys and identify repeated client/server requests, serialization overhead, loading, client bundle and dependencies, asset sizes, caching, network timeout/retry behavior and AI usage where applicable. No invented latency, token count, database usage or cost. If runtime is unavailable, provide source-backed candidates, missing measurement plan and specific target metric.
5. Record actual code defects individually. Do not repeat the same underlying problem in separate findings (link the primary check to it). Clearly separate known deficiencies from review candidates. For runnable checks read the execution plan and follow [production](production.md). Do not mark a configured test suite as run.

## Structured risk register

Populate assessment.json detailed_findings with independent records. Each requires:
- id: unique F- identifier, check_id: relevant registry check ID
- status: CONFIRMED or SUSPECTED; severity: critical/high/medium/low/info
- title, observation: specific behavior and location, not generic checklist text
- impact: user, cost, reliability, security or maintenance consequence
- recommendation: precise replacement approach, constraints, migration/trade-offs
- verification: test or metric that would demonstrate improvement
- evidence: method + reference; use current-run source_inspection receipts for source claims.

Example shape (fictional, not a finding about the target):

    {"id":"F-db-01","check_id":"DAT-02","status":"SUSPECTED","severity":"medium","title":"Repeated query candidate","observation":"Two calls may retrieve the same collection in one journey.","impact":"Potential repeated document reads.","recommendation":"Verify shared query inputs and consider request deduplication with tenant-scoped cache keys.","verification":"Measure document reads per repeated synthetic journey before and after change.","evidence":[{"method":"source_inspection","reference":"src/example.ts:20-24"}]}

Populate the register for distinct problems actually found; never invent findings to reach a count. Avoid raw credentials, PII, production request bodies and user-submitted content.

## Workload model

Optional assessment.json workload_scenarios accepts up to 100 explicit journeys. Use only defensible per-invocation **document** read/write counts (not static SDK site counts), known traffic assumptions, and clearly label modeled savings. Use an authorized isolated emulator or user-provided sanitized measurement; if actual workload is unknown, leave empty and explain how to measure. Never contact a production provider or read billing credentials to estimate.

    {"journey":"Dashboard","basis":"ESTIMATED","assumptions":"Hypothetical workload: one bounded query returns five documents per visit; verify in emulator.","daily_sessions":100,"invocations_per_session":1,"current":{"reads":5,"writes":0},"proposed":{"reads":2,"writes":0}}

When supplied by the user, basis USER_SUPPLIED_MEASUREMENT also needs a sanitized measurement_reference. Proposed counts are always modeling, not observed savings. No aggregate sum across overlapping journeys by default. Report daily and 30-day estimates; provider-specific quotas, pricing, minimum charges and indexing require separate verified inputs.

## Completion criteria

- Report scope and unscored domains, direct route coverage, distinct reviewed source files/lines, and actual execution results independently.
- Explain confirmed risks with evidence and specific repair targets; include suspected signals and what would confirm them.
- Supply the operation intelligence, workload (or honest not-verified status), execution and risk-register reports. Confirm no source files modified.
- Keep the final chat summary concise: verdict, evidence coverage, top fixes, exact dashboard location; the dashboard and Markdown contain depth.

## Route reachability and history

Read deep_operations.route_operation_candidates. Inspect shared operation modules for critical journeys; prioritize indirect hotspots. Counts are unique lexical call sites per reachable file, not execution traces. Do not sum across routes. Aliases use explicit root strict-JSON paths; inherited configs and dynamic imports may be missed. Review unresolved edges and truncated graphs. Compare prior completed run using reports/15-comparison.md when present. Never treat analyzer-version differences, missing evidence, or static counts as fixes or runtime savings. Keep all historical runs intact.
