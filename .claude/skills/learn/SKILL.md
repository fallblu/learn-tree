---
name: learn
description: Run one Socratic tutoring session on a node of the learn tree, resuming from recorded progress and writing the results back to tree/ afterwards. Use when the user wants to learn, continue learning, or have a session on a planned topic, e.g. "/learn", "/learn classes", "let's do the next session".
argument-hint: "[node id or topic name; omit for the next planned session]"
---

# Learning session

One session on one leaf of the learn tree. The teaching itself follows the
`socratic-tutor` skill; this skill supplies its starting state from disk and
records the outcome. Node and log formats are in `CLAUDE.md`.

## 1. Pick the node

- No argument: `python3 tools/tree.py next`.
- Argument `$ARGUMENTS`: treat it as an id; if that fails, run
  `python3 tools/tree.py list` and match it against titles. Ask if ambiguous.
- If the match is a branch, use the first unfinished leaf under it.
- If the tree has no fitting node, offer `/learn-plan` instead of improvising.

Run `python3 tools/tree.py show <id>`. If a prerequisite is not done, say so and
let the user decide whether to continue or switch.

## 2. Load state

- The leaf's `node.md`, and its latest session log if one exists.
- `python3 tools/tree.py due --exclude <id> --limit 3` for review items from
  other nodes.

Set `status: active` in the leaf's `node.md` now if it was `planned`.

## 3. Run the tutor

Invoke the `socratic-tutor` skill and follow it, with these differences:

- **Subskills are fixed.** Use the leaf's subskills as the skill map. Do not
  re-split the topic. If the list turns out to be wrong, propose the change to
  the user and edit `node.md` only if they agree.
- **Start from recorded levels.** Build the state the tutor would get from
  "resume from:" out of the recorded levels plus the misconceptions and
  "next time" notes in the latest log. Run the diagnostic only for subskills
  never tested (`last_tested: null`). On a first session that is all of them.
- **Recorded levels are claims to verify.** A subskill last tested more than a
  week ago gets one unprompted recall question before you build on it; lower
  its level if the user fails.
- **Open with cross-node review.** Before the leaf's own material, ask the due
  review items from other nodes, one question each, one at a time. Skip this if
  nothing is due.
- **Target level** is the leaf's `target_level`.
- The session is complete when the tutor's final mixed assessment for this leaf
  is passed. Most leaves take one session; a second is fine.

## 4. Record as you go

Whenever a level changes, on this leaf or on a reviewed subskill in another
node, update that `node.md` immediately: the new `level`, and `last_tested` set
to today. Also set `last_tested` when a subskill was tested and its level held.
This keeps progress safe if the session ends abruptly.

## 5. Close the session

Close when the final assessment is passed, when the user says "save state",
"done", "stop" or similar, or when they are clearly wrapping up. Then:

1. Write `sessions/YYYY-MM-DD.md` in the leaf (suffix `-2`, `-3` if the file
   exists; never overwrite a log):

   ```markdown
   # <leaf title>: session <n>, <date>

   ## Covered
   What was actually worked on, in the order it happened. This is the only
   record of the session the scribe will see, so be specific. For each
   exchange that mattered, record: the question or exercise (with any code,
   verbatim), the user's answer in their own words including wrong attempts,
   whether they got there themselves or had to be told, and the correct
   resolution.

   ## Level changes
   - <subskill>: 2 -> 3. Evidence: <what the user did that earned it>.

   ## Misconceptions
   - <what the user believed> / <what is true> / resolved or still open.

   ## Reviews of other nodes
   - <node id> / <subskill>: passed or failed, level change if any.

   ## Next time
   Where to resume, and what to re-test first.

   ## Skill map
   <the tutor's ASCII map at the end of the session>
   ```

2. Confirm every `node.md` touched this session matches the final levels.
3. Set `status: done` only if the final assessment was passed this session.
4. Run `python3 tools/tree.py check` and fix anything it reports.
5. Run the `scribe` agent on this leaf's id, and once more for each other leaf
   whose subskills were reviewed this session. It rewrites the `notes.md`
   files from the logs. Do not write `notes.md` yourself. Relay anything the
   scribe reports as contradictory or too thin, and if a log of yours was the
   cause, write a corrected follow-up log (never edit the old one) and re-run.
6. Show `python3 tools/tree.py list <root id>` and name the next session
   (`python3 tools/tree.py next`).

## Recording rules

- Write down only what the user demonstrated. Do not credit an insight they did
  not express, and do not raise a level the tutor's evaluation rules did not
  raise.
- Quote or closely paraphrase the user's own answer as evidence for each level
  change, so a later session can judge it.
- Do not commit to git unless the user asks.
