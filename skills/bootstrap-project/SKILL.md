---
name: bootstrap-project
description: Bootstrap a new or existing repository with the agentic-starter engineering baseline.
disable-model-invocation: true
---

# Bootstrap a project

The procedure lives in the kit's `docs/BOOTSTRAP.md`: commands, flags, exit codes and the meaning of every plan action. This skill runs that procedure with the owner and adds the agent's part: intake, approval points and the evidence report. Every file comes from the kit's `template/`, through its CLI. Never write baseline files yourself.

## 0. Locate the kit

```bash
KIT="$(realpath "${CLAUDE_SKILL_DIR}/../..")"
python3 "$KIT/scripts/starter.py" --help
```

Done when `--help` lists `doctor init skills verify link-skill`. If it does not (for example, `KIT` resolved to `/`), set `KIT` to the realpath of the base directory shown for this skill, two levels up, and retry. Then read `$KIT/docs/BOOTSTRAP.md`. Always call the CLI with `$KIT` as an absolute path.

**Session boundary.** This session runs under the configuration of the directory it was launched from. Running `cd` into the target does not load the target's `CLAUDE.md`, settings, hooks or skills, so the new project's guardrails are **not active here**. Tell the owner this up front. Change the target only through the CLI and the commands named in BOOTSTRAP.md.

## Phases

Follow the BOOTSTRAP.md phases in order. Each phase ends on its completion criterion.

1. **Discover.** Run `doctor`. Done when it prints READY. If a required tool is missing, stop and give the fix.
2. **Intake.** Ask in one message for:
   - the project name, slug and one-sentence description;
   - the target directory;
   - the remote: none, existing `owner/name`, or wanted;
   - the artifact language (default English).

   List the consequential decisions the owner mentions, such as stack, hosting, data model or a tracker other than GitHub, as **Open**. Decide none of them. Done when the owner confirms every answer.
3. **Init.** Write the answers to a JSON file outside the target. Show the `--dry-run` plan, then run `init`. Go through every conflict with the owner: they merge or move the file, then you rerun. Never delete or overwrite a file yourself. Done when the stamp records `complete: true`.
4. **Docs.** Read the rendered `README.md`, `CLAUDE.md` and playbook. With the owner, add the Open decisions to the playbook's §1 table. Change only project-specific prose. Done when the owner agrees with the wording.
5. **Skills.** The command uses the network, so ask first. Run it, then report its plan, refusals, problems and dependency audit as printed. If it refuses because of the v0.1 support boundary, explain the boundary and let the owner decide. Done when the skills are installed intact, or the owner declines them.
6. **Hooks.** Run the phase 6 commands in the target. Done when `.git/hooks/pre-commit` exists.
7. **Candidate verification.** Run `verify`. Done when it prints VERIFIED. Report every NOT RUN and INFO row as printed.
8. **Acceptance and commit.** Present the evidence:
   - the checks run;
   - the rows not run, not checked or not covered;
   - the conflicts resolved;
   - the residual risks, from README "Limitations".

   Commit only after the owner approves. Then run `verify --fresh-clone`. Done when the committed state prints VERIFIED.
9. **Hand-off.** Pushing, remote creation, remote settings and labels stay with the owner, or need their explicit approval. Ask the owner to start a fresh session in the target and follow BOOTSTRAP.md phase 9 there: the guardrail probe, then `/setup-matt-pocock-skills`. Suggest the next step: product discovery, or stack scaffolding once the stack is decided. Done when the owner confirms the probe was blocked in the new session, or chooses to run it later.
