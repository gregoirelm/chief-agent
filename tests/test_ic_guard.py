"""Tests for the IC guard (.claude/hooks/ic_guard.py).

Run from the repo root:  python3 -m unittest discover -s tests -v
Each test builds a small throwaway repo with a fixed config, so your own
cos/tools/ics.json and notes are never read or changed.
"""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(REPO, ".claude", "hooks", "ic_guard.py")

CONFIG = {
    "shared_read_only": ["company/", "knowledge/", "README.md"],
    "private": ["cos/", "private/"],
    "ics": {
        "alpha": {"summary": "a", "use_when": "a", "owns": ["knowledge/notes/"], "skills": ["demo"]},
        "beta": {"summary": "b", "use_when": "b"},
        "gamma": {"summary": "c", "use_when": "c", "never_run": ["git push", "git commit"]},
    },
}

FILES = [
    "README.md", "CLAUDE.md", ".claude/settings.json", ".claude/agents/beta.md",
    ".claude/skills/demo/SKILL.md", ".claude/skills/other/SKILL.md", "cos/now.md", "private/notes.md", "company/overview.md",
    "knowledge/notes/a.md", "knowledge/other.md", "ics/README.md", "ics/_template/playbook.md",
    "ics/alpha/status.md", "ics/alpha/CLAUDE.md", "ics/alpha/playbook.md", "ics/alpha/.claude/settings.json",
    "ics/beta/status.md", "ics/gamma/status.md",
]

ALLOW, BLOCK = 0, 2


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.realpath(os.path.join(self.tmp, "repo"))
        os.makedirs(os.path.join(self.repo, ".claude", "hooks"))
        shutil.copy(GUARD, os.path.join(self.repo, ".claude", "hooks", "ic_guard.py"))
        os.makedirs(os.path.join(self.repo, "cos", "tools"))
        with open(os.path.join(self.repo, "cos", "tools", "ics.json"), "w") as f:
            json.dump(CONFIG, f)
        for rel in FILES:
            path = self.p(rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write("x\n")
        self.guard = os.path.join(self.repo, ".claude", "hooks", "ic_guard.py")
        self.outside = os.path.join(os.path.abspath(os.sep), "ic-guard-test-outside", "file.txt")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def p(self, rel):
        return os.path.join(self.repo, *rel.split("/"))

    def run_guard(self, tool, tool_input, ic=None, agent_type=None, cwd=None, project_dir=None):
        payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
                   "cwd": cwd or self.repo}
        if agent_type:
            payload["agent_type"] = agent_type
            payload["agent_id"] = "test-agent"
        env = dict(os.environ)
        env.pop("CLAUDE_PROJECT_DIR", None)
        if project_dir:
            env["CLAUDE_PROJECT_DIR"] = project_dir
        args = [sys.executable, self.guard] + ([ic] if ic else [])
        proc = subprocess.run(args, input=json.dumps(payload), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True, env=env)
        return proc.returncode

    # As cos's subagent: cwd is the repo root and Claude Code reports agent_type.
    def sub(self, tool, tool_input, name="alpha"):
        return self.run_guard(tool, tool_input, agent_type=name)

    # As its own session: started in ics/<name>/ with the name passed in.
    def own(self, tool, tool_input, name="alpha"):
        return self.run_guard(tool, tool_input, ic=name, cwd=self.p("ics/" + name),
                              project_dir=self.p("ics/" + name))


class CosIsNeverRestricted(GuardTest):
    def test_cos_can_read_and_write_anything(self):
        for tool, inp in [("Read", {"file_path": self.p("cos/now.md")}),
                          ("Write", {"file_path": self.p("company/overview.md")}),
                          ("Read", {"file_path": self.p("ics/beta/status.md")}),
                          ("Grep", {"pattern": "x"}),
                          ("Bash", {"command": "cat cos/now.md > private/copy.md && git push"})]:
            self.assertEqual(self.run_guard(tool, inp), ALLOW, (tool, inp))

    def test_cos_general_workers_are_not_ics(self):
        self.assertEqual(self.run_guard("Read", {"file_path": self.p("cos/now.md")},
                                        agent_type="general-purpose"), ALLOW)

    def test_cos_project_dir_at_root_is_cos(self):
        self.assertEqual(self.run_guard("Read", {"file_path": self.p("cos/now.md")},
                                        project_dir=self.repo), ALLOW)


class FileTools(GuardTest):
    def test_write_own_folder(self):
        self.assertEqual(self.sub("Write", {"file_path": self.p("ics/alpha/status.md")}), ALLOW)
        self.assertEqual(self.own("Write", {"file_path": self.p("ics/alpha/notes/new.md")}), ALLOW)

    def test_write_owned_shared_path(self):
        self.assertEqual(self.sub("Write", {"file_path": self.p("knowledge/notes/b.md")}), ALLOW)

    def test_shared_folders_are_read_only(self):
        self.assertEqual(self.sub("Read", {"file_path": self.p("company/overview.md")}), ALLOW)
        self.assertEqual(self.sub("Edit", {"file_path": self.p("company/overview.md")}), BLOCK)
        self.assertEqual(self.sub("Write", {"file_path": self.p("knowledge/other.md")}), BLOCK)
        self.assertEqual(self.sub("Write", {"file_path": self.p("README.md")}), BLOCK)

    def test_owned_path_is_only_for_its_owner(self):
        self.assertEqual(self.sub("Write", {"file_path": self.p("knowledge/notes/b.md")}, name="beta"), BLOCK)

    def test_private_folders(self):
        for mode in (self.sub, self.own):
            self.assertEqual(mode("Read", {"file_path": self.p("cos/now.md")}), BLOCK)
            self.assertEqual(mode("Read", {"file_path": self.p("private/notes.md")}), BLOCK)
            self.assertEqual(mode("Write", {"file_path": self.p("cos/now.md")}), BLOCK)

    def test_other_ics(self):
        self.assertEqual(self.sub("Read", {"file_path": self.p("ics/beta/status.md")}), BLOCK)
        self.assertEqual(self.own("Read", {"file_path": self.p("ics/beta/status.md")}), BLOCK)
        self.assertEqual(self.sub("Read", {"file_path": self.p("ics/README.md")}), ALLOW)
        self.assertEqual(self.sub("Read", {"file_path": self.p("ics/_template/playbook.md")}), ALLOW)

    def test_own_rules_are_locked(self):
        for rel in ("ics/alpha/CLAUDE.md", "ics/alpha/playbook.md", "ics/alpha/.claude/settings.json"):
            self.assertEqual(self.sub("Edit", {"file_path": self.p(rel)}), BLOCK, rel)
            self.assertEqual(self.sub("Read", {"file_path": self.p(rel)}), ALLOW, rel)

    def test_relative_tricks(self):
        sneaky = self.p("ics/alpha") + "/../../cos/now.md"
        self.assertEqual(self.sub("Read", {"file_path": sneaky}), BLOCK)
        self.assertEqual(self.own("Read", {"file_path": "../../cos/now.md"}), BLOCK)

    @unittest.skipIf(not hasattr(os, "symlink"), "no symlinks here")
    def test_symlink_escape(self):
        link = self.p("ics/alpha/peek")
        os.symlink(self.p("cos"), link)
        self.assertEqual(self.sub("Read", {"file_path": link + "/now.md"}), BLOCK)
        self.assertEqual(self.sub("Write", {"file_path": link + "/now.md"}), BLOCK)

    def test_outside_the_repo(self):
        self.assertEqual(self.sub("Write", {"file_path": self.outside}), BLOCK)
        self.assertEqual(self.sub("Write", {"file_path": os.path.join(tempfile.gettempdir(), "scratch.txt")}), ALLOW)
        self.assertEqual(self.sub("Read", {"file_path": self.outside}), ALLOW)

    def test_unknown_ic_folder_still_guarded(self):
        os.makedirs(self.p("ics/delta"))
        self.assertEqual(self.run_guard("Read", {"file_path": self.p("cos/now.md")}, ic="delta",
                                        cwd=self.p("ics/delta")), BLOCK)
        self.assertEqual(self.run_guard("Write", {"file_path": self.p("ics/delta/x.md")}, ic="delta",
                                        cwd=self.p("ics/delta")), ALLOW)

    def test_project_dir_identifies_ic(self):
        self.assertEqual(self.run_guard("Read", {"file_path": self.p("cos/now.md")},
                                        cwd=self.p("ics/alpha"), project_dir=self.p("ics/alpha")), BLOCK)


class CosConfigIsHidden(GuardTest):
    def test_root_config_blocked(self):
        for mode in (self.sub, self.own):
            self.assertEqual(mode("Read", {"file_path": self.p("CLAUDE.md")}), BLOCK)
            self.assertEqual(mode("Read", {"file_path": self.p(".claude/hooks/ic_guard.py")}), BLOCK)
            self.assertEqual(mode("Read", {"file_path": self.p(".claude/agents/beta.md")}), BLOCK)
        self.assertEqual(self.sub("Bash", {"command": "cat .claude/settings.json"}), BLOCK)
        self.assertEqual(self.sub("Grep", {"pattern": "x", "path": self.p(".claude")}), BLOCK)

    def test_granted_skill_readable(self):
        self.assertEqual(self.sub("Read", {"file_path": self.p(".claude/skills/demo/SKILL.md")}), ALLOW)
        self.assertEqual(self.sub("Read", {"file_path": self.p(".claude/skills/other/SKILL.md")}), BLOCK)
        self.assertEqual(self.sub("Read", {"file_path": self.p(".claude/skills/demo/SKILL.md")}, name="beta"), BLOCK)
        self.assertEqual(self.sub("Write", {"file_path": self.p(".claude/skills/demo/SKILL.md")}), BLOCK)

    @unittest.skipIf(not hasattr(os, "symlink"), "no symlinks here")
    def test_granted_skill_through_session_link(self):
        os.makedirs(self.p("ics/alpha/.claude/skills"))
        os.symlink(os.path.join("..", "..", "..", "..", ".claude", "skills", "demo"), self.p("ics/alpha/.claude/skills/demo"))
        self.assertEqual(self.own("Read", {"file_path": self.p("ics/alpha/.claude/skills/demo/SKILL.md")}), ALLOW)
        self.assertEqual(self.own("Grep", {"pattern": "x", "path": self.p("ics/alpha/.claude/skills/demo")}), ALLOW)

    def test_cos_still_reads_config(self):
        self.assertEqual(self.run_guard("Read", {"file_path": self.p("CLAUDE.md")}), ALLOW)
        self.assertEqual(self.run_guard("Read", {"file_path": self.p(".claude/settings.json")}), ALLOW)


class SearchTools(GuardTest):
    def test_search_whole_repo_blocked(self):
        self.assertEqual(self.sub("Grep", {"pattern": "x"}), BLOCK)  # path defaults to the repo root
        self.assertEqual(self.sub("Glob", {"pattern": "**/*.md"}), BLOCK)
        self.assertEqual(self.sub("Grep", {"pattern": "x", "path": self.p("ics")}), BLOCK)
        self.assertEqual(self.sub("Grep", {"pattern": "x", "path": os.path.dirname(self.repo)}), BLOCK)

    def test_search_allowed_folders(self):
        self.assertEqual(self.sub("Grep", {"pattern": "x", "path": self.p("company")}), ALLOW)
        self.assertEqual(self.sub("Glob", {"pattern": "**/*.md", "path": self.p("ics/alpha")}), ALLOW)
        self.assertEqual(self.own("Grep", {"pattern": "x"}), ALLOW)  # its own folder
        self.assertEqual(self.own("Glob", {"pattern": "*.md"}), ALLOW)

    def test_glob_pattern_cannot_climb_out(self):
        self.assertEqual(self.own("Glob", {"pattern": "../../cos/*.md"}), BLOCK)


class ShellCommands(GuardTest):
    def bash(self, command, mode="sub", name="alpha"):
        fn = self.sub if mode == "sub" else self.own
        return fn("Bash", {"command": command}, name=name)

    def test_reads(self):
        self.assertEqual(self.bash("cat cos/now.md"), BLOCK)
        self.assertEqual(self.bash("cat " + shlex.quote(self.p("cos/now.md")), mode="own"), BLOCK)
        self.assertEqual(self.bash("cat ../../private/notes.md", mode="own"), BLOCK)
        self.assertEqual(self.bash("cd ../.. && cat cos/now.md", mode="own"), BLOCK)
        self.assertEqual(self.bash("cd cos"), BLOCK)
        self.assertEqual(self.bash("head ics/beta/status.md"), BLOCK)
        self.assertEqual(self.bash("cat cos/*.md"), BLOCK)
        self.assertEqual(self.bash("wc -l < cos/now.md"), BLOCK)
        self.assertEqual(self.bash("diff --from-file=cos/now.md company/overview.md"), BLOCK)
        self.assertEqual(self.bash("cat company/overview.md ics/README.md"), ALLOW)
        self.assertEqual(self.bash("ls"), ALLOW)
        self.assertEqual(self.bash("git status && echo done"), ALLOW)

    def test_writes(self):
        self.assertEqual(self.bash("echo hi > company/x.md"), BLOCK)
        self.assertEqual(self.bash("echo hi >> ../../company/x.md", mode="own"), BLOCK)
        self.assertEqual(self.bash("date | tee knowledge/other.md"), BLOCK)
        self.assertEqual(self.bash("cp ics/alpha/status.md company/"), BLOCK)
        self.assertEqual(self.bash("mv ../../company/overview.md .", mode="own"), BLOCK)
        self.assertEqual(self.bash("rm -rf company"), BLOCK)
        self.assertEqual(self.bash("sed -i '' 's/a/b/' company/overview.md"), BLOCK)
        self.assertEqual(self.bash("touch " + shlex.quote(self.outside)), BLOCK)
        self.assertEqual(self.bash("curl -o company/page.html https://example.com/"), BLOCK)
        self.assertEqual(self.bash("cat > company/x.md <<'EOF'\nhello\nEOF"), BLOCK)
        self.assertEqual(self.bash("echo hi > ics/alpha/notes.md"), ALLOW)
        self.assertEqual(self.bash("cp company/overview.md ics/alpha/copy.md"), ALLOW)
        self.assertEqual(self.bash("mkdir -p drafts && echo hi > drafts/a.md", mode="own"), ALLOW)
        self.assertEqual(self.bash("echo hi > knowledge/notes/c.md"), ALLOW)
        self.assertEqual(self.bash("ls 2>&1 > /dev/null"), ALLOW)
        self.assertEqual(self.bash("sort ics/alpha/status.md > " + shlex.quote(os.path.join(tempfile.gettempdir(), "s.txt"))), ALLOW)

    def test_recursive_search(self):
        self.assertEqual(self.bash("grep -rn secret ."), BLOCK)
        self.assertEqual(self.bash("grep -r secret"), BLOCK)
        self.assertEqual(self.bash("rg secret"), BLOCK)
        self.assertEqual(self.bash("find . -name '*.md'"), BLOCK)
        self.assertEqual(self.bash("ls -R ics"), BLOCK)
        self.assertEqual(self.bash("grep -rn word company knowledge"), ALLOW)
        self.assertEqual(self.bash("rg word", mode="own"), ALLOW)
        self.assertEqual(self.bash("find . -name '*.md'", mode="own"), ALLOW)

    def test_never_run(self):
        gamma = lambda c: self.sub("Bash", {"command": c}, name="gamma")
        self.assertEqual(gamma("git push origin main"), BLOCK)
        self.assertEqual(gamma("git -C /some/repo push"), BLOCK)
        self.assertEqual(gamma("git fetch && git commit -m x"), BLOCK)
        self.assertEqual(gamma("FOO=1 git push"), BLOCK)
        self.assertEqual(gamma("git fetch && git log origin/main"), ALLOW)
        self.assertEqual(gamma("echo 'git pushing is off'"), ALLOW)
        self.assertEqual(self.sub("Bash", {"command": "git push"}, name="alpha"), ALLOW)


class FailSafe(GuardTest):
    def test_broken_config_blocks_ic_sessions_only(self):
        with open(os.path.join(self.repo, "cos", "tools", "ics.json"), "w") as f:
            f.write("{ not json")
        self.assertEqual(self.own("Read", {"file_path": self.p("ics/alpha/status.md")}), BLOCK)
        self.assertEqual(self.run_guard("Read", {"file_path": self.p("cos/now.md")}), 1)  # warns, doesn't block cos

    def test_self_check_passes(self):
        proc = subprocess.run([sys.executable, self.guard, "--self-check"], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("FAIL", proc.stdout)


if __name__ == "__main__":
    unittest.main()
