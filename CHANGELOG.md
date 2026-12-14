# Changelog

All notable changes to the kit. Versions follow [Semantic Versioning](https://semver.org/). Each release lists the `template/` files it changed under **Upgrade notes**, so derived projects can port them by hand.

## Unreleased — 0.1.0

First version, extracted from a reviewed project baseline (December 2026).

- `template/`:
  - git guardrail hook and regression tests;
  - Claude Code permission rules;
  - pre-commit with gitleaks;
  - CI with a full-history secret scan and a pin parity check;
  - Dependabot;
  - editor and Git attribute files;
  - templated `README.md`, `CLAUDE.md` and generic engineering playbook;
  - harness-testing guide;
  - third-party notices.
- `template/skills.txt`: 27 upstream skills, `skills@1.11.0`, `mattpocock/skills@dc4eb4d7e5e8c7a6720fb10d7823984ad11b49bf`.
- `scripts/starter.py`: `doctor`, `init`, `skills`, `verify`, `link-skill`.
- `skills` support boundary: refuses a `skills-lock.json` that holds entries outside `skills.txt`, because `skills@1.11.0` can rewrite unrelated entries. Installed skills are checked against their lock `computedHash`.
- `skills/bootstrap-project`: user-invoked orchestration skill.

**Upgrade notes:** not applicable, first release.
