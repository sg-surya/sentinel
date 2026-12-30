# Portability and compatibility

One skill directory, valid name and description frontmatter, relative references,
and standard Python 3.9+ scripts. No host-specific tool declarations or hooks.
Read the [Agent Skills format](https://agentskills.io/home).

| Host | Project skill directory | Explicit activation | Validation |
|---|---|---|---|
| Claude Code | .claude/skills/sentinel | /sentinel | Documented layout; host execution not verified |
| Codex | .agents/skills/sentinel | $sentinel (or skill selection) | Documented layout; CLI attempt blocked by read-only state initialization |
| Antigravity | .agents/skills/sentinel | /sentinel | Documented layout; host execution not verified |

References: [Claude Code](https://code.claude.com/docs/en/skills),
[Codex workflow guidance](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex),
[Codex activation guidance](https://developers.openai.com/blog/eval-skills),
[Antigravity](https://antigravity.google/docs/skills/). Paths can change with host versions.

## Install

Clone or download this repository. From its root:

```sh
python tools/install.py --host claude --project /path/to/app
python tools/install.py --host codex --project /path/to/app
# Codex and Antigravity share the same project skill; install only once.
```

You can also copy only the sentinel directory into the correct host folder.
The installer refuses an existing target and symlink directories. It does not
install dependencies or modify agent settings. Restart/reload the host if needed.
Keep private .sentinel audit outputs out of version control.

## Manual integration smoke test

Open a disposable full-stack repo, activate SENTINEL explicitly, inspect whether
the host loads the skill and relative references, and allow only local diagnostic
commands. Confirm the run directory, 32 checks, eleven reports, dashboard and
source preservation. Record host version, permissions, success/failure and
limitations. Repeat separately on each host. A passing Python test alone is not
proof of host activation or agent behavior.
