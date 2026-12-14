# agentic-starter

This repository is a starter kit, not an application. `template/` is the canonical payload that projects receive; `scripts/starter.py` installs and verifies it; `docs/BOOTSTRAP.md` is the canonical procedure; `skills/bootstrap-project/` drives it.

- Change a distributed file in `template/`. If it is in the parity list of `tests/test_starter.py`, copy it to the root as well; the parity test enforces it. Follow `docs/MAINTAINING.md` for pins and releases.
- Keep the CLI stdlib-only and every writing command plan-first, `--dry-run`-capable and non-overwriting. Cover each behavior with a test in `tests/`.
- Keep facts of any specific project out of `template/`; the leak test enforces it.
- Write every artifact in English. Commit messages follow Conventional Commits.
- Committing, tagging, pushing, publishing and linking the skill into `~/.claude/skills` need the owner's approval.
- Run `python3 -B -m unittest discover -s tests` before reporting completion.
