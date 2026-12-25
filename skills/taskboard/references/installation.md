# Install or initialize Taskboard

Read this only on explicit installation/initialization requests, or when normal Taskboard use reveals missing setup. Do not run these checks every time you use the skill.

## 1. Install the Skill and CLI once

- Use the current Harness's supported global Skill directory; install the complete `skills/taskboard/` tree from [taskboard](https://github.com/john-walks-slow/taskboard-skill) or its release archive, including `hooks/` and `references/`. Locate the actual installed directory containing `SKILL.md`, not a guessed path. Do not overwrite an existing user-customized `scripts/config.json`; merge the required settings.
- Make the installed `scripts/taskboard` executable available as `taskboard` on PATH. On POSIX, link it into an existing user bin directory, or create `~/.local/bin` and add it to PATH using the user's normal shell/Harness configuration. For example, with `SKILL_DIR` set to the absolute installed Skill directory:

  ```bash
  mkdir -p "$HOME/.local/bin"
  ln -s "$SKILL_DIR/scripts/taskboard" "$HOME/.local/bin/taskboard"
  ```

  Reuse or update an existing Taskboard link only after verifying its target; do not overwrite an unrelated command. On Windows, use a user-PATH launcher that calls the installed script with Python 3.9+. Verify `taskboard --version` in the actual Harness shell once; if the session cannot pick up a PATH change immediately, invoke the installed executable directly for the current work.
- The default global `scripts/config.json` contains `{"context_file":["TASKS.md"]}`. Keep dynamic task context separate from static instructions.

## 2. Configure automatic context injection once per Harness

Configure the active Harness, not every possible Harness. Preserve all unrelated settings, existing hooks, and instruction candidates; avoid duplicate entries. No Taskboard-generated block, import, or read instruction in AGENTS.md or CLAUDE.md is required.

### DeepSeek Harness (DSH)

Use the native instruction loader. In the active profile's Cordis configuration or patch, extend the existing `@deepseek-ai/dsh-agent-instructions` plugin:

```yaml
- id: agent-instructions
  name: "@deepseek-ai/dsh-agent-instructions"
  config:
    maxBytes: 65536
    instructionFileCandidates:
      - AGENTS.md
      - CLAUDE.md
      - TASKS.md
```

Keep any existing budget, candidates and other plugin settings. If the candidate array is absent, start with the loader's default candidates. Reload the profile or start a new session. DSH loads these files together; no Taskboard hook is needed.

### Claude Code and Codex

Both use the bundled read-only `hooks/session_start.py` and their respective JSON templates:

| Harness | Template | User-level destination |
| --- | --- | --- |
| Claude Code | `hooks/claude-code.json` | `~/.claude/settings.json` (or the configured Claude home) |
| Codex | `hooks/codex.json` | `$CODEX_HOME/hooks.json` (default `~/.codex/hooks.json`) |

Resolve the actual installed Hook path and Python interpreter; replace the template string `__TASKBOARD_SESSION_START_COMMAND__` with a shell-valid command running that interpreter and the absolute `session_start.py` path. Quote paths for the OS and shell, including paths with spaces. For example on POSIX the resolved command might be:

```bash
/usr/bin/python3 '/home/me/.agents/skills/taskboard/hooks/session_start.py'
```

Merge the template's `hooks.SessionStart` entries into the existing configuration, preserving other configuration and hooks. Do not append a second copy if this hook is already registered; update its command if the Skill moved. Do not blindly overwrite existing JSON.

For Codex, open `/hooks` and review/trust the new hook definition if required; do not bypass the approval mechanism. Check that the installed versions support SessionStart hooks. See [Claude Code hooks](https://code.claude.com/docs/en/hooks) and [Codex hooks](https://learn.chatgpt.com/docs/hooks).

The hook receives JSON on stdin (including `cwd`) and returns a SessionStart additionalContext response. It finds the nearest initialized Taskboard project, even in a subdirectory or a non-Git project, and reads only the bounded generated region of TASKS.md. It respects global/project snapshot settings, performs no writes, and emits nothing outside initialized projects. If the expected snapshot is unavailable, it emits a short recovery hint. It does not probe the CLI or install anything at session start. SessionStart is not a continuous refresh; use the CLI when current state matters.

### Other Harnesses

If a Harness supports a native session-start context hook, use its equivalent hook configuration and adapt the stdin/stdout format as needed. Only Claude Code and Codex have bundled templates; DSH has the native loader setup. Verify other integrations against the installed Harness instead of guessing its configuration. If there is no supported hook, the CLI remains usable and the Agent can inspect `taskboard list` as part of normal work.

## 3. Initialize each project only when needed

Work from the intended project root. If the user requests initialization, or the first normal Taskboard command reports no .taskboard project, run `taskboard init` there and retry the intended command. Do not initialize a new project for incidental actions or in arbitrary subdirectories of an initialized project. Existing projects do not need reinitialization.

For projects using older context targets, migrate explicitly: merge `"context_file": ["TASKS.md"]` into `.taskboard/config.json` (and relevant Board overrides); preserve other settings. If appropriate, change old context limits to 10 active tasks and 5 recent events. Run `taskboard sync`, verify the new snapshot, then remove only the old generated marker block from previous context files. Preserve all surrounding instructions.

## 4. Verify setup once

Run `taskboard --version` and a normal project command such as `taskboard list`; verify the initialized project's TASKS.md. For Claude Code/Codex, the bundled hook can be smoke-tested with JSON stdin containing the actual project's absolute `cwd` and `hook_event_name: "SessionStart"`. Start a fresh Harness session and verify its injection when possible. For DSH, confirm that the active profile loads TASKS.md. Report any restart or manual hook trust step still required, and distinguish a local smoke test from successful live Harness injection. Then use Taskboard directly; do not repeat installation checks per task.
