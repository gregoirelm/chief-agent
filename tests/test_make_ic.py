"""Tests for cos/tools/make_ic.py.

Run from the repo root:  python3 -m unittest discover -s tests -v
Each test works on a throwaway copy of this repo, so your real files are never changed.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = shutil.ignore_patterns(".git", "__pycache__", "settings.local.json", "private", ".DS_Store")


class MakeIcTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.realpath(os.path.join(self.tmp, "repo"))
        shutil.copytree(REPO, self.repo, ignore=SKIP)
        self.config_path = os.path.join(self.repo, "cos", "tools", "ics.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def p(self, rel):
        return os.path.join(self.repo, *rel.split("/"))

    def make(self, *args):
        proc = subprocess.run([sys.executable, self.p("cos/tools/make_ic.py")] + list(args),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return proc.returncode, proc.stdout

    def config(self):
        with open(self.config_path) as f:
            return json.load(f)

    def save_config(self, config):
        with open(self.config_path, "w") as f:
            json.dump(config, f, indent=2)

    def read(self, rel):
        with open(self.p(rel)) as f:
            return f.read()


class CommittedFiles(MakeIcTest):
    def test_generated_files_in_the_repo_are_current(self):
        code, out = self.make("--check")
        self.assertEqual(code, 0, out)


class Generate(MakeIcTest):
    def test_all_writes_every_ic(self):
        code, out = self.make("--all")
        self.assertEqual(code, 0, out)
        for name in self.config()["ics"]:
            for rel in ("CLAUDE.md", "playbook.md", "learnings.md", "status.md", "log.md",
                        ".claude/settings.json", ".claude/settings.local.json"):
                self.assertTrue(os.path.isfile(self.p("ics/%s/%s" % (name, rel))), (name, rel))
            self.assertTrue(os.path.isfile(self.p(".claude/agents/%s.md" % name)))
            self.assertIn("| [%s](%s/)" % (name, name), self.read("ics/README.md"))
        self.assertEqual(self.make("--check")[0], 0)

    def test_local_settings_use_this_computers_paths(self):
        self.make("--all")
        local = json.loads(self.read("ics/researcher/.claude/settings.local.json"))
        self.assertIn(os.path.join(self.repo, "CLAUDE.md"), local["claudeMdExcludes"])
        self.assertIn("Read(/%s/company/**)" % self.repo, local["permissions"]["allow"])
        self.assertIn("Read(/%s/cos/**)" % self.repo, local["permissions"]["deny"])
        self.assertIn("Read(/%s/ics/writer/**)" % self.repo, local["permissions"]["deny"])

    def test_portable_files_have_no_local_paths(self):
        self.make("--all")
        for name in self.config()["ics"]:
            for rel in ("ics/%s/CLAUDE.md" % name, "ics/%s/.claude/settings.json" % name, ".claude/agents/%s.md" % name):
                self.assertNotIn(self.repo, self.read(rel), rel)
                self.assertNotIn(self.tmp, self.read(rel), rel)

    def test_new_ic_from_template(self):
        config = self.config()
        config["ics"]["tester"] = {"summary": "Tests things.", "use_when": "checking work", "model": "haiku",
                                   "never": "Never ship anything.", "deny_tools": ["SomeTool"]}
        self.save_config(config)
        code, out = self.make("tester")
        self.assertEqual(code, 0, out)
        claude = self.read("ics/tester/CLAUDE.md")
        self.assertIn("You are **tester**", claude)
        self.assertIn("- Never ship anything.", claude)
        self.assertNotIn("{{", claude)
        self.assertIn("# tester: playbook", self.read("ics/tester/playbook.md"))
        agent = self.read(".claude/agents/tester.md")
        self.assertIn("model: haiku", agent)
        self.assertIn("omitClaudeMd: true", agent)
        self.assertIn("disallowedTools: SomeTool", agent)
        settings = json.loads(self.read("ics/tester/.claude/settings.json"))
        self.assertEqual(settings["permissions"]["deny"], ["SomeTool"])
        self.assertIn("ic_guard.py\" tester", settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"])

    def test_default_allow_and_shared_denies(self):
        config = self.config()
        config["deny_tools_all"] = ["SendTool"]
        config["ics"]["writer"]["deny_tools"] = ["OtherTool", "SendTool"]
        self.save_config(config)
        self.assertEqual(self.make("--all")[0], 0)
        writer = json.loads(self.read("ics/writer/.claude/settings.json"))
        self.assertEqual(writer["permissions"]["deny"], ["SendTool", "OtherTool"])
        self.assertEqual(writer["permissions"]["allow"], ["Edit(./**)", "WebSearch", "WebFetch"])
        self.assertIn("disallowedTools: SendTool, OtherTool", self.read(".claude/agents/writer.md"))
        self.assertIn("disallowedTools: SendTool", self.read(".claude/agents/researcher.md"))

    def test_skills_hooks_and_model_note(self):
        os.makedirs(self.p(".claude/skills/demo"))
        with open(self.p(".claude/skills/demo/SKILL.md"), "w") as f:
            f.write("---\nname: demo\ndescription: a demo skill\n---\n")
        with open(self.p(".claude/hooks/extra_check.py"), "w") as f:
            f.write("import sys\nsys.exit(0)\n")
        config = self.config()
        config["ics"]["tester"] = {"summary": "Tests things.", "use_when": "checking work", "model": "haiku",
                                   "model_note": "Escalate hard cases.", "allow_tools": ["WebSearch"],
                                   "skills": ["demo"], "extra_hooks": [{"script": "extra_check.py", "matcher": "Bash"}]}
        self.save_config(config)
        code, out = self.make("tester")
        self.assertEqual(code, 0, out)
        agent = self.read(".claude/agents/tester.md")
        self.assertIn("skills: demo", agent)
        self.assertIn('    - matcher: "Bash"', agent)
        self.assertIn('$CLAUDE_PROJECT_DIR/.claude/hooks/extra_check.py', agent)
        settings = json.loads(self.read("ics/tester/.claude/settings.json"))
        self.assertEqual(settings["permissions"]["allow"], ["Edit(./**)", "WebSearch"])
        pre = settings["hooks"]["PreToolUse"]
        self.assertEqual(len(pre), 2)
        self.assertEqual(pre[1]["matcher"], "Bash")
        self.assertIn("../../.claude/hooks/extra_check.py", pre[1]["hooks"][0]["command"])
        self.assertIn("- **Model:** Escalate hard cases.", self.read("ics/tester/CLAUDE.md"))
        link = self.p("ics/tester/.claude/skills/demo")
        self.assertTrue(os.path.islink(link))
        self.assertTrue(os.path.isfile(os.path.join(link, "SKILL.md")))
        self.assertEqual(self.make("--check")[0], 0)
        proc = subprocess.run([sys.executable, self.p(".claude/hooks/ic_guard.py"), "--self-check", "tester"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("tester: ", proc.stdout)

    def test_example_ics_flagged_until_set_up(self):
        for name in self.config()["ics"]:
            self.assertIn("Example IC, not set up yet", self.read("ics/%s/status.md" % name))
        self.make("--all")
        for name in self.config()["ics"]:
            self.assertIn("Example IC, not set up yet", self.read("ics/%s/status.md" % name))

    def test_never_overwrites_your_files(self):
        path = self.p("ics/researcher/learnings.md")
        with open(path, "a") as f:
            f.write("- a lesson worth keeping\n")
        self.make("--all")
        self.assertIn("a lesson worth keeping", self.read("ics/researcher/learnings.md"))

    def test_check_spots_hand_edits(self):
        self.make("--all")
        with open(self.p("ics/writer/CLAUDE.md"), "a") as f:
            f.write("hand edit\n")
        code, out = self.make("--check")
        self.assertEqual(code, 1)
        self.assertIn(os.path.join("ics", "writer", "CLAUDE.md"), out)

    def test_bad_entries_are_rejected(self):
        config = self.config()
        config["ics"]["Bad Name"] = {"summary": "x", "use_when": "x"}
        config["ics"]["sneaky"] = {"summary": "x", "use_when": "x", "owns": ["cos/"]}
        config["ics"]["nosummary"] = {"use_when": "x"}
        config["ics"]["noskill"] = {"summary": "x", "use_when": "x", "skills": ["missing"]}
        config["ics"]["nohook"] = {"summary": "x", "use_when": "x", "extra_hooks": [{"script": "missing.py", "matcher": "Bash"}]}
        self.save_config(config)
        for name in ("Bad Name", "sneaky", "nosummary", "noskill", "nohook"):
            code, out = self.make(name)
            self.assertEqual(code, 1, (name, out))
            self.assertFalse(os.path.exists(self.p("ics/" + name)), name)

    def test_unknown_name(self):
        code, out = self.make("nobody")
        self.assertEqual(code, 1)
        self.assertIn("Not in", out)

    def test_guard_self_check_after_generating(self):
        self.make("--all")
        proc = subprocess.run([sys.executable, self.p(".claude/hooks/ic_guard.py"), "--self-check"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(proc.returncode, 0, proc.stdout)


if __name__ == "__main__":
    unittest.main()
