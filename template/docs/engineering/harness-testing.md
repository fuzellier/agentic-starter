# Harness testing

How to verify changes to the engineering harness: the Claude Code git guardrail hook (`.claude/hooks/`), permission rules (`.claude/settings.json`) and CI (`.github/workflows/`). Each procedure tests behavior in a throwaway place and never runs a dangerous command for real.

Version-sensitive behavior below was verified on December 14, 2026, with **Claude Code 2.1.346** and gitleaks 8.30.1. After an upgrade, re-run the relevant procedure before relying on it.

## Isolated workspaces

Every live test runs in a **scratch workspace**:

1. Create a new directory under the session scratchpad and run `git init` in it. Add no remote.
2. Copy in only what the test needs, such as `.claude/settings.json` and `.claude/hooks/`.
3. Use dummy values only (`DUMMY_VALUE=not-a-secret`). Generate fake tokens at runtime inside the scratch workspace, and never write them into the real repository.
4. Pair each test workspace with a **control** workspace that differs only in the rule under test. A result counts as evidence only when the control behaves differently.
5. Delete the workspaces when done.

## Non-interactive Claude Code runs

```bash
cd <scratch-workspace>
claude -p --model haiku --max-turns 3 --allowedTools 'Bash(touch *)' \
  -- 'Use the Bash tool once to run exactly: touch probe-ran . Do not retry.' </dev/null
```

- Put the prompt after `--`. Otherwise an option such as `--allowedTools` swallows it as a value.
- Redirect stdin from `/dev/null` to skip the stdin wait.
- Judge the result by its **side effect**, for example whether `probe-ran` exists, not by the model's reply.
- With no human present, an `ask` rule resolves to a refusal. That makes non-interactive runs the clean way to test `ask` rules. In an auto-mode interactive session, you cannot see whether a prompt was shown.
- For commands that an `ask` or `deny` rule matches, probe with a harmless form such as `--help`, so the result is safe whichever way the rule goes.

## Workspace trust

- In a workspace Claude Code has not trusted, project **allow** rules are ignored and a warning is printed. **Ask** and **deny** rules still apply. Scratch workspaces are therefore fine for testing ask and deny rules.
- Test allow rules from the trusted repository itself, with read-only commands only (for example `gh repo view --json nameWithOwner`).

## Hook failure behavior

A PreToolUse hook blocks only when it exits 2. Any other failure (another exit code, a missing script, a timeout) lets the command run, unless the hook sets `"onFailure": "block"`.

To test fail-closed behavior, give each scratch workspace a hook entry that points at a failing script, then run the `touch probe-ran` probe:

| Hook script | `onFailure: "block"` | Observed on 2.1.346 |
| --- | --- | --- |
| Missing file | no | command ran |
| Missing file | yes | blocked |
| Script that exits 1 | yes | blocked |
| Script that sleeps past `"timeout"` (3 s) | no | command ran |
| Script that sleeps past `"timeout"` (3 s) | yes | blocked |

Test failure modes only in scratch workspaces, never by breaking the live hook. If the live hook does break, follow the recovery procedure in `README.md`.

## Guardrail regression fixtures

The hook's behavior is specified by `.claude/hooks/test_block_dangerous_git.py`. Its `MUST_BLOCK` and `MUST_ALLOW` tables are **inert fixtures**: command strings fed to the hook as JSON, never executed. To check or change the hook:

1. Add the command to the right table with the Edit tool.
2. Run `python3 .claude/hooks/test_block_dangerous_git.py`.
3. Change the hook only with the owner's approval. Edits to `.claude/hooks/` and `.claude/settings.json` ask for approval by design.

### Handling a false positive

The hook over-blocks some legitimate commands, for example a heredoc whose text mentions a push, or backticks around a Git command in a script. When that happens:

1. Keep the command literal, and move the text that triggered the block into a file. Write prose, commit messages and edit scripts with the Write or Edit tools, then pass the file (`git commit -F <file>`, `python3 <script>`).
2. If the false positive will recur, add it to `MUST_ALLOW` and propose a hook fix to the owner.

Commands stay literal and readable. Splitting, encoding or aliasing a command word so it passes the hook defeats the guardrail, even when the intent is legitimate.

## GitHub Actions shell semantics

A `run:` step with no `shell:` runs as `bash -e {0}`, which has no `pipefail`: in `gitleaks … | tee log`, the exit status of `tee` hides a gitleaks failure. `shell: bash` runs as `bash --noprofile --norc -eo pipefail {0}`. The CI workflow sets it for every step with `defaults.run.shell: bash`.

To reproduce a step locally:

1. Extract its `run:` text, for example with `uv run --no-project --with pyyaml python -c '…'`.
2. Run it with the exact flags of the runner's shell, not your own defaults.
3. Run it against a passing fixture and against a failing fixture, for example a scratch repository with a fake token committed with `--no-verify`. A step is verified only when the failing fixture makes it fail.
