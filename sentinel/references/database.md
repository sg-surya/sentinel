# Database engineering
Identify providers, configured clients, migrations, schemas, tables/collections, relationships, constraints, RLS/rules, indexes, transactions, connection management, pagination, backup/restore and retention. For Firebase examine rules and emulator tests; for Supabase/Postgres examine migrations/RLS, query patterns, tenant constraints and indexes. Static source is not proof of live schema or query plans. No production database access by default. Use disposable local/staging fixtures and EXPLAIN only if approved; do not run migrations against real data. Describe current vs proposed data model and workload assumptions; never recommend indexes blindly.


Use inventory.json database_candidates for declared SQL columns, constraints, Prisma fields, migration paths, RLS/transaction markers, query sites and related indexes/policies. Reconcile migration order and actual schema before concluding a constraint is absent. Query-limit/filter hints are local lexical markers and do not establish execution behavior. Test RLS or rules using approved disposable fixtures and separately record denied/allowed roles. Document unknown backup/recovery evidence.

## Operation and consumption audit

Read [deep review](deep-review.md) for per-file operation candidates and explicit workload assumptions. Map operation sites to actual entry paths, review duplicate fetches, listeners/reconnects, per-user fan-out, write frequency, atomic increments, batching, cache hits and invalidation, and index cardinality. Compare current versus proposed document operations per journey only with an explicit evidence basis. Actual database reads/writes and billing require authorized telemetry or isolated measurement; no live provider access by default.
