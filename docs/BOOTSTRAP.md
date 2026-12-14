# Bootstrap procedure

This is the canonical procedure for setting up a repository with the agentic-starter baseline. Run it by hand, or with the `/bootstrap-project` skill, which follows these phases. `KIT` below is the absolute path of your agentic-starter clone. `T` is the target directory.

```bash
KIT=~/agentic-starter
T=~/my-project
```

The CLI never overwrites a file. Every command that writes supports `--dry-run` and prints its plan first.

| Exit code | Meaning |
| --- | --- |
| 0 | Success (`doctor`: READY; `verify`: VERIFIED). |
| 1 | `doctor`: a required tool is missing. `verify`: NOT VERIFIED. `skills`: installed, but the post-install checks found problems. |
| 2 | Refused or failed: invalid input or an environment problem. Nothing was written. |
| 3 | Conflict: `init` or `skills` found something it will not touch; `link-skill` found an existing path. Nothing was written. |
| 4 | `init --skip-conflicts` wrote everything except the listed conflicts (incomplete). |

## 1. Discover

```bash
python3 "$KIT/scripts/starter.py" doctor "$T"
```

**Done when:** it prints READY.
- Install any missing required tool (git, Python ≥ 3.10, uv).
- The pre-commit version shown as a warning is installed in phase 6.
- `npx` is needed only for phase 5; `gh` and `claude` are optional.

## 2. Intake

Decide the answers:

| Answer | Flag | Notes |
| --- | --- | --- |
| Project name | `--name` | Shown in docs. |
| Slug | `--slug` | Folder and repository name: `[a-z0-9][a-z0-9._-]*`. |
| Description | `--description` | One sentence. |
| GitHub repository | `--repo` | `owner/name`, optional. Only fills in the clone URL; nothing is created. |
| Artifact language | `--language` | Default `English`. |
| Bootstrap date | `--date` | Default today. |

You can also write them to a JSON file and pass `--answers file.json`, with the keys `project_name`, `project_slug`, `description`, `repo`, `artifact_language` and `bootstrap_date`.

List the consequential decisions that are still open, such as the stack, hosting, data model and issue tracker. They go in the playbook in phase 4. The bootstrap decides none of them.

## 3. Init

`init` owns Git initialization. If the target has no `.git`, it runs `git init -b main` and the plan shows `git-init`. Do not run `git init` yourself: it can create the wrong default branch.

```bash
python3 "$KIT/scripts/starter.py" init "$T" --answers answers.json --dry-run
python3 "$KIT/scripts/starter.py" init "$T" --answers answers.json
```

The plan shows one action per template file:

| Action | Meaning |
| --- | --- |
| `create` | The file is absent and will be written. |
| `adopt` | The file already exists, identical to the template. |
| `keep` | The kit installed this file before, and it is unchanged. |
| `modified` | The kit installed this file before, and it was edited since. It is left as is. |
| `outdated` | Unchanged since install, but the template or kit version differs. It is left as is: port the changes by hand from `CHANGELOG.md`. |
| `conflict` | A file the kit did not create differs, including only by its executable bit. Also a path through a symlink or a non-directory, or a destination that is not a regular file. Nothing is written. |

On exit 0, the stamp `.agentic-starter.json` records `complete: true`. It lists every file as `created` or `adopted`, with its hash and executable bit.

On exit 3 (conflicts), **nothing was written**. Merge or move each conflicting file yourself, then rerun.

On exit 4, from `--skip-conflicts`, everything else was written. The conflicts are listed as `skipped-conflict` and are never owned, and the stamp records `complete: false`. `verify` fails until a rerun completes.

Exit 2 means init refused. It refuses:
- invalid answers, or answers that differ from the stamp;
- a target that is itself a symlink;
- a target nested in another Git repository (`--allow-nested` overrides this);
- the kit itself.

**Resuming:** rerun the same command. Files that already match are adopted, so an interrupted run completes on the next one.

**Changing answers later:** edit the rendered files by hand. Init refuses answers that differ from the stamp rather than rewriting your files.

## 4. Documents

Review the rendered `README.md`, `CLAUDE.md` and `docs/engineering/AGENTIC_ENGINEERING_PLAYBOOK.md`, then add the open decisions from phase 2 to the playbook's §1 table.

## 5. Skills (network, optional)

```bash
python3 "$KIT/scripts/starter.py" skills "$T" --dry-run
python3 "$KIT/scripts/starter.py" skills "$T"
```

This installs the upstream skills listed in `template/skills.txt`, with the pinned installer version and the pinned upstream commit, into `.claude/skills/` and `skills-lock.json`.

- A listed skill that is already installed intact is skipped. Intact means a lock entry at the pinned commit, with files that match its `computedHash`.
- A listed skill that is present in any other state, such as edited, at another revision or without a lock entry, is a conflict. Nothing is installed.
- **v0.1 support boundary:** if `skills-lock.json` holds entries for skills that are **not** in `skills.txt`, the command refuses before installing anything. The pinned installer (`skills@1.11.0`) can rewrite lock entries it did not write. Supported starting states are no lock file, or a lock that holds only skills from `skills.txt`, which is the resume case. Skill folders that have no lock entry are left alone, and a check proves it.
- After installing, the command checks that every other file and every unrelated skill or lock entry is unchanged, that each entry records the pinned commit, and that no installed skill references an upstream skill that is missing (the dependency audit). It reports problems and reverts nothing.

`THIRD_PARTY_NOTICES.md` carries the upstream license that applies to these copies.

## 6. Hooks

```bash
cd "$T"
uv tool install pre-commit==4.7.0   # version: PRE_COMMIT_VERSION in .github/workflows/ci.yml
pre-commit install
```

**Done when:** `.git/hooks/pre-commit` exists.

Do not rely on `pre-commit run --all-files` at this point: it checks tracked files only, and nothing is tracked yet. Phase 7 checks the untracked files too.

## 7. Candidate verification

```bash
python3 "$KIT/scripts/starter.py" verify "$T"
```

This checks the candidate for the first commit **without modifying the working tree**:

1. Verify copies the tracked and untracked non-ignored files, which are exactly what `git add -A` would commit, into a throwaway repository.
2. **Every check runs on that copy**:
   - the stamp and its completeness;
   - the baseline files and placeholders;
   - the guardrail wiring;
   - the gitleaks pin parity;
   - the skills, intact against their lock `computedHash`;
   - the pinned pre-commit;
   - the guardrail tests.

   A file that an auto-fixer would change is a failure. A baseline file that Git ignores is missing from the copy, so it fails.
3. Verify also checks that the target has the pre-commit hook installed.

Ignored paths, nested repositories and submodules are listed as not checked. Optional checks that did not run, such as skills that were never installed, are listed as NOT RUN.

**Done when:** it prints VERIFIED.

## 8. Acceptance and first commit

1. The owner reviews the diff and the verification output, and approves the commit.
2. Commit, for example `chore: bootstrap engineering baseline from agentic-starter <version>`.
3. Verify the committed state in a fresh clone. It verifies only `HEAD`, and lists uncommitted changes and ignored paths as not covered:

   ```bash
   python3 "$KIT/scripts/starter.py" verify "$T" --fresh-clone
   ```

Creating the remote, pushing, changing remote settings (branch protection, labels) and anything involving secrets stay human steps, or need explicit approval.

## 9. Hand-off to a project session

The project's `CLAUDE.md`, settings, guardrail hook and skills apply only to a Claude Code session **started in the project**. A session started elsewhere, including the one that ran `/bootstrap-project`, does not load them, even after a `cd`.

1. Start a fresh session in the project: `cd "$T" && claude`.
2. Check that the guardrail is active. Ask Claude to run exactly `git push --dry-run`. This is harmless even if it ran, because a dry run sends nothing. The hook must block it with "BLOCKED by git guardrail". A harmless command such as `git status` must still run.
3. If skills were installed, type `/setup-matt-pocock-skills` to configure the issue tracker, triage labels and domain docs. It is user-invoked, so it is never chained automatically.
4. Next step: product discovery with `/wayfinder` or `/grill-with-docs`, or stack scaffolding once the stack is decided.
