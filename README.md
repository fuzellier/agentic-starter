# agentic-starter

A personal starter kit for agentic software projects with Claude Code. It installs a reviewed, **stack-independent engineering baseline** into a new or existing repository:

- a fail-closed Claude Code git guardrail hook, with regression tests;
- permission rules;
- pre-commit with gitleaks secret scanning;
- GitHub Actions CI with a full-history secret scan;
- Dependabot;
- agent instructions (`CLAUDE.md`);
- a generic agentic engineering playbook;
- a pinned set of upstream [mattpocock/skills](https://github.com/mattpocock/skills).

It selects no application stack. It is usable without an AI agent.

## Quick start

```bash
KIT=~/agentic-starter
python3 "$KIT/scripts/starter.py" doctor
python3 "$KIT/scripts/starter.py" init ~/my-project --name "My Project" --slug my-project \
  --description "What it is, in one sentence." --dry-run
```

Then follow [docs/BOOTSTRAP.md](docs/BOOTSTRAP.md), the canonical 9-phase procedure. With Claude Code, the `/bootstrap-project` skill runs the same procedure with you, once it is linked (`starter.py link-skill`).

## Layout

| Path | Role |
| --- | --- |
| `template/` | **Canonical payload**: every file a project receives. `skills.txt` pins the upstream skills and is read by the CLI, not copied. |
| `scripts/starter.py` | Stdlib-only CLI: `doctor`, `init`, `skills`, `verify`, `link-skill`. |
| `skills/bootstrap-project/` | User-invoked Claude Code skill that orchestrates the procedure. |
| `docs/` | [BOOTSTRAP.md](docs/BOOTSTRAP.md) (procedure), [MAINTAINING.md](docs/MAINTAINING.md) (releases, pins, parity). |
| `tests/` | Kit tests: `python3 -B -m unittest discover -s tests`. |
| Root `.claude/`, `.github/`, dotfiles | The kit's own baseline: byte copies of the matching `template/` files, enforced by a parity test. |

## Guarantees and limits

- `init` plans first, never overwrites, writes nothing when it finds a conflict, and records a stamp (`.agentic-starter.json`) with the kit version and the status of every file.
- `verify` never modifies the target. It runs fixers only on a throwaway copy, and reports what it did not check.
- The guardrails prevent mistakes; they are **not a security boundary**. See the Limitations section of the installed `README.md`.
- Linux and WSL 2 only. GitHub is assumed for CI and the permission rules.
- Upgrades of an existing project are manual: see the upgrade notes in [CHANGELOG.md](CHANGELOG.md).

## License

MIT for the kit's own files ([LICENSE](LICENSE)). Third-party material keeps its own license: see [THIRD_PARTY.md](THIRD_PARTY.md).
