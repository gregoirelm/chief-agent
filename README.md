<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/banner-dark.png">
  <img src=".github/readme/banner-light.png" alt="chief-agent, a Claude Code template: one agent to talk to, a team to do the work" width="100%">
</picture>

<p align="center"><code>MIT</code> &nbsp; <code>Claude Code</code> &nbsp; <code>Codex</code> &nbsp; <code>Python 3.8+</code></p>

You talk to one agent, **cos**, your chief of staff. It hands the work to a small team of specialist agents (**ICs**), keeps track of everything in flight, and gets better with every task. It's plain Claude Code: folders of Markdown and two small Python scripts that you can read and change.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/stats-dark.png">
  <img src=".github/readme/stats-light.png" alt="1 chief of staff, 3 example ICs, 1 command to add more (/new-ic), 110 guard checks, 0 dependencies beyond Claude Code and Python" width="100%">
</picture>

## Set up in 3 steps
1. **Clone your copy.** Click **Use this template** and keep the new repository private (it will hold your notes), then `git clone <your-repository-url> my-chief`.
2. **Open Claude Code** in it, and trust the folder when asked: `cd my-chief && claude`.
3. **Say "set me up".** cos asks five short questions (what to call you, your organization or project, your top 3 goals, anything sensitive, how you like updates), fills in the placeholders and runs the checks.

Then try *"Find the three best options for <something you need> and recommend one."* You need Claude Code and Python 3.8 or newer (plus git to clone, or download the ZIP).

<details>
<summary><b>Set it up by hand instead</b></summary>

Replace the placeholders, delete the "Setup not done yet" line in `CLAUDE.md`, then run the three commands.

| Placeholder | Where | What |
|---|---|---|
| `{{YOUR_NAME}}`, `{{ORG}}` | `CLAUDE.md`, `company/overview.md` | what cos calls you, and your organization or project |
| `{{GOAL_1}}` to `{{GOAL_3}}` | `cos/now.md` | your top goals for the next few months |
| `{{VOICE_NOTES}}` | `ics/writer/playbook.md` | a few notes on how you write |
| `{{CODE_REPO_PATH}}`, `{{ROADMAP_LINK}}` | `cos/tools/ics.json`, `ics/code-reader/playbook.md` | the code repository code-reader reads, and its plan |

```bash
python3 cos/tools/make_ic.py --all
python3 .claude/hooks/ic_guard.py --self-check
python3 -m unittest discover -s tests
```
</details>

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/how-it-works-dark.png">
  <img src=".github/readme/how-it-works-light.png" alt="You have one conversation with cos, the chief of staff, who plans, routes and tracks. Briefs go down to the ICs (researcher, writer, code-reader, and your own via /new-ic) and reports come back up. A guard keeps each IC writing only in its own folder, and every IC reads the shared company/ and knowledge/ folders. After every task the learning loop runs: log, status, learnings, playbook." width="100%">
</picture>

- **cos** is the root session. It ranks your requests against your goals, briefs the right IC, tracks everything in flight and checks results before passing them on. It does only tiny things itself.
- **ICs** each have a folder in `ics/`: a playbook (standards), learnings (feedback), status (right now) and a log. researcher, writer and code-reader are only examples: keep, rename, remove or replace them.
- **Fences:** ICs read `company/` and `knowledge/` but don't change them, and can't open cos's notes, `private/` or each other's folders. In Claude Code a guard checks every file and shell call.

<details>
<summary><b>What's inside</b></summary>

| Path | What it is |
|---|---|
| `CLAUDE.md`, `AGENTS.md` | make the root session cos (in Claude Code, and in Codex) |
| `cos/ONBOARDING.md`, `cos/reference.md` | cos's manual (always loaded) and the rare cases (read when needed) |
| `cos/now.md`, `cos/threads.md` | live state: goals and focus, and everything in flight |
| `cos/tools/` | `ics.json` (your team) and `make_ic.py` (turns it into IC folders, rules and subagents) |
| `company/`, `knowledge/` | stable facts, an append-only decision log, and reference material ICs reuse |
| `private/` | sensitive notes: never committed, and ICs can't read it |
| `ics/` | the roster, the template for new ICs, and the example ICs |
| `.claude/` | settings, the IC guard, one agent file per IC, and the `/new-ic` skill |
| `tests/` | tests for the guard and `make_ic.py` |
</details>

## Two ways to run an IC
| | As cos's subagent (default) | As its own session |
|---|---|---|
| Start it | Just ask cos | In a second terminal: `cd ics/<name> && claude` |
| Best for | Everyday tasks; nothing to manage | Long or recurring work, or talking to the IC directly |
| Parallel work | cos runs several copies, then one more to merge | The IC starts its own workers |
| How cos keeps up | Gets the report directly | Reads the IC's `status.md`; gives you briefs to paste in |

## The learning loop
After every task an IC logs what it did, rewrites its status and notes any feedback as a dated lesson in its learnings. When a learnings file passes ~20 lines, or when you ask, cos moves the lessons that still matter into that IC's playbook, the brief every future task gets. Only cos edits playbooks; ICs propose changes.

## Add an IC
Only you add ICs. Type `/new-ic` or ask cos for one: it drafts a spec for you to correct, adds the IC to `cos/tools/ics.json`, runs `make_ic.py`, writes the playbook, checks the fence and logs the decision. To remove one, delete its entry, its `ics/` folder and its `.claude/agents/` file, then run `make_ic.py --all`.

## Rules that keep you safe
- cos asks first before spending money, sending or posting anything, inviting people, deleting things, legal or financial commitments, or using a browser for you. A yes covers one action, unless you give a narrow standing approval, which cos logs.
- Anything meant for other people is a draft you send yourself. An IC that writes code only opens drafts for review.
- Big runs come with an estimate first, and every worker has a cap on searches and tool calls.
- `private/` is never committed. Passwords, keys and tokens don't belong anywhere in the repo.

## Make it yours
- **cos's rules:** `cos/ONBOARDING.md` and `cos/reference.md`. **Every IC's rules:** `ics/_template/CLAUDE.md`. Or tell cos what to change; it proposes, you approve.
- **Your team:** `cos/tools/ics.json` sets each IC's model, what it may write, what it must never do or run, and which tools or skills it gets (the `_readme` at the top explains every field). Run `make_ic.py --all` after a change.

## FAQ
**Do I need to know how to code?** No. You talk to cos in plain language, and it runs the setup commands for you.

**What does it cost?** It runs on your Claude Code plan or API usage. ICs working in parallel use more than a single chat, so cos estimates big runs and asks first.

**Is the guard a security boundary?** It's a fence against mistakes, not a vault: file tools are checked reliably, shell commands with simple rules. Keep secrets out of the repo, and keep your copy private.

**Does it work in Codex?** Yes: `AGENTS.md` makes the root session cos there too. But the guard hook and subagents are Claude Code features, so in Codex the fences around ICs are instructions only, and cos does IC work itself, one task at a time.

**Does it work on Windows?** The guard and scripts expect macOS or Linux paths. On Windows, run Claude Code inside WSL.

**An IC was blocked from something it needs.** That's the guard working. Add the path to its `owns` in `cos/tools/ics.json` (to write), or move the material into `knowledge/` (to read), then run `make_ic.py --all`.

**I opened an IC's own session and it acts like cos.** Run `python3 cos/tools/make_ic.py --all` from the repo root (it writes that IC's local settings, which hide cos's files), then restart the session.

## License
MIT. See [LICENSE](LICENSE).
