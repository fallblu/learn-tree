---
name: learn
description: Run one Socratic tutoring session on a node of the learn tree, resuming from recorded progress and writing the results back to tree/ afterwards. Use when the user wants to learn, continue learning, or have a session on a planned topic, e.g. "/learn", "/learn move-semantics", "let's do the next session".
argument-hint: "[node id or topic name; omit for the next planned session]"
---

# Learning session

One session on one leaf of the learn tree. The `tutor` skill does the teaching;
this skill gives it its starting state from disk and records the outcome. Node
and log formats are in `CLAUDE.md`.

Run every command from the repository root. Use `git -C tree ...` for the data
repository instead of changing directory.

## 1. Pick the node

- No argument: `python3 tools/tree.py next`. With a focus list set
  (`python3 tools/tree.py focus`), this rotates through the focus nodes,
  least recently studied first; otherwise it follows tree order.
- With an argument (`$ARGUMENTS`): treat it as an id. The tool accepts a title, or a
  unique ending or fragment of an id (`move-semantics` for
  `cpp-core-language-...-move-semantics`), and lists the candidates with their
  titles when it is not unique. If nothing matches, run
  `python3 tools/tree.py list` and match it against titles. Ask if ambiguous.
- If the match is a branch, use `python3 tools/tree.py next <branch id>`.
- If `next` prints a leaf id, that is the node. If it says no leaf has its
  prerequisites done, it names the first blocked leaf and what that leaf
  needs. Tell the user both, and offer the choice: a session on the
  prerequisite (`python3 tools/tree.py next <prerequisite id>`), or the
  blocked leaf anyway.
- If `next` prints a leaf id with a note that it has slipped, the leaf is
  done but a review dropped some of its subskills below target. Say so. The
  session re-teaches those subskills only.
- If the user names a leaf that is already done: when `show` reports slipped
  subskills, run the session on those only; otherwise there is nothing to
  teach, so offer `/learn-review <id>` instead. If they name a dropped leaf,
  say that it was retired and that `python3 tools/tree.py mark <id> active`
  revives it; do not run a session on it as it is.
- If the tree has no fitting node, offer `/learn-plan` instead of improvising.

Run `python3 tools/tree.py show <id>`. If a prerequisite is not done, say so and
let the user decide whether to continue or switch.

## 2. Load state

- If `show` reports an OPEN log, an earlier session ended without closing.
  Read that log, append a `## Next time` section saying where it broke off,
  and run `python3 tools/tree.py close <id>` before going on.
- The leaf's `node.md`. `show` has already printed its subskills with their
  levels, dates and unaided checks so far, and the scope of every ancestor;
  a root's scope may name a shared project and the command that checks
  exercise files.
- The leaf's `notes.md` if it exists: "Where things stand", "To re-test" and
  every open misconception, including any "Scribe correction", which the user
  has not heard yet. If there are no notes, read the latest log instead.
- Open review items on this leaf: `grep -n "<parent dir>-<leaf dir>"
  tree/REVIEW-*.md` (items shorten ids to their last parts), leaving out
  those the file's Status paragraph settles, whether done or skipped. When the leaf has no logs
  yet and an item changes what this session will test (a wrong statement, a
  subskill to split, an `off_limits` list that leaks), offer to apply it
  first: edit the `node.md`, run `check`, add the item to that review's
  Status paragraph, and commit both on their own. Mention the rest in the
  brief.
- `python3 tools/tree.py due --exclude <id> --prefer <root id> --limit 3` for
  review items from other leaves. Slipped subskills come first, then those
  under the same root as this leaf, then the rest of the tree.

Then start the log: `python3 tools/tree.py log <id>` creates it and prints its
path.

## 3. Run the tutor

Write the brief out first, under the label "Session brief": the leaf with its
subskills, levels and `target_level`; what to re-test and where to resume; and
the review items. All of it is what step 2 loaded. Then invoke the `tutor`
skill and follow it.

## 4. Record as you go

Progress is written when it happens, never saved up for the end, so that a
session that ends abruptly loses nothing.

- **Levels.** Each time a subskill is tested, on this leaf or another, run
  `python3 tools/tree.py record <leaf id> <subskill number> [new level]
  [--unaided]`. Omit the level when it held. An unaided pass on a slipped
  subskill below 3 is recorded as `3 --unaided`. Add `--unaided` when the answer
  was right with no hint and no narrowing question; leave it off when the
  check failed or needed help. The tool counts unaided checks in a row and
  refuses level 4 or above without two; when it refuses, record 3 with
  `--unaided` and raise the level on the next unaided check. `record` also
  sets `last_tested` and the next review date, and moves a planned leaf to
  active. Its output shows the date it replaced; if you recorded the wrong
  subskill, put that date back with `--date`. Never edit `level`,
  `last_tested`, `interval`, `unaided` or `status` by hand.
- **This leaf's log.** After each stretch of work on one subskill, and after
  the opening re-tests and the diagnostic, append to `## Covered` in the log.
  This is the only record of the session the scribe will see, so be specific.
  For each exchange that mattered: the question or exercise (with any code,
  verbatim), the user's answer in their own words including wrong attempts,
  whether they got there unaided, with a hint, or had to be told, and the
  correct resolution. Note any level change with the evidence for it. When
  the answer is a file in `work/` (a proof, a program), name the file and
  quote the passages the judgment rests on.
- **Reviews of other leaves.** A review belongs to the leaf it tested. For
  each one, run `python3 tools/tree.py log <other id> --kind review`, append
  the question, the answer and the result under `## Covered`, and close it
  with `python3 tools/tree.py close <other id>`. If the leaf has a review log
  open from earlier today, `log` prints that one again; append to it.

## 5. Close the session

Close when the final assessment is passed, when the user says "save state",
"done", "stop" or similar, or when they are clearly wrapping up. Then:

1. Append the remaining sections to this leaf's log:

   ```markdown
   ## Level changes
   - <subskill>: 2 -> 3. Evidence: <what the user did that earned it>.

   ## Misconceptions
   - <what the user believed> / <what is true> / resolved or still open.

   ## Tutor errors
   - <what you told the user that was wrong> / <the correction> / whether the
     user heard the correction.

   ## Next time
   Where to resume, and what to re-test first.

   ## Skill map
   <the tutor's map at the end of the session>
   ```

   Leave out "Misconceptions" or "Tutor errors" when there were none.
2. `python3 tools/tree.py close <id>`.
3. If the final assessment was passed this session, or its last part was,
   `python3 tools/tree.py mark <id> done`. A slipped leaf is already done and
   needs no assessment and no `mark`: it stops being slipped when its last
   subskill is back at target.
4. Run `python3 tools/tree.py check` and fix anything it reports.
5. Run the `scribe` agent once, giving it this leaf's id and the id of every
   other leaf reviewed this session. It rewrites those leaves' notes and their
   parent branches'; when this session finished the last leaf of a branch,
   give it that branch's parent id as well. Do not write `notes.md` yourself. Relay
   anything it reports as contradictory, too thin, or a level change the
   evidence does not support. If a log of yours was the cause, write a
   corrected follow-up log (never edit a closed one) and re-run it.
6. Commit the data. Run `git -C tree status --short` and add only what this
   session wrote: `git -C tree add <leaf dir>`, the directory of each leaf
   reviewed, and each `notes.md` the scribe rewrote. If anything else is
   changed or untracked (a plan edit, a review file), leave it out and say
   so. Then `git -C tree commit -m "feat: log session on <leaf title>"`.
   One commit, a title and no body. When the title contains `"`, `$` or a
   backtick, put the message in single quotes instead. Do not push; say that
   the commit is local.
7. Show `python3 tools/tree.py list <root id> --depth 2` and name the next
   session (`python3 tools/tree.py next`).

## Recording rules

- Write down only what the user demonstrated. Do not credit an insight they did
  not express, and do not raise a level the tutor's rules did not raise.
- Quote or closely paraphrase the user's own answer as evidence for each level
  change, so a later session and the scribe can judge it.
- A closed log is never edited.
- Never commit anything under `tree/` to the outer repository.
