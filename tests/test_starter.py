"""Tests for scripts/starter.py. Run: python3 -B -m unittest discover -s tests"""

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # The stack-independent .gitignore does not ignore __pycache__.
KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "scripts"))
import starter  # noqa: E402

ANSWERS = ["--name", "Demo", "--slug", "demo", "--description", "A demo.", "--repo", "someone/demo"]
# Files that the kit root must keep byte-identical to template/ (dogfooding).
PARITY = [
    ".claude/settings.json",
    ".claude/hooks/block-dangerous-git.py",
    ".claude/hooks/test_block_dangerous_git.py",
    ".pre-commit-config.yaml",
    ".github/workflows/ci.yml",
    ".github/dependabot.yml",
    ".editorconfig",
    ".gitattributes",
    ".gitignore",
]
# Facts from the source project that must never reach the payload.
LEAKS = re.compile(r"korean|fuzellier|maxence|/home/|[가-힣]", re.IGNORECASE)
GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@localhost", "-c", "commit.gpgsign=false"]


def tree(path):
    """Hash of every path, mode and content under path (including .git)."""
    if not path.exists():
        return None
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        digest.update(str(item.relative_to(path)).encode())
        if item.is_symlink():
            digest.update(os.readlink(item).encode())
        elif item.is_file():
            digest.update(oct(item.stat().st_mode).encode() + item.read_bytes())
    return digest.hexdigest()


def cli(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = starter.main([str(a) for a in argv])
    return code, out.getvalue()


def init(target, *extra):
    return cli("init", target, *ANSWERS, *extra)


def stamp(target):
    return json.loads((target / starter.STAMP).read_text())


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="starter-test-"))
        self.target = self.tmp / "demo"

    def tearDown(self):
        shutil.rmtree(self.tmp)


class InitTest(TempDirTest):
    def test_empty_directory_then_idempotent_rerun(self):
        code, _ = init(self.target)
        self.assertEqual(code, starter.OK)
        record = stamp(self.target)
        self.assertTrue(record["complete"])
        self.assertTrue((self.target / ".git").is_dir())
        self.assertEqual(sorted(record["files"]), starter.template_files())
        for rel, entry in record["files"].items():
            self.assertEqual(entry["status"], "created")
            self.assertEqual(entry["sha256"], hashlib.sha256((self.target / rel).read_bytes()).hexdigest())
            self.assertEqual(entry["executable"], os.access(self.target / rel, os.X_OK))
            if rel in starter.TEMPLATED:
                self.assertNotRegex((self.target / rel).read_text(), r"@@[A-Z_]+@@")
        self.assertTrue(os.access(self.target / ".claude/hooks/block-dangerous-git.py", os.X_OK))
        self.assertNotIn("skills.txt", record["files"])
        self.assertEqual(oct((self.target / starter.STAMP).stat().st_mode & 0o777), "0o644")
        before = tree(self.target)
        code, out = init(self.target)
        self.assertEqual(code, starter.OK)
        self.assertNotRegex(out, r"(?m)^\s+(create|adopt|conflict)\s")
        self.assertEqual(tree(self.target), before)  # The rewritten stamp is byte-identical.

    def test_dry_run_writes_nothing(self):
        code, out = init(self.target, "--dry-run")
        self.assertEqual(code, starter.OK)
        self.assertIn("Dry run", out)
        self.assertFalse(self.target.exists())
        self.target.mkdir()
        (self.target / "notes.txt").write_text("existing\n")
        before = tree(self.target)
        code, _ = init(self.target, "--dry-run")
        self.assertEqual(code, starter.OK)
        self.assertEqual(tree(self.target), before)
        self.assertFalse((self.target / ".git").exists())

    def test_identical_file_is_adopted(self):
        self.target.mkdir()
        shutil.copy2(starter.TEMPLATE / ".editorconfig", self.target / ".editorconfig")
        code, _ = init(self.target)
        self.assertEqual(code, starter.OK)
        self.assertEqual(stamp(self.target)["files"][".editorconfig"]["status"], "adopted")

    def test_conflicts_write_nothing(self):
        cases = {
            "differs": lambda t: (t / ".gitignore").write_text("node_modules/\n"),
            "exec bit": lambda t: ((t / ".claude/hooks").mkdir(parents=True),  # Same bytes, mode 644.
                                   (t / ".claude/hooks/block-dangerous-git.py").write_bytes(
                                       (starter.TEMPLATE / ".claude/hooks/block-dangerous-git.py").read_bytes())),
            "parent is a file": lambda t: (t / ".claude").write_text("not a directory\n"),
            "destination is a directory": lambda t: (t / "README.md").mkdir(),
        }
        expected = {"differs": "existing file differs", "exec bit": "executable bit differs",
                    "parent is a file": "not a directory on path", "destination is a directory": "not a regular file"}
        for case, make in cases.items():
            with self.subTest(case=case):
                target = self.tmp / case.replace(" ", "-")
                target.mkdir()
                make(target)
                before = tree(target)
                for extra in (["--dry-run"], []):
                    code, out = init(target, *extra)
                    self.assertEqual(code, starter.CONFLICT, out)
                    self.assertIn(expected[case], out)
                    self.assertEqual(tree(target), before)

    def test_skip_conflicts_is_incomplete_then_resumes(self):
        self.target.mkdir()
        (self.target / ".gitignore").write_text("node_modules/\n")
        code, out = init(self.target, "--skip-conflicts")
        self.assertEqual(code, starter.INCOMPLETE)
        self.assertIn("INCOMPLETE", out)
        record = stamp(self.target)
        self.assertFalse(record["complete"])
        self.assertEqual(record["files"][".gitignore"], {"status": "skipped-conflict", "reason": "existing file differs"})
        self.assertEqual((self.target / ".gitignore").read_text(), "node_modules/\n")
        report = starter.Report()
        starter.static_checks(self.target, report)
        self.assertIn(("FAIL", "stamp complete"), [row[:2] for row in report.rows])
        self.assertFalse(report.passed)
        (self.target / ".gitignore").unlink()  # The owner resolves the conflict, then reruns.
        code, _ = init(self.target)
        self.assertEqual(code, starter.OK)
        record = stamp(self.target)
        self.assertTrue(record["complete"])
        self.assertEqual(record["files"][".gitignore"]["status"], "created")

    def test_local_changes_to_owned_files_are_untouched(self):
        init(self.target)
        readme = self.target / "README.md"
        readme.write_text("my own readme\n")
        hook = self.target / ".claude/hooks/block-dangerous-git.py"
        hook.chmod(0o644)
        code, out = init(self.target)
        self.assertEqual(code, starter.OK)
        self.assertIn("modified  README.md", out)
        self.assertIn("modified  .claude/hooks/block-dangerous-git.py", out)
        self.assertEqual(readme.read_text(), "my own readme\n")
        self.assertFalse(os.access(hook, os.X_OK))
        self.assertEqual(stamp(self.target)["files"]["README.md"]["status"], "created")

    def test_interrupted_run_resumes(self):
        init(self.target)
        (self.target / starter.STAMP).unlink()  # Crash before the stamp was written...
        (self.target / "CLAUDE.md").unlink()     # ...and before this file was created.
        code, _ = init(self.target)
        self.assertEqual(code, starter.OK)
        files = stamp(self.target)["files"]
        self.assertEqual(files["CLAUDE.md"]["status"], "created")
        self.assertEqual(files["README.md"]["status"], "adopted")

    def test_answers_are_validated(self):
        bad = {
            "slug": ["--name", "N", "--slug", "Bad Slug", "--description", "D"],
            "repo": ["--name", "N", "--slug", "n", "--description", "D", "--repo", "not-a-repo"],
            "date": ["--name", "N", "--slug", "n", "--description", "D", "--date", "2026-13-40"],
            "missing": ["--name", "N", "--slug", "n"],
        }
        for case, argv in bad.items():
            with self.subTest(case=case):
                code, out = cli("init", self.target, *argv)
                self.assertEqual(code, starter.ERROR, out)
                self.assertFalse(self.target.exists())
        for case, content in {"unknown key": {"color": "red"}, "non-string": {"project_name": 1},
                              "not an object": ["x"], "invalid json": None}.items():
            with self.subTest(case=case):
                answers = self.tmp / "answers.json"
                answers.write_text("{" if content is None else json.dumps(content))
                code, out = cli("init", self.target, "--answers", answers)
                self.assertEqual(code, starter.ERROR, out)
                self.assertNotIn("Traceback", out)
                self.assertFalse(self.target.exists())

    def test_changed_answers_are_refused(self):
        init(self.target)
        before = tree(self.target)
        code, out = cli("init", self.target, "--name", "Other")
        self.assertEqual(code, starter.ERROR)
        self.assertIn("answers differ", out)
        self.assertEqual(tree(self.target), before)

    def test_other_kit_version_adds_new_files_only(self):
        init(self.target)
        template = self.tmp / "template"
        shutil.copytree(starter.TEMPLATE, template, symlinks=True)
        (template / "NEW.md").write_text("new in a later kit\n")
        (template / ".editorconfig").write_text("root = true\n")
        original, starter.TEMPLATE = starter.TEMPLATE, template
        try:
            data = stamp(self.target)
            data["kit_version"] = "v0.0.1"
            (self.target / starter.STAMP).write_text(json.dumps(data))
            editorconfig = (self.target / ".editorconfig").read_bytes()
            code, out = init(self.target)
        finally:
            starter.TEMPLATE = original
        self.assertEqual(code, starter.OK)
        self.assertIn("stamp was written by kit v0.0.1", out)
        self.assertIn("outdated  .editorconfig", out)
        self.assertEqual((self.target / ".editorconfig").read_bytes(), editorconfig)
        self.assertEqual((self.target / "NEW.md").read_text(), "new in a later kit\n")
        self.assertEqual(stamp(self.target)["kit_version"], "v0.0.1")

    def test_symlinks_are_never_followed(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        self.target.mkdir()
        (self.target / ".claude").symlink_to(outside)
        (self.target / ".gitignore").symlink_to(outside / "ignored")
        code, out = init(self.target, "--skip-conflicts")
        self.assertEqual(code, starter.INCOMPLETE)
        self.assertIn("conflict  .claude/settings.json  (symlink on path)", out)
        self.assertIn("conflict  .gitignore  (symlink on path)", out)
        self.assertEqual(list(outside.iterdir()), [])
        link = self.tmp / "link"
        link.symlink_to(outside)
        code, out = init(link)
        self.assertEqual(code, starter.ERROR)
        self.assertIn("is a symlink", out)
        self.assertEqual(list(outside.iterdir()), [])

    def test_nested_repository_needs_opt_in(self):
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)
        before = tree(self.tmp / ".git")
        code, out = init(self.target)
        self.assertEqual(code, starter.ERROR)
        self.assertIn("--allow-nested", out)
        self.assertFalse(self.target.exists())
        self.assertEqual(tree(self.tmp / ".git"), before)
        code, _ = init(self.target, "--allow-nested")
        self.assertEqual(code, starter.OK)
        self.assertTrue((self.target / ".git").is_dir())

    def test_refuses_the_kit_itself(self):
        code, out = init(KIT)
        self.assertEqual(code, starter.ERROR)
        self.assertIn("kit itself", out)


class KitTest(unittest.TestCase):
    def test_template_renders_without_unknown_placeholders(self):
        files = starter.template_files()
        self.assertIn(".claude/hooks/block-dangerous-git.py", files)
        self.assertTrue(all(".." not in Path(rel).parts for rel in files))
        answers = {"project_name": "N", "project_slug": "n", "description": "D", "repo": "",
                   "artifact_language": "English", "bootstrap_date": "2026-01-01"}
        values = starter.placeholder_values(answers, "v0.1.0")
        for rel in starter.TEMPLATED:
            starter.desired_content(rel, values)  # Raises on an unknown placeholder.

    def test_template_leaks_no_source_project_facts(self):
        for path in starter.TEMPLATE.rglob("*"):
            if path.is_file():
                for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    self.assertIsNone(LEAKS.search(line), f"{path.relative_to(KIT)}:{number}: {line}")

    def test_manifest_is_pinned(self):
        installer, source, commit, names = starter.read_manifest()
        self.assertRegex(installer, r"^skills@\d+\.\d+\.\d+$")
        self.assertTrue(source.endswith("@" + commit))
        self.assertEqual(len(names), 27)
        self.assertEqual(len(names), len(set(names)))

    def test_root_parity_files_match_template(self):
        for rel in PARITY:
            with self.subTest(rel=rel):
                root, template = KIT / rel, starter.TEMPLATE / rel
                self.assertTrue(root.is_file(), f"missing root copy: {rel}")
                self.assertEqual(root.read_bytes(), template.read_bytes(), f"{rel} differs from template/")
                self.assertEqual(os.access(root, os.X_OK), os.access(template, os.X_OK), f"{rel} mode differs")

    def test_human_docs_repeat_the_pinned_pre_commit_version(self):
        version = starter.pinned_tool_version(starter.TEMPLATE, "PRE_COMMIT_VERSION")
        for doc in (starter.TEMPLATE / "README.md", KIT / "docs/BOOTSTRAP.md"):
            pins = set(re.findall(r"pre-commit==([\d.]+)", doc.read_text()))
            self.assertEqual(pins, {version}, doc)

    def test_doctor_runs(self):
        code, out = cli("doctor")
        self.assertIn(code, (starter.OK, starter.FAILED))
        self.assertRegex(out, r"(READY|MISSING REQUIRED TOOLS)\n$")


class VersionTest(unittest.TestCase):
    """kit_version against a throwaway kit repository."""

    def setUp(self):
        self.kit = Path(tempfile.mkdtemp(prefix="starter-kit-"))
        self.original, starter.KIT = starter.KIT, self.kit
        (self.kit / "template").mkdir()
        (self.kit / "template/file.txt").write_text("x\n")
        (self.kit / ".gitignore").write_text("*.log\n")

    def tearDown(self):
        starter.KIT = self.original
        shutil.rmtree(self.kit)

    def git(self, *args):
        subprocess.run([*GIT, "-C", str(self.kit), *args], check=True, capture_output=True)

    def test_only_a_clean_tag_is_reported_exactly(self):
        self.assertEqual(starter.kit_version(), "0.0.0+uncommitted")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")
        self.assertRegex(starter.kit_version(), r"^0\.0\.0\+g[0-9a-f]+$")
        self.git("tag", "v0.1.0")
        self.assertEqual(starter.kit_version(), "v0.1.0")
        for dirt in ("template/untracked.txt", "template/ignored.log"):
            with self.subTest(dirt=dirt):
                (self.kit / dirt).write_text("dirt\n")
                self.assertEqual(starter.kit_version(), "v0.1.0-dirty")
                (self.kit / dirt).unlink()
        (self.kit / "template/file.txt").write_text("y\n")
        self.git("commit", "-q", "-am", "change")
        self.assertRegex(starter.kit_version(), r"^v0\.1\.0-1-g[0-9a-f]+$")


class SkillsTest(TempDirTest):
    """Offline: every case here is refused or finished before the installer runs."""

    def setUp(self):
        super().setUp()
        init(self.target)
        _, self.source, self.commit, self.names = starter.read_manifest()

    def fake_install(self, names):
        entries = {}
        for name in names:
            folder = self.target / starter.SKILLS / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_text(f"---\nname: {name}\n---\n")
            entries[name] = {"source": "mattpocock/skills", "sourceType": "github", "commit": self.commit,
                             "ref": self.commit, "computedHash": starter.skill_hash(folder)}
        (self.target / starter.LOCK).write_text(json.dumps({"skills": entries, "version": 2}))
        return entries

    def test_intact_pinned_set_needs_nothing(self):
        self.fake_install(self.names)
        before = tree(self.target)
        code, out = cli("skills", self.target)
        self.assertEqual(code, starter.OK, out)
        self.assertIn("nothing to install", out)
        self.assertEqual(tree(self.target), before)
        report = starter.Report()
        starter.static_checks(self.target, report)
        self.assertIn(("PASS", "skills intact (files match lock computedHash)"), [r[:2] for r in report.rows])

    def test_edited_pinned_skill_is_a_conflict(self):
        self.fake_install(self.names)
        (self.target / starter.SKILLS / "tdd/SKILL.md").write_text("edited\n")
        before = tree(self.target)
        code, out = cli("skills", self.target)
        self.assertEqual(code, starter.CONFLICT)
        self.assertIn("tdd: files differ from the recorded computedHash", out)
        self.assertEqual(tree(self.target), before)
        report = starter.Report()
        starter.static_checks(self.target, report)
        self.assertFalse(report.passed)

    def test_foreign_lock_entry_is_refused_before_install(self):
        entries = self.fake_install(self.names[:1])
        entries["mine"] = {"source": "local", "sourceType": "local", "computedHash": "abc"}
        (self.target / starter.LOCK).write_text(json.dumps({"skills": entries, "version": 2}))
        before = tree(self.target)
        code, out = cli("skills", self.target)
        self.assertEqual(code, starter.CONFLICT)
        self.assertIn("entries outside skills.txt: mine", out)
        self.assertEqual(tree(self.target), before)

    def test_dry_run_lists_the_pinned_command(self):
        before = tree(self.target)
        code, out = cli("skills", self.target, "--dry-run")
        self.assertEqual(code, starter.OK)
        self.assertIn(f"add {self.source} -a claude-code --copy", out)
        self.assertEqual(tree(self.target), before)

    def test_skill_hash_follows_the_installer_rules(self):
        folder = self.tmp / "skill"
        folder.mkdir()
        (folder / "SKILL.md").write_bytes(b"a\r\nb\n")
        lf = starter.skill_hash(folder)
        (folder / "SKILL.md").write_bytes(b"a\nb\n")
        self.assertEqual(starter.skill_hash(folder), lf)          # CRLF normalized.
        (folder / "metadata.json").write_text("{}")
        (folder / "__pycache__").mkdir()
        (folder / "__pycache__/x.pyc").write_bytes(b"\0")
        self.assertEqual(starter.skill_hash(folder), lf)          # Exclusions.
        (folder / "extra.md").write_text("x")
        self.assertNotEqual(starter.skill_hash(folder), lf)


class LinkSkillTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="starter-home-"))
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        self.link = self.home / ".claude/skills/bootstrap-project"

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        shutil.rmtree(self.home)

    def test_creates_link_once(self):
        self.assertEqual(cli("link-skill", "--dry-run")[0], starter.OK)
        self.assertFalse(self.link.exists())
        self.assertEqual(cli("link-skill")[0], starter.OK)
        self.assertEqual(self.link.resolve(), starter.SKILL_DIR.resolve())
        self.assertEqual(cli("link-skill")[0], starter.OK)

    def test_refuses_existing_personal_skill(self):
        self.link.mkdir(parents=True)
        (self.link / "SKILL.md").write_text("mine\n")
        self.assertEqual(cli("link-skill")[0], starter.CONFLICT)
        self.assertEqual((self.link / "SKILL.md").read_text(), "mine\n")

    def test_refuses_foreign_symlink(self):
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.home)
        self.assertEqual(cli("link-skill")[0], starter.CONFLICT)
        self.assertEqual(Path(os.readlink(self.link)), self.home)


@unittest.skipUnless(shutil.which("uvx"), "uvx is required for the verify integration tests")
class VerifyTest(TempDirTest):
    """Slow: runs the pinned pre-commit in isolated copies (network on first run)."""

    def setUp(self):
        super().setUp()
        init(self.target)
        version = starter.pinned_tool_version(self.target, "PRE_COMMIT_VERSION")
        subprocess.run(["uvx", f"pre-commit@{version}", "install"], cwd=self.target, check=True, capture_output=True)

    def verify(self, *extra):
        before = tree(self.target)
        code, out = cli("verify", self.target, *extra)
        self.assertEqual(tree(self.target), before, "verify modified the target")
        return code, out

    def test_clean_candidate_is_verified_including_untracked_files(self):
        code, out = self.verify()
        self.assertEqual(code, starter.OK, out)
        self.assertTrue(out.endswith("VERIFIED\n"))
        self.assertIn(f"candidate: {len(starter.template_files()) + 1} tracked and untracked", out)

    def test_fixer_change_fails_without_touching_the_target(self):
        (self.target / "notes.txt").write_text("trailing space \n")
        code, out = self.verify()
        self.assertEqual(code, starter.FAILED)
        self.assertIn("hooks modified files", out)

    def test_ignored_baseline_file_is_not_verified(self):
        (self.target / ".git/info/exclude").write_text("CLAUDE.md\n")
        code, out = self.verify()
        self.assertEqual(code, starter.FAILED)
        self.assertIn("not checked: 1 ignored path(s): CLAUDE.md", out)
        self.assertIn("FAIL      baseline files present: CLAUDE.md", out)

    def test_nested_repository_is_reported_not_checked(self):
        subprocess.run(["git", "init", "-q", str(self.target / "sub")], check=True)
        (self.target / "sub/file.txt").write_text("x\n")
        code, out = self.verify()
        self.assertEqual(code, starter.OK, out)
        self.assertIn("nested repositories or submodules: sub/", out)

    def test_fresh_clone_covers_only_the_commit(self):
        subprocess.run([*GIT, "add", "-A"], cwd=self.target, check=True)
        subprocess.run([*GIT, "commit", "-q", "--no-verify", "-m", "bootstrap"], cwd=self.target, check=True)
        (self.target / "notes.txt").write_text("trailing space \n")  # Uncommitted: not covered.
        code, out = self.verify("--fresh-clone")
        self.assertEqual(code, starter.OK, out)
        self.assertIn("fresh clone of committed HEAD", out)
        self.assertIn("not covered: 1 uncommitted change(s)", out)


if __name__ == "__main__":
    unittest.main()
