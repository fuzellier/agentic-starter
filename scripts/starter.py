#!/usr/bin/env python3
"""agentic-starter CLI: doctor | init | skills | verify | link-skill.

Standard library only. Commands that write plan every action first, support
--dry-run and never overwrite an existing file. Procedure: docs/BOOTSTRAP.md.
"""

import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
TEMPLATE = KIT / "template"
SKILL_DIR = KIT / "skills" / "bootstrap-project"
MANIFEST = TEMPLATE / "skills.txt"
NOT_COPIED = {"skills.txt"}  # Template files read by the kit, never installed.
TEMPLATED = {"README.md", "CLAUDE.md", "docs/engineering/AGENTIC_ENGINEERING_PLAYBOOK.md"}
STAMP = ".agentic-starter.json"
SKILLS = ".claude/skills"
LOCK = "skills-lock.json"
PLACEHOLDER = re.compile(r"@@[A-Z_]+@@")
SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
ANSWER_KEYS = ("project_name", "project_slug", "description", "repo", "artifact_language", "bootstrap_date")

# Exit codes.
OK, FAILED, ERROR, CONFLICT, INCOMPLETE = 0, 1, 2, 3, 4

PlanItem = collections.namedtuple("PlanItem", "rel action detail content executable")


class UserError(Exception):
    """A problem to report in one line, without a traceback."""


def run(cmd, cwd=None, check=False):
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise UserError(f"{' '.join(cmd)} failed ({result.returncode}): {result.stderr.strip()[-500:]}")
    return result


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def is_executable(path):
    return path.is_file() and os.access(path, os.X_OK)


# --- Kit identity -----------------------------------------------------------


def kit_version():
    """The exact tag only for a clean tagged checkout; anything else is marked."""
    described = run(["git", "-C", str(KIT), "describe", "--tags", "--always"])
    if described.returncode != 0:
        return "0.0.0+uncommitted"
    version = described.stdout.strip()
    if not re.match(r"^v\d", version):
        version = f"0.0.0+g{version}"
    # --ignored: an ignored file under template/ is still installed, so it counts.
    status = run(["git", "-C", str(KIT), "status", "--porcelain", "--ignored", "--untracked-files=all",
                  "--", "template", "scripts", "skills"])
    return version + ("-dirty" if status.stdout.strip() else "")


def kit_commit():
    head = run(["git", "-C", str(KIT), "rev-parse", "HEAD"])
    return head.stdout.strip() if head.returncode == 0 else None


# --- Template ---------------------------------------------------------------


def template_files():
    """Relative POSIX paths of every installable template file."""
    files = []
    for path in sorted(TEMPLATE.rglob("*")):
        rel = path.relative_to(TEMPLATE).as_posix()
        if path.is_symlink():
            raise UserError(f"template entry is a symlink: {rel}")
        if path.is_file() and rel not in NOT_COPIED:
            files.append(rel)
    return files


def placeholder_values(answers, version):
    repo = answers["repo"]
    return {
        "PROJECT_NAME": answers["project_name"],
        "PROJECT_SLUG": answers["project_slug"],
        "DESCRIPTION": answers["description"],
        "REPO_URL": f"https://github.com/{repo}.git" if repo else "<repository-url>",
        "ARTIFACT_LANGUAGE": answers["artifact_language"],
        "BOOTSTRAP_DATE": answers["bootstrap_date"],
        "KIT_VERSION": version,
    }


def desired_content(rel, values):
    data = (TEMPLATE / rel).read_bytes()
    if rel not in TEMPLATED:
        return data
    text = data.decode("utf-8")
    for key, value in values.items():
        text = text.replace(f"@@{key}@@", value)
    leftover = PLACEHOLDER.findall(text)
    if leftover:
        raise UserError(f"unresolved placeholders in {rel}: {sorted(set(leftover))}")
    return text.encode("utf-8")


# --- Answers and stamp ------------------------------------------------------


def read_stamp(target):
    path = target / STAMP
    if path.is_symlink():
        raise UserError(f"{STAMP} is a symlink")
    if not path.exists():
        return None
    try:
        stamp = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise UserError(f"{STAMP} is not valid JSON: {error}") from error
    required = {"kit_version", "kit_commit", "answers", "complete", "files"}
    if not isinstance(stamp, dict) or not required <= set(stamp) or not isinstance(stamp["files"], dict):
        raise UserError(f"{STAMP} is not a valid stamp")
    return stamp


def collect_answers(args, stamp):
    given = {}
    if args.answers:
        try:
            loaded = json.loads(Path(args.answers).read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise UserError(f"{args.answers} is not valid JSON: {error}") from error
        if not isinstance(loaded, dict):
            raise UserError(f"{args.answers} must hold a JSON object")
        given.update(loaded)
    for key in ANSWER_KEYS:
        if getattr(args, key, None) is not None:
            given[key] = getattr(args, key)
    unknown = set(given) - set(ANSWER_KEYS)
    if unknown:
        raise UserError(f"unknown answers: {sorted(unknown)}")
    if any(not isinstance(value, str) for value in given.values()):
        raise UserError("every answer must be a string")
    if stamp:
        changed = {k for k, v in given.items() if stamp["answers"].get(k) != v}
        if changed:
            raise UserError(f"answers differ from {STAMP} ({', '.join(sorted(changed))}). Init does not rewrite "
                            "rendered files: edit them by hand, or start over in a new directory.")
        return dict(stamp["answers"])
    answers = {"repo": "", "artifact_language": "English", "bootstrap_date": datetime.date.today().isoformat()}
    answers.update(given)
    for key in ("project_name", "project_slug", "description", "artifact_language"):
        if not answers.get(key):
            raise UserError(f"missing answer: {key}")
    if not SLUG.match(answers["project_slug"]):
        raise UserError("project_slug must match [a-z0-9][a-z0-9._-]*")
    if answers["repo"] and not REPO.match(answers["repo"]):
        raise UserError("repo must look like owner/name")
    try:
        datetime.date.fromisoformat(answers["bootstrap_date"])
    except ValueError as error:
        raise UserError("bootstrap_date must be a YYYY-MM-DD date") from error
    return answers


# --- init -------------------------------------------------------------------


def nested_repo(target):
    """Top level of an enclosing Git repository, if target is inside one."""
    probe = target
    while not probe.exists():
        probe = probe.parent
    top = run(["git", "-C", str(probe), "rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        return None
    top_path = Path(top.stdout.strip()).resolve()
    return None if top_path == target.resolve() else top_path


def path_problem(target, rel):
    """Why rel cannot be written safely below target, or None."""
    current = target
    parts = Path(rel).parts
    for index, part in enumerate(parts):
        current = current / part
        if current.is_symlink():
            return "symlink on path"
        last = index == len(parts) - 1
        if current.exists() and not last and not current.is_dir():
            return "not a directory on path"
        if current.exists() and last and not current.is_file():
            return "not a regular file"
    return None


def plan_init(target, answers, stamp, version):
    values = placeholder_values(answers, version)
    recorded = stamp["files"] if stamp else {}
    plan = []
    for rel in template_files():
        content = desired_content(rel, values)
        executable = is_executable(TEMPLATE / rel)
        dest = target / rel
        record = recorded.get(rel, {})
        owned = record.get("status") in {"created", "adopted"}
        item = lambda action, detail="": PlanItem(rel, action, detail, content, executable)  # noqa: E731
        problem = path_problem(target, rel)
        if problem:
            plan.append(item("conflict", problem))
        elif not dest.exists():
            plan.append(item("create", "previously created, now missing" if owned else ""))
        else:
            current, current_exec = dest.read_bytes(), is_executable(dest)
            if current == content and current_exec == executable:
                plan.append(item("keep" if owned else "adopt"))
            elif owned and sha256(current) == record.get("sha256") and current_exec == record.get("executable"):
                plan.append(item("outdated", "unchanged since install; the template changed: port by hand"))
            elif owned:
                plan.append(item("modified", "modified locally"))
            elif current == content:
                plan.append(item("conflict", "executable bit differs"))
            else:
                plan.append(item("conflict", "existing file differs"))
    return plan


def write_stamp(target, stamp):
    data = (json.dumps(stamp, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=target, prefix=".agentic-starter.", suffix=".tmp")
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(tmp, 0o644)
    os.replace(tmp, target / STAMP)


def cmd_init(args):
    target = Path(args.dir).expanduser().absolute()
    if target.is_symlink():
        raise UserError(f"{target} is a symlink; pass the real directory")
    if target.resolve() == KIT:
        raise UserError("refusing to initialize the kit itself; root dogfood files are synced by hand")
    if target.exists() and not target.is_dir():
        raise UserError(f"{target} is not a directory")
    stamp = read_stamp(target) if target.exists() else None
    answers = collect_answers(args, stamp)
    version = kit_version()
    plan = plan_init(target, answers, stamp, version)

    enclosing = nested_repo(target) if not (target / ".git").exists() else None
    if enclosing and not args.allow_nested:
        raise UserError(f"{target} is inside the Git repository {enclosing}. "
                        "Use --allow-nested to init a nested repository.")
    if stamp and stamp["kit_version"] != version:
        print(f"note: stamp was written by kit {stamp['kit_version']}; this kit is {version}. "
              "Existing files are never changed; see CHANGELOG.md upgrade notes.")

    conflicts = [item for item in plan if item.action == "conflict"]
    print(f"Init plan for {target} (kit {version}):")
    for item in plan:
        print(f"  {item.action:9} {item.rel}" + (f"  ({item.detail})" if item.detail else ""))
    if not (target / ".git").exists():
        print("  git-init  .git")
    if conflicts and not args.skip_conflicts:
        print(f"{len(conflicts)} conflict(s). Nothing written. Resolve them, or rerun with --skip-conflicts.")
        return CONFLICT
    if args.dry_run:
        print("Dry run: nothing written.")
        return INCOMPLETE if conflicts else OK

    target.mkdir(parents=True, exist_ok=True)
    if not (target / ".git").exists():
        run(["git", "init", "-q", "-b", "main", str(target)], check=True)
    files = {}
    for item in plan:
        dest = target / item.rel
        if item.action == "create":
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(dest, "xb") as handle:  # Exclusive create: never overwrites.
                handle.write(item.content)
            if item.executable:
                dest.chmod(dest.stat().st_mode | 0o111)
            files[item.rel] = {"status": "created", "sha256": sha256(item.content), "executable": item.executable}
        elif item.action == "adopt":
            files[item.rel] = {"status": "adopted", "sha256": sha256(item.content), "executable": item.executable}
        elif item.action == "conflict":
            files[item.rel] = {"status": "skipped-conflict", "reason": item.detail}
        else:  # keep, outdated, modified: ownership as recorded.
            files[item.rel] = stamp["files"][item.rel]
    write_stamp(target, {
        "kit": "agentic-starter",
        "kit_version": stamp["kit_version"] if stamp else version,
        "kit_commit": stamp["kit_commit"] if stamp else kit_commit(),
        "last_init_kit_version": version,
        "answers": answers,
        "complete": not conflicts,
        "files": files,
    })
    if conflicts:
        print(f"INCOMPLETE: {len(conflicts)} conflict(s) skipped and not owned. Resolve them, then rerun init.")
        return INCOMPLETE
    print("Init complete. Next: docs/BOOTSTRAP.md phase 4.")
    return OK


# --- Skills manifest and installed-skill hashing ---------------------------


def read_manifest():
    """(installer, source, commit, names) from template/skills.txt."""
    installer = source = None
    names = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("installer:"):
            installer = line.split(":", 1)[1].strip()
        elif line.startswith("source:"):
            source = line.split(":", 1)[1].strip()
        else:
            names.append(line)
    if not installer or not source or not re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", source):
        raise UserError("skills.txt needs 'installer:' and a pinned 'source: owner/repo@<40-hex commit>'")
    return installer, source, source.rsplit("@", 1)[1], names


def skill_hash(folder):
    """The installer's computedHash (skills@1.11.0 hashSkillFiles), for copied skills.

    Files sorted by path; each contributes path NUL length NUL content, CRLF
    normalized unless binary. metadata.json and .git/__pycache__/__pypackages__
    are excluded. Returns None if the folder holds a symlink (not a plain copy).
    """
    entries = []
    for item in folder.rglob("*"):
        parts = item.relative_to(folder).parts
        if any(p in {".git", "__pycache__", "__pypackages__"} for p in parts[:-1]) or (
                item.is_dir() and parts[-1] in {".git", "__pycache__", "__pypackages__"}):
            continue
        if item.is_symlink():
            return None
        if item.is_file() and parts[-1] != "metadata.json":
            content = item.read_bytes()
            if b"\0" not in content:
                content = content.replace(b"\r\n", b"\n")
            entries.append(("/".join(parts).encode("utf-8"), content))
    digest = hashlib.sha256()
    for path, content in sorted(entries):
        digest.update(path + b"\0" + str(len(content)).encode() + b"\0" + content)
    return digest.hexdigest()


def read_lock(target):
    lock = target / LOCK
    if not lock.exists():
        return None
    skills = json.loads(lock.read_text(encoding="utf-8")).get("skills", {})
    if not isinstance(skills, dict):
        raise UserError(f"{LOCK} has no 'skills' object")
    return skills


def skill_status(target, name, entry, commit):
    """None if the skill is installed intact at the pinned commit, else why not."""
    folder = target / SKILLS / name
    if not entry:
        return "no lock entry"
    if entry.get("commit") != commit:
        return f"lock records commit {str(entry.get('commit'))[:12]}, not {commit[:12]}"
    if not (folder / "SKILL.md").is_file():
        return "folder missing"
    if skill_hash(folder) != entry.get("computedHash"):
        return "files differ from the recorded computedHash"
    return None


# --- verify -----------------------------------------------------------------


class Report:
    def __init__(self):
        self.rows = []  # (status, name, detail, optional)

    def add(self, status, name, detail="", optional=False):
        self.rows.append((status, name, detail, optional))

    def check(self, ok, name, detail=""):
        self.add("PASS" if ok else "FAIL", name, "" if ok else detail)

    def print(self):
        for status, name, detail, _ in self.rows:
            print(f"{status:9} {name}" + (f": {detail}" if detail else ""))

    @property
    def passed(self):
        return all(status in {"PASS", "INFO"} or (status == "NOT RUN" and optional)
                   for status, _, _, optional in self.rows)


def pinned_tool_version(root, name):
    ci = root / ".github/workflows/ci.yml"
    match = re.search(rf'{name}: "([^"]+)"', ci.read_text(encoding="utf-8")) if ci.is_file() else None
    return match.group(1) if match else None


def static_checks(root, report):
    """Read-only checks of the files under root."""
    try:
        stamp = read_stamp(root)
        if stamp is None:
            report.check(False, "stamp", f"{STAMP} missing; run starter.py init")
        else:
            skipped = [r for r, f in stamp["files"].items() if f.get("status") == "skipped-conflict"]
            report.check(stamp["complete"] is True and not skipped, "stamp complete",
                         "init skipped conflicts: " + ", ".join(skipped))
    except UserError as error:
        report.check(False, "stamp", str(error))
    missing = [rel for rel in template_files() if not (root / rel).is_file()]
    report.check(not missing, "baseline files present", ", ".join(missing))
    leftovers = [rel for rel in TEMPLATED if (root / rel).is_file()
                 and PLACEHOLDER.search((root / rel).read_text(encoding="utf-8"))]
    report.check(not leftovers, "no unrendered placeholders", ", ".join(leftovers))

    try:
        hooks = json.loads((root / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        entries = [h for entry in hooks for h in entry["hooks"]]
        paths = [m for h in entries for m in re.findall(r"\.claude/hooks/[\w.-]+", h["command"])]
        ok = bool(paths) and all((root / p).is_file() for p in paths)
        blocking = all(h.get("onFailure") == "block" for h in entries)
        report.check(ok and blocking, "guardrail hook wired (fail closed)",
                     f"hook paths {paths}, onFailure block: {blocking}")
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        report.check(False, "guardrail hook wired (fail closed)", repr(error))

    try:
        ci = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        config = (root / ".pre-commit-config.yaml").read_text(encoding="utf-8")
        version = re.search(r'GITLEAKS_VERSION: "([^"]+)"', ci).group(1)
        commit = re.search(r'GITLEAKS_COMMIT: "([^"]+)"', ci).group(1)
        expected = f"rev: {commit} # frozen: v{version}"
        actual = re.search(r"repo: https://github.com/gitleaks/gitleaks\n\s*(rev: .*)", config).group(1).strip()
        report.check(actual == expected, "gitleaks pins match", f"pre-commit '{actual}' vs CI '{expected}'")
    except (OSError, AttributeError) as error:
        report.check(False, "gitleaks pins match", repr(error))

    try:
        entries = read_lock(root)
    except (UserError, json.JSONDecodeError) as error:
        report.check(False, "skills intact", str(error))
        return
    if entries is None:
        report.add("NOT RUN", "skills intact", "skills not installed (starter.py skills)", optional=True)
        return
    _, _, commit, names = read_manifest()
    broken = [f"{n} ({why})" for n in names
              if (why := skill_status(root, n, entries.get(n), entries.get(n, {}).get("commit") or commit))]
    report.check(not broken, "skills intact (files match lock computedHash)", "; ".join(broken))
    other = sorted({e.get("commit") for n, e in entries.items() if n in names} - {commit})
    if other:
        report.add("INFO", "skills pin", f"installed at {', '.join(c[:12] for c in other if c)}; "
                                         f"this kit pins {commit[:12]}")


def dynamic_checks(root, report):
    """Checks that may write files. Only ever run on a throwaway copy."""
    version = pinned_tool_version(root, "PRE_COMMIT_VERSION")
    if not version:
        report.add("NOT RUN", "pre-commit run --all-files", "PRE_COMMIT_VERSION not found in ci.yml")
    elif not shutil.which("uvx"):
        report.add("NOT RUN", "pre-commit run --all-files", "uvx not found")
    else:
        result = run(["uvx", f"pre-commit@{version}", "run", "--all-files", "--show-diff-on-failure"], cwd=root)
        changed = run(["git", "status", "--porcelain"], cwd=root).stdout.strip()
        detail = ("hooks modified files: " + changed + "\n" if changed else "") + (result.stdout + result.stderr)[-3000:]
        report.check(result.returncode == 0 and not changed, f"pre-commit {version} run --all-files", detail)
    tests = root / ".claude/hooks/test_block_dangerous_git.py"
    if not tests.is_file():
        report.add("NOT RUN", "guardrail regression tests", "test file missing")
    else:
        result = run([sys.executable, str(tests)], cwd=root)
        report.check(result.returncode == 0, "guardrail regression tests", result.stderr[-2000:])


def git_lines(args, cwd):
    return [line for line in run(["git", *args], cwd=cwd, check=True).stdout.split("\0") if line]


def snapshot(target, dest, report):
    """Copy tracked and untracked non-ignored files into a fresh repository."""
    count, skipped = 0, []
    for rel in sorted(set(git_lines(["ls-files", "-z", "-c", "-o", "--exclude-standard"], target))):
        source = target / rel
        if source.is_symlink():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(os.readlink(source), dest / rel)
        elif source.is_file():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest / rel)
        elif source.exists():
            skipped.append(rel)  # A nested repository or submodule.
            continue
        else:
            continue  # Deleted in the working tree: absent from the candidate too.
        count += 1
    if skipped:
        report.add("INFO", "not checked", "nested repositories or submodules: " + ", ".join(skipped))
    git = ["git", "-c", "user.name=verify", "-c", "user.email=verify@localhost", "-c", "commit.gpgsign=false"]
    run(["git", "init", "-q", "-b", "main"], cwd=dest, check=True)
    run(git + ["add", "-A"], cwd=dest, check=True)
    run(git + ["commit", "-q", "--no-verify", "--allow-empty", "-m", "candidate snapshot"], cwd=dest, check=True)
    return count


def cmd_verify(args):
    target = Path(args.dir).expanduser().resolve()
    if not target.is_dir():
        raise UserError(f"{target} is not a directory")
    if run(["git", "rev-parse", "--show-toplevel"], cwd=target).stdout.strip() != str(target):
        raise UserError(f"{target} is not the top level of a Git repository")
    report = Report()
    ignored = git_lines(["ls-files", "-z", "-o", "-i", "--exclude-standard", "--directory"], target)
    with tempfile.TemporaryDirectory(prefix="starter-verify-") as tmp:
        if args.fresh_clone:
            if run(["git", "rev-parse", "HEAD"], cwd=target).returncode != 0:
                raise UserError("no commit to clone; --fresh-clone verifies the committed state only")
            head = run(["git", "rev-parse", "--short", "HEAD"], cwd=target).stdout.strip()
            root = Path(tmp) / "clone"
            run(["git", "clone", "-q", str(target), str(root)], check=True)
            report.add("INFO", "mode", f"fresh clone of committed HEAD {head}")
            pending = run(["git", "status", "--porcelain"], cwd=target).stdout.splitlines()
            if pending:
                report.add("INFO", "not covered", f"{len(pending)} uncommitted change(s) in the working tree")
        else:
            root = Path(tmp) / "candidate"
            root.mkdir()
            count = snapshot(target, root, report)
            report.add("INFO", "mode", f"candidate: {count} tracked and untracked non-ignored file(s) "
                                       "copied to an isolated repository; every check below runs on that copy")
            hook = target / ".git/hooks/pre-commit"
            report.check(hook.is_file() and "pre-commit" in hook.read_text(errors="replace"),
                         "pre-commit hook installed in the target", "run: pre-commit install")
        if ignored:
            report.add("INFO", "not checked", f"{len(ignored)} ignored path(s): " + ", ".join(ignored[:10]))
        static_checks(root, report)
        if args.fresh_clone:
            version = pinned_tool_version(root, "PRE_COMMIT_VERSION")
            if version and shutil.which("uvx"):
                installed = run(["uvx", f"pre-commit@{version}", "install"], cwd=root)
                report.check(installed.returncode == 0, "README setup: pre-commit install", installed.stderr)
            else:
                report.add("NOT RUN", "README setup: pre-commit install", "uvx or PRE_COMMIT_VERSION missing")
        dynamic_checks(root, report)
    report.print()
    print("VERIFIED" if report.passed else "NOT VERIFIED")
    return OK if report.passed else FAILED


# --- skills -----------------------------------------------------------------


def files_outside_skills(target):
    """Content hash of every file except .git, the skills folder and the lock."""
    state = {}
    for item in target.rglob("*"):
        rel = item.relative_to(target).as_posix()
        if rel.split("/")[0] == ".git" or rel == LOCK or rel == SKILLS or rel.startswith(SKILLS + "/"):
            continue
        state[rel] = os.readlink(item) if item.is_symlink() else sha256(item.read_bytes()) if item.is_file() else "dir"
    return state


def folder_state(target):
    skills = target / SKILLS
    return {p.name: (os.readlink(p) if p.is_symlink() else skill_hash(p) if p.is_dir() else sha256(p.read_bytes()))
            for p in skills.iterdir()} if skills.is_dir() else {}


def listed_upstream_skills(installer, source, target):
    """Skill names at the pinned source, parsed from the pinned installer's --list output."""
    listing = run(["npx", "-y", installer, "add", source, "--list"], cwd=target)
    plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", listing.stdout)
    return set(re.findall(r"^│    ([a-z][a-z0-9-]+)\s*$", plain, re.M)) if listing.returncode == 0 else set()


def dangling_references(target, universe, installed):
    """Installed skills that name an upstream skill which is not installed."""
    found = {}
    for skill in installed:
        for doc in (target / SKILLS / skill).rglob("*.md"):
            text = doc.read_text(encoding="utf-8", errors="replace")
            for name in universe - installed:
                if re.search(rf"`/?{re.escape(name)}`|(?<![\w/-])/{re.escape(name)}\b", text):
                    found.setdefault(skill, set()).add(name)
    return found


def cmd_skills(args):
    target = Path(args.dir).expanduser().resolve()
    if not (target / ".git").exists():
        raise UserError(f"{target} is not a Git repository; run init first")
    installer, source, commit, names = read_manifest()
    entries = read_lock(target) or {}
    folders = folder_state(target)

    # v0.1 support boundary: skills@1.11.0 may rewrite lock entries it did not
    # write, so a lock holding entries outside the manifest is refused up front.
    foreign = sorted(set(entries) - set(names))
    present, todo, conflicts = [], [], []
    for name in names:
        if name not in folders and name not in entries:
            todo.append(name)
        elif (why := skill_status(target, name, entries.get(name), commit)) is None:
            present.append(name)
        else:
            conflicts.append(f"{name}: {why}")
    print(f"Skills plan ({installer}, {source}): {len(todo)} to install, {len(present)} already intact.")
    for item in conflicts:
        print(f"  conflict  {item}")
    if foreign:
        print(f"  unsupported  {LOCK} has entries outside skills.txt: {', '.join(foreign)}")
    if conflicts or foreign:
        print("Nothing installed. v0.1 supports a project with no skills-lock.json, or one that holds only "
              "skills from skills.txt. Reconcile the listed items by hand first (docs/BOOTSTRAP.md phase 5).")
        return CONFLICT
    command = ["npx", "-y", installer, "add", source, "-a", "claude-code", "--copy", "-y", "--no-gitignore",
               "--skill", *todo]
    if not todo:
        print("  nothing to install")
        return OK
    print("  " + " ".join(command))
    if args.dry_run:
        print("Dry run: nothing written.")
        return OK
    if not shutil.which("npx"):
        raise UserError("npx not found (Node.js is required for skill installation)")

    before_files, lock_text = files_outside_skills(target), (target / LOCK).read_text() if entries else None
    result = subprocess.run(command, cwd=target)
    after_entries = read_lock(target) or {}
    after_folders = folder_state(target)
    problems = []
    if result.returncode != 0:
        problems.append(f"installer exited {result.returncode}")
    problems += [f"pre-existing skill folder changed: {n}" for n, h in folders.items() if after_folders.get(n) != h]
    problems += [f"pre-existing lock entry changed: {n}" for n, e in entries.items() if after_entries.get(n) != e]
    problems += [f"{n}: {why}" for n in todo if (why := skill_status(target, n, after_entries.get(n), commit))]
    problems += [f"unexpected lock entry: {n}" for n in set(after_entries) - set(names)]
    after_files = files_outside_skills(target)
    stray = sorted(p for p in set(before_files) | set(after_files) if before_files.get(p) != after_files.get(p))
    if stray:
        problems.append("changes outside .claude/skills/ and skills-lock.json: " + ", ".join(stray))
    listed = listed_upstream_skills(installer, source, target)
    if not set(names) <= listed:
        problems.append("dependency audit not run: could not list the upstream skills at the pinned commit")
    else:
        for skill, refs in sorted(dangling_references(target, listed, set(names)).items()):
            problems.append(f"dependency audit: {skill} references uninstalled {', '.join(sorted(refs))}")
    print(f"Upstream skills at the pin: {len(listed)}; installed from skills.txt: {len(names)}.")
    if problems:
        print("PROBLEMS (nothing was reverted):")
        for item in problems:
            print(f"  {item}")
        print(f"Review with: git status -- {SKILLS} {LOCK}" + (
            f"; the lock before this run was:\n{lock_text}" if lock_text else ""))
        return FAILED
    print(f"Skills installed intact at the pinned commit; dependency set closed. Review: git diff -- {LOCK}")
    return OK


# --- doctor -----------------------------------------------------------------


def tool_version(cmd):
    if not shutil.which(cmd[0]):
        return None
    result = run(cmd)
    output = (result.stdout or result.stderr).strip()
    return output.splitlines()[0] if result.returncode == 0 and output else "present (version unknown)"


def cmd_doctor(args):
    target = Path(args.dir).expanduser().absolute() if args.dir else Path.cwd()
    report = Report()
    for name, cmd in (("git", ["git", "--version"]), ("python3", ["python3", "--version"]),
                      ("uv", ["uv", "--version"])):
        version = tool_version(cmd)
        report.check(version is not None, f"required: {name}", "not found")
        if version:
            report.rows[-1] = ("PASS", f"required: {name}", version, False)
    report.check(sys.version_info >= (3, 10), "required: python >= 3.10", sys.version.split()[0])
    pinned = pinned_tool_version(TEMPLATE, "PRE_COMMIT_VERSION")
    found = tool_version(["pre-commit", "--version"])
    if found and pinned and pinned in found:
        report.add("PASS", "pre-commit", found)
    else:
        report.add("WARN", "pre-commit", f"found {found or 'none'}; phase 6 installs {pinned}")
    for name, cmd in (("npx (skills)", ["npx", "--version"]), ("gh", ["gh", "--version"]),
                      ("claude", ["claude", "--version"])):
        version = tool_version(cmd)
        report.add("PASS" if version else "WARN", f"optional: {name}", version or "not found")
    if shutil.which("gh"):
        auth = run(["gh", "auth", "status"])
        report.add("PASS" if auth.returncode == 0 else "WARN", "gh auth status",
                   "" if auth.returncode == 0 else "not logged in")
    for key in ("user.name", "user.email"):
        value = run(["git", "config", key]).stdout.strip()
        report.add("PASS" if value else "WARN", f"git {key}", "" if value else "not set")
    if str(target).startswith("/mnt/"):
        report.add("WARN", "location", f"{target} is on the Windows filesystem; use the Linux filesystem")
    report.print()
    ready = all(status == "PASS" for status, name, _, _ in report.rows if name.startswith("required"))
    print("READY" if ready else "MISSING REQUIRED TOOLS")
    return OK if ready else FAILED


# --- link-skill -------------------------------------------------------------


def cmd_link_skill(args):
    link = Path.home() / ".claude/skills/bootstrap-project"
    if link.is_symlink() and link.resolve() == SKILL_DIR.resolve():
        print(f"Already linked: {link} -> {SKILL_DIR}")
        return OK
    if link.exists() or link.is_symlink():
        print(f"Refusing: {link} already exists and is not a link to this kit. Nothing changed.")
        return CONFLICT
    print(f"Plan: symlink {link} -> {SKILL_DIR}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return OK
    link.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(SKILL_DIR, link)
    print("Linked.")
    return OK


def main(argv=None):
    parser = argparse.ArgumentParser(prog="starter.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="check prerequisites (read-only)")
    doctor.add_argument("dir", nargs="?")

    init = sub.add_parser("init", help="install the baseline into a directory (never overwrites)")
    init.add_argument("dir")
    init.add_argument("--answers", help="JSON file with the answers")
    init.add_argument("--name", dest="project_name")
    init.add_argument("--slug", dest="project_slug")
    init.add_argument("--description")
    init.add_argument("--repo", help="owner/name on GitHub (optional)")
    init.add_argument("--language", dest="artifact_language")
    init.add_argument("--date", dest="bootstrap_date")
    init.add_argument("--dry-run", action="store_true")
    init.add_argument("--skip-conflicts", action="store_true")
    init.add_argument("--allow-nested", action="store_true")

    skills = sub.add_parser("skills", help="install the pinned upstream skills (network)")
    skills.add_argument("dir")
    skills.add_argument("--dry-run", action="store_true")

    verify = sub.add_parser("verify", help="verify a project without modifying it")
    verify.add_argument("dir")
    verify.add_argument("--fresh-clone", action="store_true", help="verify the committed state in a fresh clone")

    link = sub.add_parser("link-skill", help="symlink the bootstrap-project skill into ~/.claude/skills")
    link.add_argument("--dry-run", action="store_true")

    args = parser.parse_args(argv)
    handler = {"doctor": cmd_doctor, "init": cmd_init, "skills": cmd_skills,
               "verify": cmd_verify, "link-skill": cmd_link_skill}[args.command]
    try:
        return handler(args)
    except (UserError, OSError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return ERROR


if __name__ == "__main__":
    sys.exit(main())
