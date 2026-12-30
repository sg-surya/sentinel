# SENTINEL

A portable agent skill for evidence-based production readiness diagnostics of full-stack web applications. Current development milestone: v1.0.0-rc.1.0, diagnosis only (not automated repair).

## Quick start

Prerequisite: Python 3.9+ for the deterministic scripts. No third-party Python packages are required.

Copy the **sentinel/** skill folder into the discovery directory of the applicable agent (check your installed host version):
- Claude Code: project `.claude/skills/`
- Codex and Antigravity: project `.agents/skills/`

Invoke SENTINEL explicitly (for example, `/sentinel` where supported, or ask your agent to use the SENTINEL skill). The skill guides the agent; it is not an independent AI model or security sandbox.

Standalone discovery:
```sh
python sentinel/scripts/sentinel.py init --root /path/to/project
```
Review the generated inventory and populate the assessment in the returned run directory. Render:
```sh
python sentinel/scripts/sentinel.py report --root /path/to/project --run RUN_ID
```
Open the resulting `dashboard.html`. Reports include eight domains plus discovery, summary and recommendations. Discovery and code-quality metrics are heuristic candidates (exact duplicate windows, resolved-import cycles and static usage gaps); scores exclude unverified checks and cannot override blockers. No application source changes in diagnostic mode. Do not commit private audit outputs.

## Development

```sh
python -m unittest discover -s tests -v
```

See [CHANGELOG.md](CHANGELOG.md) and [ROADMAP.md](ROADMAP.md). Host-specific runtime compatibility and external scanner integrations remain unverified. No guarantee of production safety or certification.

The dashboard includes local status, severity and text filters, project inventory,
domain scores, coverage, report links and machine-readable scores/findings JSON.
It does not send requests or modify the target application.

See [compatibility and installation](COMPATIBILITY.md) for host-specific commands
and the manual activation smoke test. The portable installer is optional.

**Release status:** 1.0 release candidate, not a completed stable certification.
See [release engineering report](RELEASE_STATUS.md) for evidence, benchmark scope,
remaining validation, and explicit limitations.
