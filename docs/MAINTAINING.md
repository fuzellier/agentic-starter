# Maintaining the kit

## Sources of truth

| Fact | Single source | Copies the tests enforce |
| --- | --- | --- |
| Distributed files | `template/` | Root copies of the parity list in `tests/test_starter.py`. |
| Pre-commit and uv versions for projects | `PRE_COMMIT_VERSION` and `UV_VERSION` in `template/.github/workflows/ci.yml` | `doctor` and `verify` read them from there. The README setup line and `docs/BOOTSTRAP.md` phase 6 repeat the pre-commit version for humans: update them together. |
| Gitleaks version | `template/.pre-commit-config.yaml` | `GITLEAKS_*` in `ci.yml`: CI and `verify` fail on a mismatch. |
| Upstream skills | `template/skills.txt` (installer version, upstream commit, names) | Each project's `skills-lock.json` records the commit. |
| Procedure | `docs/BOOTSTRAP.md`: commands, flags, exit codes, plan actions | The skill holds only the agent's part: intake, approval points, completion criteria and the evidence report. It names commands, and defers to BOOTSTRAP.md for their details. |
| Installer hash format | `skill_hash()` in `scripts/starter.py` reproduces `computedHash` of the pinned `skills` CLI | Reproduced on 2026-12-14 for 95 lock entries written by `skills@1.11.0`. |

## Dependabot updates

Dependabot reads the root `.github/dependabot.yml`, so it bumps the **root** copies: `.pre-commit-config.yaml`, `.github/workflows/ci.yml` and `kit.yml`. The parity test then fails on its pull request until `template/` matches. On the Dependabot branch:

1. Review the upstream release notes of each bump.
2. Copy each changed parity file to `template/`, for example `cp .pre-commit-config.yaml template/`. `kit.yml` is kit-only and has no template copy.
3. **Gitleaks bump**: in both copies of `ci.yml`, set `GITLEAKS_VERSION`, `GITLEAKS_COMMIT` (the frozen rev from `.pre-commit-config.yaml`) and `GITLEAKS_SHA256`. Take the checksum of `gitleaks_<version>_linux_x64.tar.gz` from the release's `checksums.txt`.
4. **Pre-commit or uv version change**: Dependabot does not bump `PRE_COMMIT_VERSION`, `UV_VERSION` or the uv `version` input in `kit.yml`. Bump them by hand when wanted. Update `template/README.md` and `docs/BOOTSTRAP.md` with the new pre-commit version.
5. Run `python3 -B -m unittest discover -s tests` and `pre-commit run --all-files`.
6. Add an entry under `Unreleased` in `CHANGELOG.md` that lists the changed template files.

## Updating the upstream skills

1. Choose the new upstream commit, and the `skills` CLI version if needed. Edit `template/skills.txt`.
2. In two fresh scratch projects, run `init`, then `skills`. Compare the lock entries and installed trees: they must be identical. The dependency audit must report a closed set. Add a skill to the list rather than leaving a dangling reference.
   If the installer version changed, also confirm that `verify` reports every installed skill as intact. That proves `skill_hash()` still reproduces the installer's `computedHash`. Re-check whether the new installer still rewrites unrelated lock entries before you relax the v0.1 support boundary in `cmd_skills`.
3. Check the upstream LICENSE at the new commit. Update `template/THIRD_PARTY_NOTICES.md` and `THIRD_PARTY.md` if needed.
4. Add a CHANGELOG entry.

## Claude Code upgrades

`${CLAUDE_SKILL_DIR}` in `skills/bootstrap-project/SKILL.md` was confirmed on 2026-12-14, with Claude Code 2.1.346, through a project-level symlink to the skill. A non-interactive probe resolved the kit from an unrelated directory. Re-run that probe after an upgrade.

The dated facts in `template/docs/engineering/harness-testing.md` and the "Bypass-permissions mode" section of `template/README.md` were verified with Claude Code 2.1.346. After an upgrade:
1. Re-run the harness-testing procedures in scratch workspaces.
2. Update the dates and versions.

## Interactive acceptance

On 2026-12-14, the owner ran `/bootstrap-project` interactively in two scenarios, and both passed. Re-run them after any change to the skill, to BOOTSTRAP.md or to `init`.

- **Happy path.** The globally discovered skill resolved the kit. Init completed and installed all 27 pinned skills. Candidate verification covered 94 files. The commit waited for owner approval, and `verify --fresh-clone` passed. A fresh session in the project blocked the phase 9 push probe and allowed `git status`. `/setup-matt-pocock-skills` ran and adapted to a local issue tracker.
- **Conflict path.** The dry run found an existing `.editorconfig` that differed from the template. `init` exited 3 and wrote nothing. The agent kept the file, explained the ways to resolve it and asked the owner to decide. No guardrail or CLI protection was bypassed.

Two frictions from the happy path are fixed. The agent ran `git init` before `init`, which created a `master` branch: BOOTSTRAP.md phase 3 now states that `init` owns Git initialization. A Markdown hard break in the playbook failed `git diff --cached --check`: it was removed.

## Releases

1. Tests green, working tree clean.
2. Move `Unreleased` to the new version in `CHANGELOG.md`, with upgrade notes that list every changed `template/` file.
3. With the owner's approval, tag `vX.Y.Z`.

`kit_version` in a project stamp is exactly the tag only for a clean, tagged checkout. Anything else is marked: `0.0.0+uncommitted`, `0.0.0+g<sha>`, `vX.Y.Z-N-g<sha>` or a `-dirty` suffix.

**Upgrading a project:** read the upgrade notes between the project's stamped `kit_version` and the new one, run `git diff <old>..<new> -- template/` in the kit, and port the changes by hand. `init` adds new files but never changes existing ones.
