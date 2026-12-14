#!/usr/bin/env python3
"""Claude Code PreToolUse guardrail for the Bash tool.

Blocks Git commands that push to a remote or discard local work. Exit code 2
blocks the tool call; exit code 0 lets the normal permission flow decide.
Anything this hook cannot parse is blocked (fail closed).

It treats every unquoted `git` word as the start of a Git invocation, wherever
it appears (after wrappers like `sudo -u x` or `timeout 60`, or inside `if`,
`{ }` and loops). Text inside quotes, such as a commit message, is not matched.

This is a guardrail against mistakes, not a security boundary. It reads the
command text, so indirection (variables, aliases, scripts, other interpreters)
can evade it. Pushing stays a human action. Tests: test_block_dangerous_git.py.

Provenance: rewritten from the idea of the shell hook in the upstream
`git-guardrails-claude-code` skill (mattpocock/skills), hardened through review.
"""

import json
import shlex
import sys

SHELLS = {"sh", "bash", "zsh", "dash"}
# Git global options that take their value as the next token.
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
PUNCTUATION = "();<>|&\n"


def has_option(args, short, long):
    """True if args hold -<short> (alone or in a cluster) or --<long>, which Git
    also accepts abbreviated (e.g. --har for --hard)."""
    for arg in args:
        if arg.startswith("--"):
            if long and len(arg) > 2 and long.startswith(arg.split("=", 1)[0]):
                return True
        elif short and arg.startswith("-") and short in arg[1:]:
            return True
    return False


def git_violation(sub, args):
    """Return a reason if `git <sub> <args>` is blocked, else None."""
    if "--help" in args or "-h" in args:
        return None
    if sub == "push":
        return "pushing to a remote is reserved for the human"
    if sub == "reset" and has_option(args, None, "--hard"):
        return "git reset --hard discards local work"
    if sub == "clean" and has_option(args, "f", "--force"):
        return "git clean with force deletes untracked files"
    if sub == "branch" and (
        has_option(args, "D", None)
        or has_option(args, "M", None)
        or (has_option(args, "d", "--delete") and has_option(args, "f", "--force"))
    ):
        return "force-deleting or force-renaming a branch can lose commits"
    if sub == "checkout" and ("." in args or "--" in args or has_option(args, "f", "--force")):
        return "git checkout of paths or with force discards local changes"
    if sub == "switch" and (has_option(args, "f", "--force") or has_option(args, None, "--discard-changes")):
        return "git switch with force discards local changes"
    if sub == "restore" and not (
        has_option(args, "S", "--staged") and not has_option(args, "W", "--worktree")
    ):
        return "git restore of the working tree discards local changes"
    if sub == "stash" and next((a for a in args if not a.startswith("-")), None) in {"drop", "clear"}:
        return "dropping stashes can lose work"
    if sub == "update-ref" and "-d" in args:
        return "deleting refs can lose commits"
    if sub in {"filter-branch", "filter-repo"}:
        return "rewriting history is reserved for the human"
    return None


def check_git(args):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GIT_OPTIONS_WITH_VALUE else 1
    return git_violation(args[i], args[i + 1 :]) if i < len(args) else None


def check_segment(tokens):
    for i, token in enumerate(tokens):
        name, rest = token.rsplit("/", 1)[-1], tokens[i + 1 :]
        reason = None
        if name == "git":
            reason = check_git(rest)
        elif name == "eval":
            reason = check_command(" ".join(rest))
        elif name in SHELLS:
            # `bash [options] -c 'script'`: check the argument that follows -c.
            for j, arg in enumerate(rest[:-1]):
                if arg.startswith("-") and not arg.startswith("--") and "c" in arg:
                    reason = check_command(rest[j + 1])
                    break
        if reason:
            return reason
    return None


def check_command(command):
    command = command.replace("\\\n", "")  # Line continuations.
    if "$(" in command or "`" in command:
        # Command substitution runs code, even inside double quotes. Re-check with
        # quotes dropped and its delimiters as separators. This may over-block
        # literal text in single quotes, which fails safe.
        flattened = command.translate(str.maketrans({'"': " ", "'": " ", "`": ";", ")": ";"}))
        reason = check_command(flattened.replace("$(", ";"))
        if reason:
            return reason

    lexer = shlex.shlex(command, posix=True, punctuation_chars=PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""  # A `#` inside a word is not a comment; over-blocks real comments.
    tokens = list(lexer)  # Raises ValueError on unbalanced quotes.

    segments, current, redirect = [], [], None
    for token in tokens:
        if redirect:
            # A here-string fed to a shell runs as a script.
            if redirect == "<<<" and any(t.rsplit("/", 1)[-1] in SHELLS for t in current):
                segments.append(["eval", token])
            redirect = None
        elif set(token) <= set("<>"):
            redirect = token  # Redirection operator: drop it and its target.
        elif set(token) <= set(PUNCTUATION):
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)

    for segment in segments:
        reason = check_segment(segment)
        if reason:
            return reason
    return None


def main():
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
        if not isinstance(command, str):
            raise TypeError("command is not a string")
        reason = check_command(command)
    except Exception as error:  # Fail closed on anything unexpected.
        print(f"BLOCKED: git guardrail could not analyze the command ({error}).", file=sys.stderr)
        return 2
    if reason:
        print(f"BLOCKED by git guardrail: {reason}. Ask the user to run it.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
