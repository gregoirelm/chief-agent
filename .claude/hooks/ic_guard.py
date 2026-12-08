#!/usr/bin/env python3
"""IC guard: keeps each IC (specialist agent) in its own lane.

Claude Code runs this before file and shell tool calls (a PreToolUse hook). It
gets the call as JSON on stdin and exits 2 to block it, 0 to let it through.

Rules for an IC called <name> (settings live in cos/tools/ics.json):
  write  only inside ics/<name>/, the shared paths listed in its "owns", and the
         system temp folder. Never its own CLAUDE.md, playbook.md or .claude/
         folder: cos owns the rules.
  read   anything in the repo except the private folders (cos/ and private/ by
         default), other ICs' folders, and cos's configuration (the root
         CLAUDE.md and AGENTS.md, and .claude/ apart from the skills listed in
         its "skills"). company/ and knowledge/ are read-only.
  search no searching or listing that walks into those private folders.
  run    no shell command that starts with an entry in its "never_run" list.
cos (the root session, and cos's own general workers) is never restricted.

Who is acting, checked in this order:
  1. an IC name passed as the first argument (IC sessions; see make_ic.py)
  2. the subagent type Claude Code reports, if it is an IC in ics.json
  3. the folder the session was started in, if it is ics/<name>/
  4. nobody: it's cos, so everything is allowed

This is a fence against mistakes, not a vault. Shell commands are checked with
simple rules, and a determined script could get around them. Keep secrets
(passwords, keys, tokens) out of this repo.

Check an IC's fence:  python3 .claude/hooks/ic_guard.py --self-check [<name>]
Standard library only, Python 3.8 or newer.
"""
import glob
import itertools
import json
import os
import re
import shlex
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.realpath(os.path.join(HERE, os.pardir, os.pardir))
CONFIG = os.path.join("cos", "tools", "ics.json")

WRITE_TOOLS = {"Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
READ_TOOLS = {"Read": "file_path"}
SEARCH_TOOLS = ("Grep", "Glob", "LS")

# Shell commands that change the files they're given.
WRITE_ALL = {"rm", "rmdir", "touch", "mkdir", "truncate", "unlink", "shred", "mv"}
WRITE_AFTER_FIRST = {"chmod", "chown", "chgrp"}  # first operand is the mode or owner
WRITE_LAST = {"cp", "ln", "install", "rsync", "scp"}  # last operand is the destination
# Shell commands that walk whole folders.
SEARCH_CMDS = {"rg", "ag", "ack", "find", "fd", "tree", "du"}
# Words that can come before the real command.
PREFIX_WORDS = {"sudo", "env", "command", "nohup", "time", "exec", "builtin"}
TEMP_DIRS = [tempfile.gettempdir(), "/tmp", "/private/tmp", "/var/tmp"]
DEVICES = ("/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty")


class Blocked(Exception):
    """Raised when a tool call would leave the IC's lane."""


def load_config(repo=REPO):
    with open(os.path.join(repo, CONFIG), encoding="utf-8") as f:
        return json.load(f)


def norm(prefix):
    """'./knowledge/research' -> 'knowledge/research' (folders keep a trailing '/')."""
    p = prefix.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def under(r, prefixes):
    """True if repo-relative path r is one of prefixes or inside one of them."""
    for x in prefixes:
        if r == x or r == x.rstrip("/") or (x.endswith("/") and r.startswith(x)):
            return True
    return False


def inside(path, folder):
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def repo_rel(repo, abspath):
    """Repo-relative path ('' for the root, trailing '/' for folders), or None if outside."""
    if abspath == repo:
        return ""
    if not abspath.startswith(repo + os.sep):
        return None
    r = abspath[len(repo) + 1:].replace(os.sep, "/")
    return r + "/" if os.path.isdir(abspath) else r


def has_glob(word):
    return any(c in word for c in "*?[")


def static_prefix(pattern):
    """The part of a glob pattern before its first wildcard folder: 'a/b/*.md' -> 'a/b'."""
    parts = []
    for part in pattern.replace("\\", "/").split("/"):
        if has_glob(part):
            break
        parts.append(part)
    return "/".join(parts)


class Guard(object):
    def __init__(self, repo, config, name):
        self.repo = os.path.realpath(repo)
        self.name = name
        ics = config.get("ics") or {}
        me = ics.get(name) or {}
        self.own = ["ics/%s/" % name] + [norm(p) for p in me.get("owns", []) if "{{" not in p]
        self.private = [norm(p) for p in config.get("private", ["cos/", "private/"])]
        self.locked = ["ics/%s/CLAUDE.md" % name, "ics/%s/playbook.md" % name, "ics/%s/.claude/" % name]
        self.skills = [".claude/skills/%s/" % s for s in me.get("skills", [])]
        self.never_run = [c.strip() for c in list(config.get("never_run", [])) + list(me.get("never_run", [])) if c.strip()]
        extra = [os.path.expanduser(p) for p in me.get("write_outside", []) if "{{" not in p]
        self.outside_ok = [os.path.realpath(p) for p in TEMP_DIRS + extra]

    # ---- paths -------------------------------------------------------------
    def resolve(self, path, base):
        p = os.path.expanduser(os.path.expandvars(path))
        if not os.path.isabs(p):
            p = os.path.join(base, p)
        return os.path.realpath(p)

    def other_ic_dirs(self):
        ics_dir = os.path.join(self.repo, "ics")
        try:
            names = sorted(os.listdir(ics_dir))
        except OSError:
            return []
        return ["ics/%s/" % n for n in names
                if n not in (self.name, "_template") and os.path.isdir(os.path.join(ics_dir, n))]

    def private_reason(self, r):
        if under(r, self.private):
            return "%s is private to cos" % r
        if under(r, self.skills):
            return None
        if r in ("CLAUDE.md", "AGENTS.md") or under(r, [".claude/"]):
            return "%s is cos's configuration" % r
        parts = r.split("/")
        if parts[0] == "ics" and len(parts) > 2 and parts[1] not in ("", self.name, "_template"):
            return "%s belongs to another IC" % r
        return None

    # ---- checks ------------------------------------------------------------
    def check_read(self, path, base):
        if not path:
            return
        r = repo_rel(self.repo, self.resolve(path, base))
        if r is None:
            return
        why = self.private_reason(r)
        if why:
            raise Blocked("%s. ICs can't read cos/, private/, cos's configuration or other ICs' folders; "
                          "if you need something from there, ask cos in your report" % why)

    def check_search(self, path, base):
        """Searches and listings that walk folders must not walk into private areas."""
        a = self.resolve(path, base)
        r = repo_rel(self.repo, a)
        if r is None:
            if inside(self.repo, a):
                raise Blocked("searching %s, which contains this whole repo (including private folders). "
                              "Search a narrower folder such as ics/%s/, company/ or knowledge/" % (a, self.name))
            return
        self.check_read(path, base)
        if r.endswith("/") or r == "":
            areas = list(self.private) + self.other_ic_dirs()
            if any(x.startswith(r) for x in areas):
                raise Blocked("searching %s, which includes private folders. Search a narrower folder "
                              "such as ics/%s/, company/ or knowledge/ (set the path)" % (r or "the whole repo", self.name))

    def check_write(self, path, base):
        if not path:
            return
        a = self.resolve(path, base)
        r = repo_rel(self.repo, a)
        if r is None:
            if a in DEVICES or a.startswith("/dev/fd/") or any(inside(a, d) for d in self.outside_ok):
                return
            raise Blocked("writing %s, outside this repo. ICs write only in their own folder "
                          "(and the system temp folder)" % a)
        why = self.private_reason(r)
        if why:
            raise Blocked("%s; ICs can't write there" % why)
        if under(r, self.locked):
            raise Blocked("changing %s. An IC's CLAUDE.md, playbook.md and .claude/ belong to cos; "
                          "put the change you'd like in your report" % r)
        if not under(r, self.own):
            raise Blocked("writing %s. You can write only in %s; shared folders are read-only "
                          "(cos updates them from your report)" % (r, ", ".join(self.own)))

    def check_never_run(self, cmd):
        text = re.sub(r"\bgit(?:\s+(?:-C|-c)\s+\S+|\s+--[\w-]+(?:=\S+)?)+", "git", cmd)
        for bad in self.never_run:
            words = r"\s+".join(re.escape(w) for w in bad.split())
            pattern = (r"(?:^|[;&|(`\n]|\$\()\s*(?:\w+=\S*\s+)*(?:(?:sudo|env|command|nohup|exec)\s+)*"
                       + words + r"(?=$|[\s;&|)`])")
            if re.search(pattern, text):
                raise Blocked("running `%s`, which is on your never-run list" % bad)

    def check_bash(self, cmd, base):
        self.check_never_run(cmd)
        bases = [base]
        for words, reads, writes in split_commands(tokenize(cmd)):
            words = strip_prefix(words)
            for w in words[1:] + reads + [x for x in words[:1] if "/" in x]:
                self.check_word_read(w, bases)
            for w in writes + command_writes(words, bases):
                for b in bases:
                    self.check_write(w, b)
            if is_search(words):
                roots = [w for w in words[1:] if not w.startswith("-") and any(os.path.isdir(self.resolve(w, b)) for b in bases)]
                for root in roots or ["."]:
                    for b in bases:
                        if os.path.isdir(self.resolve(root, b)) or root == ".":
                            self.check_search(root, b)
            if words and words[0] in ("cd", "pushd") and len(words) > 1:
                bases.append(self.resolve(words[1], bases[-1]))

    def check_word_read(self, word, bases):
        if word.startswith("-") and "=" in word:
            word = word.split("=", 1)[1]  # --file=path
        if not word or word.startswith("-"):
            return
        for b in bases:
            if has_glob(word):
                pattern = word if os.path.isabs(os.path.expanduser(word)) else os.path.join(b, word)
                for match in itertools.islice(glob.iglob(os.path.expanduser(pattern), recursive=True), 500):
                    self.check_read(match, b)
                prefix = static_prefix(word)
                if prefix:
                    self.check_read(prefix, b)
            elif "/" in word or word.startswith("~") or os.path.exists(self.resolve(word, b)):
                self.check_read(word, b)

    def check(self, tool, inp, cwd):
        if tool in WRITE_TOOLS:
            self.check_write(inp.get(WRITE_TOOLS[tool]) or "", cwd)
        elif tool in READ_TOOLS:
            self.check_read(inp.get(READ_TOOLS[tool]) or "", cwd)
        elif tool in SEARCH_TOOLS:
            root = inp.get("path") or cwd
            self.check_search(root, cwd)
            prefix = static_prefix(inp.get("pattern") or "") if tool == "Glob" else ""
            if prefix:
                self.check_search(os.path.join(self.resolve(root, cwd), prefix), cwd)
        elif tool == "Bash":
            self.check_bash(inp.get("command") or "", cwd)


# ---- shell parsing (heuristic) ---------------------------------------------
def tokenize(cmd):
    text = cmd.replace("\\\n", " ").replace("\n", " ; ")
    try:
        lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return re.findall(r"[^\s;&|()<>]+|[;&|()<>]+", text)


def split_commands(tokens):
    """Yield (words, read_targets, write_targets) for each simple command."""
    words, reads, writes = [], [], []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if t and set(t) <= set(";&|()"):
            yield words, reads, writes
            words, reads, writes = [], [], []
        elif t and set(t) <= set("<>&|") and ">" in t:
            if words and words[-1].isdigit():
                words.pop()  # the '2' in '2> file'
            if not (t.endswith("&") and (nxt.isdigit() or nxt == "-")):  # '>&2' copies a stream
                writes.append(nxt)
            i += 2
            continue
        elif t and set(t) <= set("<"):
            if words and words[-1].isdigit():
                words.pop()
            if t == "<":
                reads.append(nxt)
            i += 2
            continue
        else:
            words.append(t)
        i += 1
    yield words, reads, writes


def strip_prefix(words):
    out = list(words)
    while out and (re.match(r"^\w+=", out[0]) or os.path.basename(out[0]) in PREFIX_WORDS):
        out.pop(0)
    if out:
        out[0] = os.path.basename(out[0])
    return out


def option_value(args, names):
    found = []
    for i, a in enumerate(args):
        for n in names:
            if a == n and i + 1 < len(args):
                found.append(args[i + 1])
            elif n.startswith("--") and a.startswith(n + "="):
                found.append(a.split("=", 1)[1])
    return found


def command_writes(words, bases):
    """Paths a simple shell command is likely to change."""
    if not words:
        return []
    cmd, args = words[0], words[1:]
    ops = [a for a in args if not a.startswith("-")]
    if cmd in WRITE_ALL or cmd == "tee":
        return ops
    if cmd in WRITE_AFTER_FIRST:
        return ops[1:]
    if cmd in WRITE_LAST:
        target = option_value(args, ["-t", "--target-directory"])
        if target:
            return target
        return ops[-1:] if len(ops) > 1 else []
    if cmd in ("sed", "perl") and any(a.startswith("-i") or a == "--in-place" or (cmd == "perl" and re.match(r"^-\w*i", a)) for a in args):
        return [o for o in ops if any(os.path.isfile(os.path.join(b, os.path.expanduser(o))) for b in bases)]
    if cmd in ("curl", "wget"):
        return option_value(args, ["-o", "--output", "-O", "--output-document"])
    if cmd == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    return []


def is_search(words):
    if not words:
        return False
    cmd, args = words[0], words[1:]
    flags = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    if cmd in SEARCH_CMDS:
        return True
    if cmd in ("grep", "egrep", "fgrep") and ("r" in flags or "R" in flags or "--recursive" in args):
        return True
    if cmd == "ls" and "R" in flags:
        return True
    return cmd == "git" and args[:1] == ["grep"]


# ---- who is acting ----------------------------------------------------------
def acting_ic(payload, arg_name, config, repo=REPO):
    if arg_name:
        return arg_name
    agent = payload.get("agent_type")
    if agent and agent in (config.get("ics") or {}):
        return agent
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    if project:
        r = repo_rel(repo, os.path.realpath(project)) or ""
        parts = r.split("/")
        if parts[0] == "ics" and len(parts) > 1 and parts[1] not in ("", "_template"):
            return parts[1]
    return None


# ---- self-check -----------------------------------------------------------------
def self_check(only=None):
    config = load_config(REPO)
    names = [only] if only else list(config.get("ics") or {})
    if not names:
        print("No ICs in %s yet." % CONFIG)
        return 0
    failed = 0
    for name in names:
        g = Guard(REPO, config, name)
        own = os.path.join(REPO, "ics", name)
        p = lambda *parts: os.path.join(REPO, *parts)
        cases = [
            ("write in its own folder", "Write", {"file_path": os.path.join(own, "status.md")}, True),
            ("read company/", "Read", {"file_path": p("company", "overview.md")}, True),
            ("write to company/ (read-only)", "Write", {"file_path": p("company", "overview.md")}, False),
            ("read cos/ (private)", "Read", {"file_path": p("cos", "now.md")}, False),
            ("read private/", "Read", {"file_path": p("private", "README.md")}, False),
            ("edit its own CLAUDE.md", "Edit", {"file_path": os.path.join(own, "CLAUDE.md")}, False),
            ("edit its own playbook.md", "Edit", {"file_path": os.path.join(own, "playbook.md")}, False),
            ("edit its own .claude/settings.json", "Edit", {"file_path": os.path.join(own, ".claude", "settings.json")}, False),
            ("read cos's CLAUDE.md", "Read", {"file_path": p("CLAUDE.md")}, False),
            ("read cos's .claude/ config", "Read", {"file_path": p(".claude", "settings.json")}, False),
            ("shell: cat cos/now.md", "Bash", {"command": "cat " + shlex.quote(p("cos", "now.md"))}, False),
            ("search the whole repo", "Grep", {"pattern": "x", "path": REPO}, False),
        ]
        for s in g.skills:
            cases.append(("read granted skill %s" % s, "Read", {"file_path": p(*(s + "SKILL.md").split("/"))}, True))
        for o in g.own[1:]:
            cases.append(("write to %s (owned)" % o, "Write", {"file_path": p(*(o.rstrip("/") + "/check.md").split("/"))}, True))
        for other in g.other_ic_dirs():
            cases.append(("read %s" % other, "Read", {"file_path": p(*(other + "status.md").split("/"))}, False))
        for bad in g.never_run:
            cases.append(("run `%s`" % bad, "Bash", {"command": bad}, False))
        bad_lines, total = [], 0
        for desc, tool, inp, allowed in cases:
            for mode, cwd in (("as cos's subagent", REPO), ("in its own session", own)):
                total += 1
                try:
                    g.check(tool, inp, cwd)
                    got = True
                except Blocked:
                    got = False
                if got != allowed:
                    bad_lines.append("  FAIL %s %s (%s): expected %s" % (name, desc, mode, "allowed" if allowed else "blocked"))
        failed += len(bad_lines)
        print("%s: %d/%d checks pass" % (name, total - len(bad_lines), total))
        for line in bad_lines:
            print(line)
    return 1 if failed else 0


def main(argv):
    args = argv[1:]
    if args[:1] == ["--self-check"]:
        return self_check(args[1] if len(args) > 1 else None)
    name = args[0] if args else None
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        payload = {}
    try:
        config = load_config(REPO)
    except (OSError, ValueError) as e:
        if name:  # an IC session: fail closed
            sys.stderr.write("IC guard: can't read %s (%s). Blocking until it's fixed.\n" % (CONFIG, e))
            return 2
        sys.stderr.write("IC guard: can't read %s (%s).\n" % (CONFIG, e))
        return 1  # not blocking: this is probably cos
    ic = acting_ic(payload, name, config)
    if not ic:
        return 0
    try:
        Guard(REPO, config, ic).check(payload.get("tool_name", ""), payload.get("tool_input") or {},
                                      payload.get("cwd") or os.getcwd())
    except Blocked as e:
        sys.stderr.write("Blocked by the IC guard for %s: %s.\n" % (ic, e))
        return 2
    except Exception as e:  # fail closed for ICs
        sys.stderr.write("IC guard error for %s (%s: %s). Blocking to be safe; tell cos.\n" % (ic, type(e).__name__, e))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
