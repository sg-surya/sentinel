# Deployment, testing and reliability
Inspect build scripts, lockfiles, CI, environment separation, deployment files, health checks, logging redaction, recovery, rollbacks and docs. Run trusted approved tests/build in isolated local environment; capture actual results with version and command. Do not install dependencies or deploy. Check failure/recovery, timeouts, duplicate events, migration compatibility and operational owner. Distinguish local pass from staging/production evidence. Never infer recovery readiness from existence of backup config.

## Optional verified execution

The inventory lists existing root npm scripts for lint, typecheck, test and build. Review the package manifest, lifecycle hooks, configs and scripts for filesystem, service or network side effects before requesting authorization. Only use the runner in a trusted, disposable and independently isolated local workspace with synthetic data, no secrets, no production connections, and already installed tools. The user must authorize these commands; do not install tools or run application code automatically. Execute the accepted commands yourself:

    python <skill-dir>/scripts/sentinel.py verify --root <project> --run <run-id> --check test --authorized-local

Replace test with an allowed declared script from the plan. The runner records exit code, duration and current-run ID, discards child text output, reduces inherited environment values, and sets a bounded timeout. It is NOT a filesystem/network sandbox; detached children can escape best-effort cleanup. Do not use this to run untrusted projects or start servers. A successful exit is not proof of test quality, coverage or deployment. A failed build/test is a release blocker until reconciled. If execution is disallowed, use static evidence and mark unverified; unsupported package managers require individually authorized host-native verification and labeled agent-reported evidence.
