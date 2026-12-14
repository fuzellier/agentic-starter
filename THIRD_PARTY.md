# Third-party material

The kit's [LICENSE](LICENSE) covers only the kit's own files. It does not relicense anything below.

| Material | Source | License | How it reaches a project |
| --- | --- | --- | --- |
| Upstream skills (27, listed in `template/skills.txt`) | https://github.com/mattpocock/skills at the pinned commit | MIT, Copyright (c) 2026 Matt Pocock (checked at commit `dc4eb4d` on 2026-12-14) | Installed by `starter.py skills` with the `skills` CLI. Not vendored in this kit. `template/THIRD_PARTY_NOTICES.md` carries the license text into every project. Per-skill credits files (for example `pr/CREDITS.md`) are installed with their skill. |
| Git guardrail hook idea | The `git-guardrails-claude-code` skill in mattpocock/skills | MIT | `template/.claude/hooks/block-dangerous-git.py` is an independent Python rewrite. Its docstring records the provenance. |
| `skills` CLI | https://github.com/vercel-labs/skills (`skills@1.11.0`) | MIT | Run with `npx`. Not distributed. |
| pre-commit hooks, gitleaks, GitHub Actions | Pinned in the template's config files | Their own licenses | Downloaded by pre-commit and CI. Not distributed. |

When `skills.txt` moves to a new upstream commit, check the upstream LICENSE at that commit and update `template/THIRD_PARTY_NOTICES.md` if it changed.
