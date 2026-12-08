# chief-agent

A chief of staff for your AI agents, in plain Claude Code.

You talk to one agent, **cos** (chief of staff). It plans with you, hands work to a small team of specialist agents (**ICs**, individual contributors), keeps track of everything in flight, and gets better with every task. Everything is folders of Markdown plus two small Python scripts, so you can read and change all of it.

## What you get
- **One place to talk.** Ask cos for anything. It answers from what it already knows, or briefs the right IC and reports back.
- **A team of specialists.** Each IC has its own folder: a playbook (its standards), learnings (feedback), status (right now) and a log (past work). Three examples are included: researcher, writer and code-reader.
- **Work that doesn't block you.** ICs run in the background, several at once, while you keep talking to cos.
- **Guard rails.** ICs write only in their own folder, can't read cos's notes or each other's, and never send, post, spend or delete. Anything meant for other people comes back as a draft you send yourself.
- **A learning loop.** Every task leaves a log line and a status update; feedback becomes dated lessons; cos folds the lasting ones into each IC's playbook.
- **Tidy memory.** Live priorities, open threads and an append-only decision log, each in one known place.

## How it fits together
```
                           you
                            |  one conversation
                            v
              +----------------------------+
              |            cos             |   the root session
              |  plans · routes · tracks   |   private notes: cos/, private/
              +-------------+--------------+
    briefs go down          |   reports and status.md come back up
        +-------------------+-------------------+
        v                   v                   v
  +------------+      +------------+     +-------------+
  | researcher |      |   writer   |     | code-reader |   ICs: one folder each in ics/
  +-----+------+      +-----+------+     +------+------+   playbook · learnings · status · log
        |                   |                   |
        +-------------------+-------------------+
                            |  read-only
                            v
             shared context: company/  knowledge/
```

## What's inside
```
CLAUDE.md                makes the root session cos; loads the three files below
cos/
  ONBOARDING.md          cos's operating manual: how it ranks, routes, briefs, asks and remembers
  now.md                 live state: goals, current focus, waiting on others
  threads.md             everything in flight (cos's short-term memory)
  tools/ics.json         your team: one entry per IC (model, limits, what it may write)
  tools/make_ic.py       turns ics.json into IC folders, rules, settings and subagents
company/
  overview.md            stable facts about your organization or project (prompts to fill in)
  decisions.md           append-only log of decisions and why
knowledge/               reference material the ICs reuse (research/ belongs to the researcher)
private/                 sensitive notes: never committed, ICs can't read it
ics/
  README.md              the roster cos routes from (generated)
  _template/             starting files for every new IC
  researcher/  writer/  code-reader/     the example ICs
.claude/
  settings.json          turns on the IC guard; asks before git push and rm -rf
  hooks/ic_guard.py      keeps each IC in its lane
  agents/                one file per IC so cos can run it as a subagent (generated)
  skills/new-ic/         the /new-ic command
tests/                   tests for the guard and make_ic.py
```

## Set up (about 10 minutes)
You need Claude Code (a recent version), Python 3.8 or newer (`python3 --version` checks; on a Mac, the first run offers to install it) and git.

1. **Get your own copy.** On GitHub, click **Use this template** and make the new repository **private**, since it will hold your notes. Then clone it (or download the ZIP and unzip it):
   ```bash
   git clone <your-new-repository-url> my-chief
   ```
2. **Open it in Claude Code**, and trust the folder when asked (that turns on the project settings and the guard):
   ```bash
   cd my-chief
   claude
   ```
3. **Say "set me up".** cos asks five short questions (what to call you, the organization or project, your top 3 goals, anything sensitive, how you like updates), fills in the placeholders, sets up the example ICs and runs the checks. The three ICs (researcher, writer, code-reader) are only examples: keep, rename or remove them, or ask cos to replace any of them with ones that fit your goals. Each example IC is marked "not set up yet" until its own placeholders are filled in; cos asks for them the first time it needs that IC.
4. **Try it:**
   - "What's on my plate right now?"
   - "Find the three best options for <something you need> and recommend one."
   - "Draft a short note to <someone> about <something>."

Prefer to set it up by hand? Replace the placeholders below, delete the "Setup not done yet" line in `CLAUDE.md`, then run the three commands.

| Placeholder | Where | What |
|---|---|---|
| `{{YOUR_NAME}}`, `{{ORG}}` | `CLAUDE.md`, `company/overview.md` | what cos calls you, and your organization or project |
| `{{GOAL_1}}` to `{{GOAL_3}}` | `cos/now.md` | your top goals for the next few months |
| `{{VOICE_NOTES}}` | `ics/writer/playbook.md` | a few notes on how you write |
| `{{CODE_REPO_PATH}}`, `{{ROADMAP_LINK}}` | `cos/tools/ics.json`, `ics/code-reader/playbook.md` | the code repository code-reader reads, and its plan |
| `{{YEAR}}`, `{{COPYRIGHT_HOLDER}}` | `LICENSE` | only if you publish your copy |

```bash
python3 cos/tools/make_ic.py --all
python3 .claude/hooks/ic_guard.py --self-check
python3 -m unittest discover -s tests
```

## Two ways to run an IC
| | As cos's subagent (default) | As its own session |
|---|---|---|
| Start it | Just ask cos | Open a second terminal: `cd ics/<name>` then `claude` |
| Best for | Everyday tasks; nothing to manage | Long or recurring work, talking to the IC directly |
| Parallel work | cos runs several copies at once, then one more to merge | The IC starts its own workers |
| What it sees | cos's brief, its own folder, the shared folders | Its own folder and the shared folders |
| How cos keeps up | Gets the report directly | Reads the IC's `status.md`; gives you briefs to paste in |

In both modes the guard applies and cos's own notes stay hidden from the IC. Subagents skip cos's `CLAUDE.md` through the `omitClaudeMd` agent setting, which needs a recent Claude Code; on older versions they still can't open cos's files, but may see what `CLAUDE.md` loads.

## The learning loop
```
 task --> log.md --> status.md --> learnings.md --> playbook.md
          what was    what cos      dated feedback     cos promotes the
          done, link  needs now     and lessons        lasting lessons
```
1. **Log:** after every task, the IC adds one line to its `log.md`: date, task, outcome, link to the output.
2. **Status:** it rewrites its `status.md` (now, waiting on you, for cos). That's how cos keeps up.
3. **Learnings:** feedback, from you through cos or from the IC's own mistakes, becomes one dated line in `learnings.md`.
4. **Promote:** when a learnings file passes ~20 lines, or when you ask, cos moves the lessons that still matter into the IC's `playbook.md` (the brief every future task gets) and clears them from learnings.

The playbook stays short and keeps getting sharper; learnings stays a short inbox. Only cos edits playbooks, so they stay consistent; ICs propose changes in their reports.

## Add an IC
Only you add ICs: cos never proposes or creates one on its own. Type `/new-ic` or ask cos to create an IC. It drafts a spec for you to correct, then:
1. adds the IC to `cos/tools/ics.json`,
2. runs `python3 cos/tools/make_ic.py <name>` (folder, rules, settings, subagent, roster),
3. writes its playbook, with one task card per kind of task,
4. checks its fence with `python3 .claude/hooks/ic_guard.py --self-check <name>`,
5. logs the decision in `company/decisions.md`.

By hand: add an entry to `cos/tools/ics.json` (the `_readme` at the top explains every field), run `make_ic.py <name>`, and fill in `ics/<name>/playbook.md`.
To remove one: delete its entry in `ics.json`, its folder in `ics/` and its file in `.claude/agents/`, then run `make_ic.py --all` to refresh the roster.

## Rules that keep you safe
- cos asks first before spending money, sending or posting anything, inviting people or sharing access, deleting things, making legal or financial commitments, or using a browser on your behalf. A yes covers that one action, unless you give a standing approval for a narrow, named kind of action, which cos logs in `company/decisions.md`.
- An IC that writes code only opens drafts for review; nothing merges without your OK and passing checks.
- Anything meant for other people is a draft you send yourself.
- ICs write only in their own folder (plus any shared paths they own), read the shared folders without changing them, and can't read `cos/`, `private/`, each other's folders or cos's configuration. The guard checks every file and shell call.
- Big runs come with an estimate first, and every worker has a cap on searches and tool calls.
- `private/` is never committed. Passwords, keys and tokens don't belong anywhere in the repo.

## Make it yours
- **Models:** set `model` (and optionally `effort`, plus a `model_note` saying when to escalate) per IC in `cos/tools/ics.json`, then run `make_ic.py --all`. cos uses whatever model you start Claude Code with.
- **cos's rules:** `cos/ONBOARDING.md`. **Every IC's rules:** `ics/_template/CLAUDE.md` (then run `make_ic.py --all`). Or ask cos to propose the change.
- **What's shared and what's private:** `shared_read_only` and `private` at the top of `ics.json`.
- **Hard limits:** `deny_tools_all` (tools no IC may use, such as any send or delete action); per IC, `never` (a rule in plain words), `never_run` (shell commands it may not run) and `deny_tools`.
- **Extras per IC:** `allow_tools` (tools it may use without asking in its own session; web search and fetch by default), `skills` (skills from `.claude/skills/` it may use), `extra_hooks` (an extra check script for a risky IC).

## FAQ
**Do I need to know how to code?**
No. You talk to cos in plain language. Setup uses three commands, and cos runs them for you.

**What does it cost?**
It runs on your Claude Code plan or API usage. Several ICs working in parallel use more than a single chat, so cos gives an estimate before big runs and asks before anything large.

**Which models should I use?**
cos and judgment-heavy ICs: the strongest you have. Routine work: a mid-size model such as `sonnet`. Mechanical work: a small one such as `haiku`.

**Can ICs see each other's work, or cos's notes?**
No. Each IC reads its own folder and the shared folders, plus any skills it was given. cos's notes and configuration, `private/` and other ICs' folders are blocked. cos reads everything and passes along what an IC needs in its brief.

**Is the guard a security boundary?**
It's a fence against mistakes, not a vault. It checks file tools reliably, and shell commands with simple rules that a determined script could get around. Keep real secrets out of the repo, and keep your copy private.

**Can I keep my copy on GitHub?**
Yes, in a private repository. `private/` and each computer's local settings are never committed. To keep cos's notes (`now.md`, `threads.md`) out of git as well, uncomment the last lines of `.gitignore`.

**Does it work on Windows?**
The guard and scripts expect macOS or Linux paths. On Windows, run Claude Code inside WSL.

**Can I use it with other AI tools?**
It's built for Claude Code (subagents, hooks, skills). The manual and playbooks are plain Markdown, so the method carries over, but the guard and agent files won't.

**An IC was blocked from something it needs.**
That's the guard doing its job. To let an IC write somewhere, add the path to its `owns` in `cos/tools/ics.json`; to let it read something, move that material into `knowledge/`. Then run `make_ic.py --all`.

**I opened an IC's own session and it acts like cos.**
Run `python3 cos/tools/make_ic.py --all` from the repo root (it writes that IC's local settings, which hide cos's files), then restart the IC's session.

**How do I change how cos or an IC works?**
Tell cos, for example "the writer should always give me two subject lines". It proposes the change, you approve it, and it updates the playbook or the manual.

## License
MIT. See [LICENSE](LICENSE).
