"""Regression tests for block-dangerous-git.py. Run: python3 .claude/hooks/test_block_dangerous_git.py"""

import json
import pathlib
import subprocess
import sys
import unittest

HOOK = pathlib.Path(__file__).with_name("block-dangerous-git.py")

MUST_BLOCK = [
    "git push",
    "git push origin main",
    "git push --force-with-lease",
    "git  push",
    "git -C . push",
    "git -c core.pager=cat push",
    "git --no-pager push",
    "/usr/bin/git push",
    "GIT_TRACE=1 git push",
    "sudo git push",
    "git status && git push",
    "git status; git push",
    "git status\ngit push",
    "bash -c 'git push'",
    "sh -lc \"git push\"",
    "eval git push",
    'echo "$(git push)"',
    "echo `git push`",
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git clean -f",
    "git clean -fdx",
    "git clean -xdf",
    "git clean -d -f",
    "git clean --force",
    "git branch -D feature",
    "git branch -df feature",
    "git branch --delete --force feature",
    "git branch -d --force feature",
    "git checkout .",
    "git checkout -- README.md",
    "git checkout -f main",
    "git restore .",
    "git restore README.md",
    "git restore --staged --worktree .",
    "git stash drop",
    "git stash clear",
    "git update-ref -d refs/heads/main",
    "git filter-branch --all",
    "git filter-repo --path secrets",
    "git commit -m 'unbalanced",
    # Independent review findings: wrappers, shell syntax and Git option forms.
    "{ git push; }",
    "if true; then git push; fi",
    "for x in a; do git push; done",
    "! git push",
    "timeout 60 git push",
    "sudo -E git push",
    "sudo -u me git push",
    "env -i git push",
    "xargs git push",
    "echo a#b; git push",
    "git log --format=%h#%s && git push",
    "git \\\npush",
    "bash -o pipefail -c 'git push'",
    "bash <<< 'git push'",
    "git reset --har",
    "git clean --forc",
    "git switch -f main",
    "git switch --discard-changes main",
    "git stash -q drop",
    "git branch -M main",
]

MUST_ALLOW = [
    "git status",
    "git log --oneline -5",
    "git diff -- README.md",
    "git add README.md",
    "git commit -m 'docs: explain why git push is blocked'",
    'git commit -m "never git reset --hard"',
    "echo 'git push'",
    "grep -n 'git push' README.md",
    "git restore --staged .",
    "git restore -S README.md",
    "git reset HEAD README.md",
    "git reset --soft HEAD~1",
    "git clean -n",
    "git branch -d merged-feature",
    "git checkout main",
    "git checkout -b feature",
    "git stash",
    "git stash list",
    "git stash pop",
    "git fetch origin",
    "git status > /tmp/out.txt",
    "gh issue list --state open",
    "git log --format=%h#%s",
    "git restore --help",
    "git stash push -m 'drop old work'",
    "git branch -m old-name new-name",
    "timeout 60 git status",
    "git switch main",
    "if git diff --quiet; then echo clean; fi",
    "git commit -F - <<< 'docs: mention git push'",
    "ls -la",
    "",
]


def run_hook(stdin):
    return subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, timeout=10
    )


def payload(command):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})


class GuardrailTest(unittest.TestCase):
    def test_blocks_dangerous_commands(self):
        for command in MUST_BLOCK:
            with self.subTest(command=command):
                result = run_hook(payload(command))
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("BLOCKED", result.stderr)

    def test_allows_safe_commands(self):
        for command in MUST_ALLOW:
            with self.subTest(command=command):
                result = run_hook(payload(command))
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_fails_closed_on_malformed_input(self):
        for stdin in ["not json", "", "{}", '{"tool_input": {}}', '{"tool_input": {"command": 42}}']:
            with self.subTest(stdin=stdin):
                self.assertEqual(run_hook(stdin).returncode, 2)


if __name__ == "__main__":
    unittest.main()
