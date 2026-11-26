"""End-to-end tests for the ticket-workflow template: installer, tasks_status.

Run from the repo root:  python3 -m unittest discover -s tests -v
Stdlib only. Each test builds a throwaway git repo and installs the template with the
real install.sh. This tier doesn't require the memory bank to be present to install
(a warning is printed if it's missing), so tests don't bother installing it either,
except where a test specifically wants to check the AGENTS.md merge-vs-overwrite path.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent


class Project:
    """A temp git repo with the template installed."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.env = {**os.environ, "CLAUDE_PROJECT_DIR": str(root)}

    def sh(self, *cmd: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(cmd, cwd=self.root, env=self.env, capture_output=True, text=True, check=check)

    def git(self, *args: str) -> str:
        return self.sh("git", *args).stdout.strip()

    def write(self, rel: str, text: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def commit(self, msg: str = "wip") -> None:
        self.git("add", "-A")
        self.git("commit", "-qm", msg)

    def status(self, *args: str) -> subprocess.CompletedProcess:
        return self.sh("python3", "scripts/tasks_status.py", *args, check=False)


class TemplateTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = Path(tempfile.mkdtemp(prefix="ctw-test-"))
        root = self._tmp / "proj"
        root.mkdir()
        self.p = Project(root)
        self.p.git("init", "-q", "-b", "main")
        self.p.git("config", "user.email", "t@example.com")
        self.p.git("config", "user.name", "test")
        self.p.env["INIT_TICKET_WORKFLOW_TEMPLATE"] = str(TEMPLATE)
        # tasks_status.py needs to be present regardless of whether the caller wants
        # the full install-flow tested; run the installer for every test.
        self.install = self.p.sh("bash", str(TEMPLATE / "install.sh"), str(root), check=False)
        self.assertEqual(self.install.returncode, 0, self.install.stderr)
        self.p.write("app.py", "print('hi')\n")
        self.p.commit("init")

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp, ignore_errors=True)

    def write_ticket(self, feature: str, ticket_id: str, **fields) -> None:
        fm = {"id": ticket_id, "title": "Do the thing", "status": "ready",
              "depends_on": "[]", "assigned_to": "null", "complexity": "small", **fields}
        body = "---\n" + "\n".join(f"{k}: {v}" for k, v in fm.items()) + "\n---\nbody\n"
        self.p.write(f".claude/tasks/{feature}/{ticket_id}-ticket.md", body)


class TestInstaller(TemplateTestCase):
    def test_fresh_install_creates_workflow_files(self):
        for rel in ("AGENTS.md", ".claude/rules/workflow.md", ".claude/routing.example.json",
                    "scripts/tasks_status.py", "scripts/_table.py", ".claude/skills/to-tickets/SKILL.md",
                    ".claude/skills/run-tickets/SKILL.md", ".claude/skills/spec-review/SKILL.md",
                    ".claude/skills/tdd/tests.md", ".claude/skills/domain-modeling/ADR-FORMAT.md",
                    ".claude/skills/implementation/SKILL.md"):
            self.assertTrue((self.p.root / rel).is_file(), rel)
        for rel in ("scripts/exchange_status.py", ".agents/skills/exchange-check/SKILL.md",
                    ".claude/skills/watch-delegate/SKILL.md", ".claude/skills/ticket-review/SKILL.md"):
            self.assertFalse((self.p.root / rel).exists(), rel)

    def test_every_template_skill_file_is_installed(self):
        shipped = {str(f.relative_to(TEMPLATE)) for f in (TEMPLATE / ".claude").rglob("*")
                   if f.is_file() and "__pycache__" not in f.parts}
        missing = sorted(rel for rel in shipped if not (self.p.root / rel).is_file())
        self.assertEqual(missing, [], "add these to FILES/TEMPLATE_OWNED in install.sh")

    def test_warns_when_memory_bank_is_missing(self):
        self.assertIn("no .claude/memory/ found", self.install.stderr)

    def test_no_warning_when_memory_bank_is_present(self):
        target = self._tmp / "with-bank"
        target.mkdir()
        (target / ".claude" / "memory").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=target, check=True)
        res = subprocess.run(["bash", str(TEMPLATE / "install.sh"), str(target)],
                             env=self.p.env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("no .claude/memory/ found", res.stderr)

    def test_existing_agents_md_is_staged_not_overwritten(self):
        target = self._tmp / "existing-agents"
        target.mkdir()
        (target / "AGENTS.md").write_text("# my agents file\n")
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=target, check=True)
        res = subprocess.run(["bash", str(TEMPLATE / "install.sh"), str(target)],
                             env=self.p.env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((target / "AGENTS.md").read_text(), "# my agents file\n")
        self.assertTrue((target / "AGENTS.md.template").is_file())


class TestUpgrade(TemplateTestCase):
    SKILL = ".claude/skills/to-tickets/SKILL.md"

    def run_installer(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", str(TEMPLATE / "install.sh"), *args, str(self.p.root)],
                              env=self.p.env, capture_output=True, text=True)

    def test_upgrade_replaces_committed_template_files(self):
        self.p.write(self.SKILL, "# old version\n")
        self.p.commit("old skill")
        res = self.run_installer("--upgrade")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f"^ {self.SKILL}", res.stdout)
        self.assertEqual((self.p.root / self.SKILL).read_text(), (TEMPLATE / self.SKILL).read_text())

    def test_upgrade_keeps_files_with_uncommitted_changes(self):
        self.p.write(self.SKILL, "# old version\n")
        self.p.commit("old skill")
        self.p.write(self.SKILL, "# my local edit\n")
        res = self.run_installer("--upgrade")
        self.assertIn(f"! {self.SKILL}", res.stdout)
        self.assertEqual((self.p.root / self.SKILL).read_text(), "# my local edit\n")


    OBSOLETE = ".agents/skills/exchange-check/SKILL.md"

    def test_upgrade_removes_obsolete_files(self):
        self.p.write(self.OBSOLETE, "# from an old version\n")
        self.p.commit("old install")
        res = self.run_installer("--upgrade")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f"- {self.OBSOLETE}", res.stdout)
        self.assertFalse((self.p.root / ".agents").exists())

    def test_upgrade_keeps_obsolete_files_with_uncommitted_changes(self):
        self.p.write(self.OBSOLETE, "# from an old version\n")
        self.p.commit("old install")
        self.p.write(self.OBSOLETE, "# my local edit\n")
        res = self.run_installer("--upgrade")
        self.assertIn(f"! {self.OBSOLETE}", res.stdout)
        self.assertTrue((self.p.root / self.OBSOLETE).is_file())

    def test_plain_install_leaves_obsolete_files_alone(self):
        self.p.write(self.OBSOLETE, "# from an old version\n")
        self.p.commit("old install")
        res = self.run_installer()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((self.p.root / self.OBSOLETE).is_file())


class TestTasksStatus(TemplateTestCase):
    def status(self, *args: str) -> subprocess.CompletedProcess:
        return self.p.status(*args)

    def test_silent_without_tasks_dir(self):
        res = self.status()
        self.assertEqual(res.returncode, 0)
        self.assertIn("not found", res.stdout)

    def test_lists_tickets_and_filters_by_status(self):
        self.write_ticket("demo", "01", status="done")
        self.write_ticket("demo", "02", status="ready", depends_on="[01]")
        out = self.status().stdout
        self.assertIn("01", out)
        self.assertIn("02", out)
        ready_only = self.status("--status", "ready").stdout
        self.assertIn("02", ready_only)
        self.assertNotIn("done", ready_only)

    def test_frontier_is_ready_tickets_with_all_blockers_done(self):
        self.write_ticket("demo", "01", status="done")
        self.write_ticket("demo", "02", status="ready", depends_on="[01]")
        self.write_ticket("demo", "03", status="ready", depends_on="[01, 02]")
        self.write_ticket("demo", "04", status="in-progress")
        self.write_ticket("other", "05", status="ready", depends_on="[06]")
        self.write_ticket("other", "06", status="ready")
        rows = self.status("--frontier").stdout.splitlines()[1:]
        ids = sorted(line.split()[1] for line in rows if line.strip() and not line.startswith("-"))
        self.assertEqual(ids, ["02", "06"])

    def test_filters_by_feature(self):
        self.write_ticket("demo-a", "01")
        self.write_ticket("demo-b", "01")
        out = self.status("--feature", "demo-a").stdout
        self.assertIn("demo-a", out)
        self.assertNotIn("demo-b", out)

    def test_dangling_depends_on_is_an_error(self):
        self.write_ticket("demo", "01", depends_on="[99]")
        res = self.status()
        self.assertEqual(res.returncode, 1)
        self.assertIn("depends_on '99' does not match any ticket", res.stdout)

    def test_archived_and_spec_files_are_ignored(self):
        self.write_ticket("demo", "01")
        self.p.write(".claude/tasks/demo/SPEC.md", "# Spec\n")
        self.p.write(".claude/tasks/_archive/old-feature/01-ticket.md",
                     "---\nid: 01\ntitle: old\nstatus: done\n---\n")
        out = self.status().stdout
        self.assertIn("demo", out)
        self.assertNotIn("old-feature", out)


class TestSkillReferences(unittest.TestCase):
    """Every skill a file names must exist, so a rename or removal can't leave a dangling name."""

    OTHER_LAYERS = {"update-memory-bank", "memory-audit", "session-recap", "init-agent"}
    BUILT_INS = {"code-review", "compact", "clear"}
    NOT_SKILLS = {"in-progress"}  # backticked hyphenated words that aren't skill names
    SLASH = re.compile(r"(?<![\w.~/<`-])`?/([a-z][a-z0-9-]+)")
    BACKTICKED = re.compile(r"`([a-z][a-z0-9]*(?:-[a-z0-9]+)+)`")

    @staticmethod
    def prose_lines(path: Path):
        fenced = False
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
            elif not fenced:
                yield n, line

    def test_named_skills_exist(self):
        skills = {d.name for d in (TEMPLATE / ".claude" / "skills").iterdir() if d.is_dir()}
        known = skills | self.OTHER_LAYERS | self.BUILT_INS
        files = sorted((TEMPLATE / ".claude").rglob("*.md")) + [TEMPLATE / "AGENTS.md"]
        dangling = []
        for path in files:
            for n, line in self.prose_lines(path):
                names = set(self.SLASH.findall(line))
                names |= set(self.BACKTICKED.findall(line)) - self.NOT_SKILLS
                dangling += [f"{path.relative_to(TEMPLATE)}:{n}: {name}"
                             for name in sorted(names - known)]
        self.assertEqual(dangling, [])


if __name__ == "__main__":
    unittest.main()
