# Portability and compatibility

One skill directory, valid name and description frontmatter, relative references,
and standard Python 3.9+ scripts. No host-specific tool declarations or hooks.
Read the [Agent Skills format](https://agentskills.io/home).

| Host | Project skill directory | Explicit activation | Validation |
|---|---|---|---|
| Claude Code | .claude/skills/sentinel | /sentinel | Local Skills CLI installation passed; host execution not verified |
| Codex | .agents/skills/sentinel | $sentinel (or skill selection) | Local Skills CLI installation passed; CLI activation blocked by read-only state initialization |
| Antigravity | .agents/skills/sentinel | /sentinel | Local Skills CLI installation passed; host execution not verified |

References: [Claude Code](https://code.claude.com/docs/en/skills),
[Codex workflow guidance](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex),
[Codex activation guidance](https://developers.openai.com/blog/eval-skills),
[Antigravity](https://antigravity.google/docs/skills/). Paths can change with host versions.

## Install

Use the standard Skills CLI from your target project:

```sh
npx skills add sg-surya/sentinel
```

Local-source discovery and installation with Skills CLI 1.13.1 were verified
for Claude Code, Codex and Antigravity, followed by installed-engine report
generation. Direct GitHub cloning was blocked by the test environment’s TLS
certificate chain, so remote installation is documented but not yet verified
there. No agent end-to-end activation is implied.

Alternatively, clone or download this repository. From its root:

```sh
python tools/install.py --host claude --project /path/to/app
python tools/install.py --host codex --project /path/to/app
# Codex and Antigravity share the same project skill; install only once.
```

You can also copy only the sentinel directory into the correct host folder.
The installer refuses an existing target and symlink directories. It does not
install dependencies or modify agent settings. Restart/reload the host if needed.
Keep private .sentinel audit outputs out of version control.

## One-command workflow

In the target project, type SENTINEL (or the slash command if supported). The agent should execute the entire permitted workflow without returning setup instructions, provide milestone updates, and link the generated report. This is a host-executed skill workflow, not an independent background daemon.

## Manual integration smoke test

Open a disposable full-stack repo, activate SENTINEL explicitly, inspect whether
the host loads the skill and relative references, and allow only local diagnostic
commands. Confirm the run directory, 32 check records, up to eleven applicable reports, dashboard and
source preservation. Record host version, permissions, success/failure and
limitations. Repeat separately on each host. A passing Python test alone is not
proof of host activation or agent behavior.
