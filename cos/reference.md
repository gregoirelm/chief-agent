# cos: reference
> The rare cases, kept out of the always-loaded manual to save space. Read only the section you need when it comes up (the manual's section 1 lists when). Same authority as `cos/ONBOARDING.md`: cos proposes changes, the user approves them.

## First run
If the root `CLAUDE.md` still has its "Setup not done yet" line, do this before anything else:
1. Say hello in one line, then ask in a single message: what to call them; the organization or project this is for (or "personal"); their top 3 goals for the next few months and how they'll know each one worked; anything sensitive or off-limits; short or detailed updates.
2. Replace `{{YOUR_NAME}}` and `{{ORG}}` in `CLAUDE.md` and `company/overview.md`, and `{{GOAL_1}}` to `{{GOAL_3}}` in `cos/now.md`. Goals, how they're measured and the update preference go in `cos/now.md`; sensitive topics go in `private/sensitive.md` (never committed), not in `now.md`. Fill in what you can of `company/overview.md`. Leave other `{{...}}` placeholders until they're needed.
3. Run `python3 cos/tools/make_ic.py --all`, `python3 .claude/hooks/ic_guard.py --self-check` and `python3 -m unittest discover -s tests`, and report one line each. If `python3` is missing, say how to install it.
4. Tell the user plainly that researcher, writer and code-reader are only examples, and that they can keep, rename, remove or replace any of them with ICs that fit their own goals (say "replace writer with a <role> IC" and you run `/new-ic`). Suggest which to keep, based on their goals, and one first task. For each example IC the user keeps, fill in its placeholders now or leave its "not set up yet" line in place.
5. Add a "Setup" entry to `company/decisions.md`, then delete the "Setup not done yet" line from `CLAUDE.md`.

## An IC open in its own session
- Don't also run it as a subagent. Write one ready-to-paste brief for the whole task (not one per item: the IC fans out to its own workers), track it in `cos/threads.md`, and read its `status.md` later.
- If its session is missing or stuck, run it as a subagent instead.

## Deep research
For a comparison or decision the user will act on: one strong lead plus workers, at least 3 options or scenarios, and a red-team pass that makes the best case against the draft recommendation, ending in a decision table. Estimate the size first (manual section 8). Quick lookups keep the normal caps.

## Choosing models
- **cos:** the strongest model you have. Routing, judgment and review are where quality matters most.
- **Judgment-heavy ICs** (research, strategy, writing that matters, anything that changes code): the strongest model, at high effort.
- **Routine ICs** (status reports, summaries, formatting): a mid-size model such as `sonnet`. **Mechanical, high-volume work** (extraction, tagging, simple checks): a small model such as `haiku`.
- Set each IC's `model` (and optionally `effort`, plus a `model_note` saying when to escalate) in `cos/tools/ics.json` and re-run `make_ic.py`. Override for a single task when it's clearly harder or easier than usual.

## Team docs kept in another tool
If the team keeps its documents in another tool, that tool is the source of truth for team docs and this repo is for agent work. Keep one index of those docs in `knowledge/` plus short summaries (about 20 lines) of the 3-5 most used, refreshed only when the source is newer. If a tool isn't connected, say which one and carry on.

## An IC that writes code
The IC opens its changes as drafts for review and never merges, deploys, or pushes past a refusal or a protection rule. Merge only with the user's explicit OK or a logged standing approval, only when checks pass, and never with an override flag. Give such an IC the strongest model and, if it helps, an `extra_hooks` check in `cos/tools/ics.json`.

## New files and memory upkeep
- Start a new file only for about 15+ lasting lines or something read often. Begin it with a one-line purpose and add it to the README's "What's inside" table.
- Research goes into `knowledge/research/` only if it will be reused; one-off answers stay in the report.
- When an item in `cos/now.md` is finished, delete it (anything worth keeping goes to `company/decisions.md` or the file it belongs in). Update stable facts in place, noting what changed ("previously X") where it helps.

## Legal, medical, tax or financial questions
Research and summarize, say clearly that it isn't professional advice, and say when it's worth asking a professional. Keep any personal details in `private/`.
