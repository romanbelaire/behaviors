# Install this skill pack

Canonical pack root (do not move skills out of tree without updating this file):

```text
<repo>/agent-skills/
  behavior-interview/
  behavior-measure/
  behavior-report/
```

Each host discovers **one directory per skill** that contains `SKILL.md`. Symlink / junction (or copy) those three folders into the host path below. Relative paths in the skills assume the agent’s cwd is the `behavior-scan-trial` repo root.

## Local host paths (not committed)

Project install roots are **local machine state**:

| Host | Project path | Git |
|---|---|---|
| Cursor | `<repo>/.cursor/skills/<skill-name>/` | gitignored |
| Claude Code | `<repo>/.claude/skills/<skill-name>/` | gitignored |
| Codex | `<repo>/.agents/skills/<skill-name>/` | gitignored |

Windows junctions / Unix symlinks do not travel reliably through git. After clone, run the install script (or the manual steps below). Do **not** commit `.cursor/skills`, `.claude/skills`, or `.agents/skills`.

### Install script (preferred)

From the **repo root**:

```powershell
powershell -File agent-skills\install-skills.ps1
# optional: -Hosts cursor,claude,codex
```

```bash
bash agent-skills/install-skills.sh
# optional args: cursor claude codex
```

Default installs **all three** documented hosts (Cursor + Claude Code + Codex), matching research-tree parity. Unknown `-Hosts` / argv values **throw** — do not invent a discovery root.

## Known hosts

### Cursor

| Scope | Path |
|---|---|
| Project | `<repo>/.cursor/skills/<skill-name>/` |
| Personal | `~/.cursor/skills/<skill-name>/` |

Do **not** install under `~/.cursor/skills-cursor/` (Cursor-managed built-ins).

Example (project, from repo root, PowerShell):

```powershell
New-Item -ItemType Directory -Force .cursor\skills | Out-Null
foreach ($s in 'behavior-interview','behavior-measure','behavior-report') {
  $dest = ".cursor\skills\$s"
  if (Test-Path $dest) { throw "refusing to overwrite $dest" }
  New-Item -ItemType Junction -Path $dest -Target (Resolve-Path "agent-skills\$s")
}
```

Unix:

```bash
mkdir -p .cursor/skills
for s in behavior-interview behavior-measure behavior-report; do
  ln -s ../../agent-skills/$s .cursor/skills/$s
done
```

### Claude Code

| Scope | Path |
|---|---|
| Project | `<repo>/.claude/skills/<skill-name>/` |
| Personal | `~/.claude/skills/<skill-name>/` |

Same three folder names. Symlinks / junctions are supported. Do not name a skill folder `synced`.

### Codex (ChatGPT desktop / Codex CLI / IDE)

| Scope | Path |
|---|---|
| Project (preferred) | `<repo>/.agents/skills/<skill-name>/` |
| Personal (preferred) | `~/.agents/skills/<skill-name>/` |
| Legacy (still loads; prefer migrate) | `~/.codex/skills/<skill-name>/` or `<repo>/.codex/skills/` |

Codex scans `.agents/skills` from the launch cwd up to the repo root.

## Fail loud

If the host is not one of **Cursor**, **Claude Code**, or **Codex** above:

1. Stop. Do not invent an install path.
2. Say which host was named and that this pack has no documented discovery root for it.
3. Point at this file. Do not guess `.cursor/`, `.claude/`, or `.agents/` for an unnamed product.

If a skill folder is missing `SKILL.md` after install, stop and raise — discovery will silently skip it.

## After install

1. Open the repo as the agent workspace (`PYTHONPATH` includes `src`, or `python -m` from repo root with package installed).
2. Invoke **behavior-interview** (or ask for the sarcasm/guardrail template).
3. Runtime remains `python -m reasoning_cot.behaviors.*` — see [WIRING.md](WIRING.md).
