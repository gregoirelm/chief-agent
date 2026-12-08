---
name: new-ic
description: Create a new IC (a specialist agent cos can route work to). Use only when the user explicitly asks for one, for example by typing /new-ic or saying "create an IC" or "add a <role> IC". Never use it on cos's own initiative.
---
# /new-ic: add a specialist to the team
Run this only when the user has asked for a new IC. cos never proposes or creates one on its own.

1. **Draft the spec and confirm it.** Send the user one message with your proposal, filled in from what you already know, so they only have to correct it:
   - name (lowercase, hyphens, e.g. `bookkeeper`)
   - what it owns, in one line, and when cos should route to it
   - which goal in `cos/now.md` it serves, and what "good" looks like
   - 1-3 examples of tasks it will get (each becomes a task card)
   - examples of work the user likes (links or files), and what to avoid
   - model: the strongest for judgment-heavy work, `sonnet` for routine work, `haiku` for mechanical work (and when to escalate)
   - shared paths it may write besides its own folder (usually none), folders outside this repo it needs to read (if any), skills it needs
   - anything it must never do or run
   Wait for the user's OK or corrections.

2. **Add it to `cos/tools/ics.json`** under `"ics"`: `summary`, `use_when`, `model`, and as needed `effort`, `model_note`, `owns`, `never`, `never_run`, `deny_tools`, `allow_tools`, `skills`, `extra_hooks`, `extra_dirs` (the `_readme` at the top of that file explains each field).

3. **Generate it:** `python3 cos/tools/make_ic.py <name>`. This creates `ics/<name>/` (playbook, learnings, status, log), its CLAUDE.md and settings, `.claude/agents/<name>.md`, links its skills, and updates the roster in `ics/README.md`.

4. **Write its playbook** in `ics/<name>/playbook.md` (80 lines or fewer). Keep the "Unit of work = one worker" section, and write one task card per example task: inputs, tools, what it may touch, output, budget, done when. Add standards, voice and don'ts from what the user told you. Keep reference examples in a `refs.md` in the IC's folder only if workers reuse them; otherwise link to where they live.

5. **Check the fence:** `python3 .claude/hooks/ic_guard.py --self-check <name>`. Every line should pass. Fix `cos/tools/ics.json` and re-run step 3 if not.

6. **Log it:** add an entry to `company/decisions.md` (what the IC is for, and why now).

7. **Tell the user it's ready** in 3 lines: what it does, how to use it (just ask cos, or open its own session with `cd ics/<name> && claude`), and a first task to try. If Claude Code doesn't list the new agent yet, restart the session.
