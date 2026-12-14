# @@PROJECT_NAME@@

@@DESCRIPTION@@

**Status:** pre-application. The application stack has not been chosen yet. This repository currently holds the agent configuration, the engineering playbook and a stack-independent engineering baseline (bootstrapped from agentic-starter @@KIT_VERSION@@).

## Canonical documents

- [Agentic Engineering Playbook](docs/engineering/AGENTIC_ENGINEERING_PLAYBOOK.md): roles, feature lifecycle, Definition of Done and autonomy levels.
- [CLAUDE.md](CLAUDE.md): instructions for Claude Code in this repository.
- [Harness testing](docs/engineering/harness-testing.md): how to verify changes to the guardrails, permission rules and CI.

## Prerequisites

- Linux or WSL 2. On WSL, clone into the Linux filesystem (for example `~/@@PROJECT_SLUG@@`), not under `/mnt/c`, so that file modes and case sensitivity behave.
- Git.
- [uv](https://docs.astral.sh/uv/), to install pre-commit.
- Python 3, used by the Claude Code guardrail hook.
- Network access on the first pre-commit run, which downloads the hook environments, including a Go toolchain to build gitleaks. Later runs use the cache in `~/.cache/pre-commit`.
- Optional: [GitHub CLI](https://cli.github.com/) (`gh`), used by the issue workflows, and [Claude Code](https://code.claude.com/).

## Setup

```bash
git clone @@REPO_URL@@ @@PROJECT_SLUG@@
cd @@PROJECT_SLUG@@
uv tool install pre-commit==4.7.0
pre-commit install
pre-commit run --all-files
```

`pre-commit install` installs the Git hook, so the checks run on every commit. CI runs the same checks on every push to `main` and every pull request.

`pre-commit run --all-files` checks tracked files only. A new file is checked once it is staged, or explicitly with `pre-commit run --files <path>…`.

### Before committing

Check that the staged changes are exactly the intended scope, with nothing missing and nothing extra:

```bash
git status --short          # nothing intended left unstaged or untracked
git diff --cached --stat    # the staged file list matches the scope
git diff --cached --check   # no whitespace errors or conflict markers
```

## Baseline checks

| Check | Where |
| --- | --- |
| Trailing whitespace and end-of-file newline (auto-fixed) | pre-commit, CI |
| YAML, JSON and TOML syntax | pre-commit, CI |
| Merge conflict markers, case conflicts, Windows-illegal file names | pre-commit, CI |
| Files over 500 KB, across the whole repository | pre-commit, CI |
| Executable bits consistent with shebangs | pre-commit, CI |
| Claude Code guardrail regression tests | pre-commit (when `.claude/hooks/` or `.claude/settings.json` change), CI |
| Secret scan with gitleaks | see below |

Vendored skills in `.claude/skills/` and `skills-lock.json` are excluded from the auto-fixers and the executable-bit checks, so they stay identical to upstream. All other checks, including secret scanning, still apply to them.

### Secret scanning

Gitleaks runs at three scopes, always with redacted output:

| Scope | What it covers | How |
| --- | --- | --- |
| Staged | The changes in the commit being made. | The `gitleaks` pre-commit hook, on every commit. |
| History | Every commit reachable from any branch, tag or `HEAD`, including the tested revision. | The `secret-scan` CI job. It fails if gitleaks scans fewer commits than are reachable. |
| Working tree | Files on disk, including untracked ones. | Manual: `gitleaks dir --redact .` |

To run a history scan locally, install the [gitleaks release](https://github.com/gitleaks/gitleaks/releases) that matches `.pre-commit-config.yaml` and verify its checksum, then run `gitleaks git --redact --log-opts="--full-history --all" .`

If gitleaks reports a finding, investigate that finding. If it is a real secret, do not commit it. If it is already committed, treat it as leaked: rotate it, then decide with the owner about rewriting history. If it is a confirmed false positive, add only its fingerprint to `.gitleaksignore`, never a path or a whole rule.

## Conventions

### Commit messages

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) as a lightweight convention, and nothing enforces it: `type(optional scope): summary`, written in @@ARTIFACT_LANGUAGE@@ and in the imperative mood. Common types: `feat`, `fix`, `docs`, `test`, `refactor`, `ci`, `chore`. Use the body to explain why the change was made.

### Dependency updates

[Dependabot](.github/dependabot.yml) checks GitHub Actions and pre-commit hooks every week. It opens at most 3 grouped pull requests per ecosystem, and only for releases at least 7 days old. Nothing is merged automatically: review each update, keep the full-SHA pins and their version comments, and merge by hand.

Gitleaks is pinned in two places, `.pre-commit-config.yaml` and `.github/workflows/ci.yml`. Dependabot updates only the first. CI fails until `GITLEAKS_VERSION`, `GITLEAKS_COMMIT` and `GITLEAKS_SHA256` in the workflow match it. Get the SHA-256 from the release's `checksums.txt` file.

## Agent guardrails

[`.claude/settings.json`](.claude/settings.json) configures Claude Code for this repository:

- **Git guardrail hook.** [`block-dangerous-git.py`](.claude/hooks/block-dangerous-git.py) blocks `git push`, `filter-branch`/`filter-repo`, and the common commands that discard local work: `reset --hard`, forced `clean`, forced branch deletion or rename, `checkout .` or `checkout -- <path>`, forced `switch`, working-tree `restore`, `stash drop`/`clear` and `update-ref -d`. Pushing is done by the human. It does not block other history edits such as `rebase` or `commit --amend`, or `git checkout <rev> <path>` written without `--`. The hook fails closed: unparseable input and hook failures (crash, missing file, timeout) block the command, through `onFailure: "block"`.
- **Permission rules.**
  - Read access to `.env*` files, except `.env.example`, is denied, as is read access to private keys and credential directories.
  - Edits to guardrail files (`.claude/settings.json`, `.claude/hooks/`, `.pre-commit-config.yaml`, `.github/workflows/`, `.gitleaksignore`) always ask for approval.
  - The `gh` commands listed under `ask` in the settings (pull request creation and merge, repository changes, releases, secrets, variables, workflow runs, authentication and some deletions) always ask. The read-only `gh` commands listed under `allow` run without a prompt. `gh api` has no rule, because the issue workflows use it and a prefix rule cannot tell reads from writes.
  - Issue workflow commands (`gh issue create`, `gh issue edit` and so on) use the default per-call prompt.

To test changes to the hook, permission rules or CI, or to handle a hook false positive, follow [Harness testing](docs/engineering/harness-testing.md).

### Limitations

These are guardrails against mistakes, not a security boundary.

- The hook and the Bash permission rules match **command text**. Variables, aliases, scripts or another interpreter can run the same program without matching. The hook also over-blocks on purpose in a few cases: an unquoted `git push` anywhere in a command (for example `echo git push`), a heredoc line that starts with one, one after a `#` comment, or one inside backticks, even in documentation text passed to a command.
- `Read` and `Edit` rules apply to Claude's file tools. In Bash, Claude Code applies them only to redirection targets and to file commands it recognizes, such as `cat`, `head`, `tail`, `sed` and `tee`. Other programs, such as a Python one-liner, can still read or write those files.
- `.gitignore` keeps secrets out of commits, not out of the agent's reach. Keep real secrets out of the working tree where possible.
- OS-level sandboxing is not configured yet. Reconsider it before the repository holds real application secrets or Claude Code runs unattended.

### Bypass-permissions mode

`--dangerously-skip-permissions` (bypass mode) stays available but is not the default. Do not use it for ordinary development in a personal environment that holds your credentials. Reserve it for isolated environments, such as a disposable container or VM with no personal credentials. According to the official documentation (checked on December 14, 2026, for Claude Code 2.1.346), deny and ask rules still apply in bypass mode and allow rules have no effect. Whether the hook runs in bypass mode has not been verified.

### Recovering from a broken guardrail

Because the hook fails closed, a broken hook or a missing `python3` blocks **every** Bash command in Claude Code. To recover, from a terminal outside Claude Code:

```bash
cd ~/@@PROJECT_SLUG@@
python3 .claude/hooks/test_block_dangerous_git.py   # find the failure
git diff -- .claude/                                # inspect recent changes
git restore .claude/hooks/ .claude/settings.json    # or fix the file by hand
```

Then re-run the tests. Claude Code reloads the settings automatically; if it does not, restart the session. Do not disable the hook to work around a failure without the owner's approval.
